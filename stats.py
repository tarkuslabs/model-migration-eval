"""Operational summary per model: cost, latency, answer length, cut-offs, empty answers.

Usage: python stats.py
Quality is judged separately (judge step); this covers what can be measured without a judge.
"""
import glob, json, os

HERE = os.path.dirname(os.path.abspath(__file__))
ids = set()
for name in ("emanual", "techqa"):
    with open(os.path.join(HERE, "data", f"{name}.jsonl"), encoding="utf-8") as f:
        ids |= {json.loads(l)["id"] for l in f}


def pct(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, int(len(values) * p))] if values else None


print(f"{'model':32} {'n':>4} {'cost$':>7} {'$/1k q':>7} {'p50 s':>6} {'p90 s':>6} {'words':>6} {'cut':>4} {'empty':>5} {'no-ans':>6}")
for path in sorted(glob.glob(os.path.join(HERE, "outputs", "*.jsonl"))):
    with open(path, encoding="utf-8") as f:
        rows = [r for r in map(json.loads, f) if r["id"] in ids and "error" not in r]
    if not rows:
        continue
    cost = sum(r.get("cost_usd") or 0 for r in rows)
    lat = [r["latency_s"] for r in rows]
    words = sorted(len(r["answer"].split()) for r in rows)
    cut = sum(r.get("finish_reason") not in ("stop", None) for r in rows)
    empty = sum(not r["answer"] for r in rows)
    # rough proxy for "documents don't contain the answer" refusals; real check is the judge
    no_ans = sum(any(k in r["answer"].lower() for k in (
        "do not contain", "don't contain", "does not contain", "not provided in", "do not specify",
        "don't specify", "not mentioned", "no information")) for r in rows)
    model = os.path.basename(path)[:-6].replace("__", "/")
    print(f"{model:32} {len(rows):>4} {cost:>7.3f} {cost / len(rows) * 1000:>7.2f} {pct(lat, .5):>6.1f} {pct(lat, .9):>6.1f} "
          f"{words[len(words) // 2]:>6} {cut:>4} {empty:>5} {no_ans:>6}")
