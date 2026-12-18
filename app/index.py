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

    def search(self, query, k=8, f=None, mode="hybrid", prior=True, abbrev=True, w_bm25=BM25_WEIGHT):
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
        return out[:k]


RRF_K = 60
EMBED_MODEL = "BAAI/bge-small-en-v1.5"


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
