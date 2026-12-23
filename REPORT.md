# gpt-5-mini was retired on December 11. We tested 6 replacements on a support bot.

*Tarkus Labs · data from 2026-12-02, repeat runs 2026-12-09, DeepSeek added 2026-12-15, gpt-4o-mini and gpt-4.1-mini added 2026-12-23*

OpenAI retired `gpt-5`, `gpt-5-mini` and `gpt-5-nano` on **December 11, 2026**. If your support bot or RAG feature ran on mini or nano, it now runs on something else — the model you picked, a fallback, or a provider default. The price list won't tell you whether its answers got worse.

We ran the same retrieval-augmented support task through the two now-retired models and six candidates, then graded every answer with a calibrated LLM judge.

## Update, December 23: gpt-4o-mini and gpt-4.1-mini shut down on January 14

OpenAI [shuts down](https://developers.openai.com/api/docs/deprecations) `gpt-4o`, `gpt-4o-mini`, `gpt-4.1` and `gpt-4.1-mini` in the API on **January 14, 2027** and names `gpt-6-luna` as the replacement for all four. We ran the two mini models through the same test: same 100 questions, prompt and judge, two runs each.

| Model | Run 1 (95% CI) | Run 2 | Verdicts that flipped | $ per 1,000 questions |
|---|---|---|---|---|
| gpt-4o-mini *(until Jan 14)* | 76% (67–83) | 83% | 21 | 0.14 |
| gpt-4.1-mini *(until Jan 14)* | 86% (78–91) | 85% | 15 | 0.40 |
| **gpt-6-luna** *(official replacement)* | 94% (88–97) | 93% | 5 | 0.12 |
| **deepseek-v4.1-flash** (open weights) | 96% (90–98) | 97% | 7 | 0.09 |

| Move | Difference, both runs (95% CI) | Broke / fixed, repeated in both runs |
|---|---|---|
| gpt-4o-mini → gpt-6-luna | +14 points (+7 to +21) | 1 / 9 |
| gpt-4.1-mini → gpt-6-luna | +8 points (+2 to +14) | 1 / 4 |
| gpt-4o-mini → deepseek-v4.1-flash | +17 points (+11 to +24) | 0 / 8 |
| gpt-4.1-mini → deepseek-v4.1-flash | +11 points (+5 to +17) | 0 / 6 |

- **On this task the official replacement is better and cheaper than both.** It still broke one question that both old models answered well twice: how to enter Ambient mode, where luna described a button the manual excerpt never names.
- **One run would have misled you.** gpt-4o-mini went from 76% to 83% with nothing changed.
- **Save your old answers before January 14.** After the shutdown you can't create the baseline.
- We did not test the full-size gpt-4o and gpt-4.1. Answers from the two new models were graded by the judge only, without a human check.

The rest of this report covers the original eight models, with gpt-5-mini as the baseline.

## TL;DR

| Model | Good answers (95% CI) | $ per 1,000 questions | Broke / fixed vs gpt-5-mini | Median latency |
|---|---|---|---|---|
| gpt-5-mini *(retired)* | 90% (83–94) | 1.46 | — | 10.9 s |
| **gpt-6.1-terra** *(official replacement)* | **98% (93–99)** | 1.13 | 2 / 10 | 6.9 s |
| **deepseek-v4.1-flash** (open weights) | **96% (90–98)** | **0.09** | 3 / 9 | 1.3 s† |
| **gpt-6-luna** | 94% (88–97) | 0.12 | 4 / 8 | 3.6 s |
| claude-haiku-5.5 | 94% (88–97) | 0.30 | 5 / 9 | 3.0 s |
| gemini-3.5-flash-lite | 83% (74–89) | 0.41 | 13 / 6 | 1.0 s |
| gemma-4-31b (open weights) | 83% (74–89) | 0.10 | 13 / 6 | 1.1 s |
| gpt-5-nano *(retired)* | 74% (65–82) | 0.55 | 19 / 3 | 13.4 s |

*100 questions about Samsung TV manuals (RAGBench `emanual`), same documents and prompt for every model. Latency is the median over both datasets we ran († DeepSeek: TV manuals only). "Broke / fixed" counts questions mini got right and the candidate got wrong, and vice versa.*

1. **The official replacement is safe, more consistent and, on this task, cheaper.** terra passed 98–99% in two separate runs vs 90–93% for mini. Its list price is 4× mini's on input, yet it cost 23% *less* per question here, because mini spends many tokens on hidden reasoning. "Better" holds on average, but per-question it's less clear-cut than one run suggests — see Finding 2.
2. **An open-weight model came second: deepseek-v4.1-flash scored 96–97% at $0.09 per 1,000 questions** — 16× cheaper than mini, and with terra the only candidate clearly better than mini (+5 points, 95% interval +1 to +10). On OpenRouter it is served by several third-party hosts, so check where your data goes before switching.
3. **gpt-6-luna gives 94% at 1/12 of mini's cost** and answers 3× faster. If you'd rather stay with OpenAI, that's the move.
4. **The cheapest Google models broke 13% of questions** that mini handled, mostly by dropping steps from instructions; 6–9 of those broke again in a second run.
5. **If you were on nano, almost anything is an upgrade.** 15 of its 26 failures were made-up facts.

## Finding 1: list price doesn't predict your bill

| | Input / output, $ per 1M tokens | Actual $ per 1,000 questions (TV manuals) |
|---|---|---|
| gpt-5-mini | 0.25 / 2.00 | 1.46 |
| gpt-6.1-terra | 1.00 / 5.00 | 1.13 |

Reasoning tokens are billed as output and vary by model and by question. On a second dataset with long technical documents (IBM support, not yet graded), terra was ~68% *more* expensive than mini. Same two models, opposite conclusion. **Run your own questions before trusting any cost estimate — including ours.**

## Finding 2: a model disagrees with itself on 13% of questions

We ran every model a second time on the same 100 questions, same prompt, and graded again.

| | Run 1 | Run 2 | Verdicts that flipped | Broke / fixed vs mini, **repeated in both runs** |
|---|---|---|---|---|
| gpt-5-mini | 90% | 93% | **13** | — |
| gpt-6.1-terra | 98% | 99% | 3 | 0 / 2 |
| deepseek-v4.1-flash | 96% | 97% | 7 | 0 / 1 |
| gpt-6-luna | 94% | 93% | 5 | 2 / 1 |
| claude-haiku-5.5 | 94% | 92% | 6 | 3 / 2 |
| gemini-3.5-flash-lite | 83% | 83% | 18 | 6 / 1 |
| gemma-4-31b | 83% | 86% | 11 | 9 / 1 |
| gpt-5-nano | 74% | 82% | **24** | 5 / 0 |

Compared with *itself*, mini "broke" 5 questions and "fixed" 8. That's the noise floor of a single-run comparison. It changes how to read the headline numbers:

- terra vs mini, all four run pairings: broke 1–2, fixed 6–10, sign test p from 0.01 to 0.13. Only 2 fixes held in both runs. Pick a different run and "significant" can become "not significant".
- haiku "broke 5, fixed 9" in one run. Counting only what repeated in both runs of both models, it's 3 and 2 — a wash. Same for luna (2 / 1). Neither is better or worse than mini; luna is just 12× cheaper.
- deepseek broke nothing that repeated (0 / 1), and averaged over both runs it scores 5 points above mini (95% interval +1 to +10) — with terra, the only gain that holds up.
- The Google models' losses hold up: 6 and 9 broken questions repeat in both runs, and averaged over both runs they score 7–8 points below mini (95% paired bootstrap interval excludes zero, barely for gemma).
- nano flipped a quarter of its verdicts between runs. A model that unstable is hard to test at all.

Where does the noise come from? We had the judge grade the *same* 100 mini answers a second time: 4 verdicts flipped, all borderline cases (a small unsupported caveat — made-up detail or harmless?). So roughly 4 of the 13 flips are the judge, and ~9 are the model answering differently. A migration test that runs each model once is partly measuring luck. **Run at least twice and trust only the differences that repeat.**

## Finding 3: keyword metrics would have lied to us

Before building the judge we counted "refusals" with keywords ("the documents don't…", "not mentioned"). flash-lite scored 75 refusals out of 200 — it looked broken. The judge found only **3 false refusals**; in the rest the documents really didn't contain the answer, and refusing was correct.

If your migration check is "did the answer contain X" or "did it refuse", you're measuring the wrong thing.

## Finding 4: how each model fails

| Model | Main failure mode |
|---|---|
| gpt-5-mini | made-up details (7), incomplete (2) |
| gpt-6.1-terra | incomplete (2) |
| deepseek-v4.1-flash | wrong (2), made-up details (1), incomplete (1) |
| gpt-6-luna | incomplete (4) |
| claude-haiku-5.5 | made-up details (5) |
| gemini-3.5-flash-lite | incomplete (12), false refusal (3) |
| gemma-4-31b | incomplete (10), false refusal (3), wrong (3) |
| gpt-5-nano | made-up details (15), wrong (6), incomplete (5) |

Typical regressions (judge's reasoning, shortened):

- **haiku, "How can I record my scheduled program?"** — told the user to *press and hold* Select; the manual says press. Press-and-hold does something else.
- **flash-lite, "How can I select channel filter option?"** — said the documents don't cover it; Document 2 describes it step by step.
- **luna, "I want to change the auto brightness setting"** — false refusal; the path is in Document 1 under Eco Solution.
- **nano, "I am not getting full display picture"** — correct path, plus an invented claim about 16:9 behaviour.

The kind of failure matters as much as the rate: an incomplete answer annoys a customer, a made-up one gets them to break something.

## Method

- **Task.** Support bot with fixed retrieval: question + 3 manual excerpts. System prompt: answer only from the documents; if they don't contain the answer, say so. Identical for all models, `max_tokens` 4000, provider defaults for reasoning. All calls via OpenRouter, provider pinned for open-weight models — except DeepSeek, added later, which OpenRouter routed across several hosts (~90% to one).
- **Data.** 100 unique questions from RAGBench `emanual` (test split, topped up from validation after removing duplicate IDs).
- **Judge.** claude-sonnet-5.5 grades each answer PASS/FAIL against the documents and picks one failure category: made-up details, false refusal, incomplete, wrong. Style and length are ignored. The question it answers: *would this let the customer solve their problem without being misled?*
- **Judge calibration.** A human labeled a stratified sample of 100 answers blind (model names hidden): every case where two judges disagreed plus a random sample of agreements, reweighted back to the full set. Blind agreement with the judge: **75%** (weighted). After a review round where the human saw the judge's argument and re-checked the documents, they accepted the judge's verdict in all 7 disputed cases — but a review round inflates agreement. So we ran a **second blind check on 20 fresh answers** (questions never seen in calibration; judge FAILs oversampled, then reweighted): **94% weighted agreement**. Every answer the judge passed, the human passed too (12/12). Of the answers the judge failed, the human confirmed 4 of 8; on re-reading, one more was a real error the human had missed (an instruction to press the wrong button), and three were borderline ("say *High Contrast*" vs the manual's "*High Contrast on*"; a refusal to a vaguely worded question; a troubleshooting answer that skipped one branch). **The judge errs toward strictness**: pass rates in this report are, if anything, slightly conservative, and rankings don't depend on it. The second check was labeled from a machine translation into the labeler's native language, with UI names kept in English and the original one keystroke away.
- **Statistics.** 95% Wilson intervals for pass rates; paired regressions/fixes against mini on the same questions; two-sided sign test.
- **Repeat runs.** Every model answered all 100 questions a second time and was graded again, to measure run-to-run noise. "Repeated in both runs" means the same verdict in both runs of both models; differences averaged over both runs get a 95% paired bootstrap interval over questions. The judge also re-graded mini's original answers to separate judge noise from model noise.
- **Cost.** Grading 1,000 answers cost ~$5. Whole study incl. generation, repeat runs for every model and calibration: about $15.

## Limitations

- **One domain, 100 questions.** Consumer-electronics manuals with short documents. The intervals overlap for luna, haiku and mini — "94% vs 90%" is not proof luna is better, only that it's not clearly worse. terra and deepseek (better) and the two Google models and nano (worse) are the differences that hold across both runs.
- **Two runs, not ten.** Two runs separate real differences from obvious noise, but a question that flips once in two runs may flip more often in ten. Treat "repeated in both runs" as a floor, not a final count.
- **Judge run at default temperature.** It flips ~4% of verdicts on identical answers. Temperature 0 and majority voting on borderline cases would reduce that; we didn't re-run.
- **One judge, from Anthropic.** It grades claude-haiku too; we haven't measured self-preference bias.
- **Fixed retrieval.** We test the generator, not your search. Real bots fail on retrieval too.
- **Defaults only.** No prompt tuning per model. A tuned prompt could change the ranking, which is exactly why you should test on your own data.

## What to do now that you've switched

1. Take 50–100 real questions from your logs from before the switch, with the answers your old model gave and the documents your bot retrieved.
2. Run the new model — and 1–2 alternatives — on the same questions and documents, same prompt, **twice**.
3. Grade with a judge that you checked against your own labels on 30+ answers.
4. Look at **regressions**, not averages: questions the old model got right and the new one gets wrong. That's what your customers notice. Count only those that repeat across runs.

The same applies to the next model change, whichever it is.

Code, prompts, all 2,700 answers (incl. repeat runs) and judge verdicts: this repository.

**Want this run on your own questions?** Send 50–200 real questions and get a migration report in 3 business days: [tarkuslabs.com](https://tarkuslabs.com/#reserve).
