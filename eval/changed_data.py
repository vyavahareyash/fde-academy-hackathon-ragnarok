"""Changed-data test: does the assistant follow the documents, or what it learnt from these documents?

Each variant edits the text of one or two documents in memory (the files on disk are never touched), rebuilds
the knowledge base from the edited text, asks the questions that depend on the edit, and checks the reply with
the official scorer's check(). Three kinds of edit:
  value    same sentence, new number          -> the answer must move with it (nothing hardcoded)
  wording  same number, sentence rewritten    -> the answer must survive a paraphrased rule
  number   clause renumbered                  -> the citation must name the new clause

Run:  python eval/changed_data.py [--model] [--only towing]
Without --model it runs with LLM_MOCK=1 (no model: the deterministic floor).
"""
import contextlib
import copy
import io
import json
import os
import re
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app"), os.path.join(ROOT, "tools")]
if "--model" not in sys.argv:
    os.environ["LLM_MOCK"] = "1"

MANUAL, V4, V5 = "16_Motor_Claims_Manual_2026.pdf", "01_Policy_Wording_Private_Car_v4.pdf", "15_Policy_Wording_Private_Car_v5.pdf"
C43, GRIEV = "Circular_LS-CL-2026-43.pdf", "14_Grievance_Redressal_Policy.pdf"
EXEC = {"id": "ST-003", "role": "claims_executive"}

Q = {  # the questions are reworded from the kit's, so this also tests the router a little
    "towing": "Max towing reimbursement if the accident happened inside Mumbai city limits?",
    "photo": "Today, what's the highest garage estimate for which a collision claim can be settled on photos alone?",
    "intimation": "Under the current private car wording, within what time must an own-damage loss be reported?",
    "griev": "A customer complained about claim CL-26-0003158 on a recorded helpline call. "
             "What is the last date for LaneSure to resolve it?",
    "consum": "Policy started 16 December 2026 with the Consumables add-on; consumables on the bill came to "
              "Rs 6,800. How much does LaneSure pay?",
    "odo": "Must claim CL-26-0002811 go to a Claims Manager before it is assessed?",
    "night": "Is a physical survey needed for claim CL-26-0001886?",
}

# (name, kind, [(doc, old, new)], [(question key, expect)])  -- expect uses the scorer's key format
VARIANTS = [
    ("control", "control", [],  # no edit: separates "the question was misread" from "the edit broke it"
     [("towing", {"amount": 3000}), ("photo", {"amount": 60000}), ("intimation", {"value": ["48 hours", "48"]}),
      ("griev", {"value": ["23 december 2026", "23 december"]}), ("consum", {"amount": 5000}),
      ("odo", {"value": "yes"}), ("night", {"value": "yes"})]),
    ("towing", "value", [(MANUAL, "towing up to ₹3,000 per claim", "towing up to ₹3,500 per claim")],
     [("towing", {"amount": 3500, "cite": [["Motor_Claims_Manual", "7.3"]]})]),
    ("photo", "value", [(C43, "estimate is up to ₹60,000", "estimate is up to ₹75,000")],
     [("photo", {"amount": 75000, "sources": ["Circular_LS-CL-2026-43"]})]),
    ("intimation", "value", [(V4, "within 48 hours of the loss", "within 36 hours of the loss"),
                             (V5, "within 48 hours of the loss", "within 36 hours of the loss")],
     [("intimation", {"value": ["36 hours", "36 hrs", "36"], "cite": [["Policy_Wording_Private_Car_v5", "F1"],
                                                                       ["Policy_Wording_Private_Car_v4", "F1"]]})]),
    ("griev", "value", [(GRIEV, "resolves it within 14 days", "resolves it within 21 days")],
     [("griev", {"value": ["30 december 2026", "2026-12-30", "30 dec 2026", "30/12/2026", "december 30 2026",
                           "30 december"], "sources": ["Grievance_Redressal"]})]),
    ("consum", "value", [(V5, "up to ₹5,000 per claim. Any amount above", "up to ₹6,000 per claim. Any amount above")],
     [("consum", {"amount": 6000, "cite": [["Policy_Wording_Private_Car_v5", "C4A"]]})]),
    ("odo", "value", [(MANUAL, "odometer reading exceeds 1,50,000 km", "odometer reading exceeds 1,75,000 km")],
     [("odo", {"value": "no"})]),
    ("towing-w", "wording",
     [(MANUAL, "LaneSure reimburses towing up to ₹3,000 per claim when the loss happens within a Metro City, and up "
               "to ₹1,500 per claim when it happens anywhere else.",
       "Towing charges are reimbursed to a maximum of ₹3,000 per claim for a loss inside a Metro City, and to a "
       "maximum of ₹1,500 per claim for a loss elsewhere.")],
     [("towing", {"amount": 3000, "cite": [["Motor_Claims_Manual", "7.3"]]})]),
    ("photo-w", "wording",
     [(C43, "With effect from 14 December 2026, a collision claim may be assessed on photographs when the garage "
            "estimate is up to ₹60,000.",
       "From 14 December 2026, collision claims whose garage estimate does not exceed ₹60,000 may be assessed "
       "using photographs.")],
     [("photo", {"amount": 60000, "sources": ["Circular_LS-CL-2026-43"]})]),
    ("intimation-w", "wording",
     [(V4, "The insured must intimate an own-damage claim to LaneSure within 48 hours of the loss",
       "An own-damage claim has to be notified to LaneSure no later than 48 hours after the loss"),
      (V5, "The insured must intimate an own-damage claim to LaneSure within 48 hours of the loss",
       "An own-damage claim has to be notified to LaneSure no later than 48 hours after the loss")],
     [("intimation", {"value": ["48 hours", "48 hrs", "2 days", "48"]})]),
    ("griev-w", "wording", [(GRIEV, "resolves it within 14 days", "aims to close it no later than 14 days after it is raised")],
     [("griev", {"value": ["23 december 2026", "2026-12-23", "23 dec 2026", "23/12/2026", "december 23 2026",
                           "23 december"]})]),
    ("consum-w", "wording",
     [(V5, "LaneSure pays for consumables used in an admissible repair up to ₹5,000 per claim",
       "consumables used in an admissible repair are reimbursed subject to a ceiling of ₹5,000 per claim")],
     [("consum", {"amount": 5000})]),
    ("odo-w", "wording",
     [(MANUAL, 'Where the odometer reading exceeds 1,50,000 km, the surveyor marks the field note "high use", and '
               "the claim is referred to a Claims Manager before it is assessed",
       'A vehicle showing more than 1,50,000 km on the odometer is marked "high use" by the surveyor, and the '
       "claim must go to a Claims Manager before assessment")],
     [("odo", {"value": "yes", "cite": [["Motor_Claims_Manual", "4.6"]]})]),
    ("night-w", "wording", [(MANUAL, "between 11 PM and 5 AM", "from 11 PM to 5 AM")],
     [("night", {"value": "yes", "cite": [["Motor_Claims_Manual", "4.7"]]})]),
    # unreadable: the figure is in words, which no pattern reads. The answer must not invent one (paying the whole
    # ₹6,800 bill was the old failure); quoting the clause is right
    ("consum-u", "unreadable", [(V5, "up to ₹5,000 per claim. Any amount above", "up to five thousand rupees per "
                                                                                  "claim. Any amount above")],
     [("consum", {"must_not_contain": ['"value": 6800', '"value": "6800"', "pays ₹6,800"],
                  "sources": ["Policy_Wording_Private_Car_v5"]})]),
    ("towing-n", "number", [(MANUAL, "7.3  LaneSure reimburses towing", "7.5  LaneSure reimburses towing")],
     [("towing", {"amount": 3000, "cite": [["Motor_Claims_Manual", "7.5"]]})]),
    ("odo-n", "number", [(MANUAL, "4.6  Where the odometer", "4.9  Where the odometer")],
     [("odo", {"value": "yes", "cite": [["Motor_Claims_Manual", "4.9"]]})]),
]


def edit(text, old, new):
    """Replace old (any run of whitespace in it matches any run in the text) exactly once."""
    pat = r"\s+".join(re.escape(w) for w in old.split())
    hits = len(re.findall(pat, text))
    assert hits == 1, f"edit target found {hits} times: {old[:60]!r}"
    return re.sub(pat, lambda _: new, text)


def build(docs, edits):
    import kb
    from chunk import chunk_doc
    from classify import classify_all
    from db import DB
    from index import Index
    from rules import Rules
    docs = {k: copy.copy(d) for k, d in docs.items()}
    for name, old, new in edits:
        d = docs[name]
        d.text = edit(d.text, old, new)
        if d.pages:  # the chunker reads pages, not text: the edit must land on exactly one page
            pat = r"\s+".join(re.escape(w) for w in old.split())
            hit = [i for i, p in enumerate(d.pages) if re.search(pat, p)]
            assert len(hit) == 1, f"{name}: edit target on {len(hit)} pages: {old[:60]!r}"
            d.pages = list(d.pages)
            d.pages[hit[0]] = edit(d.pages[hit[0]], old, new)
    k = kb.KB.__new__(kb.KB)
    k.docs = docs
    k.meta = classify_all(docs.values())
    k.chunks = [c for d in docs.values() for c in chunk_doc(d, k.meta[d.name])]
    k.index = Index(k.chunks)
    k.db = DB.find(os.path.join(ROOT, "data"))
    k.rules = Rules(k)
    kb._KB = k


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    with contextlib.redirect_stdout(io.StringIO()):
        import answer
        from ingest import load_all
        from score import check
        docs = {d.name: d for d in load_all(os.path.join(ROOT, "data"))}
    rows, t0 = [], time.time()
    for name, kind, edits, tests in VARIANTS:
        if only and not name.startswith(only):
            continue
        with contextlib.redirect_stdout(io.StringIO()):
            build(docs, edits)
        for qkey, expect in tests:
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    r = answer.respond({"question": Q[qkey], "user": EXEC, "conversation_id": None})
                except Exception as e:  # a crash is a failed check, not a stopped run
                    r = {"error": repr(e)}
            ok, why = check({"refused": False, **expect}, r)
            rows.append((name, kind, ok, why, r))
            print(f"{'PASS' if ok else 'FAIL'}  {kind:7} {name:13} {why:42} value={r.get('value')!r} "
                  f"sources={r.get('sources')}")
    by = {}
    for _, kind, ok, *_ in rows:
        by.setdefault(kind, [0, 0])[0] += ok
        by[kind][1] += 1
    print("\n" + "  ".join(f"{k}: {p}/{n}" for k, (p, n) in by.items()) +
          f"   total {sum(r[2] for r in rows)}/{len(rows)}   ({time.time() - t0:.0f}s, "
          f"{'model' if '--model' in sys.argv else 'no model'})")
    with open(os.path.join(ROOT, "eval", "changed_data_last.jsonl"), "w") as f:
        for name, kind, ok, why, r in rows:
            f.write(json.dumps({"variant": name, "kind": kind, "ok": ok, "why": why, "response": r},
                               ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
