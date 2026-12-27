"""Decides whether a proposed config change is acceptable.

It is an allowlist: a key not named here is rejected. That covers turning
checks off, editing constraint files or changing the sources."""

FREE = {"PL_TARGET_DENSITY_PCT", "FP_CORE_UTIL", "SYNTH_STRATEGY"}
TRADEOFF = {"FP_SIZING", "DIE_AREA"}  # allowed only if the user accepts the cost
DEFAULT_ONLY = {"PDN_VSPACING", "PDN_HSPACING"}  # may only go back to the default
REMOVED = None  # a change value meaning "delete this key"


def _tighter(old, new):
    try:
        return 0 < float(new) <= float(old)
    except (TypeError, ValueError):
        return False


def review(design, changes):
    """Returns (rejections, tradeoffs) as lists of text."""
    rejected, tradeoffs = [], []
    for key, new in changes.items():
        old = design.config.get(key)
        if key in FREE or (key in DEFAULT_ONLY and new is REMOVED):
            continue
        if key in TRADEOFF:
            tradeoffs.append(f"{key}: changes the chip area or shape")
        elif key == "DESIGN_NAME":
            if new not in design.modules():
                rejected.append(f"DESIGN_NAME: no module called {new!r} in the sources")
            elif old in design.modules():
                rejected.append(f"DESIGN_NAME: {old!r} exists; this would build a different module")
        elif key == "CLOCK_PORT":
            if new not in design.clocks():
                rejected.append(f"CLOCK_PORT: {new!r} is not a clock input of the design")
            elif old in design.clocks():
                rejected.append(f"CLOCK_PORT: {old!r} is already a real clock")
        elif key == "CLOCK_PERIOD":
            if not _tighter(old, new):
                rejected.append("CLOCK_PERIOD: loosening or removing the timing target is not a fix")
        else:
            rejected.append(f"{key}: not a setting a fix may change")
    return rejected, tradeoffs


def apply(config, changes):
    out = dict(config)
    for key, value in changes.items():
        if value is REMOVED:
            out.pop(key, None)
        else:
            out[key] = value
    return out
