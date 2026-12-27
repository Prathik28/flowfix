"""Rules for common failures. Each returns a Proposal; changes is empty when
there is no safe automatic fix and only advice can be given."""
import re
from dataclasses import dataclass, field

from .guard import REMOVED


@dataclass
class Proposal:
    cause: str
    changes: dict = field(default_factory=dict)
    advice: str = ""


def propose(design, summary):
    problems = summary["problems"]
    text = " ".join(p["text"] for p in problems)
    kinds = {p["kind"] for p in problems}
    out = []

    m = re.search(r"--top-module '(\w+)' was not found", text)
    if m:
        modules = design.modules()
        if len(modules) == 1:
            out.append(Proposal(f"DESIGN_NAME is {m.group(1)!r} but the module is {modules[0]!r}",
                                {"DESIGN_NAME": modules[0]}))
        else:
            out.append(Proposal(f"no module called {m.group(1)!r}",
                                advice=f"set DESIGN_NAME to your top module, one of: {modules}"))

    if "STA-0366" in kinds or "setup_not_checked" in kinds:
        clocks = design.clocks()
        port = design.config.get("CLOCK_PORT")
        if len(clocks) == 1 and port not in clocks:
            out.append(Proposal(f"CLOCK_PORT is {port!r} but the clock input is {clocks[0]!r}",
                                {"CLOCK_PORT": clocks[0]}))
        else:
            out.append(Proposal("timing was not checked",
                                advice=f"check CLOCK_PORT and your constraints; clock inputs: {clocks}"))

    if "GPL-0301" in text:
        if design.config.get("FP_SIZING") == "absolute":
            out.append(Proposal("the fixed die is too small for the design",
                                {"FP_SIZING": REMOVED, "DIE_AREA": REMOVED},
                                "if the die size is fixed (e.g. a shuttle tile), shrink the design instead"))
        else:
            out.append(Proposal("the design does not fit at this utilisation",
                                advice="lower FP_CORE_UTIL or shrink the design"))

    if "GPL-0302" in kinds and "PL_TARGET_DENSITY_PCT" in design.config:
        out.append(Proposal("PL_TARGET_DENSITY_PCT is lower than the design needs",
                            {"PL_TARGET_DENSITY_PCT": REMOVED}))

    if "syntax error" in text and re.search(r"\b(input|output)\s+(wire\s+|reg\s+)?signed\b", design.text):
        out.append(Proposal(
            "signed ports are kept in the synthesised netlist, which the timing tool cannot read",
            advice="declare the ports without 'signed' and use $signed() inside the module "
                   "(an RTL change, so it is left to you)"))

    if "multiple_drivers" in kinds or "already driven by" in text:
        if re.search(r"\d'bz", design.text):
            advice = ("internal tristate nets are not supported here; replace the 'z' "
                      "drivers with one multiplexer (an RTL change, so it is left to you)")
        else:
            advice = ("drive each signal from exactly one always block or assign "
                      "(an RTL change, so it is left to you)")
        out.append(Proposal("a signal has more than one driver", advice=advice))

    m = re.search(r"No latch inferred for signal `([^']+)'", text)
    if m:
        out.append(Proposal(
            "an always_latch block does not describe a latch",
            advice="use always_comb if you meant plain logic, or leave a path where the signal "
                   "keeps its value if you meant a latch (an RTL change, so it is left to you)"))

    if "PDN-0108" in text:
        spacing = {k: REMOVED for k in ("PDN_VSPACING", "PDN_HSPACING") if k in design.config}
        out.append(Proposal("power-grid spacing is below the process minimum", spacing,
                            "" if spacing else "raise the spacing in your power-grid settings"))

    if "setup_violation" in kinds:
        period = design.config.get("CLOCK_PERIOD")
        worst = re.search(r"worst setup slack (-[\d.]+)", text)
        need = f"; this run suggests about {float(period) - float(worst.group(1)):.1f} ns" \
            if period and worst else ""
        out.append(Proposal(
            "logic is too slow for the clock target",
            advice=f"pipeline or simplify the critical path. A slower clock would hide this, "
                   f"not fix it, so it is not done for you{need}"))

    return out
