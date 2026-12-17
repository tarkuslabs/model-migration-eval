"""Migration report numbers from the judge: pass rate per model + paired regressions vs a baseline.

Usage: python report.py [--judge anthropic/claude-sonnet-5.5] [--dataset emanual] [--baseline openai/gpt-5-mini]
Pass rate has a 95% Wilson interval. "Regressions" = questions the baseline passed and the candidate failed;
"fixes" = the reverse. Paired counts are what a migrating team actually cares about.
"""
import argparse, collections, json, math, os
from common import HERE, load_questions, load_outputs


def wilson(k, n, z=1.96):
    if n == 0:
        return (0, 0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


ap = argparse.ArgumentParser()
ap.add_argument("--judge", default="anthropic/claude-sonnet-5.5")
ap.add_argument("--dataset", default="emanual")
ap.add_argument("--baseline", default="openai/gpt-5-mini")
ap.add_argument("--examples", type=int, default=0, help="print N regression examples per model")
ap.add_argument("--rep", type=int, default=2, help="repeat run to combine with run 1 (0 = skip the stability table)")
ap.add_argument("--boot", type=int, default=10000, help="bootstrap resamples for the difference interval")
args = ap.parse_args()

questions, outputs = load_questions(), load_outputs()
with open(os.path.join(HERE, "judgments", args.judge.replace("/", "__") + ".jsonl"), encoding="utf-8") as f:
    j = {r["item_id"]: r for r in map(json.loads, f) if "error" not in r}
qids = sorted(q for q in questions if questions[q]["dataset"] == args.dataset)


def verdicts(model, tag=""):
    return {q: j[f"{q}::{model}{tag}"] for q in qids if f"{q}::{model}{tag}" in j}


base = verdicts(args.baseline)
print(f"judge={args.judge} dataset={args.dataset} baseline={args.baseline} questions={len(qids)}\n")
print(f"{'model':32} {'n':>4} {'pass':>6} {'95% CI':>13} {'$/1k q':>7}  {'regr':>4} {'fix':>4}  fail categories")
rows = []
for model in sorted(outputs):
    v = verdicts(model)
    n = len(v)
    if not n:
        continue
    k = sum(r["verdict"] == "PASS" for r in v.values())
    lo, hi = wilson(k, n)
    cats = collections.Counter(r["category"] for r in v.values() if r["verdict"] == "FAIL")
    cost = sum(outputs[model][q].get("cost_usd") or 0 for q in v) / n * 1000
    common = [q for q in v if q in base]
    regr = [q for q in common if base[q]["verdict"] == "PASS" and v[q]["verdict"] == "FAIL"]
    fix = [q for q in common if base[q]["verdict"] == "FAIL" and v[q]["verdict"] == "PASS"]
    rows.append((model, regr))
    print(f"{model:32} {n:>4} {k / n:>6.0%} {f'{lo:.0%}–{hi:.0%}':>13} {cost:>7.2f}  "
          f"{len(regr) if model != args.baseline else '-':>4} {len(fix) if model != args.baseline else '-':>4}  "
          + ", ".join(f"{c} {m}" for c, m in cats.most_common()))

if args.examples:
    for model, regr in rows:
        if model == args.baseline or not regr:
            continue
        print(f"\n=== {model}: regressions vs {args.baseline} ===")
        for q in regr[: args.examples]:
            r = j[f"{q}::{model}"]
            print(f"- {q} [{r['category']}] Q: {questions[q]['question'][:90]}")
            print(f"    judge: {r['reasoning'][:220]}")


def stability_table():
    """Both runs combined: per-question pass share (0, 0.5, 1), paired bootstrap CI for the difference
    vs baseline, and regressions/fixes that repeat in both runs of both models."""
    import random
    tag = f"@rep{args.rep}"
    rb = [verdicts(args.baseline), verdicts(args.baseline, tag)]
    if not rb[1]:
        return
    rng = random.Random(42)
    print(f"\nBoth runs (run 1 + rep{args.rep}), difference vs {args.baseline} with 95% paired bootstrap CI over questions;")
    print("stable = same verdict in both runs of both models.\n")
    print(f"{'model':32} {'n':>4} {'run1':>5} {'run2':>5} {'flips':>5} {'diff':>6} {'95% CI':>15}  {'stable broke/fixed':>18}")
    for model in sorted(outputs):
        rc = [verdicts(model), verdicts(model, tag)]
        common = [q for q in qids if all(q in r for r in rb + rc)]
        if not common or not rc[1]:
            continue
        ok = lambda r, q: r[q]["verdict"] == "PASS"
        share = lambda runs, q: (ok(runs[0], q) + ok(runs[1], q)) / 2
        d = [share(rc, q) - share(rb, q) for q in common]
        n = len(common)
        boots = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(args.boot))
        lo, hi = boots[int(0.025 * args.boot)], boots[int(0.975 * args.boot) - 1]
        p1 = sum(ok(rc[0], q) for q in common) / n
        p2 = sum(ok(rc[1], q) for q in common) / n
        flips = sum(ok(rc[0], q) != ok(rc[1], q) for q in common)
        broke = sum(share(rb, q) == 1 and share(rc, q) == 0 for q in common)
        fixed = sum(share(rb, q) == 0 and share(rc, q) == 1 for q in common)
        bf = "-" if model == args.baseline else f"{broke} / {fixed}"
        diff = "-" if model == args.baseline else f"{sum(d) / n:+.0%}"
        ci = "-" if model == args.baseline else f"{lo:+.0%} to {hi:+.0%}"
        print(f"{model:32} {n:>4} {p1:>5.0%} {p2:>5.0%} {flips:>5} {diff:>6} {ci:>15}  {bf:>18}")


if args.rep:
    stability_table()
