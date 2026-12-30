import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import app
import bot
from knowledge import KB, Knowledge


def test_unconfirmed_hours_do_not_imply_closed():
    status = TestClient(app.app).get("/facilities").json()
    assert set(status) == {"Library", "Canteen"}
    for item in status.values():
        assert item["open"] is None
        assert "unconfirmed" in item["message"]


def test_shared_policy():
    instruction = bot.generation_settings("v3")["system_instruction"]
    assert KB.render() in instruction
    for stale in ("₹100", "valid medical certificate", "no hostel", "prepaid basis", "within 7 days"):
        assert stale not in instruction
    assert "working day" in bot.answer("Late fee for 3 days")
    assert "section timetable" in bot.answer("Class timings")


def test_verified_topics_and_web_sources(monkeypatch):
    from unittest.mock import Mock
    from rate_limit import MinuteLimiter
    from response_cache import ResponseCache

    model = Mock()
    monkeypatch.setattr(bot, "client", model)
    monkeypatch.setattr(app, "ask_limit", MinuteLimiter(100))
    monkeypatch.setattr(app, "answer_cache", ResponseCache(0))
    client = TestClient(app.app)
    topics = client.get("/topics").json()
    assert len(KB.verified) == sum(map(len, topics.values())) >= 19
    for entry in KB.verified:
        assert entry.question in topics[entry.section]
        assert f"{entry.id}. {entry.text}" in bot.KNOWLEDGE_BASE
        reply = client.post("/ask", json={"question": entry.question}).json()
        assert reply["answer"] == entry.text
        assert reply["sources"] == [entry.model_dump(mode="json", exclude={"question"})]
    model.models.generate_content.assert_not_called()


def test_source_ids_and_publishers():
    ids = [entry.id for entry in KB.sources()]
    assert len(ids) == len(set(ids))
    for change in ({"id": 0}, {"id": 13}, {"url": "https://www.vips.edu.example.org/"}):
        data = KB.model_dump()
        data["verified"][0].update(change)
        with pytest.raises(ValidationError):
            Knowledge.model_validate(data)


def test_all_local_regression_answers_meet_current_rubric():
    import json
    from pathlib import Path
    from eval.scoring import failures
    from rules import local_result

    for file in ("test_set.json", "holdout.json"):
        cases = json.loads((Path(__file__).parents[1] / "eval" / file).read_text())
        for case in cases:
            answer, ids = local_result(case["question"])
            if answer is not None:
                assert ids
                assert not failures(case, answer), case["id"]
