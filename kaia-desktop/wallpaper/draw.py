#!/usr/bin/env python3
"""The KAIA wallpapers: one flat colour behind the widgets, and a piece of
light art in the middle, like a logo.

Each design is drawn as light (millions of points of thin line, summed, tone
mapped, given a glow) and laid on the flat colour. The light is cut to nothing
before it reaches a widget, so the panels always sit on the plain colour:

  left monitor   centred in the gap between the two widget columns
                 (x 544-1328, y 16-1024), at full strength
  right monitor  centred in the IRC frame (16,16 1312x1040), larger and dim,
                 so irssi's text stays easy to read over it

    ~/github/Kaiacord/venv/bin/python3 draw.py [OUT_DIR] [DESIGN ...]

Writes <design>-left.png and <design>-right.png (1920x1080) for each design
(default: all) into OUT_DIR (default: ~/Pictures/KAIA Wallpapers). Needs
numpy, scipy and Pillow; the same seeds draw the same pictures.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

W, H = 1920, 1080
BG = np.array([10, 13, 24]) / 255.0          # the flat colour: a deep navy

# Kaia's palette (common/Theme.js), as a loop for colouring by angle or time.
HEX = ["#00f0ff", "#3dff8a", "#3fd4e8", "#a259ff", "#ff2fd1", "#a259ff", "#00f0ff"]
STOPS = np.array([[int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)] for h in HEX])

# Where the art goes, and how far its light may reach.
LEFT = dict(cx=936, cy=520, scale=1.0, gain=1.0, reach=388)
RIGHT = dict(cx=672, cy=536, scale=1.22, gain=0.6, reach=600)


def palette(u: np.ndarray) -> np.ndarray:
    """Colours along the loop for u (wraps at 1)."""
    u = np.mod(u, 1.0) * (len(STOPS) - 1)
    i = np.minimum(u.astype(int), len(STOPS) - 2)
    f = (u - i)[..., None]
    return STOPS[i] * (1 - f) + STOPS[i + 1] * f


class Light:
    """An additive light buffer that points are splatted into (bilinear)."""

    def __init__(self):
        self.buf = np.zeros((H * W, 3), np.float64)

    def add(self, x, y, col, w):
        x = np.asarray(x, float); y = np.asarray(y, float)
        w = np.broadcast_to(np.asarray(w, float), x.shape).ravel()
        x = x.ravel(); y = y.ravel()
        col = np.reshape(col, (-1, 3))
        if col.shape[0] == 1:
            col = np.broadcast_to(col, (x.size, 3))
        x0 = np.floor(x).astype(np.int64); y0 = np.floor(y).astype(np.int64)
        fx = x - x0; fy = y - y0
        for dx, dy, k in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            xi = x0 + dx; yi = y0 + dy
            ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
            idx = yi[ok] * W + xi[ok]
            kw = (k * w)[ok]
            for c in range(3):
                self.buf[:, c] += np.bincount(idx, weights=kw * col[ok, c], minlength=H * W)

    def curve(self, x, y, col, w=1.0):
        """A line through the points, sampled about every half pixel."""
        x = np.asarray(x, float); y = np.asarray(y, float)
        seg = np.hypot(np.diff(x), np.diff(y))
        n = np.maximum(1, np.ceil(seg / 0.5).astype(int))
        t = np.concatenate([np.arange(k) / k for k in n])
        i = np.repeat(np.arange(len(seg)), n)
        xs = x[i] + (x[i + 1] - x[i]) * t
        ys = y[i] + (y[i + 1] - y[i]) * t
        col = np.reshape(col, (-1, 3))
        cs = col[np.minimum(i, len(col) - 1)] if len(col) > 1 else col
        self.add(xs, ys, cs, w)

    def finish(self, exposure: float, glow=(0.55, 0.3)) -> np.ndarray:
        """Tone-mapped light, 0..1, with a soft glow; hue kept as it compresses."""
        img = self.buf.reshape(H, W, 3)
        ref = np.percentile(img.max(axis=2)[img.max(axis=2) > 0], 99.6)
        img = img / max(ref, 1e-9) * exposure
        lum = img.max(axis=2, keepdims=True)
        img = img * np.where(lum > 0, (1 - np.exp(-1.7 * lum)) / np.maximum(lum, 1e-9), 0)
        g1 = np.stack([gaussian_filter(img[..., c], 7) for c in range(3)], -1)
        g2 = np.stack([gaussian_filter(img[..., c], 28) for c in range(3)], -1)
        return img + glow[0] * g1 + glow[1] * g2


def ring(L, cx, cy, r, a0=0.0, a1=2 * np.pi, w=1.0, hue=None, col=None, wobble=None):
    n = max(64, int(abs(a1 - a0) * r * 2.2))
    a = np.linspace(a0, a1, n)
    rr = r * (1 + (wobble(a) if wobble else 0))
    c = palette(a / (2 * np.pi) + (hue or 0)) if col is None else np.array([col])
    L.curve(cx + rr * np.cos(a), cy + rr * np.sin(a), c, w)


# ── the designs: each draws into L around (cx, cy) at size R ─────────────

def iris(L, cx, cy, R, rng):
    """A cybernetic eye: fibres from the pupil out, a ragged collarette, HUD ticks."""
    n, m = 2600, 320
    th0 = rng.uniform(0, 2 * np.pi, n); ph = rng.uniform(0, 2 * np.pi, n); amp = rng.uniform(0.03, 0.15, n)
    s = np.linspace(0, 1, m)[None, :]
    r = R * (0.30 + 0.68 * s)
    th = th0[:, None] + amp[:, None] * np.sin(2 * np.pi * s + ph[:, None]) * s + 0.22 * s
    w = (1 - s) ** 0.8 * rng.uniform(0.3, 1.0, n)[:, None] * 0.5
    col = palette(th0[:, None] / (2 * np.pi) + 0.1 * s)
    L.add(cx + r * np.cos(th), cy + r * np.sin(th), col.reshape(-1, 3), w)
    ring(L, cx, cy, 0.47 * R, w=2.2, wobble=lambda a: 0.035 * np.sin(29 * a) + 0.02 * np.sin(71 * a + 1))
    ring(L, cx, cy, 0.30 * R, w=2.5, col=(1.0, 0.35, 0.9))
    ring(L, cx, cy, R, w=1.8, hue=0.3)
    for k in range(144):
        a = k / 144 * 2 * np.pi
        r1 = R * (1.16 if k % 12 == 0 else 1.11)
        L.curve(cx + np.array([1.07 * R, r1]) * np.cos(a), cy + np.array([1.07 * R, r1]) * np.sin(a), palette(np.array([k / 144])), 1.4)
    for a0 in (0.2, 2.3, 4.4):
        ring(L, cx, cy, 1.22 * R, a0, a0 + 0.9, w=1.6, hue=0.5)


def mandala(L, cx, cy, R, rng):
    """Spirograph lace: two hypotrochoids, eleven- and six-fold, round an open centre."""
    for k, l, turns, hue, w in ((11 / 29, 0.85, 11, 0.0, 0.9), (6 / 17, 0.35, 6, 0.5, 1.2)):
        t = np.linspace(0, 2 * np.pi * turns, 160000)
        x = (1 - k) * np.cos(t) + l * k * np.cos((1 - k) / k * t)
        y = (1 - k) * np.sin(t) - l * k * np.sin((1 - k) / k * t)
        L.curve(cx + R * x, cy + R * y, palette(t / t[-1] * 2 + hue), w)
    ring(L, cx, cy, 0.215 * R, w=1.6, hue=0.3)


def knot(L, cx, cy, R, rng):
    """A (3, 7) torus knot drawn as a neon tube, its front brighter than its back."""
    p, q = 3, 7
    f = np.linspace(0, 2 * np.pi, 36000)
    r = np.cos(q * f) + 2.3
    C = np.stack([r * np.cos(p * f), r * np.sin(p * f), -1.1 * np.sin(q * f)], 1)
    T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True)
    N = np.cross(T, [0, 0, 1.0]); N /= np.linalg.norm(N, axis=1, keepdims=True)
    B = np.cross(T, N)
    rx, ry = 0.62, 0.18
    Rx = np.array([[1, 0, 0], [0, np.cos(rx), -np.sin(rx)], [0, np.sin(rx), np.cos(rx)]])
    Ry = np.array([[np.cos(ry), 0, np.sin(ry)], [0, 1, 0], [-np.sin(ry), 0, np.cos(ry)]])
    M = Ry @ Rx
    k = R / 3.45
    col = palette(f / (2 * np.pi) * 2)
    for j, al in enumerate(np.linspace(0, 2 * np.pi, 26, endpoint=False)):
        P = (C + 0.26 * (np.cos(al) * N[:] + np.sin(al) * B)) @ M.T
        depth = (P[:, 2] - P[:, 2].min()) / np.ptp(P[:, 2])
        L.add(cx + k * P[:, 0], cy + k * P[:, 1], col, (0.25 + 0.75 * depth) * 0.5)
    P = C @ M.T
    depth = (P[:, 2] - P[:, 2].min()) / np.ptp(P[:, 2])
    L.add(cx + k * P[:, 0], cy + k * P[:, 1], 0.6 + 0.4 * col, (0.3 + 0.7 * depth) * 2.2)


def sigil(L, cx, cy, R, rng):
    """A HUD emblem: rings, broken arcs, a ring of data, circuit traces, a hex core."""
    ring(L, cx, cy, R, w=1.6, hue=0.0)
    for k in range(60):                                   # dashed ring
        a = k / 60 * 2 * np.pi
        ring(L, cx, cy, 0.93 * R, a, a + 0.07, w=1.6, hue=0.15)
    for k in range(240):                                  # ticks
        a = k / 240 * 2 * np.pi
        r1 = 0.80 * R + (0.05 * R if k % 10 == 0 else 0.025 * R)
        L.curve(cx + np.array([0.80 * R, r1]) * np.cos(a), cy + np.array([0.80 * R, r1]) * np.sin(a), palette(np.array([k / 240 + 0.3])), 1.0)
    bits = rng.random((4, 128)) < 0.5                     # a ring of data: four tracks of bits
    for tr in range(4):
        rr = 0.86 * R + tr * 0.017 * R
        for k in np.nonzero(bits[tr])[0]:
            a = k / 128 * 2 * np.pi
            ring(L, cx, cy, rr, a, a + 2 * np.pi / 128 * 0.6, w=2.0, hue=0.55 + tr * 0.05)
    for a0, span, hue in ((0.3, 1.3, 0.25), (2.4, 0.9, 0.6), (4.0, 1.6, 0.0)):   # broken arcs
        for dr in np.linspace(-0.012, 0.012, 5):
            ring(L, cx, cy, (0.70 + dr) * R, a0, a0 + span, w=1.2, hue=hue)
    for k in range(24):                                   # circuit traces, with a jog and a node
        a = k / 24 * 2 * np.pi + 0.06
        r0, r1, r2 = 0.46 * R, 0.55 * R, 0.66 * R
        a1 = a + (0.08 if k % 2 else -0.08)
        xs = [cx + r0 * np.cos(a), cx + r1 * np.cos(a), cx + r2 * np.cos(a1)]
        ys = [cy + r0 * np.sin(a), cy + r1 * np.sin(a), cy + r2 * np.sin(a1)]
        c = palette(np.array([k / 24 + 0.4]))
        L.curve(xs, ys, c, 1.3)
        ring(L, xs[-1], ys[-1], 0.012 * R, w=2.0, col=c[0])
    for rot, rr, w, hue in ((0.0, 0.42, 2.0, 0.1), (np.pi / 6, 0.36, 1.4, 0.65)):   # hexagon, then a turned one
        a = rot + np.arange(7) / 6 * 2 * np.pi
        L.curve(cx + rr * R * np.cos(a), cy + rr * R * np.sin(a), palette(np.array([hue])), w)
    for k in range(3):                                    # a triangle within
        a = -np.pi / 2 + np.arange(4) / 3 * 2 * np.pi
        L.curve(cx + 0.24 * R * np.cos(a), cy + 0.24 * R * np.sin(a), np.array([[1.0, 0.3, 0.85]]), 1.6)
    ring(L, cx, cy, 0.11 * R, w=3.0, col=(0.6, 1.0, 1.0))
    L.add(np.array([cx]), np.array([cy]), np.array([[0.7, 1.0, 1.0]]), 400.0)


def bloom(L, cx, cy, R, rng):
    """A de Jong attractor: wisps of a few million orbit points, coloured by heading,
    centred and sized on its own extent."""
    a, b, c, d = 1.4, -2.3, 2.4, -2.1
    step = lambda x, y: (np.sin(a * y) - np.cos(b * x), np.sin(c * x) - np.cos(d * y))
    x = rng.uniform(-1, 1, 60000); y = rng.uniform(-1, 1, 60000)
    for _ in range(30):
        x, y = step(x, y)
    mx, my = (x.max() + x.min()) / 2, (y.max() + y.min()) / 2
    k = 2 * R / max(np.ptp(x), np.ptp(y))
    for _ in range(90):
        nx, ny = step(x, y)
        L.add(cx + k * (nx - mx), cy + k * (ny - my), palette(np.arctan2(ny - y, nx - x) / (2 * np.pi)), 0.5)
        x, y = nx, ny


DESIGNS = {"iris": iris, "mandala": mandala, "knot": knot, "sigil": sigil, "bloom": bloom}
EXPOSURE = {"iris": 1.5, "mandala": 1.5, "knot": 1.6, "sigil": 2.6, "bloom": 1.5}
SIZE = {"iris": 300, "mandala": 350, "knot": 350, "sigil": 360, "bloom": 340}


def picture(name: str, place: dict) -> Image.Image:
    L = Light()
    R = SIZE[name] * place["scale"]
    DESIGNS[name](L, place["cx"], place["cy"], R, np.random.default_rng(1999))
    light = L.finish(EXPOSURE[name]) * place["gain"]
    yy, xx = np.mgrid[0:H, 0:W]
    r = np.hypot(xx - place["cx"], yy - place["cy"])
    reach = place["reach"]
    fade = np.clip((reach - r) / (0.12 * reach), 0, 1)
    light = np.clip(light * (fade * fade * (3 - 2 * fade))[..., None], 0, 1)
    out = 1 - (1 - BG) * (1 - light)                     # screen the light onto the flat colour
    return Image.fromarray(np.round(out * 255).astype(np.uint8), "RGB")


def main(argv: list[str]) -> int:
    out = Path(argv[0]).expanduser() if argv else Path.home() / "Pictures" / "KAIA Wallpapers"
    names = argv[1:] or list(DESIGNS)
    out.mkdir(parents=True, exist_ok=True)
    for name in names:
        for side, place in (("left", LEFT), ("right", RIGHT)):
            p = out / f"{name}-{side}.png"
            picture(name, place).save(p, optimize=True)
            print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
