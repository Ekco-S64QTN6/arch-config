#!/usr/bin/env python3
"""KAIA // INTRO: a demoscene intro for the moment Plasma starts.

Thirty seconds of pixel art across both monitors (960x270, shown at 4x on
3840x1080) with a chiptune written and synthesised here: a dial-up BIOS boot,
a starfield warp, a live link to Kaia at her window in the rain, a chrome logo, copper bars,
a sine scroller, Pixel walking across the screens, a plasma, a dot knot, twin
tunnels, and a CRT switching off onto the desktop. Everything is drawn and
played from code, frame by frame, the same every time.

    python3 render.py                      # ~/.local/share/kaia-desktop/intro/kaia-intro.mkv
    python3 render.py --stills 2.5,9,22    # PNGs of those seconds, for a look
    python3 render.py --share              # also kaia-intro-share.mp4, 3840x1080, to post
    python3 render.py --name EKCO          # who the outro welcomes back

`kaia-intro` plays it; `kaia-intro.service` plays it at login.

Needs numpy, scipy, Pillow, ffmpeg and the Terminus bitmap fonts
(terminus-font). Runs on the CPU only.
"""
from __future__ import annotations

import argparse
import gzip
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, PcfFontFile
from scipy.signal import fftconvolve

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from window import Window  # noqa: E402  (the picture of her both intros share)

FONTS = Path("/usr/share/fonts/misc")
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "kaia-desktop" / "intro"
OUT = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "kaia-desktop" / "intro"

W, H = 960, 270            # both monitors side by side, a quarter of 3840x1080
HALF = W // 2              # the left monitor is x < HALF, the right (primary) x >= HALF
FPS = 60
SR = 48000
BPM = 140
BEAT = 60 / BPM
BAR = 4 * BEAT
STEP = BEAT / 4
END_BAR = 17.75
DUR = END_BAR * BAR
NF = int(round(DUR * FPS))
NS = int(round(DUR * SR))

# Sections, in bars.
BOOT, WARP, MAIN, PIXEL, TUNNEL, OUTRO = 0, 2, 4, 8, 12, 16


def hexrgb(h: str) -> np.ndarray:
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32)


# Kaia's palette (common/Theme.js) and the wallpapers' navy.
K = {k: hexrgb(v) for k, v in dict(
    bg="#04060c", navy="#0a0d18", line="#18223a", faint="#2a3554", dim="#5d6b8f",
    mid="#8fa0c4", text="#d6e2ff", white="#ffffff", cyan="#00f0ff", cyanSoft="#3fd4e8",
    green="#3dff8a", yellow="#ffe45c", orange="#ffa23d", red="#ff3860", pink="#ff2fd1",
    purple="#a259ff").items()}
HUES = ["cyan", "green", "yellow", "orange", "red", "pink", "purple"]


def ramp(c: np.ndarray, dark: int = 4, light: int = 2) -> list:
    """From the navy up to `c` in `dark` steps, then on towards white."""
    out = [K["navy"] + (c - K["navy"]) * (i / dark) for i in range(1, dark + 1)]
    out += [c + (K["white"] - c) * (i / (light + 1)) for i in range(1, light + 1)]
    return out


RAMPS = {h: ramp(K[h]) for h in HUES}

# ── Fonts ───────────────────────────────────────────────────────────


def bitmap_font(name: str) -> ImageFont.ImageFont:
    out = CACHE / "fonts" / name
    if not out.with_suffix(".pil").exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(FONTS / f"{name}.pcf.gz") as f:
            PcfFontFile.PcfFontFile(f).save(str(out))
    return ImageFont.load(str(out.with_suffix(".pil")))


F12, F16, F24 = bitmap_font("ter-x12b"), bitmap_font("ter-x16b"), bitmap_font("ter-x24b")
CELL = {id(F12): (6, 12), id(F16): (8, 16), id(F24): (12, 24)}


def text_mask(font, s: str) -> np.ndarray:
    cw, ch = CELL[id(font)]
    im = Image.new("L", (max(1, cw * len(s)), ch))
    ImageDraw.Draw(im).text((0, 0), s, font=font, fill=255)
    return np.asarray(im) > 127


# ── Drawing ─────────────────────────────────────────────────────────


def blit_mask(img, mask, x, y, color, alpha=1.0):
    """Paint `color` (rgb or an (h, w, 3) array) where `mask` is set, its top left at x, y."""
    h, w = mask.shape
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x0 >= x1 or y0 >= y1:
        return
    m = mask[y0 - y:y1 - y, x0 - x:x1 - x]
    col = color[y0 - y:y1 - y, x0 - x:x1 - x] if np.ndim(color) == 3 else color
    region = img[y0:y1, x0:x1]
    if alpha >= 1:
        if np.ndim(color) == 3:
            region[m] = col[m]
        else:
            region[m] = col
    else:
        mixed = region * (1 - alpha) + np.asarray(col) * alpha
        region[m] = mixed[m] if np.ndim(mixed) == 3 and mixed.shape == region.shape else mixed[m]


def blit_rgba(img, rgba, x, y, alpha=1.0):
    h, w = rgba.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x0 >= x1 or y0 >= y1:
        return
    src = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = src[..., 3:4] / 255.0 * alpha
    img[y0:y1, x0:x1] = img[y0:y1, x0:x1] * (1 - a) + src[..., :3] * a


def text(img, font, s, x, y, color, alpha=1.0, shadow=True):
    if not s:
        return
    m = text_mask(font, s)
    if shadow:
        blit_mask(img, m, x + 1, y + 1, K["bg"], alpha)
    blit_mask(img, m, x, y, color, alpha)


def dilate(m: np.ndarray, r: int = 1) -> np.ndarray:
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def pad(m: np.ndarray, p: int) -> np.ndarray:
    return np.pad(m, p)


def ease_out(x):
    x = np.clip(x, 0, 1)
    return 1 - (1 - x) ** 3


# ── Palette and dither ──────────────────────────────────────────────


def build_palette(picture_rgb: np.ndarray, n: int = 48) -> np.ndarray:
    cols = [K[k] for k in ("bg", "navy", "line", "faint", "dim", "mid", "text", "white")]
    for h in HUES:
        cols += RAMPS[h]
    cols += [K["cyanSoft"]]
    # The pictures' own colours: her green, the city's blues, the neon.
    small = Image.fromarray(picture_rgb.astype(np.uint8)).quantize(n, method=Image.Quantize.MEDIANCUT)
    pal = np.array(small.getpalette()[:3 * n], np.float32).reshape(-1, 3)
    cols += list(pal)
    return np.array(cols, np.float32)


def build_lut(palette: np.ndarray) -> np.ndarray:
    """Every 6-bit colour to its nearest palette entry (weighted for the eye)."""
    g = (np.arange(64, dtype=np.float32) * 4 + 2)
    rgb = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
    wts = np.array([0.30, 0.59, 0.11], np.float32) * 3
    lut = np.empty(len(rgb), np.uint8)
    for i in range(0, len(rgb), 32768):
        d = (((rgb[i:i + 32768, None, :] - palette[None]) ** 2) * wts).sum(-1)
        lut[i:i + 32768] = d.argmin(1)
    return lut.reshape(64, 64, 64)


BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16 - 0.47
BAYER8 = np.array([[(((x ^ y) & 1) << 5 | ((x & 1) << 4) | (((x ^ y) & 2) << 2) | ((x & 2) << 1)
                     | (((x ^ y) & 4) >> 1) | ((x & 4) >> 2)) for x in range(8)] for y in range(8)],
                  np.float32) / 64
DITHER = np.tile(BAYER4, (H // 4 + 1, W // 4 + 1))[:H, :W, None]


def quantize(img, palette, lut, strength=22.0):
    q = np.clip(img + DITHER * strength, 0, 255).astype(np.uint8) >> 2
    return palette[lut[q[..., 0], q[..., 1], q[..., 2]]].astype(np.uint8)


# ═══ Music ══════════════════════════════════════════════════════════

rng = np.random.default_rng(1986)


def n2f(n):
    return 440.0 * 2 ** ((np.asarray(n, np.float64) - 69) / 12)


def polyblep(t, dt):
    y = np.zeros_like(t)
    a = t < dt
    x = t[a] / dt[a]
    y[a] = x + x - x * x - 1
    b = t > 1 - dt
    x = (t[b] - 1) / dt[b]
    y[b] = x * x + x + x + 1
    return y


def pulse(freq, duty, n):
    dt = np.broadcast_to(np.asarray(freq, np.float64), (n,)) / SR
    phase = np.cumsum(dt) % 1.0
    duty = np.broadcast_to(np.asarray(duty, np.float64), (n,))
    y = np.where(phase < duty, 1.0, -1.0)
    y += polyblep(phase, dt)
    y -= polyblep((phase - duty) % 1.0, dt)
    return y - (2 * duty - 1)          # no DC


def tri(freq, n):
    phase = np.cumsum(np.broadcast_to(np.asarray(freq, np.float64), (n,)) / SR) % 1.0
    return 4 * np.abs(phase - 0.5) - 1


def chipnoise(n, rate):
    """Sample-and-hold noise, the way a sound chip makes it."""
    k = max(1, int(SR / rate))
    return np.repeat(rng.choice([-1.0, 1.0], n // k + 2), k)[:n]


def adsr(gate, a, d, s, r):
    ng, nr = max(1, int(gate * SR)), int(r * SR)
    t = np.arange(ng) / SR
    e = np.where(t < a, t / a, s + (1 - s) * np.exp(-(t - a) / d))
    rel = e[-1] * np.exp(-np.arange(nr) / SR / (r / 5)) if nr else np.zeros(0)
    return np.concatenate([e, rel])


def secs(bar, step=0.0):
    return bar * BAR + step * STEP


class Mix:
    def __init__(self):
        self.dry = np.zeros((2, NS))
        self.send = np.zeros((2, NS))      # to the reverb

    def add(self, t0, sig, gain=1.0, pan=0.0, rev=0.0):
        i = int(round(t0 * SR))
        if i >= NS or len(sig) == 0:
            return
        j = min(i + len(sig), NS)
        s = sig[:j - i] * gain
        ang = (pan + 1) * math.pi / 4
        for c, g in ((0, math.cos(ang)), (1, math.sin(ang))):
            self.dry[c, i:j] += s * g
            if rev:
                self.send[c, i:j] += s * g * rev


CHORDS = {2: "Am", 3: "F", 4: "Am", 5: "F", 6: "C", 7: "G", 8: "Am", 9: "F", 10: "C", 11: "E",
          12: "F", 13: "G", 14: "Am", 15: "E", 16: "Am"}
ARP = {"Am": [69, 72, 76], "F": [65, 69, 72], "C": [64, 67, 72], "G": [67, 71, 74], "E": [68, 71, 76]}
ROOT = {"Am": 45, "F": 41, "C": 48, "G": 43, "E": 40}

# The lead, bar by bar: (step, note, length in steps).
LEAD = {
    4: [(0, 69, 2), (2, 72, 2), (4, 76, 4), (8, 74, 2), (10, 72, 2), (12, 76, 4)],
    5: [(0, 77, 3), (3, 76, 3), (6, 72, 2), (8, 69, 6), (14, 72, 2)],
    6: [(0, 79, 3), (3, 76, 3), (6, 72, 2), (8, 67, 4), (12, 72, 2), (14, 74, 2)],
    7: [(0, 71, 4), (4, 74, 4), (8, 79, 4), (12, 74, 2), (14, 71, 2)],
    8: [(0, 69, 2), (2, 72, 2), (4, 76, 4), (8, 74, 2), (10, 72, 2), (12, 81, 4)],
    9: [(0, 84, 3), (3, 81, 3), (6, 77, 2), (8, 81, 4), (12, 79, 2), (14, 77, 2)],
    10: [(0, 76, 3), (3, 79, 3), (6, 84, 4), (10, 83, 2), (12, 79, 4)],
    11: [(0, 80, 4), (4, 83, 4), (8, 76, 4), (12, 74, 2), (14, 71, 2)],
    12: [(0, 81, 2), (2, 84, 2), (4, 77, 2), (6, 81, 2), (8, 84, 4), (12, 81, 2), (14, 77, 2)],
    13: [(0, 83, 2), (2, 86, 2), (4, 79, 2), (6, 83, 2), (8, 86, 4), (12, 83, 2), (14, 79, 2)],
    14: [(0, 84, 2), (2, 88, 2), (4, 81, 2), (6, 84, 2), (8, 88, 6), (14, 86, 2)],
    15: [(0, 83, 4), (4, 80, 2), (6, 83, 2), (8, 86, 2), (10, 83, 2), (12, 80, 2), (14, 76, 2)],
    16: [(0, 69, 2), (2, 72, 2), (4, 76, 2), (6, 81, 22)],
}


def lead_note(note, steps):
    dur = steps * STEP
    e = adsr(dur * 0.9, 0.004, 0.25, 0.6, 0.12 if steps < 8 else 0.9)
    n = len(e)
    t = np.arange(n) / SR
    depth = np.clip((t - 0.13) / 0.25, 0, 1) * 0.007
    f = n2f(note) * (1 + depth * np.sin(2 * np.pi * 5.6 * t))
    duty = 0.27 + 0.11 * np.sin(2 * np.pi * 0.8 * t + note)
    return pulse(f, duty, n) * e


def arp_bar(chord, gates=None, swell=False, tau=0.075):
    n = int(BAR * SR)
    t = np.arange(n) / SR
    notes = ARP[chord] + [ARP[chord][0] + 12]
    f = n2f(np.array(notes))[(np.floor(t * 50).astype(int)) % len(notes)]
    y = pulse(f, 0.5, n)
    if swell:
        return y * (0.3 + 0.7 * np.clip(t / BAR, 0, 1) ** 1.5)
    env = np.zeros(n)
    for s in gates:
        i = int(s * STEP * SR)
        tt = np.arange(n - i) / SR
        env[i:] = np.maximum(env[i:], np.exp(-tt / tau))
    return y * env


def bass_note(note, steps, decay=0.09):
    e = adsr(steps * STEP * 0.85, 0.002, decay, 0.45, 0.03)
    n = len(e)
    f = n2f(note)
    return (pulse(f, 0.42, n) * 0.7 + np.sin(2 * np.pi * f * np.arange(n) / SR) * 0.5) * e


def kick():
    n = int(0.34 * SR)
    t = np.arange(n) / SR
    f = 46 + 125 * np.exp(-t * 30)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 8)
    c = int(0.004 * SR)
    y[:c] += rng.uniform(-1, 1, c) * np.linspace(0.8, 0, c)
    return y


def snare():
    n = int(0.23 * SR)
    t = np.arange(n) / SR
    nz = chipnoise(n, 11000)
    return nz * np.exp(-t * 15) * 0.8 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 30) * 0.7


def hat(open_=False):
    n = int((0.28 if open_ else 0.05) * SR)
    t = np.arange(n) / SR
    nz = chipnoise(n, 24000)
    nz = nz - np.concatenate([[0.0], nz[:-1]])
    return nz * np.exp(-t * (10 if open_ else 75)) * 0.6


def crash():
    n = int(1.8 * SR)
    t = np.arange(n) / SR
    nz = chipnoise(n, 20000)
    nz = nz - np.concatenate([[0.0], nz[:-1]])
    return nz * np.exp(-t * 2.1) * 0.5


def riser(dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    blocks = 64
    for b in range(blocks):
        i, j = b * n // blocks, (b + 1) * n // blocks
        out[i:j] = chipnoise(j - i, 600 * (40 ** (b / blocks)))
    return out * (t / dur) ** 2


def tone(freqs, dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    y = sum(np.sin(2 * np.pi * f * t) for f in freqs) / len(freqs)
    edge = min(int(0.004 * SR), n // 2)
    y[:edge] *= np.linspace(0, 1, edge)
    y[n - edge:] *= np.linspace(1, 0, edge)
    return y


DTMF = {"1": (697, 1209), "2": (697, 1336), "3": (697, 1477), "4": (770, 1209), "5": (770, 1336),
        "6": (770, 1477), "7": (852, 1209), "8": (852, 1336), "9": (852, 1477), "0": (941, 1336)}
NUMBER = "5242665"           # K A I A O N L on a phone keypad
DIAL_AT = 0.55
DIGIT_GAP = 0.115


def handshake(n0):
    """The modem screech: V.21 tones, warble and hiss."""
    n = int(n0 * SR)
    t = np.arange(n) / SR
    bits = rng.integers(0, 2, int(n0 * 300) + 2)
    fsk = np.where(np.repeat(bits, SR // 300)[:n] > 0, 1180.0, 980.0)
    y = np.sin(2 * np.pi * np.cumsum(fsk) / SR) * 0.35
    y += chipnoise(n, 3200) * (0.5 + 0.5 * np.sin(2 * np.pi * 27 * t)) * 0.35
    y += np.sin(2 * np.pi * np.cumsum(1800 + 520 * np.sin(2 * np.pi * 7 * t)) / SR) * 0.25
    e = np.minimum(1, np.minimum(t / 0.02, (n0 - t) / 0.04))
    return y * e


def meow():
    dur = 0.46
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 560 + 520 * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.4
    y = pulse(f, 0.3, n) * (0.65 + 0.35 * np.sin(2 * np.pi * 34 * t))
    y = np.round(y * 6) / 6                        # a little crunch
    return y * np.minimum(1, np.minimum(t / 0.02, (dur - t) / 0.12))


def power_off():
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    f = 40 + 1400 * np.exp(-t * 11)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6)


def compose() -> np.ndarray:
    m = Mix()
    # Boot: the dial-up.
    m.add(0.05, tone((350, 440), 0.42), 0.16)
    for i, d in enumerate(NUMBER):
        m.add(DIAL_AT + i * DIGIT_GAP, tone(DTMF[d], 0.075), 0.2)
    m.add(1.50, tone((2100,), 0.55), 0.09)
    for k in range(2):
        b = tone((1000, 1500), 0.15) * np.exp(-np.arange(int(0.15 * SR)) / SR * 14)
        m.add(2.10 + k * 0.17, b, 0.18)
    m.add(2.45, handshake(0.86), 0.17, rev=0.2)

    for bar in range(WARP, OUTRO + 1):
        ch = CHORDS[bar]
        t0 = secs(bar)
        # Arpeggio chords.
        if bar < MAIN:
            m.add(t0, arp_bar(ch, swell=True), 0.10, pan=-0.3, rev=0.35)
        elif bar < OUTRO:
            gates = [0, 2, 3, 5, 6, 8, 10, 11, 13, 14] if bar < TUNNEL else list(range(16))
            m.add(t0, arp_bar(ch, gates), 0.085 if bar < TUNNEL else 0.07, pan=-0.35, rev=0.25)
        else:
            m.add(t0, arp_bar(ch, gates=[0], tau=0.7), 0.10, pan=-0.3, rev=0.5)
        # Bass.
        r = ROOT[ch]
        if bar < MAIN:
            m.add(t0, bass_note(r, 16, decay=0.8), 0.20)
        elif MAIN <= bar < TUNNEL:
            for s in range(0, 16, 2):
                m.add(secs(bar, s), bass_note(r + (12 if s % 4 else 0), 2), 0.21)
        elif TUNNEL <= bar < OUTRO:
            for s in range(16):
                m.add(secs(bar, s), bass_note(r + (12 if s % 4 == 2 else 0), 1, 0.05), 0.20)
        elif bar == OUTRO:
            m.add(t0, bass_note(r, 24, decay=1.2), 0.22)
        # Lead, with an echo on the right.
        for s, note, ln in LEAD.get(bar, []):
            y = lead_note(note, ln)
            m.add(secs(bar, s), y, 0.20, rev=0.3)
            if bar >= PIXEL:
                m.add(secs(bar, s + 3), y, 0.07, pan=0.7, rev=0.3)
        # Drums.
        kd, sn, hh = [], [], []
        if bar == WARP + 1:
            hh = [(s, 0.25 + 0.75 * s / 16) for s in range(16)]
            sn = [(s, 0.3 + 0.7 * s / 16) for s in (8, 10, 12, 13, 14, 15)]
            m.add(t0, riser(BAR), 0.10, rev=0.3)
        elif MAIN <= bar < PIXEL:
            kd = [0, 8, 10] + ([14] if bar == PIXEL - 1 else [])
            sn = [(4, 1), (12, 1)]
            hh = [(s, 1) for s in (2, 6, 10, 14)]
        elif PIXEL <= bar < TUNNEL:
            kd = [0, 7, 8] if bar % 2 else [0, 8, 10]
            sn = [(4, 1), (12, 1), (15, 0.35)]
            hh = [(s, 1 if s % 4 == 2 else 0.6) for s in range(0, 16, 2)]
        elif TUNNEL <= bar < OUTRO:
            kd = [0, 4, 8, 12] + ([6] if bar % 2 else [])
            sn = [(4, 1), (12, 1)] + ([(s, 0.4 + 0.6 * (s - 8) / 8) for s in range(8, 16)]
                                      if bar == OUTRO - 1 else [])
            hh = [(s, 1 if s % 4 == 2 else 0.45) for s in range(16)]
        elif bar == OUTRO:
            kd = [0]
        for s in kd:
            m.add(secs(bar, s), kick(), 0.55)
        for s, v in sn:
            m.add(secs(bar, s), snare(), 0.30 * v, rev=0.18)
        for s, v in hh:
            m.add(secs(bar, s), hat(open_=(bar == MAIN + 3 and s == 14)), 0.10 * v, pan=0.3)
        if bar == WARP:                       # CONNECT: the line is up
            m.add(t0, kick(), 0.6)
        if bar in (WARP, MAIN, PIXEL, TUNNEL, OUTRO):
            m.add(t0, crash(), 0.14, pan=0.2, rev=0.2)

    m.add(secs(9, 8), meow(), 0.16, pan=-0.25, rev=0.3)         # Pixel stops to say hello
    m.add(secs(17, 0), power_off(), 0.28)

    # Reverb: a decaying noise tail on the send, a little different per side.
    n = int(1.3 * SR)
    tt = np.arange(n) / SR
    wet = np.zeros_like(m.dry)
    for c in range(2):
        ir = rng.normal(0, 1, n) * np.exp(-tt * 4.2)
        ir /= np.sqrt((ir ** 2).sum())
        wet[c] = fftconvolve(m.send[c], ir)[:NS]
    out = m.dry + wet * 0.55
    out = np.tanh(out * 1.3) / np.tanh(1.3)
    out *= 0.89 / np.abs(out).max()
    f = int(0.05 * SR)
    out[:, -f:] *= np.linspace(1, 0, f)
    return out.astype(np.float32)


def spectrum(audio: np.ndarray, bands: int = 20) -> np.ndarray:
    """Bar heights 0..1 for every frame: what kaia-cava would show of this music."""
    mono = audio.mean(0)
    win = np.hanning(2048)
    freqs = np.fft.rfftfreq(2048, 1 / SR)
    edges = np.geomspace(55, 12000, bands + 1)
    idx = [np.where((freqs >= edges[i]) & (freqs < edges[i + 1]))[0] for i in range(bands)]
    out = np.zeros((NF, bands))
    cur = np.zeros(bands)
    tilt = np.linspace(0, 16, bands)            # high bands are quieter; lift them as cava does
    for fi in range(NF):
        i = int(fi / FPS * SR)
        seg = mono[max(0, i - 2048):i]
        if len(seg) < 2048:
            seg = np.pad(seg, (2048 - len(seg), 0))
        mag = np.abs(np.fft.rfft(seg * win))
        db = np.array([20 * np.log10(mag[ix].mean() + 1e-6) if len(ix) else -90 for ix in idx])
        v = np.clip((db + tilt + 6) / 46, 0, 1)
        cur = np.maximum(v, cur - 0.045)
        out[fi] = cur
    return out


# ═══ Pictures ═══════════════════════════════════════════════════════

LETTERS = {
    "K": ["XX...XX", "XX..XX.", "XX.XX..", "XXXX...", "XXX....", "XXXX...", "XX.XX..", "XX..XX.", "XX...XX"],
    "A": ["..XXX..", ".XX.XX.", "XX...XX", "XX...XX", "XXXXXXX", "XXXXXXX", "XX...XX", "XX...XX", "XX...XX"],
    "I": ["XXXX", ".XX.", ".XX.", ".XX.", ".XX.", ".XX.", ".XX.", ".XX.", "XXXX"],
}


def build_logo(block=6, depth=4):
    """KAIA in chrome: a cyan sky over a green horizon, bevelled, extruded in purple."""
    cols = []
    for i, ch in enumerate("KAIA"):
        if i:
            cols.append(np.zeros((9, 1), bool))
        cols.append(np.array([[c == "X" for c in row] for row in LETTERS[ch]]))
    face = np.kron(np.hstack(cols), np.ones((block, block), bool))
    p = depth + 2
    face = pad(face, p)
    h, w = face.shape
    rgba = np.zeros((h, w, 4), np.float32)
    body = np.zeros((h, w), bool)
    for k in range(depth, 0, -1):
        sh = np.roll(np.roll(face, k, 0), k, 1)
        body |= sh
    outline = dilate(face | body) & ~(face | body)
    rgba[outline] = [*K["bg"], 255]
    for k in range(depth, 0, -1):
        sh = np.roll(np.roll(face, k, 0), k, 1) & ~face
        c = K["purple"] * (0.35 + 0.5 * (depth - k) / depth)
        rgba[sh] = [*c, 255]
    ys = np.where(face.any(1))[0]
    top, bot = ys.min(), ys.max()
    stops = [(0.0, K["white"]), (0.28, K["cyan"]), (0.5, np.array([0, 90, 120], np.float32)),
             (0.52, K["green"] * 0.9), (1.0, np.array([10, 70, 40], np.float32))]
    for y in range(top, bot + 1):
        v = (y - top) / max(1, bot - top)
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if a <= v <= b:
                c = ca + (cb - ca) * ((v - a) / (b - a))
                break
        row = face[y]
        rgba[y, row] = [*c, 255]
    hi = face & ~np.roll(face, 1, 0) | face & ~np.roll(face, 1, 1)
    lo = face & ~np.roll(face, -1, 0) | face & ~np.roll(face, -1, 1)
    rgba[hi, :3] = np.minimum(255, rgba[hi, :3] * 0.5 + 140)
    rgba[lo, :3] *= 0.55
    return rgba, face


SUBTITLE = "ARTIFICIAL INTELLIGENCE AGENT"

CAT = {  # Pixel, the vintage-modded robot cat, facing right; two steps.
    "a": ["................",
          "..........d.d...",
          "..........ddd...",
          ".........gggggg.",
          ".........gcggcg.",
          "r........gggggg.",
          ".d.......dggggd.",
          "..dgggggggggggg.",
          "..gwwwwwwwwwgg..",
          "..gggdgggdgggg..",
          "..g.g.....g.g...",
          "..g..g....g..g.."],
    "b": ["................",
          "..........d.d...",
          "..........ddd...",
          ".........gggggg.",
          ".........gcggcg.",
          "r........gggggg.",
          ".d.......dggggd.",
          "..dgggggggggggg.",
          "..gwwwwwwwwwgg..",
          "..gggdgggdgggg..",
          "...g.g...g.g....",
          "..g...g.g...g..."],
}
CAT_COLORS = {"g": K["mid"], "d": K["dim"], "w": K["text"], "c": K["cyan"], "r": K["red"]}


def sprite(rows):
    h, w = len(rows), len(rows[0])
    out = np.zeros((h, w, 4), np.float32)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in CAT_COLORS:
                out[y, x] = [*CAT_COLORS[ch], 255]
    return out


# The link's picture on the left monitor: x, y, width, height.
FX, FY, FW, FH = 16, 10, 448, 170


def windows() -> tuple[Window, Window]:
    """Her two windows, cropped from the art to the feed's shape."""
    city = Window("window", (FW, FH), crop=(0, 22, 1280, 508), focus=(0.39, 0.35), seed=1,
                  red_box=(0.844, 0.449, 1.0, 0.942), duration=DUR, band=2 * BAR)
    bokeh = Window("bokeh", (FW, FH), crop=(0, 43, 1280, 529), focus=(0.25, 0.4), seed=2,
                   duration=DUR, band=2 * BAR)
    return city, bokeh


def build_texture(n=128):
    """The tunnel's walls: a circuit board in her colours."""
    r = np.random.default_rng(42)
    tex = np.zeros((n, n, 3), np.float32) + K["navy"]
    tex[::32, :] = K["faint"]
    tex[:, ::32] = K["faint"]
    tex[16::32, :] = K["line"]
    tex[:, 16::32] = K["line"]
    for _ in range(140):
        x, y = r.integers(0, n, 2)
        c = K["green"] if r.random() < 0.6 else K["cyan"]
        L = r.integers(6, 30)
        if r.random() < 0.5:
            tex[y, x:x + L] = c * 0.9
            x2, y2 = min(n - 1, x + L), y
        else:
            tex[y:y + L, x] = c * 0.9
            x2, y2 = x, min(n - 1, y + L)
        tex[max(0, y2 - 1):y2 + 2, max(0, x2 - 1):x2 + 2] = K["yellow"] if r.random() < 0.3 else c
    return tex


def knot_points(n=150, p=2, q=3):
    s = np.linspace(0, 2 * np.pi, n, endpoint=False)
    r = np.cos(q * s) + 2.2
    return np.stack([r * np.cos(p * s), r * np.sin(p * s), -np.sin(q * s) * 1.2], 1)


SCROLL = ("*** KAIA // ONLINE ***    HELLO {name}, WELCOME BACK ...    "
          "RUNNING ON ONE RTX 3060 AND A LOT OF COFFEE ...    "
          "GREETINGS TO PIXEL, LUCKY, NALA, MARLEY AND EVERYONE IN KAIA-OPOLIS ...    "
          "THE TANK IS STILL EMPTY, THE NEON SIGN STILL FLICKERS ...    "
          "960X270, 140 BPM, NOT ONE GPU CYCLE TAKEN FROM THE LORA    ")
SCROLL_SPEED = 205.0      # px a second
SCROLL_Y = 202            # top of the glyphs at rest


def build_scroller(s: str):
    m = text_mask(F24, s)
    h, w = m.shape
    m = pad(m, 2)
    rgba = np.zeros(m.shape + (4,), np.float32)
    out = dilate(m) & ~m
    shadow = np.roll(np.roll(m, 2, 0), 2, 1) & ~m & ~out
    rgba[shadow] = [0, 0, 0, 150]
    rgba[out] = [*K["bg"], 255]
    stops = [K["white"], K["yellow"], K["orange"], K["pink"], K["purple"]]
    for y in range(m.shape[0]):
        v = np.clip((y - 2) / (h - 1), 0, 1) * (len(stops) - 1)
        i = min(int(v), len(stops) - 2)
        c = stops[i] + (stops[i + 1] - stops[i]) * (v - i)
        rgba[y, m[y]] = [*c, 255]
    return rgba


# ═══ The intro ══════════════════════════════════════════════════════


class Intro:
    def __init__(self, name: str):
        self.name = name.upper()
        self.audio = compose()
        self.mono = self.audio.mean(0)
        self.spec = spectrum(self.audio)
        self.city, self.bokeh = windows()
        sample = np.concatenate([w.big[::4, ::4].reshape(-1, 3) for w in (self.city, self.bokeh)])
        self.palette = build_palette(sample.reshape(-1, 1, 3))
        self.strikes = [secs(MAIN), secs(MAIN) + 0.11, secs(MAIN + 2, 8), secs(TUNNEL), secs(TUNNEL) + 0.12]
        self.lut = build_lut(self.palette)
        self.logo, self.logo_face = build_logo()
        self.logo_x = HALF + (HALF - self.logo.shape[1]) // 2
        self.logo_y = 30
        self.scroll = build_scroller(SCROLL.format(name=self.name))
        self.tex = build_texture()
        self.knot = knot_points()
        self.cat = {k: sprite(v) for k, v in CAT.items()}
        r = np.random.default_rng(3)
        ns = 900
        self.stars = np.stack([r.uniform(-3.2, 3.2, ns), r.uniform(-1.1, 1.1, ns), r.uniform(0, 1, ns)], 1)
        self.star_col = np.where(r.random(ns)[:, None] < 0.25, K["cyan"],
                                 np.where(r.random(ns)[:, None] < 0.12, K["green"], K["text"]))
        ts = np.arange(NF + 1) / FPS
        speed = np.interp(ts / BAR, [0, 2, 2.2, 3.5, 4, 8, 12, 16, 16.5, 17.75],
                          [0, 0, 1.4, 0.9, 0.35, 0.3, 0.3, 0.3, 0.12, 0.05])
        self.travel = np.cumsum(speed) / FPS
        self.speed = speed
        ys, xs = np.nonzero(self.logo[..., 3] > 0)
        self.lp = (ys, xs)
        self.lp_start = np.stack([r.uniform(-300, 300, len(ys)) + self.logo_x + xs,
                                  r.uniform(-200, 200, len(ys)) + self.logo_y + ys], 1)
        self.lp_delay = r.uniform(0, 0.25, len(ys)) + (xs / xs.max()) * 0.2
        gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
        self.gx, self.gy = gx, gy
        self.static = np.random.default_rng(5)

    # ── backgrounds ──
    def starfield(self, img, fi, fade=1.0):
        z = 0.03 + (self.stars[:, 2] - self.travel[fi]) % 0.97
        sp = self.speed[fi]
        zt = np.minimum(z + sp * 0.06 + 0.004, 1.2)
        f = 150.0
        bright = np.clip((1 - z) ** 1.4 * (1.3 + sp), 0, 1) * fade
        flat = img.reshape(-1, 3)
        for k in np.linspace(0, 1, 7 if sp > 0.5 else 2):
            zz = z + (zt - z) * k
            x = (HALF + self.stars[:, 0] / zz * f).astype(int)
            y = (H / 2 + self.stars[:, 1] / zz * f).astype(int)
            ok = (x >= 0) & (x < W) & (y >= 0) & (y < H)
            idx = y[ok] * W + x[ok]
            val = self.star_col[ok] * (bright[ok] * (1 - k * 0.8))[:, None]
            for c in range(3):
                np.maximum.at(flat[:, c], idx, val[:, c])

    def copper(self, img, t, amp=1.0):
        y = np.arange(H, dtype=np.float32)
        col = np.zeros((H, 3), np.float32)
        alpha = np.zeros(H, np.float32)
        bars = [(math.cos(t * 1.7 + i * 0.6), i) for i in range(7)]
        for depth, i in sorted(bars):
            cy = H / 2 - 18 + 92 * math.sin(t * 1.7 + i * 0.6)
            prof = np.clip(1 - np.abs(y - cy) / 9, 0, 1)
            shade = 0.55 + 0.45 * (depth + 1) / 2
            r = RAMPS[HUES[i % len(HUES)]]
            ci = np.clip((prof * (len(r) - 0.01)).astype(int), 0, len(r) - 1)
            c = np.array(r)[ci] * shade
            m = prof > 0.02
            col[m] = c[m]
            alpha[m] = np.maximum(alpha[m], 0.92 * amp)
        img[:] = img * (1 - alpha[:, None, None]) + col[:, None, :] * alpha[:, None, None]

    def plasma(self, img, t, bright=0.5):
        x, y = self.gx, self.gy
        cx = HALF + 260 * math.sin(t * 0.37)
        v = (np.sin(x * 0.029 + t * 1.1) + np.sin(y * 0.047 - t * 1.4)
             + np.sin((x + y) * 0.021 + t * 0.6)
             + np.sin(np.sqrt((x - cx) ** 2 + (y - 135) ** 2) * 0.052 - t * 1.8))
        stops = [K["navy"], K["purple"], K["pink"], K["navy"], K["cyan"], K["green"], K["navy"]]
        g = np.concatenate([np.linspace(a, b, 40, endpoint=False) for a, b in zip(stops, stops[1:])])
        i = ((v + 4) / 8 * len(g) * 1.6 + t * 55).astype(int) % len(g)
        img[:] = g[i] * bright

    def tunnel(self, img, t, flash=0.0):
        n = self.tex.shape[0]
        for half in (0, 1):
            x0 = half * HALF
            sl = slice(x0, x0 + HALF)
            cx = x0 + HALF / 2 + 70 * math.sin(t * 0.9 + half * math.pi)
            cy = H / 2 + 38 * math.sin(t * 1.2 + half * 1.7)
            dx = self.gx[:, sl] - cx
            dy = self.gy[:, sl] - cy
            dist = np.sqrt(dx * dx + dy * dy) + 1
            ang = np.arctan2(dy, dx)
            u = ((ang / (2 * np.pi)) * n * 4 + t * 22 * (1 if half else -1)).astype(int) % n
            v = (n * 26 / dist + t * 46).astype(int) % n
            shade = np.clip(dist / 170, 0, 1) ** 0.9
            img[:, sl] = self.tex[v, u] * (shade * (1 + flash))[..., None]

    # ── things ──
    def lightning(self, t):
        return min(1.2, sum(math.exp(-(t - s) / 0.07) for s in self.strikes if 0 <= t - s < 0.6))

    def feed(self, img, fi, t, b, reveal=1.0):
        """The link: Kaia at her window, live, filling in out of static as the line comes up.

        The city window first; the plasma cuts to the second, the tunnels cut back, and
        each cut is a moment of static.
        """
        if PIXEL <= b < TUNNEL:
            win, seg0, seg1 = self.bokeh, PIXEL, TUNNEL
        elif b >= TUNNEL:
            win, seg0, seg1 = self.city, TUNNEL, END_BAR
        else:
            win, seg0, seg1 = self.city, WARP + 1, PIXEL
        zoom = 1 + 0.07 * min(1.0, max(0.0, (b - seg0) / (seg1 - seg0))) ** 1.5
        pic = win.render(t, zoom, kick=float(self.spec[min(fi, NF - 1), :3].mean()), flash=self.lightning(t))
        lum = pic.mean(-1, keepdims=True)
        pic = (lum + (pic - lum) * 1.3) * 1.12        # a little richer: the palette dulls it
        # Static: while the link comes up, and for a moment at each cut.
        cut = max(max(0.0, 1 - abs(t - secs(e)) / 0.2) for e in (PIXEL, TUNNEL))
        amount = max(1 - reveal, cut)
        if amount > 0:
            yy, xx = np.mgrid[0:FH, 0:FW]
            hide = BAYER8[yy % 8, xx % 8] >= 1 - amount
            nz = self.static.random((FH, FW)) * 255
            pic[hide] = np.stack([nz * 0.2, nz * 0.9, nz * 0.5], -1)[hide]
        # A brighter line rolls down the picture, over scanlines.
        roll = int((t * 40) % (FH + 30)) - 15
        band = pic[max(0, roll):max(0, roll + 3)]
        band[:] = np.minimum(255, band * 1.25 + 12)
        pic[1::3] *= 0.9
        if self.glitch(t):
            k = int(t * 1000) % 7
            for y0 in range(k * 9 % FH, FH, 23):
                pic[y0:y0 + 4] = np.roll(pic[y0:y0 + 4], (k % 3 - 1) * 4, 1)
        img[FY:FY + FH, FX:FX + FW] = pic
        # Brackets round the picture and the meter under it.
        px, py, pw, ph = FX - 4, FY - 4, FW + 8, FH + 24
        br = np.zeros((ph, pw), bool)
        for sy, sx in ((0, 0), (0, pw - 8), (ph - 1, 0), (ph - 1, pw - 8)):
            br[sy, sx:sx + 8] = True
        for sy, sx in ((0, 0), (0, pw - 1), (ph - 8, 0), (ph - 8, pw - 1)):
            br[sy:sy + 8, sx] = True
        blit_mask(img, np.roll(np.roll(br, 1, 0), 1, 1), px, py, K["bg"])
        blit_mask(img, br, px, py, K["cyan"])
        text(img, F12, "KAIA // LINK", FX + 5, FY + 3, K["cyan"])
        live = (int(t * 2) % 2 == 0)
        blit_mask(img, np.ones((4, 4), bool), FX + FW - 10, FY + 7, K["green"] if live else K["faint"])
        # The music, the way kaia-cava draws it, rising over the foot of the picture.
        sp = self.spec[min(fi, NF - 1)]
        by = FY + FH + 15
        bw = FW // len(sp)
        for i, v in enumerate(sp):
            for j in range(int(v * 9)):
                c = K["green"] if j < 5 else K["yellow"] if j < 7 else K["red"]
                img[by - 3 * j - 1:by - 3 * j + 1, FX + i * bw + 3:FX + (i + 1) * bw - 3] = c

    def glitch(self, t):
        b = t / BAR
        if not (TUNNEL <= b < OUTRO):
            return False
        s = (b * 16) % 16
        return any(0 <= s - k < 0.5 for k in (4, 12))

    def draw_logo(self, img, t, wobble=3.0, bounce=7.0, alpha=1.0, y=None):
        y0 = self.logo_y if y is None else y
        beat = (t / BEAT) % 1
        y0 = int(y0 - bounce * math.sin(math.pi * beat) ** 2)
        logo = self.logo
        h, w = logo.shape[:2]
        shifted = np.zeros_like(logo)
        for r in range(h):
            dx = int(round(wobble * math.sin(r * 0.21 + t * 5.3)))
            shifted[r] = np.roll(logo[r], dx, 0)
        # A glint crosses the chrome once a bar.
        g = ((t / BAR) % 1) * (w + h) * 1.6 - h
        yy, xx = np.mgrid[0:h, 0:w]
        shine = (np.abs(xx + yy * 0.6 - g) < 4) & (shifted[..., 3] > 0) & self.logo_face_rolled(shifted)
        shifted[shine, :3] = np.minimum(255, shifted[shine, :3] * 0.4 + 170)
        blit_rgba(img, shifted, self.logo_x, y0, alpha)
        return y0

    def logo_face_rolled(self, shifted):
        return shifted[..., :3].sum(-1) > 200

    def assemble_logo(self, img, t, t0, t1):
        p = (t - t0) / (t1 - t0)
        k = ease_out((p - self.lp_delay) / 0.55)
        ys, xs = self.lp
        x = (self.lp_start[:, 0] + (self.logo_x + xs - self.lp_start[:, 0]) * k).astype(int)
        y = (self.lp_start[:, 1] + (self.logo_y + ys - self.lp_start[:, 1]) * k).astype(int)
        on = (k > 0.001) & (x >= 0) & (x < W) & (y >= 0) & (y < H)
        img[y[on], x[on]] = self.logo[ys[on], xs[on], :3]

    def subtitle(self, img, t, alpha=1.0, y=None):
        y = (self.logo_y + self.logo.shape[0] + 6) if y is None else y
        x0 = HALF + (HALF - 6 * len(SUBTITLE)) // 2
        for i, ch in enumerate(SUBTITLE):
            if ch == " ":
                continue
            c = K[HUES[int(i * 0.5 + t * 6) % len(HUES)]]
            text(img, F12, ch, x0 + i * 6, y + int(2 * math.sin(t * 4 + i * 0.5)), c, alpha)

    def scroller(self, img, t, t0, drop=0.0):
        pos = W - (t - t0) * SCROLL_SPEED
        xs = np.arange(W)
        col = (xs - pos).astype(int)
        ok = (col >= 0) & (col < self.scroll.shape[1])
        if not ok.any():
            return
        dy = np.round(10 * np.sin(xs * 0.028 - t * 3.3)).astype(int)
        hs = self.scroll.shape[0]
        top = SCROLL_Y + int(drop)
        for r in range(hs):
            yy = top + r + dy
            m = ok & (yy >= 0) & (yy < H)
            src = self.scroll[r, col[m]]
            a = src[:, 3:4] / 255
            img[yy[m], xs[m]] = img[yy[m], xs[m]] * (1 - a) + src[:, :3] * a
            # The reflection under it, rippling and dim.
            ry = top + 2 * hs - r + 1 + dy
            rx = np.clip(xs + int(round(2 * math.sin(r * 0.8 + t * 7))), 0, W - 1)
            m2 = ok & (ry >= 0) & (ry < H)
            src = self.scroll[r, col[m2]]
            a = src[:, 3:4] / 255 * 0.28
            tint = src[:, :3] * np.array([0.35, 0.6, 1.0], np.float32)
            img[ry[m2], rx[m2]] = img[ry[m2], rx[m2]] * (1 - a) + tint * a
        return dy

    def walk_cat(self, img, t):
        b = t / BAR
        if not (PIXEL <= b < TUNNEL):
            return
        stop_x = 392.0
        if b < 9.5:
            x = -16 + (stop_x + 16) * (b - PIXEL) / 1.5
            step_rate = 4
        elif b < 10.5:
            x, step_rate = stop_x, 0
        else:
            x = stop_x + (W + 20 - stop_x) * ((b - 10.5) / 1.5) ** 1.3
            step_rate = 8
        frame = "a" if step_rate == 0 or int(t * step_rate) % 2 == 0 else "b"
        xi = int(x)
        ground = SCROLL_Y + 1 + int(round(10 * math.sin((xi + 16) * 0.028 - t * 3.3)))
        hop = int(3 * abs(math.sin(math.pi * t / BEAT))) if step_rate else 0
        spr = self.cat[frame].repeat(2, 0).repeat(2, 1)
        blit_rgba(img, spr, xi, ground - spr.shape[0] - hop)
        if 9.5 <= b < 10.4:
            bub = "MRRP!"
            bx, by = xi + 18, ground - spr.shape[0] - 16
            box = np.ones((14, 6 * len(bub) + 6), bool)
            blit_mask(img, box, bx - 3, by - 1, K["text"])
            blit_mask(img, np.ones((3, 3), bool), bx, by + 13, K["text"])
            text(img, F12, bub, bx, by, K["bg"], shadow=False)

    def dot_knot(self, img, t, cx, cy, scale=19.0):
        p = self.knot
        a, b = t * 0.9, t * 0.55
        ca, sa, cb, sb = math.cos(a), math.sin(a), math.cos(b), math.sin(b)
        x = p[:, 0] * ca - p[:, 2] * sa
        z = p[:, 0] * sa + p[:, 2] * ca
        y = p[:, 1] * cb - z * sb
        z = p[:, 1] * sb + z * cb
        d = 7 / (7 + z)
        sx = (cx + x * scale * d).astype(int)
        sy = (cy + y * scale * d).astype(int)
        order = np.argsort(-z)
        r = RAMPS["cyan"] + RAMPS["green"][3:]
        ball = np.array([[0, 1, 1, 0], [1, 1, 1, 1], [1, 1, 1, 1], [0, 1, 1, 0]], bool)
        small = np.array([[0, 1, 0], [1, 1, 1], [0, 1, 0]], bool)
        for i in order:
            k = int(np.clip((1 - (z[i] + 3.4) / 6.8) * len(r), 0, len(r) - 1))
            m = ball if z[i] < 0.4 else small
            blit_mask(img, m, sx[i] - 1, sy[i] - 1, K["bg"])
            blit_mask(img, m, sx[i] - 2, sy[i] - 2, r[k])
            if z[i] < 0:
                img[np.clip(sy[i] - 1, 0, H - 1), np.clip(sx[i] - 1, 0, W - 1)] = K["white"]

    def boot(self, img, t):
        cursor = int(t * 4) % 2 == 0
        lines = []
        x0, y0 = 8, 8
        lines.append((0.0, "KAIA BIOS v4.86   (C) KAIA-OPOLIS"))
        lines.append((0.15, "CPU: 486DX2-66 ............ OK"))
        if t >= 0.5:
            kb = int(min(640, (t - 0.5) / 0.8 * 640)) // 16 * 16
            lines.append((0.5, f"MEMORY TEST: {kb:3d}K" + (" OK" if t > 1.32 else "")))
        lines.append((1.40, "PIXEL.SYS ................. PURRING"))
        flick = "FLICKERING" if (int(t * 23) % 5) else ""
        lines.append((1.85, "NEON.SIGN ................. " + flick))
        lines.append((2.30, "PERSONA.DAT ............... LOADED"))
        lines.append((2.75, "LINKING TO KAIA-OPOLIS ..."))
        last = None
        for i, (ts, s) in enumerate(lines):
            if t < ts:
                break
            n = len(s) if i in (0, 2) else int((t - ts) * 75)
            shown = s[:n]
            c = K["green"] if i else K["cyan"]
            text(img, F16, shown, x0, y0 + i * 17, c)
            last = (x0 + 8 * len(shown), y0 + i * 17)
        if last and cursor:
            img[last[1] + 2:last[1] + 15, last[0]:last[0] + 8] = K["green"]
        # The modem, on the primary monitor.
        mx = HALF + 8
        rows = []
        if t >= 0.05:
            rows.append(("ATZ"[:max(0, int((t - 0.05) * 20))], K["text"]))
        if t >= 0.32:
            rows.append(("OK", K["green"]))
        if t >= 0.45:
            digits = sum(1 for i in range(len(NUMBER)) if t >= DIAL_AT + i * DIGIT_GAP)
            rows.append(("ATDT" + NUMBER[:digits], K["text"]))
        if t >= 3.25:
            rows.append(("CONNECT 56000", K["yellow"]))
        for i, (s, c) in enumerate(rows):
            text(img, F16, s, mx, y0 + i * 17, c)
        if rows and cursor and t < 3.25:
            s = rows[-1][0]
            img[y0 + (len(rows) - 1) * 17 + 2:y0 + (len(rows) - 1) * 17 + 15,
                mx + 8 * len(s):mx + 8 * len(s) + 8] = K["green"]
        # The handshake on a scope.
        if 1.45 <= t < 3.32:
            i = int(t * SR)
            seg = self.mono[i:i + 1200]
            if len(seg) == 1200:
                yy = (150 - seg[np.linspace(0, 1199, HALF - 32).astype(int)] * 260).astype(int)
                yy = np.clip(yy, 90, 210)
                for k in range(len(yy) - 1):
                    a, b = sorted((yy[k], yy[k + 1]))
                    img[a:b + 1, mx + 8 + k] = K["green"]
                grid = np.zeros((121, HALF - 32), bool)
                grid[::20, ::4] = True
                grid[:, ::40] |= np.arange(121)[:, None] % 4 == 0
                blit_mask(img, grid, mx + 8, 90, K["faint"])

    def crt(self, img, p, off=False):
        """Squash each monitor's picture to a line (and, switching off, to a dot)."""
        out = np.zeros_like(img)
        for half in (0, 1):
            sl = slice(half * HALF, (half + 1) * HALF)
            src = img[:, sl]
            if not off:
                v = max(p, 0.004)
                hscale = 1.0
            else:
                v = max(1 - p / 0.45, 0.006) if p < 0.45 else 0.006
                hscale = 1.0 if p < 0.45 else max(1 - (p - 0.45) / 0.35, 0.004)
            ys = np.arange(H)
            sy = (H / 2 + (ys - H / 2) / v).astype(int)
            xs = np.arange(HALF)
            sx = (HALF / 2 + (xs - HALF / 2) / hscale).astype(int)
            oky = (sy >= 0) & (sy < H)
            okx = (sx >= 0) & (sx < HALF)
            sub = np.zeros_like(src)
            sub[np.ix_(oky, okx)] = src[np.ix_(sy[oky], sx[okx])]
            gain = 1 + (1 - v) * 2.5 if not off else 1 + (1 - v) * 1.5
            if off and p >= 0.45:
                line = np.zeros_like(sub)
                yc = H // 2
                wl = int(HALF * hscale)
                line[yc - 1:yc + 1, HALF // 2 - wl // 2:HALF // 2 + wl // 2 + 1] = K["white"]
                sub = line * (1 - max(0, p - 0.8) / 0.2)
            out[:, sl] = np.clip(sub * gain, 0, 255)
        img[:] = out

    def frame(self, fi):
        t = fi / FPS
        b = t / BAR
        img = np.zeros((H, W, 3), np.float32) + K["bg"]
        if b < WARP:
            self.boot(img, t)
            return quantize(img, self.palette, self.lut, 10)

        # Backgrounds.
        if b < PIXEL:
            self.starfield(img, fi)
            if b >= MAIN:
                self.copper(img, t, amp=min(1, (b - MAIN) * 4))
        elif b < TUNNEL:
            self.plasma(img, t)
        elif b < OUTRO:
            kick = (b * 4) % 1
            self.tunnel(img, t, flash=0.5 * max(0, 1 - kick * 5))
        else:
            self.starfield(img, fi, fade=max(0.0, 1 - (b - OUTRO) / 1.2))

        # The line is up: say so on each monitor while the stars go by.
        if WARP <= b < WARP + 1:
            fade = min(1.0, (WARP + 1 - b) * 3)
            if int(t * 6) % 4:
                for s, cx in (("56000 BPS", HALF // 2), ("LINK ESTABLISHED", HALF + HALF // 2)):
                    text(img, F24, s, cx - 6 * len(s), H // 2 - 12, K["green"], fade)

        # The link, from the warp on.
        if b >= WARP + 1:
            self.feed(img, fi, t, b, reveal=min(1, (b - WARP - 1) / 0.85))

        # The logo.
        if WARP + 1 <= b < MAIN:
            self.assemble_logo(img, t, secs(WARP + 1), secs(MAIN))
        elif MAIN <= b < PIXEL:
            self.draw_logo(img, t)
            self.subtitle(img, t)
        elif PIXEL <= b < TUNNEL:
            self.draw_logo(img, t, wobble=2, bounce=4, y=14)
            self.dot_knot(img, t, HALF + HALF // 2, 142)
        elif TUNNEL <= b < OUTRO:
            self.draw_logo(img, t, wobble=6, bounce=10, y=58)
            self.subtitle(img, t, y=58 + self.logo.shape[0] + 6)
        elif b >= OUTRO:
            self.draw_logo(img, t, wobble=max(0, 3 * (1 - (b - OUTRO))), bounce=0, y=40)
            msg = f"WELCOME BACK, {self.name}"
            n = int(max(0, t - secs(OUTRO, 2)) * 16)
            shown = msg[:n]
            x = HALF + (HALF - 12 * len(msg)) // 2
            text(img, F24, shown, x, 132, K["text"])
            if int(t * 4) % 2 == 0:
                img[134:154, x + 12 * len(shown):x + 12 * len(shown) + 12] = K["green"]
            if t >= secs(OUTRO, 6):
                text(img, F16, "ALL SYSTEMS NOMINAL", FX + (FW - 8 * 19) // 2, 214, K["green"])

        # The scroller, and Pixel walking on it.
        if MAIN <= b < OUTRO + 0.5:
            drop = 0.0 if b < OUTRO else ((b - OUTRO) / 0.5) ** 2 * 90
            self.scroller(img, t, secs(MAIN), drop)
        self.walk_cat(img, t)

        # Flashes on the big moments.
        flash = 0.0
        for at, amount in ((WARP, 1.0), (MAIN, 0.7), (PIXEL, 0.6), (TUNNEL, 0.7), (OUTRO, 0.6)):
            d = t - secs(at)
            if 0 <= d < 0.35:
                flash = max(flash, amount * (1 - d / 0.35) ** 2)
        if flash:
            img[:] = img + (255 - img) * flash

        # Monitors switching on and off.
        if WARP <= b < WARP + 0.14:
            self.crt(img, (b - WARP) / 0.14)
        if b >= 17.0:
            self.crt(img, min(1.0, (b - 17.0) / 0.55), off=True)
        return quantize(img, self.palette, self.lut)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(OUT / "kaia-intro.mkv"))
    ap.add_argument("--stills", help="comma-separated seconds: write those frames as PNGs instead")
    ap.add_argument("--share", action="store_true", help="also write a 3840x1080 mp4 next to --out")
    ap.add_argument("--name", default=os.environ.get("KAIA_INTRO_NAME", "EKCO"))
    args = ap.parse_args()

    intro = Intro(args.name)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.stills:
        for s in args.stills.split(","):
            fi = min(NF - 1, int(float(s) * FPS))
            p = out.with_name(f"still-{float(s):05.2f}.png")
            Image.fromarray(intro.frame(fi)).resize((W * 2, H * 2), Image.NEAREST).save(p)
            print(p)
        return

    wav = out.with_suffix(".wav")
    import wave
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((intro.audio.T * 32767).astype("<i2").tobytes())
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264rgb", "-preset", "slow", "-crf", "18",
           "-c:a", "flac", "-shortest", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(NF):
        ff.stdin.write(intro.frame(fi).tobytes())
        if fi % 120 == 0:
            print(f"\r{fi / FPS:5.1f}/{DUR:.1f} s", end="", file=sys.stderr, flush=True)
    ff.stdin.close()
    if ff.wait():
        sys.exit("ffmpeg failed")
    print(f"\r{out} ({out.stat().st_size / 1e6:.1f} MB, {DUR:.1f} s)", file=sys.stderr)
    if args.share:
        share = out.with_name(out.stem + "-share.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out), "-vf",
                        "scale=3840:1080:flags=neighbor", "-c:v", "libx264", "-preset", "slow", "-crf", "16",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", str(share)], check=True)
        print(share, file=sys.stderr)
    wav.unlink()


if __name__ == "__main__":
    main()
