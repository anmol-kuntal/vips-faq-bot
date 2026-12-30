# Final hybrid chatbot evaluation

## Scope

The same 58 original and 30 additional questions were sent one at a time to the in-process FastAPI /ask route with a fresh cache, isolated in-memory metrics and a higher test-only request limit. The questions have been used for development, so these results describe regression performance on familiar inputs. The review uses the current project knowledge base. It does not independently verify institutional policies.

## Results

| Measure | Earlier | Final |
|---|---:|---:|
| Keyword rubric | 82/88 | 84/88 (95.5%) |
| Exact citation sets including empty sets | 79/88 | 82/88 (93.2%) |
| Citation precision against reference IDs | 96/103 (93.2%) | 100/109 (91.7%) |
| Citation recall against reference IDs | 96/100 | 100/100 |
| Local answers | 48 | 48 |
| Gemini questions | 40 | 40 |
| SDK attempts including retries | 41 | 47 |

All 48 local answers were unchanged and passed both checks. Gemini returned 36 rubric passes and 34 exact citation matches. These are single runs. Model variability and service conditions may affect differences.

## Manual findings

No direct contradiction with the reviewed entries stood out. The keyword rubric cannot establish factual accuracy.

- Cases 54, 122, 124 and 125 now pass. The answers address library uncertainty, borrowing limits, the fee cap and the aggregate attendance floor.
- Cases 27 and 128 explicitly say “cannot confirm” for fee amounts and athlete exceptions. The refusal checker misses this phrasing. Case 52 directs students to a date sheet without explaining where to find it. Case 130 gives a rechecking application deadline instead of addressing when revised marks appear.
- Two passing answers still omit context. Case 4 leaves out preparatory leave. Case 120 discusses canteen hours and payment without confirming whether meals are available.
- Nine extra IDs occurred across 27, 49, 52, 112, 128 and 130. Some support background claims, such as general attendance rules for the athlete question, yet do not resolve the specific request. Prioritize direct answers before adding context.

## Response time

| Route | Mean | Median | 95th percentile | Slowest |
|---|---:|---:|---:|---:|
| Local | 3.06 ms | 2.98 ms | 6.29 ms | 6.73 ms |
| Gemini | 7.43 s | 1.94 s | 30.88 s | 56.01 s |
| Combined | 3.38 s | 5.52 ms | 23.83 s | 56.01 s |

All 88 HTTP requests succeeded on the first submission. Seven questions required a second SDK attempt. Five replies exceeded 20 seconds (27, 28, 41, 52 and 120). Local routing bypassed Gemini on 54.5% of questions. The 47 attempts are 46.6% fewer than a hypothetical one-attempt-per-question baseline. This is not a billing estimate.

Times include the app and real Gemini calls with retries, excluding deliberate pacing between cases, browser rendering and deployment network overhead. The separate dialogue checks overlapped part of the run. Percentiles use nearest rank. No earlier latency baseline exists. This small sequential test does not measure concurrent capacity. Review request timeouts and retry behavior before deployment.

## Conversation checks

[Ten turns across three dialogues](dialogue_results.json) were checked separately. The bot handled a conditional 68% attendance follow-up, switched to library hours and retained the library context for Sunday. It retained the fee topic for the penalty and online payment questions. It asked which facility the student meant after a combined question and returned just the library source after clarification. The supplementary run stopped once on the combined question and completed on resume. Its calls and timings are excluded from the 88-question benchmark.

## Reproduction

Run `.venv/bin/python -m eval.final_review` for an offline comparison of the [baseline](hybrid_results.json) and [final answers](final_results.json). Run `.venv/bin/python -m eval.dialogues` to inspect saved conversations. To collect new paid results, archive the two final output files first, then use `.venv/bin/python -m eval.hybrid --final --live` and `.venv/bin/python -m eval.dialogues --live`. The main run supports `--resume` for an interrupted run.
