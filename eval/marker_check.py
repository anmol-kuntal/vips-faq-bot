import json
from pathlib import Path
if __package__:
    from .scoring import REFUSAL_MARKERS
else:
    from scoring import REFUSAL_MARKERS

HERE = Path(__file__).parent
results = json.loads((HERE / "results.json").read_text(encoding="utf-8"))

only = {}
for v, rows in results.items():
    for c in rows:
        if not c.get("refuse"):
            continue
        resp = c["response"]
        hits = [m for m in REFUSAL_MARKERS if m in resp.lower()]
        if len(hits) == 1:
            only.setdefault(hits[0], []).append((v, c["id"], resp[:100]))

for m in REFUSAL_MARKERS:
    print(f"{m!r}: needed for {len(only.get(m, []))} answer(s)")
    for v, i, r in only.get(m, []):
        print(f"    {v} [{i}] {r}")