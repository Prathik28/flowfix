"""Two questions about timing: does the run meet the clock the project claims,
and where does the time go on the worst setup path?"""
import re

from .parser import UNCONSTRAINED, _read

CORNER = "timing__setup__ws__corner:"
# a driving pin in an OpenSTA path report: fanout cap slew delay time edge pin (cell)
DRIVER = re.compile(r"^\s*\d+\s+[\d.]+\s+[\d.]+\s+([\d.]+)\s+[\d.]+\s+[\^v]\s+(\S+)/\S+\s+\((\S+)\)")


def claimed_hz(info):
    """clock_hz from a Tiny Tapeout info.yaml: None if absent, 0 if not claimed."""
    m = re.search(r"^\s*clock_hz:\s*([\d_]+)", _read(info), re.M)
    return int(m.group(1).replace("_", "")) if m else None


def claim(info, config, metrics, add):
    hz = claimed_hz(info)
    ws = metrics.get("timing__setup__ws")
    if hz is None or ws is None or ws > UNCONSTRAINED:
        return
    if hz == 0:
        add("note", "info.yaml claims no clock speed")
        return
    period = config.get("CLOCK_PERIOD")
    if not period:
        return
    corners = {k[len(CORNER):]: v for k, v in metrics.items() if k.startswith(CORNER)}
    corner, worst = min(corners.items(), key=lambda kv: kv[1]) if corners else ("overall", ws)
    at_claim = worst + 1e9 / hz - float(period)
    name = f"the {hz / 1e6:g} MHz that info.yaml claims"
    if at_claim >= 0:
        if ws < 0:
            add("note", f"the run does meet {name} (estimate)")
    else:
        # already reported as a setup failure unless the config is looser than the claim
        add("fail" if ws >= 0 else "note",
            f"does not meet {name}: about {-at_claim:.2f} ns short at {corner} (estimate)")


def worst_path(report):
    """The first path of an OpenSTA max.rpt, without its clock tree."""
    block = report.split("data arrival time", 1)[0]
    start = re.search(r"^Startpoint: (\S+)", block, re.M)
    end = re.search(r"^Endpoint: (\S+)", report, re.M)
    if not start or not end:
        return None
    cells = [(m.group(2), m.group(3), float(m.group(1)))
             for m in (DRIVER.match(line) for line in block.splitlines()) if m]
    first = next((i for i, c in enumerate(cells) if c[0] == start.group(1)), None)
    if first is None:  # the path starts at a pin, not at a register
        first = next((i for i, c in enumerate(cells) if "__clk" not in c[1]), len(cells))
    return {"start": start.group(1), "end": end.group(1), "cells": cells[first:]}


def slow_path(steps, metrics, add):
    corners = {k[len(CORNER):]: v for k, v in metrics.items() if k.startswith(CORNER) and v < 0}
    reports = [s for s in steps if s.name.endswith("stapostpnr")]
    if not corners or not reports:
        return
    corner = min(corners, key=corners.get)
    path = worst_path(_read(reports[-1] / corner / "max.rpt"))
    if not path or not path["cells"]:
        return
    total = sum(c[2] for c in path["cells"])
    delay = [c for c in path["cells"] if "__dly" in c[1]]
    text = (f"worst path at {corner}: {path['start']} to {path['end']}, "
            f"{len(path['cells'])} cells, {total:.1f} ns")
    if delay:
        text += f"; {len(delay)} of them are delay cells taking {sum(c[2] for c in delay):.1f} ns"
    add("note", text)
    if any(c[1].startswith("gf180") for c in delay):
        add("note", 'worth trying: "EXTRA_EXCLUDED_CELLS": ["gf180mcu_fd_sc_mcu7t5v0__dly*"]; '
                    "in 20 rebuilds it improved 16 and made 4 slightly worse")
