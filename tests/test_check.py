"""`check` on small hand-made run directories, so these need no flow or Docker.
The file names and messages are the ones LibreLane 3.1.1 writes."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from flowfix.check import check

GOOD = {"timing__setup__ws": 8.3, "timing__hold__ws": 0.4, "magic__drc_error__count": 0,
        "klayout__drc_error__count": 0, "route__drc_errors": 0, "design__lvs_error__count": 0}


class TestCheck(unittest.TestCase):
    def run_dir(self, metrics=GOOD, config=None, lint="", checks="", flow="", synth=""):
        run = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, run)
        files = {"01-verilator-lint/verilator-lint.log": lint,
                 "56-openroad-stapostpnr/nom_tt/checks.rpt": checks,
                 "06-yosys-synthesis/yosys-synthesis.log": synth,
                 "flow.log": flow, "resolved.json": json.dumps(config or {})}
        if metrics is not None:
            files["final/metrics.json"] = json.dumps(metrics)
        for name, text in files.items():
            (run / name).parent.mkdir(parents=True, exist_ok=True)
            (run / name).write_text(text)
        return run

    def expect(self, verdict, text="", **run):
        result = check(self.run_dir(**run))
        self.assertEqual(result["verdict"], verdict, result)
        if text:
            self.assertIn(text, " | ".join(f["text"] for f in result["findings"]))

    def test_clean_run_passes(self):
        self.expect("pass")

    def test_unfinished_run(self):
        self.expect("fail", "did not finish", metrics=None)

    def test_slow_corner_violation_is_named(self):
        self.expect("fail", "nom_ss", metrics={**GOOD, "timing__setup__ws": -2.19,
                    "timing__setup__ws__corner:nom_ss": -2.19, "timing__setup__ws__corner:nom_tt": 1.0})

    def test_timing_never_checked(self):
        self.expect("fail", "never checked", metrics={**GOOD, "timing__setup__ws": 1e39})

    def test_unclocked_registers(self):
        self.expect("fail", "20 unclocked", checks="Warning: There are 20 unclocked register/latch pins.\n")

    def test_missing_clock_port(self):
        self.expect("fail", "does not exist: clock", flow="[STA-0366] port 'clock' not found.\n")

    def test_drc_errors_and_missing_results(self):
        self.expect("fail", "3 Magic", metrics={**GOOD, "magic__drc_error__count": 3})
        self.expect("fail", "no layout-versus-schematic",
                    metrics={k: v for k, v in GOOD.items() if "lvs" not in k})
        self.expect("fail", "no design-rule check",
                    metrics={k: v for k, v in GOOD.items() if "drc_error" not in k})

    def test_sky130_slow_corner_violation_is_named(self):
        # sky130A corners: ss is 100C/1.60V, tt 25C/1.80V, ff -40C/1.95V.
        # A build can pass at tt and still fail setup at every ss corner.
        result = check(self.run_dir(metrics={**GOOD, "timing__setup__ws": -21.81,
            "timing__setup__ws__corner:max_ss_100C_1v60": -21.81,
            "timing__setup__ws__corner:min_ss_100C_1v60": -20.5,
            "timing__setup__ws__corner:nom_ss_100C_1v60": -21.0,
            "timing__setup__ws__corner:nom_tt_025C_1v80": 1.15,
            "timing__setup__ws__corner:nom_ff_n40C_1v95": 3.2}))
        self.assertEqual(result["verdict"], "fail", result)
        text = " | ".join(f["text"] for f in result["findings"])
        self.assertIn("max_ss_100C_1v60, min_ss_100C_1v60, nom_ss_100C_1v60", text)
        self.assertNotIn("nom_tt_025C_1v80", text)

    def test_fanout_violations_warn_like_slew_and_cap(self):
        self.expect("warn", "145 maximum fanout violations",
                    metrics={**GOOD, "design__max_fanout_violation__count": 145})

    def test_unmapped_synth_check_and_disconnected_counts_fail(self):
        self.expect("fail", "1 unmapped instances",
                    metrics={**GOOD, "design__instance_unmapped__count": 1})
        self.expect("fail", "3 synthesis check errors",
                    metrics={**GOOD, "synthesis__check_error__count": 3})
        self.expect("fail", "19 critical disconnected pins",
                    metrics={**GOOD, "design__critical_disconnected_pin__count": 19})

    def test_lint_errors_fail_and_runner_paths_are_shortened(self):
        lint = ("%Error-MULTIDRIVEN: /home/runner/work/sxa1/sxa1/src/sp_core.v:81:16: "
                "Signal has multiple driving blocks\n"
                "%Warning-UNOPTFLAT: /home/runner/work/RO/RO/src/project.v:206:9: loop\n")
        result = check(self.run_dir(lint=lint))
        self.assertEqual(result["verdict"], "fail", result)
        text = " | ".join(f["text"] for f in result["findings"])
        self.assertIn("MULTIDRIVEN) at src/sp_core.v:81", text)
        self.assertIn("UNOPTFLAT) at src/project.v:206", text)
        self.assertNotIn("/home/runner", text)

    def test_lint_warnings_and_disabled_checks_warn(self):
        lint = "%Warning-SELRANGE: /work/top.v:6:49: out of range\n%Warning-UNUSEDSIGNAL: /work/top.v:2:1: x\n"
        result = check(self.run_dir(lint=lint, config={"RUN_LVS": False, "RUN_LINTER": True}))
        self.assertEqual(result["verdict"], "warn")
        text = " | ".join(f["text"] for f in result["findings"])
        self.assertIn("SELRANGE) at top.v:6", text)
        self.assertIn("turned off: RUN_LVS", text)
        self.assertNotIn("UNUSEDSIGNAL", text)

    def test_klayout_drc_off_is_only_a_note_when_magic_ran(self):
        off = {"RUN_KLAYOUT_DRC": False}
        no_klayout = {k: v for k, v in GOOD.items() if k != "klayout__drc_error__count"}
        self.expect("pass", "RUN_KLAYOUT_DRC", metrics=no_klayout, config=off)
        self.expect("warn", "turned off: RUN_MAGIC_DRC, RUN_KLAYOUT_DRC",
                    config={**off, "RUN_MAGIC_DRC": False})
        self.expect("warn", "turned off: RUN_KLAYOUT_DRC", config=off,
                    metrics={k: v for k, v in GOOD.items() if k != "magic__drc_error__count"})

    def test_more_lint_warnings_warn(self):
        lint = ("%Warning-WIDTHTRUNC: /work/top.v:6:40: truncates\n"
                "%Warning-CASEINCOMPLETE: /work/top.v:9:5: incomplete\n"
                "%Warning-SYNCASYNCNET: /work/top.v:2:20: sync/async\n"
                "%Warning-BLKSEQ: /work/top.v:11:9: blocking\n"
                "%Error-LATCH: /work/top.v:4:3: latch\n")
        result = check(self.run_dir(lint=lint))
        self.assertEqual(result["verdict"], "fail")
        text = " | ".join(f["text"] for f in result["findings"])
        for code in ("WIDTHTRUNC", "CASEINCOMPLETE", "SYNCASYNCNET", "BLKSEQ", "LATCH"):
            self.assertIn(code, text)

    def test_synthesis_tristate_warning_warns(self):
        self.expect("warn", "tri-state",
                    synth="top.v:3: Warning: Yosys has only limited support "
                          "for tri-state logic at the moment.\n")

    def test_fanout_and_critical_disconnected(self):
        self.expect("warn", "maximum fanout",
                    metrics={**GOOD, "design__max_fanout_violation__count": 3})
        self.expect("fail", "critical disconnected",
                    metrics={**GOOD, "design__critical_disconnected_pin__count": 2})
        self.expect("fail", "XOR differences",
                    metrics={**GOOD, "design__xor_difference__count": 1})

    def test_multiple_clock_domains_warn(self):
        metrics = {**GOOD,
                   "timing__clock__fmax__corner:nom_tt__clock:clk": 100.0,
                   "timing__clock__fmax__corner:nom_tt__clock:clk2": 90.0}
        self.expect("warn", "clock-domain crossings", metrics=metrics)

    def test_latch_error_setting_off_warns(self):
        self.expect("warn", "LINTER_ERROR_ON_LATCH",
                    config={"LINTER_ERROR_ON_LATCH": False,
                            "LINTER_ERROR_ON_MULTIDRIVEN": False})

    def test_a_very_small_miss_is_not_shown_as_zero(self):
        self.expect("fail", "worst slack -1e-05 ns",
                    metrics={**GOOD, "timing__setup__ws": -1.0658e-05})


if __name__ == "__main__":
    unittest.main()
