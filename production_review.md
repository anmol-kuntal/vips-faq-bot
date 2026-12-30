# Production readiness review

**Local Docker verification passed.** The staged candidate is ready for staging checks. This review did not deploy anything or inspect live hosting settings.

## Container verification

- Installed the staged requirements in a fresh Python 3.15 environment. All 151 tests passed. Linux AMD64 wheel resolution also succeeded.
- Built the Dockerfile on Linux ARM64 using Docker 29.9.3 in a disposable Lima VM with no host directories mounted. The base image was python:3.15-slim at digest `sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a`.
- The container ran as UID 10001. Docker marked it healthy on port 8080. A separate instance published on loopback port 8081 returned a healthy response. The image excluded .env, tests and evaluation files.
- The homepage loaded, the local late-fee answer returned source 11, and unauthenticated dashboard requests returned 401 with a test password configured. A replacement container using the same named volume retained the request count. A separate local two-process test confirmed a pending vote survived restart and could be consumed only once.
- Supplied the staged test suite separately to an ephemeral container using the built image. All 151 tests passed with two deprecation warnings. pip check passed.
- Removed the VM and temporary build artifacts. No production secrets or live Gemini calls were used. Linux AMD64 execution, remote CI, host storage and proxy configuration, and live timeout behavior remain unverified.

## Follow-up on Gemini timeouts

Item 2 below describes the original finding. Local timeout handling has since been implemented and tested with simulated failures, including a browser abort. See [Gemini timeouts](README.md#gemini-timeouts). Verify against the host timeout and measure live completion rates before rollout.

## Follow-up on storage availability

Item 3 describes the original failure. Temporary storage errors now return HTTP 503 for ratings and dashboard data. Local tests verified startup recovery, a failed rating transaction followed by a successful retry, and reconnection after restoring a missing file. Simulated browser checks covered retry, skip and the dashboard warning. Persistent volume permissions and host restart behavior remain deployment checks.

## Original review findings and rollout checks

1. **Include the complete workspace changes in the release.** At review time Git listed the Dockerfile, .dockerignore, CI workflow, dashboard, knowledge_base.json and runtime modules including metrics.py and rules.py as untracked. A tracked-only release of the edited app would miss required imports. Review the intended files, exclude credentials, databases and virtual environments, and check a clean checkout of the candidate revision. Verify the image build and smoke job in .github/workflows/tests.yml.
2. **Bound question latency and handle transport errors.** bot.py uses a 60-second SDK timeout and up to three passes over the model list. The chat fetch has no browser deadline. Injecting httpx.ReadTimeout into generate_content produced HTTP 500. The [live evaluation](eval/final_review.md) observed a 56-second reply. Set an overall request budget below the host timeout, limit retries to the remaining budget, map transport failures to a safe retryable response and release the browser controls on timeout. Test timeouts, disconnects and recovery with mocks.
3. **Verify storage and graceful degradation.** Simulating sqlite3.OperationalError in finish_conversation returned HTTP 500. Dashboard reads also lack a storage error handler. Return a clear temporary failure, preserving the ability to retry or skip a rating. The /health check is liveness only. Confirm that UID 10001 can write to the persistent /app/data mount, then restart with the same volume and verify counters and a pending rating. Keep SQLite on a single host.
4. **Verify access controls in staging.** The dashboard was hidden with no password. Keep it disabled unless required. When enabled, require HTTPS for [HTTP Basic authentication](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Authentication), use a separate secret and restrict access. Check the client address seen behind the hosting proxy. The limiter uses request.client.host and is per worker. Verify separate clients have separate quotas and choose a shared limiter if enforcing one quota across workers. Avoid packaging a .env file because bot.py loads it with override enabled.
5. **Verify student-facing privacy messaging.** The browser sends up to three previous exchanges for context. Relevant turns can reach Gemini. Analytics retain counts and hashed pending tokens. Standalone questions and answers can remain in a shared in-memory cache. Disclose the handling of recent messages and discourage sensitive data before public rollout.

## Initial review evidence (before container verification)

- 143 tests passed with one Starlette TestClient deprecation warning. pip check reported no broken requirements. git diff --check passed.
- A temporary directory containing the Dockerfile COPY inputs ran Uvicorn on loopback with a placeholder key and isolated SQLite. The homepage, health, topics and facilities returned 200. The late-fee answer returned source 11, feedback returned 204, and the disabled dashboard returned 404.
- Docker and Podman were initially unavailable. The local run used existing Python dependencies and did not verify a Linux image, clean dependency install, volume permissions or production networking. No load test, dependency vulnerability scan or remote CI verification was performed.
- Before rollout, retain the previous working image and a consistent SQLite backup. Smoke-test the candidate on staging, including one real model question, a follow-up, a local answer and a feedback submission. Check error rates and latency after rollout. Roll back to the previous image if core paths fail.
