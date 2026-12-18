"""Speed and cost per answer, from the JSON lines the app prints (one per question, no question text or PII).
Usage: python app/app.py > server.log  ...run questions...  then  python eval/metrics.py server.log"""
import json
import statistics
import sys

rows = []
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    if line.startswith("{") and '"llm_calls"' in line:
        rows.append(json.loads(line))
if not rows:
    sys.exit("no metric lines found")
ms = sorted(r["ms"] for r in rows)
calls = [r["llm_calls"] for r in rows]
print(f"questions: {len(rows)}")
print(f"median ms: {statistics.median(ms):.0f}   p95 ms: {ms[min(len(ms) - 1, int(0.95 * len(ms)))]}")
print(f"model calls per question: {statistics.mean(calls):.2f}   answered with zero model calls: "
      f"{sum(c == 0 for c in calls) / len(calls):.0%}")
print(f"refused: {sum(r['refused'] for r in rows)}   with a short value: {sum(r['value_set'] for r in rows)}")
