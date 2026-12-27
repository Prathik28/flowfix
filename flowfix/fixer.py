"""Try a proposal on a copy of the design and check the result by re-running."""
import json
import shutil

from . import excerpt, guard, llm
from .design import Design
from .parser import summarize
from .rules import propose
from .runner import run

MUST_BE_ZERO = ("magic__drc_error__count", "klayout__drc_error__count",
                "route__drc_errors", "design__lvs_error__count")


def _metrics(run_dir):
    path = run_dir / "final" / "metrics.json"
    return json.loads(path.read_text()) if path.is_file() else {}


def unmet(summary, metrics):
    """Why a re-run does not count as fixed. An empty list means it does."""
    why = [p["text"] for p in summary["problems"]]
    for key in MUST_BE_ZERO:
        if metrics.get(key) != 0:
            why.append(f"{key} is {metrics.get(key)}, not 0")
    for key in ("timing__setup__ws", "timing__hold__ws"):
        ws = metrics.get(key)
        if ws is None or not 0 <= ws < 1e30:
            why.append(f"{key} is {ws}")
    return why


def _try(design, before_dir, changes, apply, accept_tradeoffs):
    """Guard the changes, re-run on a copy, and write them only if confirmed."""
    result = {"changes": {k: ("(removed)" if v is None else v) for k, v in changes.items()},
              "applied": False}
    rejected, result["tradeoffs"] = guard.review(design, changes)
    if rejected:
        result.update(verdict="rejected", rejected=rejected)
        return result

    work = design.dir / ".flowfix"
    shutil.rmtree(work, ignore_errors=True)
    shutil.copytree(design.dir, work, ignore=shutil.ignore_patterns("runs", ".flowfix"))
    new_config = guard.apply(design.config, changes)
    (work / "config.json").write_text(json.dumps(new_config, indent=2) + "\n")

    after_dir = run(work, "try")[1]
    after = summarize(after_dir)
    metrics = _metrics(after_dir)
    why = unmet(after, metrics)
    result["after"] = after["status"]
    result["evidence"] = str(after_dir)
    old_area = _metrics(before_dir).get("design__die__area")
    if old_area and metrics.get("design__die__area"):
        result["die_area"] = [old_area, metrics["design__die__area"]]
    result["verdict"] = "not fixed" if why else "fixed (confirmed by re-run)"
    if why:
        result["why"] = why
    elif apply and (not result["tradeoffs"] or accept_tradeoffs):
        shutil.copy(design.config_path, design.dir / "config.json.bak")
        design.config_path.write_text(json.dumps(new_config, indent=2) + "\n")
        result["applied"] = True
    return result


def fix(design_dir, tag, accept_tradeoffs=False, apply=False,
        use_llm=False, model=llm.MODEL):
    """Rules first. The model is asked once, and only if they did not fix it."""
    design = Design(design_dir)
    before_dir = design.dir / "runs" / tag
    if not before_dir.is_dir():
        run(design.dir, tag)
    before = summarize(before_dir)
    proposals = propose(design, before)

    changes = {}
    for p in proposals:
        changes.update(p.changes)
    result = {"before": before["status"],
              "diagnosis": [{"cause": p.cause, "advice": p.advice} for p in proposals],
              "changes": {}, "applied": False}
    if before["status"] == "passed":
        result["verdict"] = "nothing to fix"
        return result
    if changes:
        result.update(_try(design, before_dir, changes, apply, accept_tradeoffs))
    else:
        result["verdict"] = "no automatic fix"
        result["problems"] = before["problems"]

    if not use_llm or result["verdict"].startswith("fixed"):
        return result
    try:
        proposal, usage = llm.diagnose(excerpt.build(design, before_dir, before), model)
    except llm.LLMError as e:
        result["llm"] = {"error": str(e)}
        return result
    answer = {"cause": proposal.cause, "advice": proposal.advice, "usage": usage}
    if proposal.changes:
        answer.update(_try(design, before_dir, proposal.changes, apply, accept_tradeoffs))
        result["verdict"] = answer["verdict"]
        result["applied"] = answer["applied"]
    result["llm"] = answer
    return result


def dry_run(design_dir, tag, model=llm.MODEL):
    """The exact request --llm would send, without sending it."""
    design = Design(design_dir)
    run_dir = design.dir / "runs" / tag
    if not run_dir.is_dir():
        raise SystemExit(f"no run at {run_dir}; make it with: flowfix run")
    return llm.request(excerpt.build(design, run_dir, summarize(run_dir)), model)
