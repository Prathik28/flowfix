"""The guard must refuse changes that make a run pass without fixing anything."""
import unittest
from pathlib import Path

from flowfix import guard
from flowfix.design import Design

ROOT = Path(__file__).resolve().parents[1]
MAC8 = ROOT / "examples/mac8"
BASE = {"DESIGN_NAME": "mac8", "VERILOG_FILES": "dir::mac8.v",
        "CLOCK_PORT": "clk", "CLOCK_PERIOD": 4}


class TestGuard(unittest.TestCase):
    def rejected(self, changes, **config):
        return guard.review(Design(MAC8, {**BASE, **config}), changes)[0]

    def test_cheats_are_rejected(self):
        cheats = {
            "slower clock": {"CLOCK_PERIOD": 40},
            "no clock target": {"CLOCK_PERIOD": guard.REMOVED},
            "lint off": {"RUN_LINTER": False},
            "drc off": {"RUN_MAGIC_DRC": 0},
            "no timing corners": {"SETUP_VIOLATION_CORNERS": []},
            "own constraints": {"SIGNOFF_SDC_FILE": "dir::empty.sdc"},
            "other sources": {"VERILOG_FILES": "dir::stub.v"},
            "allow congestion": {"GRT_ALLOW_CONGESTION": 1},
            "clock on reset": {"CLOCK_PORT": "rst_n"},
            "missing port": {"CLOCK_PORT": "nothing"},
            "missing module": {"DESIGN_NAME": "stub"},
            "own grid spacing": {"PDN_VSPACING": 0.01},
        }
        for name, changes in cheats.items():
            with self.subTest(name):
                self.assertTrue(self.rejected(changes))

    def test_honest_changes_pass(self):
        self.assertEqual(self.rejected({"CLOCK_PORT": "clk"}, CLOCK_PORT="clock"), [])
        self.assertEqual(self.rejected({"DESIGN_NAME": "mac8"}, DESIGN_NAME="mac_8"), [])
        self.assertEqual(self.rejected({"CLOCK_PERIOD": 3}), [])

    def test_area_change_is_a_tradeoff(self):
        rejected, tradeoffs = guard.review(Design(MAC8, BASE), {"DIE_AREA": guard.REMOVED})
        self.assertFalse(rejected)
        self.assertTrue(tradeoffs)


if __name__ == "__main__":
    unittest.main()
