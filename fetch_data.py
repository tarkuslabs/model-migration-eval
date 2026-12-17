"""Download a fixed sample of RAGBench (emanual, techqa) test questions to data/*.jsonl.

Only fields needed for the eval are kept: id, question, documents, reference response.
Deterministic: first N rows of the test split.
"""
import json, os, sys, urllib.request

N = int(sys.argv[1]) if len(sys.argv) > 1 else 100
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data")
os.makedirs(OUT, exist_ok=True)

for config in ("emanual", "techqa"):
    # RAGBench stores several model responses per question under the same id -> dedupe by id.
    rows, seen = [], set()
    for split in ("test", "validation"):
      offset = 0
      while len(rows) < N:
        url = ("https://datasets-server.huggingface.co/rows?dataset=galileo-ai/ragbench"
               f"&config={config}&split={split}&offset={offset}&length=100")
        with urllib.request.urlopen(url, timeout=60) as r:
            batch = json.load(r)["rows"]
        if not batch:
            break
        offset += len(batch)
        for item in batch:
            row = item["row"]
            if row["id"] in seen or len(rows) >= N:
                continue
            seen.add(row["id"])
            rows.append({
                "id": f"{config}-{row['id']}",
                "dataset": config,
                "question": row["question"].strip(),
                "documents": row["documents"],
                "reference": row["response"],
            })
    path = os.path.join(OUT, f"{config}.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    chars = sum(len(d) for row in rows for d in row["documents"])
    print(f"{config}: {len(rows)} rows, ~{chars // 4} doc tokens total -> {path}")
