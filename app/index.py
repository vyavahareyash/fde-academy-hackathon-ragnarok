"""Search over chunks: metadata filter first, then rank. BM25 now; embeddings + RRF + cross-references in Task 10."""
import re
from dataclasses import dataclass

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
    if m["tier"] == "restricted" and f.role != "claims_manager":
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


class Index:
    def __init__(self, chunks):
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokens(f"{c.locator} {c.meta.get('title', '')} {c.text}") for c in chunks])
        live = [(c.meta["effective_from"], c.meta["version"]) for c in chunks
                if c.meta["doc_type"] == "wording" and c.meta["status"] == "in_force"
                and c.meta["effective_from"] and c.meta["effective_from"] <= config.TODAY]
        self.today_version = max(live)[1] if live else None

    def search(self, query, k=8, f=None):
        # authority prior (manual section 2): a wording clause outranks an FAQ answer with the same words
        scores = [s * (1 + 0.1 * (8 - c.meta["authority"])) for s, c in zip(self.bm25.get_scores(query_tokens(query)), self.chunks)]
        order = sorted(range(len(self.chunks)), key=lambda i: -scores[i])
        out = [self.chunks[i] for i in order if scores[i] > 0 and (f is None or allowed(self.chunks[i], f, self.today_version))]
        return out[:k]
