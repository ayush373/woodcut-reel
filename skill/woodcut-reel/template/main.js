// Woodcut reel remake (1080x1920, 24 fps), driven by film.json.
// Every plate is a frame of the source reel re-carved by the woodcut filter on twos; shots with a matte carve only
// their subject on plain black wood; "carved-fire" shots draw a hand-carved fire instead of filtering footage.
import * as WC from './engine/index.js';
import { clamp, seg, eio } from '/core/lib.js';
import { curl, peelState } from './trans.js';

const F = await (await fetch('film.json')).json();
const W = 1080, H = 1920, PX = F.plate.x, PY = F.plate.y, PW = F.plate.w, PH = F.plate.h;   // the margin never moves
const PLATE = F.colour || '#D9631E';                                                        // the one colour
const LOOK = Object.fromEntries(F.shots.map(s => [s.id, s]));
const TC = F.title || null;
const SUBS = F.subs || [];
const HOOK = F.hook || null;
const cv = document.getElementById('cv'), g = cv.getContext('2d');

let META, IMG = [], LEV = {}, MAT = {}, HAL = {}, tmp, tc, P, mask, m, plate, pc, small, sc, A, B;
async function init() {
  await document.fonts.load('400 60px "IM Fell English"'); await document.fonts.load('400 60px "IM Fell English SC"');
  META = await (await fetch('frames.json')).json();
  IMG = await Promise.all(Array.from({ length: META.n }, async (_, i) => { const im = new Image(); im.src = `frames/f${String(i).padStart(4, '0')}.jpg`; await im.decode(); return im; }));
  // subject mattes: alpha canvases (subject, and the white knife halo)
  const toAlpha = async (src, white) => { const im = new Image(); im.src = src; await im.decode(); const [c, x] = WC.canvas(im.width, im.height); x.drawImage(im, 0, 0); const id = x.getImageData(0, 0, im.width, im.height), d = id.data; for (let i = 0; i < d.length; i += 4) { d[i + 3] = d[i]; d[i] = d[i + 1] = d[i + 2] = white ? 255 : 0; } x.putImageData(id, 0, 0); return c; };
  for (const s of META.shots) if (s.matte) for (let n = Math.ceil(s.t0 * META.fps - 1e-6); n < Math.min(META.n, Math.ceil(s.t1 * META.fps - 1e-6)); n++) {
    const k = String(n).padStart(4, '0'); MAT[n] = await toAlpha(`frames/m${k}.png`, false); HAL[n] = await toAlpha(`frames/h${k}.png`, true);
  }
  [tmp, tc] = WC.canvas(W, H);
  P = WC.makePrinter(W, H);
  [mask, m] = WC.canvas(W, H); [plate, pc] = WC.canvas(W, H); [small, sc] = WC.canvas(160, 90);
  A = WC.canvas(W, H); B = WC.canvas(W, H);
  // per-shot levels from the shot's middle frame, so dark plates still carve
  const [, lx] = WC.canvas(160, 90);
  for (const s of META.shots) {
    const n = Math.min(META.n - 1, Math.round((s.t0 + s.t1) / 2 * META.fps));
    lx.drawImage(IMG[n], 0, 0, 160, 90); const d = lx.getImageData(0, 0, 160, 90).data, L = [];
    for (let i = 0; i < d.length; i += 4) L.push((.2126 * d[i] + .7152 * d[i + 1] + .0722 * d[i + 2]) / 255);
    L.sort((a, b) => a - b); const q = p => L[Math.floor(p * (L.length - 1))];
    LEV[s.id] = { black: q(.04) + .01, white: Math.max(q(.97), q(.04) + .25) };
  }
}

const shotAt = t => META.shots.find(s => t >= s.t0 && t < s.t1) || META.shots[META.shots.length - 1];
let cacheN = -1, cacheS = null;
function cuts(n, s, t) {
  const L = LOOK[s.id], rv = L.reveal ? (typeof L.reveal === 'number' ? L.reveal : .75) : 0;
  if (n === cacheN && !(rv && t < s.t0 + rv + .3)) return cacheS;
  const lv = LEV[s.id];
  const rev = rv ? { t0: s.t0, t1: s.t0 + rv, mode: 'light', speed: 2400 } : null;     // carved in, light first
  cacheS = WC.woodcutFilter(IMG[n], { rect: [PX, PY, PW, PH], sp: L.sp ?? 6, black: lv.black, white: lv.white, gamma: L.gm ?? .9, a0: L.a0, coh: L.coh, seed: 7, reveal: rev }).strokes;
  cacheN = n; return cacheS;
}

// warm saturated regions of the source frame (saffron, flame) -> colour plate density
function colourPlate(n, gain, cs = .32, cvv = .28) {
  pc.clearRect(0, 0, W, H); if (!(gain > 0)) return;
  sc.clearRect(0, 0, 160, 90); sc.drawImage(IMG[n], 0, 0, 160, 90);
  const id = sc.getImageData(0, 0, 160, 90), d = id.data;
  for (let i = 0; i < d.length; i += 4) {
    const r = d[i] / 255, gg = d[i + 1] / 255, b = d[i + 2] / 255, mx = Math.max(r, gg, b), mn = Math.min(r, gg, b), c = mx - mn;
    let h = 0; if (c > 1e-3) { if (mx === r) h = ((gg - b) / c + 6) % 6; else if (mx === gg) h = (b - r) / c + 2; else h = (r - gg) / c + 4; } h *= 60;
    const sat = mx > 0 ? c / mx : 0;
    const a = clamp((sat - cs) / .25) * clamp((mx - cvv) / .25) * clamp(1 - Math.abs(h - 36) / 28) * 1.6;
    d[i] = d[i + 1] = d[i + 2] = 0; d[i + 3] = 255 * clamp(a * gain);
  }
  sc.putImageData(id, 0, 0);
  pc.imageSmoothingEnabled = true; pc.filter = 'blur(6px)'; pc.drawImage(small, PX, PY, PW, PH); pc.filter = 'none';
}

// letterpress lines: ink, with *key words* printed in the colour plate a size up
function printLines(text, a, { cap, key, maxw, y1, y2, step }) {
  const toks = []; text.split(/(\*[^*]+\*)/).filter(Boolean).forEach(p => {
    const k = p.startsWith('*'); (k ? [p.slice(1, -1)] : p.split(' ')).forEach(w => w && toks.push({ w, key: k }));
  });
  const font = k => `400 ${k ? key : cap}px "IM Fell English"`;
  m.save(); const sp = (m.font = font(false), m.measureText(' ').width);
  toks.forEach(o => { m.font = font(o.key); o.wd = m.measureText(o.w).width; });
  const lines = [[]]; let lw = 0;
  for (const o of toks) { const add = (lines.at(-1).length ? sp : 0) + o.wd; if (lw + add > maxw && lines.at(-1).length) { lines.push([o]); lw = o.wd; } else { lines.at(-1).push(o); lw += add; } }
  const y0 = lines.length > 1 ? y2 : y1;
  m.textAlign = 'left'; pc.save(); pc.textAlign = 'left';
  lines.forEach((ln, i) => {
    const tw = ln.reduce((q, o, j) => q + o.wd + (j ? sp : 0), 0); let x = W / 2 - tw / 2; const y = y0 + i * step;
    for (const o of ln) {
      if (o.key) { pc.globalAlpha = a; pc.fillStyle = '#000'; pc.font = font(true); pc.fillText(o.w, x, y); }
      else { m.globalAlpha = a; m.fillStyle = '#000'; m.font = font(false); m.fillText(o.w, x, y); }
      x += o.wd + sp;
    }
  });
  pc.restore(); m.restore();
}
// captions sit under the plate; hook and imprint above it (all inside the IG/FB/Shorts safe zone)
function caption(t) {
  const s = SUBS.find(s => t >= s.t0 && t < s.t1); if (!s) return;
  const a = Math.min(seg(t, s.t0, s.t0 + .1), 1 - seg(t, s.t1 - .15, s.t1));
  printLines(s.text, a, { cap: 50, key: 60, maxw: PW - 20, y1: PY + PH + 68, y2: PY + PH + 44, step: 56 });
}
function hook(t) {
  if (!HOOK || t >= HOOK.t1) return;
  printLines(HOOK.text, 1 - seg(t, HOOK.t1 - .2, HOOK.t1), { cap: 60, key: 72, maxw: PW, y1: PY - 78, y2: PY - 112, step: 72 });
}
let CUR_T = 0;
function imprint() {
  if (!F.imprint) return;
  const a = HOOK ? seg(CUR_T, HOOK.t1, HOOK.t1 + .2) : 1; if (a <= 0) return;
  m.save(); m.globalAlpha = a; m.fillStyle = '#000'; m.textAlign = 'center'; m.font = '400 30px "IM Fell English SC"';
  if ('letterSpacing' in m) m.letterSpacing = '6px';
  m.fillText(F.imprint, W / 2, PY - 46); m.fillRect(W / 2 - 40, PY - 90, 80, 2); m.restore();
}

// the plate for time t onto the mask (+ colour plate)
function carvePlate(t, n, s, opts = {}) {
  m.setTransform(1, 0, 0, 1, 0, 0);
  m.fillStyle = '#fff'; m.fillRect(0, 0, W, H);                       // paper (white = nothing to print)
  const mis = opts.mis || [0, 0];
  m.translate(mis[0], mis[1]);
  m.fillStyle = '#000'; m.fillRect(PX, PY, PW, PH);                    // the uncut block
  if (LOOK[s.id].matte === 'carved-fire' && !opts.blank) { m.setTransform(1, 0, 0, 1, 0, 0); carvedFire(t, s, mis); return; }
  const mt = !opts.blank && MAT[n];
  if (!opts.blank && !mt) WC.drawStrokes(m, cuts(n, s, t), { t });
  if (mt) {
    // one subject per plate: carve only inside its matte, keep the rest plain black wood, cut a knife line around it
    tc.setTransform(1, 0, 0, 1, 0, 0); tc.globalCompositeOperation = 'source-over'; tc.clearRect(0, 0, W, H);
    tc.fillStyle = '#000'; tc.fillRect(PX, PY, PW, PH); WC.drawStrokes(tc, cuts(n, s, t), { t });
    tc.globalCompositeOperation = 'destination-in'; tc.drawImage(mt, PX, PY, PW, PH); tc.globalCompositeOperation = 'source-over';
    m.drawImage(tmp, 0, 0); m.drawImage(HAL[n], PX, PY, PW, PH);
  }
  m.setTransform(1, 0, 0, 1, 0, 0);
  const L = LOOK[s.id];
  if (!opts.blank) colourPlate(n, opts.gain ?? L.col ?? 0, L.cs, L.cv); else pc.clearRect(0, 0, W, H);
  if (mt) { pc.globalCompositeOperation = 'destination-in'; pc.drawImage(mt, PX + mis[0], PY + mis[1], PW, PH); pc.globalCompositeOperation = 'source-over'; }
}

// a fire, hand-carved: logs left as black wood with knife-line edges, flame tongues cut out of the block and
// printed in the colour, sparks as stab cuts. Fire boils on twos (re-cut every 1/12 s), as the style allows.
// Filmed flames are shapeless blobs once carved; this reads as fire at a glance.
function carvedFire(t, s, mis) {
  const tq = Math.floor(t * 12) / 12, u = (t - s.t0) / (s.t1 - s.t0), sz = (PW / 760) * 1.25, k = sz * (1 + .1 * eio(clamp(u)));
  const cx = PX + PW * .5 + mis[0], base = PY + PH * .74 + mis[1];
  const X = x => cx + (x - cx) * k, Y = y => base + (y - base) * k;
  const R = a => { const x = Math.sin(a * 127.1 + 3.7) * 43758.5453; return x - Math.floor(x); };
  pc.clearRect(0, 0, W, H);
  m.save(); m.beginPath(); m.rect(PX, PY, PW, PH); m.clip();
  const N = 9, tongues = [];
  for (let i = 0; i < N; i++) {
    const f = (i + .5) / N, x0 = cx + (f - .5) * 470 + (R(i) - .5) * 30;
    const peak = Math.pow(Math.sin(f * Math.PI), .7), hh = (105 + 175 * peak * (.75 + .5 * R(i + 9))) * (1 + .2 * Math.sin(tq * 8.3 + i * 2.1) + .1 * Math.sin(tq * 21 + i * 4));
    const sway = Math.sin(tq * 4.7 + i * 1.7) * 22 + Math.sin(tq * 12.5 + i) * 8, lean = (.5 - f) * 70;
    const nb = 2 + Math.round(peak * 2);
    for (let j = -nb; j <= nb; j++) {
      const off = j * 10, h = hh * (1 - Math.abs(j) / (nb + 1) * .55), path = [];
      for (let q = 0; q <= 18; q++) { const v = q / 18; path.push([X(x0 + off * (1 - v * .8) + (sway + lean) * v * v + Math.sin(v * 7 + tq * 10 + i + j * .7) * 9 * v), Y(base - h * v)]); }
      const w0 = (Math.abs(j) === nb ? 5 : 8.5) * k;
      tongues.push(WC.mkStroke(path, path.map((_, q) => w0 * Math.pow(1 - q / 18, .9) + .5), { kind: 'u', seed: i * 31 + j + Math.floor(tq * 12) * 7, chip: .2 }));
    }
  }
  WC.drawStrokes(m, tongues, { color: '#fff' });
  WC.drawStrokes(pc, tongues, { color: '#000' });
  const logs = [[-250, 4, 500, 4, -.05], [-210, 34, 430, 5, .07], [-265, 64, 530, 6, -.03]];
  for (const [x0, y0, len, sd, a] of logs) {
    const p = [[X(cx + x0), Y(base + y0)], [X(cx + x0 + len * Math.cos(a)), Y(base + y0 + len * Math.sin(a))]];
    const th = 28 * k, nx = -Math.sin(a) * th / 2, ny = Math.cos(a) * th / 2;
    const poly = [[p[0][0] + nx, p[0][1] + ny], [p[1][0] + nx, p[1][1] + ny], [p[1][0] - nx, p[1][1] - ny], [p[0][0] - nx, p[0][1] - ny]];
    WC.fillPoly(m, [WC.offsetPoly(poly, 5)], '#000');
    pc.save(); pc.globalCompositeOperation = 'destination-out'; WC.fillPoly(pc, [WC.offsetPoly(poly, 5)], '#000'); pc.restore();
    WC.drawStrokes(m, WC.cutAlong(poly, { closed: true, w: 3.2 * k, kind: 'k', seed: sd, seg: [50, 160] }), { color: '#fff' });
    WC.drawStrokes(m, WC.cutAlong([[p[0][0] + 20, p[0][1] - ny * .3], [p[1][0] - 20, p[1][1] - ny * .3]], { w: 4.5 * k, kind: 'v', seed: sd + 9, seg: [30, 80], gap: [10, 26] }), { color: '#fff' });
  }
  const pts = []; for (let i = 0; i < 24; i++) { const life = (tq * .7 + R(i)) % 1; pts.push([X(cx + (R(i + 50) - .5) * 420 + Math.sin(life * 7 + i) * 30), Y(base - 160 - life * 260), 3.5 * k * (1 - life * .6)]); }
  const fl = WC.flecks(pts, { seed: Math.floor(tq * 12), angle: -1.4 });
  WC.drawStrokes(m, fl, { color: '#fff' }); WC.drawStrokes(pc, fl, { color: '#000' });
  m.restore();
}

// the title: a black panel cut back into the plate, the words carved out of it, the colour in the letters
function title(t) {
  const a = clamp(seg(t, TC.block, TC.block + .06));
  const y = PY + Math.round(PH * .59), h = 250, big = TC.size ?? 104;
  m.fillStyle = `rgba(0,0,0,${a})`; m.fillRect(PX, y, PW, h);
  for (const c of [m, pc]) {
    c.save(); c.fillStyle = c === m ? '#fff' : '#000'; c.textAlign = 'center'; c.globalAlpha = a;
    if (TC.small) { c.font = '400 54px "IM Fell English SC"'; if ('letterSpacing' in c) c.letterSpacing = '12px'; c.fillText(TC.small, W / 2 + 6, y + 80); }
    c.font = `400 ${big}px "IM Fell English SC"`; if ('letterSpacing' in c) c.letterSpacing = '4px'; c.fillText(TC.big, W / 2 + 2, y + (TC.small ? 205 : 160));
    c.restore();
  }
}

function frame(t) {
  CUR_T = t;
  const s = shotAt(t);
  // keep the source frame inside this shot: cuts don't fall on the 1/12 s grid (else a stray frame at the cut)
  const n = clamp(Math.floor(t * META.fps + 1e-6), Math.ceil(s.t0 * META.fps - 1e-6), Math.min(META.n - 1, Math.ceil(s.t1 * META.fps - 1e-6) - 1));
  const fresh = t - s.t0 < 2 / 24 && s.t0 > 0;                       // a hard cut is a new impression
  g.setTransform(1, 0, 0, 1, 0, 0);

  if (TC && t >= TC.block && t < TC.end) {
    // carved mirrored in the inked block -> the sheet is pulled and reads true -> peeled off onto uncut wood
    carvePlate(t, n, s, { gain: 0 }); title(t); imprint();
    if (t < TC.print) {
      const out = P.render(mask, plate, { mode: 'block', seed: 3, inkSeed: 9, sheen: .04 });
      g.save(); g.translate(W, 0); g.scale(-1, 1); g.drawImage(out, 0, 0); g.restore();
      return;
    }
    const pr = P.render(mask, plate, { seed: 3, inkSeed: 41, plate: PLATE, reg: [3, 2] });
    if (t < TC.peel) { g.drawImage(pr, 0, 0); return; }
    const u = seg(t, TC.peel, TC.peel + .45);                          // the peel ends well before the next cut
    if (u >= 1) { carvePlate(t, n, s, { blank: true }); imprint(); g.drawImage(P.render(mask, plate, { seed: 5, inkSeed: 77, plate: PLATE }), 0, 0); return; }
    A[1].drawImage(pr, 0, 0);
    B[1].save(); B[1].setTransform(-1, 0, 0, 1, W, 0); B[1].drawImage(pr, 0, 0); B[1].restore();
    B[1].fillStyle = 'rgba(239,232,216,.82)'; B[1].fillRect(0, 0, W, H);    // the back of the sheet: show-through
    carvePlate(t, n, s, { blank: true }); imprint();
    g.drawImage(P.render(mask, plate, { seed: 5, inkSeed: 77, plate: PLATE }), 0, 0);
    const { xf, r } = peelState(u);
    curl(g, A[0], B[0], xf, r);
    return;
  }

  carvePlate(t, n, s, { mis: fresh ? [6, -4] : [0, 0] });
  caption(t); hook(t); imprint();
  g.drawImage(P.render(mask, plate, { seed: 3, inkSeed: n, plate: PLATE, reg: fresh ? [9, 5] : [3, 2] }), 0, 0);
}

await init();
window.DUR = F.duration;
window.EV = [];
window.SUBS = SUBS.map(s => ({ ...s, text: s.text.replace(/\*/g, '') }));
window.TEXTS = t => {
  const out = []; const s = SUBS.find(s => t >= s.t0 && t < s.t1);
  if (HOOK && t < HOOK.t1 - .2) out.push({ id: 'hook', text: HOOK.text.replace(/\*/g, ''), x0: PX, y0: PY - 170, x1: PX + PW, y1: PY - 20 });
  if (s) out.push({ id: 'sub', text: s.text.replace(/\*/g, ''), x0: PX, y0: PY + PH + 5, x1: PX + PW, y1: PY + PH + 120, pass: true });   // timed by the .srt
  if (TC && t >= TC.print && t < TC.peel) out.push({ id: 'title', text: `${TC.small || ''} ${TC.big}`.trim(), x0: PX, y0: PY + PH * .59, x1: PX + PW, y1: PY + PH * .59 + 250, pass: true });
  return out;
};
window.render = t => frame(t);
window.READY = true;
