#!/usr/bin/env python3
"""kaia-cava: cava's bars along the bottom of the main monitor, over every
window, in Kaia's colours. The window takes no clicks and no focus: the
compositor gives it an empty input region, so whatever is under it works.

KWin places it (a window rule matching the app id ``kaia-cava`` keeps it
above, on every desktop, at the bottom of the main monitor); install.sh
writes that rule. Settings are in ~/.local/share/kaia-desktop/overlay.conf.

It also sends the bars, as they are drawn, to anyone on 127.0.0.1:47434 over
a WebSocket: the KAIA wallpaper draws them behind the desktop's widgets. The
KWin script kaia-cava-mode keeps this window minimised unless a window fills
its monitor (a game, a video), so the bars are under the widgets on the
desktop and over the game when one is up.
"""
from __future__ import annotations

import base64
import configparser
import hashlib
import json
import math
import os
import signal
import struct
import sys
import time
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QLinearGradient, QPainter
from PySide6.QtNetwork import QHostAddress, QTcpServer, QTcpSocket
from PySide6.QtWidgets import QApplication, QWidget

APP_ID = "kaia-cava"
HERE = Path(__file__).resolve().parent
SHARE = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "kaia-desktop"

DEFAULTS = {
    "height": "150",        # px; the KWin rule gives the window this height
    "gap": "3",             # px between bars
    "opacity": "0.50",      # of the brightest part of a bar
    "peaks": "yes",         # a falling cap on each bar
    "mirror": "no",         # bars from the centre outwards
    "idle_after": "1.5",    # s of silence before it stops drawing
    "output": "",           # the monitor it runs along (kscreen-doctor -o); empty: KDE's primary
    "feed_port": "47434",   # the bars, to the KAIA wallpaper (127.0.0.1 only); 0: off
}

GREEN = QColor("#3dff8a")
CYAN = QColor("#00f0ff")
PINK = QColor("#ff2fd1")


def load_settings() -> dict:
    cp = configparser.ConfigParser()
    cp.read_dict({"overlay": DEFAULTS})
    cp.read(SHARE / "overlay.conf")
    o = cp["overlay"]
    return {
        "height": o.getint("height"),
        "gap": o.getint("gap"),
        "opacity": max(0.05, min(1.0, o.getfloat("opacity"))),
        "peaks": o.getboolean("peaks"),
        "mirror": o.getboolean("mirror"),
        "idle_after": o.getfloat("idle_after"),
        "output": o.get("output", "").strip(),
        "feed_port": o.getint("feed_port"),
    }


def cava_bars(conf: Path) -> int:
    cp = configparser.ConfigParser(inline_comment_prefixes=(";", "#"))
    cp.read(conf)
    return cp.getint("general", "bars", fallback=96)


WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def ws_frame(payload: bytes, opcode: int) -> bytes:
    """One unmasked WebSocket frame, server to client."""
    n = len(payload)
    if n < 126:
        head = bytes([0x80 | opcode, n])
    elif n < 65536:
        head = bytes([0x80 | opcode, 126]) + struct.pack(">H", n)
    else:
        head = bytes([0x80 | opcode, 127]) + struct.pack(">Q", n)
    return head + payload


class Feed(QObject):
    """The bars, to WebSocket clients on 127.0.0.1 (the KAIA wallpaper).

    On connecting a client gets the settings as JSON text, then a binary
    message per frame: a byte per bar (its height, 0-255), then a byte per
    peak. Silence is sent once, as zeros, and then nothing until there is
    sound again. What a client sends is read and dropped; a close frame
    closes it."""

    def __init__(self, port: int, hello: dict, parent=None):
        super().__init__(parent)
        self.hello = json.dumps(hello).encode()
        self.clients: dict[QTcpSocket, bytes | None] = {}     # None: handshake done
        self.sent_silence = False
        self.server = QTcpServer(self)
        self.server.newConnection.connect(self._accept)
        if port and not self.server.listen(QHostAddress.LocalHost, port):
            print(f"kaia-cava: feed port {port}: {self.server.errorString()}", file=sys.stderr)

    def _accept(self) -> None:
        while self.server.hasPendingConnections():
            sock = self.server.nextPendingConnection()
            self.clients[sock] = b""
            sock.readyRead.connect(lambda s=sock: self._read(s))
            sock.disconnected.connect(lambda s=sock: self._drop(s))

    def _drop(self, sock: QTcpSocket) -> None:
        if self.clients.pop(sock, 0) != 0:
            sock.deleteLater()

    def _read(self, sock: QTcpSocket) -> None:
        data = bytes(sock.readAll())
        pending = self.clients.get(sock, 0)
        if pending is None:                      # open: only a close matters
            if data and data[0] & 0x0F == 0x8:
                sock.write(ws_frame(b"", 0x8))
                sock.disconnectFromHost()
            return
        if pending == 0:
            return
        pending += data
        if b"\r\n\r\n" not in pending:
            self.clients[sock] = pending[-8192:]
            return
        key = ""
        for line in pending.decode("latin-1").split("\r\n"):
            if line.lower().startswith("sec-websocket-key:"):
                key = line.split(":", 1)[1].strip()
        if not key:
            sock.disconnectFromHost()
            return
        accept = base64.b64encode(hashlib.sha1((key + WS_GUID).encode()).digest()).decode()
        sock.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                    f"Sec-WebSocket-Accept: {accept}\r\n\r\n").encode())
        sock.write(ws_frame(self.hello, 0x1))
        self.clients[sock] = None
        self.sent_silence = False                # a newcomer gets the current frame

    def send(self, values: list, peaks: list, silent: bool) -> None:
        open_ = [s for s, p in self.clients.items() if p is None]
        if not open_:
            return
        if silent:
            if self.sent_silence:
                return
            self.sent_silence = True
            payload = bytes(len(values) * 2)
        else:
            self.sent_silence = False
            payload = bytes(min(255, int(v * 255 + 0.5)) for v in values) \
                + bytes(min(255, int(p * 255 + 0.5)) for p in peaks)
        frame = ws_frame(payload, 0x2)
        for sock in open_:
            if sock.bytesToWrite() < 65536:      # a client that has stopped reading misses frames
                sock.write(frame)


class Bars(QWidget):
    def __init__(self, settings: dict, conf: Path, demo: bool = False):
        super().__init__()
        self.s = settings
        self.conf = conf
        self.n = cava_bars(conf)
        self.frame = self.n * 2                       # 16-bit little-endian per bar
        self.values = [0.0] * self.n
        self.peaks = [0.0] * self.n
        self.buf = b""
        self.last_sound = 0.0
        self.drawn_silence = False
        self.backoff = 1.0

        self.setWindowTitle("kaia-cava")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                            | Qt.WindowDoesNotAcceptFocus | Qt.WindowTransparentForInput)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        named = [s for s in QGuiApplication.screens() if s.name() == self.s["output"]]
        screen = (named[0] if named else QGuiApplication.primaryScreen()).geometry()
        self.resize(screen.width(), self.s["height"])

        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ForwardedErrorChannel)
        self.proc.readyReadStandardOutput.connect(self.read)
        self.proc.finished.connect(self.cava_ended)
        if demo:
            # Made-up music, to see the bars without playing any.
            self.demo_t = 0.0
            self.demo_timer = QTimer(self, interval=16, timerType=Qt.PreciseTimer)
            self.demo_timer.timeout.connect(self.demo_frame)
            self.demo_timer.start()
        else:
            self.start_cava()

        self.feed = Feed(self.s["feed_port"], {
            "bars": self.n, "height": self.s["height"], "gap": self.s["gap"],
            "opacity": self.s["opacity"], "peaks": self.s["peaks"], "mirror": self.s["mirror"],
        }, self)

        self.peak_timer = QTimer(self, interval=16, timerType=Qt.PreciseTimer)
        self.peak_timer.timeout.connect(self.fall)
        self.peak_timer.start()

    # ── cava ────────────────────────────────────────────────────────
    def start_cava(self) -> None:
        self.buf = b""
        self.proc.start("cava", ["-p", str(self.conf)])

    def cava_ended(self, *_):
        # PipeWire restarted, or cava fell over: try again, more slowly each time.
        QTimer.singleShot(int(self.backoff * 1000), self.start_cava)
        self.backoff = min(30.0, self.backoff * 2)

    def read(self) -> None:
        self.backoff = 1.0
        self._take(bytes(self.proc.readAllStandardOutput()))

    def show_frame(self, last: bytes) -> None:
        vals = struct.unpack(f"<{self.n}H", last)
        self.values = [v / 65535.0 for v in vals]
        if any(v > 0.004 for v in self.values):
            self.last_sound = time.monotonic()
            self.drawn_silence = False
        for i, v in enumerate(self.values):
            if v > self.peaks[i]:
                self.peaks[i] = v
        self.feed.send(self.values, self.peaks, time.monotonic() - self.last_sound > self.s["idle_after"])
        if self.drawn_silence:
            return                      # nothing on screen and nothing to draw
        self.update()

    def demo_frame(self) -> None:
        self.demo_t += 0.016
        t = self.demo_t
        vals = []
        for i in range(self.n):
            f = i / self.n
            beat = 0.55 + 0.45 * abs(math.sin(t * 3.1))
            v = (0.75 * math.exp(-f * 2.2) * beat
                 + 0.25 * (0.5 + 0.5 * math.sin(f * 23 + t * 4.0)) * (0.5 + 0.5 * math.sin(t * 1.3 + f * 5))
                 + 0.08 * (0.5 + 0.5 * math.sin(f * 71 - t * 9)))
            vals.append(max(0, min(65535, int(v * 65535))))
        self.buf = struct.pack(f"<{self.n}H", *vals)
        self.proc_bytes = self.buf
        self.buf = b""
        self._take(self.proc_bytes)

    def _take(self, data: bytes) -> None:
        self.buf += data
        whole = len(self.buf) // self.frame
        if not whole:
            return
        last = self.buf[(whole - 1) * self.frame: whole * self.frame]
        self.buf = self.buf[whole * self.frame:]
        self.show_frame(last)

    def fall(self) -> None:
        moved = False
        for i, p in enumerate(self.peaks):
            if p > 0:
                self.peaks[i] = max(0.0, p - 0.008)
                moved = True
        if moved and self.s["peaks"] and not self.drawn_silence:
            self.update()

    # ── drawing ─────────────────────────────────────────────────────
    def paintEvent(self, _):
        silent = time.monotonic() - self.last_sound > self.s["idle_after"]
        if silent and self.drawn_silence:
            return
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.transparent)
        p.setCompositionMode(QPainter.CompositionMode_SourceOver)
        if silent:
            self.drawn_silence = True
            p.end()
            return
        p.setRenderHint(QPainter.Antialiasing)

        w, h = self.width(), self.height()
        n = self.n
        gap = self.s["gap"]
        bw = max(1.0, (w - gap * (n - 1)) / n)
        a = self.s["opacity"]

        order = list(range(n))
        if self.s["mirror"]:
            half = n // 2
            order = list(range(half - 1, -1, -1)) + list(range(half))
            order = order + [n - 1] * (n - len(order))

        for slot, i in enumerate(order):
            v = self.values[i]
            x = slot * (bw + gap)
            # Hue walks from green at the edges to cyan in the middle.
            t = 1 - abs(slot / max(1, n - 1) * 2 - 1)
            base = QColor.fromRgbF(GREEN.redF() + (CYAN.redF() - GREEN.redF()) * t,
                                   GREEN.greenF() + (CYAN.greenF() - GREEN.greenF()) * t,
                                   GREEN.blueF() + (CYAN.blueF() - GREEN.blueF()) * t)
            bh = v * (h - 6)
            if bh >= 1:
                g = QLinearGradient(0, h, 0, h - bh)
                c0 = QColor(base); c0.setAlphaF(a)
                c1 = QColor(base); c1.setAlphaF(a * 0.55)
                c2 = QColor(PINK); c2.setAlphaF(a * 0.25)
                g.setColorAt(0.0, c0)
                g.setColorAt(0.7, c1)
                g.setColorAt(1.0, c2)
                # a soft halo, then the bar
                halo = QColor(base); halo.setAlphaF(a * 0.12)
                p.fillRect(QRectF(x - 1.5, h - bh - 2, bw + 3, bh + 2), halo)
                p.fillRect(QRectF(x, h - bh, bw, bh), g)
            if self.s["peaks"]:
                pk = self.peaks[i] * (h - 6)
                if pk >= 2:
                    cap = QColor(PINK); cap.setAlphaF(min(1.0, a + 0.2))
                    p.fillRect(QRectF(x, h - pk - 3, bw, 2), cap)
        p.end()


def main() -> int:
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    signal.signal(signal.SIGTERM, signal.SIG_DFL)
    QGuiApplication.setDesktopFileName(APP_ID)        # Wayland app id, for the KWin rule
    app = QApplication(sys.argv)
    app.setApplicationName(APP_ID)
    conf = SHARE / "cava.conf"
    if not conf.exists():
        conf = HERE / "cava.conf"
    w = Bars(load_settings(), conf, demo="--demo" in sys.argv)
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
