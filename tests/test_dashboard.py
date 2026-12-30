from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient
from google.genai import errors

import app
from metrics import Metrics, Usage
from rate_limit import MinuteLimiter
from response_cache import ResponseCache


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("DASHBOARD_PASSWORD", "test-password")
    monkeypatch.setattr(app, "metrics", Metrics())
    monkeypatch.setattr(app, "ask_limit", MinuteLimiter(4))
    monkeypatch.setattr(app, "answer_cache", ResponseCache(300))
    return TestClient(app.app)


AUTH = ("admin", "test-password")


@pytest.mark.parametrize("path", ["/dashboard", "/dashboard/data"])
def test_private_dashboard(client, monkeypatch, path):
    assert client.get(path).status_code == 401
    assert client.get(path, auth=("admin", "wrong")).status_code == 401
    response = client.get(path, auth=AUTH)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert client.get("/static/dashboard.html").status_code == 404
    monkeypatch.delenv("DASHBOARD_PASSWORD")
    assert client.get(path, auth=AUTH).status_code == 404


def test_traffic_and_privacy(client):
    def send(question):
        return client.post("/ask", json={"question": question}).status_code

    assert send("") == 422
    assert send("What is the late fee?") == 200
    assert send("What is the late fee?") == 200
    transient = errors.ServerError(503, {"error": {"message": "busy"}})
    permanent = errors.ClientError(400, {"error": {"message": "secret"}})
    with patch("bot.client") as model, patch("bot.time.sleep"), patch("bot.MODELS", ["mock"]):
        model.models.generate_content.side_effect = [
            transient, Mock(text='{"answer":"private response","source_ids":[]}'), permanent
        ]
        assert send("private question") == 200
        assert send("another question") == 503
        assert send("limited") == 429
    client.get("/health")
    response = client.get("/dashboard/data", auth=AUTH)
    data = response.json()
    assert data["requests"] == sum(b["requests"] for b in data["traffic"]) == 6
    assert data["local"] == data["cache_hits"] == data["limited"] == 1
    assert data["lookups"] == 4
    assert data["gemini_calls"] == 3
    assert data["gemini_requests"] == data["client_errors"] == 2
    assert data["server_errors"] == 1
    assert not any(word in response.text for word in ["private", "test-password", "secret", "testclient"])


def test_interval_expiration_and_latency():
    now = [0]
    metrics = Metrics(lambda: now[0])
    assert metrics.snapshot()["average_ms"] is None
    metrics.record(200, "disabled", 100, Usage(local=True))
    now[0] = 3600
    metrics.record(200, "disabled", 200, Usage(calls=1))
    data = metrics.snapshot()
    assert data["average_ms"] == 150
    assert len(data["traffic"]) == 12
    assert sum(b["requests"] for b in data["traffic"]) == 1
    assert data["lookups"] == 0


def test_separate_conversations_receive_independent_votes(client):
    body = {"question": "What is the late fee?"}
    tokens = [client.post("/ask", json=body).headers["X-Conversation-Token"] for _ in range(2)]
    assert tokens[0] != tokens[1]
    for token, helpful in zip(tokens, [True, False]):
        vote = {"token": token, "helpful": helpful}
        assert client.post("/feedback", json=vote).status_code == 204
        assert client.post("/feedback", json=vote).status_code == 410
    response = client.get("/dashboard/data", auth=AUTH)
    data = response.json()
    assert data["requests"] == 2 and data["cache_hits"] == 1
    assert data["helpful"] == data["unhelpful"] == 1
    assert not app.metrics.finish_conversation(tokens[0], True)
    assert all(value not in response.text for value in [*tokens, body["question"]])


def test_invalid_votes(client):
    rejected = client.post("/ask", json={"question": ""})
    assert "X-Conversation-Token" not in rejected.headers
    vote = {"token": "x" * 32, "helpful": False}
    assert client.post("/feedback", json=vote).status_code == 410
    assert client.post("/feedback", json={**vote, "helpful": "yes"}).status_code == 422
    assert client.post("/feedback", json={**vote, "question": "private"}).status_code == 422
    assert app.metrics.snapshot()["unhelpful"] == 0


def test_feedback_expiry_and_concurrent_submission():
    from concurrent.futures import ThreadPoolExecutor

    now = [0]
    metrics = Metrics(lambda: now[0])
    expired = metrics.conversation_token()
    now[0] = 3600
    assert not metrics.finish_conversation(expired, False)
    token = metrics.conversation_token()
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(lambda _: metrics.finish_conversation(token, True), range(10))) == 1
    assert metrics.snapshot()["helpful"] == 1


def test_conversation_shares_one_rating_across_turns(client):
    header = "X-Conversation-Token"
    first = client.post("/ask", json={"question": "What is the late fee?"})
    token = first.headers[header]
    for question in ("Class timings", "What is the late fee?"):
        response = client.post("/ask", json={"question": question}, headers={header: token})
        assert response.headers[header] == token
    assert app.metrics.snapshot()["requests"] == 3
    vote = {"token": token, "helpful": True}
    assert client.post("/feedback", json=vote).status_code == 204
    assert client.post("/feedback", json=vote).status_code == 410
    data = client.get("/dashboard/data", auth=AUTH).json()
    assert data["requests"] == 3 and data["helpful"] == 1
    fresh = client.post("/ask", json={"question": "Class timings"}, headers={header: token})
    assert fresh.headers[header] != token


def test_skip_ends_without_rating(client):
    token = client.post("/ask", json={"question": "Class timings"}).headers["X-Conversation-Token"]
    assert client.post("/feedback", json={"token": token, "helpful": None}).status_code == 204
    assert client.post("/feedback", json={"token": token, "helpful": True}).status_code == 410
    data = client.get("/dashboard/data", auth=AUTH).json()
    assert data["helpful"] == data["unhelpful"] == 0


def test_active_conversations_extend_expiry():
    now = [0]
    metrics = Metrics(lambda: now[0])
    token = metrics.conversation_token()
    now[0] = 3500
    assert metrics.conversation_token(token) == token
    now[0] = 4000
    assert metrics.finish_conversation(token, True)


def test_coverage_includes_cache_and_separates_uncertainty(client):
    from bot import CitedAnswer, FALLBACK

    question = "How many library books can private-student borrow?"
    with patch("app.web_answer", return_value=CitedAnswer(answer=FALLBACK, source_ids=[])) as model:
        for _ in range(2):
            assert client.post("/ask", json={"question": question}).status_code == 200
        model.assert_called_once()
    client.post("/ask", json={"question": "What are the library hours?"})
    client.post("/ask", json={"question": ""})
    response = client.get("/dashboard/data", auth=AUTH)
    assert response.json()["coverage"] == [
        {"topic": "library", "replies": 3, "unanswered": 2, "uncertain": 1}
    ]
    assert "private-student" not in response.text
    assert "Unanswered questions" in client.get("/dashboard", auth=AUTH).text


def test_coverage_uses_context_and_excludes_clarification_and_refusal():
    body = app.AskRequest(question="What about weekends?", history=[
        {"question": "Canteen hours?", "answer": "Unknown"}
    ])
    assert app.classify_reply(body, app.FALLBACK) == ("canteen", "unanswered")
    assert app.classify_reply(body, "Which facility?") == (None, None)
    assert app.classify_reply(body, "I can only help with questions about VIPS.") == (None, None)
    assert app.classify_reply(app.AskRequest(question="Library and hostel?"), app.FALLBACK) == (
        "multiple", "unanswered"
    )
