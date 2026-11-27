"""Source prep for a woodcut remake. Reads film.json and turns the source reel (src/reel.mp4) into reference
frames for the woodcut filter, at 12 fps: frames/f0000.jpg ... (plus m*.png / h*.png subject mattes and halos
for shots that have a "matte").

Each shot has its own crop and camera move (cx, cy, z: start -> end), so the camera of the remake lives here.
Shots with "src": [a, b] play that stretch of the source over the shot (slow motion when b - a < t1 - t0).
Run: python prep.py   (needs numpy, opencv-python; rembg only when a shot uses a "cut" matte)"""
import json, subprocess
from pathlib import Path
import numpy as np, cv2

HERE = Path(__file__).parent
F = json.loads((HERE / "film.json").read_text(encoding="utf-8"))
SRC = HERE / F.get("source", "src/reel.mp4")
OUT = HERE / "frames"; OUT.mkdir(exist_ok=True)
FPS = 12
PW, PH = F["plate"]["w"], F["plate"]["h"]
OW, OH = int(PW * .675) // 2 * 2, int(PH * .675) // 2 * 2      # the filter samples ~3 px cells; 2/3 size is plenty
ASP = OW / OH
SHOTS = F["shots"]
TC = F.get("title") or {}
FREEZE = (TC["freeze"], TC["end"]) if TC else None             # hold one frame under the carved title


def ease(u, mode):
    u = min(1, max(0, u))
    if mode == "snap":
        return 1 - (1 - min(1, u / .12)) ** 3      # snap in the first 12 % of the shot, then hold
    return u * u * (3 - 2 * u)


def probe():
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height",
                        "-of", "json", str(SRC)], capture_output=True, text=True)
    s = json.loads(p.stdout)["streams"][0]
    return s["width"], s["height"]


def decode(fps, t0=None, dur=None):
    W, H = probe()
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", str(t0), "-t", str(dur)] if t0 is not None else []) + \
          ["-i", str(SRC), "-vf", f"fps={fps}", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    n = len(raw) // (W * H * 3)
    return np.frombuffer(raw, np.uint8)[: n * W * H * 3].reshape(n, H, W, 3), W, H


def unsub(img, band=(.84, .975)):
    """inpaint burned-in white subtitles in the bottom band of the source, so they don't get carved."""
    H, W = img.shape[:2]
    y0, y1 = int(H * band[0]), int(H * band[1])
    hsv = cv2.cvtColor(img[y0:y1], cv2.COLOR_BGR2HSV)
    m = ((hsv[..., 2] > 150) & (hsv[..., 1] < 90)).astype(np.uint8) * 255
    m = cv2.dilate(m, np.ones((5, 5), np.uint8), iterations=2)
    full = np.zeros((H, W), np.uint8); full[y0:y1] = m
    return cv2.inpaint(img, full, 6, cv2.INPAINT_TELEA)


CL = cv2.createCLAHE(clipLimit=2.6, tileGridSize=(4, 6))
def tonemap(img):
    """woodcut wants a value-planned image: local contrast (CLAHE) on lightness, mids lifted, colour kept.
    Without this, dim footage carves to black and faces vanish."""
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l = np.clip(CL.apply(lab[..., 0]).astype(np.float32) / 255, 0, 1) ** .72
    lab[..., 0] = (l * 255).astype(np.uint8)
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


RB = None
def matte(img, kind):
    """subject alpha 0..255. 'cut' = rembg cut-out; 'fire' = bright saturated flame; 'cut+fire' = both."""
    global RB
    def fire():
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV).astype(np.float32)          # OpenCV hue 0..180
        f = np.clip((hsv[..., 2] - 140) / 60, 0, 1) * np.clip((hsv[..., 1] - 110) / 70, 0, 1) \
            * np.clip(1 - np.abs(hsv[..., 0] - 20) / 17, 0, 1)
        f = np.maximum(f * 1.6, np.clip((hsv[..., 2] - 225) / 25, 0, 1))      # the white-hot core is fire too
        f = (np.clip(f, 0, 1) * 255).astype(np.uint8)
        f = cv2.morphologyEx(f, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        return cv2.morphologyEx(f, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    if kind == "fire":
        a = fire()
    else:
        if RB is None:
            from rembg import new_session
            RB = new_session("isnet-general-use")
        from rembg import remove
        a = np.asarray(remove(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), session=RB, only_mask=True)).astype(np.float32)
        a = (np.clip((a - 25) / 120, 0, 1) * 255).astype(np.uint8)              # firm up weak, half-sure edges
        if kind == "cut+fire":
            a = np.maximum(a, fire())
    return cv2.GaussianBlur(a, (5, 5), 0)


def halo(a):
    """the white knife line that separates a black figure from black wood."""
    b = (a > 110).astype(np.uint8) * 255
    el = lambda k: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
    ring = cv2.dilate(b, el(9)) & ~cv2.dilate(b, el(3))
    return cv2.GaussianBlur(ring, (3, 3), 0)


frames, W, H = decode(FPS)
srcs = [s["src"] for s in SHOTS if s.get("src")]
if srcs:                                                     # slowed shots sample the source at 24 fps
    S0 = max(0, min(a for a, _ in srcs) - .2); S1 = max(b for _, b in srcs) + .2
    frames24, _, _ = decode(24, S0, S1 - S0)
N = int(round(F["duration"] * FPS))
MT = {}
for n in range(N):
    t = n / FPS
    s = next((s for s in SHOTS if s["t0"] <= t < s["t1"]), SHOTS[-1])
    t0, t1 = s["t0"], s["t1"]
    if s.get("src"):
        a0, a1 = s["src"]; ts = a0 + (t - t0) / (t1 - t0) * (a1 - a0)
        src = frames24[min(len(frames24) - 1, int(round((ts - S0) * 24)))].copy()
    else:
        ts = FREEZE[0] if FREEZE and FREEZE[0] <= t < FREEZE[1] else t
        src = frames[min(len(frames) - 1, int(round(ts * FPS)))].copy()
    if s.get("unsub"):
        src = unsub(src)
    u = ease((t - t0) / (t1 - t0), s.get("move", "lin"))
    lerp = lambda k, d: (s.get(k) or [d, d])[0] + ((s.get(k) or [d, d])[1] - (s.get(k) or [d, d])[0]) * u
    z, cx, cy = lerp("z", 1), lerp("cx", .5), lerp("cy", .5)
    ch = H / z; cw = ch * ASP
    if cw > W:                                               # plate wider than the source at this zoom: fit width
        cw = W / z; ch = cw / ASP
    x0 = min(max(cx * W - cw / 2, 0), W - cw); y0 = min(max(cy * H - ch / 2, 0), H - ch)
    M = np.float32([[OW / cw, 0, -x0 * OW / cw], [0, OH / ch, -y0 * OH / ch]])
    out = cv2.warpAffine(src, M, (OW, OH), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    if s.get("matte") in ("cut", "fire", "cut+fire"):
        # cut out on the WHOLE source frame (the model needs context around the subject), then crop like the picture
        full = matte(src, s["matte"])
        MT[n] = (s["id"], cv2.warpAffine(full, M, (OW, OH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT))
    cv2.imwrite(str(OUT / f"f{n:04d}.jpg"), tonemap(out), [cv2.IMWRITE_JPEG_QUALITY, 92])

# smooth each matte with its neighbours in the same shot (no flicker), then cut the halo from it
for n, (sid, a) in MT.items():
    nb = [MT[k][1].astype(np.float32) for k in (n - 1, n, n + 1) if k in MT and MT[k][0] == sid]
    a = (sum(nb) / len(nb)).astype(np.uint8)
    cv2.imwrite(str(OUT / f"m{n:04d}.png"), a); cv2.imwrite(str(OUT / f"h{n:04d}.png"), halo(a))

(HERE / "frames.json").write_text(json.dumps({"fps": FPS, "n": N, "w": OW, "h": OH,
    "shots": [{"id": s["id"], "t0": s["t0"], "t1": s["t1"], "matte": s.get("matte") in ("cut", "fire", "cut+fire")} for s in SHOTS]}, indent=1))
print("frames", N, "mattes", len(MT))
