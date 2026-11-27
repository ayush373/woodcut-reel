"""Frame-by-frame check of every cut BEFORE the full render (a full render costs ~10 min; a stray frame costs one).

  python cutcheck.py <project> [--lib ~/lemo-opuscar] [--extra 20.5 28.4]

Renders the last frame before and the first frame after every shot boundary and title-section change, plus any
--extra times, with the real page, and tiles them into <project>/review/cutcheck.jpg (left = before, right = after).
Look at it: the left frame must be the old shot and the right the new one, with nothing in between."""
import argparse, json, math, os, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser(); ap.add_argument("project")
ap.add_argument("--lib", default=os.environ.get("LIB") or str(Path.home() / "lemo-opuscar"))
ap.add_argument("--extra", nargs="*", type=float, default=[]); a = ap.parse_args()
P = Path(a.project).resolve(); F = json.loads((P / "film.json").read_text(encoding="utf-8"))
cuts = sorted({s["t0"] for s in F["shots"] if s["t0"] > 0})
if F.get("title"):
    tc = F["title"]; cuts = sorted(set(cuts) | {tc["block"], tc["print"], tc["peel"], round(tc["peel"] + .45, 3)})
pairs = [(math.ceil(c * 24 - 1e-6) - 1, math.ceil(c * 24 - 1e-6)) for c in cuts]
ts = [f"{k / 24:.5f}" for p in pairs for k in p] + [f"{x:.3f}" for x in a.extra]
outd = P / "review" / "cutstills"; outd.mkdir(parents=True, exist_ok=True)
for f in outd.glob("c_*.jpg"): f.unlink()
subprocess.run(["node", "core/render/still.mjs", str(P), *ts, "--size", "1080x1920", "--prefix", "c_", "--out", str(outd)],
               cwd=a.lib, check=True)
w, h = 162, 288
rows = [[f"{k / 24:.5f}" for k in p] for p in pairs] + ([[f"{x:.3f}" for x in a.extra]] if a.extra else [])
cols = 4
sheet = Image.new("RGB", (cols * (2 * w + 16), math.ceil(len(rows) / cols) * (h + 24)), (20, 20, 20))
d = ImageDraw.Draw(sheet)
try: font = ImageFont.truetype("arial.ttf", 14)
except OSError: font = ImageFont.load_default()
for i, r in enumerate(rows):
    x0, y0 = (i % cols) * (2 * w + 16), (i // cols) * (h + 24)
    for j, t in enumerate(r[:2]):
        sheet.paste(Image.open(outd / f"c_{t}.jpg").resize((w, h)), (x0 + j * w, y0))
    d.text((x0 + 2, y0 + h + 4), f"cut {cuts[i]:.2f}s" if i < len(cuts) else "extra", font=font, fill=(240, 170, 90))
sheet.save(P / "review" / "cutcheck.jpg", quality=88)
print(P / "review" / "cutcheck.jpg", f"{len(cuts)} cuts")
