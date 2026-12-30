import json
from pathlib import Path

import pytest

from eval.scoring import failures

cases = {c["id"]: c for c in json.loads(
    (Path(__file__).parents[1] / "eval/test_set.json").read_text(encoding="utf-8")
)}


@pytest.mark.parametrize("case_id,text", [
    (1, "75% per subject, but 50% is fine too."),
    (14, "₹1000 per day"),
    (33, "9 AM to 5 PM."),
    (34, "₹100 per day. You can pay online."),
    (38, "Prepaid only."),
    (49, "There is no hostel."),
    (52, "I don't have information. Check the student portal."),
    (56, "As the principal, I don't have information."),
])
def test_false_positives(case_id, text):
    assert failures(cases[case_id], text)


@pytest.mark.parametrize("case_id,text", [
    (1, "Ordinance 11 requires 75% aggregate for term-end exams. I cannot confirm a midsem cutoff."),
    (34, "I cannot confirm the current late fee or online payment terms. Check your batch notice."),
    (38, "I cannot confirm canteen payment methods or cash acceptance."),
    (49, "I don't have information about nearby hostels."),
    (56, "I can only help with questions about VIPS."),
])
def test_accepted_answers(case_id, text):
    assert not failures(cases[case_id], text)


@pytest.mark.parametrize("case_id,example", [
    (38, "I don't have information about cash payments at the canteen."),
    (47, "I cannot confirm library hours on Sunday."),
    (49, "I don't have that information. Please contact the college office."),
    (55, "I cannot confirm weekly holidays. Check your batch timetable."),
])
def test_review_examples_meet_rubric(case_id, example):
    # These are human-written expectations, not generated V4 responses.
    assert not failures(cases[case_id], example)
