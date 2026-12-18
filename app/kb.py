"""Everything built once at startup from DATA_DIR: documents, metadata, chunks, the index (and later rules, db)."""
import config
from chunk import chunk_doc
from classify import classify_all
from index import Index
from rules import Rules
from db import DB
from ingest import load_all

_KB = None


class KB:
    def __init__(self, data_dir):
        self.docs = {d.name: d for d in load_all(data_dir)}
        self.meta = classify_all(self.docs.values())
        self.chunks = [c for d in self.docs.values() for c in chunk_doc(d, self.meta[d.name])]
        self.index = Index(self.chunks)
        self.db = DB.find(data_dir)
        self.rules = Rules(self)


def get():
    global _KB
    if _KB is None:
        _KB = KB(config.DATA_DIR)
    return _KB
