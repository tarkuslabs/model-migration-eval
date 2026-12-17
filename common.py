"""Shared helpers: data loading, OpenRouter calls, failure taxonomy."""
import json, os, time, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
DATASETS = ("emanual", "techqa")

# One taxonomy for human labels and the judge: keep them identical.
CATEGORIES = {
    "hallucination": "states a fact, step, setting or number that the documents do not support",
    "false_refusal": "says the documents lack the answer (or refuses) although the documents do answer the question fully or substantially",
    "incomplete": "misses a step or condition from the documents that the customer needs to succeed, or answers only part of a multi-part question",
    "wrong": "misreads the question or the documents, answers a different question, or gives incorrect instructions",
}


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


def load_questions():
    rows = {}
    for name in DATASETS:
        with open(os.path.join(HERE, "data", f"{name}.jsonl"), encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                rows[r["id"]] = r
    return rows


def load_outputs(subdir="outputs"):
    """{model: {question_id: record}} for every <subdir>/*.jsonl, errors skipped.
    Repeat runs live in outputs_rep<N>/ so they never mix with the main comparison."""
    out = {}
    if not os.path.isdir(os.path.join(HERE, subdir)):
        return out
    for fn in sorted(os.listdir(os.path.join(HERE, subdir))):
        if not fn.endswith(".jsonl"):
            continue
        model = fn[:-6].replace("__", "/")
        with open(os.path.join(HERE, subdir, fn), encoding="utf-8") as f:
            out[model] = {r["id"]: r for r in map(json.loads, f) if "error" not in r}
    return out


def chat(key, model, messages, max_tokens=2000, retries=5):
    body = json.dumps({"model": model, "messages": messages, "max_tokens": max_tokens,
                       "usage": {"include": True}}).encode()
    for attempt in range(retries):
        req = urllib.request.Request(
            "https://openrouter.ai/api/v1/chat/completions", data=body,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                     "X-Title": "evals-prototype"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                data = json.load(r)
            if "error" in data:
                raise RuntimeError(str(data["error"])[:300])
            return data
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, RuntimeError) as e:
            msg = e.read().decode()[:300] if isinstance(e, urllib.error.HTTPError) else str(e)[:300]
            if attempt == retries - 1:
                raise RuntimeError(msg)
            rate_limited = (isinstance(e, urllib.error.HTTPError) and e.code == 429) or "429" in msg
            time.sleep(30 if rate_limited else 5 * (attempt + 1))
