# gpt-5-mini, gpt-4o-mini and gpt-4.1-mini replacement eval: 10 models on a RAG support bot

OpenAI retired `gpt-5-mini` and `gpt-5-nano` on December 11, 2026. `gpt-4o-mini` and `gpt-4.1-mini` follow on January 14, 2027. This repo holds a small eval of what to switch a support bot to, with everything needed to re-run it: code, prompts, every model answer (two runs each) and every judge verdict.

**Write-up:** [tarkuslabs.com/report](https://tarkuslabs.com/report) (also in [REPORT.md](REPORT.md)).

## Results (100 questions from TV manuals, judge: claude-sonnet-5.5)

| model | pass, run 1 (95% CI) | run 2 | $ per 1k questions | vs gpt-5-mini (95% CI) |
|---|---|---|---|---|
| gpt-6.1-terra | 98% (93–99) | 99% | 1.13 | +7 (+3 to +12) |
| deepseek-v4.1-flash | 96% (90–98) | 97% | 0.09 | +5 (+1 to +10) |
| claude-haiku-5.5 | 94% (88–97) | 92% | 0.30 | +2 (−4 to +8) |
| gpt-6-luna | 94% (88–97) | 93% | 0.12 | +2 (−3 to +7) |
| gpt-5-mini *(retired, baseline)* | 90% (83–94) | 93% | 1.46 | — |
| gpt-4.1-mini *(until Jan 14)* | 86% (78–91) | 85% | 0.40 | −6 (−12 to 0) |
| gemini-3.5-flash-lite | 83% (74–89) | 83% | 0.41 | −8 (−16 to −2) |
| gemma-4-31b-it | 83% (74–89) | 86% | 0.10 | −7 (−14 to 0) |
| gpt-4o-mini *(until Jan 14)* | 76% (67–83) | 83% | 0.14 | −12 (−20 to −5) |
| gpt-5-nano *(retired)* | 74% (65–82) | 82% | 0.55 | −14 (−20 to −8) |

Differences are paired over questions with both runs pooled (bootstrap CI). Between two identical runs, 3–24 of 100 verdicts flipped per model, so a single run of 100 questions can't separate models that are a few points apart.

For the January 14 shutdown, OpenAI's named replacement is `gpt-6-luna`. On these questions it scored +14 points against gpt-4o-mini (+7 to +21) and +8 against gpt-4.1-mini (+2 to +14). To compare against one of them: `python report.py --baseline openai/gpt-4o-mini`.

## Setup

- **Task:** each question comes with 3 manual excerpts (fixed retrieval). The system prompt says to answer only from the documents and to say so when they don't contain the answer. Every model gets the same prompt (`support-rag-v1` in `run_model.py`) and `max_tokens` 4000.
- **Data:** the first 100 `emanual` questions from [RAGBench](https://huggingface.co/datasets/galileo-ai/ragbench) (Galileo, CC BY 4.0), in `data/`. `techqa` was downloaded but not used in the report.
- **Judge:** `anthropic/claude-sonnet-5.5` gives PASS/FAIL plus one failure category: hallucination, false_refusal, incomplete or wrong (see `common.py`). `openai/gpt-6.2-sol` was tested as a second judge and dropped because it was too strict.
- **Human calibration:** blind labels are in `labels/human_round1.json` (stratified sample) and `labels/human_recheck.json` (20 fresh answers). `labels/human.json` holds the labels after adjudication. The report explains the numbers.
- **Calls:** all through OpenRouter. Open-weight models were pinned to one provider, except DeepSeek (see the report).

## Re-run

Python 3.10+, standard library only.

```bash
export OPENROUTER_API_KEY=...            # or put OPENROUTER_API_KEY=... in .env
python run_model.py openai/gpt-6-luna --dataset emanual            # answers -> outputs/
python run_model.py openai/gpt-6-luna --dataset emanual --rep 2    # repeat run -> outputs_rep2/
python judge.py anthropic/claude-sonnet-5.5 --set all --dataset emanual --model openai/gpt-6-luna
python judge.py anthropic/claude-sonnet-5.5 --set all --dataset emanual --model openai/gpt-6-luna --rep 2
python report.py                          # pass rates, cost, regressions, two-run stability
python agreement.py                       # judge vs human labels
python recheck.py score                   # second blind check
```

Running one model twice and judging both runs cost about $1 in December 2026. Scripts can be resumed: ids already in an output file are skipped. `report.py` works on the committed outputs with no API key.

## Run it on your own questions

Public benchmarks aren't your traffic. Send 50–200 real questions with the documents your bot retrieves, and Tarkus Labs runs the same comparison on them: [tarkuslabs.com](https://tarkuslabs.com/#reserve) · hello@tarkuslabs.com

## License

Code: MIT. Data in `data/` is from RAGBench, CC BY 4.0. Model answers, judgments and labels are CC BY 4.0, © Tarkus Labs.
