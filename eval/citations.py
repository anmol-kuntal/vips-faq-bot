"""Run with python -m eval.citations. Use --live for a fresh paid API run."""
import argparse
import json
import time
from pathlib import Path

HERE = Path(__file__).parent
OUTPUT = HERE / "citation_results.json"


def metrics(rows, field):
    correct = matched = predicted = expected = 0
    for row in rows:
        actual, target = set(row[field]), set(row["expected"])
        correct += actual == target
        matched += len(actual & target)
        predicted += len(actual)
        expected += len(target)
    return correct, len(rows), matched, predicted, expected


def report(rows):
    for category in [*dict.fromkeys(r["category"] for r in rows), "all"]:
        group = [r for r in rows if category == "all" or r["category"] == category]
        for field in ("model_ids", "displayed_ids"):
            exact, total, hits, proposed, wanted = metrics(group, field)
            print(f"{category} {field}: exact {exact}/{total}, precision {hits}/{proposed}, recall {hits}/{wanted}")


def live(cases, rows):
    from unittest.mock import patch

    from fastapi.testclient import TestClient

    import app
    import bot
    # Observe the actual SDK response before web filtering, without changing it.
    models = bot.client.models
    generate = models.generate_content
    captured = []

    def record(**kwargs):
        response = generate(**kwargs)
        captured.append((kwargs["model"], response))
        return response

    # Explicitly evaluate model citation selection, including questions now routed locally.
    with (
        patch.object(app, "metrics", app.Metrics()),
        patch.object(bot, "local_result", return_value=(None, [])),
        patch.object(app, "answer_cache", app.ResponseCache(0)),
        TestClient(app.app) as client,
        patch.object(models, "generate_content", side_effect=record),
    ):
        for case in cases[len(rows):]:
            if captured:
                time.sleep(6.1)
            captured.clear()
            response = client.post("/ask", json={"question": case["question"]})
            response.raise_for_status()
            model, raw = captured[-1]
            result = response.json()
            ids = bot.CitedAnswer.model_validate_json(raw.text).source_ids
            rows.append({**case, "model": model, "model_ids": ids,
                         "displayed_ids": [s["id"] for s in result["sources"]],
                         "answer": result["answer"]})
            OUTPUT.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n")
            print(len(rows), ids, result["answer"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    cases = json.loads((HERE / "citation_cases.json").read_text())
    rows = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else []
    if rows and (len(rows) > len(cases) or any(
        any(row[k] != value for k, value in case.items()) for row, case in zip(rows, cases)
    )):
        parser.error("Saved cases differ from the current dataset.")
    if args.live:
        if rows and not args.resume:
            parser.error("Archive the existing results first or use --live --resume.")
        live(cases, rows)
    if not rows:
        parser.error("No saved results. Use --live to call Gemini.")
    report(rows)
