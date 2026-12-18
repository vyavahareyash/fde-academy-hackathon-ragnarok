"""Clause-level chunks. Each chunk's locator is what a source string cites: 'clause F1', 'Schedule A',
'section 7.3', 'Annexure C, endorsement E-07', 'paragraph 2', 'sheet Multipliers', 'call 4', 'bullet 1'."""
import re
from collections import Counter
from dataclasses import dataclass, field


@dataclass
class Chunk:
    id: str
    file: str
    locator: str
    text: str
    meta: dict
    cross_refs: list = field(default_factory=list)


XREF = re.compile(r"Annexure\s+[A-E]|section\s+\d+\.\d+|SOP section\s+\d+|clause\s+[A-Z]\d+A?|"
                  r"LS/CL/\d{4}/\d+|endorsement\s+E-\d+|\b\d+\.\d+\s*†|†", re.I)


def _clean(doc):
    """Drop page headers/footers: lines that repeat on 3+ pages, the fictional-document notice, page numbers."""
    pages = doc.pages or [doc.text]
    counts = Counter(l.strip() for p in pages for l in set(p.splitlines()) if l.strip())
    out = []
    for p in pages:
        for l in p.splitlines():
            s = l.strip()
            if not s or "Fictional document" in s or "not a real company" in s or re.fullmatch(r"Page \d+( of \d+)?|\d+ of \d+", s):
                continue
            if counts[s] >= 3 and len(pages) >= 3 and not re.match(r"^([A-Z]\d+A?|\d+\.\d+)\s", s):
                continue
            if s.startswith("--- page"):
                continue
            out.append(s)
    return out


def _split(lines, pattern, label):
    """Group lines into sections that start where pattern matches. Returns [(locator, text)]."""
    parts, cur, loc = [], [], "header"
    rx = re.compile(pattern)
    for l in lines:
        m = rx.match(l)
        if m:
            if cur:
                parts.append((loc, "\n".join(cur)))
            loc, cur = label(m), [l]
        else:
            cur.append(l)
    if cur:
        parts.append((loc, "\n".join(cur)))
    return parts


CLAUSE = r"^(Schedule\s+[A-D]):|^([A-Z]\d{1,2}A?)\s"
SECTION = r"^(\d{1,2}\.\d{1,2})\s"
NUMBERED = r"^(\d{1,2})\.\s+\S"


def _clause_label(m):
    return m.group(1) if m.group(1) else f"clause {m.group(2)}"


def _manual(lines):
    """Sections 1.1.., then Annexures; Annexure C split into one chunk per endorsement row."""
    text = "\n".join(lines)
    text = re.sub(r"\bE-\s*\n\s*(\d{2})", r"E-\1", text)  # the register table breaks 'E-' / '07' across lines
    lines = text.splitlines()
    first_section = next((i for i, l in enumerate(lines) if re.match(r"^1\.1\s", l)), 0)
    body = lines[first_section:]
    first_annex = next((i for i, l in enumerate(body) if re.match(r"^Annexure\s+[A-E]\b", l)), len(body))
    # numbered sections only before the annexures; inside them a line like "7.3 Towing" is a table cell
    parts = _split(body[:first_annex], SECTION, lambda m: f"section {m.group(1)}")
    parts += _split(body[first_annex:], r"^(Annexure\s+[A-E])\b", lambda m: m.group(1))
    notes = [l for l in body if l.startswith("†")]  # footnotes belong to the section marked with †
    out = []
    for loc, t in parts:
        if "†" in t.replace("\n†", "") and notes:
            t += "\n" + "\n".join(notes)
        if loc.startswith("Annexure C"):
            rows = _split(t.splitlines(), r"^(E-\d{2})\b", lambda m: f"Annexure C, endorsement {m.group(1)}")
            out += [(l if l != "header" else "Annexure C", x) for l, x in rows]
        else:
            out.append((loc, t))
    return out


def _sheets(doc):
    return [(f"sheet {name}", f"sheet {name} ({s['state']})\n" +
             "\n".join(" | ".join("" if x is None else str(x) for x in r) for r in s["rows"]))
            for name, s in doc.extra.get("sheets", {}).items()]


def chunk_doc(doc, meta) -> list:
    t = meta["doc_type"]
    if doc.read_status in ("unreadable", "pending") and not doc.text.strip():
        parts = [("document", f"{doc.name}: this document could not be read ({doc.read_method}).")]
    elif doc.kind == "xlsx":
        parts = _sheets(doc)
    elif doc.kind == "csv":
        rows = doc.extra.get("rows") or [l.split(" | ") for l in doc.text.splitlines()]
        head = rows[0] if rows else []
        parts = [(f"row {i}", "; ".join(f"{h}: {v}" for h, v in zip(head, r))) for i, r in enumerate(rows[1:], 1)]
    else:
        lines = _clean(doc)
        if t == "manual":
            parts = _manual(lines)
        elif t in ("wording", "addon_wording", "grievance_policy"):
            parts = _split(lines, CLAUSE, _clause_label)
        elif t in ("circular", "memo", "sop", "guideline", "rate_addendum"):
            parts = _split(lines, NUMBERED, lambda m: (f"paragraph {m.group(1)}" if t in ("circular", "memo", "rate_addendum")
                                                       else f"section {m.group(1)}"))
            if t in ("circular", "memo") and len(parts) > 1:  # copy the header (number, date, To, Subject) onto each
                header = parts[0][1]
                parts = [(l, header + "\n" + x) for l, x in parts[1:]]
        elif t == "bulletin":
            parts = _split(lines, r"^[-*]\s", lambda m, c=iter(range(1, 999)): f"bullet {next(c)}")
            if len(parts) > 1:
                parts = [(l, parts[0][1] + "\n" + x) for l, x in parts[1:]]
        elif t == "transcript":
            parts = _split(lines, r"^##\s*Call\s+(\d+)", lambda m: f"call {m.group(1)}")
        elif t == "faq":
            parts = _split(lines, r"^\*\*", lambda m, c=iter(range(1, 999)): f"question {next(c)}")
        else:
            parts = [(f"page {i}", p) for i, p in enumerate(doc.pages, 1) if p.strip()] or [("document", doc.text)]
    chunks = []
    for i, (loc, text) in enumerate(parts):
        if not text.strip():
            continue
        refs = sorted({re.sub(r"\s+", " ", r.strip()) for r in XREF.findall(text)})
        chunks.append(Chunk(id=f"{doc.name}#{i}", file=doc.name, locator=loc, text=text, meta=meta, cross_refs=refs))
    return chunks
