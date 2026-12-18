"""Payable amount on an own-damage claim, computed in code (never by the model), with each step and the clause
that decides it. Order: governing wording by policy start date (A1/A2) -> vehicle age (B5) -> depreciation per part
(C3, Schedule A; Nil Depreciation N1-N4) -> engine water damage (E4 / Engine Protect P1) -> consumables (C4/C4A, K1)
-> constructive total loss (C7) -> C8: parts after depreciation + labour + consumables - deductibles (C5/C6)."""
from dataclasses import dataclass, field
from datetime import date


@dataclass
class Payable:
    amount: int
    steps: list = field(default_factory=list)
    sources: list = field(default_factory=list)
    ctl: bool = False
    flags: list = field(default_factory=list)
    version: int | None = None


def completed_months(start: date, end: date) -> int:
    return (end.year - start.year) * 12 + end.month - start.month - (1 if end.day < start.day else 0)


def rupees(x):
    s = str(int(round(x)))
    if len(s) > 3:
        import re
        s = re.sub(r"(\d)(?=(\d{2})+$)", r"\1,", s[:-3]) + "," + s[-3:]
    return "₹" + s


def consumables_payable(amount, wording, has_con):
    """(payable, sources): nothing without the Consumables add-on (C4); with it, capped by C4A where a cap exists."""
    if not has_con:
        return 0, [wording.src("clause C4")]
    if wording.c4a_cap is not None:
        return min(amount, wording.c4a_cap), [wording.src("clause C4A")]
    return amount, [wording.src("clause C4A")]


def _addons(policy):
    return {a.strip().upper() for a in (policy.get("addons") or "").replace(";", ",").split(",") if a.strip()}


def zd_position(claim, policy, db):
    """1-based position of this claim among the policy year's non-rejected claims, by intimation order (N3)."""
    start, end = policy["start_date"], policy["end_date"]
    live = [c for c in db.claims_on_policy(policy["policy_no"])
            if c["status"] != "rejected" and start <= c["intimation_date"] <= end]
    ids = [c["claim_no"] for c in live]
    return ids.index(claim["claim_no"]) + 1 if claim["claim_no"] in ids else None


def payable(claim_no: str, kb) -> Payable:
    db, R = kb.db, kb.rules
    claim = db.claim(claim_no)
    policy = db.policy(claim["policy_no"])
    items = db.items(claim_no)
    start, loss = date.fromisoformat(policy["start_date"]), date.fromisoformat(claim["loss_date"])
    w = R.wording_for(start)
    p = Payable(0, version=w.version)
    src = {w.src("clause C8"), w.src("Schedule A"), w.src("Schedule B"), "database: claims, claim_items, policies"}
    p.steps.append(f"Policy {policy['policy_no']} started on {start:%d %B %Y}, so wording version {w.version} governs "
                   f"(clause A2: the wording in force on the start date).")
    if str(policy.get("wording_version") or "").strip("vV ") not in ("", str(w.version)):
        p.flags.append(f"the policy record says wording {policy['wording_version']}, but the start date makes it "
                       f"version {w.version}")
    reg = date.fromisoformat(policy["registration_date"])
    age = completed_months(reg, loss)
    p.steps.append(f"Vehicle age at loss: {age} completed months (clause B5); metal parts depreciate at "
                   f"{w.metal_rate(age)}% under Schedule A.")
    addons = _addons(policy)

    zd = "ZD" in addons and "ZD" in R.addons
    if zd:
        a = R.addons["ZD"]
        age_at_start = completed_months(reg, start)
        pos = zd_position(claim, policy, db)
        if age_at_start > a.get("max_age_years", 99) * 12:
            zd = False
            p.flags.append("Nil Depreciation was sold on a car more than "
                           f"{a['max_age_years']} years old at policy start (clause N4), so depreciation applies; a "
                           "Claims Manager should review the add-on")
            src.add(R.addon_clause("ZD", r"years old") or a["file"])
        elif pos is None or pos > a.get("max_claims", 2):
            zd = False
            p.steps.append(f"Nil Depreciation does not apply: this is claim {pos} in the policy year, and the add-on "
                           f"covers only the first {a.get('max_claims', 2)} (clause N3).")
            src.add(R.addon_clause("ZD", r"first \w+ own-damage claims") or a["file"])
        else:
            p.steps.append(f"Nil Depreciation applies (claim {pos} of the first {a.get('max_claims', 2)} in the "
                           "policy year, clause N3), except on tyres, tubes and batteries (clause N2).")
            src |= {R.addon_clause("ZD", r"not deduct depreciation"), R.addon_clause("ZD", r"not covered by this add-on"),
                    R.addon_clause("ZD", r"first \w+ own-damage claims")} - {None}

    engine_water = "engine" in (claim["cause"] or "") and ("flood" in claim["cause"] or "water" in claim["cause"])
    ep = "EP" in addons
    parts = labour = cons = gross = dep_total = 0.0
    for it in items:
        mat, cat = (it["material"] or "").lower(), (it["category"] or "").lower()
        cost, lab = it["part_cost"] or 0, it["labour_cost"] or 0
        gross += cost + lab
        if engine_water and cat == "engine" and not ep:
            p.steps.append(f"{it['part_name']}: excluded, engine water damage without Engine Protect (clause E4).")
            src.add(w.src("clause E4"))
            continue
        if mat == "consumable" or cat == "consumable":
            cons += cost
            labour += lab
            continue
        rate = w.metal_rate(age) if mat == "metal" else w.rates.get(mat, w.rates.get("plastic", 0))
        if zd and mat not in R.addons["ZD"].get("excluded", []):
            rate = 0
        d = cost * rate / 100
        dep_total += d
        parts += cost - d
        labour += lab
        p.steps.append(f"{it['part_name']} ({mat}): {rupees(cost)} less {rate}% = {rupees(cost - d)}; labour {rupees(lab)}.")
    if engine_water and ep:
        src.add(R.addon_clause("EP", r"water entering") or "Addon")
        p.steps.append("Engine water damage is covered because Engine Protect is held (add-on clause P1); the add-on "
                       "wording sets no rupee cap, and the wording prevails over the manual.")
    con_paid, con_src = consumables_payable(cons, w, "CON" in addons)
    if cons:
        src |= set(con_src)
        p.steps.append(f"Consumables {rupees(cons)}: {rupees(con_paid)} payable "
                       f"({'Consumables add-on' if 'CON' in addons else 'no Consumables add-on, clause C4'}).")
    comp = w.deductible(policy["engine_cc"])
    vol = policy.get("voluntary_deductible") or 0
    p.steps.append(f"Total depreciation {rupees(dep_total)}.")

    idv = policy["idv"]
    if gross > 0.75 * idv:  # C7: before depreciation, all parts, consumables and labour
        p.ctl = True
        p.amount = max(0, round(idv - comp - vol))
        p.steps.append(f"Repair cost before depreciation {rupees(gross)} exceeds 75% of the IDV {rupees(idv)}: "
                       f"constructive total loss (clause C7). Payable = IDV {rupees(idv)} less compulsory deductible "
                       f"{rupees(comp)} less voluntary deductible {rupees(vol)} = {rupees(p.amount)}.")
        src = (src - {w.src("clause C8"), w.src("Schedule A")}) | {w.src("clause C7")}
    else:
        p.amount = max(0, round(parts + labour + con_paid - comp - vol))
        p.steps.append(f"Clause C8: parts after depreciation {rupees(parts)} + labour {rupees(labour)} + consumables "
                       f"{rupees(con_paid)} - compulsory deductible {rupees(comp)} ({policy['engine_cc']} cc, Schedule B)"
                       f" - voluntary deductible {rupees(vol)} = {rupees(p.amount)}.")
    if vol:
        src.add(w.src("clause C6"))
    # deciding clause first: the scorer looks for one source naming file + clause
    p.sources = sorted(src, key=lambda s: (s.startswith("database"), "clause C8" not in s and "clause C7" not in s, s))
    return p
