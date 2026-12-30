"""Supplementary live dialogue checks, separate from the 88 single-turn cases."""
import argparse
import json
import os
import time
from pathlib import Path

OUTPUT = Path(__file__).with_name("dialogue_results.json")
DIALOGUES = [
    ["What is the attendance requirement?", "What if mine is 68%?",
     "What are the library hours?", "Is it open on Sundays?"],
    ["When are fees due?", "Is there a late penalty for that?", "Can I pay it online?"],
    ["What are the library and canteen hours?", "When does it close?", "The library"],
]


def run():
    from fastapi.testclient import TestClient
    from unittest.mock import patch
    import bot
    os.environ["METRICS_DB_PATH"] = ":memory:"
    import app

    results = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else []
    with (patch.object(app, "metrics", app.Metrics()),
          patch.object(app, "ask_limit", app.MinuteLimiter(20)),
          patch.object(app, "answer_cache", app.ResponseCache(0)),
          TestClient(app.app) as client):
        index = 0
        for thread, questions in enumerate(DIALOGUES, 1):
            history = []
            for question in questions:
                if index == len(results):
                    before = app.metrics.snapshot()["gemini_calls"]
                    start = time.monotonic()
                    response = client.post("/ask", json={"question": question, "history": history[-3:]})
                    response.raise_for_status()
                    reply = response.json()
                    calls = app.metrics.snapshot()["gemini_calls"] - before
                    results.append(dict(thread=thread, question=question, answer=reply["answer"],
                                        sources=[s["id"] for s in reply["sources"]], calls=calls))
                    OUTPUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
                    if calls:
                        time.sleep(max(0, 5 - (time.monotonic()-start)))
                row = results[index]
                assert row["question"] == question and row["thread"] == thread
                history.append(dict(question=question, answer=row["answer"]))
                index += 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true")
    if parser.parse_args().live:
        run()
    for result in json.loads(OUTPUT.read_text()):
        print(result["thread"], result["question"], result["sources"], result["answer"])
