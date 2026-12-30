from unittest.mock import Mock

import httpx
import pytest
from fastapi.testclient import TestClient

import app
import bot
import faculty
from rate_limit import MinuteLimiter
from response_cache import ResponseCache


@pytest.fixture
def directory(monkeypatch):
    monkeypatch.setattr(faculty, "_cache", ResponseCache(3600, capacity=3))
    monkeypatch.setattr(app, "answer_cache", ResponseCache(0))
    monkeypatch.setattr(app, "ask_limit", MinuteLimiter(5))
    monkeypatch.setattr(bot, "client", Mock())

    def page(method, url, **kwargs):
        from contextlib import nullcontext
        path = httpx.URL(url).path
        html = f"""<a href="/unrelated">Wrong person</a>
        <a href="{path}/example"><span>Dr<!-- --> Example</span>
        <span>Professor &amp; Dean</span></a>"""
        return nullcontext(httpx.Response(200, request=httpx.Request(method, url),
                                           headers={"content-type": "text/html"}, text=html))

    stream = Mock(side_effect=page)
    monkeypatch.setattr(faculty.httpx, "stream", stream)
    return stream


def test_directory_sources_and_cache(directory):
    with TestClient(app.app) as client:
        response = client.post("/ask", json={"question": "btech faculty details"})
        assert response.status_code == 200
        data = response.json()
        assert len(data["sources"]) == 3
        assert "Dr Example (Professor & Dean)" in data["answer"]
        assert "Wrong person" not in data["answer"]
        assert all(s["url"].startswith(faculty.ROOT) for s in data["sources"])
        reply = client.post("/ask", json={"question": "B.Tech CSE faculty list"}).json()
        assert [s["id"] for s in reply["sources"]] == [101]
        assert directory.call_count == 3
        bot.client.models.generate_content.assert_not_called()


def test_directory_unavailable_keeps_link(directory):
    directory.side_effect = httpx.ReadTimeout("private")
    reply = bot.web_answer("electronics faculty")
    assert "couldn’t load" in reply.answer and "private" not in reply.answer
    assert str(reply.directories[0].url) == faculty.directory_url("electronics")
    bot.client.models.generate_content.assert_not_called()


@pytest.mark.parametrize("question", ["BCA faculty", "B.Tech fees and faculty",
                                      "Faculty salaries in CSE", "BTech faculty https://example.com"])
def test_other_requests_do_not_trigger_web_fetch(question, directory):
    assert faculty.faculty_answer(question) is None
    directory.assert_not_called()


def test_faculty_clarification_routes_department(directory):
    first = bot.web_answer("faculty")
    assert first.answer.endswith("?")
    history = [bot.Turn(question="faculty", answer=first.answer)]
    assert bot.web_answer("CSE", history=history).source_ids == [101]
