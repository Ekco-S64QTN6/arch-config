#!/usr/bin/env python3
"""KAIA // MAZE: a screensaver after the old 3D maze, walked through Kaia's city.

A maze is built, and the camera walks it with its right hand on the wall until
it finds the way out; then a new maze. The walls are hers: circuit panels and
brick, terminals, windows onto KAIA-opolis in the rain, a penguin, a gear, a
neon sign, and pictures of her. Pixel, her robot cat, wanders the maze too.
Glass polyhedra float in some corridors: walk through one and the world turns
over. On the rooftops the maze is open to the night sky and it rains.

Each monitor shows the same first-person view, 75 degrees across. With
KAIA_MAZE_LAYOUT=span one view spans both monitors instead, 110 degrees across
(KAIA_MAZE_FOV sets either; KAIA_MAZE_PROJECTION=panorama draws every column
the same slice of angle, so nothing stretches at the edges but walls ahead bow).
Frames are drawn on the CPU with numpy (a raycaster: thin walls, floor and sky
cast per pixel, sprites behind a depth buffer) and handed to mpv as raw video,
960x270, scaled 4x.

    maze.py --play               run it now, in mpv (any key, click or Esc ends it)
    maze.py > frames.raw         raw 960x270 rgb24 frames on stdout, in real time
    maze.py --stills 5,60        frames at those seconds, as PNG
    maze.py --out clip.mp4 --seconds 60     a clip, to look at or share
    maze.py --bench 300          how long a frame takes
    maze.py --make-art DIR       recrop art/paintings.webp from the Kaia images in DIR

kaia-maze --watch (watch.py) starts it when the desktop has been left idle.
"""
from __future__ import annotations

import argparse
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "intro"))
from render import CAT, F12, F16, F24, K, sprite  # noqa: E402
from window import ART as INTRO_ART  # noqa: E402

ART = HERE / "art"

W, H = 960, 270             # both monitors, a quarter of 3840x1080
# mirror: one monitor's view, shown on each; span: one view across both.
SPAN = os.environ.get("KAIA_MAZE_LAYOUT", "mirror") == "span"
VW = W if SPAN else W // 2
PANORAMA = os.environ.get("KAIA_MAZE_PROJECTION", "flat") == "panorama"
FOV = math.radians(float(os.environ.get("KAIA_MAZE_FOV", 120 if PANORAMA else 110 if SPAN else 75)))
# A panorama gives every column the same slice of angle (walls ahead bow); flat keeps
# straight lines straight and stretches towards the edges.
FOCAL = VW / FOV if PANORAMA else (VW / 2) / math.tan(FOV / 2)
ROLL_SIZE = 2 * math.ceil(math.hypot(VW, H) / 4) + 2   # a square, at half detail, that covers any roll
WALL_H, EYE = 0.62, 0.31    # a cell is 1 across
BACK = 0.4                  # the eye stands this far behind the middle of the cell, and turns like a head
TS = 128                    # texture size
MOVE_T, TURN_T, FLIP_T = 0.5, 0.42, 1.5
DIRS = ((1, 0), (0, 1), (-1, 0), (0, -1))   # east, south, west, north: +1 turns right

# Her pictures, hung in the maze: (file, crop as fractions of the image).
PAINTINGS = {
    "kaia_54": (0.12, 0.02, 0.88, 0.97), "kaia_18": (0.29, 0.0, 0.71, 0.80),
    "kaia_14": (0.38, 0.05, 0.80, 0.85), "kaia_64": (0.0, 0.08, 1.0, 0.92),
    "kaia_40": (0.08, 0.0, 0.92, 0.70), "kaia_26": (0.29, 0.02, 0.71, 0.80),
    "kaia_59": (0.42, 0.0, 0.86, 0.95), "kaia_29": (0.27, 0.0, 0.78, 0.97),
    "kaia_25": (0.30, 0.0, 0.70, 0.75),
}
PW, PH = 96, 120            # a picture in art/paintings.webp

THEMES = (
    dict(name="ROOFTOP", walls=("brick", "brick", "panel"), floor="grid", ceiling="sky", rain=True),
    dict(name="OFFICE", walls=("panel", "panel", "brick"), floor="carpet", ceiling="lights", rain=False),
    dict(name="CIRCUIT", walls=("panel",), floor="grid", ceiling="sky", rain=False),
)

LEVELS = np.array([31, 63, 31], np.float32)
BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16 + 1 / 32
DITH = np.tile(BAYER4, (H // 4 + 1, W // 4 + 1))[:H, :W, None]


def to565(img: np.ndarray) -> np.ndarray:
    """RGB565 with an ordered dither: a 16-bit framebuffer of the time."""
    q = np.floor(np.clip(img, 0, 255) / 255 * LEVELS + DITH)
    return (np.minimum(q, LEVELS) * (255 / LEVELS)).astype(np.uint8)


def smooth(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


# ═══ Textures ═══════════════════════════════════════════════════════


def mix(a, b, m):
    m = np.asarray(m, np.float32)
    if m.ndim == 2:
        m = m[..., None]
    return a * (1 - m) + np.asarray(b, np.float32) * m


def draw_mask(fn, size=(TS, TS)) -> np.ndarray:
    im = Image.new("L", size)
    fn(ImageDraw.Draw(im))
    return np.asarray(im, np.float32) / 255


def text_on(tex, font, s, x, y, color, cell=(6, 12)):
    m = draw_mask(lambda d: d.text((x, y), s, font=font, fill=255), (tex.shape[1], tex.shape[0]))
    tex[:] = mix(tex, color, m > 0.5)


def tex_panel(rng) -> np.ndarray:
    t = np.empty((TS, TS, 3), np.float32)
    t[:] = K["navy"] * 2.4 + K["cyan"] * 0.03
    t *= 1 + rng.normal(0, 0.05, (TS, TS, 1)).astype(np.float32)
    t[TS // 2:TS // 2 + 1] = K["bg"]
    t[TS // 2 + 1:TS // 2 + 2] = K["faint"]
    for x0 in (0, TS // 2):           # two panels with a bevel
        t[:, x0:x0 + 1] = K["bg"]
        t[:, x0 + 1:x0 + 2] = K["faint"]
    t[0:1] = K["bg"]
    t[1:2] = K["faint"]

    def traces(d):
        for _ in range(11):
            x, y = int(rng.integers(8, TS - 8)), int(rng.integers(8, TS - 8))
            pts = [(x, y)]
            for _ in range(int(rng.integers(2, 4))):
                dx, dy = [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1)][int(rng.integers(6))]
                n = int(rng.integers(8, 30))
                x, y = min(TS - 6, max(5, x + dx * n)), min(TS - 6, max(5, y + dy * n))
                pts.append((x, y))
            d.line(pts, fill=150, width=1)
            for px, py in (pts[0], pts[-1]):
                d.rectangle((px - 1, py - 1, px + 1, py + 1), fill=255)
    m = draw_mask(traces)
    t = mix(t, K["cyanSoft"] * 0.85, m * 0.9)
    for _ in range(4):                 # status lights
        x, y = int(rng.integers(6, TS - 6)), int(rng.integers(6, TS - 6))
        t[y:y + 2, x:x + 2] = K["green"] if rng.random() < 0.6 else K["cyan"]
    for x, y in ((4, 4), (TS // 2 - 6, 4), (4, TS - 6), (TS // 2 - 6, TS - 6),
                 (TS // 2 + 4, 4), (TS - 6, 4), (TS // 2 + 4, TS - 6), (TS - 6, TS - 6)):
        t[y:y + 2, x:x + 2] = K["dim"]
    return t


def tex_brick(rng) -> np.ndarray:
    t = np.empty((TS, TS, 3), np.float32)
    base = K["navy"] * 1.3 + K["purple"] * 0.25
    mortar = K["bg"] * 1.6
    t[:] = mortar
    bh, bw = 16, 32
    for row in range(TS // bh):
        off = (row % 2) * bw // 2
        for col in range(-1, TS // bw + 1):
            x0, y0 = col * bw + off, row * bh
            c = base * rng.uniform(0.75, 1.3) + rng.normal(0, 2, 3)
            xs, xe = max(0, x0 + 2), min(TS, x0 + bw)
            if xs < xe:
                t[y0 + 2:y0 + bh, xs:xe] = c
                t[y0 + 2:y0 + 3, xs:xe] = c * 1.35   # the light catches the top edge
    t *= 1 + rng.normal(0, 0.06, (TS, TS, 1)).astype(np.float32)
    # A little cyan from the city on the mortar.
    glow = (t.mean(-1) < mortar.mean() + 2) * np.linspace(0.35, 0.05, TS)[:, None]
    return mix(t, K["cyan"] * 0.55, glow)


def tex_terminal(lines, cursor: bool) -> np.ndarray:
    t = np.empty((TS, TS, 3), np.float32)
    t[:] = K["bg"] * 0.8
    t[0:13] = K["line"]
    t[13:14] = K["faint"]
    text_on(t, F12, "kaia@maze:~", 4, 0, K["mid"])
    for i, c in enumerate(("yellow", "green", "red")):
        x = TS - 26 + i * 8
        t[4:9, x:x + 5] = K[c] * 0.8
    y = 16
    for ln in lines:
        col = K["text"] if ln.startswith("$") else K["green"] * 0.85
        text_on(t, F12, ln[:21], 3, y, col)
        y += 12
    if cursor:
        t[y - 10:y - 1, 3 + 6 * 2:3 + 6 * 3] = K["text"]
    t[TS - 2:] = K["faint"]
    t[:, :2] = K["faint"]
    t[:, TS - 2:] = K["faint"]
    return t


def terminal_texts():
    rel = os.uname().release
    up = float(Path("/proc/uptime").read_text().split()[0]) if Path("/proc/uptime").exists() else 0
    return [
        ["$ uname -sr", f"Linux {rel}"[:21], "$ whoami", "kaia", "$ ls ~/maze", "exit  pixel  you", "$"],
        ["$ sudo pacman -Syu", ":: Starting full", "   system upgrade...", " there is nothing", " to do", "$"],
        ["$ uptime", f" up {int(up // 86400)} days, {int(up % 86400 // 3600)}:{int(up % 3600 // 60):02d}",
         "$ ping kaia-opolis", "64 bytes: t=3.1 ms", "64 bytes: t=2.9 ms", "64 bytes: t=3.4 ms", "$"],
        ["$ ./maze --solve", "keep right hand", "  on the wall...", "turning right", "turning right",
         "found: a cat", "$"],
        ["$ fortune", "It is still", "raining in", "KAIA-opolis.", "$ cat ~/.plan", "find the exit", "$"],
    ]


def framed(base, inner, x, y, rim=K["mid"]):
    """`inner` hung on `base` at x, y, in a thin frame with a picture light above."""
    t = base.copy()
    h, w = inner.shape[:2]
    t[y - 4:y + h + 4, x - 4:x + w + 4] = K["bg"]
    t[y - 3:y + h + 3, x - 3:x + w + 3] = rim * 0.7
    t[y - 2:y + h + 2, x - 2:x + w + 2] = K["bg"]
    t[y:y + h, x:x + w] = inner
    yy, xx = np.mgrid[0:TS, 0:TS]
    light = np.exp(-(((xx - TS / 2) / 46) ** 2 + ((yy - y + 6) / 60) ** 2))
    t *= (0.8 + 0.45 * light)[..., None]
    t[y - 9:y - 6, TS // 2 - 10:TS // 2 + 10] = K["dim"]
    return t


PENGUIN = [
    "......kkkk......", "....kkkkkkkk....", "...kkkkkkkkkk...", "...kwwkkkkwwk...",
    "...kwpkkkkwpk...", "...kkkooookkk...", "..kkkkkookkkkk..", "..kkkwwwwwwkkk..",
    ".kkkwwwwwwwwkkk.", ".kkwwwwwwwwwwkk.", "kkkwwwwwwwwwwkkk", "kk.wwwwwwwwww.kk",
    "k..wwwwwwwwww..k", "...wwwwwwwwww...", "...kwwwwwwwwk...", "....kwwwwwwk....",
    "...oooo..oooo...", "..ooooo..ooooo..",
]


def tex_penguin(base) -> np.ndarray:
    cols = {"k": np.array([20, 22, 31], np.float32), "w": np.array([232, 236, 245], np.float32),
            "o": K["orange"], "p": K["bg"]}
    poster = np.empty((100, 76, 3), np.float32)
    poster[:] = K["line"] * 1.4
    poster[:, :] = mix(poster, K["cyan"] * 0.35, np.linspace(0, 0.5, 100)[:, None])
    for y, row in enumerate(PENGUIN):
        for x, ch in enumerate(row):
            if ch in cols:
                poster[8 + y * 4:12 + y * 4, 6 + x * 4:10 + x * 4] = cols[ch]
    text_on(poster, F12, "LINUX", 23, 84, K["text"])
    return framed(base, poster, 26, 16, rim=K["cyan"])


def tex_gear(base) -> np.ndarray:
    poster = np.empty((100, 76, 3), np.float32)
    poster[:] = K["navy"] * 1.8

    def gear(d):
        cx, cy, n = 38, 42, 10
        pts = []
        for i in range(n * 4):
            a = 2 * math.pi * i / (n * 4)
            r = 30 if i % 4 in (1, 2) else 23
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        d.polygon(pts, fill=255)
        d.ellipse((cx - 10, cy - 10, cx + 10, cy + 10), fill=0)
    m = draw_mask(gear, (76, 100))
    shade = np.linspace(1.15, 0.6, 100)[:, None]
    poster = mix(poster, K["cyanSoft"] * 0.9, m * shade)
    text_on(poster, F12, "PLASMA", 20, 82, K["text"])
    return framed(base, poster, 26, 16, rim=K["cyan"])


def tex_painting(base, pic: np.ndarray) -> np.ndarray:
    inner = np.asarray(Image.fromarray(pic.astype(np.uint8)).resize((72, 90), Image.LANCZOS), np.float32)
    return framed(base, inner, 28, 18)


def tex_neon(base, level: float) -> np.ndarray:
    m = draw_mask(lambda d: d.text((0, 0), "KAIA", font=F24, fill=255), (48, 24))
    big = np.kron(m, np.ones((2, 2), np.float32))
    full = np.zeros((TS, TS), np.float32)
    full[40:88, 16:112] = big
    glow = ndi.gaussian_filter(full, 5) * 3
    t = base * (1 - 0.15 * level) + (glow[..., None] * K["pink"] * 0.9 * level)
    tube = np.where(full[..., None] > 0.5, K["pink"] * (0.35 + 0.65 * level) + 90 * level, 0)
    return np.where(full[..., None] > 0.5, tube, t)


def tex_window(rng, frames=8) -> list:
    """A window onto the city, raining: `frames` steps of the rain."""
    city = Image.open(INTRO_ART / "window.webp").convert("RGB").crop((720, 0, 1280, 560))
    city = np.asarray(city.resize((112, 112), Image.LANCZOS), np.float32) * 1.1
    drops = [(rng.uniform(0, 112), rng.uniform(0, 112), rng.integers(4, 10)) for _ in range(40)]
    out = []
    for k in range(frames):
        t = np.empty((TS, TS, 3), np.float32)
        t[:] = K["line"]
        t[2:TS - 2, 2:TS - 2] = K["faint"] * 0.8
        g = city.copy()
        for x, y, n in drops:
            yy = int((y + k * 112 / frames * 1.0) % 112)
            xx = int(x)
            seg = g[yy:yy + n, xx]
            seg[:] = seg * 0.55 + np.array([170, 200, 235], np.float32) * 0.45
        t[8:120, 8:120] = g
        t[8:120, 62:66] = K["line"]          # the mullion
        t[62:66, 8:120] = K["line"]
        t[120:124, 4:124] = K["dim"]         # the sill
        out.append(t)
    return out


def tex_exit(level: float) -> np.ndarray:
    t = np.empty((TS, TS, 3), np.float32)
    t[:] = K["navy"]
    yy, xx = np.mgrid[0:TS, 0:TS]
    door = (xx >= 30) & (xx < 98) & (yy >= 30)
    haze = np.clip((yy - 30) / 98, 0, 1) ** 1.5
    t[door] = mix(K["bg"], K["cyan"] * (0.55 + 0.35 * level), haze[..., None])[door]
    rim = ((xx >= 26) & (xx < 102) & (yy >= 26)) & ~door
    t[rim] = K["cyan"] * (0.6 + 0.4 * level)
    glow = ndi.gaussian_filter(rim.astype(np.float32), 4) * 2.5 * level
    t = mix(t, K["cyan"], np.clip(glow, 0, 0.6) * ~rim)
    text_on(t, F16, "$ exit", 40, 6, K["green"])
    return t


def tex_start(base) -> np.ndarray:
    plate = np.empty((62, 104, 3), np.float32)
    plate[:] = K["bg"]
    text_on(plate, F12, "KAIA // MAZE", 8, 6, K["cyan"])
    text_on(plate, F12, "login: kaia", 8, 24, K["text"])
    text_on(plate, F12, "keep right.", 8, 40, K["green"])
    t = base.copy()
    t[30:96, 10:118] = K["faint"]
    t[32:94, 12:116] = plate
    return t


def floor_grid(rng) -> np.ndarray:
    t = np.empty((TS, TS, 3), np.float32)
    t[:] = K["bg"] * 1.2
    t *= 1 + rng.normal(0, 0.08, (TS, TS, 1)).astype(np.float32)
    t[TS // 2, :] = K["line"]
    t[:, TS // 2] = K["line"]
    for e in (0, TS - 1):
        t[e, :] = K["cyan"] * 0.45
        t[:, e] = K["cyan"] * 0.45
    return t


def floor_carpet(rng) -> np.ndarray:
    yy, xx = np.mgrid[0:TS, 0:TS]
    diamond = ((np.abs((xx % 32) - 16) + np.abs((yy % 32) - 16)) < 6).astype(np.float32)
    t = np.empty((TS, TS, 3), np.float32)
    t[:] = K["navy"] * 1.6
    t = mix(t, K["purple"] * 0.35, diamond)
    t *= 1 + rng.normal(0, 0.12, (TS, TS, 1)).astype(np.float32)
    return t


def ceiling_lights(rng) -> np.ndarray:
    t = np.empty((TS, TS, 3), np.float32)
    t[:] = K["line"] * 0.9
    t *= 1 + rng.normal(0, 0.05, (TS, TS, 1)).astype(np.float32)
    t[0:2, :] = K["bg"]
    t[:, 0:2] = K["bg"]
    t[56:72, 24:104] = np.array([205, 232, 255], np.float32)
    t[54:56, 22:106] = K["mid"]
    t[72:74, 22:106] = K["mid"]
    return t


def sky_panorama(rng, pw=2048, ph=200, max_elev=math.radians(40)):
    """The night over KAIA-opolis, all the way round: rows are elevation, 0 at the bottom row."""
    e = np.linspace(max_elev, 0, ph)[:, None]
    g = np.clip(e / math.radians(30), 0, 1) ** 0.6
    sky = mix(K["purple"] * 0.35 + K["cyan"] * 0.08, K["bg"], g)
    sky = np.broadcast_to(sky, (ph, pw, 3)).copy()
    for _ in range(900):               # stars
        x, y = int(rng.integers(pw)), int(rng.integers(ph - 40))
        sky[y, x] = K["text"] * rng.uniform(0.3, 1.0)
    # The city's towers on the horizon, lit windows and red lights on top.
    x = 0
    while x < pw:
        bw = min(int(rng.integers(14, 46)), pw - x)
        top = ph - int(rng.integers(6, 44))
        col = K["bg"] * rng.uniform(0.8, 1.6)
        sky[top:, x:x + bw] = col
        win = rng.random((ph - top, bw)) < 0.09
        win[:, ::2] = False
        win[::3] = False
        sky[top:, x:x + bw][win] = K["yellow"] * 0.55 if rng.random() < 0.5 else K["cyan"] * 0.6
        if rng.random() < 0.3:
            sky[top - 2:top, x + bw // 2] = K["red"]
        x += bw + int(rng.integers(0, 8))
    return sky.astype(np.float32)


def glenz(t: float, size=64) -> np.ndarray:
    """A glass octahedron, turning: an RGBA sprite."""
    v = np.array([[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]], np.float32)
    faces = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    a, b = t * 1.3, t * 0.8
    ry = np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]], np.float32)
    rx = np.array([[1, 0, 0], [0, math.cos(b), -math.sin(b)], [0, math.sin(b), math.cos(b)]], np.float32)
    p = v @ (rx @ ry).T
    c = size / 2
    xy = [(c + q[0] * c * 0.86, c - q[1] * c * 0.86) for q in p]
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    order = sorted(range(8), key=lambda i: p[list(faces[i])][:, 2].mean())
    for i in order:
        f = faces[i]
        n = np.cross(p[f[1]] - p[f[0]], p[f[2]] - p[f[0]])
        front = n[2] > 0
        col = K["cyan"] if i % 2 else K["pink"]
        alpha = 150 if front else 70
        d.polygon([xy[j] for j in f], fill=(*col.astype(int), alpha),
                  outline=(255, 255, 255, 200 if front else 60))
    return np.asarray(im, np.float32)


# ═══ The maze ═══════════════════════════════════════════════════════


class Maze:
    """A perfect maze of mw x mh cells, walls on the lines between them.

    v[y, x] is the wall on vertical line x in row y; h[y, x] on horizontal line y in
    column x. Each wall has two faces, a texture each: vt[y, x, 0] faces west (seen
    walking east), vt[..., 1] faces east; ht[..., 0] faces north, ht[..., 1] south.
    """

    def __init__(self, rng, mw, mh):
        self.mw, self.mh = mw, mh
        self.v = np.ones((mh, mw + 1), bool)
        self.h = np.ones((mh + 1, mw), bool)
        seen = np.zeros((mh, mw), bool)
        start = (int(rng.integers(mw)), int(rng.integers(mh)))
        stack = [start]
        seen[start[1], start[0]] = True
        while stack:
            x, y = stack[-1]
            nxt = [(d, x + dx, y + dy) for d, (dx, dy) in enumerate(DIRS)
                   if 0 <= x + dx < mw and 0 <= y + dy < mh and not seen[y + dy, x + dx]]
            if not nxt:
                stack.pop()
                continue
            d, nx, ny = nxt[int(rng.integers(len(nxt)))]
            self.set_wall((x, y), d, False)
            seen[ny, nx] = True
            stack.append((nx, ny))
        self.vt = np.zeros((mh, mw + 1, 2), np.int32)
        self.ht = np.zeros((mh + 1, mw, 2), np.int32)

    def wall_index(self, cell, d):
        x, y = cell
        return {0: ("v", y, x + 1, 0), 1: ("h", y + 1, x, 0), 2: ("v", y, x, 1), 3: ("h", y, x, 1)}[d]

    def set_wall(self, cell, d, on):
        kind, a, b, _ = self.wall_index(cell, d)
        (self.v if kind == "v" else self.h)[a, b] = on

    def is_open(self, cell, d) -> bool:
        kind, a, b, _ = self.wall_index(cell, d)
        return not (self.v if kind == "v" else self.h)[a, b]

    def set_face(self, cell, d, tex):
        kind, a, b, f = self.wall_index(cell, d)
        (self.vt if kind == "v" else self.ht)[a, b, f] = tex

    def neighbours(self, cell):
        return [(d, (cell[0] + DIRS[d][0], cell[1] + DIRS[d][1])) for d in range(4) if self.is_open(cell, d)]

    def distances(self, start):
        dist = {start: 0}
        todo = [start]
        while todo:
            c = todo.pop()
            for _, n in self.neighbours(c):
                if n not in dist:
                    dist[n] = dist[c] + 1
                    todo.append(n)
        return dist

    def walls_of(self, cell):
        return [d for d in range(4) if not self.is_open(cell, d)]


# ═══ The saver ══════════════════════════════════════════════════════


class Saver:
    def __init__(self, seed=None, fps=30):
        self.rng = np.random.default_rng(seed)
        self.fps = fps
        rng = np.random.default_rng(7)          # the art is the same every time
        self.tex_names = []
        texes = []

        def add(name, t):
            self.tex_names.append(name)
            texes.append(t)
            return len(texes) - 1
        self.base = {"panel": [add("panel", tex_panel(rng)) for _ in range(2)],
                     "brick": [add("brick", tex_brick(rng)) for _ in range(2)]}
        panel, brick = texes[self.base["panel"][0]], texes[self.base["brick"][0]]
        self.anim = []                           # (texture index, frames, frames a second)
        self.terminals = []
        for lines in terminal_texts():
            i = add("terminal", tex_terminal(lines, True))
            self.anim.append((i, [texes[i], tex_terminal(lines, False)], 2))
            self.terminals.append(i)
        frames = tex_window(rng)
        self.windows = []
        for k in range(3):
            i = add("window", frames[0])
            self.anim.append((i, frames[k:] + frames[:k], 10))
            self.windows.append(i)
        on, dim = tex_neon(brick, 1.0), tex_neon(brick, 0.15)
        self.neon = add("neon", on)
        self.anim.append((self.neon, [on] * 17 + [dim, on, dim] + [on] * 9 + [dim] * 3, 14))
        self.penguin = add("penguin", tex_penguin(panel))
        self.gear = add("gear", tex_gear(brick))
        self.paintings = []
        strip = ART / "paintings.webp"
        if strip.exists():
            pics = np.asarray(Image.open(strip).convert("RGB"), np.float32)
            for k, name in enumerate(PAINTINGS):
                base = panel if k % 2 else brick
                self.paintings.append(add(name, tex_painting(base, pics[:, k * PW:(k + 1) * PW])))
        ex = [tex_exit(1.0), tex_exit(0.6)]
        self.exit_tex = add("exit", ex[0])
        self.anim.append((self.exit_tex, ex, 3))
        self.start_tex = add("start", tex_start(panel))
        self.tex = np.stack(texes).astype(np.float32)
        self.floors = {"grid": floor_grid(rng), "carpet": floor_carpet(rng)}
        self.ceilings = {"lights": ceiling_lights(rng)}
        self.sky = sky_panorama(rng)
        self.sky_max = math.radians(40)
        self.cat = {k: sprite(v) for k, v in CAT.items()}

        self.anim_at = [-1] * len(self.anim)
        self.strikes = []
        self.next_strike = 20.0
        self.t = 0.0
        self.number = 0
        self.new_maze(first=True)
        yy, xx = np.mgrid[0:H, 0:VW]
        self.roll_xy = (xx - VW / 2 + 0.5, yy - H / 2 + 0.5)

    # ── state ─────────────────────────────────────────────────────

    def new_maze(self, first=False):
        rng = self.rng
        self.number += 1
        self.theme = THEMES[(self.number - 1) % len(THEMES)]
        mw, mh = int(rng.integers(10, 16)), int(rng.integers(8, 13))
        m = self.maze = Maze(rng, mw, mh)
        cells = [(x, y) for y in range(mh) for x in range(mw)]
        self.start = cells[int(rng.integers(len(cells)))]
        dist = m.distances(self.start)
        far = max(dist.values())
        ends = [c for c, d in dist.items() if d >= 0.7 * far and len(m.walls_of(c)) == 3]
        self.exit = ends[int(rng.integers(len(ends)))] if ends else max(dist, key=dist.get)
        # The walls: the theme's own, then the things hung on them.
        walls = self.theme["walls"]
        for arr in (m.vt, m.ht):
            pick = rng.integers(0, len(walls), arr.shape[:2])
            for i, w in enumerate(walls):
                ids = self.base[w]
                arr[pick == i] = np.array(ids)[rng.integers(0, len(ids), arr[pick == i].shape)]
        faces = [(c, d) for c in cells for d in m.walls_of(c) if c not in (self.start, self.exit)]
        order = rng.permutation(len(faces))
        specials = (self.paintings + [self.penguin, self.gear, self.neon] + self.windows + self.windows
                    + self.terminals[:3] + [self.neon] * (self.theme["name"] != "OFFICE"))
        for k, tex in zip(order, specials):
            m.set_face(*faces[k], tex)
        for d in m.walls_of(self.exit):
            m.set_face(self.exit, d, self.exit_tex)
        open_dirs = [d for d, _ in m.neighbours(self.start)]
        self.facing = open_dirs[int(rng.integers(len(open_dirs)))]
        behind = m.walls_of(self.start)
        if behind:
            m.set_face(self.start, behind[0], self.start_tex)
        # Polyhedra in a few corridors, and Pixel somewhere.
        free = [c for c in cells if c not in (self.start, self.exit) and dist[c] > 2]
        pick = rng.permutation(len(free))
        self.polys = {free[i] for i in pick[:3]}
        self.cat_cell = free[pick[3]] if len(free) > 3 else self.start
        self.cat_from, self.cat_dir, self.cat_t0, self.cat_dur = self.cat_cell, 0, self.t, 1.0
        self.cat_said = -99.0
        self.cell = self.start
        self.pos = np.array([self.start[0] + 0.5, self.start[1] + 0.5])
        self.ang = self.facing * math.pi / 2
        self.roll = 0.0
        self.action = ("wait", self.t, 1.6 if first else 1.0, None)
        self.fade_in = self.t

    def plan(self):
        """The next thing to do, right hand on the wall."""
        m, c, f = self.maze, self.cell, self.facing
        right, left = (f + 1) % 4, (f + 3) % 4
        if m.is_open(c, right):
            return ("turn", self.t, TURN_T, +1)
        if m.is_open(c, f):
            return ("move", self.t, MOVE_T, f)
        if m.is_open(c, left):
            return ("turn", self.t, TURN_T, -1)
        return ("turn", self.t, TURN_T * 1.8, +2)

    def finish(self, act):
        kind, _, _, arg = act
        if kind == "turn":
            self.facing = (self.facing + arg) % 4
            self.ang = self.facing * math.pi / 2
            if arg != 2 and self.maze.is_open(self.cell, self.facing):
                return ("move", self.t, MOVE_T, self.facing)
        elif kind == "move":
            dx, dy = DIRS[arg]
            self.cell = (self.cell[0] + dx, self.cell[1] + dy)
            self.pos = np.array([self.cell[0] + 0.5, self.cell[1] + 0.5])
            if self.cell == self.exit:
                return ("exit", self.t, 2.2, None)
            if self.cell in self.polys:
                self.polys.discard(self.cell)
                return ("flip", self.t, FLIP_T, self.roll)
        elif kind == "flip":
            self.roll = (arg + math.pi) % (2 * math.pi)
        elif kind == "exit":
            self.new_maze()
            return self.action
        return None

    def update(self, t):
        self.t = t
        while True:
            kind, t0, dur, arg = self.action
            if t < t0 + dur:
                break
            self.t = t0 + dur
            nxt = self.finish(self.action)
            self.action = nxt or self.plan()
            self.t = t
        kind, t0, dur, arg = self.action
        p = (t - t0) / dur
        if kind == "move":
            dx, dy = DIRS[arg]
            self.pos = np.array([self.cell[0] + 0.5 + dx * p, self.cell[1] + 0.5 + dy * p])
        elif kind == "turn":
            self.ang = (self.facing + arg * smooth(p)) * math.pi / 2
        elif kind == "flip":
            self.roll = arg + math.pi * smooth(p)
        elif kind == "exit":
            dx, dy = DIRS[self.facing]
            q = min(p * 1.3, 1.0) * 0.32
            self.pos = np.array([self.cell[0] + 0.5 + dx * q, self.cell[1] + 0.5 + dy * q])
        self.update_cat(t)
        if t >= self.next_strike:
            self.strikes = [t, t + 0.12]
            self.next_strike = t + float(self.rng.uniform(25, 70))
        # The textures that move: rain on the windows, the neon, cursors, the exit.
        for i, (idx, frames, rate) in enumerate(self.anim):
            k = int(t * rate) % len(frames)
            if k != self.anim_at[i]:
                self.anim_at[i] = k
                self.tex[idx] = frames[k]

    def update_cat(self, t):
        if t < self.cat_t0 + self.cat_dur:
            return
        self.cat_from = self.cat_cell
        if self.rng.random() < 0.12:            # sit a while
            self.cat_t0, self.cat_dur, self.cat_dir = t, float(self.rng.uniform(1.5, 4.0)), -1
            return
        opts = self.maze.neighbours(self.cat_cell)
        back = (self.cat_dir + 2) % 4 if self.cat_dir >= 0 else None
        fwd = [o for o in opts if o[0] != back] or opts
        d, n = fwd[int(self.rng.integers(len(fwd)))]
        self.cat_dir, self.cat_cell = d, n
        self.cat_t0, self.cat_dur = t, 0.9

    def cat_pos(self, t):
        a = np.array([self.cat_from[0] + 0.5, self.cat_from[1] + 0.5])
        if self.cat_dir < 0:
            return a, None
        b = np.array([self.cat_cell[0] + 0.5, self.cat_cell[1] + 0.5])
        p = min(1.0, (t - self.cat_t0) / self.cat_dur)
        return a + (b - a) * p, b - a

    # ── the view ──────────────────────────────────────────────────

    def cast(self, pos, rx, ry):
        """Distance, texture, u and side for one ray per column, through the thin walls."""
        m = self.maze
        n = len(rx)
        px, py = pos
        cx = np.full(n, int(math.floor(px)))
        cy = np.full(n, int(math.floor(py)))
        sx = np.where(rx > 0, 1, -1)
        sy = np.where(ry > 0, 1, -1)
        with np.errstate(divide="ignore"):
            ddx = np.where(rx != 0, np.abs(1 / rx), 1e30)
            ddy = np.where(ry != 0, np.abs(1 / ry), 1e30)
        tx = np.where(rx > 0, cx + 1 - px, px - cx) * ddx
        ty = np.where(ry > 0, cy + 1 - py, py - cy) * ddy
        dist = np.zeros(n)
        tex = np.zeros(n, np.int32)
        side = np.zeros(n, np.int8)
        face = np.zeros(n, np.int8)
        live = np.ones(n, bool)
        for _ in range(m.mw + m.mh + 4):
            if not live.any():
                break
            gx = live & (tx < ty)
            gy = live & ~(tx < ty)
            if gx.any():
                i = np.nonzero(gx)[0]
                lx = np.clip(cx[i] + (sx[i] > 0), 0, m.mw)
                yy = np.clip(cy[i], 0, m.mh - 1)
                hit = m.v[yy, lx]
                f = (sx[i] < 0).astype(np.int8)
                j = i[hit]
                dist[j], side[j], face[j] = tx[j], 0, f[hit]
                tex[j] = m.vt[yy[hit], lx[hit], f[hit]]
                live[j] = False
                k = i[~hit]
                cx[k] += sx[k]
                tx[k] += ddx[k]
            if gy.any():
                i = np.nonzero(gy)[0]
                ly = np.clip(cy[i] + (sy[i] > 0), 0, m.mh)
                xx = np.clip(cx[i], 0, m.mw - 1)
                hit = m.h[ly, xx]
                f = (sy[i] < 0).astype(np.int8)
                j = i[hit]
                dist[j], side[j], face[j] = ty[j], 1, f[hit]
                tex[j] = m.ht[ly[hit], xx[hit], f[hit]]
                live[j] = False
                k = i[~hit]
                cy[k] += sy[k]
                ty[k] += ddy[k]
        dist[live] = 50.0
        hx = px + dist * rx
        hy = py + dist * ry
        u = np.where(side == 0, hy % 1, hx % 1)
        flip = ((side == 0) & (face == 1)) | ((side == 1) & (face == 0))
        u = np.where(flip, 1 - u, u)
        return np.maximum(dist, 1e-3), tex, u, side

    def fog(self, d):
        return np.clip(1.25 * np.exp(-0.2 * np.maximum(d - 0.4, 0)), 0.1, 1.25)

    def view(self, w, h, scale=1.0):
        """The maze as a panorama: every column the same slice of angle, `scale` pixels per FOCAL's."""
        a = self.ang
        f = FOCAL * scale
        pos = self.pos - BACK * np.array([math.cos(a), math.sin(a)])
        k = (np.arange(w) - w / 2 + 0.5) / f
        if PANORAMA:
            th = k
            rx, ry = np.cos(a + th), np.sin(a + th)
        else:                                    # rays through a flat screen: distances are depths
            th = np.arctan(k)
            rx = math.cos(a) - math.sin(a) * k
            ry = math.sin(a) + math.cos(a) * k
        dist, tid, u, side = self.cast(pos, rx, ry)
        hz = h // 2
        fogc = K["bg"] * 0.9
        img = np.empty((h, w, 3), np.float32)
        # The floor.
        yf = np.arange(hz, h) + 0.5 - h / 2
        df = (EYE * f / yf)[:, None]
        fu = ((pos[0] + df * rx) % 1 * TS).astype(np.int32)
        fv = ((pos[1] + df * ry) % 1 * TS).astype(np.int32)
        s = self.fog(df)[..., None]
        img[hz:] = self.floors[self.theme["floor"]][fv, fu] * s + fogc * (1 - s)
        # The ceiling or the sky.
        yc = h / 2 - (np.arange(0, hz) + 0.5)
        if self.theme["ceiling"] == "sky":
            col = (((a + th) % (2 * math.pi)) / (2 * math.pi) * self.sky.shape[1]).astype(np.int32)
            col %= self.sky.shape[1]
            el = np.arctan(yc / f)
            row = np.clip(((1 - el / self.sky_max) * (self.sky.shape[0] - 1)).astype(np.int32), 0,
                          self.sky.shape[0] - 1)
            img[:hz] = self.sky[row[:, None], col[None, :]]
            fl = self.flash()
            if fl:
                img[:hz] += fl * np.array([70, 80, 120], np.float32) * np.linspace(1, 0.3, hz)[:, None, None]
        else:
            dc = ((WALL_H - EYE) * f / yc)[:, None]
            cu = ((pos[0] + dc * rx) % 1 * TS).astype(np.int32)
            cv = ((pos[1] + dc * ry) % 1 * TS).astype(np.int32)
            s = self.fog(dc)[..., None]
            img[:hz] = self.ceilings[self.theme["ceiling"]][cv, cu] * s + fogc * (1 - s)
        # The walls.
        top = h / 2 - (WALL_H - EYE) * f / dist
        bot = h / 2 + EYE * f / dist
        y0 = max(0, int(top.min()))
        y1 = min(h, int(math.ceil(bot.max())))
        ys = np.arange(y0, y1)[:, None] + 0.5
        v = (ys - top) / (bot - top)
        on = (v >= 0) & (v < 1)
        vi = np.clip((v * TS).astype(np.int32), 0, TS - 1)
        ui = np.clip((u * TS).astype(np.int32), 0, TS - 1)
        wall = self.tex[np.broadcast_to(tid, vi.shape), vi, np.broadcast_to(ui, vi.shape)]
        fd = self.fog(dist)
        shade = fd * np.where(side == 1, 0.78, 1.0)
        wall = wall * shade[None, :, None] + fogc * (1 - fd)[None, :, None]
        band = img[y0:y1]
        band[on] = wall[on]
        self.sprites(img, dist, pos, a, w, h, f)
        if self.theme["rain"]:
            self.rain(img, w, h, scale)
        return img

    def flash(self):
        return min(1.0, sum(math.exp(-(self.t - s) / 0.08) for s in self.strikes if 0 <= self.t - s < 0.7))

    def rain(self, img, w, h, scale):
        r = np.random.default_rng(11)
        n = int(480 * w * h / (W * H))
        x0 = r.uniform(0, w, n)
        y0 = r.uniform(0, h, n)
        sp = r.uniform(300, 520, n) * scale
        y = (y0 + self.t * sp) % (h + 20) - 10
        a = r.uniform(0.12, 0.3, n)
        for k in range(max(2, int(8 * scale))):
            yy = (y - k).astype(int)
            xx = (x0 + yy * 0.08).astype(int) % w
            ok = (yy >= 0) & (yy < h)
            yy, xx, aa = yy[ok], xx[ok], (a * (1 - k / 9))[ok][:, None]
            img[yy, xx] = img[yy, xx] * (1 - aa) + np.array([150, 180, 220], np.float32) * aa

    def sprites(self, img, zbuf, pos, a, w, h, f):
        items = [(np.array([c[0] + 0.5, c[1] + 0.5]), "poly", None) for c in self.polys]
        cp, motion = self.cat_pos(self.t)
        items.append((cp, "cat", motion))
        d = np.array([math.cos(a), math.sin(a)])
        e = np.array([-d[1], d[0]])               # to the right
        drawn = []
        for p, kind, motion in items:
            rel = p - pos
            if PANORAMA:
                dist = math.hypot(*rel)
                off = math.atan2(rel @ e, rel @ d)
                if dist > 0.2 and abs(off) < (w / 2) / f + 0.3:
                    drawn.append((dist, off * f, kind, motion))
            else:
                dist = float(rel @ d)
                if dist > 0.2 and abs(rel @ e / dist * f) < w / 2 + 60:
                    drawn.append((dist, rel @ e / dist * f, kind, motion))
        poly = glenz(self.t) if self.polys else None
        for dist, off, kind, motion in sorted(drawn, key=lambda x: -x[0]):
            sx = w / 2 + off
            if kind == "poly":
                bob = 0.05 * math.sin(self.t * 2.1)
                self.billboard(img, zbuf, poly, sx, dist, 0.34, 0.34, EYE - 0.17 + bob, w, h, f)
                continue
            spr = self.cat["a" if motion is None or int(self.t * 6) % 2 else "b"]
            if motion is not None and motion @ e < 0:
                spr = spr[:, ::-1]
            top = self.billboard(img, zbuf, spr, sx, dist, 0.3, 0.225, 0.0, w, h, f)
            if top is not None and dist < 2.6 and abs(sx - w / 2) < w * 0.4:
                if self.t - self.cat_said > 25:
                    self.cat_said = self.t
                if self.t - self.cat_said < 1.6 and f == FOCAL:
                    self.bubble(img, int(sx) + 6, top - 18)

    def billboard(self, img, zbuf, rgba, sx, dist, ww, wh, z0, w, h, f):
        pw, ph = ww * f / dist, wh * f / dist
        ybot = h / 2 + (EYE - z0) * f / dist
        ytop = ybot - ph
        x0, x1 = int(sx - pw / 2), int(math.ceil(sx + pw / 2))
        cols = np.arange(max(0, x0), min(w, x1))
        cols = cols[zbuf[cols] > dist]
        rows = np.arange(max(0, int(ytop)), min(h, int(math.ceil(ybot))))
        if not len(cols) or not len(rows):
            return None
        sh, sw = rgba.shape[:2]
        su = np.clip(((cols + 0.5 - (sx - pw / 2)) / pw * sw).astype(int), 0, sw - 1)
        sv = np.clip(((rows + 0.5 - ytop) / ph * sh).astype(int), 0, sh - 1)
        patch = rgba[sv[:, None], su[None, :]]
        al = patch[..., 3:4] / 255
        s = float(self.fog(dist)) * 1.1
        region = img[rows[:, None], cols[None, :]]
        img[rows[:, None], cols[None, :]] = region * (1 - al) + patch[..., :3] * s * al
        return int(ytop)

    def bubble(self, img, x, y):
        s = "MRRP!"
        bw = 6 * len(s) + 6
        if x + bw >= img.shape[1] or y < 2:
            return
        img[y - 1:y + 13, x - 3:x + bw - 3] = K["text"]
        img[y + 13:y + 16, x:x + 3] = K["text"]
        m = draw_mask(lambda d: d.text((0, 0), s, font=F12, fill=255), (6 * len(s), 12)) > 0.5
        img[y:y + 12, x:x + 6 * len(s)][m] = K["bg"]

    def frame(self) -> np.ndarray:
        """Both monitors: the maze, rolled while the world turns over."""
        roll = self.roll % (2 * math.pi)
        if abs(roll) < 1e-6:
            img = self.view(VW, H)
        elif abs(roll - math.pi) < 1e-6:
            img = self.view(VW, H)[::-1, ::-1]
        else:                                    # half the detail while it spins
            big = self.view(ROLL_SIZE, ROLL_SIZE, 0.5)
            c, s = math.cos(roll), math.sin(roll)
            ox, oy = self.roll_xy
            sx = ((c * ox + s * oy) * 0.5 + ROLL_SIZE / 2).astype(int)
            sy = ((-s * ox + c * oy) * 0.5 + ROLL_SIZE / 2).astype(int)
            img = big[np.clip(sy, 0, ROLL_SIZE - 1), np.clip(sx, 0, ROLL_SIZE - 1)]
        kind, t0, dur, _ = self.action
        if kind == "exit":                       # out through the light
            p = (self.t - t0) / dur
            white = smooth(p / 0.55)
            img = img * (1 - white) + np.array([200, 245, 255], np.float32) * white
            if p > 0.55:
                img *= 1 - smooth((p - 0.55) / 0.4)
        img = img * smooth((self.t - self.fade_in) / 0.8)
        return img if SPAN else np.concatenate([img, img], axis=1)


# ═══ Output ═════════════════════════════════════════════════════════


def mpv_command(fps):
    return ["mpv", "--no-config", "--load-scripts=no", "--really-quiet",
            "--wayland-app-id=kaia-maze", "--x11-name=kaia-maze", "--title=KAIA // MAZE",
            "--force-window=immediate", "--border=no", "--ontop", "--geometry=3840x1080+0+0",
            "--scale=nearest", "--dscale=nearest", "--osc=no", "--osd-level=0",
            "--cursor-autohide=always", "--stop-screensaver=no",
            "--input-default-bindings=no", f"--input-conf={HERE / 'input.conf'}",
            "--untimed", "--cache=no", "--demuxer-readahead-secs=0", "--audio=no",
            "--demuxer=rawvideo", f"--demuxer-rawvideo-w={W}", f"--demuxer-rawvideo-h={H}",
            "--demuxer-rawvideo-mp-format=rgb24", f"--demuxer-rawvideo-fps={fps}", "-"]


def run_live(saver: Saver, sink, fps):
    """Frames in real time: the clock moves the maze, however long a frame takes."""
    t0 = time.monotonic()
    period = 1 / fps
    n = 0
    try:
        while True:
            now = time.monotonic() - t0
            saver.update(now)
            sink.write(to565(saver.frame()).tobytes())
            sink.flush()
            n += 1
            wait = t0 + n * period - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            elif wait < -0.5:                  # behind: let the clock go on without us
                n = int((time.monotonic() - t0) / period)
    except (BrokenPipeError, KeyboardInterrupt):
        pass


def make_art(src: Path):
    ART.mkdir(parents=True, exist_ok=True)
    strip = Image.new("RGB", (PW * len(PAINTINGS), PH))
    for k, (name, (a, b, c, d)) in enumerate(PAINTINGS.items()):
        im = Image.open(src / f"{name}.png").convert("RGB")
        w, h = im.size
        crop = im.crop((int(a * w), int(b * h), int(c * w), int(d * h)))
        strip.paste(crop.resize((PW, PH), Image.LANCZOS), (k * PW, 0))
    out = ART / "paintings.webp"
    strip.save(out, quality=90)
    print(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--play", action="store_true", help="run it now, in mpv")
    ap.add_argument("--fps", type=int, default=int(os.environ.get("KAIA_MAZE_FPS", 30)))
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--stills", help="seconds, comma separated: write those frames as PNG")
    ap.add_argument("--out", type=Path, help="write a clip (with --seconds)")
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--bench", type=int, help="render this many frames and report the time")
    ap.add_argument("--make-art", type=Path, metavar="DIR")
    args = ap.parse_args()
    if args.make_art:
        make_art(args.make_art)
        return
    saver = Saver(args.seed, args.fps)
    if args.stills:
        want = sorted(float(s) for s in args.stills.split(","))
        out = Path(os.environ.get("KAIA_MAZE_STILLS", "."))
        n = 0
        for target in want:
            while n / args.fps < target:
                n += 1
                saver.update(n / args.fps)
            p = out / f"maze-{target:06.2f}.png"
            Image.fromarray(to565(saver.frame())).save(p)
            print(p)
        return
    if args.bench:
        t0 = time.perf_counter()
        for n in range(args.bench):
            saver.update(n / args.fps)
            to565(saver.frame())
        dt = (time.perf_counter() - t0) / args.bench
        print(f"{dt * 1000:.1f} ms a frame: {1 / dt:.0f} fps possible, {args.fps} asked")
        return
    if args.out:
        enc = subprocess.Popen(
            ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
             "-r", str(args.fps), "-i", "-", "-vf", "scale=iw*2:ih*2:flags=neighbor",
             "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(args.out)], stdin=subprocess.PIPE)
        for n in range(int(args.seconds * args.fps)):
            saver.update(n / args.fps)
            enc.stdin.write(to565(saver.frame()).tobytes())
        enc.stdin.close()
        enc.wait()
        print(args.out)
        return
    if args.play:
        player = subprocess.Popen(mpv_command(args.fps), stdin=subprocess.PIPE)
        run_live(saver, player.stdin, args.fps)
        try:
            player.stdin.close()
        except BrokenPipeError:
            pass
        player.wait()
        return
    run_live(saver, sys.stdout.buffer, args.fps)


if __name__ == "__main__":
    main()
