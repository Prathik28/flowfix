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
    def run_dir(self, metrics=GOOD, config=None, lint="", checks="", flow=""):
        run = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, run)
        files = {"01-verilator-lint/verilator-lint.log": lint,
                 "56-openroad-stapostpnr/nom_tt/checks.rpt": checks,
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


if __name__ == "__main__":
    unittest.main()
