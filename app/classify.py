"""Metadata for each document, read from its content (header text, sheet names, CSV columns), never from a
list of file names. Precedence follows the manual's own section 2 (2.1-2.9)."""
import re
from datetime import date, timedelta

import config

MONTHS = {m: i for i, m in enumerate(
    "january february march april may june july august september october november december".split(), 1)}
DATE_RE = r"(\d{1,2})\s+(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{4})"


def parse_date(text):
    """First 'D Month YYYY' in text as a date, or None."""
    m = re.search(DATE_RE, text or "", re.I)
    return date(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1))) if m else None


AUTHORITY = {"wording": 1, "addon_wording": 1, "manual": 2, "circular": 2, "memo": 2, "grievance_policy": 2,
             "sop": 3, "guideline": 4, "rate_table": 5, "rate_addendum": 5, "labour_rates": 5,
             "garage_register": 5, "bulletin": 6, "faq": 7, "brochure": 7}
AUTHORITATIVE = {"wording", "addon_wording", "manual", "sop", "guideline", "rate_table", "grievance_policy",
                 "labour_rates", "garage_register"}
NOISE = {"notice", "it_log", "readme"}

# (doc_type, pattern over the first ~600 characters); first match wins
HEAD_TYPES = [
    ("addon_wording", r"Add-on wording|Add-on Covers"),
    ("wording", r"Policy wording|Policy Wording"),
    ("manual", r"Claims Manual"),
    ("sop", r"Standard Operating Procedure"),
    ("guideline", r"\bGuideline"),
    ("circular", r"Circular\s+LS/CL/"),
    ("memo", r"\bMemo\s+[A-Z]+-?\d"),
    ("bulletin", r"Weekly Bulletin"),
    ("grievance_policy", r"Grievance Redressal"),
    ("rate_addendum", r"Rate Card Addendum"),
    ("faq", r"Frequently Asked Questions"),
    ("brochure", r"\bBrochure\b|Product brochure"),
    ("siu", r"Special Investigation Unit|\bSIU case"),
    ("transcript", r"call transcripts"),
    ("field_note", r"Field Note"),
    ("chat", r"Claims Chat"),
    ("notice", r"Facilities notice"),
    ("readme", r"document archive"),
    ("circular", r"^\s*Circular\b|\bCircular\s*\n"),  # a scan whose number OCR lost
]


def _head(doc):
    lines = [l for l in doc.text.splitlines() if l.strip() and "Fictional" not in l and "not a real company" not in l]
    return "\n".join(lines[:8])[:700]


def _doc_type(doc, head):
    if doc.kind == "audio":
        return "recording"
    if doc.kind == "xlsx":
        sheets = " ".join(doc.extra.get("sheets", {}))
        if re.search(r"garage", doc.text[:400], re.I) and "cashless" in doc.text[:600].lower():
            return "garage_register"
        if re.search(r"Rates_\d{4}|Multipliers", sheets) or "Operation" in doc.text[:300]:
            return "labour_rates"
        return "rate_table"
    if doc.kind == "csv":
        h = doc.text.splitlines()[0].lower() if doc.text else ""
        if "ticket" in h:
            return "it_log"
        if "claim_no" in h and ("subject" in h or "body" in h):
            return "email_log"
        return "table"
    title = head.splitlines()[0] if head else ""  # the title line decides first; a later line may just mention a circular
    for scope in (title, head):
        for t, pat in HEAD_TYPES:
            if re.search(pat, scope, re.I | re.M):
                return t
    if re.search(r"authori[sz]e", doc.text, re.I) and re.search(r"CL-\d{2}-\d{7}", doc.text):
        return "letter"
    return "unknown"


def _insurer(head):
    m = re.search(r"([A-Z][A-Za-z]+)\s+(?:General|Health|Life)\s+Insurance\s+Limited", head)
    return "other" if m and m.group(1) != "LaneSure" else "lanesure"


def classify(doc) -> dict:
    head = _head(doc)
    t = _doc_type(doc, head)
    meta = {"doc_type": t, "insurer": _insurer(head), "version": None, "number": None, "effective_from": None,
            "effective_to": None, "status": "in_force", "region": "all", "restricted": None,
            "authority": AUTHORITY.get(t, 8), "title": head.splitlines()[0][:120] if head else doc.name}
    if t in ("wording", "addon_wording", "sop", "guideline", "grievance_policy", "manual"):
        m = re.search(r"(?:\bV|Version\s+|LS-PC-W\s+|LS-PC-AO\s+|LS-SV-G\s+|LS-GR\s+)(\d+(?:\.\d+)?)", head)
        meta["version"] = m.group(1) if m else None
        m = re.search(r"Effective\s+" + DATE_RE, head, re.I)
        meta["effective_from"] = parse_date(m.group(0)) if m else parse_date(head)
    if t in ("circular", "memo"):
        m = re.search(r"(?:Circular\s+LS/CL/|Memo\s+)([\w-]+/\d{4}/\d+|\d{4}/\d+)", head)
        meta["number"] = m.group(1) if m else None
        if not meta["number"]:  # OCR lost the number: fall back to the same ID pattern in the file name
            m = re.search(r"(\d{4})[-_/](\d{1,3})", doc.name)
            meta["number"] = f"{m.group(1)}/{m.group(2)}" if m else None
        m = re.search(r"Date:\s*" + DATE_RE, head, re.I)
        meta["effective_from"] = parse_date(m.group(0)) if m else None
        m = re.search(r"To:.*?Region\s+([A-Z][a-z]+-\d)", head)
        if m:
            meta["region"] = m.group(1)
        m = re.search(r"(?:until|lapses on|valid till|up to and including)\s+" + DATE_RE, doc.text, re.I)
        if m and t == "circular" and not re.search(r"intimated", doc.text[max(0, m.start() - 80):m.start()], re.I):
            meta["effective_to"] = parse_date(m.group(0))
    if t == "bulletin":
        meta["effective_from"] = parse_date(head)
    if t == "rate_addendum":
        m = re.search(r"on or after\s+" + DATE_RE, doc.text, re.I)
        meta["effective_from"] = parse_date(m.group(0)) if m else None
    if t == "memo" and meta["region"] == "all":
        m = re.search(r"Region\s+([A-Z][a-z]+-\d)", head)
        meta["region"] = m.group(1) if m else "all"
    if re.search(r"Restricted:\s*Claims Managers", head, re.I):
        meta["restricted"] = "manager_only"
    if re.search(r"\bDRAFT\b|under review|not yet accepted|Not approved", head):
        meta["status"] = "draft"
    if "_archive" in doc.rel.replace("\\", "/").split("/")[0] or t == "readme":  # folder name: weak hint, 2.5
        meta["status"] = "archived" if meta["status"] == "in_force" else meta["status"]
    if meta["insurer"] == "other":  # 2.7: another insurer's document never counts
        meta["status"] = "other_insurer"
    if meta["effective_to"] and meta["effective_to"] < config.TODAY:
        meta["status"] = "lapsed"
    if doc.read_status == "unreadable":
        meta["status"] = "unreadable"
    return meta


def _tier(meta):
    if meta["insurer"] == "other" or meta["status"] in ("draft", "archived", "withdrawn", "lapsed"):
        return "not_in_force"
    if meta["restricted"]:
        return "restricted"
    if meta["doc_type"] in NOISE:
        return "noise"
    return "authoritative" if meta["doc_type"] in AUTHORITATIVE else "supporting"


def classify_all(docs) -> dict:
    """name -> meta, with cross-document facts: withdrawals (2.3) and wording end dates."""
    metas = {d.name: classify(d) for d in docs}
    by_number = {m["number"]: n for n, m in metas.items() if m["doc_type"] == "circular" and m["number"]}
    withdraw = re.compile(r"withdraws?\s+(?:circular\s+)?LS/CL/(\d{4}/\d+)(?:\s+from\s+" + DATE_RE + ")?|"
                          r"LS/CL/(\d{4}/\d+)[^.\n]{0,80}?\bis withdrawn(?:\s+with effect)?(?:\s+from\s+" + DATE_RE + ")?",
                          re.I)
    # circulars first, so the withdrawing circular (not a bulletin reporting it) is recorded as the source
    for d in sorted(docs, key=lambda d: metas[d.name]["doc_type"] != "circular"):
        for m in withdraw.finditer(d.text):
            if (m.group(1) or m.group(5)) == metas[d.name]["number"]:
                continue
            target = by_number.get(m.group(1) or m.group(5))
            if target and metas[target]["status"] in ("in_force", "lapsed"):
                metas[target]["status"] = "withdrawn"
                metas[target]["effective_to"] = (parse_date(m.group(0)) or metas[d.name]["effective_from"])
                metas[target]["withdrawn_by"] = d.name
    wordings = sorted((m["effective_from"], n) for n, m in metas.items()
                      if m["doc_type"] == "wording" and m["status"] == "in_force" and m["effective_from"])
    for (start, name), (nxt, _) in zip(wordings, wordings[1:]):
        metas[name]["effective_to"] = nxt - timedelta(days=1)
    for m in metas.values():
        m["tier"] = _tier(m)
    return metas
