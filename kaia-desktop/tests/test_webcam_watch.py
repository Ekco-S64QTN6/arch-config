"""bin/kaia-webcam-watch against a made-up OBS. No camera, OBS or network needed.

    ~/github/Kaiacord/venv/bin/python3 -m unittest tests/test_webcam_watch.py"""
import json, os, tempfile, unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
loader = SourceFileLoader("webcam_watch", str(HERE.parent / "bin/kaia-webcam-watch"))
W = module_from_spec(spec_from_loader("webcam_watch", loader))
loader.exec_module(W)

CAM = "Video Capture Device (V4L2)"
TIMEOUT = "18:58:23.679: v4l2-input: /dev/video0: select timed out\n18:58:23.679: v4l2-input: /dev/video0: failed to log status\n"
START = "18:59:02.484: v4l2-input: Start capture from /dev/video0\n"


class FakeOBS:
    """Holds the inputs and writes the log OBS would write as time passes."""

    def __init__(self, log):
        self.inputs = {CAM: {"device_id": "/dev/video0", "input": 0, "pixelformat": 1196444237}}
        self.log, self.now, self.up = log, 100.0, True
        self.stuck, self.needs, self.closed_at, self.history, self.shots = False, 1.0, None, [], 0

    def write(self, text):
        with open(self.log, "a") as f:
            f.write(text)

    def sleep(self, s):
        self.now += s
        if self.up and self.stuck and self.inputs[CAM]["device_id"] == "/dev/video0":
            self.write(TIMEOUT * max(1, round(s * 6)))

    async def main(self, reqs):
        if not self.up:
            raise ConnectionRefusedError
        return [{"type": t, "ok": True, "comment": None, "data": self.answer(t, d)} for t, d in reqs]

    def answer(self, what, d):
        if what == "GetInputList":
            return {"inputs": [{"inputName": n} for n in self.inputs]}
        if what == "GetInputSettings":
            return {"inputSettings": dict(self.inputs[d["inputName"]])}
        if what == "GetSourceScreenshot":
            self.shots += not self.stuck
            return {"imageData": str(self.shots)}
        assert what == "SetInputSettings" and d["overlay"] is True
        device = d["inputSettings"]["device_id"]
        self.inputs[d["inputName"]].update(d["inputSettings"])
        self.history.append((device, self.now))
        if device == "/dev/null":
            self.closed_at = self.now
        else:
            self.write(START)
            if self.closed_at is not None and self.now - self.closed_at >= self.needs:
                self.stuck = False


class WebcamWatch(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "a.txt").write_text(TIMEOUT * 50)        # an old freeze, long over
        self.obs = FakeOBS(self.dir / "a.txt")
        self.said = []
        for target, new in ((W.obs, {"main": self.obs.main}), (W, {"PENDING": self.dir / "pending.json",
                            "say": self.said.append}), (W.time, {"sleep": self.obs.sleep}),
                            (W.subprocess, {"run": lambda a, **k: self.said.append(a)})):
            p = mock.patch.multiple(target, **new); p.start(); self.addCleanup(p.stop)
        self.watch = W.Watch(W.Log(self.dir), clock=lambda: self.obs.now)

    def run_for(self, seconds):
        end = self.obs.now + seconds
        while self.obs.now < end:
            self.watch.step()
            self.obs.sleep(W.STEP_S)

    def test_a_working_camera_is_left_alone(self):
        self.obs.write(START + TIMEOUT * 2)                  # what a healthy start logs
        self.run_for(60)
        self.assertEqual(self.obs.history, [])

    def test_timeouts_now_and_then_are_not_a_freeze(self):
        for _ in range(20):
            self.obs.write(TIMEOUT)
            self.run_for(3)
        self.assertEqual(self.obs.history, [])

    def test_a_frozen_camera_is_reopened_with_its_own_settings(self):
        before, at = dict(self.obs.inputs[CAM]), self.obs.now
        self.obs.stuck = True
        self.run_for(30)
        self.assertEqual([d for d, _ in self.obs.history], ["/dev/null", "/dev/video0"])
        self.assertLess(self.obs.history[-1][1] - at, 5)
        self.assertEqual(self.obs.inputs[CAM], before)
        self.assertFalse(W.PENDING.exists())
        self.assertIn("the picture is moving again", self.said[-1])

    def test_a_stubborn_camera_gets_longer_each_time(self):
        self.obs.stuck, self.obs.needs = True, 8
        self.run_for(60)
        gone = [b - a for (_, a), (_, b) in zip(self.obs.history[::2], self.obs.history[1::2])]
        self.assertEqual(gone, [1, 4, 8])
        self.assertFalse(self.obs.stuck)

    def test_a_dead_camera_is_reported_once_and_tried_seldom(self):
        self.obs.stuck, self.obs.needs = True, 1e9
        self.run_for(600)
        self.assertEqual(sum(isinstance(s, list) for s in self.said), 1)
        self.assertLess(len(self.obs.history) / 2, 14)
        self.assertEqual(self.obs.inputs[CAM]["device_id"], "/dev/video0")

    def test_obs_closing_half_way_leaves_the_camera_to_be_given_back(self):
        real = self.obs.sleep
        def quit_obs(s): real(s); self.obs.up = False
        with mock.patch.object(W.time, "sleep", quit_obs):
            self.assertFalse(W.reopen("/dev/video0", 1))
        self.assertEqual(self.obs.inputs[CAM]["device_id"], "/dev/null")
        self.assertFalse(W.restore())
        self.obs.up = True
        self.assertTrue(W.restore())
        self.assertEqual(self.obs.inputs[CAM]["device_id"], "/dev/video0")

    def test_being_stopped_half_way_gives_the_camera_back(self):
        with mock.patch.object(W.time, "sleep", side_effect=SystemExit), self.assertRaises(SystemExit):
            W.reopen("/dev/video0", 1)
        self.assertEqual(self.obs.inputs[CAM]["device_id"], "/dev/video0")

    def test_a_camera_the_owner_repointed_is_not_overridden(self):
        W.PENDING.write_text(json.dumps([CAM, "/dev/video0"]))
        self.obs.inputs[CAM]["device_id"] = "/dev/video4"
        self.assertTrue(W.restore())
        self.assertEqual(self.obs.inputs[CAM]["device_id"], "/dev/video4")

    def test_a_new_obs_session_is_followed(self):
        self.run_for(2)
        self.obs.log = self.dir / "b.txt"
        self.obs.write(START); os.utime(self.dir / "a.txt", (1, 1))
        self.obs.stuck = True
        self.run_for(10)
        self.assertFalse(self.obs.stuck)


if __name__ == "__main__":
    unittest.main()
