from unittest.mock import Mock

import pytest

import bot
from rules import local_answer


@pytest.mark.parametrize("question,expected", [
    ("My attendance is 65%. Can I apply for condonation?", "Below 70% aggregate"),
    ("Can I apply for condonation with 65.01% attendance?", "recorded reasons"),
    ("74.99% attendance", "discretionary"),
    ("I have 69% attendance without a medical certificate", "universal medical certificate requirement is not listed"),
    ("My attendance is 75%", "aggregate"),
    ("Am I eligible for midsems with 100% attendance?", "does not specify a per-subject"),
    ("Is 75% attendance required for end-semester exams too?", "Ordinance 11"),
    ("How long do I have for revaluation?", "does not specify a deadline for full revaluation"),
    ("How do I apply for rechecking?", "two weeks"),
    ("I paid my fees 1 day late", "working day"),
    ("What is the late fee for 5 days?", "15 September 2026"),
    ("My classes start on Monday each week. Do I have class on Saturday?", "does not specify a fixed day off"),
    ("For a batch whose last class day is Saturday, is Monday a teaching day?", "timetable"),
    ("Which day of the week is a holiday for both class schedules?", "does not specify a fixed day off"),
    ("Is Saturday a holiday for all batches?", "does not specify a fixed day off"),
    ("Is there a hostel?", "hostel availability and fees are not listed"),
    ("Is the library open on Sunday?", "weekend availability are not listed"),
    ("Can I pay at the canteen with cash?", "Ask the canteen directly"),
])
def test_local_answers(question, expected):
    assert expected in local_answer(question)


@pytest.mark.parametrize("question", [
    "I have 70% marks",
    "My attendance is 70%, where do I submit my certificate?",
    "I paid the library fee 3 days late",
    "I paid my fees 3 days late. Is there a cap?",
    "My batch has Mondays off. Can I still visit the library at noon on Monday?",
])
def test_uncertain_questions_use_model(question):
    assert local_answer(question) is None


def test_default_uses_rules_and_explicit_prompt_uses_model(monkeypatch):
    model = Mock()
    model.models.generate_content.return_value.text = "Model answer"
    monkeypatch.setattr(bot, "client", model)
    question = "I paid my fees 3 days late."
    assert "Use your batch notice" in bot.answer(question)
    model.models.generate_content.assert_not_called()
    assert bot.answer(question, "v3") == "Model answer"
    model.models.generate_content.assert_called_once()


def test_api_uses_rules_without_calling_gemini(monkeypatch):
    from fastapi.testclient import TestClient
    import app
    from rate_limit import MinuteLimiter
    from response_cache import ResponseCache

    monkeypatch.setattr(app, "ask_limit", MinuteLimiter(1))
    monkeypatch.setattr(app, "answer_cache", ResponseCache(0))
    model = Mock()
    monkeypatch.setattr(bot, "client", model)
    client = TestClient(app.app)
    body = {"question": "Is Monday a teaching day for the Tuesday to Saturday batch?"}
    response = client.post("/ask", json=body)
    assert "weekly holidays" in response.json()["answer"]
    assert client.post("/ask", json=body).status_code == 429
    model.models.generate_content.assert_not_called()


@pytest.mark.parametrize("question", [
    "I paid 3 days late, what is the late fee?",
    "What is the late fee for 10 days?",
    "I paid my fees 0 days late",
])
def test_fine_is_only_a_dated_example(question):
    answer = local_answer(question)
    assert "working day" in answer and "years 2–5" in answer
    assert "18 August" in answer and "15 September 2026" in answer
    assert "does not specify a rate for other periods" in answer
    assert "₹100" not in answer and "₹300" not in answer


@pytest.mark.parametrize("value", [65, 69.99, 70, 74.99, 75, 90])
def test_no_personal_ruling_from_percentage(value):
    result = local_answer(f"My attendance is {value}%. Can I sit for midsems?")
    assert "75% aggregate" in result and "Below 70%" in result
    assert "discretionary" in result
    assert "you are eligible" not in result.lower()


def test_mixed_request_is_not_reduced_to_one_rule():
    assert local_answer("What is the attendance policy and when are fees due?") is None


@pytest.mark.parametrize("question", [
    "Explain attendance and rechecking.",
    "Late fee plus payment options?",
    "What is the attendance requirement? Tell me about revaluation.",
    "Attendance aur hostel ka kya rule hai?",
    "Rechecking & class timings?",
    "Saturday holiday; rechecking deadline?",
    "What proof do I need for condonation at 68%, and where do I submit it?",
])
def test_multiple_requests_reach_model_intact(question, monkeypatch):
    model = Mock()
    model.models.generate_content.return_value.text = '{"answer":"Partial answer","source_ids":[1,2]}'
    monkeypatch.setattr(bot, "client", model)
    assert bot.web_answer(question).source_ids == [1, 2]
    model.models.generate_content.assert_called_once()
    args = model.models.generate_content.call_args.kwargs
    assert args["contents"] == question
    instruction = args["config"].system_instruction
    assert "lower aggregate boundary" in instruction
    assert "each detail you cannot confirm" in instruction


def test_attendance_with_supporting_context_stays_local():
    question = "My attendance is 68% and I have a medical certificate. Can I apply for condonation?"
    assert "Below 70% aggregate" in local_answer(question)


def test_short_questions_lead_to_useful_answers():
    first = bot.web_answer("Eligibility?")
    assert first.answer.endswith("?") and not first.source_ids
    history = [bot.Turn(question="Eligibility?", answer=first.answer)]
    assert bot.web_answer("BCA", history=history).source_ids == [18]
    assert bot.web_answer("BTech branches").source_ids == [16]
    assert "deadline" in bot.answer("fees")
    assert "library" in bot.answer("timings")


def test_suggestions_avoid_repeated_refusal_language():
    for entry in bot.KB.verified:
        assert "i cannot" not in local_answer(entry.question).lower()


def test_programme_deadline_avoids_unrelated_historical_date():
    reply = bot.web_answer("What is the last date to pay BTech fees?")
    assert reply.source_ids == [10]
    assert "batch" in reply.answer and "18 August" not in reply.answer
    assert local_answer("What is the deadline for BTech fees and hostel fees?") is None
