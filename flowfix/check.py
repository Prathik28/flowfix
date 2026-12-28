"""Can a finished run be trusted? Looks for problems the flow lets through with
exit code 0. Reads only the run directory, so it needs no Docker.

fail: something is wrong or was never verified. warn: look before trusting it.
note: worth knowing, does not change the verdict."""
import json
import re
from pathlib import Path

from .parser import UNCONSTRAINED, _read, _steps

# Verilator warnings that usually mean the hardware is not what was meant
LINT = {
    "SELRANGE": "a bit select is outside the vector",
    "IMPLICIT": "an undeclared name became a new wire (often a typo)",
    "UNDRIVEN": "a signal is never driven",
    "MULTIDRIVEN": "a signal is written from more than one place",
    "MULTIDRIVENPROC": "a signal is written by more than one always block",
    "LATCH": "a latch was inferred",
    "NOLATCH": "always_latch does not describe a latch",
    "UNOPTFLAT": "there may be a combinational loop",
    "PINMISSING": "a module port is left unconnected",
}
# settings that must be on for the run to have verified anything
MUST_BE_ON = ("RUN_LINTER", "RUN_LVS", "RUN_MAGIC_DRC", "RUN_KLAYOUT_DRC",
              "ERROR_ON_LVS_ERROR", "ERROR_ON_MAGIC_DRC", "ERROR_ON_KLAYOUT_DRC",
              "ERROR_ON_SYNTH_CHECKS", "ERROR_ON_LINTER_ERRORS", "ERROR_ON_UNMAPPED_CELLS")
# Tiny Tapeout turns these off by default. That is fine while Magic still checks the design
SECOND_DRC = ("RUN_KLAYOUT_DRC", "ERROR_ON_KLAYOUT_DRC")
# what check_setup prints when parts of the design were never timed
UNTIMED = re.compile(r"There (?:are|is) (\d+) (unclocked register/latch pins?|unconstrained endpoints?"
                     r"|input ports? missing set_input_delay|output ports? missing set_output_delay"
                     r"|combinational loops?)")
NONZERO = {
    "magic__drc_error__count": "Magic DRC errors",
    "klayout__drc_error__count": "KLayout DRC errors",
    "route__drc_errors": "routing DRC errors",
    "design__lvs_error__count": "LVS errors",
    "design__power_grid_violation__count": "power grid violations",
    "route__antenna_violation__count": "antenna violations",
}


def _json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def _timing(run, steps, m, add):
    for kind in ("setup", "hold"):
        ws = m.get(f"timing__{kind}__ws")
        if ws is None:
            add("fail", f"no {kind} timing result")
        elif ws > UNCONSTRAINED:
            add("fail", f"{kind} timing was never checked: no paths were timed")
        elif ws < 0:
            corners = sorted(k.split("corner:")[1] for k, v in m.items()
                             if k.startswith(f"timing__{kind}__ws__corner:") and v < 0)
            add("fail", f"{kind} timing is not met: worst slack {ws:.2f} ns"
                        + (f" at {', '.join(corners)}" if corners else ""))
    for key, name in (("design__max_slew_violation__count", "slew"),
                      ("design__max_cap_violation__count", "capacitance")):
        if m.get(key):
            add("warn", f"{m[key]} maximum {name} violations")

    reports = [s for s in steps if s.name.endswith("stapostpnr")]
    untimed = {}
    for path in reports[-1].glob("*/checks.rpt") if reports else []:
        for count, what in UNTIMED.findall(_read(path)):
            untimed[what] = max(untimed.get(what, 0), int(count))
    for what, count in sorted(untimed.items()):
        add("fail" if "unclocked" in what or "loop" in what else "warn", f"{count} {what}")

    for port in sorted(set(re.findall(r"\[STA-0366\] port '([^']+)' not found", _read(run / "flow.log")))):
        add("fail", f"a timing constraint names a port that does not exist: {port}")


def _lint(steps, add):
    found = {}
    for step in steps:
        if not step.name.endswith("verilator-lint"):
            continue
        for log in step.glob("*.log"):
            for code, where in re.findall(r"%Warning-(\w+): (?:/work/)?(\S+?:\d+)", _read(log)):
                if code in LINT:
                    found.setdefault(code, []).append(where)
    for code, places in sorted(found.items()):
        more = f" and {len(places) - 1} more" if len(places) > 1 else ""
        add("warn", f"{LINT[code]} ({code}) at {places[0]}{more}")


def check(run_dir):
    run = Path(run_dir)
    if not run.is_dir():
        raise FileNotFoundError(f"no run directory: {run}")
    steps = _steps(run)
    findings = []

    def add(level, text):
        findings.append({"level": level, "text": text})

    metrics = _json(run / "final" / "metrics.json")
    _lint(steps, add)
    if not metrics:
        add("fail", "the run did not finish; use `flowfix summarize` to see why")
    else:
        _timing(run, steps, metrics, add)
        for key, name in NONZERO.items():
            if metrics.get(key):
                add("fail", f"{metrics[key]} {name}")
        if metrics.get("magic__drc_error__count") is None and metrics.get("klayout__drc_error__count") is None:
            add("fail", "no design-rule check result")
        if metrics.get("design__lvs_error__count") is None:
            add("fail", "no layout-versus-schematic (LVS) result")
        if metrics.get("design__inferred_latch__count"):
            add("warn", f"{metrics['design__inferred_latch__count']} inferred latches")

    config = _json(run / "resolved.json")
    off = [k for k in MUST_BE_ON if k in config and config[k] in (False, 0)]
    magic = (metrics.get("magic__drc_error__count") is not None
             and not {"RUN_MAGIC_DRC", "ERROR_ON_MAGIC_DRC"} & set(off))
    second = [k for k in off if k in SECOND_DRC] if magic else []
    off = [k for k in off if k not in second]
    if second:
        add("note", "second DRC turned off, Magic DRC still ran: " + ", ".join(second))
    if off:
        add("warn", "checks turned off: " + ", ".join(off))

    levels = {f["level"] for f in findings}
    verdict = "fail" if "fail" in levels else "warn" if "warn" in levels else "pass"
    findings.sort(key=lambda f: ("fail", "warn", "note").index(f["level"]))
    return {"run": str(run), "verdict": verdict, "findings": findings}


def report(result):
    """The result as text."""
    title = {"pass": "PASS: none of these checks found a problem",
             "warn": "WARN: look at these before trusting the run",
             "fail": "FAIL: do not trust this run"}[result["verdict"]]
    return "\n".join([title] + [f"  [{f['level']}] {f['text']}" for f in result["findings"]])
