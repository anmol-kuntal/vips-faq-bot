"""Evaluate the actual /ask route. Default mode reads saved results only."""
import argparse
import json
import os
from pathlib import Path
import time

from eval.scoring import failures

HERE = Path(__file__).parent
OUTPUT = HERE / "hybrid_results.json"

# Reference topics include explicit statements of uncertainty. An empty tuple
# means the KB has no source for the requested information.
TOPICS = {
    (1, 2): [1,2,16,21,22,35,40,43,48,51,101,102,103,104,116,125],
    (3,): [3,4,19,44,113,121],
    (4,): [5,23,39,57,105,117,123],
    (5,): [6],
    (6,): [7],
    (5, 6): [45,55,106,107,110,119],
    (7,): [8,17,42],
    (8,): [9,10,18,37,38,50,108,115,129],
    (9,): [11,12,20,47,54,109,112,122],
    (10,): [13,24,118],
    (11,): [14,15,34,36,58,124],
    (13,): [30], (9,28): [33], (25,26): [46], (27,): [53],
    (8,9): [111], (10,11): [114], (7,8): [120],
    (): [25,26,27,28,29,31,32,41,49,52,56,126,127,128,130],
}
EXPECTED = {i: list(ids) for ids, cases in TOPICS.items() for i in cases}


def live(cases, rows):
    import httpx
    from fastapi.testclient import TestClient
    from unittest.mock import patch
    import bot
    os.environ["METRICS_DB_PATH"] = ":memory:"
    import app

    with (patch.object(app, "metrics", app.Metrics()),
          patch.object(app, "answer_cache", app.ResponseCache(300)),
          patch.object(app, "ask_limit", app.MinuteLimiter(len(cases) + 10)),
          TestClient(app.app) as client):
        for case in cases[len(rows):]:
            attempts = 0
            started = time.monotonic()
            for retry in range(3):
                before = app.metrics.snapshot()
                start = time.monotonic()
                try:
                    response = client.post("/ask", json={"question": case["question"]})
                except httpx.TransportError:
                    response = None
                elapsed = time.monotonic() - started
                after = app.metrics.snapshot()
                calls = after["gemini_calls"] - before["gemini_calls"]
                attempts += calls
                if response is not None and response.status_code == 200:
                    break
                print("Retry needed", case["id"], response.status_code if response is not None else "transport")
                if retry == 2:
                    raise SystemExit("Stopped. Completed rows saved.")
                time.sleep(65)
            data = response.json()
            route = "local" if after["local"] > before["local"] else "gemini"
            assert not after["cache_hits"] and (route == "local" or calls)
            row = dict(id=case["id"], category=case["category"], question=case["question"],
                       answer=data["answer"], route=route, calls=attempts, latency_ms=round(elapsed*1000, 2),
                       http_attempts=retry+1,
                       sources=[s["id"] for s in data["sources"]], expected=EXPECTED[case["id"]],
                       issues=failures(case, data["answer"]))
            rows.append(row)
            temp = OUTPUT.with_suffix(".tmp")
            temp.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")
            temp.replace(OUTPUT)
            print(case["id"], route, attempts, flush=True)
            if calls and len(rows) < len(cases):
                time.sleep(max(0, 4.5 - (time.monotonic()-start)))


def report(rows):
    for name, subset in [("total", rows), ("original", [r for r in rows if r["id"] < 100]),
                         ("additional", [r for r in rows if r["id"] >= 100])] + [
            (route, [r for r in rows if r["route"] == route]) for route in ("local", "gemini")]:
        print(name, "n", len(subset), "rubric", sum(not r["issues"] for r in subset),
              "exact IDs", sum(r["sources"] == r["expected"] for r in subset),
              "SDK attempts", sum(r["calls"] for r in subset))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--final", action="store_true", help="Use final_results.json instead of baseline")
    args = parser.parse_args()
    if args.final:
        OUTPUT = HERE / "final_results.json"
    cases = sum([json.loads((HERE / f).read_text()) for f in ("test_set.json", "holdout.json")], [])
    assert len(cases) == len(EXPECTED) == 88 and {c["id"] for c in cases} == EXPECTED.keys()
    rows = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else []
    if args.live:
        if rows and not args.resume:
            parser.error("Archive the previous results first or resume an interrupted run.")
        if any(c["question"] != r["question"] or c["id"] != r["id"] for c,r in zip(cases,rows)):
            parser.error("Saved inputs differ.")
        live(cases, rows)
    report(rows)
