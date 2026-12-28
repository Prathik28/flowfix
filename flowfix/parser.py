"""Summarise a LibreLane run directory. The exit code is not used: a flow can
finish successfully while the timing was never checked."""
import json
import re
from pathlib import Path

CODE = re.compile(r"\[([A-Z]{3}-\d{4})\]\s*(.*)")
# Yosys puts the source location first: "top.v:4: ERROR: ..."
ERROR = re.compile(r"(?:%Error|Error:|ERROR:|\[ERROR|\S+:\d+: ERROR:)")
UNCONSTRAINED = 1e30  # OpenSTA reports about 1e39 ns slack when nothing is timed


def _read(path):
    return path.read_text(errors="replace") if path.is_file() else ""


def _steps(run):
    return sorted((p for p in run.iterdir() if p.is_dir() and p.name.split("-")[0].isdigit()),
                  key=lambda p: int(p.name.split("-")[0]))


def _first_error(run, steps):
    """First real tool error, newest step first (checker steps only count the
    errors that an earlier step printed), then error.log."""
    for step in reversed(steps):
        for log in sorted(step.rglob("*.log")):
            for line in _read(log).splitlines():
                if ERROR.match(line):
                    return line.strip().removeprefix("/work/"), str(log.relative_to(run))
    lines = [ln.strip() for ln in _read(run / "error.log").splitlines() if ln.strip()]
    for line in lines:
        if CODE.search(line) or line.startswith(("%Error", "Error:")):
            return line, "error.log"
    return (lines[0], "error.log") if lines else (None, None)


def _deferred(run_log):
    """Errors the flow holds back until the end, such as timing violations."""
    m = re.search(r"deferred errors were\s+encountered:(.*?)LibreLane will now quit", run_log, re.S)
    if not m:
        return []
    out = []
    for line in m.group(1).splitlines():
        line = re.sub(r"^\[[\d:]+\]\s*\w+", "", line).strip()
        line = re.sub(r"\s+\S+\.py:\d+$", "", line).strip()
        if line:
            out.append(line)
    return out


def summarize(run_dir):
    run = Path(run_dir)
    if not run.is_dir():
        raise FileNotFoundError(f"no run directory: {run}")
    steps = _steps(run)
    flow_log = _read(run / "flow.log")
    run_log = _read(run.parent / f"{run.name}.log")
    metrics_file = run / "final" / "metrics.json"
    metrics = json.loads(metrics_file.read_text()) if metrics_file.is_file() else {}

    problems = []  # (severity, kind, text)
    stage = None

    if not metrics:
        stage = steps[-1].name if steps else None
        text, source = _first_error(run, steps)
        problems.append(("error", "tool_error", f"{text} ({source})" if text else "no error text found"))
        # A checker step may only count errors; the driver conflict is in an earlier log.
        for log in sorted(run.glob("[0-9]*/*.log")):
            m = re.search(r"^.*(?:%Warning-MULTIDRIVEN\w*|multiple conflicting drivers).*$",
                          _read(log), re.M)
            if m:
                problems.append(("warning", "multiple_drivers", m.group(0).strip()))
                break

    for kind in ("setup", "hold"):
        ws = metrics.get(f"timing__{kind}__ws")
        if ws is None:
            continue
        if ws > UNCONSTRAINED:
            problems.append(("error", f"{kind}_not_checked",
                             f"no {kind} paths were timed; check the clock constraint"))
        elif ws < 0:
            n = metrics.get(f"timing__{kind}_vio__count")
            problems.append(("error", f"{kind}_violation",
                             f"worst {kind} slack {ws:.2f} ns, {n} violating paths"))
            stage = stage or "signoff timing"

    deferred = _deferred(run_log)
    if deferred and not any(k.endswith("_violation") for _, k, _ in problems):
        problems.append(("error", "deferred_error", " ".join(deferred)))

    seen = set()
    for line in flow_log.splitlines():
        m = CODE.search(line)
        # STA-0366: a constraint names a port that does not exist
        # GPL-0302: requested placement density is lower than the design needs
        if m and m.group(1) in ("STA-0366", "GPL-0302") and m.group(1) not in seen:
            seen.add(m.group(1))
            problems.append(("warning", m.group(1), m.group(2).strip()))

    if any(sev == "error" for sev, _, _ in problems):
        status = "unsafe_pass" if all(k.endswith("_not_checked") or s == "warning"
                                      for s, k, _ in problems) else "failed"
    else:
        status = "passed_with_warnings" if problems else "passed"

    return {
        "run": str(run),
        "status": status,
        "stage": stage,
        "problems": [{"severity": s, "kind": k, "text": t} for s, k, t in problems],
    }
