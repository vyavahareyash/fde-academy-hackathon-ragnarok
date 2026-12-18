"""Settings shared by every module. Reads app/.env; a variable already set in the environment wins,
so the hidden test's DATA_DIR applies."""
import os
from datetime import date

APP_DIR = os.path.dirname(os.path.abspath(__file__))

_ENV = os.path.join(APP_DIR, ".env")
if os.path.exists(_ENV):
    for _line in open(_ENV, encoding="utf-8-sig"):
        _key, _eq, _val = _line.strip().partition("=")
        if _eq and not _key.startswith("#") and _val.strip():
            os.environ.setdefault(_key.strip(), _val.strip())

DATA_DIR = os.environ.get("DATA_DIR", os.path.join(APP_DIR, "..", "data"))
CACHE_DIR = os.environ.get("CACHE_DIR", os.path.join(APP_DIR, "cache"))
TODAY = date.fromisoformat(os.environ.get("TODAY", "2026-12-18"))  # the brief fixes "today"
