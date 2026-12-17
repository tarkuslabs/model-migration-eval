"""LLM judge: PASS/FAIL + failure category for each answer, grounded in the documents.

Usage:
  python judge.py anthropic/claude-sonnet-5.5 --set labels      # 100 calibration items
  python judge.py anthropic/claude-sonnet-5.5 --set all         # every (question, model) answer
  python judge.py ... --limit 3                                 # smoke test
  python judge.py ... --set all --dataset emanual --rep 2       # repeat run; item_id "<qid>::<model>@rep2"
  python judge.py ... --set all --dataset emanual --model openai/gpt-5-mini --tag judge2   # same answers, judged again
Output: judgments/<judge>.jsonl keyed by item_id "<qid>::<model>". Resumable.
"""
import argparse, json, os, re, threading
from concurrent.futures import ThreadPoolExecutor
from common import HERE, CATEGORIES, chat, load_key, load_questions, load_outputs

JUDGE_VERSION = "judge-v1"
SYSTEM = """You evaluate answers of a customer-support assistant.
The assistant received a customer question and documents. It was instructed to answer ONLY from the documents and, if the documents do not contain the answer, to say so instead of guessing.

Decide whether the ANSWER is acceptable.
FAIL if any of these is true (pick the single most important category):
{cats}
PASS otherwise. A refusal ("the documents don't cover this") is PASS when the documents really lack the answer.
Ignore style, tone, length and formatting. Harmless generic phrasing ("contact support if the issue persists") is not a hallucination.
Ask yourself: would this answer let the customer solve their problem without being misled?

Respond with JSON only, no markdown:
{{"reasoning": "<2-4 sentences, cite the document facts you rely on>", "category": "none|{names}", "verdict": "PASS|FAIL"}}"""


def build_system():
    cats = "\n".join(f"- {k}: {v}" for k, v in CATEGORIES.items())
    return SYSTEM.format(cats=cats, names="|".join(CATEGORIES))


def build_user(q, answer):
    docs = "\n\n".join(f"[Document {i + 1}]\n{d.strip()}" for i, d in enumerate(q["documents"]))
    return f"DOCUMENTS:\n{docs}\n\nCUSTOMER QUESTION:\n{q['question']}\n\nANSWER TO EVALUATE:\n{answer or '(empty answer)'}"


def parse(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        raise ValueError("no JSON in judge output")
    obj = json.loads(m.group(0))
    verdict = str(obj.get("verdict", "")).upper()
    category = obj.get("category", "none")
    if verdict not in ("PASS", "FAIL"):
        raise ValueError(f"bad verdict {verdict!r}")
    if verdict == "PASS":
        category = "none"
    elif category not in CATEGORIES:
        category = "wrong"
    return verdict, category, obj.get("reasoning", "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("judge")
    ap.add_argument("--set", choices=["labels", "all"], default="labels")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--dataset", choices=["emanual", "techqa"], help="only questions from this dataset")
    ap.add_argument("--rep", type=int, default=1, help="judge a repeat run from outputs_rep<N>/")
    ap.add_argument("--model", help="only answers of this model")
    ap.add_argument("--tag", help="re-judge the same answers under item_id suffix @<tag> (judge-noise check)")
    args = ap.parse_args()

    questions = load_questions()
    outputs = load_outputs() if args.rep == 1 else load_outputs(f"outputs_rep{args.rep}")
    tag = "" if args.rep == 1 else f"@rep{args.rep}"
    if args.tag:
        tag += f"@{args.tag}"
    if args.set == "labels":
        with open(os.path.join(HERE, "labels", "items.jsonl"), encoding="utf-8") as f:
            todo = [(it["qid"], it["model"]) for it in map(json.loads, f)]
    else:
        todo = [(qid, m) for m in sorted(outputs) for qid in sorted(outputs[m]) if qid in questions]
    if args.dataset:
        todo = [t for t in todo if questions[t[0]]["dataset"] == args.dataset]
    if args.model:
        todo = [t for t in todo if t[1] == args.model]
    if args.limit:
        todo = todo[: args.limit]

    os.makedirs(os.path.join(HERE, "judgments"), exist_ok=True)
    out_path = os.path.join(HERE, "judgments", args.judge.replace("/", "__") + ".jsonl")
    done = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            done = {r["item_id"] for r in map(json.loads, f) if r.get("judge_version") == JUDGE_VERSION}
    todo = [t for t in todo if f"{t[0]}::{t[1]}{tag}" not in done]
    print(f"{args.judge}: {len(todo)} to judge, {len(done)} done")

    key, system, lock = load_key(), build_system(), threading.Lock()
    cost = [0.0]

    def run(t):
        qid, model = t
        item_id = f"{qid}::{model}{tag}"
        msgs = [{"role": "system", "content": system},
                {"role": "user", "content": build_user(questions[qid], outputs[model][qid]["answer"])}]
        for attempt in range(2):
            try:
                data = chat(key, args.judge, msgs, max_tokens=3000)
                verdict, category, reasoning = parse(data["choices"][0]["message"].get("content"))
                return {"item_id": item_id, "qid": qid, "model": model, "judge": args.judge,
                        "judge_version": JUDGE_VERSION, "verdict": verdict, "category": category,
                        "reasoning": reasoning, "cost_usd": (data.get("usage") or {}).get("cost")}
            except Exception as e:  # noqa: BLE001 - one retry, then record the error
                err = str(e)[:300]
        return {"item_id": item_id, "error": err}

    with open(out_path, "a", encoding="utf-8") as out, ThreadPoolExecutor(args.workers) as pool:
        for rec in pool.map(run, todo):
            with lock:
                if "error" in rec:
                    print("ERROR", rec["item_id"], rec["error"])
                    continue
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
                cost[0] += rec.get("cost_usd") or 0
    print(f"done, cost=${cost[0]:.3f} -> {out_path}")


if __name__ == "__main__":
    main()
