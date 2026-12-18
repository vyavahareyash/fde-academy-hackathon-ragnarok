"""Points by category only, never by question: for a sealed held-out set, the builders see this and nothing else.

Run:  python eval/by_category.py --key eval/heldout2/key.jsonl --answers h.jsonl
"""
import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import score  # noqa: E402  the official scorer's own check()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--key", required=True)
    p.add_argument("--answers", required=True)
    a = p.parse_args()
    keys = [json.loads(l) for l in open(a.key, encoding="utf-8") if l.strip()]
    answers = {r["id"]: r for r in (json.loads(l) for l in open(a.answers, encoding="utf-8") if l.strip())}
    scen = {}  # a scenario counts when every question in it passes
    for k in keys:
        ok, _ = score.check(k["expect"], answers.get(k["id"], {}).get("response"))
        s = scen.setdefault(k["scenario"], {"cat": k.get("category", "?"), "pts": k["points"], "ok": True})
        s["ok"] &= ok
    cats = collections.defaultdict(lambda: [0, 0, 0, 0])  # got points, of points, scenarios ok, scenarios
    for s in scen.values():
        c = cats[s["cat"]]
        c[0] += s["pts"] * s["ok"]; c[1] += s["pts"]; c[2] += s["ok"]; c[3] += 1
    print("| Category | Points | Scenarios |\n|---|---|---|")
    for name, (g, t, so, sn) in sorted(cats.items()):
        print(f"| {name} | {g}/{t} | {so}/{sn} |")
    g, t = sum(c[0] for c in cats.values()), sum(c[1] for c in cats.values())
    print(f"| **Total** | **{g}/{t} ({100 * g / t:.0f}%)** | {sum(c[2] for c in cats.values())}/{len(scen)} |")


if __name__ == "__main__":
    main()
