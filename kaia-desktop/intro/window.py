"""Kaia at her window, alive: the picture of her both intros show.

The pictures are crops of two of the Kaia images, kept in art/ at 1280x572
(`cracktro.py --make-art DIR` makes them). A `Window` takes one apart into her
(the green of her), the city's lights, its neon and its sky, and each frame it
runs the rain down the glass behind her, twinkles the lights, stutters the
neon, pulses her circuitry with the music, flashes lightning across the sky and
creeps the camera in on her.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ART = Path(__file__).resolve().parent / "art"


class Window:
    """One picture of her, drawn at `size` (w, h).

    `crop` is the part of the art to use, in its own pixels (1280x572); `focus` is where
    the camera creeps in, and `red_box` where small red lights blink, both as fractions
    of the picture. `duration` is how long the neon's stutter is planned for, in seconds;
    `band` is how often a band of light runs down her.
    """

    def __init__(self, name: str, size, crop=None, focus=(0.4, 0.33), seed=0, red_box=None,
                 duration=60.0, band=4.0):
        w, h = size
        self.w, self.h, self.band = w, h, band
        s = w / 640                      # the masks were tuned at 640 across
        im = Image.open(ART / f"{name}.webp").convert("RGB")
        if crop:
            im = im.crop(crop)
        if im.size != (2 * w, 2 * h):
            im = im.resize((2 * w, 2 * h), Image.LANCZOS)
        big = np.asarray(im, np.float32)
        small = big.reshape(h, 2, w, 2, 3).mean((1, 3))
        self.big = np.pad(big, ((0, 1), (0, 1), (0, 0)), mode="edge")
        r, g, b = small[..., 0], small[..., 1], small[..., 2]
        green = g - np.maximum(r, b)
        her = ndi.gaussian_filter(green, 3 * s) > 6
        lab, n = ndi.label(her)
        her = lab == 1 + int(np.argmax(ndi.sum(her, lab, range(1, n + 1))))
        her = ndi.binary_fill_holes(ndi.binary_closing(her, iterations=max(1, round(6 * s))))
        for y in range(h):               # her face and the clear parts of her aren't green
            xs = np.nonzero(her[y])[0]
            if len(xs):
                her[y, xs[0]:xs[-1] + 1] = True
        self.her = ndi.binary_dilation(her, iterations=max(1, round(4 * s)))
        self.glow = (np.clip((green - 8) / 50, 0, 1) * self.her).astype(np.float32)
        out = ~ndi.binary_dilation(self.her, iterations=max(1, round(3 * s)))
        r_ = np.random.default_rng(seed)

        bright = small.max(-1)
        self.lights = (np.clip((bright - 175) / 60, 0, 1) * out).astype(np.float32)
        lab, n = ndi.label(self.lights > 0)
        self.phase = r_.uniform(0, 2 * np.pi, n + 1).astype(np.float32)[lab]
        self.rate = r_.uniform(1.5, 5.0, n + 1).astype(np.float32)[lab]

        neon = (r > 130) & (b > 100) & (g < 0.62 * np.minimum(r, b)) & out
        lab, n = ndi.label(ndi.binary_dilation(neon, iterations=3))
        self.neon_id = np.where(ndi.binary_dilation(neon, iterations=1) & out, lab, 0)
        self.neon_table = r_.random((n + 1, int(duration * 14) + 2))
        self.neon_table[0] = 1.0

        self.red = np.zeros((h, w), np.float32)
        if red_box:
            x0, y0, x1, y1 = (int(round(f * d)) for f, d in zip(red_box, (w, h, w, h)))
            red = (r > 120) & (g < 0.5 * r) & (b < 0.9 * r)
            self.red[y0:y1, x0:x1] = red[y0:y1, x0:x1]
            self.red = ndi.gaussian_filter(self.red, 1.2 * s) * 2.2

        yy = np.arange(h, dtype=np.float32)[:, None]
        self.sky = (out * (1 - yy / h) ** 0.8).astype(np.float32)
        self.focus = (focus[0] * w, focus[1] * h)

        nr = int(260 * w * h / (640 * 286))   # as many drops for the area as at 640x286
        self.rx, self.ry = r_.uniform(-40 * s, w, nr), r_.uniform(0, h + 40 * s, nr)
        self.rv = r_.uniform(380, 620, nr) * h / 286
        self.rl, self.ra = r_.integers(4, 13, nr), r_.uniform(0.15, 0.42, nr)
        nd = max(4, int(16 * s))
        self.dx, self.dy, self.dv = r_.uniform(0, w, nd), r_.uniform(0, h, nd), r_.uniform(10, 34, nd) * s
        f = int(100 * h / 286)           # the picture darkens towards the sill
        fade = np.ones(h, np.float32)
        fade[h - f:] = 1 - 0.93 * np.linspace(0, 1, f) ** 1.15
        self.fade = fade[:, None, None]

    def render(self, t, zoom=1.0, kick=0.0, flash=0.0):
        w, h = self.w, self.h
        cx, cy = self.focus
        u = (np.arange(w) + 0.5 - cx) / zoom + cx
        v = (np.arange(h) + 0.5 - cy) / zoom + cy
        su, sv = u * 2 - 0.5, v * 2 - 0.5
        x0 = np.clip(np.floor(su).astype(int), 0, 2 * w - 1)
        y0 = np.clip(np.floor(sv).astype(int), 0, 2 * h - 1)
        fx = np.clip(su - x0, 0, 1)[None, :, None]
        fy = np.clip(sv - y0, 0, 1)[:, None, None]
        rows = self.big[y0] * (1 - fy) + self.big[y0 + 1] * fy
        img = rows[:, x0] * (1 - fx) + rows[:, x0 + 1] * fx
        iu = np.clip(u.astype(int), 0, w - 1)
        iv = np.clip(v.astype(int), 0, h - 1)

        def pick(a):
            return a[iv][:, iu]

        # Her circuitry: the music, and a band of light running down her.
        band_y = ((t / self.band) % 1) * (h * 1.28) - h * 0.14
        band = np.exp(-((np.arange(h) - band_y) / (h / 32)) ** 2)[:, None]
        img *= 1 + (pick(self.glow) * (0.7 * kick + 0.8 * band))[..., None]
        img *= 1 + (pick(self.lights) * 0.4 * np.sin(t * pick(self.rate) + pick(self.phase)))[..., None]
        k = min(int(t * 14), self.neon_table.shape[1] - 1)
        level = np.where(self.neon_table[:, k] < 0.09, 0.28, 1.0)
        img *= level[pick(self.neon_id)][..., None]
        if (t % 1.3) < 0.1 or 0.22 <= (t % 1.3) < 0.3:
            img += pick(self.red)[..., None] * np.array([255, 60, 60], np.float32) * 0.8
        if flash:
            img += (pick(self.sky) * flash)[..., None] * np.array([110, 120, 160], np.float32)
        self.rain(img, pick(self.her), t)
        return img * self.fade

    def rain(self, img, her, t):
        w, h = self.w, self.h
        col = np.array([170, 200, 235], np.float32)
        head = ((self.ry + t * self.rv) % (h + 40 * w / 640)) - 20 * w / 640
        for k in range(13):
            y = (head - k).astype(int)
            x = (self.rx + y * 0.12).astype(int)
            ok = (k < self.rl) & (y >= 0) & (y < h) & (x >= 0) & (x < w)
            y, x, a = y[ok], x[ok], (self.ra * (1 - k / 14))[ok]
            keep = ~her[y, x]
            y, x, a = y[keep], x[keep], a[keep][:, None]
            img[y, x] = img[y, x] * (1 - a) + col * a
        # Drops running slowly down the glass, a bright head and a trail.
        y = (self.dy + t * self.dv) % (h + 10)
        for k in range(12):
            yk = (y - k).astype(int)
            xk = (self.dx + 1.5 * np.sin(yk * 0.07 + self.dx)).astype(int)
            ok = (yk >= 0) & (yk < h) & (xk >= 0) & (xk < w - 1)
            yk, xk = yk[ok], xk[ok]
            keep = ~her[yk, xk]
            yk, xk = yk[keep], xk[keep]
            a = 0.55 if k < 2 else 0.2 * (1 - k / 12)
            img[yk, xk] = img[yk, xk] * (1 - a) + col * a
            if k < 2:
                img[yk, xk + 1] = img[yk, xk + 1] * (1 - a) + col * a
