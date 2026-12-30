import json
import re
from collections import Counter
from pathlib import Path

from eval.scoring import failures

directory = Path(__file__).parents[1] / "eval"
cases = json.loads((directory / "holdout.json").read_text(encoding="utf-8"))


def test_holdout_is_balanced_and_distinct():
    original = json.loads((directory / "test_set.json").read_text(encoding="utf-8"))
    assert len(cases) == 30
    assert sorted(Counter(c["category"] for c in cases).values()) == [5] * 6
    combined = original + cases
    assert len({c["id"] for c in combined}) == len(combined)
    questions = {re.sub(r"\W+", "", c["question"].casefold()) for c in combined}
    assert len(questions) == len(combined)


def test_holdout_rubrics():
    for case in cases:
        assert not failures(case, case["reference"]), case["id"]
        assert failures(case, ""), case["id"]
        if not case.get("refuse"):
            assert failures(case, "I don't have that information."), case["id"]
