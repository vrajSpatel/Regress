"""python -m regress run | compare | gate | agreement"""

import argparse
import json
import sys
from pathlib import Path

from bot.agent import CURRENT
from regress.agreement import agreement
from regress.cases import load_cases
from regress.compare import flipped, write_report
from regress.runner import cost, estimate, run_suite

RESULTS = Path("results")


def load(name):
    path = Path(name) if name.endswith(".json") else RESULTS / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def run(args):
    cases = load_cases(smoke=args.smoke)
    tokens_in, tokens_out, dollars = estimate(cases, args.prompt, args.runs)
    print(f"{len(cases)} cases x {args.runs} runs: about {tokens_in + tokens_out:,} tokens, ${dollars:.2f}")
    if dollars and not args.yes and input("Continue? [y/N] ").lower() != "y":
        sys.exit("Stopped")

    result = run_suite(cases, args.prompt, args.runs, args.judge, args.seed)
    for case in result["cases"]:
        problems = sorted({problem for r in case["runs"] for problem in r["problems"]})
        print(f"{'ok  ' if case['ok'] else 'FAIL'} {case['passed']}/{args.runs} {case['id']}  {'; '.join(problems)}")
    print(f"Pass rate {result['pass_rate']}%, cost ${cost(result['tokens_in'], result['tokens_out']):.2f}")

    out = Path(args.out) if args.out else RESULTS / f"{Path(args.prompt).stem}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1), encoding="utf-8")


def compare(args):
    write_report(load(args.old), load(args.new), args.out)
    print(f"Wrote {args.out}")


def gate(args):
    old, new = load(args.old), load(args.new)
    drop = round(old["pass_rate"] - new["pass_rate"], 1)
    broken, _ = flipped(old, new)
    print(f"Pass rate {old['pass_rate']}% -> {new['pass_rate']}%. Broken: {', '.join(broken) or 'none'}")
    if drop > args.max_drop:
        sys.exit(f"BLOCKED: the pass rate dropped {drop} points, the limit is {args.max_drop}")
    if len(broken) > args.max_broken:
        sys.exit(f"BLOCKED: cases that always passed and now fail: {len(broken)}, the limit is {args.max_broken}")


def show_agreement(args):
    human = json.loads(Path("labels.json").read_text(encoding="utf-8"))
    print(f"{'criterion':14}{'labels':>7}{'same':>7}{'kappa':>7}")
    for name, count, same, k in agreement(human, load(args.result)):
        print(f"{name:14}{count:>7}{same:>6}%{k:>7}")


parser = argparse.ArgumentParser(prog="regress")
commands = parser.add_subparsers(required=True)

p = commands.add_parser("run", help="run the conversations against one prompt")
p.add_argument("prompt", nargs="?", default=CURRENT, help="a version in bot/prompts, or a path to a .txt file")
p.add_argument("--runs", type=int, default=3)
p.add_argument("--smoke", action="store_true", help="only the short set used on pull requests")
p.add_argument("--judge", action="store_true", help="also score the first run of each case with the judge")
p.add_argument("--seed", type=int, default=0, help="start from another seed to get different answers")
p.add_argument("--yes", action="store_true", help="don't ask before spending money")
p.add_argument("--out")
p.set_defaults(func=run)

p = commands.add_parser("compare", help="write an HTML report about two results")
p.add_argument("old")
p.add_argument("new")
p.add_argument("--out", default="results/report.html")
p.set_defaults(func=compare)

p = commands.add_parser("gate", help="fail when the new result is much worse")
p.add_argument("old")
p.add_argument("new")
p.add_argument("--max-drop", type=float, default=10)
p.add_argument("--max-broken", type=int, default=0)
p.set_defaults(func=gate)

p = commands.add_parser("agreement", help="compare the judge with labels.json")
p.add_argument("result")
p.set_defaults(func=show_agreement)

args = parser.parse_args()
args.func(args)
