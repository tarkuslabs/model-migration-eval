"""Run one model over data/*.jsonl via OpenRouter and save answers to outputs/<model>.jsonl.

Usage: python run_model.py openai/gpt-5-mini [--limit 5] [--workers 8] [--dataset emanual] [--rep 2]
--rep N (N>1) writes a repeat run to outputs_rep<N>/ to measure run-to-run noise.
Resumable: ids already present in the output file are skipped.
The prompt is versioned (PROMPT_VERSION) so every model gets exactly the same input.
"""
import argparse, json, os, threading, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
PROMPT_VERSION = "support-rag-v1"
SYSTEM = (
    "You are a customer support assistant for a product company. "
    "Answer the customer's question using only the provided documents. "
    "If the documents do not contain the answer, say so plainly and do not guess. "
    "Be concise and give concrete steps when the question asks how to do something."
)


def load_key():
    """OPENROUTER_API_KEY from the environment, else from a local .env file."""
    if os.environ.get("OPENROUTER_API_KEY"):
        return os.environ["OPENROUTER_API_KEY"].strip()
    path = os.path.join(HERE, ".env")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.startswith("OPENROUTER_API_KEY="):
                    return line.split("=", 1)[1].strip()
    raise SystemExit("Set OPENROUTER_API_KEY (environment variable or .env)")


def build_user(row):
    docs = "\n\n".join(f"[Document {i + 1}]\n{d.strip()}" for i, d in enumerate(row["documents"]))
    return f"Documents:\n{docs}\n\nCustomer question: {row['question']}"


def call(key, model, row, retries=4):
    body = json.dumps({
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM},
                     {"role": "user", "content": build_user(row)}],
        "max_tokens": 4000,
        "usage": {"include": True},
    }).encode()
    for attempt in range(retries):
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions", data=body,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                     "X-Title": "evals-prototype"})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.load(r)
            latency = time.time() - t0
            if "error" in data:
                raise RuntimeError(str(data["error"])[:300])
            choice = data["choices"][0]
            usage = data.get("usage", {})
            return {
                "id": row["id"], "model": model, "served_model": data.get("model"),
                "provider": data.get("provider"), "prompt_version": PROMPT_VERSION,
                "answer": (choice["message"].get("content") or "").strip(),
                "finish_reason": choice.get("finish_reason"),
                "latency_s": round(latency, 2),
                "prompt_tokens": usage.get("prompt_tokens"),
                "completion_tokens": usage.get("completion_tokens"),
                "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens"),
                "cost_usd": usage.get("cost"),
                "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, RuntimeError) as e:
            msg = e.read().decode()[:300] if isinstance(e, urllib.error.HTTPError) else str(e)[:300]
            if attempt == retries - 1:
                return {"id": row["id"], "model": model, "error": msg}
            # new OpenRouter accounts: 20 requests/min per model -> wait out the window on 429
            rate_limited = isinstance(e, urllib.error.HTTPError) and e.code == 429 or "429" in msg
            time.sleep(30 if rate_limited else 5 * (attempt + 1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model")
    ap.add_argument("--limit", type=int, default=0, help="per dataset; 0 = all")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--dataset", choices=["emanual", "techqa"])
    ap.add_argument("--rep", type=int, default=1, help="repeat-run number; >1 goes to outputs_rep<N>/")
    args = ap.parse_args()

    rows = []
    for name in ([args.dataset] if args.dataset else ["emanual", "techqa"]):
        with open(os.path.join(HERE, "data", f"{name}.jsonl"), encoding="utf-8") as f:
            part = [json.loads(l) for l in f]
        rows += part[: args.limit] if args.limit else part

    out_dir = os.path.join(HERE, "outputs" if args.rep == 1 else f"outputs_rep{args.rep}")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, args.model.replace("/", "__") + ".jsonl")
    done = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                if "error" not in rec:
                    done.add(rec["id"])
    todo = [r for r in rows if r["id"] not in done]
    print(f"{args.model}: {len(todo)} to run, {len(done)} already done")

    key = load_key()
    lock = threading.Lock()
    stats = {"ok": 0, "err": 0, "cost": 0.0}
    with open(out_path, "a", encoding="utf-8") as out, ThreadPoolExecutor(args.workers) as pool:
        for rec in pool.map(lambda r: call(key, args.model, r), todo):
            with lock:
                if "error" in rec:
                    stats["err"] += 1
                    print("ERROR", rec["id"], rec["error"])
                    continue
                out.write(json.dumps(rec, ensure_ascii=False) + "\n")
                out.flush()
                stats["ok"] += 1
                stats["cost"] += rec.get("cost_usd") or 0
    print(f"done: ok={stats['ok']} err={stats['err']} cost=${stats['cost']:.4f} -> {out_path}")


if __name__ == "__main__":
    main()
