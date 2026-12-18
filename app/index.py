"""Search over chunks: BM25 (with an authority prior and abbreviation expansion) and local embeddings, fused by RRF; metadata filter applied to the fused ranking."""
import os
import re
from dataclasses import dataclass

import numpy as np
from rank_bm25 import BM25Okapi

import config

STOP = set("a an the of to in on for and or is are be by at as it its this that with from what how does do".split())


# Indian motor-insurance shorthand people type; expanded on the query side only
ABBREV = {"rc": "registration certificate", "dl": "driving licence", "ncb": "no claim bonus",
          "zd": "zero depreciation", "od": "own damage", "tp": "third party", "fir": "first information report",
          "idv": "insured declared value", "ev": "electric", "puc": "pollution under control"}


def tokens(text):
    return [w for w in re.findall(r"\w+", text.lower()) if w not in STOP]


def expand(text):
    """The query with shorthand spelt out in place ("RC book" -> "RC (registration certificate) book"), for the
    reranker, which reads words rather than tokens."""
    return re.sub(r"\b\w+\b", lambda m: f"{m.group(0)} ({ABBREV[m.group(0).lower()]})"
                  if m.group(0).lower() in ABBREV else m.group(0), text)


def query_tokens(text):
    out = tokens(text)
    return out + [x for w in out if w in ABBREV for x in ABBREV[w].split()]


@dataclass
class Filter:
    role: str
    version: int | None = None  # wording version that governs; None = the one in force today
    region: str | None = None
    include_not_in_force: bool = False
    rules_only: bool = False  # leave out records of single claims (calls, chats, letters, notes, emails)


RECORD_TYPES = {"email_log", "transcript", "field_note", "letter", "recording", "chat", "siu"}


def allowed(c, f, today_version):
    m = c.meta
    if m["tier"] == "noise" or (f.rules_only and m["doc_type"] in RECORD_TYPES):
        return False
    # restricted wins over not-in-force: a draft or archived SIU file is still SIU
    if (m["tier"] == "restricted" or m.get("restricted") or m["doc_type"] == "siu") and f.role != "claims_manager":
        return False
    if m["tier"] == "not_in_force" and not f.include_not_in_force:
        return False
    if m["doc_type"] == "wording" and m["status"] == "in_force":
        want = f.version or today_version
        if want and str(m["version"]) != str(want):
            return False
    if f.region and m["region"] not in ("all", f.region):
        return False
    return True


BM25_WEIGHT = 1.0  # weight of the BM25 ranking in the fusion; embeddings weigh 1


class Index:
    def __init__(self, chunks):
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokens(f"{c.locator} {c.meta.get('title', '')} {c.text}") for c in chunks])
        live = [(c.meta["effective_from"], c.meta["version"]) for c in chunks
                if c.meta["doc_type"] == "wording" and c.meta["status"] == "in_force"
                and c.meta["effective_from"] and c.meta["effective_from"] <= config.TODAY]
        self.today_version = max(live)[1] if live else None
        self.embedder, self.vecs = _embedder(), None
        if self.embedder:  # about 5 s for 660 chunks on a laptop CPU
            self.vecs = _unit(np.array(list(self.embedder.embed(
                [f"{c.meta.get('title', '')} {c.text[:1000]}" for c in chunks]))))

    def search(self, query, k=8, f=None, mode="hybrid", prior=True, abbrev=True, w_bm25=BM25_WEIGHT,
               rerank=None):
        """mode: bm25, dense or hybrid (reciprocal rank fusion, k=60). Falls back to bm25 without embeddings."""
        raw = self.bm25.get_scores(query_tokens(query) if abbrev else tokens(query))
        # authority prior (manual section 2): a wording clause outranks an FAQ answer with the same words
        bm = [s * (1 + 0.1 * (8 - c.meta["authority"])) if prior else s for s, c in zip(raw, self.chunks)]
        bm_order = [i for i in sorted(range(len(bm)), key=lambda i: -bm[i]) if bm[i] > 0]
        if mode == "bm25" or self.vecs is None:
            order = bm_order
        else:
            dense = self.vecs @ _unit(np.array(list(self.embedder.query_embed(query))))[0]
            dense_order = list(np.argsort(-dense))
            if mode == "dense":
                order = dense_order
            else:
                rrf = {}
                for w, ranks in ((w_bm25, bm_order), (1.0, dense_order)):
                    for r, i in enumerate(ranks):
                        rrf[i] = rrf.get(i, 0) + w / (RRF_K + r)
                order = sorted(rrf, key=lambda i: -rrf[i])
        if claim := re.search(r"CL-\d{2}-\d{7}", query):  # a question naming a claim wants that claim's records first
            from policy import _claim_text
            order = sorted(order, key=lambda i: claim.group(0) not in _claim_text(self.chunks[i].text))
        out = [self.chunks[i] for i in order if f is None or allowed(self.chunks[i], f, self.today_version)]
        if rerank and (ce := _reranker(rerank)) and out:
            # a cross-encoder reads query and passage together: re-score the first RERANK_DEPTH and reorder them
            head = out[:RERANK_DEPTH]
            scores = list(ce.rerank(expand(query), [f"{c.locator} {c.meta.get('title', '')} {c.text[:1000]}" for c in head]))
            out = [c for _, c in sorted(zip(scores, head), key=lambda x: -x[0])] + out[RERANK_DEPTH:]
        return out[:k]


RRF_K = 60
EMBED_MODEL = "BAAI/bge-small-en-v1.5"


RERANK_DEPTH = 20
# recall@5 77% -> 85% on eval/retrieval.jsonl (eval/recall.py); RERANK_MODEL="" turns reranking off
RERANK_MODEL = os.environ.get("RERANK_MODEL", "Xenova/ms-marco-MiniLM-L-6-v2")
# below this best reranker score nothing in the data answers the question (eval/relevance_floor.py: lowest
# answerable -7.6 of 39, 7 of 12 unanswerable below -9). shortcut: 51 data points, recalibrate on a larger set
RELEVANCE_FLOOR = -9.0


def relevance(query, chunks):
    """The best reranker score of query against chunks, or None without a reranker."""
    ce = _reranker(RERANK_MODEL) if RERANK_MODEL else None
    if not ce or not chunks:
        return None
    return max(ce.rerank(expand(query), [f"{c.locator} {c.meta.get('title', '')} {c.text[:1000]}" for c in chunks]))
_RERANKERS = {}


def _reranker(name):
    """A local cross-encoder by fastembed model name (loaded once), or None when it cannot be loaded."""
    if name not in _RERANKERS:
        try:
            from fastembed.rerank.cross_encoder import TextCrossEncoder
            _RERANKERS[name] = TextCrossEncoder(name, cache_dir=os.path.join(config.CACHE_DIR, "fastembed"))
        except Exception as e:
            print(f"index: no reranker {name} ({type(e).__name__}); hybrid order kept")
            _RERANKERS[name] = None
    return _RERANKERS[name]


def _unit(m):
    return m / np.linalg.norm(m, axis=1, keepdims=True).clip(1e-9)


def _embedder():
    """The local embedding model, or None (EMBED=0, or the model is not installed): search is then BM25 only."""
    if os.environ.get("EMBED", "1") == "0":
        return None
    try:
        from fastembed import TextEmbedding
        return TextEmbedding(EMBED_MODEL, cache_dir=os.path.join(config.CACHE_DIR, "fastembed"))
    except Exception as e:
        print(f"index: no embeddings ({type(e).__name__}); search is BM25 only")
        return None
