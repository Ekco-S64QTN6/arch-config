"""Film six front ends with isolated demo data. No servers, devices or accounts."""

import argparse
import base64
import random
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
REPOS = HERE.parents[2]
PAGES = {
    "kaia": "Kaia/core/web/static/index.html",
    "cord": "Kaiacord/assets/admin/index.html",
    "gotchi": "Kaiagotchi/kaiagotchi/ui/web/static/index.html",
    "rx": "KaiaRX/assets/rx/index.html",
    "booth": "KaiaBooth/assets/dj/index.html",
    "strudel": "KaiaStrudel/assets/strudel/player.html",
}


def strudel(page):
    sys.path.insert(0, str(REPOS / "KaiaStrudel"))
    from utils.audio.strudel_patterns import GENRES
    from utils.audio.tracks import TrackPerformance

    music = TrackPerformance(GENRES["synthwave"]["track"], rng=random.Random(30), anchor=-36)
    # Substitute local synth voices for soundfonts that normally load remotely.
    code = re.sub(r"gm_[a-z_0-9:]+", "triangle", music.code())
    page.wait_for_function("window.__kaia?.ready", timeout=10000)
    page.evaluate(
        """([pending, nextTrack]) => {
        Object.assign(window.__kaia, {pending, nextTrack, staged:true});
        document.querySelector('#apply').click();
    }""",
        [code, music.dashboard()],
    )
    page.wait_for_function("window.__kaia.plays || window.__kaia.error", timeout=10000)
    error = page.evaluate("window.__kaia.error")
    if error:
        raise RuntimeError(error)


def film(browser, name, out, frames):
    source = REPOS / PAGES[name]
    root = source.parent

    # Serve only the local static assets. All other requests stay inside the page.
    def serve(route):
        path = urlsplit(route.request.url).path
        if path == "/css2":
            return route.fulfill(content_type="text/css", body="/* Local fonts */")
        folder = root
        if path.startswith("/kaia/"):
            path = path[5:]
            folder = root.parent / "kaia-avatar"
        path = path.removeprefix("/static/").lstrip("/")
        file = (folder / (path or source.name)).resolve()
        if file.is_relative_to(folder) and file.is_file():
            route.fulfill(path=file)
        else:
            print("Missing", path[:100])
            route.fulfill(status=404, body="")

    scale = 1.25 if name in ("strudel", "cord") else 1
    page = browser.new_page(
        viewport={"width": int(1920 / scale), "height": int(1080 / scale)},
        device_scale_factor=scale,
        service_workers="block",
    )
    page.route("**/*", serve)
    page.on("pageerror", lambda e: print(name, str(e)[:140]))
    reports = set()

    def log(m):
        if m.type == "error" and m.text not in reports and len(reports) < 5:
            reports.add(m.text)
            print(name, m.text[:160])

    page.on("console", log)
    page.add_init_script(f"window.project='{name}';\n" + (HERE / "demo.js").read_text())
    if name != "strudel":
        page.clock.install(time=1798439768)
    page.goto("https://studio.invalid/", wait_until="load")
    if name == "strudel":
        strudel(page)
    page.wait_for_timeout(1200)
    if name != "strudel":
        page.clock.pause_at(1798439772)
    page.evaluate("window.prepare()")
    page.wait_for_timeout(800)
    cdp = page.context.new_cdp_session(page)
    folder = out / name
    folder.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    for index in range(frames):
        page.evaluate("(i)=>window.advance(i/30)", index)
        if name != "strudel":
            page.clock.run_for(34 if index % 3 == 0 else 33)
        else:
            time.sleep(max(0, start + index / 30 - time.monotonic()))
        data = cdp.send(
            "Page.captureScreenshot",
            {
                "format": "jpeg",
                "quality": 96,
                "clip": {"x": 0, "y": 0, "width": 1920 / scale, "height": 1080 / scale, "scale": scale},
            },
        )
        (folder / f"{index:03}.jpg").write_bytes(base64.b64decode(data["data"]))
    print(name, frames, flush=True)
    page.context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("projects", nargs="*")
    parser.add_argument("--frames", type=int, default=203)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            args=["--enable-unsafe-swiftshader", "--mute-audio", "--autoplay-policy=no-user-gesture-required"]
        )
        for project in args.projects or PAGES:
            film(browser, project, args.out, args.frames)
        browser.close()
