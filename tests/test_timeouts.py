from threading import Event
from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

import app
import bot
from metrics import Metrics
from rate_limit import MinuteLimiter
from response_cache import ResponseCache


@pytest.fixture
def generate(monkeypatch):
    generate = Mock()
    monkeypatch.setattr(bot.client.models, "generate_content", generate)
    monkeypatch.setattr(bot, "MODELS", ["test"])
    monkeypatch.setattr(bot.time, "sleep", Mock())
    monkeypatch.setattr(app, "metrics", Metrics())
    monkeypatch.setattr(app, "answer_cache", ResponseCache(300))
    monkeypatch.setattr(app, "ask_limit", MinuteLimiter(10))
    return generate


@pytest.mark.parametrize("failure,status", [(httpx.ReadTimeout, 504), (httpx.ConnectError, 503)])
def test_transport_failure_is_safe_and_retryable(generate, failure, status):
    generate.side_effect = failure("private detail")
    body = {"question": "Where is my classroom?"}
    with TestClient(app.app) as client:
        response = client.post("/ask", json=body)
        assert response.status_code == status
        assert "private detail" not in response.text
        assert generate.call_count == 3
        generate.side_effect = None
        generate.return_value.text = '{"answer":"Recovered","source_ids":[]}'
        assert client.post("/ask", json=body).json()["answer"] == "Recovered"
        assert generate.call_count == 4


def test_stalled_sdk_returns_before_worker_finishes(generate, monkeypatch):
    monkeypatch.setattr(bot, "MIN_GEMINI_DEADLINE", 0.01)
    release = Event()
    monkeypatch.setattr(bot, "MODEL_BUDGET", 0.1)

    def stall(**kwargs):
        assert release.wait(3)
        return Mock(text="late answer")

    generate.side_effect = stall
    try:
        with pytest.raises(bot.ModelTimeout):
            bot.answer("Where is my classroom?")
        assert generate.call_count == 1
    finally:
        release.set()


def test_retry_uses_remaining_budget(generate, monkeypatch):
    clock = [0]
    monkeypatch.setattr(bot, "time", Mock(monotonic=lambda: clock[0],
                                          sleep=Mock(side_effect=lambda delay: clock.__setitem__(0, clock[0] + delay))))
    def timeout(**kwargs):
        clock[0] += 8.5
        raise httpx.ReadTimeout("slow")

    generate.side_effect = timeout
    with pytest.raises(bot.ModelTimeout):
        bot.answer("Where is my classroom?")
    assert [c.kwargs["config"].http_options.timeout for c in generate.call_args_list] == [15000, 10500]
    bot.time.sleep.assert_called_once_with(1)


def test_fallback_shares_deadline(generate, monkeypatch):
    monkeypatch.setattr(bot, "MODELS", ["first", "second"])
    monkeypatch.setattr(bot, "time", Mock(monotonic=Mock(side_effect=[0, 0, 0, 10, 10])))
    generate.side_effect = [httpx.ReadTimeout("slow"), Mock(text="ok")]
    assert bot.answer("Where is my classroom?") == "ok"
    assert [c.kwargs["config"].http_options.timeout for c in generate.call_args_list] == [15000, 10000]


def test_fallback_skips_deadlines_below_gemini_minimum(generate, monkeypatch):
    monkeypatch.setattr(bot, "MODELS", ["first", "second"])
    monkeypatch.setattr(bot, "time", Mock(monotonic=Mock(side_effect=[0, 0, 0, 10.1])))
    generate.side_effect = httpx.ReadTimeout("slow")
    with pytest.raises(bot.ModelTimeout):
        bot.web_answer("Where is my classroom?")
    assert generate.call_count == 1
    assert generate.call_args.kwargs["config"].http_options.timeout >= 10000
