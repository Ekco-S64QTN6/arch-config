#!/usr/bin/env python3
"""KAIA // MAZE, the trailer: shots of the screensaver cut on the beat of a tune
played on the login intro's instruments (its song, its robot voice, its rain).

One monitor's view, 480x270, is the whole frame: 16:9, scaled 8x (sharp) to 4K,
which keeps the pixels crisp after a video site re-encodes it. The shots are fixed
seeds and seconds of the maze, so it comes out the same every time; Pixel meows
where Pixel is seen, thunder follows the lightning, and the glass rings as the
world turns over.

    python3 maze/trailer.py --sheet out.png 3,9.5,27   frames at those seconds, as PNG
    python3 maze/trailer.py --wav out.wav              the music alone
    python3 maze/trailer.py --out out.mp4              3840x2160, 60 fps, with the music
"""
from __future__ import annotations

import argparse
import math
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.signal import fftconvolve

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "intro"))
import maze as M        # noqa: E402
import cracktro as C    # noqa: E402

K = C.K
VW, H = M.VW, M.H
FPS = 60
SR, BAR, STEP = C.SR, C.BAR, C.STEP
END_BAR = 27.5
DUR = END_BAR * BAR
NF = int(round(DUR * FPS))
NS = int(round(DUR * SR))
DITH = M.DITH[:, :VW]

# Sections, in bars.
TERM, OPEN, BUILD, MAIN, BREAK, FINAL, OUTRO = 0, 2, 4, 6, 14, 16, 24
POWER = 26.75                       # the CRT switches off

# (first bar, bar after the last, seed, the maze's second at the first bar, captions).
# A caption is (seconds into the shot, words[, seconds into the shot it goes]).
SHOTS = [
    (2, 4, 8, 0.0, []),
    (4, 5, 2, 1.6, []),
    (5, 6, 6, 222.25, []),
    (6, 8, 6, 76.4, [(0.15, "a new maze every time")]),
    (8, 10, 7, 268.4, [(0.15, "Pixel walks it too")]),
    (10, 12, 7, 165.8, [(0.15, "right hand on the wall")]),
    (12, 14, 8, 62.3, [(0.15, "rooftops in the rain")]),
    (14, 16, 2, 19.0, [(0.15, "walk through the glass"), (1.75, "and the world turns over")]),
    (16, 17, 5, 225.0, []),
    (17, 18, 1, 37.4, []),
    (18, 19, 6, 90.6, []),
    (19, 20, 3, 109.6, []),
    (20, 21, 5, 18.4, []),
    (21, 22, 7, 263.95, []),
    (22, 24, 1, None, [(0.15, "find the way out", 2.7)]),    # starts so the light is whitest at bar 24
]
END_SEED, END_T0 = 8, 1.2           # behind the title: the opening's window onto the city


def bar_t(bar: float) -> float:
    return bar * BAR


def exit_white(seed: int, near: float) -> float:
    """When the walk out of the maze nearest `near` is whitest."""
    s, n = M.Saver(seed, 30), 0
    while n / 30 < near + 3:
        n += 1
        s.update(n / 30)
        if s.action[0] == "exit" and s.action[1] > near - 3:
            return s.action[1] + 0.55 * s.action[2]
    raise SystemExit(f"seed {seed} leaves no maze near {near}s")


def resolve_shots():
    out = []
    for b0, b1, seed, t0, caps in SHOTS:
        if t0 is None:
            t0 = exit_white(seed, 66.6) - bar_t(b1 - b0)
        out.append((b0, b1, seed, t0, caps))
    return out


# ═══ Pictures ═══════════════════════════════════════════════════════

def to565(img):
    q = np.floor(np.clip(img, 0, 255) / 255 * M.LEVELS + DITH)
    return (np.minimum(q, M.LEVELS) * (255 / M.LEVELS)).astype(np.uint8)


def advance(s, t0):
    """Walk a fresh saver to t0 the way the scans did, 30 steps a second."""
    n = 0
    while (n + 1) / 30 < t0:
        n += 1
        s.update(n / 30)
    s.update(t0)


def typed(s: str, since: float, rate: float = 30.0) -> str:
    return s[:max(0, int(since * rate))] if since > 0 else ""


def cursor(img, x, y, t, font=C.F12, color=K["text"]):
    cw, ch = C.CELL[id(font)]
    if int(t * 2.5) % 2 == 0:
        img[y + 1:y + ch - 1, x:x + cw - 1] = color


def caption(img, words: str, since: float, left: float):
    """Bottom left, typed on a line of shade, gone just before the cut."""
    if since < 0 or left < 0.08:
        return
    shown = "> " + typed(words, since)
    x, y = 10, H - 26
    cw, ch = C.CELL[id(C.F12)]
    w = cw * (len(words) + 3) + 6
    img[y - 3:y + ch + 2, x - 4:x - 4 + w] *= 0.45
    C.text(img, C.F12, shown, x, y, K["text"])
    if len(shown) - 2 >= len(words):
        cursor(img, x + cw * len(shown), y, since)


def terminal(T: float):
    img = np.empty((H, VW, 3), np.float32)
    img[:] = K["bg"]
    x, y = 24, 104
    cw, ch = C.CELL[id(C.F16)]
    l1 = typed("desktop idle 10:00", T - 0.25, 40)
    C.text(img, C.F16, l1, x, y, K["dim"])
    t2 = T - bar_t(1)
    l2 = "$ " + typed("kaia-maze", t2 - 0.1, 16) if t2 > 0 else ""
    C.text(img, C.F16, l2, x, y + 24, K["green"])
    l3 = typed("building a maze...", t2 - 1.0, 40)
    C.text(img, C.F16, l3, x, y + 48, K["dim"])
    at = (x + cw * len(l3), y + 48) if l3 else (x + cw * len(l2), y + 24) if t2 > 0 else (x + cw * len(l1), y)
    cursor(img, at[0], at[1], T, C.F16, K["green"] if t2 > 0 else K["dim"])
    return img


def title_mask():
    m = C.text_mask(C.F24, "KAIA // MAZE")
    return np.kron(m, np.ones((2, 2), bool))


# The title comes on like the neon in the maze: a stutter, then steady (frames on, off).
FLICKER = [3, 2, 2, 4, 1, 3, 6]


def lit(frame: int) -> bool:
    on = True
    for n in FLICKER:
        if frame < n:
            return on
        frame -= n
        on = not on
    return True


TITLE = None


def end_card(img, t: float):
    """The title over the opening's window, out of the white of the exit."""
    global TITLE
    if TITLE is None:
        TITLE = title_mask()
    m = TITLE
    h, w = m.shape
    x, y = (VW - w) // 2, 78
    # The maze behind, dimmed, and dimmer still in a soft band behind the words.
    rows = np.arange(H)[:, None, None]
    band = np.clip(np.minimum(rows - (y - 26), (y + h + 70) - rows) / 24, 0, 1)
    img *= 0.34 * (1 - 0.5 * band)
    grad = np.zeros((h, w, 3), np.float32)
    k = np.linspace(0, 1, h)[:, None, None]
    grad[:] = K["cyan"] * (1 - k) + K["pink"] * k
    if lit(int(t * FPS)):
        glow = M.ndi.gaussian_filter(np.pad(m.astype(np.float32), 8), 3.5)[..., None]
        glow /= glow.max()
        ph, pw = glow.shape[:2]
        col = np.zeros((ph, pw, 3), np.float32)
        col[8:8 + h, 8:8 + w] = grad
        col = M.ndi.grey_dilation(col, size=(9, 9, 1))
        img[y - 8:y - 8 + ph, x - 8:x - 8 + pw] += glow * col * 0.6
        C.blit_mask(img, m, x + 2, y + 2, K["bg"])
        C.blit_mask(img, m, x, y, grad)
    else:
        C.blit_mask(img, m, x, y, grad * 0.22)
    cw, ch = C.CELL[id(C.F12)]
    for i, (s, col, at) in enumerate((("a screensaver for the KAIA desktop", K["text"], 0.55),
                                      ("drawn on the CPU, frame by frame", K["mid"], 1.25))):
        line = typed(s, t - at, 34)
        C.text(img, C.F12, line, (VW - cw * len(s)) // 2, y + h + 22 + i * 18, col)
    white = 1 - C.ease_out(min(1.0, t / 0.9))
    if white > 0:
        img[:] = img * (1 - white) + np.array([200, 245, 255], np.float32) * white
    return img


def power_off(img, tau: float):
    """A CRT switching off: down to a bright line, the line to a dot, the dot out."""
    out = np.zeros_like(img)
    if tau < 0.16:
        p = M.smooth(tau / 0.16)
        hh = max(2, int(round(H * (1 - p))))
        rows = np.linspace(0, H - 1, hh).astype(int)
        band = img[rows] * (1 + 2.5 * p) + 60 * p
        y0 = (H - hh) // 2
        out[y0:y0 + hh] = band
    elif tau < 0.3:
        p = M.smooth((tau - 0.16) / 0.14)
        ww = max(2, int(round(VW * (1 - p))))
        x0 = (VW - ww) // 2
        out[H // 2 - 1:H // 2 + 1, x0:x0 + ww] = K["text"] * 1.1
    elif tau < 0.6:
        p = (tau - 0.3) / 0.3
        out[H // 2 - 1:H // 2 + 1, VW // 2 - 1:VW // 2 + 1] = K["white"] * (1 - p)
    return out


def cat_in_sight(s) -> bool:
    """Pixel can be heard where Pixel can be seen: some of the cat with no wall in front."""
    a = s.ang
    eye = s.pos - M.BACK * np.array([math.cos(a), math.sin(a)])
    cat, _ = s.cat_pos(s.t)
    rel = cat - eye
    dist = float(np.hypot(*rel))
    if dist < 0.2:                       # nearer, the maze does not draw it
        return False
    across = np.array([-rel[1], rel[0]]) / dist
    for off in (-0.12, -0.06, 0.0, 0.06, 0.12):
        r = rel + across * off
        d = float(np.hypot(*r))
        if s.cast(eye, np.array([r[0] / d]), np.array([r[1] / d]))[0][0] > d - 0.05:
            return True
    return False


class Cut:
    """Every frame of the trailer in order, and what happened in them."""

    def __init__(self):
        self.shots = resolve_shots()
        self.events = {"meow": [], "strike": [], "flip": []}
        self.saver = None
        self.which = None

    def maze(self, shot_key, seed, t0, t):
        if self.which != shot_key:
            self.saver = M.Saver(seed, FPS)
            advance(self.saver, t0)
            self.which = shot_key
            self.said = self.saver.cat_said
            self.struck = self.saver.strikes[0] if self.saver.strikes else None
            self.flipping = self.saver.action[0] == "flip"
        s = self.saver
        s.update(t)
        img = s.frame()[:, :VW].astype(np.float32)
        return img

    def note_events(self, T, t):
        s = self.saver
        if s.cat_said != self.said:
            self.said = s.cat_said
            if cat_in_sight(s):
                self.events["meow"].append(T)
        if s.strikes and s.strikes[0] != self.struck:
            self.struck = s.strikes[0]
            self.events["strike"].append((T, s.theme["ceiling"] == "sky"))
        flipping = s.action[0] == "flip"
        if flipping and not self.flipping:
            kind, a0, dur, _ = s.action
            self.events["flip"].append((T - (t - a0), dur))
        self.flipping = flipping

    def frame(self, i: int) -> np.ndarray:
        T = i / FPS
        bar = T / BAR
        if bar < OPEN:
            img = terminal(T)
        elif bar < OUTRO:
            for k, (b0, b1, seed, t0, caps) in enumerate(self.shots):
                if b0 <= bar < b1:
                    break
            since = T - bar_t(b0)
            t = t0 + since
            img = self.maze(k, seed, t0, t)
            self.note_events(T, t)
            left = bar_t(b1) - T
            for j, (at, words, *end) in enumerate(caps):
                until = end[0] if end else caps[j + 1][0] if j + 1 < len(caps) else 1e9
                if at <= since < until:
                    caption(img, words, since - at, min(left, until - since))
        else:
            t = END_T0 + T - bar_t(OUTRO)
            img = self.maze("end", END_SEED, END_T0, t)
            img = end_card(img, T - bar_t(OUTRO))
        if bar >= POWER:
            img = power_off(img, T - bar_t(POWER))
        return to565(img)


# ═══ The music ══════════════════════════════════════════════════════

def chord_of(bar: int) -> str:
    if bar == BREAK:
        return "Gm"
    if bar == BREAK + 1:
        return "A"
    if bar >= OUTRO:
        return "Dm"
    return C.PROG[bar % 4] if bar < OPEN else C.PROG[(bar - OPEN) % 4]


def grooving(bar: int) -> bool:
    return MAIN <= bar < BREAK or FINAL <= bar < OUTRO


VOICE_AT = {1: (0, 57, 53), 3: (0, 58, 53), BREAK: (0, 58, 55), OUTRO: (6, 57, 50)}


def compose(events) -> np.ndarray:
    chans = {c: np.zeros((2, NS)) for c in ("drums", "bass", "seq", "lead")}
    send = np.zeros((2, NS))
    kicks = []

    def add(c, t0, sig, gain=1.0, pan=0.0, rev=0.0):
        i = int(round(t0 * SR))
        if i >= NS or len(sig) == 0 or i < 0:
            return
        j = min(i + len(sig), NS)
        s = sig[:j - i] * gain
        ang = (pan + 1) * math.pi / 4
        for k, g in ((0, math.cos(ang)), (1, math.sin(ang))):
            chans[c][k, i:j] += s * g
            if rev:
                send[k, i:j] += s * g * rev

    secs = C.secs
    prev = None
    for bar in range(OUTRO + 1):
        ch = chord_of(bar)
        v, r = C.CHORDS[ch], C.ROOT[ch]
        t0 = secs(bar)
        nb = int(BAR * SR)

        # Strings, each chord ringing into the next.
        if bar < OUTRO:
            n = nb + int(0.4 * SR)
            tt = np.arange(n) / SR
            env = np.minimum(1, tt / (BAR if bar == 0 else 0.25))
            env[nb:] *= np.linspace(1, 0, n - nb)
            lvl = 0.26 if bar < BUILD else 0.32 if BREAK <= bar < FINAL else 0.24
        else:
            n = int(2.2 * BAR * SR)
            tt = np.arange(n) / SR
            env = np.minimum(1, tt / 0.05) * np.exp(-tt / 1.5)
            lvl = 0.26
        add("seq", t0, C.strings(v + [v[0] - 12], n) * env, lvl, rev=0.45)

        # The sequencer, ping-ponging left and right.
        if bar < OUTRO:
            tones = [x - 12 for x in v] + v
            sides = [np.zeros(nb + int(0.2 * SR)) for _ in range(2)]
            for s in range(16):
                y = C.blip(tones[C.ARP[s]])
                i = int(s * STEP * SR)
                sides[s % 2][i:i + len(y)] += y * (1.0 if s % 4 == 0 else 0.72)
            if bar == 0:
                fc = 300 * 12 ** (np.arange(len(sides[0])) / len(sides[0]))
            elif bar == 1:
                fc = np.full(len(sides[0]), 3600.0)
            else:
                fc = np.full(len(sides[0]), 1300.0 if BREAK <= bar < FINAL else 4200.0)
            lvl = 0.2 if bar < MAIN else 0.13 if BREAK <= bar < FINAL else 0.14
            for k, pan in ((0, -0.45), (1, 0.45)):
                add("seq", t0, C.sweep_lowpass(sides[k], fc), lvl, pan=pan, rev=0.25)

        # Bass.
        if bar == BUILD:
            for s in range(0, 16, 2):
                add("bass", secs(bar, s), C.bass_note(r, 2 * STEP, cutoff=300 + 700 * s / 16), 0.5)
        elif bar == BUILD + 1 or grooving(bar):
            for s, off, ln in C.BASS:
                add("bass", secs(bar, s), C.bass_note(r + off, ln * STEP), 0.5)
        elif BREAK <= bar < FINAL:
            add("bass", t0, C.sub_note(r, BAR), 0.32)
        elif bar == OUTRO:
            add("bass", t0, C.sub_note(r, 1.5 * BAR), 0.4)

        # Lead, with an echo; in the last choruses a harmony a third below and a bell an octave up.
        line, extra, gain = [], False, 0.34
        if MAIN <= bar < MAIN + 4:
            line = C.MEL_1[bar - MAIN]
        elif MAIN + 4 <= bar < BREAK:
            line = C.MEL_2[bar - MAIN - 4]
        elif BREAK <= bar < FINAL:
            line, gain = C.MEL_BRK[bar - BREAK], 0.24
        elif FINAL <= bar < FINAL + 4:
            line, extra = C.MEL_1[bar - FINAL], True
        elif FINAL + 4 <= bar < OUTRO:
            line, extra = C.MEL_2[bar - FINAL - 4], True
        elif bar == OUTRO:
            line = [(0, 81, 4), (4, 86, 12)]
        if not line:
            prev = None
        for s, nt, ln in line:
            y = C.lead_note(nt, ln, prev)
            prev = nt
            add("lead", secs(bar, s), y, gain, rev=0.25)
            add("lead", secs(bar, s + 3), y, gain * 0.3, pan=0.55, rev=0.3)
            add("lead", secs(bar, s + 6), y, gain * 0.12, pan=-0.55, rev=0.3)
            if extra:
                add("lead", secs(bar, s), C.lead_note(C.third_below(nt), ln), gain * 0.42, pan=-0.25, rev=0.25)
                add("seq", secs(bar, s), C.bell(nt + 12), 0.1, pan=0.25, rev=0.4)

        # Her name.
        if bar in VOICE_AT:
            s, kai, a = VOICE_AT[bar]
            y = C.say_kaia(kai, a)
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
            if bar in (BREAK - 1, OUTRO - 1):
                kd, toms = [0, 4, 8, 12], [(13, 50), (14, 45), (15, 40)]
        elif bar == BREAK:
            chh = list(range(0, 16, 2))
        elif bar == BREAK + 1:
            kd, chh = [0, 4, 8, 12], list(range(16))
            roll = [(s, 0.25 + 0.75 * s / 15) for s in range(16)] + [(s + 0.5, 0.9) for s in range(12, 16)]
        elif bar == OUTRO:
            kd = [0]
        for s in kd:
            add("drums", secs(bar, s), C.kick(), 0.6)
            kicks.append(secs(bar, s))
        for s in sn:
            add("drums", secs(bar, s), C.snare(), 0.26, rev=0.2)
        for s in cl:
            add("drums", secs(bar, s), C.clap(), 0.2, pan=0.05, rev=0.25)
        for s in chh:
            add("drums", secs(bar, s), C.hat(), 0.065 if s % 4 == 2 else 0.04, pan=-0.3)
        for s in oh:
            add("drums", secs(bar, s), C.hat(True), 0.11, pan=0.3)
        for s, nt in toms:
            add("drums", secs(bar, s), C.tom(nt), 0.4, pan=0.4 - 0.25 * (s - 13), rev=0.25)
        for s, vel in roll:
            add("drums", secs(bar, s), C.snare(), 0.24 * vel, rev=0.2)
        if bar in (MAIN, MAIN + 4, BREAK, FINAL, FINAL + 4, OUTRO):
            add("drums", t0, C.crash(), 0.15, pan=0.25, rev=0.3)
        if bar in (OPEN - 1, BUILD + 1, BREAK + 1, OUTRO - 1):
            dur = BAR / 2 if bar == OPEN - 1 else BAR
            add("seq", secs(bar + 1) - dur, C.riser(dur), 0.1, rev=0.3)

    # The weather, the cat and the glass, where the pictures have them.
    add("seq", 0.0, C.rain(secs(BUILD + 2)), 0.12)
    add("seq", secs(BREAK), C.rain(2 * BAR), 0.12)
    add("seq", secs(OUTRO), C.rain(END_BAR * BAR - secs(OUTRO)), 0.1)
    for T, sky in events["strike"]:
        add("seq", T, C.thunder(), 0.32 if BREAK <= T / BAR < FINAL else 0.16, rev=0.2)
    for T in events["meow"]:
        add("lead", T, C.meow(), 0.2, pan=0.3, rev=0.3)
    for T, dur in events["flip"]:
        for k in range(8):
            at = T + dur * k / 8
            cv = C.CHORDS[chord_of(int(at / BAR))]
            add("seq", at, C.bell(cv[k % 4] + 12 * (1 + k // 4), 0.9), 0.09, pan=-0.6 + 0.17 * k, rev=0.6)
    add("seq", secs(POWER), C.power_off(), 0.3)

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
        chans[c] = np.stack([C.crunch(chans[c][k]) for k in range(2)])

    n = int(1.8 * SR)
    tt = np.arange(n) / SR
    wet = np.zeros((2, NS))
    rng = np.random.default_rng(2026)
    for k in range(2):
        ir = rng.normal(0, 1, n) * np.exp(-tt * 3.2)
        ir /= np.sqrt((ir ** 2).sum())
        wet[k] = fftconvolve(send[k], ir)[:NS]
    out = sum(chans.values()) + wet * 0.5
    # When the CRT goes off, the sound goes with it, after its own click.
    cut = int((secs(POWER) + 0.5) * SR)
    out[:, cut:] *= np.exp(-np.arange(NS - cut) / SR / 0.2)
    out = np.tanh(out * 1.25) / np.tanh(1.25)
    out *= 0.84 / np.abs(out).max()
    f = int(0.4 * SR)
    out[:, -f:] *= np.linspace(1, 0, f)
    return out.astype(np.float32)


def write_wav(path: Path, audio: np.ndarray):
    pcm = (np.clip(audio.T, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


# ═══ Output ═════════════════════════════════════════════════════════

def gather_events():
    cut = Cut()
    for i in range(NF):
        cut.frame(i)
    return cut.events


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sheet", nargs=2, metavar=("PNG", "SECONDS"))
    ap.add_argument("--wav", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--crf", type=int, default=16)
    args = ap.parse_args()
    if args.sheet:
        png, secs = args.sheet
        want = sorted(float(x) for x in secs.split(","))
        cut, tiles = Cut(), []
        for i in range(NF):
            if not want:
                break
            img = cut.frame(i)
            if i / FPS >= want[0]:
                tiles.append(Image.fromarray(img).resize((VW * 2, H * 2), Image.NEAREST))
                want.pop(0)
        sheet = Image.new("RGB", (VW * 4, H * 2 * ((len(tiles) + 1) // 2)))
        for k, im in enumerate(tiles):
            sheet.paste(im, ((k % 2) * VW * 2, (k // 2) * H * 2))
        sheet.save(png)
        print(png)
        return
    events = gather_events()
    print("events:", {k: [round(x if isinstance(x, float) else x[0], 2) for x in v] for k, v in events.items()})
    audio = compose(events)
    wav = (args.out or args.wav).with_suffix(".wav")
    write_wav(wav, audio)
    print(wav)
    if not args.out:
        return
    enc = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y",
         "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{VW}x{H}", "-r", str(FPS), "-i", "-",
         "-i", str(wav),
         "-vf", "scale=3840:2160:flags=neighbor:out_color_matrix=bt709:out_range=tv,format=yuv420p",
         "-c:v", "libx264", "-preset", "slow", "-crf", str(args.crf), "-tune", "animation",
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
         "-c:a", "aac", "-b:a", "320k", "-movflags", "+faststart", "-shortest", str(args.out)],
        stdin=subprocess.PIPE)
    cut = Cut()
    for i in range(NF):
        enc.stdin.write(cut.frame(i).tobytes())
    enc.stdin.close()
    enc.wait()
    print(args.out)


if __name__ == "__main__":
    main()
