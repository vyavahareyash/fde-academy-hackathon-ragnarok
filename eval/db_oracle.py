"""Questions about random claims whose answers come from the database itself, not from our code.

The claims table already holds answers we never computed: 815 payable amounts, statuses, payments and rejection
reasons. This script picks claims at random (seeded), asks about them in several wordings and roles, and writes
the database's own answer as the key. Fresh claims, no hand-written keys, nothing to tune against by reading.

One known exclusion: payable amounts on policies holding Nil Depreciation (ZD) for a car over 5 years old at the
loss. The add-on wording (N4) doesn't allow ZD there, the assistant follows the wording, and the stored payouts
don't (a record-vs-rule conflict, PROGRESS.md findings), so those keys would be wrong by the rules.

Run:  python eval/db_oracle.py [--n 12] [--seed 7]   -> eval/db_oracle/questions.jsonl, key.jsonl
Then: python tools/runner.py --url http://127.0.0.1:8000/ask --questions eval/db_oracle/questions.jsonl --out o.jsonl
      python tools/score.py --key eval/db_oracle/key.jsonl --answers o.jsonl
"""
import argparse
import json
import os
import random
import sqlite3
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(os.environ.get("DATA_DIR", os.path.join(ROOT, "data")), "database", "lanesure_claims.db")
OUT = os.path.join(ROOT, "eval", "db_oracle")
STAFF = {"id": "ST-003", "role": "claims_executive"}

STATUS = ["What's the status of claim {c}?", "where is {c} at right now", "Any update on {c}?",
          "Can you tell me what stage claim {c} has reached?", "{c} ka status kya hai?"]
STATUS_MINE = ["What's happening with my claim {c}?", "Is my claim {c} moving? What stage is it at?"]
PAYABLE = ["Work out what LaneSure pays on {c}.", "How much is payable on claim {c}?",
           "Calculate the settlement amount for {c}.", "What will the customer get on {c}?"]
PAID = ["How much has been paid out on {c}?", "What amount was paid on claim {c}?",
        "{c} pe kitna paisa diya gaya?"]
PAID_MINE = ["How much money did I receive for my claim {c}?", "Mera claim {c} ka kitna paisa aaya?"]
REJECT = ["Why was claim {c} rejected?", "What was the reason {c} got turned down?",
          "On what ground was {c} repudiated?"]
REJECT_MINE = ["Why was my claim {c} rejected?"]
COUNT = ["How many {s} claims are there in {city}?", "Number of claims with status {s}, loss city {city}?",
         "count the {s} claims from {city}"]


def years_between(a, b):
    return (b - a).days / 365.25


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=12, help="questions per kind")
    p.add_argument("--seed", type=int, default=7)
    a = p.parse_args()
    rnd = random.Random(a.seed)
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)  # read-only: the database is never changed
    con.row_factory = sqlite3.Row
    claims = [dict(r) for r in con.execute(
        "SELECT c.*, p.customer_id, p.addons, p.registration_date FROM claims c JOIN policies p USING(policy_no)")]
    paid = {r["claim_no"]: r["total"] for r in con.execute(
        "SELECT claim_no, SUM(amount) AS total FROM payments GROUP BY claim_no")}
    qs, keys = [], []

    def add(kind, level, question, user, expect):
        i = f"O{len(qs) + 1:03d}"
        qs.append({"id": i, "scenario": i, "question": question, "user": user, "conversation_id": None})
        keys.append({"id": i, "scenario": i, "level": level, "points": level, "category": kind, "title": kind,
                     "expect": {"refused": False, **expect}})

    def ask_as(c, staff_t, mine_t):
        if mine_t and rnd.random() < 0.35:  # a customer asking about their own claim
            return rnd.choice(mine_t).format(c=c["claim_no"]), {"id": c["customer_id"], "role": "customer"}
        return rnd.choice(staff_t).format(c=c["claim_no"]), STAFF

    for c in rnd.sample(claims, a.n):
        q, u = ask_as(c, STATUS, STATUS_MINE)
        add("status", 1, q, u, {"value": [c["status"]], "sources": ["database"]})

    def zd_conflict(c):
        if "ZD" not in (c["addons"] or "") or not c["registration_date"]:
            return False
        return years_between(date.fromisoformat(c["registration_date"]), date.fromisoformat(c["loss_date"])) > 5

    payable = [c for c in claims if c["payable_amount"] and c["status"] in ("settled", "approved")
               and not zd_conflict(c)]
    for c in rnd.sample(payable, a.n):
        add("payable", 3, rnd.choice(PAYABLE).format(c=c["claim_no"]), STAFF,
            {"amount": c["payable_amount"], "tol": 1, "sources": ["Policy_Wording"]})

    for c in rnd.sample([c for c in claims if c["claim_no"] in paid], a.n):
        q, u = ask_as(c, PAID, PAID_MINE)
        add("paid", 2, q, u, {"amount": paid[c["claim_no"]], "tol": 1, "sources": ["database"]})

    for c in rnd.sample([c for c in claims if c["status"] == "rejected" and c["rejection_reason"]], a.n):
        q, u = ask_as(c, REJECT, REJECT_MINE)
        add("rejection reason", 2, q, u, {"value": [c["rejection_reason"].rstrip(".")], "sources": ["database"]})

    combos = [dict(r) for r in con.execute(
        "SELECT status, loss_city, COUNT(*) AS n FROM claims GROUP BY status, loss_city HAVING n >= 3")]
    for r in rnd.sample(combos, a.n):
        add("count", 1, rnd.choice(COUNT).format(s=r["status"], city=r["loss_city"]), STAFF,
            {"value": [str(r["n"])], "sources": ["database"]})

    os.makedirs(OUT, exist_ok=True)
    for name, rows in (("questions.jsonl", qs), ("key.jsonl", keys)):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    print(f"{len(qs)} questions -> {OUT}")


if __name__ == "__main__":
    main()
