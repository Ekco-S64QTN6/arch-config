#!/usr/bin/env python3
"""KAIA // CRACKTRO: the login intro as a turn-of-the-millennium console cracktro.

About 36 seconds across both monitors at 1280x360 (640x360 a monitor, shown at
3x on 3840x1080) in 16-bit colour. The tune is electro-pop in the manner of the
early-nineties German synth records, written and synthesised here: a sequencer
arpeggio in chip pulses, a bouncing octave bass, string-machine chords, a
singing lead, and a robot voice that says her name.

An NFO loader. Then Kaia at her window fills the left monitor: rain running
down the glass behind her, the city's lights twinkling, the neon stuttering,
her circuitry pulsing with the kick, lightning on the drops. On the right a
chrome KAIA in solid 3D swings and bounces on the beat over copper bars, over
a release list, greetings on a Julia fractal and credits on a rotozoomer. A
glenz vector hangs in her room beside the channels' VU meters, a sine scroller
runs across both screens with Pixel walking on it, and both CRTs switch off
onto the desktop. Everything is drawn and played from code, frame by frame, on
the CPU, the same every time.

    python3 cracktro.py                      # ~/.local/share/kaia-desktop/intro/kaia-cracktro.mkv
    python3 cracktro.py --stills 2.5,9,22    # PNGs of those seconds, for a look
    python3 cracktro.py --share              # also kaia-cracktro-share.mp4, 3840x1080, to post
    python3 cracktro.py --name EKCO          # who it welcomes back
    python3 cracktro.py --make-art DIR       # recrop art/ from the Kaia images in DIR

`kaia-intro cracktro` plays it. Needs numpy, scipy, Pillow, ffmpeg and the
Terminus bitmap fonts (terminus-font).
"""
from __future__ import annotations

import argparse
import datetime
import gzip
import math
import multiprocessing as mp
import os
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, PcfFontFile
from scipy.signal import butter, fftconvolve, lfilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from window import ART, Window  # noqa: E402  (the picture of her both intros share)

FONTS = Path("/usr/share/fonts/misc")
CACHE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "kaia-desktop" / "intro"
OUT = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "kaia-desktop" / "intro"

W, H = 1280, 360           # both monitors side by side, a third of 3840x1080
HALF = W // 2              # the left monitor is x < HALF, the right (primary) x >= HALF
FPS = 60
SR = 48000
BPM = 128
BEAT = 60 / BPM
BAR = 4 * BEAT
STEP = BEAT / 4

# Sections, in bars.
LOAD, BUILD, MAIN, FRACT, FINAL, OUTRO = 0, 2, 4, 12, 14, 18
END_BAR = OUTRO + 1.5
DUR = END_BAR * BAR
NF = int(round(DUR * FPS))
NS = int(round(DUR * SR))

# Layout: the right monitor has a copper line under the logo; one runs under both for the scroller.
TOP_LINE, LOW_LINE = 168, 286
MID_Y = TOP_LINE + 5
SCROLL_Y = 298
SH = LOW_LINE              # the window on the left monitor fills everything above the scroller

# Where the pictures come from, for --make-art: file, first row, mirrored.
ART_SOURCES = {"window": ("kaia_45.png", 10, False), "bokeh": ("kaia_51.png", 200, True)}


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


RAMPS = {h: np.array(ramp(K[h])) for h in HUES}


def cycle_lut(n: int = 256) -> np.ndarray:
    """Her hues round a wheel, for copper and rainbow text."""
    stops = [K[h] for h in ("cyan", "green", "yellow", "orange", "pink", "purple", "cyan")]
    seg = n // (len(stops) - 1)
    out = np.concatenate([np.linspace(a, b, seg, endpoint=False) for a, b in zip(stops, stops[1:])])
    return np.concatenate([out, out[:n - len(out)]]) if len(out) < n else out[:n]


WHEEL = cycle_lut()


def grad(t, stops):
    """Colours along `t` through (position, rgb) stops."""
    xs = [s[0] for s in stops]
    cols = np.array([s[1] for s in stops], np.float32)
    return np.stack([np.interp(t, xs, cols[:, c]) for c in range(3)], -1).astype(np.float32)


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_in_out(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def secs(bar, step=0.0):
    return bar * BAR + step * STEP


# ── Fonts and drawing ───────────────────────────────────────────────


def bitmap_font(name: str) -> ImageFont.ImageFont:
    out = CACHE / "fonts" / name
    if not out.with_suffix(".pil").exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(FONTS / f"{name}.pcf.gz") as f:
            PcfFontFile.PcfFontFile(f).save(str(out))
    return ImageFont.load(str(out.with_suffix(".pil")))


F12, F16, F24, F32 = (bitmap_font(n) for n in ("ter-x12b", "ter-x16b", "ter-x24b", "ter-x32b"))
CELL = {id(F12): (6, 12), id(F16): (8, 16), id(F24): (12, 24), id(F32): (16, 32)}


def text_mask(font, s: str) -> np.ndarray:
    cw, ch = CELL[id(font)]
    im = Image.new("L", (max(1, cw * len(s)), ch))
    ImageDraw.Draw(im).text((0, 0), s, font=font, fill=255)
    return np.asarray(im) > 127


def blit_mask(img, mask, x, y, color, alpha=1.0):
    """Paint `color` (rgb, or an array the mask's size) where `mask` is set, its top left at x, y."""
    hh, ww = img.shape[:2]
    h, w = mask.shape
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, ww), min(y + h, hh)
    if x0 >= x1 or y0 >= y1:
        return
    m = mask[y0 - y:y1 - y, x0 - x:x1 - x]
    reg = img[y0:y1, x0:x1]
    col = np.asarray(color, np.float32)
    if col.ndim == 3:
        col = col[y0 - y:y1 - y, x0 - x:x1 - x][m]
    reg[m] = reg[m] * (1 - alpha) + col * alpha


def blit_rgba(img, rgba, x, y, alpha=1.0):
    hh, ww = img.shape[:2]
    h, w = rgba.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, ww), min(y + h, hh)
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


def shade_box(img, x, y, w, h, alpha=0.6):
    """A see-through dark panel with a faint frame, for text over a busy background."""
    reg = img[max(y, 0):y + h, max(x, 0):x + w]
    reg[:] = reg * (1 - alpha) + K["navy"] * alpha
    img[y, x:x + w] = img[y, x:x + w] * (1 - alpha) + K["faint"] * alpha
    img[y + h - 1, x:x + w] = img[y + h - 1, x:x + w] * (1 - alpha) + K["faint"] * alpha


def mosaic(img, k: int):
    """Big square pixels, k across: the classic way a picture resolves."""
    if k > 1:
        h, w = img.shape[:2]
        img[:] = img[::k, ::k].repeat(k, 0).repeat(k, 1)[:h, :w]


# ── 16-bit colour ───────────────────────────────────────────────────

BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16
DITH = np.tile(BAYER4, (H // 4, W // 4))[:, :, None]
LEVELS = np.array([31, 63, 31], np.float32)


def to565(img: np.ndarray) -> np.ndarray:
    """RGB565 with an ordered dither, as a 16-bit framebuffer of the time showed it."""
    q = np.floor(np.clip(img, 0, 255) / 255 * LEVELS + DITH)
    return (np.minimum(q, LEVELS) * (255 / LEVELS)).astype(np.uint8)


# ═══ Music ══════════════════════════════════════════════════════════

rng = np.random.default_rng(2026)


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


def saw(freq, n, phase0=0.0):
    dt = np.broadcast_to(np.asarray(freq, np.float64), (n,)) / SR
    ph = (phase0 + np.cumsum(dt)) % 1.0
    return 2 * ph - 1 - polyblep(ph, dt)


def pulse(freq, duty, n):
    dt = np.broadcast_to(np.asarray(freq, np.float64), (n,)) / SR
    ph = np.cumsum(dt) % 1.0
    y = np.where(ph < duty, 1.0, -1.0) + polyblep(ph, dt) - polyblep((ph - duty) % 1.0, dt)
    return y - (2 * duty - 1)


def adsr(gate, a, d, s, r):
    ng, nr = max(1, int(gate * SR)), int(r * SR)
    t = np.arange(ng) / SR
    e = np.where(t < a, t / a, s + (1 - s) * np.exp(-(t - a) / d))
    rel = e[-1] * np.exp(-np.arange(nr) / SR / (r / 5)) if nr else np.zeros(0)
    return np.concatenate([e, rel])


def lowpass(x, fc, order=2):
    b, a = butter(order, min(fc, SR * 0.45) / (SR / 2))
    return lfilter(b, a, x)


def highpass(x, fc, order=2):
    b, a = butter(order, fc / (SR / 2), "high")
    return lfilter(b, a, x)


def bandpass(x, lo, hi):
    b, a = butter(2, [lo / (SR / 2), hi / (SR / 2)], "band")
    return lfilter(b, a, x)


def sweep_lowpass(x, fc, block=256):
    """A lowpass whose cutoff follows `fc` (one value a sample), a block at a time."""
    out = np.empty_like(x)
    zi = np.zeros(2)
    for i in range(0, len(x), block):
        b, a = butter(2, min(fc[i], SR * 0.45) / (SR / 2))
        out[i:i + block], zi = lfilter(b, a, x[i:i + block], zi=zi)
    return out


def resonate(x, freqs, bw, block=64):
    """One formant: a two-pole resonator at `freqs` (one value a sample), unity gain at DC."""
    out = np.empty_like(x)
    z = np.zeros(2)
    c = -math.exp(-2 * math.pi * bw / SR)
    for i in range(0, len(x), block):
        b = 2 * math.exp(-math.pi * bw / SR) * math.cos(2 * math.pi * freqs[i] / SR)
        out[i:i + block], z = lfilter([1 - b - c], [1, -b, -c], x[i:i + block], zi=z)
    return out


def crunch(x, hold=2, bits=11):
    """The grit of a tracker sample: held at a lower rate, fewer bits."""
    y = np.repeat(x[::hold], hold)[:len(x)]
    q = 2 ** (bits - 1)
    return np.round(y * q) / q


# ── Instruments ──


def kick():
    n = int(0.34 * SR)
    t = np.arange(n) / SR
    f = 46 + 112 * np.exp(-t * 30) + 220 * np.exp(-t * 190)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7.5)
    c = int(0.003 * SR)
    y[:c] += rng.uniform(-1, 1, c) * np.linspace(0.6, 0, c)
    return np.tanh(y * 1.6) / np.tanh(1.6)


def snare():
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    nz = bandpass(rng.uniform(-1, 1, n), 1200, 7000) * np.exp(-t * 17)
    return nz * 0.85 + np.sin(2 * np.pi * 190 * t) * np.exp(-t * 32) * 0.65


def clap():
    n = int(0.3 * SR)
    t = np.arange(n) / SR
    env = np.zeros(n)
    for off in (0.0, 0.008, 0.017):
        env += (t >= off) * np.exp(-np.maximum(t - off, 0) / 0.005)
    env += (t >= 0.026) * np.exp(-np.maximum(t - 0.026, 0) / 0.08) * 0.8
    return bandpass(rng.uniform(-1, 1, n) * env, 800, 3200) * 2.2


def hat(open_=False):
    n = int((0.22 if open_ else 0.04) * SR)
    t = np.arange(n) / SR
    return highpass(rng.uniform(-1, 1, n), 7500) * np.exp(-t * (14 if open_ else 95))


def tom(note):
    n = int(0.32 * SR)
    t = np.arange(n) / SR
    f = n2f(note) * (1 + 0.55 * np.exp(-t * 28))
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)


def crash():
    n = int(2.0 * SR)
    t = np.arange(n) / SR
    metal = sum(pulse(f, 0.5, n) for f in (587, 845, 1203, 1529, 2003, 2487)) / 6
    return highpass(rng.uniform(-1, 1, n) * 0.7 + metal * 0.5, 4500) * np.exp(-t * 1.9)


def riser(dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    fc = 300 * (40 ** (t / dur))
    return sweep_lowpass(rng.uniform(-1, 1, n), fc) * (t / dur) ** 2


def thunder(dur=3.2):
    n = int(dur * SR)
    t = np.arange(n) / SR
    env = np.minimum(1, t / 0.12) * np.exp(-t / 0.9)
    rumble = lowpass(lowpass(rng.normal(0, 1, n), 160), 160) * 6
    crack = highpass(rng.uniform(-1, 1, n), 1800) * np.exp(-t * 14) * 0.35
    return rumble * env + crack


def rain(dur):
    """Rain on a window: a hiss and scattered drops, faded in and out."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    hiss = bandpass(rng.uniform(-1, 1, n), 2500, 9000) * 0.25
    drops = np.zeros(n)
    k = np.arange(400)
    for i in rng.integers(0, n - 400, int(dur * 70)):
        drops[i:i + 400] += rng.uniform(0.2, 1) * np.exp(-k / 45) * np.sin(k * rng.uniform(0.3, 0.9))
    return (hiss + highpass(drops, 900) * 0.5) * np.minimum(1, np.minimum(t / 0.5, (dur - t) / 0.4))


def bass_note(note, dur, cutoff=1000.0):
    e = adsr(dur * 0.85, 0.002, 0.08, 0.5, 0.025)
    n = len(e)
    t = np.arange(n) / SR
    f = n2f(note)
    y = saw(f, n) * 0.65 + pulse(f, 0.5, n) * 0.35
    y = sweep_lowpass(y, cutoff * (0.3 + 1.4 * np.exp(-t / 0.05)), block=128)
    return (y + np.sin(2 * np.pi * f * t) * 0.55) * e


def sub_note(note, dur):
    e = adsr(dur, 0.03, 0.6, 0.8, 0.35)
    n = len(e)
    return np.sin(2 * np.pi * n2f(note) * np.arange(n) / SR) * e


def strings(notes, n):
    """A string machine: detuned saws per note, slowly beating."""
    y = np.zeros(n)
    t = np.arange(n) / SR
    for note in notes:
        for d, rate in ((-0.09, 0.7), (-0.03, 1.1), (0.03, 0.9), (0.09, 1.3)):
            wob = 1 + 0.0018 * np.sin(2 * np.pi * rate * t + rng.random() * 6)
            y += saw(n2f(note + d) * wob, n, rng.random())
    return lowpass(y / (len(notes) * 2), 2600)


def blip(note, dur=0.16):
    """A sequencer step: a thin 12.5% pulse, gone almost at once."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    return pulse(n2f(note), 0.125, n) * np.exp(-t / 0.05) * np.minimum(1, t / 0.001)


def bell(note, dur=0.6):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = n2f(note)
    idx = 2.2 * np.exp(-t / 0.16)
    y = np.sin(2 * np.pi * f * t + idx * np.sin(2 * np.pi * 2 * f * t))
    return y * np.exp(-t / 0.35) * np.minimum(1, t / 0.002)


def lead_note(note, steps, prev=None):
    """The lead: two pulses and a saw, gliding from the note before, a little vibrato as it holds."""
    dur = steps * STEP
    e = adsr(dur * 0.9, 0.005, 0.2, 0.72, 0.09 if steps < 8 else 0.4)
    n = len(e)
    t = np.arange(n) / SR
    f = np.full(n, float(n2f(note)))
    if prev is not None:
        f *= (float(n2f(prev)) / f[0]) ** np.exp(-t / 0.028)
    f *= 1 + np.clip((t - 0.22) / 0.3, 0, 1) * 0.0055 * np.sin(2 * np.pi * 5.3 * t)
    y = pulse(f, 0.5, n) * 0.45 + pulse(f * 1.0035, 0.25, n) * 0.35 + saw(f * 0.9965, n) * 0.3
    return sweep_lowpass(y, 2400 + 3800 * np.exp(-t / 0.1)) * e


def say_kaia(kai, a, chord=(-12, 0, 7)):
    """A robot voice saying KAIA ("KYE-ah"): a vocoder-style chord through moving formants.

    `kai` and `a` are the two syllables' notes. The K is a burst of noise low in the mouth,
    a breath, and the second and third formants starting pinched together, as they do after
    a K; then the vowels glide from "ah" to "ee" and back.
    """
    dur, o = 0.68, 0.09                 # o: where the voice starts, after the K's breath
    n = int(dur * SR)
    s = np.arange(n) / SR
    kt = [0.0, 0.028, 0.04, o - 0.02, o, o + 0.02, o + 0.1, o + 0.17, o + 0.22, o + 0.25, o + 0.3,
          o + 0.39, o + 0.48, dur]
    f1 = np.interp(s, kt, [700, 700, 700, 650, 700, 820, 860, 650, 420, 380, 620, 840, 840, 840])
    f2 = np.interp(s, kt, [1900, 1900, 1900, 1850, 1750, 1450, 1220, 1650, 2250, 2300, 1750, 1260, 1220, 1220])
    f3 = np.interp(s, kt, [2200, 2200, 2200, 2250, 2350, 2600, 2810, 2850, 2950, 3000, 2900, 2820, 2810, 2810])
    av = np.interp(s, kt, [0, 0, 0, 0, 0.3, 0.9, 1, 0.95, 0.8, 0.55, 0.85, 1, 0.7, 0])
    ah = np.interp(s, kt, [0, 0, 0.9, 0.72, 0.35, 0.1, 0, 0, 0, 0.04, 0, 0, 0, 0])
    f0 = n2f(np.interp(s, [0, o + 0.21, o + 0.27, dur], [kai, kai, a, a - 0.4]))
    src = sum(saw(f0 * 2 ** (c / 12), n, rng.random()) for c in chord) / len(chord)
    noise = rng.uniform(-1, 1, n)
    y = src * av + noise * ah * 0.6
    for f, bw in ((f1, 90), (f2, 110), (f3, 170), (np.full(n, 3900.0), 300)):
        y = resonate(y, f, bw)
    y /= np.abs(y).max() + 1e-9
    burst = bandpass(noise, 1300, 2300) * np.interp(s, [0, 0.027, 0.031, 0.042, 0.047, 0.05, 0.06],
                                                    [0, 0, 1, 0.3, 0.6, 0.3, 0])
    burst /= np.abs(burst).max() + 1e-9
    y = crunch(y + burst * 0.7, hold=4, bits=7)
    return y / (np.abs(y).max() + 1e-9)


def meow():
    dur = 0.46
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 560 + 520 * np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.4
    y = pulse(f, 0.3, n) * (0.65 + 0.35 * np.sin(2 * np.pi * 34 * t))
    return np.round(y * 6) / 6 * np.minimum(1, np.minimum(t / 0.02, (dur - t) / 0.12))


def power_off():
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    f = 40 + 1400 * np.exp(-t * 11)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6)


# ── The song ──
# D minor: i, VI, III, VII round and round; iv and V for the breakdown.
CHORDS = {"Dm": [62, 65, 69, 74], "Bb": [62, 65, 70, 74], "F": [60, 65, 69, 72], "C": [60, 64, 67, 72],
          "Gm": [62, 67, 70, 74], "A": [61, 64, 69, 73]}
ROOT = {"Dm": 38, "Bb": 34, "F": 41, "C": 36, "Gm": 43, "A": 45}
PROG = ("Dm", "Bb", "F", "C")
SCALE = [2, 4, 5, 7, 9, 10, 0]       # D natural minor's pitch classes

ARP = [0, 1, 2, 3, 4, 5, 6, 7, 6, 5, 4, 3, 2, 1, 2, 3]
BASS = [(0, 0, 2), (2, 12, 1), (3, 0, 1), (4, 0, 2), (6, 12, 2), (8, 0, 2), (10, 12, 1), (11, 0, 1),
        (12, 0, 2), (14, 12, 1), (15, 7, 1)]                    # (step, interval, length)

# The lead, a bar at a time: (step, note, length in steps).
MEL_1 = [[(0, 74, 3), (3, 77, 3), (6, 81, 2), (8, 79, 2), (10, 77, 2), (12, 76, 2), (14, 77, 2)],
         [(0, 86, 6), (6, 84, 2), (8, 82, 4), (12, 81, 4)],
         [(0, 72, 3), (3, 77, 3), (6, 81, 2), (8, 79, 2), (10, 81, 2), (12, 84, 4)],
         [(0, 79, 6), (6, 76, 2), (8, 72, 6), (14, 74, 2)]]
MEL_2 = [[(0, 81, 3), (3, 86, 3), (6, 81, 2), (8, 77, 2), (10, 81, 2), (12, 86, 4)],
         [(0, 89, 4), (4, 86, 2), (6, 82, 2), (8, 84, 4), (12, 86, 4)],
         [(0, 84, 3), (3, 81, 3), (6, 77, 2), (8, 79, 2), (10, 81, 2), (12, 77, 4)],
         [(0, 76, 4), (4, 79, 4), (8, 76, 2), (10, 74, 6)]]
MEL_BRK = [[(0, 82, 8), (8, 81, 8)], [(0, 81, 8), (8, 76, 4), (12, 73, 4)]]

# Where she says her name: bar -> (step, first syllable's note, second's).
VOICE_AT = {1: (0, 57, 53), 3: (0, 55, 52), FRACT: (0, 58, 55), FRACT + 1: (0, 57, 52), OUTRO: (6, 57, 50)}


def chord_of(bar: int) -> str:
    if FRACT <= bar < FINAL:
        return ("Gm", "A")[bar - FRACT]
    return "Dm" if bar >= OUTRO else PROG[bar % 4]


def third_below(n: int) -> int:
    i = SCALE.index(n % 12)
    m = SCALE[(i - 2) % 7]
    return n - ((n % 12 - m) % 12)


def grooving(bar: int) -> bool:
    return MAIN <= bar < FRACT or FINAL <= bar < OUTRO


def compose():
    """The tune as four channels (drums, bass, sequencer, lead), and when each kick lands."""
    chans = {c: np.zeros((2, NS)) for c in ("drums", "bass", "seq", "lead")}
    send = np.zeros((2, NS))
    kicks: list = []

    def add(c, t0, sig, gain=1.0, pan=0.0, rev=0.0):
        i = int(round(t0 * SR))
        if i >= NS or len(sig) == 0:
            return
        j = min(i + len(sig), NS)
        s = sig[:j - i] * gain
        ang = (pan + 1) * math.pi / 4
        for k, g in ((0, math.cos(ang)), (1, math.sin(ang))):
            chans[c][k, i:j] += s * g
            if rev:
                send[k, i:j] += s * g * rev

    prev = None
    for bar in range(OUTRO + 1):
        ch = chord_of(bar)
        v, r = CHORDS[ch], ROOT[ch]
        t0 = secs(bar)
        nb = int(BAR * SR)

        # Strings, each chord ringing into the next.
        if bar < OUTRO:
            n = nb + int(0.4 * SR)
            tt = np.arange(n) / SR
            env = np.minimum(1, tt / (BAR if bar == 0 else 0.25))
            env[nb:] *= np.linspace(1, 0, n - nb)
            lvl = 0.26 if bar < BUILD else 0.32 if FRACT <= bar < FINAL else 0.24
        else:
            n = int(1.5 * BAR * SR)
            tt = np.arange(n) / SR
            env = np.minimum(1, tt / 0.05) * np.exp(-tt / 1.1)
            lvl = 0.24
        add("seq", t0, strings(v + [v[0] - 12], n) * env, lvl, rev=0.45)

        # The sequencer, ping-ponging left and right.
        if bar < OUTRO:
            tones = [x - 12 for x in v] + v
            sides = [np.zeros(nb + int(0.2 * SR)) for _ in range(2)]
            for s in range(16):
                y = blip(tones[ARP[s]])
                i = int(s * STEP * SR)
                sides[s % 2][i:i + len(y)] += y * (1.0 if s % 4 == 0 else 0.72)
            if bar == 0:
                fc = 300 * 12 ** (np.arange(len(sides[0])) / len(sides[0]))
            else:
                fc = np.full(len(sides[0]), 1300.0 if FRACT <= bar < FINAL else 4200.0)
            lvl = 0.2 if bar < MAIN else 0.13 if FRACT <= bar < FINAL else 0.14
            for k, pan in ((0, -0.45), (1, 0.45)):
                add("seq", t0, sweep_lowpass(sides[k], fc), lvl, pan=pan, rev=0.25)

        # Bass.
        if bar == BUILD:
            for s in range(0, 16, 2):
                add("bass", secs(bar, s), bass_note(r, 2 * STEP, cutoff=300 + 700 * s / 16), 0.5)
        elif bar == BUILD + 1 or grooving(bar):
            for s, off, ln in BASS:
                add("bass", secs(bar, s), bass_note(r + off, ln * STEP), 0.5)
        elif FRACT <= bar < FINAL:
            add("bass", t0, sub_note(r, BAR), 0.32)
        elif bar == OUTRO:
            add("bass", t0, sub_note(r, 1.5 * BAR), 0.4)

        # Lead, with an echo; in the last chorus a harmony a third below and a bell an octave up.
        line, extra, gain = [], False, 0.34
        if MAIN <= bar < MAIN + 4:
            line = MEL_1[bar - MAIN]
        elif MAIN + 4 <= bar < FRACT:
            line = MEL_2[bar - MAIN - 4]
        elif FRACT <= bar < FINAL:
            line, gain = MEL_BRK[bar - FRACT], 0.24
        elif FINAL <= bar < OUTRO:
            line, extra = MEL_1[bar - FINAL], True
        elif bar == OUTRO:
            line = [(0, 81, 4), (4, 86, 12)]
        if not line:
            prev = None
        for s, nt, ln in line:
            y = lead_note(nt, ln, prev)
            prev = nt
            add("lead", secs(bar, s), y, gain, rev=0.25)
            add("lead", secs(bar, s + 3), y, gain * 0.3, pan=0.55, rev=0.3)
            add("lead", secs(bar, s + 6), y, gain * 0.12, pan=-0.55, rev=0.3)
            if extra:
                add("lead", secs(bar, s), lead_note(third_below(nt), ln), gain * 0.42, pan=-0.25, rev=0.25)
                add("seq", secs(bar, s), bell(nt + 12), 0.1, pan=0.25, rev=0.4)

        # Her name.
        if bar in VOICE_AT:
            s, kai, a = VOICE_AT[bar]
            y = say_kaia(kai, a)
            add("lead", secs(bar, s), y, 0.42, rev=0.3)
            add("lead", secs(bar, s + 4), y, 0.14, pan=0.5, rev=0.4)

        # Drums.
        kd, sn, cl, chh, oh, toms, roll = [], [], [], [], [], [], []
        if bar == BUILD:
            kd, chh = [0, 4, 8, 12], list(range(0, 16, 2))
        elif bar == BUILD + 1:
            kd, sn, chh = [0, 4, 8, 12], [4], list(range(16))
            roll = [(s, 0.3 + 0.7 * (s - 8) / 7) for s in range(8, 16)]
        elif grooving(bar):
            kd, sn, cl, chh = [0, 4, 8, 12] + ([14] if bar % 2 else []), [4, 12], [4, 12], list(range(16))
            if bar >= FINAL:
                oh = [2, 6, 10, 14]
            if bar in (FRACT - 1, OUTRO - 1):
                kd, toms = [0, 4, 8, 12], [(13, 50), (14, 45), (15, 40)]
        elif bar == FRACT:
            chh = list(range(0, 16, 2))
        elif bar == FRACT + 1:
            kd, chh = [0, 4, 8, 12], list(range(16))
            roll = [(s, 0.25 + 0.75 * s / 15) for s in range(16)] + [(s + 0.5, 0.9) for s in range(12, 16)]
        elif bar == OUTRO:
            kd = [0]
        for s in kd:
            add("drums", secs(bar, s), kick(), 0.6)
            kicks.append(secs(bar, s))
        for s in sn:
            add("drums", secs(bar, s), snare(), 0.26, rev=0.2)
        for s in cl:
            add("drums", secs(bar, s), clap(), 0.2, pan=0.05, rev=0.25)
        for s in chh:
            add("drums", secs(bar, s), hat(), 0.065 if s % 4 == 2 else 0.04, pan=-0.3)
        for s in oh:
            add("drums", secs(bar, s), hat(True), 0.11, pan=0.3)
        for s, nt in toms:
            add("drums", secs(bar, s), tom(nt), 0.4, pan=0.4 - 0.25 * (s - 13), rev=0.25)
        for s, vel in roll:
            add("drums", secs(bar, s), snare(), 0.24 * vel, rev=0.2)
        if bar in (MAIN, MAIN + 4, FRACT, FINAL, OUTRO):
            add("drums", t0, crash(), 0.15, pan=0.25, rev=0.3)
        if bar in (1, BUILD + 1, FRACT + 1):
            dur = BAR / 2 if bar == 1 else BAR
            add("seq", secs(bar + 1) - dur, riser(dur), 0.1, rev=0.3)

    add("seq", secs(FRACT), thunder(), 0.32, rev=0.2)
    add("seq", secs(FRACT), rain(2 * BAR), 0.12)
    add("lead", secs(FRACT, 13), meow(), 0.2, pan=0.3, rev=0.3)        # Pixel says hello
    add("seq", secs(OUTRO + 1), power_off(), 0.3)

    # The bass and the sequencer duck under each kick.
    duck = np.ones(NS)
    tt = np.arange(int(0.25 * SR)) / SR
    shape = 1 - 0.55 * np.exp(-tt / 0.09)
    for tk in kicks:
        i = int(tk * SR)
        j = min(NS, i + len(shape))
        duck[i:j] = np.minimum(duck[i:j], shape[:j - i])
    for c in ("bass", "seq"):
        chans[c] *= duck
    for c in ("seq", "lead"):
        chans[c] = np.stack([crunch(chans[c][k]) for k in range(2)])

    n = int(1.8 * SR)
    tt = np.arange(n) / SR
    wet = np.zeros((2, NS))
    for k in range(2):
        ir = rng.normal(0, 1, n) * np.exp(-tt * 3.2)
        ir /= np.sqrt((ir ** 2).sum())
        wet[k] = fftconvolve(send[k], ir)[:NS]
    out = sum(chans.values()) + wet * 0.5
    out = np.tanh(out * 1.25) / np.tanh(1.25)
    out *= 0.89 / np.abs(out).max()
    f = int(0.05 * SR)
    out[:, -f:] *= np.linspace(1, 0, f)
    return out.astype(np.float32), chans, kicks


CHANNELS = ("drums", "bass", "seq", "lead")


def channel_vu(chans) -> np.ndarray:
    """Each channel's level for every frame, 0..1, falling slowly the way a meter does."""
    vu = np.zeros((NF, len(CHANNELS)))
    win = int(SR / 30)
    for c, name in enumerate(CHANNELS):
        sq = np.concatenate([[0.0], np.cumsum(np.abs(chans[name]).mean(0) ** 2)])
        ends = np.minimum((np.arange(NF) / FPS * SR).astype(int) + 1, NS)
        starts = np.maximum(ends - win, 0)
        lv = np.sqrt((sq[ends] - sq[starts]) / np.maximum(ends - starts, 1))
        ref = np.percentile(lv[lv > 0], 97) if (lv > 0).any() else 1
        lv = np.clip(lv / ref, 0, 1) ** 0.7
        cur = 0.0
        for fi in range(NF):
            cur = max(lv[fi], cur - 0.035)
            vu[fi, c] = cur
    return vu


# ═══ 3D ═════════════════════════════════════════════════════════════


def slant(xb0, xb1, yb, xt0, xt1, yt):
    """A letter stroke: a bottom edge from xb0 to xb1 at yb, a top edge from xt0 to xt1 at yt."""
    return [(xb0, yb), (xb1, yb), (xt1, yt), (xt0, yt)]


STROKES = {
    "K": [slant(0, 2.4, 0, 0, 2.4, 10), slant(1.6, 4.6, 3.6, 5.2, 8.2, 10), slant(5.0, 8.2, 0, 2.0, 5.2, 5.0)],
    "A": [slant(0, 2.7, 0, 3.1, 5.6, 10), slant(6.1, 8.8, 0, 3.2, 5.7, 10), slant(2.0, 6.8, 2.4, 2.4, 6.4, 4.4)],
    "I": [slant(0.8, 3.4, 0, 0.8, 3.4, 10), slant(0, 4.2, 0, 0, 4.2, 1.7), slant(0, 4.2, 8.3, 0, 4.2, 10)],
}
WIDTHS = {"K": 8.2, "A": 8.8, "I": 4.2}


def logo_mesh(depth=3.2, gap=1.3):
    """KAIA as solid prisms, centred: vertices, triangles, outward normals, and which face is which."""
    quads = []
    x = 0.0
    for ch in "KAIA":
        quads += [[(px + x, py) for px, py in q] for q in STROKES[ch]]
        x += WIDTHS[ch] + gap
    total = x - gap
    verts, tris, kinds = [], [], []
    for q in quads:
        q = [(px - total / 2, py - 5) for px, py in q]
        base = len(verts)
        for z in (-depth / 2, depth / 2):
            verts += [(px, py, z) for px, py in q]
        faces = [([0, 1, 2, 3], 0), ([4, 7, 6, 5], 1)]
        faces += [([i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i], 2) for i in range(4)]
        centre = np.mean([verts[base + i] for i in range(8)], 0)
        for idx, kind in faces:
            v = [base + i for i in idx]
            for tri in ((v[0], v[1], v[2]), (v[0], v[2], v[3])):
                tris.append((tri, centre))
                kinds.append(kind)
    V = np.array(verts, np.float64)
    T = np.array([t for t, _ in tris])
    N = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    cen = V[T].mean(1)
    flip = np.einsum("ij,ij->i", N, cen - np.array([c for _, c in tris])) < 0
    N[flip] *= -1
    return V, T, N, np.array(kinds)


def glenz_mesh(raise_=1.42):
    """A cube with a raised point on each face: 24 triangles, for the see-through glenz."""
    verts, tris = [], []
    for axis in range(3):
        for sign in (-1, 1):
            u, v = [a for a in range(3) if a != axis]
            corners = []
            for cu, cv in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = [0.0, 0.0, 0.0]
                p[axis], p[u], p[v] = sign, cu, cv
                corners.append(p)
            apex = [0.0, 0.0, 0.0]
            apex[axis] = sign * raise_
            base = len(verts)
            verts += corners + [apex]
            for i in range(4):
                tris.append((base + i, base + (i + 1) % 4, base + 4))
    V = np.array(verts, np.float64)
    T = np.array(tris)
    N = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    N /= np.linalg.norm(N, axis=1, keepdims=True)
    cen = V[T].mean(1)
    N[np.einsum("ij,ij->i", N, cen) < 0] *= -1
    return V, T, N


def rot(ax, ay, az):
    ca, sa, cb, sb, cc, sc = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    rx = np.array([[1, 0, 0], [0, ca, -sa], [0, sa, ca]])
    ry = np.array([[cb, 0, sb], [0, 1, 0], [-sb, 0, cb]])
    rz = np.array([[cc, -sc, 0], [sc, cc, 0], [0, 0, 1]])
    return rz @ ry @ rx


def tri_cover(p, w, h):
    """Pixels inside a screen triangle: (x0, y0, mask, barycentrics), or None."""
    (x0, y0), (x1, y1), (x2, y2) = p
    minx, maxx = max(int(math.floor(min(x0, x1, x2))), 0), min(int(math.ceil(max(x0, x1, x2))), w - 1)
    miny, maxy = max(int(math.floor(min(y0, y1, y2))), 0), min(int(math.ceil(max(y0, y1, y2))), h - 1)
    if minx > maxx or miny > maxy:
        return None
    area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if abs(area) < 1e-9:
        return None
    X, Y = np.meshgrid(np.arange(minx, maxx + 1) + 0.5, np.arange(miny, maxy + 1) + 0.5)
    w0 = ((x1 - X) * (y2 - Y) - (x2 - X) * (y1 - Y)) / area
    w1 = ((x2 - X) * (y0 - Y) - (x0 - X) * (y2 - Y)) / area
    w2 = 1 - w0 - w1
    m = (w0 >= 0) & (w1 >= 0) & (w2 >= 0)
    if not m.any():
        return None
    return minx, miny, m, (w0, w1, w2)


# The chrome: a sky over a sunset horizon, reflected.
CHROME = [(-1.0, (14, 6, 34)), (-0.45, (70, 18, 110)), (-0.13, (255, 47, 209)), (-0.035, (255, 162, 61)),
          (-0.006, (255, 228, 92)), (0.0, (255, 255, 255)), (0.05, (200, 250, 255)), (0.22, (0, 240, 255)),
          (0.55, (30, 90, 210)), (1.0, (8, 14, 48))]
LIGHT = np.array([-0.45, 0.65, -0.62])
LIGHT /= np.linalg.norm(LIGHT)


# ═══ Pictures ═══════════════════════════════════════════════════════

LETTERS = {
    "K": ["XX...XX", "XX..XX.", "XX.XX..", "XXXX...", "XXX....", "XXXX...", "XX.XX..", "XX..XX.", "XX...XX"],
    "A": ["..XXX..", ".XX.XX.", "XX...XX", "XX...XX", "XXXXXXX", "XXXXXXX", "XX...XX", "XX...XX", "XX...XX"],
    "I": ["XXXX", ".XX.", ".XX.", ".XX.", ".XX.", ".XX.", ".XX.", ".XX.", "XXXX"],
}

CAT = {  # Pixel, the vintage-modded robot cat, facing right; two steps.
    "a": ["................", "..........d.d...", "..........ddd...", ".........gggggg.",
          ".........gcggcg.", "r........gggggg.", ".d.......dggggd.", "..dgggggggggggg.",
          "..gwwwwwwwwwgg..", "..gggdgggdgggg..", "..g.g.....g.g...", "..g..g....g..g.."],
    "b": ["................", "..........d.d...", "..........ddd...", ".........gggggg.",
          ".........gcggcg.", "r........gggggg.", ".d.......dggggd.", "..dgggggggggggg.",
          "..gwwwwwwwwwgg..", "..gggdgggdgggg..", "...g.g...g.g....", "..g...g.g...g..."],
}
CAT_COLORS = {"g": K["mid"], "d": K["dim"], "w": K["text"], "c": K["cyan"], "r": K["red"]}


def sprite(rows, scale=3):
    h, w = len(rows), len(rows[0])
    out = np.zeros((h, w, 4), np.float32)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch in CAT_COLORS:
                out[y, x] = [*CAT_COLORS[ch], 255]
    return out.repeat(scale, 0).repeat(scale, 1)


def roto_tile(n=64):
    """The rotozoomer's tile: a checker in her navy and purple with KAIA on it."""
    tile = np.zeros((n, n, 3), np.float32)
    yy, xx = np.mgrid[0:n, 0:n]
    tile[:] = np.where((((xx // 32) + (yy // 32)) % 2)[..., None] == 0, K["line"], K["navy"])
    m = text_mask(F12, "KAIA")
    blit_mask(tile, m, 8, 10, K["purple"])
    blit_mask(tile, m, 40, 42, K["cyanSoft"] * 0.7)
    return tile


def julia_lut(n=96):
    stops = [K["navy"], K["purple"], K["pink"], K["orange"], K["yellow"], K["white"], K["cyan"], K["navy"]]
    seg = n // (len(stops) - 1)
    return np.concatenate([np.linspace(a, b, seg, endpoint=False) for a, b in zip(stops, stops[1:])])


def make_art(src: Path):
    """Crop the window pictures out of the Kaia images into art/, at twice the window's size."""
    ART.mkdir(exist_ok=True)
    for name, (f, y0, flip) in ART_SOURCES.items():
        im = Image.open(src / f).convert("RGB")
        if flip:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
        h = round(im.width * SH / HALF)
        im = im.crop((0, y0, im.width, y0 + h)).resize((2 * HALF, 2 * SH), Image.LANCZOS)
        im.save(ART / f"{name}.webp", quality=92, method=6)
        print(ART / f"{name}.webp")


RELEASES = [("AETHELGARD", "RPG"), ("ELECTRIC SHEEP", "ART"), ("THE RECORD BOOTH", "DJ"),
            ("KAIA//RX", "RADIO"), ("NIGHTSHIFT", "SKY"), ("SERVING-R6", "LORA")]
GREETINGS = ["PIXEL", "LUCKY", "NALA", "MARLEY", "STARKIND", "JIMJAM", "TENNO HENKA", "GNOWMATICFLUX",
             "CECILY", "LUNE", "TOXIGEN", "KAIA-OPOLIS"]
CREDITS = [("CODE", "CLAUDE"), ("MUSIC", "CLAUDE"), ("PICS", "{name}"), ("IDEA", "{name}"),
           ("STAR", "KAIA"), ("CAT", "PIXEL")]

SCROLL = ("KAIA-OPOLIS PRESENTS ...  KAIA // ONLINE  ...  HELLO {name}, WELCOME BACK!  ...  "
          "SELF-HOSTED, NEVER CRACKED, ALWAYS UP  ...  ONE RTX 3060, ONE NEON SIGN, ONE ROBOT CAT  ...  "
          "THIS INTRO IS 1280X360 IN 16-BIT COLOUR AT {bpm} BPM, DRAWN FRAME BY FRAME ON THE CPU WHILE "
          "SERVING-R6 TRAINS ON THE GPU  ...  IT IS STILL RAINING IN KAIA-OPOLIS AND THE NEON STILL "
          "FLICKERS  ...  GREETINGS FLY OUT TO EVERYONE IN KAIA-OPOLIS  ...  ")
SCROLL_SPEED = 262.0


# ═══ The intro ══════════════════════════════════════════════════════


class Cracktro:
    def __init__(self, name: str):
        self.name = name.upper()
        self.audio, chans, kicks = compose()
        self.vu = channel_vu(chans)
        ts = np.arange(NF) / FPS
        self.kick_env = np.zeros(NF)
        for tk in kicks:
            d = ts - tk
            on = (d >= 0) & (d < 0.6)
            self.kick_env[on] = np.maximum(self.kick_env[on], np.exp(-d[on] / 0.12))
        self.city = Window("window", (HALF, SH), focus=(250 / HALF, 95 / SH), seed=1,
                           red_box=(540 / HALF, 120 / SH, 1.0, 240 / SH), duration=DUR, band=2 * BAR)
        self.bokeh = Window("bokeh", (HALF, SH), focus=(160 / HALF, 120 / SH), seed=2, duration=DUR,
                            band=2 * BAR)
        self.strikes = [secs(MAIN), secs(MAIN) + 0.11, secs(FRACT), secs(FRACT) + 0.14,
                        secs(MAIN + 6, 6), secs(FINAL), secs(FINAL) + 0.09]
        self.mesh = logo_mesh()
        self.glenz_m = glenz_mesh()
        self.cat = {k: sprite(v) for k, v in CAT.items()}
        self.tile = roto_tile()
        self.jlut = julia_lut()
        r = np.random.default_rng(7)
        ns = 420
        self.star_x = r.uniform(0, W, ns)
        self.star_y = r.integers(0, H, ns)
        self.star_l = r.choice([0, 1, 2], ns, p=[0.5, 0.32, 0.18])
        ts = np.arange(NF + 1) / FPS
        speed = np.interp(ts / BAR, [0, BUILD, BUILD + 0.4, MAIN, FRACT, FINAL, OUTRO, END_BAR],
                          [0, 0, 4.0, 1.0, 1.0, 1.6, 0.4, 0.1])
        self.travel = np.cumsum(speed) / FPS
        self.scroll = self.build_scroller(SCROLL.format(name=self.name, bpm=BPM))
        gx, gy = np.meshgrid(np.arange(HALF, dtype=np.float32), np.arange(H, dtype=np.float32))
        self.gx, self.gy = gx, gy
        hx, hy = np.meshgrid(np.linspace(-1.6, 1.6, HALF // 2), np.linspace(-0.9, 0.9, H // 2))
        self.jz = (hx + 1j * hy).astype(np.complex64)
        self.date = datetime.date.today().strftime("%d.%m.%Y")

    # ── backgrounds ──
    def stars(self, img, fi, fade=1.0):
        speeds = np.array([30.0, 80.0, 170.0])
        x = (self.star_x - self.travel[fi] * speeds[self.star_l]) % W
        sp = (self.travel[fi + 1] - self.travel[fi]) * FPS
        for layer, (c, ln) in enumerate(((K["faint"], 1), (K["dim"], 2), (K["text"], 3))):
            sel = self.star_l == layer
            xs, ys = x[sel].astype(int), self.star_y[sel]
            length = ln + int(sp * ln * 1.5)
            for k in range(length):
                xx = (xs + k) % W
                img[ys, xx] = np.maximum(img[ys, xx], c * fade * (1 - k / (length + 1)))

    def rasterbars(self, img, t, alpha=0.85, n=7):
        """Copper bars behind the logo, on the right monitor."""
        y = np.arange(0, TOP_LINE, dtype=np.float32)
        mid, amp = TOP_LINE / 2, TOP_LINE / 2 - 10
        col = np.zeros((len(y), 3), np.float32)
        a = np.zeros(len(y), np.float32)
        bars = sorted((math.cos(t * 1.9 + i * 0.52), i) for i in range(n))
        for depth, i in bars:
            cy = mid + amp * math.sin(t * 1.9 + i * 0.52)
            prof = np.clip(1 - np.abs(y - cy) / 7, 0, 1)
            r = RAMPS[HUES[i % len(HUES)]]
            c = r[np.clip((prof * (len(r) - 0.01)).astype(int), 0, len(r) - 1)] * (0.55 + 0.45 * (depth + 1) / 2)
            m = prof > 0.03
            col[m] = c[m]
            a[m] = alpha
        reg = img[:TOP_LINE, HALF:]
        reg[:] = reg * (1 - a[:, None, None]) + col[:, None, :] * a[:, None, None]

    def julia(self, img, t, dim=0.6):
        a = 0.55 + t * 0.32
        c = np.complex64(0.7885 * math.cos(a) + 1j * 0.7885 * math.sin(a))
        zoom = 1.15 + 0.2 * math.sin(t * 0.9)
        spin = np.complex64(complex(math.cos(t * 0.25), math.sin(t * 0.25)))
        z = self.jz * spin / np.float32(zoom)
        it = np.zeros(z.shape, np.float32)
        alive = np.ones(z.shape, bool)
        for i in range(34):
            z = np.where(alive, z * z + c, z)
            out = alive & (np.abs(z) > 4)
            it[out] = i + 1 - np.log2(np.log(np.abs(z[out]) + 1e-9) + 1e-9)
            alive &= ~out
        idx = ((it * 5.0 + t * 30).astype(int)) % len(self.jlut)
        col = self.jlut[idx] * np.clip((it - 1.5) / 9, 0.12, 1.0)[..., None]
        col[alive] = K["bg"]
        img[:, HALF:] = col.repeat(2, 0).repeat(2, 1) * dim

    def rotozoom(self, img, t, dim=0.55):
        a = t * 0.55
        s = 0.55 + 0.25 * math.sin(t * 0.8)
        dx, dy = self.gx - HALF / 2, self.gy - H / 2
        u = ((dx * math.cos(a) - dy * math.sin(a)) * s + t * 40).astype(int) % 64
        v = ((dx * math.sin(a) + dy * math.cos(a)) * s + t * 25).astype(int) % 64
        img[:, HALF:] = self.tile[v, u] * dim

    def divider(self, img, y, t, grow=1.0, x0=0):
        if grow <= 0:
            return
        xs = np.arange(x0, W)
        col = WHEEL[((xs * 0.6 + t * 140) % len(WHEEL)).astype(int)]
        reach = np.abs((xs % HALF) - HALF / 2) <= grow * HALF / 2
        for dy, k in ((-1, 0.45), (0, 1.0), (1, 0.45)):
            img[y + dy, xs[reach]] = col[reach] * k

    # ── the left monitor: her window ──
    def lightning(self, t):
        return min(1.2, sum(math.exp(-(t - s) / 0.07) for s in self.strikes if 0 <= t - s < 0.6))

    def window(self, img, t, b, fi):
        k = 1
        for edge in (FRACT, FINAL):
            d = b - edge
            if -0.25 <= d < 0.25:
                k = 2 ** int(round(5 * (1 - abs(d) / 0.25)))
        if b < BUILD + 1.25:        # resolves on the beat: 32, 16, 8, 4, 2, then sharp
            k = max(k, 2 ** max(0, 5 - int((b - BUILD) * 4)))
        if FRACT <= b < FINAL:
            sc, seg0, seg1 = self.bokeh, FRACT, FINAL
        elif b >= FINAL:
            sc, seg0, seg1 = self.city, FINAL, END_BAR
        else:
            sc, seg0, seg1 = self.city, BUILD, FRACT
        zoom = 1 + 0.06 * ease_in_out((b - seg0) / (seg1 - seg0))
        pic = sc.render(t, zoom, self.kick_env[fi], self.lightning(t))
        mosaic(pic, k)
        img[:SH, :HALF] = pic

    def meters(self, img, t, fi, alpha):
        """The tune's four channels, on her wall."""
        if alpha <= 0:
            return
        x0, y0, w, h = 8, 138, 100, 144
        shade_box(img, x0, y0, w, h, 0.6 * alpha)
        bar = min(int(t / BAR), OUTRO)
        row = (bar % 4) * 16 + int((t % BAR) / STEP)
        text(img, F12, "KAIA.MOD", x0 + 8, y0 + 5, K["cyan"], alpha)
        text(img, F12, f"P{bar:02d} R{row:02d}", x0 + 8, y0 + 18, K["mid"], alpha)
        vy1 = y0 + h - 18
        segs = (vy1 - (y0 + 36)) // 4
        for c in range(4):
            lit = int(self.vu[min(fi, NF - 1), c] * segs)
            x = x0 + 9 + c * 22
            for s in range(segs):
                yy = vy1 - (s + 1) * 4
                frac = s / segs
                col = K["green"] if frac < 0.6 else K["yellow"] if frac < 0.85 else K["red"]
                reg = img[yy:yy + 3, x:x + 16]
                reg[:] = reg * (1 - alpha) + (col if s < lit else K["line"]) * alpha
            text(img, F12, ("DR", "BS", "SQ", "LD")[c], x + 2, vy1 + 3, K["mid"], alpha)

    # ── the logo ──
    def logo_pose(self, t, b):
        beat = (t / BEAT) % 1
        hop = math.sin(math.pi * beat) ** 2
        punch = math.exp(-beat * BEAT / 0.07)
        if b < MAIN:
            p = ease_out((b - BUILD) / 2.0)
            return (1 - p) * 0.9, (1 - p) * 4 * math.pi, 0.0, 36 + 380 * (1 - p) ** 2, 0.0
        if FRACT <= b < FRACT + 1:
            p = ease_in_out(b - FRACT)
            return 0.15 * math.sin(t), 2 * math.pi * p, 0.0, 36 + 30 * math.sin(math.pi * p), 0.6 * hop
        swing = 0.62 if b >= FINAL else 0.42
        ax = 0.09 * math.sin(t * 0.9)
        ay = swing * math.sin(t * 1.3)
        az = 0.05 * math.sin(t * 1.1)
        dist = 36 - (1.6 if b < OUTRO else 0) * punch
        y = (1.0 if b < OUTRO else 0.0) * hop
        if b >= OUTRO:
            k = min(1.0, (b - OUTRO) * 2)
            ax, ay, az = ax * (1 - k), ay * (1 - k), az * (1 - k)
        return ax, ay, az, dist, y

    def logo(self, img, t, b):
        V, T, N, kinds = self.mesh
        ax, ay, az, dist, ylift = self.logo_pose(t, b)
        R = rot(ax, ay, az)
        Vw = V @ R.T + np.array([0.0, ylift, dist])
        Nw = N @ R.T
        f, cx, cy = 420.0, HALF / 2, 84.0
        sx = cx + f * Vw[:, 0] / Vw[:, 2]
        sy = cy - f * Vw[:, 1] / Vw[:, 2]
        iz = 1 / Vw[:, 2]
        cen = Vw[T].mean(1)
        front = np.einsum("ij,ij->i", Nw, cen) < 0
        hh, ww = H, HALF
        zbuf = np.zeros((hh, ww), np.float32)
        ibuf = np.full((hh, ww), -1, np.int32)
        for k in np.nonzero(front)[0]:
            tri = T[k]
            cov = tri_cover(list(zip(sx[tri], sy[tri])), ww, hh)
            if cov is None:
                continue
            x0, y0, m, (w0, w1, w2) = cov
            z = w0 * iz[tri[0]] + w1 * iz[tri[1]] + w2 * iz[tri[2]]
            sub = zbuf[y0:y0 + m.shape[0], x0:x0 + m.shape[1]]
            win = m & (z > sub)
            sub[win] = z[win]
            ibuf[y0:y0 + m.shape[0], x0:x0 + m.shape[1]][win] = k
        mask = ibuf >= 0
        if not mask.any():
            return
        ys, xs = np.nonzero(mask)
        Z = 1 / zbuf[ys, xs]
        P = np.stack([(xs + 0.5 - cx) * Z / f, -(ys + 0.5 - cy) * Z / f, Z], 1)
        v = P / np.linalg.norm(P, axis=1, keepdims=True)
        n = Nw[ibuf[ys, xs]]
        r = v - 2 * np.einsum("ij,ij->i", v, n)[:, None] * n
        col = grad(r[:, 1] * 0.8, CHROME)
        col += (12 * np.sin(r[:, 0] * 9 + t))[:, None]
        lam = np.clip(n @ LIGHT, 0, 1)
        side = kinds[ibuf[ys, xs]] == 2
        col *= np.where(side, 0.42 + 0.4 * lam, 0.75 + 0.3 * lam)[:, None]
        col += (np.clip(r @ LIGHT, 0, 1) ** 28 * 230)[:, None]
        right = img[:, HALF:]
        # A drop shadow, then a dark outline, then the chrome.
        shadow = np.zeros_like(mask)
        shadow[6:, 6:] = mask[:-6, :-6]
        right[shadow & ~mask] *= 0.45
        ring = dilate(mask) & ~mask
        right[ring] = K["bg"]
        right[ys, xs] = np.clip(col, 0, 255)

    def glenz(self, img, t, b):
        """The glenz hangs in her room; in the breakdown it drifts out over the city and back."""
        away = ease_in_out((b - FRACT) / 0.6) if b < FINAL else 1 - ease_in_out((b - FINAL) / 0.6)
        cx, cy = 58 + (548 - 58) * away, 66.0
        V, T, N = self.glenz_m
        punch = math.exp(-((t / BEAT) % 1) * BEAT / 0.08) if MAIN <= b < OUTRO else 0.0
        R = rot(t * 1.1, t * 0.73, t * 0.41)
        if b < MAIN:
            dist = 6.0 + 60 * (1 - ease_out((b - BUILD) / 1.5)) ** 2
        else:
            dist = 6.0 - 0.45 * punch
        Vw = V @ R.T + np.array([0.0, 0.0, dist])
        Nw = N @ R.T
        f = 150.0
        sx = cx + f * Vw[:, 0] / Vw[:, 2]
        sy = cy - f * Vw[:, 1] / Vw[:, 2]
        cen = Vw[T].mean(1)
        for k in np.argsort(-cen[:, 2]):
            tri = T[k]
            cov = tri_cover(list(zip(sx[tri], sy[tri])), HALF, H)
            if cov is None:
                continue
            x0, y0, m, _ = cov
            lam = 0.55 + 0.45 * max(0.0, float(Nw[k] @ LIGHT))
            if Nw[k] @ cen[k] < 0:
                c, a = (K["pink"] if k % 2 else K["cyanSoft"] * 1.15) * lam, 0.5
            else:
                c, a = (K["purple"] * 0.65 if k % 2 else K["line"] * 1.6), 0.38
            reg = img[y0:y0 + m.shape[0], x0:x0 + m.shape[1]]
            reg[m] = reg[m] * (1 - a) + c * a

    # ── the right monitor's middle ──
    def right_panel(self, img, t, b):
        x0, y0 = HALF + 52, MID_Y
        if b < MAIN:
            p = min(1.0, (b - BUILD) / 1.8)
            shade_box(img, x0 - 10, y0 - 3, 556, LOW_LINE - y0 - 1, 0.62 * min(1.0, (b - BUILD) * 2))
            text(img, F16, "LOADING KAIA.MOD", x0, y0 + 24, K["cyan"])
            text(img, F16, f"{int(p * 100):3d}%", x0 + 8 * 34, y0 + 24, K["yellow"])
            for i in range(int(p * 34)):
                img[y0 + 48:y0 + 60, x0 + i * 10:x0 + i * 10 + 8] = WHEEL[(i * 7 + int(t * 200)) % len(WHEEL)]
            if p >= 1 and int(t * 8) % 2:
                text(img, F16, "READY.", x0, y0 + 72, K["green"])
            return
        shade_box(img, x0 - 10, y0 - 3, 556, LOW_LINE - y0 - 1, 0.62)
        if b < FRACT:
            p = t - secs(MAIN)
            text(img, F16, "KAIA // RELEASES " + self.date[-4:], x0, y0, K["cyan"])
            sel = int((t - secs(MAIN + 1)) / BEAT) % len(RELEASES) if b >= MAIN + 1 else -1
            for i, (title, tag) in enumerate(RELEASES):
                start = 0.12 + i * 0.12
                if p < start:
                    break
                line = f"{title} {'.' * (40 - len(title) - len(tag))} {tag}"
                n = int((p - start) * 140)
                y = y0 + 18 + i * 15
                if i == sel:
                    row = img[y - 1:y + 14, x0 - 4:x0 + 8 * 42 + 4]
                    row[:] = row * 0.25 + grad(np.linspace(0, 1, row.shape[1]),
                                               [(0, K["pink"]), (0.5, K["purple"]), (1, K["navy"])])[None] * 0.75
                text(img, F16, line[:n], x0, y, K["white"] if i == sel else K["text"])
                if n >= len(line):
                    text(img, F16, tag, x0 + 8 * (len(line) - len(tag)), y, K["yellow"])
        elif b < FINAL:
            p = t - secs(FRACT)
            text(img, F16, "GREETINGS TO", x0, y0, K["pink"])
            for i, nm in enumerate(GREETINGS):
                at = 0.2 + i * BEAT / 2
                if p < at:
                    break
                col, row = divmod(i, 6)
                k = min(1.0, (p - at) / 0.25)
                c = K["white"] + (WHEEL[(i * 37 + int(t * 90)) % len(WHEEL)] - K["white"]) * k
                text(img, F16, nm, x0 + col * 270, y0 + 18 + row * 15, c)
        elif b < OUTRO:
            p = t - secs(FINAL)
            text(img, F16, "CREDITS", x0, y0, K["yellow"])
            for i, (role, who) in enumerate(CREDITS):
                who = who.format(name=self.name)
                if p < 0.2 + i * 0.25:
                    break
                line = f"{role} {'.' * (24 - len(role))} "
                text(img, F16, line, x0, y0 + 18 + i * 15, K["dim"])
                c = WHEEL[(i * 40 + int(t * 120)) % len(WHEEL)]
                text(img, F16, who, x0 + 8 * len(line), y0 + 18 + i * 15, c)
        else:
            msg = f"WELCOME BACK, {self.name}"
            n = int(max(0, t - secs(OUTRO, 1)) * 22)
            shown = msg[:n]
            x = HALF + (HALF - 12 * len(msg)) // 2
            text(img, F24, shown, x, y0 + 26, K["text"])
            if int(t * 4) % 2 == 0:
                img[y0 + 28:y0 + 48, x + 12 * len(shown):x + 12 * len(shown) + 12] = K["green"]
            if t >= secs(OUTRO, 3):
                s = "ALL SYSTEMS NOMINAL"
                text(img, F16, s, HALF + (HALF - 8 * len(s)) // 2, y0 + 62, K["green"])

    # ── the scroller ──
    def build_scroller(self, s: str):
        m = np.pad(text_mask(F32, s), 3)
        ring = dilate(m) & ~m
        shadow = np.zeros_like(m)
        shadow[3:, 3:] = (m | ring)[:-3, :-3]
        return m, ring, shadow & ~m & ~ring

    def scroll_dy(self, xs, t):
        return np.round(11 * np.sin(xs * 0.016 - t * 3.6) + 4 * np.sin(xs * 0.047 + t * 2.1)).astype(int)

    def scroller(self, img, t, drop=0.0):
        m, ring, shadow = self.scroll
        pos = W - (t - secs(MAIN)) * SCROLL_SPEED
        xs = np.arange(W)
        col = (xs - pos).astype(int)
        ok = (col >= 0) & (col < m.shape[1])
        if not ok.any():
            return
        dy = self.scroll_dy(xs, t)
        top = SCROLL_Y - 3 + int(drop)
        for r in range(m.shape[0]):
            yy = top + r + dy
            sel = ok & (yy >= 0) & (yy < H)
            if not sel.any():
                continue
            xsel, ysel, csel = xs[sel], yy[sel], col[sel]
            sh = shadow[r, csel]
            img[ysel[sh], xsel[sh]] *= 0.35
            rg = ring[r, csel]
            img[ysel[rg], xsel[rg]] = K["bg"]
            body = m[r, csel]
            c = WHEEL[(r * 7 + int(t * 160)) % len(WHEEL)]
            light = 1.0 + 0.35 * max(0.0, 1 - abs(r - 9) / 5)        # a highlight across the top
            img[ysel[body], xsel[body]] = np.minimum(255, c * light)

    def pixel_walk(self, img, t, b):
        """Pixel trots in along the scroller, stops to say hello, and trots off."""
        if not (FRACT - 0.6 <= b < FINAL + 1.2):
            return
        stop = HALF + 150.0
        if b < FRACT + 0.8:
            x, rate = -40 + (stop + 40) * (b - FRACT + 0.6) / 1.4, 7
        elif b < FRACT + 1.5:
            x, rate = stop, 0
        else:
            x, rate = stop + (W + 40 - stop) * ((b - FRACT - 1.5) / 1.7) ** 1.3, 9
        spr = self.cat["a" if rate == 0 or int(t * rate) % 2 == 0 else "b"]
        xi = int(x)
        ground = SCROLL_Y - 4 + int(self.scroll_dy(np.array([xi + 16]), t)[0])
        hop = int(3 * abs(math.sin(math.pi * t / BEAT))) if rate else 0
        blit_rgba(img, spr, xi, ground - spr.shape[0] - hop)
        if FRACT + 0.85 <= b < FRACT + 1.45:
            bub = "MRRP!"
            bx, by = xi + 40, ground - spr.shape[0] - 16
            blit_mask(img, np.ones((15, 6 * len(bub) + 8), bool), bx - 4, by - 2, K["text"])
            blit_mask(img, np.ones((4, 4), bool), bx, by + 13, K["text"])
            text(img, F12, bub, bx, by, K["bg"], shadow=False)

    # ── the loader ──
    def loader(self, img, t):
        rule = "+" + "-" * 44 + "+"
        rows = ["K A I A - O P O L I S".center(44), "2 0 2 6".center(44), None,
                "  RELEASE ......... KAIA // ONLINE", f"  DATE ............ {self.date}",
                "  TYPE ............ LOGIN INTRO", "  SUPPLIER ........ ONE RTX 3060",
                "  CRACKER ......... NOBODY. SHE'S FREE"]
        nfo = [rule] + [rule if r is None else "|" + r.ljust(44) + "|" for r in rows] + [rule]
        x0 = (HALF - 8 * len(nfo[0])) // 2
        y0 = (H - 17 * len(nfo)) // 2
        for i, line in enumerate(nfo):
            at = 0.08 + i * 0.14
            if t < at:
                break
            n = len(line) if line.startswith("+") else int((t - at) * 160)
            c = K["purple"] if line.startswith("+") else K["green"]
            if i in (1, 2):
                c = WHEEL[(int(t * 90) + i * 30) % len(WHEEL)]
            text(img, F16, line[:n], x0, y0 + i * 17, c)
        # The right monitor: the logo in blocks, row by row, then PRESENTS.
        cell = 10
        cols = []
        for i, ch in enumerate("KAIA"):
            if i:
                cols.append(np.zeros((9, 1), bool))
            cols.append(np.array([[c == "X" for c in row] for row in LETTERS[ch]]))
        grid = np.hstack(cols)
        gh, gw = grid.shape
        lx = HALF + (HALF - gw * cell) // 2
        ly = 70
        shown = int(max(0.0, t - 0.5) / 0.09)
        for r in range(min(gh, shown)):
            c = WHEEL[(r * 18 + int(t * 120)) % len(WHEEL)]
            for q in np.nonzero(grid[r])[0]:
                x, y = lx + q * cell, ly + r * cell
                img[y + 2:y + cell + 2, x + 2:x + cell + 2] = K["bg"]
                img[y:y + cell - 1, x:x + cell - 1] = c
                img[y, x:x + cell - 1] = np.minimum(255, c + 90)
        if t >= secs(1, 4):
            s = "P R E S E N T S"
            if int(t * 14) % 3 or t > secs(1, 8):
                text(img, F24, s, HALF + (HALF - 12 * len(s)) // 2, ly + gh * cell + 30, K["text"])
        sweep = (t - secs(1, 12)) / (BAR / 4)
        if 0 <= sweep < 1:
            y = int(sweep * H)
            img[max(0, y - 3):y + 1] = np.minimum(255, img[max(0, y - 3):y + 1] + 160)

    def crt(self, img, p, off=False):
        """Squash each monitor's picture to a line (and, switching off, to a dot)."""
        out = np.zeros_like(img)
        for half in (0, 1):
            sl = slice(half * HALF, (half + 1) * HALF)
            src = img[:, sl]
            if not off:
                v, hscale = max(p, 0.004), 1.0
            else:
                v = max(1 - p / 0.45, 0.006) if p < 0.45 else 0.006
                hscale = 1.0 if p < 0.45 else max(1 - (p - 0.45) / 0.35, 0.004)
            sy = (H / 2 + (np.arange(H) - H / 2) / v).astype(int)
            sx = (HALF / 2 + (np.arange(HALF) - HALF / 2) / hscale).astype(int)
            oky, okx = (sy >= 0) & (sy < H), (sx >= 0) & (sx < HALF)
            sub = np.zeros_like(src)
            sub[np.ix_(oky, okx)] = src[np.ix_(sy[oky], sx[okx])]
            gain = 1 + (1 - v) * (1.5 if off else 2.5)
            if off and p >= 0.45:
                line = np.zeros_like(sub)
                wl = int(HALF * hscale)
                line[H // 2 - 1:H // 2 + 1, HALF // 2 - wl // 2:HALF // 2 + wl // 2 + 1] = K["white"]
                sub = line * (1 - max(0, p - 0.8) / 0.2)
            out[:, sl] = np.clip(sub * gain, 0, 255)
        img[:] = out

    def frame(self, fi):
        t = fi / FPS
        b = t / BAR
        img = np.zeros((H, W, 3), np.float32) + K["bg"]
        if b < BUILD:
            self.loader(img, t)
            return to565(img)

        self.stars(img, fi, fade=1.0 if b < OUTRO else max(0.0, 1 - (b - OUTRO) * 1.5))
        if b < FRACT:
            self.rasterbars(img, t, alpha=0.85 * min(1.0, (b - BUILD) * 2))
        elif b < FINAL:
            self.julia(img, t)
        elif b < OUTRO:
            self.rotozoom(img, t)
            self.rasterbars(img, t, alpha=0.6)
        self.window(img, t, b, fi)

        grow = ease_out((b - BUILD) / 0.75)
        self.divider(img, TOP_LINE, t, grow, x0=HALF)
        self.divider(img, LOW_LINE, t, grow)

        self.glenz(img, t, b)
        hide = ease_in_out((b - FRACT) / 0.4) if b < FINAL else 1 - ease_in_out((b - FINAL) / 0.4)
        self.meters(img, t, fi, min(1.0, (b - BUILD) * 2) * (1 - hide))
        self.logo(img, t, b)
        self.right_panel(img, t, b)
        if MAIN <= b < OUTRO + 0.5:
            drop = 0.0 if b < OUTRO else ((b - OUTRO) / 0.5) ** 2 * 90
            self.scroller(img, t, drop)
        self.pixel_walk(img, t, b)

        flash = 0.0
        for at, amount in ((BUILD, 1.0), (MAIN, 0.75), (FRACT, 0.7), (FINAL, 0.85), (OUTRO, 0.5)):
            d = t - secs(at)
            if 0 <= d < 0.35:
                flash = max(flash, amount * (1 - d / 0.35) ** 2)
        if flash:
            img[:] = img + (255 - img) * flash
        if BUILD <= b < BUILD + 0.14:
            self.crt(img, (b - BUILD) / 0.14)
        if b >= OUTRO + 1:
            self.crt(img, min(1.0, (b - OUTRO - 1) / 0.45), off=True)
        return to565(img)


_INTRO: Cracktro | None = None


def _render(fi: int) -> bytes:
    return _INTRO.frame(fi).tobytes()


def main():
    global _INTRO
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(OUT / "kaia-cracktro.mkv"))
    ap.add_argument("--stills", help="comma-separated seconds: write those frames as PNGs instead")
    ap.add_argument("--share", action="store_true", help="also write a 3840x1080 mp4 next to --out")
    ap.add_argument("--name", default=os.environ.get("KAIA_INTRO_NAME", "EKCO"))
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 4))
    ap.add_argument("--make-art", metavar="DIR", help="recrop art/ from the Kaia images in DIR, then stop")
    args = ap.parse_args()
    if args.make_art:
        make_art(Path(args.make_art).expanduser())
        return

    _INTRO = Cracktro(args.name)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.stills:
        for s in args.stills.split(","):
            fi = min(NF - 1, int(float(s) * FPS))
            p = out.with_name(f"cracktro-{float(s):05.2f}.png")
            Image.fromarray(_INTRO.frame(fi)).save(p)
            print(p)
        return

    wav = out.with_suffix(".wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((_INTRO.audio.T * 32767).astype("<i2").tobytes())
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(wav), "-c:v", "libx264rgb", "-preset", "slow", "-crf", "16",
           "-c:a", "flac", "-shortest", str(out)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    with mp.get_context("fork").Pool(args.jobs) as pool:
        for fi, data in enumerate(pool.imap(_render, range(NF), chunksize=4)):
            ff.stdin.write(data)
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
