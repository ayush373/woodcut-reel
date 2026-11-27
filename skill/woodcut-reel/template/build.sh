#!/bin/sh
# One command: prep the source frames, render the woodcut, put the source audio back, make the posting copies.
#   sh build.sh            (LIB = the Lemo-Opuscar library; default ~/lemo-opuscar)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
LIB=${LIB:-$HOME/lemo-opuscar}
export LIB
[ -f "$LIB/core/render/video.mjs" ] || { echo "set LIB to the Lemo-Opuscar library folder"; exit 1; }
NAME=$(basename "$HERE")
mkdir -p "$HERE/out"
python "$HERE/prep.py"
ffmpeg -v error -y -i "$HERE/src/reel.mp4" -vn -ac 2 -ar 48000 "$HERE/out/mix.wav"      # the source audio, untouched
cd "$LIB"
node core/render/video.mjs "$HERE" --fps 24 --workers 4 --size 1080x1920 --out "$HERE/out/video.mp4"
sh core/render/mux.sh "$HERE/out/video.mp4" "$HERE/out/mix.wav" "$HERE/$NAME.mp4" 24 1          # -14 LUFS
cd "$HERE"
# fine knife cuts barely compress: cap the bitrate for posting (44 MB / 30 s) and for phone previews (< 30 MB)
ffmpeg -v error -y -i "$NAME.mp4" -c:v libx264 -preset slow -b:v 14M -maxrate 18M -bufsize 28M -pix_fmt yuv420p -c:a copy -movflags +faststart "${NAME}_post.mp4"
ffmpeg -v error -y -i "$NAME.mp4" -c:v libx264 -preset slow -b:v 7M -maxrate 9M -bufsize 14M -pix_fmt yuv420p -c:a aac -b:a 160k -movflags +faststart "${NAME}_preview.mp4"
python - <<'PY'
import json, subprocess
f = json.load(open("film.json", encoding="utf-8")); tc = f.get("title")
t = (tc["print"] + tc["peel"]) / 2 if tc else f["duration"] / 2
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(t), "-i", __import__("os").path.basename(__import__("os").getcwd()) + ".mp4", "-frames:v", "1", "poster.jpg"])
cues = [{"t0": 0, "t1": f["hook"]["t1"], "text": f["hook"]["text"].replace("*", "")}] if f.get("hook") else []
cues += [{"t0": s["t0"], "t1": s["t1"], "text": s["text"].replace("*", "")} for s in f.get("subs", [])]
def ts(x): h, r = divmod(x, 3600); mi, s = divmod(r, 60); return f"{int(h):02}:{int(mi):02}:{int(s):02},{int(round((s % 1) * 1000)):03}"
open("subtitles.srt", "w", encoding="utf-8").write("".join(f"{i+1}\n{ts(c['t0'])} --> {ts(c['t1'])}\n{c['text']}\n\n" for i, c in enumerate(cues)))
PY
ls -la "$NAME.mp4" "${NAME}_post.mp4" "${NAME}_preview.mp4" poster.jpg subtitles.srt
