"""Map the source reel before writing film.json: what is said when, where the cuts are, where the beats are,
and what every second looks like.

  python analyze.py <project> [--lang hi] [--model medium]

Writes <project>/analysis/: words.txt (Whisper segments + word times), analysis.json (cuts, beat onsets, words),
sheet_*.png (contact sheets, 2 frames per second, time-stamped). Read the sheets to see burned-in subtitles,
the source's own title cards and black frames, and what subject each shot has."""
import argparse, json, subprocess
from pathlib import Path
import numpy as np

ap = argparse.ArgumentParser(); ap.add_argument("project"); ap.add_argument("--lang", default="hi")
ap.add_argument("--model", default="medium"); a = ap.parse_args()
P = Path(a.project); src = P / "src" / "reel.mp4"; out = P / "analysis"; out.mkdir(exist_ok=True)

# audio for Whisper / onsets
wav = out / "audio16k.wav"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1", "-ar", "16000", str(wav)], check=True)
import soundfile as sf
audio, sr = sf.read(str(wav), dtype="float32")

# words (CPU int8: works without the CUDA cuBLAS DLLs; pass the array, older PyAV breaks on file paths)
words, lines = [], []
try:
    from faster_whisper import WhisperModel
    m = WhisperModel(a.model, device="cpu", compute_type="int8")
    segs, _ = m.transcribe(audio, language=a.lang, word_timestamps=True)
    for s in segs:
        lines.append(f"{s.start:6.2f}-{s.end:6.2f} {s.text.strip()}")
        lines.append("    " + " ".join(f"{w.word.strip()}@{w.start:.2f}" for w in s.words))
        words += [{"w": w.word.strip(), "t": round(w.start, 2)} for w in s.words]
except Exception as e:  # music-only reels are fine
    lines.append(f"(no transcript: {e})")
(out / "words.txt").write_text("\n".join(lines), encoding="utf-8")

# cuts (scene change > 0.12 catches dim cuts too)
r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-vf", "select='gt(scene,0.12)',showinfo", "-f", "null", "-"],
                   capture_output=True, text=True)
import re
cuts = [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]

# percussive onsets (cut montage plates on these)
from scipy.signal import find_peaks
h = 160; e = np.array([np.sum(audio[i:i + 2 * h] ** 2) for i in range(0, len(audio) - 2 * h, h)])
d = np.maximum(0, np.diff(np.log(e + 1e-9)))
pk, pr = find_peaks(d, height=0.8, distance=30)
onsets = [{"t": round(x * h / sr, 2), "strength": round(float(v), 2)} for x, v in zip(pk, pr["peak_heights"])]

(out / "analysis.json").write_text(json.dumps({"cuts": cuts, "onsets": onsets, "words": words}, indent=1), encoding="utf-8")

# contact sheets: 2 fps, time-stamped (copy a font next to ffmpeg: drawtext can't take a C:/ path)
font = out / "f.ttf"
for c in ("C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"):
    if Path(c).is_file():
        font.write_bytes(Path(c).read_bytes()); break
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", "reel.mp4", "-vf",
                "fps=2,scale=240:-2,drawtext=fontfile=../analysis/f.ttf:text='%{pts\\:hms}':x=4:y=4:fontsize=16:fontcolor=yellow:box=1:boxcolor=black@0.5,tile=8x4",
                str((out / "sheet_%02d.png").resolve())], cwd=str(P / "src"), check=True)
font.unlink(missing_ok=True)
print("cuts:", cuts)
print("onsets:", " ".join(f"{o['t']}" for o in onsets))
print("\n".join(lines[:60]))
print("sheets:", sorted(p.name for p in out.glob("sheet_*.png")))
