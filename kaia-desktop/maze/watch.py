#!/usr/bin/env python3
"""kaia-maze --watch: start KAIA // MAZE when the desktop is left alone, and end it
the moment someone comes back.

kaia-idle (kaia-idle.c, built by ./install.sh maze) asks KWin to say when nobody has
touched anything for KAIA_MAZE_IDLE_MIN minutes, and when someone does again. KWin
holds that off on its own while a video plays. Before starting, this also asks:

- whether anything is holding the screen awake through D-Bus (a game, a call, the
  "block sleep" switch in Plasma's battery and brightness applet),
- whether the screen is locked (the maze would only run behind the lock screen),
- whether one of KAIA_MAZE_NOT_DURING's units is running (default kaia-finetune:
  a training run wants the GPU, and mpv's window takes a little of it).

Any key, click or Esc ends the maze (its mpv input.conf), and so does moving the
mouse: KWin reports the desktop back from idle and the maze is stopped. If Plasma
is set to turn the screens off when idle, the maze stops then too, so it doesn't
draw for nobody.

The service is kaia-maze.service; its log is `journalctl --user -u kaia-maze`.
"""
from __future__ import annotations

import configparser
import os
import selectors
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHARE = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "kaia-desktop" / "maze"
IDLE = SHARE / "kaia-idle"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))


def log(msg: str):
    print(f"kaia-maze: {msg}", flush=True)


def minutes() -> float:
    try:
        return max(1.0, float(os.environ.get("KAIA_MAZE_IDLE_MIN", "10")))
    except ValueError:
        return 10.0


def ask(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def locked() -> bool:
    return ask("busctl", "--user", "call", "org.freedesktop.ScreenSaver", "/ScreenSaver",
               "org.freedesktop.ScreenSaver", "GetActive") == "b true"


def held_awake() -> str | None:
    """Why the maze shouldn't start now, or None."""
    # PolicyAgent policies: 1 interrupt session, 4 change screen settings.
    if ask("busctl", "--user", "call", "org.kde.Solid.PowerManagement",
           "/org/kde/Solid/PowerManagement/PolicyAgent", "org.kde.Solid.PowerManagement.PolicyAgent",
           "HasInhibition", "u", "5") == "b true":
        return "something is keeping the screen awake"
    if locked():
        return "the screen is locked"
    for unit in os.environ.get("KAIA_MAZE_NOT_DURING", "kaia-finetune").split():
        if subprocess.run(["systemctl", "--user", "is-active", "-q", unit]).returncode == 0:
            return f"{unit} is running"
    return None


def screen_off_after() -> float | None:
    """Seconds idle after which Plasma turns the screens off (mains power), or None."""
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        cp.read(CONFIG / "powerdevilrc")
    except configparser.Error:
        return None
    sec = "AC][Display"                 # [AC][Display], as configparser splits it
    if cp.has_section(sec) and cp.get(sec, "TurnOffDisplayWhenIdle", fallback="true").lower() == "true":
        try:
            s = float(cp.get(sec, "TurnOffDisplayIdleTimeoutSec", fallback="-1"))
        except ValueError:
            return None
        return s if s > 0 else None
    return None


class Watch:
    def __init__(self):
        self.idle_s = int(minutes() * 60)
        self.saver: subprocess.Popen | None = None
        self.idle_since: float | None = None
        self.ended_alone = False         # the maze ended while still idle: wait for someone first
        self.last_check = 0.0
        self.last_reason = None
        self.helper = None

    def start(self):
        cmd = ["nice", "-n", "10", sys.executable, str(HERE / "maze.py"), "--play"]
        self.saver = subprocess.Popen(cmd, start_new_session=True, stdin=subprocess.DEVNULL)
        log(f"started (pid {self.saver.pid})")

    def stop(self, why: str):
        p, self.saver = self.saver, None
        if p is None or p.poll() is not None:
            return
        try:
            os.killpg(p.pid, signal.SIGTERM)
            p.wait(timeout=2)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
        except ProcessLookupError:
            pass
        log(f"stopped: {why}")

    def quit(self, *_):
        self.stop("the watch is ending")
        if self.helper and self.helper.poll() is None:
            self.helper.terminate()
        sys.exit(0)

    def run(self) -> int:
        if not IDLE.exists():
            log(f"{IDLE} is missing: ./install.sh maze builds it")
            return 1
        signal.signal(signal.SIGTERM, self.quit)
        signal.signal(signal.SIGINT, self.quit)
        self.helper = subprocess.Popen([str(IDLE), str(self.idle_s)], stdout=subprocess.PIPE, text=True)
        sel = selectors.DefaultSelector()
        sel.register(self.helper.stdout, selectors.EVENT_READ)
        log(f"watching: the maze starts after {self.idle_s // 60} idle minutes")
        while True:
            for _ in sel.select(timeout=5):
                line = self.helper.stdout.readline()
                if not line:
                    self.stop("kaia-idle ended")
                    log("kaia-idle ended: the compositor went away")
                    return 1
                if line.strip() == "idle":
                    self.idle_since = time.monotonic() - self.idle_s
                    self.ended_alone = False
                    self.last_check = 0.0
                elif line.strip() == "resumed":
                    self.idle_since = None
                    self.last_reason = None
                    self.stop("someone came back")
            now = time.monotonic()
            if self.saver is not None:
                if self.saver.poll() is not None:
                    log(f"ended by itself (exit {self.saver.returncode})")
                    self.saver = None
                    self.ended_alone = True
                elif locked():
                    self.stop("the screen was locked")
                    self.ended_alone = True
                else:
                    off = screen_off_after()
                    if off and self.idle_since is not None and now - self.idle_since >= off + 2:
                        self.stop("the screens are off")
                        self.ended_alone = True
            elif self.idle_since is not None and not self.ended_alone and now - self.last_check >= 5:
                self.last_check = now
                why = held_awake()
                if why:
                    if why != self.last_reason:
                        log(f"idle, but not starting: {why}")
                    self.last_reason = why
                else:
                    self.last_reason = None
                    self.start()


if __name__ == "__main__":
    sys.exit(Watch().run())
