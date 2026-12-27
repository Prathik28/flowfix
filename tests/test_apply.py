"""--apply writes config.json only for a confirmed, accepted fix. Uses saved
real runs in place of the flow, so it needs no container."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from flowfix import fixer

ROOT = Path(__file__).resolve().parents[1]


class TestApply(unittest.TestCase):
    def fix(self, case, **kw):
        source = ROOT / "cases" / case
        saved = source / ".flowfix" / "runs" / "try"
        if not saved.is_dir() or not (source / "runs" / "broken").is_dir():
            self.skipTest("run `flowfix fix` on the cases first")
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        shutil.copytree(source, tmp / "d", ignore=shutil.ignore_patterns(".flowfix"))

        def replay(work, tag):
            shutil.copytree(saved, Path(work) / "runs" / tag)
            return 0, Path(work) / "runs" / tag

        original = (tmp / "d/config.json").read_text()
        with mock.patch.object(fixer, "run", replay):
            result = fixer.fix(tmp / "d", "broken", **kw)
        return result, original, (tmp / "d/config.json").read_text(), tmp / "d"

    def test_no_apply_leaves_config(self):
        result, old, new, _ = self.fix("wrong-clock-port")
        self.assertEqual(old, new)

    def test_apply_writes_and_keeps_backup(self):
        result, old, new, d = self.fix("wrong-clock-port", apply=True)
        self.assertTrue(result["applied"], result)
        self.assertEqual(json.loads(new)["CLOCK_PORT"], "clk")
        self.assertEqual((d / "config.json.bak").read_text(), old)

    def test_tradeoff_needs_its_own_yes(self):
        result, old, new, _ = self.fix("die-too-small", apply=True)
        self.assertFalse(result["applied"])
        self.assertEqual(old, new)
        result, old, new, _ = self.fix("die-too-small", apply=True, accept_tradeoffs=True)
        self.assertTrue(result["applied"])
        self.assertNotIn("DIE_AREA", json.loads(new))


if __name__ == "__main__":
    unittest.main()
