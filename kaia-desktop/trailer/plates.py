"""Reframe the dual-monitor movie at full height. Keep both subjects on the title shot."""

import subprocess
import sys
from pathlib import Path

from desktop import desktop
from scenes import RICE


def plates(out):
    core = out / "core"
    intro = out / "intro"
    lens = out / "lens"
    for folder in (core, intro, lens):
        folder.mkdir(exist_ok=True, parents=True)
    desktop(out)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(RICE / "Kaia.mp4"),
            "-vf",
            "scale=488:328:flags=lanczos",
            "-start_number",
            "0",
            "-q:v",
            "2",
            str(core / "%03d.jpg"),
        ],
        check=True,
    )
    movie = RICE / "astra/.local/share/kaia-desktop/intro/kaia-intro.mkv"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-ss",
            "7.6",
            "-i",
            str(movie),
            "-an",
            "-vf",
            "crop=1920:1080:1920:0",
            "-frames:v",
            "134",
            "-q:v",
            "1",
            "-start_number",
            "0",
            str(lens / "%03d.jpg"),
        ],
        check=True,
    )
    # Both panels stay at 1:1. From 12.06 to 15.42 take the central 960 pixels
    # of each, transitioning on the two existing dips in exposure.
    filt = (
        "[0:v]split=3[base][a][b];[base]crop=1920:1080:0:0[l];"
        "[a]crop=960:1080:480:0[logo];[b]crop=960:1080:2400:0[face];"
        "[logo][face]hstack[both];[l][both]overlay=enable='between(n,362,462)'"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(movie),
            "-filter_complex",
            filt,
            "-an",
            "-q:v",
            "1",
            "-start_number",
            "0",
            str(intro / "%03d.jpg"),
        ],
        check=True,
    )


if __name__ == "__main__":
    plates(Path(sys.argv[1]) / "plates")
