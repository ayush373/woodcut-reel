---
name: woodcut-reel
description: Remake an existing reel/short (Instagram, YouTube, Facebook) as a carved Woodcut Print film - same audio, every frame of the source re-carved in black ink on cream paper with one saffron colour plate, a 4:5 plate inside the 9:16 safe zone, Hinglish hook + captions with coloured key words, a carved title that prints and peels, and a clean one-subject-per-plate montage. Use when the user says "woodcut", "wooden cut", "make this reel in woodcut", "remake this reel as a woodcut / print / carved style", or gives a reel link and asks for the woodcut treatment.
argument-hint: "[reel URL or video file] [optional: page, caption language]"
---

# Woodcut reel remake

Turns a source reel into a **Woodcut Print** remake built entirely in code: the source frames are only a guide for
where the knife cuts go (the Lemo-Opuscar woodcut engine), nothing of the original picture is shown.
Made first for the Mahadev reel (`examples/mahadev/film.json`, posted on Bharat Backstory 2026-11-27).

**Needs:** the Lemo-Opuscar library at `~/lemo-opuscar` (run the `lemo-opuscar` skill's `setup.sh` once; it prints
`LIB=`), Node + ffmpeg, Python with `numpy opencv-python rembg faster-whisper soundfile scipy pillow`, yt-dlp.
Scripts live in this skill's `scripts/`; call them with absolute paths.

## Rules (learned the hard way)
- **Permission first.** Only remake footage the user says they have permission to use. Credit the creator
  (`Audio: @handle`) in the caption and in the project's CREDITS.
- **Same audio, untouched.** No voice/score of our own; the cue map comes from the source audio.
- **Layout:** 1080x1920, 24 fps. Plate **4:5 (760x950 at x160 y430)**: twice the area of a 16:9 plate and it
  stays inside the IG/FB/Shorts safe zone (top 250 px, bottom 420 px, right 140 px from mid-height are covered by UI).
  Hook above the plate, captions under it, page imprint above the plate after the hook fades. Never rotate the
  picture 90 degrees for "tilt your phone" viewing: reels never rotate.
- **Hook:** a bold question in the first 3.4 s in casual Hinglish (`*key* words` print in the colour), answered later
  by the carved title. Captions in Hinglish for the Indian 18-24 audience, key words in the colour, a size up.
- **Talking/portrait shots:** filter the whole frame (faces read well once `prep.py` CLAHE-lifts them).
- **Montage / B-roll: one subject per plate.** Busy full-frame montage plates read as noise ("you have to pause to
  see it"). Give each montage shot a `"matte": "cut"` (rembg cut-out on the full source frame, then cropped), so
  only the subject is carved on plain black wood with a white knife line. Hold each plate **>= 2 beats** (play the
  source second slowed with `"src"`). Drop shots with no single subject (crowds, night wides, dark aarti).
- **Fire:** filmed flames carve into a shapeless orange blob. Use `"matte": "carved-fire"` (hand-carved tongues,
  logs, sparks). `cut+fire` keeps a figure plus its flame.
- **Title:** mirrored in the inked block -> paper pulled on the key word -> peel onto uncut black wood; the peel
  ends 0.15 s+ before the next cut (else the old plate flashes back).
- **Cuts:** source frames are clamped to their own shot (cuts are not on the 1/12 s grid). Still run
  `cutcheck.py` before every full render and look at the sheet: one full render is ~10 min.
- The style's own guides (`$LIB/styles/woodcut/STYLE.md`, `DEMO.md`) are the reference for look and engine options.

## Steps
1. **Project:** `python scripts/new_project.py <name> --url <reel URL>` (or `--video file`) from the folder the
   user works in (default `C:\Users\Ayussh\Local Environment`). `--example mahadev` starts from the worked example.
2. **Map the source:** `python scripts/analyze.py <project> --lang hi` -> word times, scene cuts, beat onsets and
   2-fps contact sheets in `<project>/analysis/`. Read the sheets: burned-in subtitles (-> `"unsub": true`), the
   source's own title card / black gap (-> `"title"` with `freeze` = a clean frame before it), one subject per shot?
3. **Write `film.json`** (see the example): `duration`, `plate`, `colour`, `imprint`, `hook`, `subs` (Hinglish,
   `*key*` words, each >= 1.8 s), `title` (`small`, `big`, `freeze`, `block`, `print` = on the key word, `peel`, `end`),
   and `shots` with `t0/t1` on the source cuts (montage cuts on beat onsets), crop `cx/cy` 0..1 and zoom `z`
   (start -> end = the camera move; `"move": "snap"` for snap zooms), `sp` cut spacing (4.5 faces, 6 general, 7 fire),
   `col` colour-plate gain (0 = black and white), `gm` gamma (0.6 lifts faces), `reveal` (seconds of carve-in, first shot),
   `src` (source seconds for slowed montage shots), `matte` (`cut` | `fire` | `cut+fire` | `carved-fire`).
4. **Prep:** `python <project>/prep.py` (rembg mattes take a few minutes of CPU; that Python load is expected).
5. **Look:** stills with the real page: `cd ~/lemo-opuscar && node core/render/still.mjs "<project>" 0.6 6 18.5 21 --size 1080x1920`.
   Check faces read, the colour sits only on fire/saffron, text is inside the safe zone, each montage plate reads at a glance.
6. **Storyboard** (only if asked): tile 8-10 stills with shot labels, send with SendUserFile, wait for OK.
7. **Cut check:** `python scripts/cutcheck.py <project> --extra <a few mid-shot times>` -> look at `review/cutcheck.jpg`.
8. **Render:** `sh <project>/build.sh` in the background (~10 min): prep, render, mux at -14 LUFS, `<name>_post.mp4`
   (14 Mbit, ~45 MB, for posting), `<name>_preview.mp4` (< 30 MB, sendable to the phone), `poster.jpg`, `subtitles.srt`.
   Check `blackdetect` and a 1 fps contact sheet, then send the preview.
9. **Post:** schedule through the Social Hub dashboard (127.0.0.1:8787, POST /api/jobs) or the post-reel skill, with
   a Hinglish caption + creator credit the user approves first. Instagram via the API gets the baked-in audio, not a
   link to the original sound page; for the sound-page link the user posts from the app with "Use audio".

## Files
- `template/`: `index.html`, `main.js` (renderer: filter, mattes, colour plate, captions, hook, title, carved fire),
  `prep.py` (crops, camera moves, subtitle inpaint, CLAHE, mattes), `build.sh`, `fonts/` (IM Fell English, OFL).
- `scripts/`: `new_project.py`, `analyze.py`, `cutcheck.py`.
- `examples/mahadev/film.json`: the Mahadev remake (talking sadhu, carved title, 5-plate montage, carved pyre).
- `engine/` and `trans.js` are copied into each project from the library (MIT); this repo keeps none of the library.
