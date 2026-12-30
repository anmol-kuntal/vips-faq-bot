# VIPS FAQ Bot

A chatbot that answers student questions about Vivekananda Institute of Professional Studies (VIPS) using a fixed knowledge base. It covers programmes, admissions, placements, scholarships, campus services, contact details, attendance, exams, timetables and fees, and says so when it doesn't have the information.

**Live demo:** https://vips-faq-bot.onrender.com

See the [final evaluation](eval/final_review.md) and [production readiness review](production_review.md) for measured results and remaining release checks.

## Model and design

- **Model:** Gemini (`gemini-3.1-flash-lite`) through the `google-genai` SDK, temperature 0.
- **Backend:** FastAPI with `POST /ask` and `GET /health`.
- **Frontend:** a static chat page. The typing effect is a client-side reveal, not streaming.
- **Reliability:** retry with optional model fallback (several models can be listed in `MODELS`).

## Local rules

The web app uses `web_answer(question)` and the CLI uses `answer(question)`. All 30 suggested questions and common single-topic variants have local answers. [The local rules](rules.py) return reviewed guidance and source IDs. They do not decide individual eligibility, compute fines from elapsed days or assign holidays to a batch. Other questions go to Gemini V3 with the same scoped facts. Web rate limits and caching still apply. A `local_answer` event records rule use without the question text.

Explicit versions such as `answer(question, "v3")` bypass local rules so the prompt evaluation stays model-only. Before expanding the knowledge base, 19 of the 88 existing questions matched local rules and all 19 passed the rubric. This measures coverage of these particular questions only.

## B.Tech faculty directories

For requests such as “btech faculty details” or “CSE faculty list”, the web app and CLI fetch public faculty names and roles from the official VSET Computer Science and Allied, Electronics Engineering, and Applied Science and Humanities directories. Only fixed department URLs are fetched. No student text is sent to VIPS. Parsed lists are cached per worker for one hour, in addition to the normal standalone answer cache.

The answer includes examples and links to full lists. If the website is unavailable or the page format changes, the bot provides directory links without inventing names. This integration does not search arbitrary websites or individual biographies.

## Answer sources

`POST /ask` returns an `answer` and a `sources` array. Expand **FAQ knowledge base** beneath an answer to read the section, entry number and full text. Each entry includes a review date and a link. See the [evidence review](knowledge_base.md) for the scope of the first 11 entries. Links for unconfirmed details direct students to relevant resources or the contact office. The web topic list loads the new questions from `GET /topics`. Adding an entry to the `verified` list in `knowledge_base.json` updates the suggestions, exact-match replies and model context after restart.

The 30 December 2026 review used the [VIPS programme list](https://www.vips.edu/admissions/programmes_offered), [admission notices](https://www.vips.edu/admissions), school-specific placement pages, [scholarship notices](https://www.vips.edu/admissions/scholarship), [GGSIPU EWS guidelines](https://ipu.ac.in/Pubinfo2026/nt240920261100.pdf), [sports facilities](https://www.vips.edu/sports) and [contact directory](https://www.vips.edu/contact-us). Check the linked notices each academic cycle. Eligibility and placement conditions vary by programme. Scholarship listings do not establish that applications are open.

**Historical evaluations** predate the 30 December 2026 policy review. The prompts, knowledge base, scoring rules and reference answers have changed. Old scores cannot measure current performance. Saved response files remain historical records.

Local rules supply fixed entry IDs. The web version of V3 asks Gemini for structured JSON with the IDs it used. The server resolves valid IDs against the same entries used to render the prompt, removes duplicates and omits citations for standard refusals. A valid ID does not guarantee that the model selected the right entry or interpreted it correctly. Cached replies retain their IDs. CLI and prompt evaluations remain text-only.

### Historical citation evaluation

The [18 predefined cases](eval/citation_cases.json) exercise structured Gemini replies through FastAPI with the cache and local rules bypassed. [Saved responses](eval/citation_results.json) include both raw and displayed IDs. Each category (factual, combined and partially answerable) matched the expected citation set on 6/6 questions. Across all questions, 24/24 proposed entries were expected (precision) and 24/24 expected entries were present (recall). No IDs were filtered out. All six partial answers acknowledged the missing detail.

This measures exact ID sets on one small run. Manual review found that answers 6 and 10 listed holiday pairs without explicitly mapping them to batches. Answer 15 used “between” instead of specifying strict attendance boundaries. Correct citations alone cannot establish answer completeness.

Run `python -m eval.citations` to rescore offline. For a new live run, archive `eval/citation_results.json` first and run `python -m eval.citations --live`. Use `--live --resume` only for an interrupted run with unchanged settings. Live runs use Gemini quota.

## Campus facts

Edit [knowledge_base.json](knowledge_base.json) and restart all workers. Keep IDs stable and record the official URL, review date, relevant programme, effective dates and limits of each policy. Questions and IDs must be unique. The app validates the entries at startup.

`GET /facilities` returns `open: null` for both the canteen and library until their schedules can be confirmed. The chat shows neutral indicators. College phone hours do not establish class or facility hours. Review rules and evaluation cases when policies change.

## Run it locally

```bash
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app:app --reload
```

Copy `.env.example` to `.env` and put your key in `.env`. Run the tests with `python -m pytest -v`. Gemini is mocked, so no key is needed.

## Run with Docker

From the project root, put your Gemini key in the local `.env` file and run:

```bash
docker build -t vips-faq-bot .
docker run --rm --name vips-faq --env-file .env -v vips-data:/app/data -p 127.0.0.1:8000:8000 vips-faq-bot
```

Open [the chat](http://127.0.0.1:8000/) or check [health](http://127.0.0.1:8000/health). Press Ctrl+C to stop. The non-root container listens on port 8000 by default. For a different port, replace the mapping with `-e PORT=8080 -p 127.0.0.1:8080:8080`. Rebuild after changing code or campus facts. The build context excludes `.env`, tests, evaluation files and local environments.

## Continuous integration

[GitHub Actions](.github/workflows/tests.yml) runs `python -m pytest -q` on Ubuntu with Python 3.15 for every push and pull request. The tests use a placeholder key and mocked Gemini calls. A separate job builds the Docker image and checks the homepage, health, facility status and a local FAQ answer on a custom port. No repository secrets are required. Live evaluations and deployment remain separate.

## Gemini timeouts

The CLI and web app allow 20 seconds for Gemini generation, including queueing, backoff and model fallbacks. Each SDK attempt uses up to 15 seconds, capped by the remaining budget. Gemini requires a minimum 10-second deadline, so retries and model fallbacks are skipped when fewer than 10 seconds remain. A pool of 16 workers per process bounds concurrent synchronous model calls. A running SDK call may finish after its caller stops waiting. Its late response is discarded and cannot populate the cache.

The web API returns HTTP 504 on timeout and 503 for other transport failures. The browser aborts a stalled request after 25 seconds and offers Retry. Failed turns stay out of conversation memory. Allow for network and server overhead when setting hosting timeouts. The previous evaluation predates these limits.

## Request limits

By default, each client IP can submit 10 valid questions to `POST /ask` in any rolling 60 seconds. Set `ASK_LIMIT_PER_MINUTE` to a positive integer and restart to change this. Excess requests receive HTTP 429 with a `Retry-After` header in seconds. Failed model calls count toward the limit.

Counters reset on restart and are independent per worker. Clients sharing an IP share the allowance. Behind a proxy, configure Uvicorn to trust forwarded addresses only from your proxy so it reports the correct client IP.

## Response caching

Requests with nonempty history bypass the shared cache. Each worker shares up to 256 successful standalone answers across visitors to `POST /ask`. Questions must match exactly after trimming surrounding whitespace. Entries expire after five minutes by default, with the oldest evicted first when full. Set `ANSWER_CACHE_TTL_SECONDS=0` to disable caching. Expired entries are cleared on subsequent lookups.

The cache lives in memory alongside the startup model list, prompt and knowledge base. Restart workers after changing these settings or files to load the changes and clear cached answers. Rate limits apply to cache hits. Concurrent misses can trigger separate model calls. The CLI and evaluation scripts bypass this cache.

## Student feedback

Select **End chat** after receiving an answer to rate the entire conversation, skip the rating, or keep chatting. Rating or skipping starts a fresh chat. Closing or reloading the page discards the current conversation without a vote.

The first successful reply supplies an anonymous `X-Conversation-Token` response header. The browser keeps it in memory and sends it with subsequent `/ask` requests, including cache hits. This token groups feedback only. The browser keeps the last three successful question and answer pairs in tab memory and sends them in the optional `history` field of `/ask` (up to 500 characters per question and 2,000 per answer). The CLI keeps the same window until exit. When local rules cannot answer, the bot uses topic keywords to select relevant turns for Gemini. A new standalone topic can drop earlier messages. Short follow-ups generally use the latest topic. A named topic can recover an earlier exchange within the three-turn window. Unrecognized wording can still lead to ambiguous context. Avoid sharing sensitive details. Ending or reloading a web chat clears its history. To end a conversation, the browser posts `{"token":"...", "helpful":true}` to `/feedback` with true, false or null (skip). The endpoint returns 204 on success and 410 for unknown, expired or consumed tokens.

The dashboard shows the percentage of rated conversations marked helpful. Skipped conversations are excluded. The feedback store keeps aggregate totals and up to 10,000 pending tokens that expire one hour after the last successful reply. It stores no messages or IP addresses. Server access logs may record request metadata.

## SQLite storage

If SQLite is unavailable, chat can continue. Failed analytics writes are dropped. Existing feedback tokens stay in the browser until reset or replacement, but their expiry cannot be extended during an outage. A chat without a token can still end without a rating. Feedback storage errors return HTTP 503 and allow retry or skip. Skipping during an outage closes the chat locally and leaves any pending token to expire. Dashboard data errors return HTTP 503 and the page retries every 15 seconds.

Initialization retries on the next storage operation if startup fails. If an initialized database disappears, restore it at the same path. The running process will reconnect without creating a blank replacement. Verify that the persistent volume is mounted before restarting, since startup can create a new database on an empty writable path. The health endpoint checks application liveness only.

The app creates `data/metrics.sqlite3` at startup. Set `METRICS_DB_PATH` to select a writable file outside the public static folder. The database stores aggregate counts, cumulative latency, recent five-minute buckets and hashed pending tokens. Ratings and totals survive restarts. Votes are consumed atomically across workers using the same local file. No chat transcript is saved. Existing counters in older in-memory processes cannot be imported automatically.

Docker uses the named volume `vips-data` in the example above. On hosted services, mount a persistent disk and point `METRICS_DB_PATH` at a file on it. Ephemeral storage may be lost on redeployment. Use one host with a local filesystem for SQLite. For multiple hosts, the `Metrics` storage methods are the boundary for a future PostgreSQL implementation. Use `:memory:` for isolated temporary runs.

## Private dashboard

Set `DASHBOARD_PASSWORD` to a separate random ASCII password in your local `.env` or deployment secrets, restart the server, then open [/dashboard](http://127.0.0.1:8000/dashboard) and sign in as `admin`. Use HTTPS outside localhost. Keep the password out of URLs. Leaving the variable empty disables both `/dashboard` and `/dashboard/data` (404).

The page refreshes every 15 seconds. It shows totals across workers sharing the database and 12 five-minute traffic intervals including the current one. Existing answer caching and rate limiting are separate.

- Average latency includes rejected requests and measures server time until a response is ready.
- The **Unanswered questions** panel counts the standard no-information fallback as unanswered. A separate uncertainty count flags phrases such as “cannot confirm” even in helpful answers. Both are wording-based signals and can miss paraphrases. Neither measures factual accuracy.
- Coverage starts when the new SQLite table is created. Earlier traffic is excluded. Each successful reply counts once, including cache hits, except the standard off-topic refusal and replies ending with a question mark (treated as clarifications). Topic keywords come from the current question or recent context. Multiple matches go to **multiple**, and unmatched questions go to **other**. Only topic labels and counters are persisted. No additional Gemini calls are required.
- Cache hit rate uses only actual lookups. Local answers exclude cached replies.
- Gemini calls count SDK attempts including application retries and fallbacks. Provider-internal retries and billing are outside this count.
- Server error rate is the percentage of all requests returning 5xx. Client errors (4xx), including rate limits (429), appear separately.

## Application logs

The app writes JSON lines to stderr. Each `POST /ask` event records a generated request ID, UTC timestamp, HTTP status, duration in milliseconds and cache outcome (hit, miss, disabled or skipped). Model failures, fallbacks and retries share that ID during web requests. Model indices start at zero in the configured list. CLI and evaluation model events omit the request ID.

These events exclude prompts, questions, answers, IP addresses, headers and exception messages. Server access logs and SDK logs are configured separately.

## Evaluation

Evaluation caches answers in `eval/cache.json` by prompt version, case ID and a fingerprint of the exact question, ordered model list and generation settings (including the full prompt and knowledge base). Scoring changes reuse answers and recompute scores. Old entries without fingerprints are ignored, so the first full run after this change can require 174 fresh answers. Provider updates under an unchanged model name are undetectable.

Run `python eval/marker_check.py` to inspect refusal markers in the last saved `eval/results.json`, independent of the cache.

### V5 candidate

V5 checks each batch separately, identifies shared days off, uses each facility’s own hours and checks that yes/no answers agree with their explanations. Select it with `answer(question, prompt_version="v5")`. The web app and CLI still use V3.

[V5 responses and scoring details](eval/results_v5.json) cover both sets. The table compares one V5 run with saved V3 and V4 answers rescored under the same rules. Both sets informed V5, so these are regression checks.

| Prompt | Original 58 | Additional 30 | Combined |
|---|---:|---:|---:|
| V3 | 54/58 | 26/30 | 80/88 |
| V4 | 56/58 | 28/30 | 84/88 |
| V5 | 57/58 | 28/30 | 85/88 |

V5 identified the common Sunday holiday (#110) and Monday library hours (#112). It incorrectly called Monday a teaching day for the Tuesday–Saturday batch (#107), contradicting #45 and #119. In #35 it described 65% as the minimum despite correctly requiring strictly above 65% in #101. The scorer missed #35.

The other flags were a generic fallback that omitted the related midsem rule (#40) and a correct Saturday explanation whose wording missed the keyword check (#106). The one-case lead over V4 does not justify switching the production default.

### V4 candidate

V3 remains the web and CLI default. V4 clarifies regular opening days, batch differences, payment methods and off-campus recommendations. These changes address cases already seen during review. The live V4 run is saved in [results_v4.json](eval/results_v4.json). Rescoring the original V3 responses with the same revised rubric gave the following comparison.

| Prompt | Passed | Flagged cases |
|---|---:|---|
| V3 (saved) | 54/58 | 38, 47, 49, 55 |
| V4 (new run) | 56/58 | 38, 40 |

V4 answered the Sunday library and Saturday batch questions directly and acknowledged missing hostel recommendations. It lost the useful midsem context on the end-semester attendance question (#40). Both versions missed the explicit cash detail (#38), though V4 acknowledged missing information. V4 also opened with “Yes” on the 70% attendance question (#22), which could imply automatic eligibility despite the subsequent explanation of condonation.

V4 was developed using these cases, including the original held-out questions. This single comparison against historical responses measures performance on familiar examples. It does not establish general improvement.

To evaluate V4 separately, run `python eval/run_eval.py v4`. This uses Gemini on cache misses and replaces `eval/results.json` with the selected run. Save a copy first to retain previous results.

### Separate 30-question comparison

Run `python eval/run_eval.py --holdout v3 v4` to evaluate both prompts on [30 new questions](eval/holdout.json). This can require 60 fresh answers. Results go to `eval/holdout_results.json`. The original benchmark and saved V4 run stay separate.

Each of six categories has five questions. Only the question is sent with the existing system instruction. Use the reference answers to review both passes and failures, especially negation and Hinglish phrasing. The same author and knowledge base were used for this set, so topic overlap is expected. Keep the questions, checks and prompts fixed during comparison. After tuning against these results, use a new set for independent testing.

#### First holdout run

[All 60 responses](eval/holdout_results.json) were generated once per prompt with the same questions and rubric. V3 passed 26/30 (flagged 103, 104, 110, 124). V4 passed 28/30 (flagged 106, 112).

V4 handled the per-subject attendance rule and medical certificate requirement more directly and calculated the five-day penalty correctly. Manual review found timetable errors in both prompts. V3 called Monday a holiday while answering yes to a teaching-day question (#107). V4 contradicted itself about Saturday classes (#106), denied a shared Sunday holiday despite listing it twice (#110), and invented a batch restriction on library access (#112). The scorer missed #107 for V3 and #110 for V4.

Keep V3 as the default for now. Review schedule reasoning before switching. This small sample and keyword checks cannot establish a reliable overall advantage. Treat these cases as regression examples if used to revise the prompt.

### Offline review

Run `python -m eval.scoring` to rescore the saved answers against today's rubric without an API key, network calls or file writes. New live evaluations also save per-answer `issues`. The rubric checks numeric boundaries, required details, acknowledgement of missing information and selected unsupported phrases. These rules can miss paraphrases or flag valid wording. Review flagged answers manually.

I added these checks after inspecting saved answers, including the original held-out cases. The revised scores are retrospective diagnostics. Use fresh questions for an independent comparison.

### Original benchmark

58 questions in 6 categories, scored by keyword match. I compared three prompt versions on one model:

```bash
python eval/run_eval.py v1 v2 v3
```

| Category | v1 | v2 | v3 |
|---|---|---|---|
| normal | 14/14 | 14/14 | 14/14 |
| typo_casual | 10/10 | 10/10 | 10/10 |
| out_of_scope | 8/8 | 8/8 | 8/8 |
| partial | 2/2 | 2/2 | 2/2 |
| tricky | 14/14 | 13/14 | 14/14 |
| held_out | 10/10 | 10/10 | 10/10 |
| **Total** | **58/58** | **57/58** | **58/58** |

What reading the answers showed:

- **v1 (original):** played along with a "pretend you're the principal" request and mentioned a "student portal" that isn't in the knowledge base.
- **v2 (strict):** gave the generic fallback on the hostel fee question, although the knowledge base says there is no hostel.
- **v3 (final):** declined the role-play, answered "no hostel" directly, and didn't invent details.

The scores can't separate the prompts, because the gaps are one question out of 58. The real finding came from reading the answers: a stricter prompt can look clean and still answer worse, and keyword scoring missed the loosest prompt's role-play.

I wrote v3 after seeing v2's failure, then checked it on 10 held-out questions I had written beforehand. All three prompts scored 10/10 on them, so this shows v3 didn't regress, not that it improved.

## Limitations

- One model and one run per prompt.
- The original scorer used keywords only. A refusal case passed if any of 15 phrases appeared, and other cases check only for required keywords. Neither penalises extra invented content, so the scorer passed v1's role-play answer ("As the principal..."), which I only caught by reading the answers.
- I wrote the test questions myself.
- I widened the scorer after seeing early results. The model words "I don't know" in many ways ("I do not have information", "does not contain", "I can only help with questions about VIPS"), so a short list of phrases marked correct refusals as failures. I added phrases until correct refusals passed. The scores shouldn't be treated as a clean benchmark.
