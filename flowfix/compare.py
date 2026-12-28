"""What changed between two finished runs."""
import json
from pathlib import Path

ROWS = (("worst setup slack (ns)", "timing__setup__ws"),
        ("worst hold slack (ns)", "timing__hold__ws"),
        ("setup violations", "timing__setup_vio__count"),
        ("hold violations", "timing__hold_vio__count"),
        ("slew violations", "design__max_slew_violation__count"),
        ("capacitance violations", "design__max_cap_violation__count"),
        ("fanout violations", "design__max_fanout_violation__count"),
        ("area used (%)", "design__instance__utilization"),
        ("Magic DRC errors", "magic__drc_error__count"),
        ("LVS errors", "design__lvs_error__count"),
        ("antenna violations", "route__antenna_violation__count"),
        ("power (mW)", "power__total"))
SCALE = {"design__instance__utilization": 100, "power__total": 1000}


def compare(old, new):
    """[(name, old value, new value)]; None where a run has no result."""
    runs = []
    for run in (Path(old), Path(new)):
        path = run / "final" / "metrics.json"
        if not path.is_file():
            raise FileNotFoundError(f"no finished run: {path}")
        runs.append(json.loads(path.read_text()))
    return [(name, *(None if r.get(key) is None else r[key] * SCALE.get(key, 1) for r in runs))
            for name, key in ROWS]


def table(rows):
    def show(v):
        return "-" if v is None else str(v) if isinstance(v, int) else f"{v:.3f}"

    lines = [f"{'':26}{'old':>12}{'new':>12}"]
    for name, old, new in rows:
        mark = "" if old == new else "  *"
        lines.append(f"{name:26}{show(old):>12}{show(new):>12}{mark}")
    return "\n".join(lines)
