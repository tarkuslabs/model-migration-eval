"""Judge vs human agreement on the calibration set.

Usage: python agreement.py [--show-disagreements]
Reports, per judge: agreement on PASS/FAIL, Cohen's kappa, TPR (judge catches human FAILs),
TNR (judge passes human PASSes), and category agreement on items both marked FAIL.
"""
import glob, json, os, sys
from common import HERE

with open(os.path.join(HERE, "labels", "human.json"), encoding="utf-8") as f:
    human = json.load(f)
print(f"human labels: {len(human)}  (FAIL {sum(v['verdict'] == 'FAIL' for v in human.values())})")

# Stratified sample (make_queue.py): weight each labeled item by stratum_size / labeled_in_stratum,
# so the numbers estimate agreement on the full 100-item calibration set. Without queue.json: weight 1.
weight = {k: 1.0 for k in human}
qpath = os.path.join(HERE, "labels", "queue.json")
if os.path.exists(qpath):
    with open(qpath, encoding="utf-8") as f:
        q = json.load(f)
    labeled_in = {s: sum(q["strata"].get(k) == s for k in human) for s in q["sizes"]}
    weight = {k: q["sizes"][q["strata"][k]] / labeled_in[q["strata"][k]] for k in human if k in q["strata"]}
    human = {k: v for k, v in human.items() if k in weight}
    print("strata labeled:", labeled_in, "of", q["sizes"], "-> results re-weighted to the full set")

for path in sorted(glob.glob(os.path.join(HERE, "judgments", "*.jsonl"))):
    with open(path, encoding="utf-8") as f:
        judge = {r["item_id"]: r for r in map(json.loads, f) if "error" not in r}
    common = [k for k in human if k in judge]
    if not common:
        continue
    def w(cond):
        return sum(weight[k] for k in common if cond(k))
    tp = w(lambda k: human[k]["verdict"] == "FAIL" and judge[k]["verdict"] == "FAIL")
    tn = w(lambda k: human[k]["verdict"] == "PASS" and judge[k]["verdict"] == "PASS")
    fp = w(lambda k: human[k]["verdict"] == "PASS" and judge[k]["verdict"] == "FAIL")
    fn = w(lambda k: human[k]["verdict"] == "FAIL" and judge[k]["verdict"] == "PASS")
    n = tp + tn + fp + fn
    agree = (tp + tn) / n
    p_h_fail, p_j_fail = (tp + fn) / n, (tp + fp) / n
    pe = p_h_fail * p_j_fail + (1 - p_h_fail) * (1 - p_j_fail)
    kappa = (agree - pe) / (1 - pe) if pe < 1 else float("nan")
    tpr = tp / (tp + fn) if tp + fn else float("nan")
    tnr = tn / (tn + fp) if tn + fp else float("nan")
    cat_agree = sum(human[k].get("category") == judge[k]["category"] for k in common
                    if human[k]["verdict"] == judge[k]["verdict"] == "FAIL")
    cost = sum(judge[k].get("cost_usd") or 0 for k in common)
    name = os.path.basename(path)[:-6].replace("__", "/")
    raw = sum(human[k]["verdict"] == judge[k]["verdict"] for k in common) / len(common)
    print(f"\n{name}: labeled={len(common)} weighted agreement={agree:.0%} (raw {raw:.0%}) kappa={kappa:.2f} "
          f"TPR(catches fails)={tpr:.0%} TNR(passes passes)={tnr:.0%} "
          f"category match on shared FAILs={cat_agree}  cost=${cost:.3f}")
    print(f"  weighted confusion: human FAIL→judge FAIL {tp:.0f}, FAIL→PASS {fn:.0f}, PASS→FAIL {fp:.0f}, PASS→PASS {tn:.0f}")
    if "--show-disagreements" in sys.argv:
        for k in common:
            if human[k]["verdict"] != judge[k]["verdict"]:
                print(f"  - {k}: human {human[k]['verdict']}/{human[k].get('category')} "
                      f"({human[k].get('note', '')[:80]}) | judge {judge[k]['verdict']}/{judge[k]['category']}: "
                      f"{judge[k]['reasoning'][:160]}")
