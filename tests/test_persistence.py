from concurrent.futures import ThreadPoolExecutor
import os
import sqlite3
import subprocess
import sys
from unittest.mock import patch

from fastapi.testclient import TestClient

import app
from metrics import Metrics, Usage
from rate_limit import MinuteLimiter


def test_restart_preserves_metrics_and_pending_votes(tmp_path):
    path = tmp_path / "nested" / "metrics.sqlite3"
    initial = Metrics(path=path)
    initial.record(200, "miss", 123, Usage(calls=2))
    initial.record(503, "miss", 321, Usage(calls=3))
    token = initial.conversation_token()
    assert initial.finish_conversation(initial.conversation_token(), True)
    assert initial.finish_conversation(initial.conversation_token(), None)
    assert token.encode() not in path.read_bytes()

    # A new interpreter reopens the database and consumes the previous token.
    subprocess.run([sys.executable, "-c", """
import os
from metrics import Metrics
db = Metrics(path=os.environ["METRICS_DB_PATH"])
s = db.snapshot()
assert (s["requests"], s["gemini_calls"], s["server_errors"]) == (2, 5, 1)
assert s["average_ms"] == 222 and s["helpful"] == 1
assert db.finish_conversation(os.environ["TEST_TOKEN"], False)
"""], check=True, env={**os.environ, "METRICS_DB_PATH": str(path), "TEST_TOKEN": token})
    reopened = Metrics(path=path)
    assert reopened.snapshot()["unhelpful"] == 1
    assert not reopened.finish_conversation(token, True)


def test_multiple_workers_count_each_vote_once(tmp_path):
    path = tmp_path / "metrics.sqlite3"
    workers = [Metrics(clock=lambda: 600, path=path) for _ in range(4)]
    token = workers[0].conversation_token()

    def record(worker):
        worker.record(200, "hit", 1, Usage())
        return worker.finish_conversation(token, True)

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(record, workers * 5)) == 1
    data = workers[0].snapshot()
    assert data["requests"] == data["cache_hits"] == data["traffic"][-1]["requests"] == 20
    assert data["helpful"] == 1


def test_analytics_failure_does_not_lose_answer(monkeypatch):
    monkeypatch.setattr(app, "ask_limit", MinuteLimiter(2))
    error = sqlite3.OperationalError("unavailable")
    with patch.object(app.metrics, "record", side_effect=error), patch.object(
        app.metrics, "conversation_token", side_effect=error
    ):
        response = TestClient(app.app).post("/ask", json={"question": "Class timings"})
    assert response.status_code == 200
    assert "X-Conversation-Token" not in response.headers


def test_coverage_survives_restart_and_excludes_failures(tmp_path):
    path = tmp_path / "metrics.sqlite3"
    db = Metrics(path=path)
    work = Usage(topic="fees", outcome="unanswered")
    db.record(200, "miss", 1, work)
    db.record(503, "miss", 1, work)
    assert Metrics(path=path).snapshot()["coverage"] == [
        {"topic": "fees", "replies": 1, "unanswered": 1, "uncertain": 0}
    ]


def test_unavailable_startup_directory_recovers_without_restart(tmp_path, monkeypatch):
    directory = tmp_path / "blocked"
    directory.write_text("unavailable")
    db = Metrics(path=directory / "metrics.sqlite3")
    monkeypatch.setattr(app, "metrics", db)
    monkeypatch.setattr(app, "ask_limit", MinuteLimiter(5))
    monkeypatch.setenv("DASHBOARD_PASSWORD", "test-password")
    client = TestClient(app.app)
    dashboard = "/dashboard/data"
    auth = ("admin", "test-password")
    assert client.get(dashboard).status_code == 401
    failed = client.get(dashboard, auth=auth)
    assert failed.status_code == 503
    assert failed.headers["retry-after"] == "15"
    assert failed.headers["cache-control"] == "no-store"
    assert str(directory) not in failed.text
    body = {"question": "Class timings"}
    response = client.post("/ask", json=body)
    assert response.status_code == 200
    assert "X-Conversation-Token" not in response.headers
    directory.unlink()
    assert client.post("/ask", json=body).headers["X-Conversation-Token"]
    assert client.get(dashboard, auth=auth).json()["requests"] == 1


def test_feedback_rollback_and_retry_once(tmp_path, monkeypatch):
    path = tmp_path / "metrics.sqlite3"
    db = Metrics(path=path)
    monkeypatch.setattr(app, "metrics", db)
    token = db.conversation_token()
    body = {"token": token, "helpful": True}
    client = TestClient(app.app)
    # Fail after token consumption but before the vote can be committed.
    with db._connection() as connection:
        connection.execute("""CREATE TRIGGER fail_vote BEFORE UPDATE OF helpful ON totals
                            BEGIN SELECT RAISE(ABORT, 'private failure'); END""")
    failed = client.post("/feedback", json=body)
    assert failed.status_code == 503
    assert failed.headers["retry-after"] == "5"
    assert "private failure" not in failed.text and token not in failed.text
    assert db.snapshot()["helpful"] == 0
    with db._connection() as connection:
        connection.execute("DROP TRIGGER fail_vote")
    assert client.post("/feedback", json=body).status_code == 204
    assert client.post("/feedback", json=body).status_code == 410
    assert db.snapshot()["helpful"] == 1


def test_missing_database_is_not_silently_replaced(tmp_path, monkeypatch):
    path = tmp_path / "metrics.sqlite3"
    db = Metrics(path=path)
    monkeypatch.setattr(app, "metrics", db)
    body = {"token": db.conversation_token(), "helpful": None}
    saved = path.rename(tmp_path / "saved.sqlite3")
    client = TestClient(app.app)
    assert client.post("/feedback", json=body).status_code == 503
    assert not path.exists()
    saved.rename(path)
    assert client.post("/feedback", json=body).status_code == 204
    assert db.snapshot()["helpful"] == 0
