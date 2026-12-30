import argparse
import hashlib
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

from google.genai import errors

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import bot
from eval.scoring import failures

HERE = Path(__file__).parent
CACHE_FILE = HERE / "cache.json"
PAUSE = 2

def load_cache():
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    return {}


def save_cache(cache):
    CACHE_FILE.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")


def cache_key(case, version):
    inputs = {
        "question": case["question"],
        "models": bot.MODELS,
        "settings": bot.generation_settings(version),
    }
    payload = json.dumps(inputs, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return f"{version}:{case['id']}:{hashlib.sha256(payload).hexdigest()}"


def get_response(case, version, cache):
    key = cache_key(case, version)
    if key in cache:
        return cache[key]
    for attempt in range(8):
        try:
            response = bot.answer(case["question"], version)
            break
        except errors.APIError as e:
            if e.code not in (500, 503, 504) or attempt == 7:
                raise
            wait = 15 * (attempt + 1)
            print(f"  model busy ({e.code}), waiting {wait}s")
            time.sleep(wait)
    cache[key] = response
    save_cache(cache)
    time.sleep(PAUSE)
    return response


def run(version, cases, cache):
    results, by_cat = [], defaultdict(list)
    for case in cases:
        response = get_response(case, version, cache)
        issues = failures(case, response)
        ok = not issues
        by_cat[case["category"]].append(ok)
        results.append({**case, "response": response, "passed": ok, "issues": issues})
    total = sum(r["passed"] for r in results)
    print(f"\n=== Prompt {version}: {total}/{len(cases)} = {100 * total / len(cases):.1f}% ===")
    for cat, oks in by_cat.items():
        print(f"  {cat:13s} {sum(oks)}/{len(oks)}")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--holdout", action="store_true", help="Use the separate 30-case evaluation")
    parser.add_argument("versions", nargs="*", metavar="VERSION")
    args = parser.parse_args()
    dataset = "holdout.json" if args.holdout else "test_set.json"
    cases = json.loads((HERE / dataset).read_text(encoding="utf-8"))
    versions = args.versions or (["v3", "v4"] if args.holdout else ["v1", "v2"])
    if any(v not in bot.PROMPTS for v in versions):
        parser.error("Unknown prompt version")
    cache = load_cache()
    all_results = {}
    try:
        for v in versions:
            all_results[v] = run(v, cases, cache)
    except errors.APIError as e:
        print(f"\nStopped on API error {e.code}. Answers so far are saved. Run the same command again later.")
        sys.exit(1)

    out = HERE / ("holdout_results.json" if args.holdout else "results.json")
    out.write_text(json.dumps(all_results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nFull answers saved to {out}")
    for v, res in all_results.items():
        fails = [r for r in res if not r["passed"]]
        print(f"\nFailures for {v}:")
        for r in fails:
            print(f"  [{r['id']}] {r['question']} — {r['issues']}\n      -> {r['response'][:150]}")