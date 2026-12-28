"""Claimed clock, worst path and compare, on hand-made run directories."""
import json
import tempfile
import unittest
from pathlib import Path

from flowfix.check import check
from flowfix.compare import compare, table

PATH = """Startpoint: _1_ (rising edge-triggered flip-flop clocked by clk)
Endpoint: _2_ (rising edge-triggered flip-flop clocked by clk)
     4    0.17    0.58    0.90    1.30 ^ clkbuf_0_clk/Z (lib__clkbuf_16)
     2    0.04    2.15    3.50    6.90 ^ _1_/Q (lib__dffq_1)
                  2.15    0.00    6.90 ^ fanout1/I (lib__dlyb_1)
    10    0.09    4.16    5.40   12.30 ^ fanout1/Z (lib__dlyb_1)
     1    0.01    1.00    0.80   13.10 v _3_/ZN (lib__nor2_1)
                                          data arrival time
"""
GOOD = {"timing__setup__ws": 8.0, "timing__hold__ws": 0.4, "magic__drc_error__count": 0,
        "design__lvs_error__count": 0}


class TestTiming(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def run_dir(self, name="wokwi", metrics=GOOD, hz=None, period=50):
        run = self.root / "runs" / name
        files = {"final/metrics.json": json.dumps(metrics),
                 "resolved.json": json.dumps({"CLOCK_PERIOD": period}),
                 "56-openroad-stapostpnr/max_ss/max.rpt": PATH}
        for path, text in files.items():
            (run / path).parent.mkdir(parents=True, exist_ok=True)
            (run / path).write_text(text)
        if hz is not None:
            (self.root / "info.yaml").write_text(f"project:\n  clock_hz:     {hz}  # Hz\n")
        return run

    def texts(self, result):
        return " | ".join(f"[{f['level']}] {f['text']}" for f in result["findings"])

    def test_config_looser_than_claim_fails(self):
        # 8 ns spare at 100 ns is 72 ns short of the 20 ns that 50 MHz needs
        result = check(self.run_dir(hz=50_000_000, period=100))
        self.assertEqual(result["verdict"], "fail", result)
        self.assertIn("about 72.00 ns short", self.texts(result))

    def test_claim_met_despite_tighter_config(self):
        result = check(self.run_dir(hz=10_000_000, metrics={
            **GOOD, "timing__setup__ws": -5.0, "timing__setup__ws__corner:max_ss": -5.0}))
        self.assertIn("does meet the 10 MHz", self.texts(result))

    def test_no_claim_and_no_info(self):
        self.assertIn("claims no clock", self.texts(check(self.run_dir(hz=0))))
        (self.root / "info.yaml").unlink()
        self.assertEqual(check(self.run_dir())["findings"], [])

    def test_delay_cells_on_the_worst_path(self):
        result = check(self.run_dir(metrics={
            **GOOD, "timing__setup__ws": -5.0, "timing__setup__ws__corner:max_ss": -5.0}))
        self.assertIn("_1_ to _2_, 3 cells, 9.7 ns; 1 of them are delay cells taking 5.4 ns",
                      self.texts(result))

    def test_suggestion_only_for_gf180_delay_cells(self):
        slow = {**GOOD, "timing__setup__ws": -5.0, "timing__setup__ws__corner:max_ss": -5.0}
        run = self.run_dir(metrics=slow)
        self.assertNotIn("worth trying", self.texts(check(run)))
        report = run / "56-openroad-stapostpnr/max_ss/max.rpt"
        report.write_text(PATH.replace("lib__", "gf180mcu_fd_sc_mcu7t5v0__"))
        self.assertIn("worth trying", self.texts(check(run)))

    def test_compare(self):
        old = self.run_dir("a", {**GOOD, "design__max_slew_violation__count": 1672})
        new = self.run_dir("b", {**GOOD, "design__max_slew_violation__count": 88})
        rows = compare(old, new)
        self.assertIn(("slew violations", 1672, 88), rows)
        self.assertIn("1672          88  *", table(rows))


if __name__ == "__main__":
    unittest.main()
