"""Retrieval recall@1 and recall@5 on eval/retrieval.jsonl, overall and by source type, with ablations.

Usage: python eval/recall.py            (no answer model is called: it scores the search only)
A hit means a chunk from the expected file with the expected locator is in the top k."""
import contextlib
import io
import json
import os
import re
import sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
with contextlib.redirect_stdout(io.StringIO()):
    import answer
    import kb as kb_mod
    from index import Filter

IDX = kb_mod.get().index


def ranked(q, role="claims_executive", rules_filter=True, **kw):
    names_record = any(re.search(p, q, re.I) for _, p in answer.DOC_KINDS)
    return IDX.search(q, k=5, f=Filter(role, rules_only=rules_filter and not names_record), **kw)  # as rule lookup does


def hit(chunks, item, k):
    return any(item["file"] in c.file and c.locator == item["locator"] for c in chunks[:k])


def run(items, **kw):
    by, misses = defaultdict(lambda: [0, 0, 0]), []
    for it in items:
        r = ranked(it["q"], **kw)
        for key in ("all", it["type"]):
            by[key][0] += 1
            by[key][1] += hit(r, it, 1)
            by[key][2] += hit(r, it, 5)
        if not hit(r, it, 5):
            misses.append(it["q"])
    return by, misses


items = [json.loads(line) for line in open(os.path.join(os.path.dirname(__file__), "retrieval.jsonl"), encoding="utf-8")]
full, misses = run(items)
print(f"{len(items)} questions, {len(IDX.chunks)} chunks, embeddings {'on' if IDX.vecs is not None else 'OFF'}\n")
print("| Source type | Questions | Recall@1 | Recall@5 |\n|---|---|---|---|")
for key in ["all", "text_pdf", "scan", "image", "audio", "spreadsheet", "word"]:
    n, h1, h5 = full[key]
    if n:
        print(f"| {key} | {n} | {h1 / n:.0%} | {h5 / n:.0%} |")
print("\n| Search | Recall@1 | Recall@5 |\n|---|---|---|")
for name, kw in [("hybrid: BM25 + embeddings, RRF (shipped)", {}),
                 *[(f"hybrid + rerank top 20: {m}", {"rerank": m}) for m in (
                     "Xenova/ms-marco-MiniLM-L-6-v2", "Xenova/ms-marco-MiniLM-L-12-v2",
                     "jinaai/jina-reranker-v1-tiny-en", "jinaai/jina-reranker-v1-turbo-en")],
                 ("BM25 only (prior, abbreviations, filter)", {"mode": "bm25"}),
                 ("embeddings only", {"mode": "dense"}),
                 ("hybrid without authority prior", {"prior": False}),
                 ("hybrid without abbreviation expansion", {"abbrev": False}),
                 ("hybrid without rules-only filter", {"rules_filter": False}),
                 ("plain BM25 (no prior, no abbreviations, no filter)",
                  {"mode": "bm25", "prior": False, "abbrev": False, "rules_filter": False})]:
    n, h1, h5 = run(items, **kw)[0]["all"]
    print(f"| {name} | {h1 / n:.0%} | {h5 / n:.0%} |")
if misses:
    print("\nMissed at 5:\n" + "\n".join(f"- {q}" for q in misses))
