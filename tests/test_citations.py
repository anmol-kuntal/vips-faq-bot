import json

from eval.citations import HERE, metrics
from knowledge import KB



def test_citation_cases_reference_current_entries():
    cases = json.loads((HERE / "citation_cases.json").read_text())
    valid = {s.id for s in KB.sources()}
    assert len({c["question"] for c in cases}) == len(cases)
    for case in cases:
        assert case["expected"] and set(case["expected"]) <= valid


def test_metrics_penalize_missing_and_extra_sources():
    rows = [
        {"expected": [1, 2], "model_ids": [2, 1, 1]},
        {"expected": [3, 4], "model_ids": [3]},
        {"expected": [5], "model_ids": [5, 99, 98]},
    ]
    assert metrics(rows, "model_ids") == (1, 3, 4, 6, 5)


def test_fee_notice_distinguishes_deadline_penalty_and_canteen():
    from bot import supported_ids

    entries = {s.id: s.text for s in KB.verified}
    penalty = entries[11] + " I cannot confirm online payment."
    assert supported_ids("Can I pay late fees online?", penalty, [8, 10, 11]) == [11]
    both = entries[10] + " " + penalty
    assert supported_ids("When are fees due and what is the penalty?", both, [11]) == [10, 11]
    mixed = penalty + " " + entries[8]
    assert supported_ids("Late fee and canteen payments?", mixed, [8, 11]) == [8, 11]


def test_attendance_sources_follow_answer_claims():
    from bot import supported_ids

    rule = "Term-end exams require 75% aggregate attendance."
    question = "Can I get condonation?"
    assert supported_ids(question, rule, []) == [1]
    full = rule + " Students below 70% aggregate are barred."
    assert supported_ids(question, full, [2, 2, 999]) == [1, 2]
    assert supported_ids("I have 75% attendance", "Please check with your office.", []) == []


def test_unknown_answers_do_not_acquire_sources():
    from bot import FALLBACK, supported_ids

    assert supported_ids("Library hours?", FALLBACK, [9]) == []
    assert supported_ids("Fees?", "I can only help with questions about VIPS.", [10]) == []
