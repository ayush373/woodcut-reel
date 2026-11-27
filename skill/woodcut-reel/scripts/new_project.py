"""Create a woodcut-reel project folder.

  python new_project.py <name> (--url <reel/short URL> | --video <file>) [--lib ~/lemo-opuscar] [--example mahadev]

Makes ./<name>/ with the template (page, prep, build), copies the woodcut engine and the paper-peel transition from
the Lemo-Opuscar library (MIT code; nothing of the library is kept in this skill's repo), puts the source video at
src/reel.mp4 and writes a starter film.json (one shot over the whole clip) unless --example copies a worked one."""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser()
ap.add_argument("name")
src = ap.add_mutually_exclusive_group(required=True)
src.add_argument("--url"); src.add_argument("--video")
ap.add_argument("--lib", default=os.environ.get("LIB") or str(Path.home() / "lemo-opuscar"))
ap.add_argument("--example")
a = ap.parse_args()

name = re.sub(r"[^a-z0-9-]+", "-", a.name.lower()).strip("-")
proj = Path.cwd() / name
if proj.exists():
    sys.exit(f"{proj} already exists")
lib = Path(a.lib).expanduser()
demo = lib / "styles" / "woodcut" / "demo"
if not (lib / "core" / "render" / "video.mjs").is_file():
    sys.exit(f"Lemo-Opuscar library not found at {lib}: run the lemo-opuscar skill's setup.sh first (it prints LIB=...)")
if not (demo / "engine" / "index.js").is_file():
    setup = next(Path.home().glob(".claude/plugins/cache/lemolab/lemo-opuscar/*/skills/lemo-opuscar/scripts/setup.sh"), None)
    if not setup:
        sys.exit("woodcut demo source missing and the lemo-opuscar plugin's setup.sh was not found")
    subprocess.run(["sh", str(setup), "demo", "woodcut"], check=True)

shutil.copytree(SKILL / "template", proj)
shutil.copytree(demo / "engine", proj / "engine")
trans = (demo / "trans.js").read_text(encoding="utf-8")
trans = trans.replace("const W = 1920, H = 1080, PI = Math.PI;", "const W = 1080, H = 1920, PI = Math.PI;")
assert "const W = 1080, H = 1920" in trans, "trans.js layout changed in the library: adapt W/H by hand"
(proj / "trans.js").write_text("// paper peel adapted from the Lemo-Opuscar woodcut demo (MIT) for a 1080x1920 frame\n" + trans, encoding="utf-8")
(proj / "src").mkdir()
reel = proj / "src" / "reel.mp4"
if a.url:
    subprocess.run(["yt-dlp", "-q", "--no-warnings", "-f", "mp4/best", "-o", str(reel), "--write-info-json", a.url], check=True)
else:
    shutil.copy(a.video, reel)

dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(reel)],
                           capture_output=True, text=True).stdout.strip())
if a.example:
    film = json.loads((SKILL / "examples" / a.example / "film.json").read_text(encoding="utf-8"))
else:
    film = {"title_text": name, "source": "src/reel.mp4", "duration": round(dur - 0.01, 2),
            "plate": {"x": 160, "y": 430, "w": 760, "h": 950}, "colour": "#D9631E", "imprint": "bharat backstory",
            "hook": None, "subs": [], "title": None,
            "shots": [{"id": "s01", "t0": 0, "t1": round(dur - 0.01, 2), "cx": [0.5, 0.5], "z": [1, 1], "cy": [0.5, 0.5],
                       "unsub": False, "sp": 6, "col": 0.8, "reveal": 0.75}]}
(proj / "film.json").write_text(json.dumps(film, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"project: {proj}\nsource: {reel} ({dur:.2f} s)\nnext: python {SKILL / 'scripts' / 'analyze.py'} \"{proj}\"")
