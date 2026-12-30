import json
from unittest.mock import Mock

import pytest

import bot


def turn(question):
    return bot.Turn(question=question, answer="Previous answer")


@pytest.mark.parametrize("question", ["Can I apply for a scholarship?", "Where is the hostel?", "Is there a scholarship?"])
def test_new_topic_omits_previous_messages(monkeypatch, question):
    generate = Mock(return_value=Mock(text='{"answer":"Unknown","source_ids":[]}'))
    monkeypatch.setattr(bot.client.models, "generate_content", generate)
    bot.web_answer(question, history=[turn("What is the attendance rule?")])
    assert generate.call_args.kwargs["contents"] == question


def test_follow_up_and_return_to_earlier_subject():
    library = turn("When does the library open?")
    saturday = turn("And on Saturday?")
    fees = turn("When are the fees due?")
    history = [library, saturday, fees]
    assert bot.relevant_turns("Can I pay online?", history) == [fees]
    assert bot.relevant_turns("Back to the library, what about Sundays?", history) == [library, saturday]
    assert bot.relevant_turns("What about the hostel?", history) == [fees]
    assert bot.relevant_turns("Does B.Tech have placements?", history) == []


def test_ambiguous_facility_reference_asks_before_answering():
    history = [turn("Is there a library and canteen?")]
    result = bot.web_answer("When does it close?", history=history)
    assert result.answer == "Do you mean the library or the canteen?"
    assert result.source_ids == []


def test_percentage_after_switch_does_not_assume_attendance():
    history = [turn("What attendance do I need?"), turn("Library hours?")]
    result = bot.web_answer("What if mine is 68%?", history=history)
    assert "Which percentage" in result.answer
    assert result.source_ids == []


def test_context_keeps_only_latest_topic_for_cli(monkeypatch):
    generate = Mock(return_value=Mock(text="Unknown"))
    monkeypatch.setattr(bot.client.models, "generate_content", generate)
    history = [turn("How much are semester fees?"), turn("Is there a hostel?")]
    bot.answer("Can I visit it?", history=history)
    data = json.loads(generate.call_args.kwargs["contents"])
    assert data["history"] == [history[-1].model_dump()]


@pytest.mark.parametrize("choice,source", [("The library", 9), ("Canteen", 8)])
def test_facility_clarification_resolves_to_correct_source(choice, source):
    history = [turn("Library and canteen hours?")]
    question = "Is it open?"
    clarification = bot.web_answer(question, history=history)
    history.append(bot.Turn(question=question, answer=clarification.answer))
    assert bot.web_answer(choice, history=history).source_ids == [source]


def test_returns_to_named_topic_after_switch():
    history = [turn("Library hours?"), turn("Library on Saturday?"), turn("Fees?")]
    assert bot.relevant_turns("What about the library?", history) == history[:2]
