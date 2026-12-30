# Hybrid FAQ evaluation · 30 December 2026

The FastAPI /ask route handled 88 distinct test cases with a fresh cache, in-memory analytics and a test-only rate limit. Both question sets have been used during development. These results measure regression performance on familiar questions.

| Route | Questions | Keyword rubric passed | Exact source IDs | Gemini SDK attempts |
|---|---:|---:|---:|---:|
| Local | 48 | 48 | 48 | 0 |
| Gemini | 40 | 34 | 31 | 41 |
| Total | 88 | 82 | 79 | 41 |

Local routing avoided Gemini for 54.5% of questions. Case 123 needed a second attempt. Compared with a hypothetical one-call-per-question baseline, this run used 47 fewer attempts (53.4%). Billing was not measured.

## Manual review against the project knowledge base

I found no direct factual contradictions with the 30 reviewed entries. This does not establish that all answers are complete or that the underlying information is current. The 93.2% keyword pass rate is not factual accuracy.

- Highest priority is case 125. The user gave 68% attendance. The answer described discretionary relief but omitted the 70% aggregate floor for covered term-end exams. It could leave the user thinking they qualify if 68% is their aggregate.
- Case 124 left the penalty cap unanswered. Cases 54 and 122 gave generic refusals without a library citation. Case 52 suggested a programme date sheet without saying where to find it. Case 27 explicitly declined to confirm the amount but the scorer missed that phrasing. These six cases failed the rubric.
- Passing answers also had gaps. Case 4 omitted preparatory leave from the description of exam windows. Cases 49, 120 and 129 discussed nearby topics without directly addressing hostel recommendations, food availability or prepaid balance transfers.

## Citation review

Of 73 cases with expected sources, 67 matched exactly, four had extra or fewer related entries (34, 103, 112, 125), and two lacked citations (54, 122). Of 15 cases expecting no sources, 12 returned none. Cases 27, 49 and 52 cited related context that did not resolve the specific request. Exact matching counts empty matches and does not measure whether every claim is supported.

## Reproduction

Run `.venv/bin/python -m eval.hybrid` from the project root to summarize [saved answers](hybrid_results.json) offline. To make a new live run, archive the JSON first and add `--live`. Use `--live --resume` only for an interrupted run with unchanged inputs and configuration. Live runs use the configured Gemini account and may incur charges.
