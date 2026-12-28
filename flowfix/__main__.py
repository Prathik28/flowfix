import argparse
import json

from .check import check, report
from .compare import compare, table
from .fixer import dry_run, fix
from .llm import MODEL
from .parser import summarize
from .runner import run


def main():
    ap = argparse.ArgumentParser(prog="flowfix")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the flow on a design directory")
    r.add_argument("design_dir")
    r.add_argument("--tag", default="flowfix")
    s = sub.add_parser("summarize", help="summarise an existing run directory")
    s.add_argument("run_dir")
    f = sub.add_parser("fix", help="propose a fix and confirm it by re-running")
    f.add_argument("design_dir")
    f.add_argument("--tag", default="flowfix", help="run to diagnose; made if missing")
    f.add_argument("--apply", action="store_true", help="write a confirmed fix to config.json")
    f.add_argument("--accept-tradeoffs", action="store_true",
                   help="allow --apply to change area or shape")
    f.add_argument("--llm", action="store_true",
                   help="if the rules do not fix it, ask a local Ollama model")
    f.add_argument("--dry-run", action="store_true", help="print what --llm would send, and stop")
    f.add_argument("--model", default=MODEL, help="local Ollama model name")
    c = sub.add_parser("check", help="can a finished run be trusted?")
    c.add_argument("run_dir")
    c.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    c.add_argument("--json", action="store_true")
    c.add_argument("--info", help="info.yaml with the claimed clock_hz")
    m = sub.add_parser("compare", help="what changed between two runs")
    m.add_argument("old_run")
    m.add_argument("new_run")
    args = ap.parse_args()
    if args.cmd == "check":
        result = check(args.run_dir, args.info)
        print(json.dumps(result, indent=2) if args.json else report(result))
        bad = ("fail", "warn") if args.strict else ("fail",)
        raise SystemExit(1 if result["verdict"] in bad else 0)
    if args.cmd == "compare":
        print(table(compare(args.old_run, args.new_run)))
        return
    if args.cmd == "fix":
        if args.dry_run:
            sent = dry_run(args.design_dir, args.tag, args.model)
            print(sent["messages"][0]["content"], sent["messages"][1]["content"], sep="\n\n")
            print(f"\n[not sent: {args.model}, about {sum(len(m['content']) for m in sent['messages']) // 4} "
                  "input tokens]")
            return
        result = fix(args.design_dir, args.tag, args.accept_tradeoffs, args.apply,
                     args.llm, args.model)
        print(json.dumps(result, indent=2))
        raise SystemExit(0 if result["verdict"].startswith(("fixed", "nothing")) else 1)
    run_dir = run(args.design_dir, args.tag)[1] if args.cmd == "run" else args.run_dir
    result = summarize(run_dir)
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["status"].startswith("passed") else 1)


if __name__ == "__main__":
    main()
