"""Shots from the screensavers and music cues, in frames of the final cut."""

import subprocess
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
RICE = Path.home() / ".local/share/kaia-desktop/rice"
TRACK = Path.home() / "Music/Downtempo & Trip-Hop/Massive Attack - Angel.mp3"
FPS = 30
# Strongest repeating snare in the local recording, relative to 00:06.500.
BAR = 2.23575
CUES = [round(FPS * (17.627 + BAR * i)) for i in range(35)]
PROJECTS = ["kaia", "cord", "gotchi", "rx", "booth", "strudel"]


def module(name, path):
    spec = spec_from_file_location(name, path)
    mod = module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def song():
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-ss",
        "6.5",
        "-i",
        str(TRACK),
        "-t",
        "94",
        "-ar",
        "48000",
        "-ac",
        "2",
        "-f",
        "f32le",
        "-",
    ]
    return np.frombuffer(subprocess.check_output(cmd), "<f4").reshape(-1, 2).T


def aquarium(out):
    tank = module("tank_shots", HERE.parents[2] / "KaiaAquarium/tools/trailer.py")
    tank.W, tank.H, tank.FPS = 1920, 1080, FPS
    lev = tank.levels(song())
    for first, last, shot in [
        (24, 26, tank.shot(1, 3, betta="rose", seed=13, phase=0.39)),
        (26, 27, tank.shot(1, 2, guest="discus", solo=True, seed=3, lead=9.2, cam="visitor")),
        (
            27,
            28,
            tank.shot(
                1,
                2,
                eggs=("jellies",),
                lead=13,
                phase=0.95,
                seed=3,
                solo=True,
                cam=tank.drift((101, 32, 1.8), (101, 24, 1.8)),
            ),
        ),
    ]:
        take = tank.Take(shot, lev[CUES[first] - 2 * FPS :])
        for i in range(CUES[last] - CUES[first]):
            im = Image.fromarray(take.frame(i))
            im.save(out / f"{CUES[first] + i}.jpg", quality=98, subsampling=0)
        print("Tank", first, flush=True)


def maze(out):
    m = module("maze_shots", HERE.parent / "maze/trailer.py")
    for first, last, seed, t in [(28, 29, 8, 62.3), (29, 30, 7, 268.6), (30, 32, 2, 19.0)]:
        s = m.M.Saver(seed, FPS)
        m.advance(s, t)
        for i in range(CUES[last] - CUES[first]):
            s.update(t + i / FPS)
            im = Image.fromarray(m.to565(s.frame()[:, : m.VW]))
            im.save(out / f"{CUES[first] + i}.png", compress_level=1)
        print("Maze", first, flush=True)


if __name__ == "__main__":
    directory = Path(sys.argv[1]) / "savers"
    directory.mkdir(exist_ok=True, parents=True)
    maze(directory)
    aquarium(directory)
