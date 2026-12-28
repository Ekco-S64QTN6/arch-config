"""Film the Plasma views in a temporary QML tree with offline readings."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image
from scenes import HERE, RICE

ROOT = HERE.parent
WALL = RICE / "astra/Pictures/KAIA Wallpapers"
G = 1024**3
READINGS = {
    "cpu": 32,
    "cpuFreq": 4370,
    "cpuTemp": 58,
    "cpuN": 12,
    "core": "12+(index*41)%80",
    "ram": 53,
    "ramUsed": 17 * G,
    "ramTot": 32 * G,
    "swap": 5,
    "swapUsed": 780000000,
    "gpu": 44,
    "gpuTemp": 61,
    "gpuPow": 128,
    "gpuName": '"12 GB"',
    "vram": 76,
    "vramUsed": 9.1 * G,
    "vramTot": 12 * G,
    "disk": 67,
    "diskR": 2600000,
    "diskW": 95000,
    "down": 4800000,
    "up": 220000,
    "load1": 3.15,
    "load5": 2.2,
    "load15": 1.7,
    "uptime": 147600,
}
PROCS = [
    "kaiacord",
    "ollama",
    "plasmashell",
    "kaia-ops",
    "kwin_wayland",
    "kitty",
    "pipewire",
    "irssi",
    "kaia-cava",
    "mpv",
    "wireplumber",
    "kaia-gate",
    "kded6",
    "Xwayland",
    "ksystemstats",
    "kaia-irc",
    "dolphin",
    "krunner",
    "kaccess",
    "baloo_file",
    "powerdevil",
    "dbus-broker",
    "systemd",
]
DATA = {
    "pis": {
        "nodes": [
            {"name": name, "state": "up", "cpu": 16 + 4 * i, "temp": 46 + i, "mem": 34 + 7 * i}
            for i, name in enumerate(["Gatekeeper", "Weaver", "Echo", "Dreamer"])
        ]
    },
    "svc": "active",
    "wx": {"temp_c": 9, "sky": "Rain", "wind_kmh": 12},
    "info": {
        "units": [
            {"label": name, "state": "active"}
            for name in ["KAIA", "OPS", "OLLAMA", "POLICY GATE", "CAVA", "IRC"]
        ],
        "controls": {"states": {"active": 16, "off": 3}, "failed": []},
        "failed": [],
    },
    "top": {
        "tasks": 208,
        "cores": 12,
        "procs": [
            {
                "name": name,
                "pid": 211 + 17 * i,
                "cpu": round(78 / (1 + i * 0.5) ** 1.7, 1),
                "rss": int(1710000000 / (1 + i)),
            }
            for i, name in enumerate(PROCS)
        ],
    },
}
LOG = [
    "Connected to local services",
    "Kaia is ready to respond",
    "Loading audio library",
    "Library indexed",
    "Artwork saved   ·   Night shift",
    "Knowledge refresh complete",
    "Mixer ready",
    "Listening for requests",
    "Queue updated",
    "Audio output connected",
    "Kaia is listening",
    "Now playing   ·   Angel",
    "Spectrum online",
    "Beat grid locked",
    "Deck two ready",
    "Local clock synchronised",
    "Playback started",
]


def preview(folder):
    shutil.copy(ROOT / "plasmoids/org.kaia.media/contents/ui/SeekBar.qml", folder)
    for source in (ROOT / "common").iterdir():
        shutil.copy(source, folder)
    spark = folder / "Spark.qml"
    s = (
        spark.read_text()
        .replace(
            "property var history: []",
            """function trace(v) {
        return Array.from({length:90}, (_,i)=>Math.max(0,v*(1+0.23*Math.sin(i/5+v)+0.32*Math.sin(0.17*v+i*i))))
    }
    property var history: trace(value)""",
        )
        .replace("property var history2: []", "property var history2: trace(value2)")
    )
    spark.write_text(s)
    for view in (ROOT / "plasmoids").glob("*/contents/ui/*View.qml"):
        if view.name == "CoreView.qml":
            continue
        s = re.sub(
            r"Sensors.Sensor \{ id: (\w+);.*",
            lambda m: f"QtObject {{ id: {m[1]}; property var value: {READINGS[m[1]]} }}",
            view.read_text(),
        )
        s = re.sub(
            r"Exec \{ id: (\w+);.*",
            lambda m: (
                f"QtObject {{ id: {m[1]}; property int interval: 10000; property var value: ({json.dumps(DATA[m[1]])}) }}"
            ),
            s,
        )
        if view.name == "ChatterView.qml":
            s = (
                s[: s.index("    function poll()")]
                + f"""
    function poll() {{
        if (lines.count) return
        chat.opsUp = true
        const log = {json.dumps(LOG)}
        log.forEach((text,i)=>lines.append({{seq:i,ts:1798439400+i*22,level:["INFO","SUCCESS","ACTION"][i%3],text:text}}))
    }}
"""
                + s[s.index("    function reset()") :]
            )
        s = s.replace("active: scope.visible && !retry.running", "active: false")
        s = s.replace("socket.status === WebSocket.Open", "true")
        s = s.replace("mpris.currentPlayer", "null")
        s = s.replace("new Date()", "new Date(1798439772000)")
        (folder / view.name).write_text(s)
    scene = """
import QtQuick
Window {
    id: win
    width:3840; height:1080
    color:"black"; visible:true
    Image { source:"left.png" }
    TelemetryView { x:1344; y:16; width:560; height:416 }
    MediaView { x:1344; y:448; width:560; height:192 }
    ChatterView { x:1344; y:656; width:560; height:368 }
    Item {
        x:1920
        Image { source:"right.png" }
        IrcView { x:16; y:16; width:1312; height:1040 }
        ClockView { x:1344; y:16; width:560; height:192 }
        SystemsView { x:1344; y:224; width:560; height:240 }
        ProcsView { x:1344; y:480; width:560; height:576 }
    }
    Timer {
        interval:1600; running:true
        onTriggered:win.contentItem.grabToImage(r=>{r.saveToFile("view.png"); Qt.quit()})
    }
}
"""
    (folder / "view.qml").write_text(scene)
    for name, src in [("left", "sigil-left"), ("right", "iris-right")]:
        (folder / (name + ".png")).symlink_to(WALL / (src + ".png"))
    subprocess.run(
        ["qml6", "view.qml"],
        cwd=folder,
        check=True,
        timeout=15,
        env=dict(
            os.environ,
            QT_QPA_PLATFORM="offscreen",
            QT_QUICK_BACKEND="software",
            QT_SCALE_FACTOR="1",
            QT_FORCE_STDERR_LOGGING="1",
            DBUS_SESSION_BUS_ADDRESS="disabled:",
        ),
    )
    return Image.open(folder / "view.png").convert("RGB")


def desktop(out):
    with tempfile.TemporaryDirectory() as tmp:
        scene = preview(Path(tmp))
    # Core, its sample artwork and the animated portrait were rendered with Astra.
    scene.paste(Image.open(RICE / "desktop-sample.png").crop((16, 16, 528, 1024)), (16, 16))
    scene.crop((0, 0, 1920, 1080)).save(out / "left.png")
    scene.crop((1920, 0, 3840, 1080)).save(out / "right.png")


if __name__ == "__main__":
    desktop(Path(sys.argv[1]))
