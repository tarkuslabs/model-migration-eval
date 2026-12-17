"""Blind re-check of the judge on fresh answers, with Russian translations for the human labeler.

Usage:
  python recheck.py make [--n-fail 8 --n-pass 12]   # pick fresh emanual answers -> labels/recheck_items.json
  python recheck.py translate                        # RU translation of question/docs/answer -> labels/recheck_ru.json
  python label_server.py --recheck                   # label blind (RU by default, E toggles the English original)
  python recheck.py score                            # judge vs human, re-weighted to all eligible answers

"Fresh" = questions never shown in the calibration set. Stratified by the judge's verdict
(FAILs are rare, so they are oversampled) and re-weighted back when scoring.
The translator is a different model from the judge so the translation can't nudge the human toward the judge.
"""
import json, os, random, re, sys
from concurrent.futures import ThreadPoolExecutor
from common import HERE, chat, load_key, load_questions, load_outputs

JUDGE = "anthropic/claude-sonnet-5.5"
TRANSLATOR = "openai/gpt-6.2-sol"
ITEMS = os.path.join(HERE, "labels", "recheck_items.json")
RU = os.path.join(HERE, "labels", "recheck_ru.json")
HUMAN = os.path.join(HERE, "labels", "human_recheck.json")


def judgments():
    with open(os.path.join(HERE, "judgments", JUDGE.replace("/", "__") + ".jsonl"), encoding="utf-8") as f:
        return {r["item_id"]: r for r in map(json.loads, f) if "error" not in r}


def make(n_fail, n_pass, seed=11):
    questions = load_questions()
    with open(os.path.join(HERE, "labels", "items.jsonl"), encoding="utf-8") as f:
        seen_q = {json.loads(l)["qid"] for l in f}
    j = judgments()
    pool = [r for r in j.values() if questions[r["qid"]]["dataset"] == "emanual" and r["qid"] not in seen_q]
    rnd = random.Random(seed)
    strata = {"FAIL": [r for r in pool if r["verdict"] == "FAIL"], "PASS": [r for r in pool if r["verdict"] == "PASS"]}
    picked = []
    for s, n in (("FAIL", n_fail), ("PASS", n_pass)):
        # one answer per question inside a stratum, so 20 items cover ~20 different questions
        rnd.shuffle(strata[s])
        used = {p["qid"] for p in picked}
        for r in strata[s]:
            if len([p for p in picked if p["stratum"] == s]) == n:
                break
            if r["qid"] not in used:
                picked.append({"item_id": r["item_id"], "qid": r["qid"], "model": r["model"],
                               "dataset": "emanual", "stratum": s})
                used.add(r["qid"])
    rnd.shuffle(picked)
    out = {"items": picked, "sizes": {s: len(v) for s, v in strata.items()}}
    with open(ITEMS, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"eligible: {out['sizes']} on {len({r['qid'] for r in pool})} fresh questions; picked {len(picked)} -> {ITEMS}")


TR_SYSTEM = """You translate customer-support test material from English into Russian for a human reviewer.
The reviewer will judge whether the ANSWER is faithful to the DOCUMENTS, so the translation must be exact:
- Translate faithfully. Do not fix, add, drop, merge or explain anything. Keep mistakes, omissions, garbled or broken text as they are.
- Keep menu paths, button names, setting names, on-screen labels, voice commands and product names in English exactly as written (e.g. Settings > Sound > Sound Output, "High Contrast on"). Do not translate them.
- Keep the same list structure, numbering and line breaks.
Return JSON only: {"question": "...", "documents": ["...", ...], "answer": "..."} with the same number of documents."""


def translate():
    with open(ITEMS, encoding="utf-8") as f:
        items = json.load(f)["items"]
    done = {}
    if os.path.exists(RU):
        with open(RU, encoding="utf-8") as f:
            done = json.load(f)
    todo = [it for it in items if it["item_id"] not in done]
    questions, outputs, key = load_questions(), load_outputs(), load_key()
    print(f"{len(todo)} to translate with {TRANSLATOR}")

    def run(it):
        q = questions[it["qid"]]
        src = {"question": q["question"], "documents": [d.strip() for d in q["documents"]],
               "answer": outputs[it["model"]][it["qid"]]["answer"] or ""}
        msgs = [{"role": "system", "content": TR_SYSTEM},
                {"role": "user", "content": json.dumps(src, ensure_ascii=False)}]
        for _ in range(2):
            try:
                data = chat(key, TRANSLATOR, msgs, max_tokens=8000)
                text = data["choices"][0]["message"].get("content") or ""
                obj = json.loads(re.search(r"\{.*\}", text, re.S).group(0))
                if len(obj.get("documents", [])) != len(src["documents"]):
                    raise ValueError("document count mismatch")
                obj["cost_usd"] = (data.get("usage") or {}).get("cost")
                return it["item_id"], obj
            except Exception as e:  # noqa: BLE001
                err = str(e)[:200]
        print("ERROR", it["item_id"], err)
        return it["item_id"], None

    cost = 0.0
    with ThreadPoolExecutor(3) as pool:
        for iid, obj in pool.map(run, todo):
            if obj:
                done[iid] = obj
                cost += obj.get("cost_usd") or 0
    with open(RU, "w", encoding="utf-8") as f:
        json.dump(done, f, ensure_ascii=False, indent=1)
    print(f"translated {len(done)}/{len(items)}, cost=${cost:.3f} -> {RU}")


def score():
    with open(ITEMS, encoding="utf-8") as f:
        meta = json.load(f)
    with open(HUMAN, encoding="utf-8") as f:
        human = json.load(f)
    j = judgments()
    stratum = {it["item_id"]: it["stratum"] for it in meta["items"]}
    lab = [k for k in human if k in stratum]
    n_in = {s: sum(stratum[k] == s for k in lab) for s in meta["sizes"]}
    w = {k: meta["sizes"][stratum[k]] / n_in[stratum[k]] for k in lab}
    agree_w = sum(w[k] for k in lab if human[k]["verdict"] == j[k]["verdict"]) / sum(w.values())
    raw = sum(human[k]["verdict"] == j[k]["verdict"] for k in lab) / len(lab)
    # judge FAIL precision / judge PASS precision: what a reader of the report actually relies on
    jf = [k for k in lab if j[k]["verdict"] == "FAIL"]
    jp = [k for k in lab if j[k]["verdict"] == "PASS"]
    print(f"labeled {len(lab)}/{len(meta['items'])}  per stratum {n_in}")
    print(f"weighted agreement {agree_w:.0%} (raw {raw:.0%})")
    if jf:
        print(f"judge FAIL confirmed by human: {sum(human[k]['verdict'] == 'FAIL' for k in jf)}/{len(jf)}")
    if jp:
        print(f"judge PASS confirmed by human: {sum(human[k]['verdict'] == 'PASS' for k in jp)}/{len(jp)}")
    for k in lab:
        if human[k]["verdict"] != j[k]["verdict"]:
            print(f"- {k}: human {human[k]['verdict']}/{human[k].get('category')} ({human[k].get('note', '')[:80]}) "
                  f"| judge {j[k]['verdict']}/{j[k]['category']}: {j[k]['reasoning'][:160]}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "make":
        a = sys.argv
        make(int(a[a.index("--n-fail") + 1]) if "--n-fail" in a else 8,
             int(a[a.index("--n-pass") + 1]) if "--n-pass" in a else 12)
    elif cmd == "translate":
        translate()
    elif cmd == "score":
        score()
    else:
        print(__doc__)
