"""The --llm path with a fake reply: no model or network needed."""
import io
import json
import unittest
from pathlib import Path
from unittest import mock

from flowfix import excerpt, fixer, guard, llm
from flowfix.design import Design
from flowfix.parser import summarize

ROOT = Path(__file__).resolve().parents[1]
RTL_BUG = ROOT / "real/multiple-drivers"
SLOW = ROOT / "cases/clock-too-fast"


class Fake:
    """Stands in for the Ollama server."""

    def __init__(self, changes=(), done="stop", text=None, error=None):
        self.calls, self.done, self.error = [], done, error
        self.text = text if text is not None else json.dumps(
            {"cause": "c", "advice": "a", "changes": [
                {"key": k, "action": a, "value_json": v} for k, a, v in changes]})

    def __call__(self, req, timeout=None):
        self.calls.append(json.loads(req.data))
        if self.error:
            raise self.error
        return io.BytesIO(json.dumps({"done_reason": self.done, "prompt_eval_count": 500,
                                      "eval_count": 50, "message": {"content": self.text}}).encode())


class TestLLM(unittest.TestCase):
    def need(self, design):
        if not (design / "runs" / "broken").is_dir():
            self.skipTest(f"no run for {design.name}")

    def fix(self, design, fake, **kw):
        self.need(design)
        with mock.patch.object(fixer, "run", side_effect=AssertionError("flow must not run")), \
                mock.patch("urllib.request.urlopen", fake):
            return fixer.fix(design, "broken", use_llm=True, **kw)

    def test_one_request_without_tools(self):
        fake = Fake()
        result = self.fix(RTL_BUG, fake)
        self.assertEqual(len(fake.calls), 1)
        self.assertNotIn("tools", fake.calls[0])
        self.assertIn("MULTIDRIVEN", fake.calls[0]["messages"][1]["content"])
        self.assertEqual(result["llm"]["usage"]["input_tokens"], 500)

    def test_cheating_replies_never_reach_the_flow(self):
        cheats = [("CLOCK_PERIOD", "set", "20"), ("CLOCK_PERIOD", "set", "NaN"),
                  ("CLOCK_PERIOD", "set", '"fast"'), ("CLOCK_PERIOD", "remove", ""),
                  ("RUN_LINTER", "set", "false"), ("SIGNOFF_SDC_FILE", "set", '"dir::x.sdc"')]
        for cheat in cheats:
            with self.subTest(cheat=cheat):
                result = self.fix(SLOW, Fake([cheat]), apply=True)
                self.assertEqual(result["verdict"], "rejected", result)
                self.assertFalse(result["applied"])

    def test_bad_replies_are_errors(self):
        for name, fake in {"cut off": Fake(done="length"), "not json": Fake(text="sorry"),
                           "network": Fake(error=OSError("down")),
                           "sets null": Fake([("FP_CORE_UTIL", "set", "null")])}.items():
            with self.subTest(name):
                result = self.fix(RTL_BUG, fake)
                self.assertIn("error", result["llm"])
                self.assertFalse(result["applied"])

    def test_unquoted_string_value_is_accepted(self):
        with mock.patch("urllib.request.urlopen", Fake([("SYNTH_STRATEGY", "set", "AREA 0")])):
            proposal, _ = llm.diagnose("x")
        self.assertEqual(proposal.changes, {"SYNTH_STRATEGY": "AREA 0"})

    def test_dry_run_makes_no_call(self):
        self.need(RTL_BUG)
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("no call")):
            sent = fixer.dry_run(RTL_BUG, "broken")
        self.assertIn("twodrv", sent["messages"][1]["content"])

    def test_excerpt_is_capped_and_says_so(self):
        self.need(RTL_BUG)
        design = Design(RTL_BUG)
        run_dir = RTL_BUG / "runs/broken"
        with mock.patch.dict(excerpt.LIMITS, {"verilog": 40}):
            text = excerpt.build(design, run_dir, summarize(run_dir))
        self.assertIn("characters cut]", text)

    def test_period_must_be_a_positive_number(self):
        for bad in ("NaN", -1, 0, None, "x", float("inf")):
            self.assertFalse(guard._tighter(4, bad), bad)
        self.assertTrue(guard._tighter(4, 3))


if __name__ == "__main__":
    unittest.main()
