"""Checks the summaries against real runs. Make the runs first (see README);
a test is skipped if its run directory is missing."""
import unittest
from pathlib import Path

from flowfix.parser import summarize

ROOT = Path(__file__).resolve().parents[1]

# run directory: (status, problem kind, text the problem must contain)
EXPECT = {
    "cases/signed-ports": ("failed", "tool_error", "syntax error"),
    "cases/clock-too-fast": ("failed", "setup_violation", "slack"),
    "cases/die-too-small": ("failed", "tool_error", "GPL-0301"),
    "cases/density-too-low": ("passed_with_warnings", "GPL-0302", "too low"),
    "cases/wrong-clock-port": ("unsafe_pass", "setup_not_checked", "clock"),
    "cases/wrong-design-name": ("failed", "tool_error", "mac_8"),
}


class TestSummaries(unittest.TestCase):
    def check(self, run_dir, status, kind=None, text=""):
        if not run_dir.is_dir():
            self.skipTest(f"no run at {run_dir}")
        result = summarize(run_dir)
        self.assertEqual(result["status"], status, result)
        if kind:
            found = [p["text"] for p in result["problems"] if p["kind"] == kind]
            self.assertTrue(found and text in found[0], result)

    def test_cases(self):
        for case, expect in EXPECT.items():
            with self.subTest(case=case):
                self.check(ROOT / case / "runs" / "broken", *expect)

    def test_rebuilt_reports(self):
        expect = {"multiple-drivers": "multiple_drivers", "no-latch-inferred": "tool_error",
                  "internal-tristate": "tool_error", "pdn-spacing": "tool_error"}
        text = {"multiple-drivers": "MULTIDRIVEN", "no-latch-inferred": "No latch inferred",
                "internal-tristate": "already driven", "pdn-spacing": "PDN-0108"}
        for case, kind in expect.items():
            with self.subTest(case=case):
                self.check(ROOT / "real" / case / "runs" / "broken", "failed", kind, text[case])

    def test_good_block(self):
        self.check(ROOT / "examples/mac8/runs/fixed", "passed")


if __name__ == "__main__":
    unittest.main()
