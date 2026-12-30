"""maze/watch.py: which screensaver runs, and what happens when one won't. No desktop needed.

    python3 -m unittest tests/test_saver_watch.py"""
import os, sys, unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "maze"))
import watch as W

HERE = Path(__file__).resolve()


class WhichOne(unittest.TestCase):
    def pick(self, want, last, there=True, athome=True, gibson=True):
        env = {} if want is None else {"KAIA_SAVER": want}
        with mock.patch.dict(os.environ, env), mock.patch.object(W, "AQUARIUM", HERE if there else HERE / "nowhere"), \
                mock.patch.object(W, "ATHOME", HERE if athome else HERE / "nowhere"), \
                mock.patch.object(W, "GIBSON", HERE if gibson else HERE / "nowhere"):
            if want is None:
                os.environ.pop("KAIA_SAVER", None)
            return W.next_saver(last)

    def test_it_is_the_aquarium(self):
        self.assertEqual([self.pick(None, l) for l in (None, "aquarium", "maze")], ["aquarium"] * 3)

    def test_they_can_take_turns(self):
        self.assertEqual([self.pick("turns", l) for l in (None, "aquarium", "athome", "gibson", "maze")],
                         ["aquarium", "athome", "gibson", "maze", "aquarium"])
        self.assertEqual([self.pick("turns", l, athome=False) for l in (None, "aquarium", "athome", "maze")],
                         ["aquarium", "gibson", "aquarium", "aquarium"])
        self.assertEqual(self.pick("turns", "athome", gibson=False), "maze")

    def test_one_can_be_kept_to(self):
        self.assertEqual(self.pick("maze", "maze"), "maze")
        self.assertEqual(self.pick("Aquarium", "aquarium"), "aquarium")
        self.assertEqual(self.pick("athome", "athome"), "athome")
        self.assertEqual(self.pick("gibson", "gibson"), "gibson")

    def test_without_the_aquarium_it_is_the_maze(self):
        self.assertEqual(self.pick("aquarium", None, there=False), "maze")
        self.assertEqual(self.pick("athome", None, athome=False), "maze")
        self.assertEqual(self.pick("gibson", None, gibson=False), "maze")
        self.assertEqual(self.pick("something else", None), "maze")

    def test_each_is_started_with_its_own_script(self):
        for which, script in (("aquarium", str(W.AQUARIUM)), ("athome", str(W.ATHOME)), ("gibson", str(W.GIBSON)),
                              ("maze", str(W.HERE / "maze.py"))):
            with mock.patch.object(W.subprocess, "Popen") as run, mock.patch.object(W, "log"):
                w = W.Watch()
                w.start(which)
            self.assertIn(script, run.call_args[0][0])
            self.assertEqual(w.which, which)


if __name__ == "__main__":
    unittest.main()
