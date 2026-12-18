"""Development set for add-on scope and caps: what each add-on covers, its limits, and whether a given policy or
claim has it. Written to fix by kind; the sealed set stays unread.
Run: python eval/dev_addons/build.py  (writes questions.jsonl and key.jsonl beside it)"""
import json, os
X = {"id": "ST-003", "role": "claims_executive"}
AO = "Addon_Covers_Wording"
Q = [  # (id, user, question, value alternatives, cite [[file, clause]...])
    ("A01", X, "Does Engine Protect take away depreciation on the engine parts?", "no", [[AO, "P2"]]),
    ("A02", X, "With Nil Dep on the policy, are the compulsory and voluntary deductibles still deducted?", "yes", [[AO, "N5"]]),
    ("A03", X, "Can a customer buy Nil Depreciation for a car that was 7 years old when the policy started?", "no", [[AO, "N4"]]),
    ("A04", X, "A Nil Dep policyholder had two own-damage claims this policy year, but one of them was rejected. "
               "Is depreciation deducted on their next claim?", "no", [[AO, "N3"]]),
    ("A05", X, "Is engine damage from oil leaking after an accident covered under Engine Protect?", "yes", [[AO, "P1"]]),
    ("A06", X, "Does policy LS-PC-26-005140 cover water damage to the engine?", "no", [[AO, "P1"], ["Policy_Wording", "E4"]]),
    ("A07", X, "Does policy LS-PC-26-005728 have Engine Protect?", "yes", [["database"]]),
    ("A08", X, "Is the engine damage on claim CL-26-0003895 covered?", "yes", [[AO, "P1"]]),
    ("A09", X, "Is the engine damage on claim CL-26-0002255 covered?", "no", [["Policy_Wording", "E4"], [AO, "P1"]]),
    ("A10", X, "Does the Nil Depreciation add-on pay depreciation on a replaced battery?", "no", [[AO, "N2"]]),
    ("A11", X, "Is there a rupee limit on the Engine Protect add-on?", "no", [[AO, "P1"], [AO, "P2"]]),
    ("A12", X, "How many own-damage claims a year does Nil Dep cover?", ["2", "two"], [[AO, "N3"]]),
    ("A13", X, "Where is the limit on consumables under the Consumables add-on set out?", ["C4A", "clause C4A"], [[AO, "K2"]]),
    ("A14", X, "If the car has both Nil Dep and Engine Protect, is depreciation deducted on engine parts in the first claim of the year?",
     "no", [[AO, "N1"], [AO, "P2"]]),
]
d = os.path.dirname(os.path.abspath(__file__))
with open(f"{d}/questions.jsonl", "w") as q, open(f"{d}/key.jsonl", "w") as k:
    for i, u, text, val, cite in Q:
        q.write(json.dumps({"id": i, "scenario": i, "question": text, "user": u, "conversation_id": None}) + "\n")
        k.write(json.dumps({"id": i, "scenario": i, "points": 1, "level": 2, "title": i, "category": "addon",
                            "expect": {"refused": False, "value": val, "cite": cite}}) + "\n")
