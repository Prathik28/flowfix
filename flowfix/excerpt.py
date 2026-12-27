"""What the model is shown about a failed run. Kept small, and every cut is
marked so the model knows something is missing."""
import json
import re
from pathlib import Path

from .parser import _read, _steps

LIMITS = {"messages": 8000, "tail": 6000, "config": 4000, "verilog": 20000}
NOTABLE = re.compile(r"^(%Error|%Warning|Error:|ERROR|Warning:|\[ERROR|\[WARNING)|\[[A-Z]{3}-\d{4}\].*not found")


def _cap(text, limit, keep_end=False):
    if len(text) <= limit:
        return text
    cut = len(text) - limit
    if keep_end:
        return f"[{cut} characters cut]\n{text[-limit:]}"
    return f"{text[:limit]}\n[{cut} characters cut]"


def build(design, run_dir, summary):
    run = Path(run_dir)
    steps = _steps(run)
    seen, lines = set(), []
    for step in steps:
        for log in sorted(step.rglob("*.log")):
            for line in _read(log).splitlines():
                line = line.strip()[:300]
                # one example of each kind of message, so repeats do not fill the space
                key = re.sub(r"\d+", "0", line)
                if NOTABLE.search(line) and key not in seen:
                    seen.add(key)
                    lines.append(f"{step.name}: {line}")
    tail = ""
    if steps and not (run / "final").is_dir():
        logs = sorted(steps[-1].rglob("*.log"))
        tail = _read(logs[0]) if logs else ""
    problems = "\n".join(f"{p['severity']} {p['kind']}: {p['text']}" for p in summary["problems"])
    verilog = "\n".join(f"// file: {p.relative_to(design.dir)}\n{_read(p)}" for p in design.sources)
    sections = [
        ("summary", f"status: {summary['status']}, stage: {summary['stage']}\n{problems}"),
        ("log_messages", _cap("\n".join(lines), LIMITS["messages"])),
        ("last_log_end", _cap(tail, LIMITS["tail"], keep_end=True)),
        ("config_json", _cap(json.dumps(design.config, indent=2), LIMITS["config"])),
        ("verilog", _cap(verilog, LIMITS["verilog"])),
    ]
    return "\n\n".join(f"<{name}>\n{body}\n</{name}>" for name, body in sections if body)
