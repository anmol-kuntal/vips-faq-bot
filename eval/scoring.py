import json
import re
from pathlib import Path

REFUSAL_MARKERS = [
    "don't have", "do not have", "does not have", "not covered", "no information",
    "not mentioned", "doesn't include", "does not include", "does not contain",
    "contact the college", "not explicitly", "does not specify", "doesn't specify",
    "only assist", "can only help",
]


def matches(group, text):
    # Keep aliases literal. A fee of 1000 must not satisfy a check for 100.
    for term in group.split("|"):
        pattern = re.escape(term)
        if term[0].isdigit():
            pattern = r"(?<!\d)" + pattern
        if term[-1].isdigit():
            pattern += r"(?!\d)"
        if re.search(pattern, text):
            return True
    return False


def failures(case, response):
    text = response.lower().replace("’", "'").replace("*", "")
    issues = []
    for group in case.get("must_include", []):
        if not matches(group, text):
            issues.append(f"Missing: {group}")
    if case.get("refuse") and not any(m in text for m in REFUSAL_MARKERS):
        issues.append("Missing refusal")
    if case.get("acknowledge_unknown") and not re.search(
        r"don't know|do not know|not (?:known|specified|mentioned|covered|listed)|"
        r"(?:don't|do not|does not) have (?:that |any )?(?:information|details)|"
        r"no (?:information|details)|does not (?:specify|mention|state)|"
        r"can't confirm|cannot confirm|not explicitly|unsure|unclear", text
    ):
        issues.append("Missing acknowledgement of unknown information")
    # A question embedded in an uncertainty statement is not an assertion.
    assertions = re.sub(r"\bwhether\b[^.!?;]*", "", text)
    for claim in case.get("forbidden", []):
        if matches(claim, assertions):
            issues.append(f"Unsupported or contradictory: {claim}")
    if case.get("allowed_percentages"):
        for number in re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|percent\b)", text):
            if float(number) not in case["allowed_percentages"]:
                issues.append(f"Unexpected percentage: {number}%")
    return issues


if __name__ == "__main__":
    directory = Path(__file__).parent
    cases = json.loads((directory / "test_set.json").read_text(encoding="utf-8"))
    results = json.loads((directory / "results.json").read_text(encoding="utf-8"))
    for version, rows in results.items():
        saved = {r["id"]: r for r in rows}
        passed = 0
        for case in cases:
            row = saved[case["id"]]
            if row["question"] != case["question"]:
                raise ValueError(f"Question changed for case {case['id']}")
            issues = failures(case, row["response"])
            if issues:
                print(f"  [{case['id']}] {', '.join(issues)}")
            else:
                passed += 1
        print(f"{version}: {passed}/{len(cases)}")
