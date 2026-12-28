"""kaia-sysinfo's reading of a Raspberry Pi: python3 -m unittest discover -s tests"""
import importlib.machinery
import importlib.util
import pathlib
import unittest
from unittest import mock

path = pathlib.Path(__file__).resolve().parents[1] / "bin/kaia-sysinfo"
loader = importlib.machinery.SourceFileLoader("kaia_sysinfo", str(path))
info = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(info)

BOARD = """cpu  100 0 50 800 50 0 0 0 0 0
0.11 0.09 0.05 1/143 2210
648.07 2571.33
32220
MemTotal:         925696 kB
MemAvailable:     694272 kB
throttled=0x50005
"""


class Reading(unittest.TestCase):
    def test_a_board_is_read_whole(self):
        r = info.pi_reading(BOARD)
        self.assertEqual((r["load"], r["up"], r["temp"], r["mem"], r["throttled"]), (0.11, 648.07, 32.2, 25.0, 0x50005))
        self.assertNotIn("cpu", r)                      # nothing to compare with yet

    def test_the_load_is_what_was_used_since_the_last_reading(self):
        self.assertEqual(info.pi_reading(BOARD, [50, 800])["cpu"], 50.0)
        self.assertNotIn("cpu", info.pi_reading(BOARD, [9000, 99000]))      # restarted: its count began again

    def test_a_board_that_says_nothing_is_not_up(self):
        for addr, answers, state in ((None, False, "off"), ("10.0.0.12", False, "lost"), ("10.0.0.12", True, "locked")):
            with mock.patch.object(info, "_address", return_value=addr), \
                    mock.patch.object(info, "_answers", return_value=answers), \
                    mock.patch.object(info.subprocess, "run", return_value=mock.Mock(stdout="")):
                self.assertEqual(info._node("node2", {})["state"], state)

    def test_a_board_goes_by_the_name_she_gave_it(self):
        with mock.patch.object(info, "_address", return_value=None), \
                mock.patch.object(info, "RUNTIME", pathlib.Path("/nonexistent")), \
                mock.patch.object(info, "NAMES", {"node1": "one"}):
            self.assertEqual([n["label"] for n in info.cluster()["nodes"]], ["one", "node2", "node3", "node4"])


if __name__ == "__main__":
    unittest.main()
