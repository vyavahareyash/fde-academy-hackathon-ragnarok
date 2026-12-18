"""Can the reranker's top score tell "the data answers this" from "it doesn't"? Prints both distributions.

Positives: the 39 retrieval questions (each has a deciding clause in the data).
Negatives: questions LaneSure's motor-claims data cannot answer, written generically (other lines of insurance,
other products, facts the documents never give). Not taken from any test set.
Run:  python eval/relevance_floor.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app")]
os.environ.setdefault("LLM_MOCK", "1")
import kb as kb_mod  # noqa: E402
from index import Filter, _reranker, RERANK_MODEL  # noqa: E402

NEGATIVE = [
    "What is the waiting period for pre-existing diseases?",
    "Does the policy cover maternity expenses?",
    "What is the free-look period for a term life policy?",
    "How much is the cover for loss of baggage on an international trip?",
    "Is ambulance cover included and up to what amount per hospitalisation?",
    "What is the premium for a two-wheeler comprehensive policy in Chennai?",
    "Who is LaneSure's chief executive officer?",
    "What is the sum insured for the owner-driver personal accident cover?",
    "How many cashless hospitals are in LaneSure's network?",
    "What is the maximum home insurance cover for jewellery?",
    "Can I port my health policy from another insurer?",
    "What does the critical illness rider pay on diagnosis?",
]

IDX = kb_mod.get().index
CE = _reranker(RERANK_MODEL)


def top(q):
    hits = IDX.search(q, k=5, f=Filter("claims_executive", rules_only=True), rerank=RERANK_MODEL)
    return max(CE.rerank(q, [f"{c.locator} {c.meta.get('title', '')} {c.text[:1000]}" for c in hits])) if hits else -99


pos = sorted(top(json.loads(l)["q"]) for l in open(os.path.join(ROOT, "eval", "retrieval.jsonl"), encoding="utf-8"))
neg = sorted(top(q) for q in NEGATIVE)
print("answerable  (lowest first):", [round(s, 1) for s in pos])
print("unanswerable (highest last):", [round(s, 1) for s in neg])
print(f"gap: lowest answerable {pos[0]:.1f}, highest unanswerable {neg[-1]:.1f}")
