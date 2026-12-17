"""Run-to-run noise: how many verdicts flip when the same model answers the same questions again.

Usage: python noise.py [--models openai/gpt-5-mini openai/gpt-6.1-terra] [--rep 2] [--dataset emanual]
Needs: run_model.py --rep 2 and judge.py --rep 2 for the same models.
Noise includes both the model's sampling and the judge's own variance - exactly what a re-run would show.
"""
import argparse, itertools, json, math, os
from common import HERE, load_questions

ap = argparse.ArgumentParser()
ap.add_argument("--judge", default="anthropic/claude-sonnet-5.5")
ap.add_argument("--models", nargs="+", default=["openai/gpt-5-mini", "openai/gpt-6.1-terra"])
ap.add_argument("--rep", type=int, default=2)
ap.add_argument("--dataset", default="emanual")
args = ap.parse_args()

questions = load_questions()
with open(os.path.join(HERE, "judgments", args.judge.replace("/", "__") + ".jsonl"), encoding="utf-8") as f:
    j = {r["item_id"]: r["verdict"] for r in map(json.loads, f) if "error" not in r}
qids = sorted(q for q in questions if questions[q]["dataset"] == args.dataset)
runs = {}  # (model, rep) -> {qid: verdict}
for m in args.models:
    for rep, tag in ((1, ""), (args.rep, f"@rep{args.rep}")):
        runs[(m, rep)] = {q: j[f"{q}::{m}{tag}"] for q in qids if f"{q}::{m}{tag}" in j}


def sign_p(a, b):
    """two-sided exact sign test for a vs b discordant pairs"""
    n, k = a + b, min(a, b)
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


print(f"judge={args.judge} dataset={args.dataset}\n")
print("Same model, run 1 vs run 2 (pure noise):")
for m in args.models:
    a, b = runs[(m, 1)], runs[(m, args.rep)]
    common = [q for q in a if q in b]
    flips = [q for q in common if a[q] != b[q]]
    pa = sum(a[q] == "PASS" for q in common) / len(common)
    pb = sum(b[q] == "PASS" for q in common) / len(common)
    print(f"  {m:28} n={len(common)} pass {pa:.0%} -> {pb:.0%}  verdict flips {len(flips)}  {flips}")

print("\nModel vs model, every run pairing (broke / fixed vs first model, sign test p):")
base, cand = args.models[0], args.models[1]
for rb, rc in itertools.product((1, args.rep), repeat=2):
    a, b = runs[(base, rb)], runs[(cand, rc)]
    common = [q for q in a if q in b]
    broke = sum(a[q] == "PASS" and b[q] == "FAIL" for q in common)
    fixed = sum(a[q] == "FAIL" and b[q] == "PASS" for q in common)
    print(f"  {base} run{rb} vs {cand} run{rc}: broke {broke} / fixed {fixed}  p={sign_p(broke, fixed):.3f}")

# questions where the difference is stable: base failed in both runs, candidate passed in both (and vice versa)
a1, a2, b1, b2 = (runs[(base, 1)], runs[(base, args.rep)], runs[(cand, 1)], runs[(cand, args.rep)])
common = [q for q in qids if all(q in r for r in (a1, a2, b1, b2))]
stable_fix = [q for q in common if a1[q] == a2[q] == "FAIL" and b1[q] == b2[q] == "PASS"]
stable_broke = [q for q in common if a1[q] == a2[q] == "PASS" and b1[q] == b2[q] == "FAIL"]
print(f"\nStable in both runs: {cand} fixed {len(stable_fix)}, broke {len(stable_broke)}  p={sign_p(len(stable_broke), len(stable_fix)):.3f}")
