"""Compare saved baseline and final results without contacting Gemini."""
import json
from math import ceil
from statistics import mean, median

from eval.hybrid import EXPECTED, HERE, report
from eval.scoring import failures


def compare():
    baseline, final = [json.loads((HERE / name).read_text()) for name in
                       ("hybrid_results.json", "final_results.json")]
    cases = [case for name in ("test_set.json", "holdout.json")
             for case in json.loads((HERE / name).read_text())]
    assert len(final) == len(EXPECTED) == len({r["id"] for r in final}) == 88
    for case, old, new in zip(cases, baseline, final, strict=True):
        assert old["id"] == new["id"] == case["id"]
        assert old["question"] == new["question"] == case["question"]
        assert old["expected"] == new["expected"] == EXPECTED[case["id"]]
        for row in (new, old):
            assert failures(case, row["answer"]) == row["issues"]
    for name, rows in (("Baseline", baseline), ("Final", final)):
        print(name)
        report(rows)
        print("Rubric misses", [r["id"] for r in rows if r["issues"]])
        print("Source mismatches", [r["id"] for r in rows if r["sources"] != r["expected"]])
        hits = sum(len(set(r["sources"]) & set(r["expected"])) for r in rows)
        print("Matched IDs", hits, "returned", sum(len(r["sources"]) for r in rows),
              "expected", sum(len(r["expected"]) for r in rows))
    print("HTTP attempts", sum(r["http_attempts"] for r in final))
    for route in ("local", "gemini", "all"):
        times = sorted(r["latency_ms"] for r in final if route in ("all", r["route"]))
        print(route, "mean, median, p95, max (ms)",
              [round(t, 2) for t in (mean(times), median(times), times[ceil(.95*len(times))-1], max(times))])


if __name__ == "__main__":
    compare()
