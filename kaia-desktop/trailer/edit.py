"""The 16:9 local cut. One continuous music bed, timed from the login cue."""

import argparse
import subprocess
from bisect import bisect_right
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont
from scenes import CUES, FPS, HERE, PROJECTS, RICE, TRACK, module, song

SIZE = (1920, 1080)
ICE, GREEN, AMBER, DARK = "#edfff9", "#76ecd2", "#ffa564", "#010809"
TITLES = [
    ("Kaia", "Linux security agent"),
    ("Kaiacord", "A Discord bot with memory and moods"),
    ("Kaiagotchi", "A Wi-Fi companion with moods"),
    ("KaiaRX", "Radio scanner and shortwave receiver"),
    ("KaiaBooth", "Two decks and a beatmatched mix"),
    ("KaiaStrudel", "Live coding with sound"),
    ("Aquarium", "A planted tank in ASCII"),
    ("Maze", "Find Pixel in the rain"),
]
# Close-ups on the opening downbeat. Zoom and focus in fractional coordinates.
DETAILS = [
    ((1.72, 0.96, 0.00), (1.48, 0.98, 0.00)),
    ((1.65, 0.00, 0.69), (1.38, 0.00, 0.58)),
    ((1.62, 0.96, 0.00), (1.46, 0.99, 0.01)),
    ((1.32, 0.00, 0.00), (1.62, 0.00, 0.01)),
    ((1.36, 0.00, 0.42), (1.49, 0.00, 0.31)),
    ((1.52, 0.55, 0.02), (1.37, 0.85, 0.00)),
]


def ease(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


@lru_cache(None)
def font(size, weight=0):
    if not weight:
        return ImageFont.truetype("/usr/share/fonts/MapleMono-TTF/MapleMono-Regular.ttf", size)
    face = ImageFont.truetype("/usr/share/fonts/Adwaita/AdwaitaSans-Regular.ttf", size)
    face.set_variation_by_axes([32, weight])
    return face


def letters(d, x, y, txt, size, space, color):
    for i, c in enumerate(txt):
        d.text((round(x + (i - (len(txt) - 1) / 2) * space), y), c, color, font=font(size), anchor="mm")


def move(im, start, end, u):
    z, x, y = [a + (b - a) * u for a, b in zip(start, end)]
    w, h = im.width / z, im.height / z
    l, t = (im.width - w) * x, (im.height - h) * y
    return im.resize(SIZE, Image.Resampling.BICUBIC, (l, t, min(im.width, l + w), min(im.height, t + h)))


def dim(im, opacity):
    return im.point(lambda v: v * opacity)


def load(file):
    with Image.open(file) as im:
        return im.convert("RGB")


@lru_cache(None)
def shade():
    y, x = np.mgrid[0:270, 0:480] / 270
    a = np.clip(1.7 * (y - 0.22) - 0.62 * x, 0, 1)
    mask = Image.fromarray(np.uint8(245 * a * a * (3 - 2 * a))).resize(SIZE)
    return mask


class Edit:
    def __init__(self, folder):
        self.root = folder
        self.plates = folder / "plates"
        self.left = load(self.plates / "left.png")
        self.right = load(self.plates / "right.png")
        self.wall = load(RICE / "astra/Pictures/KAIA Wallpapers/sigil-left.png")
        self.black = Image.new("RGB", SIZE, DARK)
        self.logo = self.intro(405).crop((58, 420, 892, 646)).point(lambda v: max(0, v - 30) * 1.14)
        tank = module("meter", HERE.parents[2] / "KaiaAquarium/tools/trailer.py")
        tank.FPS = FPS
        self.spectrum = tank.levels(song(), 64)
        self.peaks = np.maximum.reduce([np.roll(self.spectrum, i, 0) - 0.025 * i for i in range(13)])

    def intro(self, n):
        return load(self.plates / "intro" / f"{n:03}.jpg")

    def bars(self, d, n, x, y, width=4, step=8, high=66, color=GREEN, peak=False):
        for i, level in enumerate(self.spectrum[n]):
            l = x + round(i * step)
            d.rectangle((l, y - int(level * high) - 1, l + width, y), color)
            if peak:
                top = y - int(high * self.peaks[n, i]) - 4
                d.rectangle((l, top, l + width, top + 1), AMBER)

    def left_screen(self, n):
        im = self.left.copy()
        t = n - 540
        if 0 <= t < 240:
            avatar = load(self.plates / "core" / f"{t:03}.jpg")
            im.paste(avatar, (28, 31))
            for rect in [(34, 39, 131, 68), (370, 40, 509, 67), (35, 316, 205, 349)]:
                im.paste(self.left.crop(rect), rect)
        d = ImageDraw.Draw(im)
        self.bars(d, n, 1360, 600, 5, 8.25, 72, "#81dbcc", True)
        return im

    def right_screen(self, n):
        im = self.right.copy()
        d = ImageDraw.Draw(im)
        seconds = 12 + (n - CUES[4]) // FPS
        d.rectangle((1596, 110, 1632, 143), "#051011")
        d.text((1597, 137), str(seconds), "#81dbcc", font=font(26), anchor="ls")
        # A fictional irssi exchange in the space reserved for the terminal.
        lines = [
            ("*", "Now talking in #afterhours"),
            ("pixel", "you still up?"),
            ("kaia", "yeah. listening to the rain."),
            ("pixel", "what’s on the decks?"),
            ("kaia", "massive attack. angel."),
            ("pixel", "leave it on."),
        ]
        for i, (user, line) in enumerate(lines):
            if n < CUES[4] + (i - 3) * 22:
                continue
            y = 782 + 34 * i
            d.text((48, y), f"00:35:{30 + i * 5:02d}", "#88aaa9", font=font(19))
            d.text((274, y), user, GREEN if user == "kaia" else AMBER, font=font(20), anchor="rt")
            d.text((299, y), line, ICE, font=font(20), anchor="lt")
        d.line((42, 995, 1298, 995), "#28625a", 1)
        d.text((50, 1006), "#afterhours   ›", GREEN, font=font(19))
        if n // 14 % 2:
            d.rectangle((244, 1010, 254, 1030), ICE)
        return im

    def monitors(self, n):
        if n < CUES[2]:
            live = self.left_screen(n)
            im = self.wall.copy()
            for k, (x, y, r, b) in enumerate(
                [(16, 16, 528, 1024), (1344, 16, 1904, 432), (1344, 448, 1904, 640), (1344, 656, 1904, 1024)]
            ):
                a = ease((n - 540 - k * 3) / 22)
                box = (x, y, r, b)
                im.paste(Image.blend(self.wall.crop(box), live.crop(box), a), box)
            u = ease((n - 575) / (CUES[2] - 575))
            return move(im, (1, 0, 0), (1.14, 0, 0.1), u)
        if n < CUES[3]:
            return move(self.left_screen(n), (1.82, 0, 0), (1.82, 0, 0.062), ease((n - CUES[2]) / 67))
        if n < CUES[4]:
            return move(self.left_screen(n), (1.46, 1, 0), (1.51, 1, 0.67), ease((n - CUES[3]) / 67))
        if n < CUES[5]:
            return move(self.right_screen(n), (1.00, 0, 0.0), (1.012, 0.5, 0.5), ease((n - CUES[4]) / 67))
        im = dim(load(self.plates / "lens" / f"{105 - (n - CUES[5]):03}.jpg"), 0.18)
        d = ImageDraw.Draw(im)
        letters(d, 960, 151, "KAIA DESKTOP", 42, 42, ICE)
        left, right = self.left_screen(n), self.right_screen(n)
        u = ease((n - CUES[5]) / 65)
        w = round(924 - 44 * u)
        h = round(w * 9 / 16)
        for j, source in enumerate([left, right]):
            x = 946 - w if not j else 974
            y = 540 - h // 2
            d.rectangle((x - 2, y - 2, x + w + 1, y + h + 1), outline="#41837d", width=2)
            im.paste(source.resize((w, h), Image.Resampling.LANCZOS), (x, y))
        self.bars(d, n, 738, 942, 3, 7, 48)
        return im

    def caption(self, im, index, t):
        a = ease((t + 0.03) / 0.38) * ease((2.24 - t) / 0.30)
        if a <= 0:
            return im
        name, line = TITLES[index]
        base = Image.composite(self.black, im, shade())
        d = ImageDraw.Draw(base)
        x = 104 + round(52 * (1 - a))
        text = ("PROJECT" if index < 6 else "SCREENSAVER") + f"   /   {index % 6 + 1:02d}"
        d.rectangle((x, 755, x + 58, 759), AMBER)
        d.text((x + 84, 757), text, GREEN, font=font(24), anchor="lm")
        d.text((x - 4, 853), name, ICE, font=font(112, 620), anchor="lm")
        d.text((x, 957), line, "#bce4de", font=font(42, 430), anchor="lm")
        return Image.blend(im, base, a) if a < 1 else base

    def project(self, n, j):
        start = CUES[6 + 3 * j]
        i = n - start
        im = load(self.root / "ui" / PROJECTS[j] / f"{i:03}.jpg")
        if i < 67:
            im = move(im, *DETAILS[j], 0.3 * i / 67 + 0.7 * ease(i / 67))
            return self.caption(im, j, i / FPS)
        # Give each dashboard an unobstructed beat, then follow the next detail.
        focus = [(1, 0), (0.00, 0.24), (1, 0.88), (0.00, 0.63), (0.50, 0.36), (1, 0.01)][j]
        target = ([1.43, 1.18, 1.45, 1.32, 1.5, 1.39][j], *focus)
        return move(im, (1, 0, 0), target, ease((i - 109) / 98))

    def idle(self, n):
        maze = n >= CUES[28]
        folder = self.root / "savers"
        if maze:
            im = load(folder / f"{n}.png").resize(SIZE, Image.Resampling.NEAREST)
        else:
            im = load(folder / f"{n}.jpg")
            u = ease((n - CUES[24]) / (CUES[26] - CUES[24]))
            if u < 1:
                im = move(im, (1, 0, 0), (1.28, 0.34, 0.39), u)
        return self.caption(im, 7 if maze else 6, (n - CUES[28 if maze else 24]) / FPS)

    def frame(self, n):
        if n < 540:
            im = self.intro(n)
            if 362 <= n < 463:
                a = ease((n - 377) / 15) * ease((463 - n) / 9)
                letters(
                    ImageDraw.Draw(im),
                    474,
                    706,
                    "DESKTOP",
                    38,
                    67,
                    tuple(int(v * a) for v in (162, 238, 220)),
                )
            return im
        if n < CUES[6]:
            return self.monitors(n)
        if n < CUES[24]:
            return self.project(n, (bisect_right(CUES, n) - 7) // 3)
        if n < CUES[32]:
            return self.idle(n)
        # Return to the opening iris, then let its light go out with the song.
        t = n - CUES[32]
        im = dim(load(self.plates / "lens" / f"{t:03}.jpg"), 0.39)
        card = Image.new("RGB", SIZE)
        card.paste(self.logo, (548, 378))
        d = ImageDraw.Draw(card)
        letters(d, 960, 661, "DESKTOP", 44, 65, ICE)
        d.text((960, 953), "MASSIVE ATTACK    /    ANGEL", "#aacdc8", font=font(22), anchor="mm")
        im = ImageChops.screen(im, dim(card, ease(t / 15)))
        return dim(im, ease((CUES[-1] - 1 - n) / 32))


def chapters():
    starts = [0, 540, CUES[2], *(CUES[i] for i in range(6, 25, 3)), CUES[28], CUES[32]]
    labels = ["Astra", "Desktop", "Widgets", *(name for name, _ in TITLES), "Kaia Desktop"]
    lines = [";FFMETADATA1"]
    for frame, end, title in zip(starts, [*starts[1:], CUES[-1]], labels, strict=True):
        lines.append(f"[CHAPTER]\nTIMEBASE=1/{FPS}\nSTART={frame}\nEND={end}\ntitle={title}")
    return "\n".join(lines) + "\n"


def export(cut, out):
    cues = cut.root / "chapters.ffmeta"
    cues.write_text(chapters())
    duration = CUES[-1] / FPS
    args = [
        "ffmpeg",
        "-v",
        "error",
        "-n",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1920x1080",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-ss",
        "6.5",
        "-i",
        str(TRACK),
        "-i",
        str(cues),
        "-map_chapters",
        "2",
        "-t",
        str(duration),
        "-map",
        "0:v",
        "-map",
        "1:a",
        "-map_metadata",
        "-1",
        "-af",
        f"volume=-3dB,afade=in:d=1.1,afade=out:st={duration - 3.8}:d=3.8",
        "-c:a",
        "aac",
        "-b:a",
        "256k",
        "-ar",
        "48000",
        "-vf",
        "scale=out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p",
        "-colorspace",
        "bt709",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-c:v",
        "libx264",
        "-threads",
        "7",
        "-preset",
        "fast",
        "-crf",
        "15",
        "-movflags",
        "+faststart",
        "-metadata",
        "title=Kaia Desktop",
        "-metadata",
        "comment=Local cut • Massive Attack — Angel",
        str(out),
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as process:
        for n in range(CUES[-1]):
            if n % 150 == 0:
                print(f"{n / FPS:.0f} s", flush=True)
            process.stdin.write(cut.frame(n).tobytes())
        process.stdin.close()
        if process.wait():
            raise SystemExit(process.returncode)


def sheet(cut, out):
    times = [
        1.9,
        9.8,
        13.6,
        19.6,
        22.4,
        25.1,
        28,
        30,
        32.4,
        35,
        39,
        42,
        45.6,
        48.6,
        52.5,
        56,
        59,
        62,
        66,
        69,
        72.6,
        75,
        76.7,
        79,
        81.5,
        83.8,
        86.4,
        91,
    ]
    im = Image.new("RGB", (4 * 484, 7 * 274))
    for i, t in enumerate(times):
        im.paste(cut.frame(round(t * FPS)).resize((480, 270)), (484 * (i % 4), 274 * (i // 4)))
    im.save(out, quality=95)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--sheet", action="store_true")
    args = parser.parse_args()
    (sheet if args.sheet else export)(Edit(args.work), args.out)
