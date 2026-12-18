"""Rule tables extracted at startup from the documents themselves, by tolerant regex over their text. Nothing here
names a file, claim or garage: a changed DATA_DIR with the same kinds of documents yields its own rules. Every rule
remembers the "file, locator" that states it, so an answer can cite the deciding clause."""
import math
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from classify import DATE_RE, parse_date

INF = math.inf
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "ten": 10}


def norm(text):
    """Undo common OCR noise before matching: Rs -> ₹, 'lnsurance' -> 'Insurance', stray spaces in numbers."""
    t = re.sub(r"\bRs\.?\s*", "₹", text or "")
    t = re.sub(r"(?<![\d,₹])(?:[2%=] ?)(?=\d{1,2}(?:,\d{2})+,\d{3}\b)", "₹", t)  # OCR reads ₹ as "2 " or "%"
    t = re.sub(r"(?<=[a-z])1(?=[a-z])", "i", t)
    t = re.sub(r"\bl(?=[a-z]{3,})", "I", t) if "lnsurance" in t else t
    return re.sub(r"\s+", " ", t)


def money(s):
    return int(s.replace(",", "").replace(" ", "")) if s else None


OTHER_PLACE = r"\b(else|elsewhere|outside|other|non-metro|any ?where)\b"


def split_by_place(text):
    """(metro amount, other amount) from a clause that gives one rupee limit inside Metro Cities and one elsewhere,
    in any phrasing: each part of the sentence that holds one amount is labelled by its own words."""
    parts = re.split(r";|\.\s|,\s*(?:and|but|while|whereas)\b|\band\b(?=\s+(?:up to|to a|to |only|₹))", text)
    metro = other = None
    for p in parts:
        amts = re.findall(r"₹\s*([\d,]+)", p)
        if len(amts) != 1:
            continue
        if re.search(OTHER_PLACE, p, re.I):
            other = money(amts[0])
        elif re.search(r"metro", p, re.I):
            metro = money(amts[0])
    return metro, other


def parse_schedule_a(lines):
    """Rates by part group and metal bands (max_months, pct) from a depreciation table, in any of its phrasings:
    'Exceeding 1 year, not exceeding 2 years 10%', 'Metal parts, 1 to 2 years 10%', 'above 10 years 50%'."""
    rates, bands = {}, []
    for line in lines:
        pct = re.search(r"(\d+)%|\bNil\b", line)
        if not pct:
            continue
        p = int(pct.group(1)) if pct.group(1) else 0
        low = line.lower()
        spans = re.findall(r"(\d+)\s*(months?|years?)", low)
        if spans and ("metal" in low or "exceeding" in low or " to " in low or "above" in low):
            open_end = "above" in low or ("exceeding" in low and "not exceeding" not in low)
            bands.append((INF if open_end else _months(int(spans[-1][0]), spans[-1][1]), p))
            continue
        for key, words in {"plastic": ["plastic"], "rubber": ["rubber"], "nylon": ["nylon"], "tyre": ["tyre"],
                           "tube": ["tube"], "battery": ["batter"], "fibreglass": ["fibreglass", "fiberglass"]}.items():
            if any(x in low for x in words):
                rates[key] = p
        if "glass" in low and "fibre" not in low and "fiber" not in low:
            rates["glass"] = p
    return rates, sorted(bands)


@dataclass
class Wording:
    version: int
    file: str
    effective_from: date
    effective_to: date | None
    intimation: str | None = None
    rates: dict = field(default_factory=dict)
    metal_bands: list = field(default_factory=list)  # (max_months, pct), ascending
    deductible_bands: list = field(default_factory=list)  # (max_cc, rupees), ascending
    c4a_cap: int | None = None

    def metal_rate(self, months):
        return next(p for m, p in self.metal_bands if months <= m)

    def deductible(self, cc):
        return next(r for m, r in self.deductible_bands if cc <= m)

    def src(self, locator):
        return f"{self.file}, {locator}"


def _months(n, unit):
    return n * 12 if unit.startswith("year") else n


class Rules:
    def __init__(self, kb):
        self.kb = kb
        self.by_file = {}
        for c in kb.chunks:
            self.by_file.setdefault(c.file, []).append(c)
        self.meta = kb.meta
        self.missing = set()  # rules a document states but no pattern could read: answer from the passage instead
        self._wordings()
        self._addons()
        self._manual()
        self._sop()
        self._circulars()
        self._garages()
        self._grievance()
        self._addenda()
        self._parts()

    # ---------- helpers ----------
    def _docs(self, doc_type, statuses=("in_force",)):
        return [n for n, m in self.meta.items() if m["doc_type"] == doc_type and m["status"] in statuses]

    def _chunk(self, file, pattern):
        """First chunk of file whose text matches pattern: (locator, normalised text, match) or None."""
        for c in self.by_file.get(file, []):
            t = norm(c.text)
            m = re.search(pattern, t, re.I)
            if m:
                return c.locator, t, m
        return None

    def _by_loc(self, file, locator):
        return next((norm(c.text) for c in self.by_file.get(file, []) if c.locator == locator), "")

    # ---------- wordings (A1/A2 dates, F1, C4A, Schedules A and B) ----------
    def _wordings(self):
        self.wordings = {}
        for name in self._docs("wording"):
            m = self.meta[name]
            try:
                v = int(float(m["version"]))
            except (TypeError, ValueError):
                continue
            w = Wording(v, name, m["effective_from"], m["effective_to"])
            if f := self._chunk(name, r"(?:within|no later than|not later than|inside)\s+(\d+ (?:hours|days))\s+"
                                      r"(?:of|after|from)\s+the\s+loss"):
                w.intimation = f[2].group(1)
            elif self._chunk(name, r"^F1\b"):
                self.missing.add("intimation")
            if f := self._chunk(name, r"^C4A\b.*?(?:up to ₹\s*([\d,]+)|in full)"):
                w.c4a_cap = money(f[2].group(1))
            elif f := self._chunk(name, r"^C4A\b.*?₹\s*([\d,]+)"):  # "subject to a ceiling of ₹X", "capped at ₹X"
                w.c4a_cap = money(f[2].group(1))
            elif self._chunk(name, r"^C4A\b"):
                self.missing.add("c4a")
            w.rates, w.metal_bands = parse_schedule_a(self._lines(name, "Schedule A"))
            for line in self._lines(name, "Schedule B"):
                m2 = re.search(r"(up to and including|above)\s+([\d,]+)\s*cc\s+₹\s*([\d,]+)", norm(line), re.I)
                if m2:
                    w.deductible_bands.append((money(m2.group(2)) if m2.group(1).lower().startswith("up") else INF,
                                               money(m2.group(3))))
            w.deductible_bands.sort()
            self.wordings[v] = w

    def _lines(self, file, locator):
        return next((c.text.splitlines() for c in self.by_file.get(file, []) if c.locator == locator), [])

    def wording_for(self, start: date) -> Wording | None:
        live = [w for w in self.wordings.values() if w.effective_from and w.effective_from <= start]
        return max(live, key=lambda w: w.effective_from) if live else None

    # ---------- add-on wording (N1-N5, K1-K2, P1-P2) ----------
    def _addons(self):
        self.addons, self.addon_file = {}, None
        for name in self._docs("addon_wording"):
            self.addon_file = name
            code, clauses, names = None, {}, {}
            for c in self.by_file[name]:
                head = re.search(r"([^\n]*?)\s*add-on \(code (\w+)\)", c.text)
                if c.locator.startswith("clause") and code:  # a heading inside a clause chunk opens the NEXT add-on
                    body = c.text[:head.start()] if head else c.text
                    clauses.setdefault(code, {})[c.locator.split()[-1]] = norm(body)
                for m in re.finditer(r"([^\n]*?)\s*add-on \(code (\w+)\)", c.text):
                    code = m.group(2)
                    names[code] = m.group(1).strip()
            for code, cl in clauses.items():
                text = " ".join(cl.values())
                a = {"clauses": cl, "file": name, "cap": None, "name": names.get(code, code)}
                if m := re.search(r"first (\w+) own-damage claims", text):
                    a["max_claims"] = WORDS.get(m.group(1), None) or int(m.group(1))
                if m := re.search(r"not more than (\d+) years old", text):
                    a["max_age_years"] = int(m.group(1))
                if m := re.search(r"([Tt]yres[^.]*?) (?:are|is) not covered", text):
                    a["excluded"] = [w for w in ("tyre", "tube", "battery") if w[:4] in m.group(1).lower()]
                if m := re.search(r"(?:up to|capped at|maximum of|limit of) ₹\s*([\d,]+)", text):
                    a["cap"] = money(m.group(1))
                a["removes_depreciation"] = bool(re.search(r"not deduct depreciation", text))
                a["removes_exception"] = re.findall(r"removes exception (E\d+)", text)
                self.addons[code] = a

    def addon_clause(self, code, pattern):
        a = self.addons.get(code, {})
        for k, t in a.get("clauses", {}).items():
            if re.search(pattern, t, re.I):
                return f"{a['file']}, clause {k}"
        return None

    # ---------- manual (definitions, survey, towing, endorsements) ----------
    def _manual(self):
        names = self._docs("manual")
        self.manual = names[0] if names else None
        f = self.manual
        self.regions, self.metro, self.night_window, self.odometer_refer_km = {}, set(), None, None
        self.towing_base, self.manual_src = None, {}
        self.workdays, self.survey_assign = set(range(5)), None  # Monday to Friday until the manual defines it
        if not f:
            return
        for c in self.by_file[f]:
            t = norm(c.text)
            for m in re.finditer(r"Region ([A-Z][a-z]+-\d): The claims region made up of ([^.]+)\.", t):
                for city in re.split(r",\s*|\s+and\s+", m.group(2)):
                    self.regions[city.strip()] = m.group(1)
            if m := re.search(r"Metro City: Each of the following cities[^:]*: ([^.]+)\.", t):
                self.metro = {x.strip() for x in re.split(r",\s*|\s+and\s+", m.group(1))}
                self.manual_src["metro"] = f"{f}, {c.locator}"
            if m := re.search(r"Working day: (\w+day) to (\w+day)", t):
                self.workdays = set(range(DAYS.index(m.group(1).lower()), DAYS.index(m.group(2).lower()) + 1))
                self.manual_src["working_day"] = f"{f}, {c.locator}"
            if m := re.search(r"Surveys are assigned within (\w+) working days? of intimation in Metro Cities and "
                              r"within (\w+) working days? elsewhere", t):
                n = lambda w: WORDS.get(w.lower()) or int(w)
                self.survey_assign = (n(m.group(1)), n(m.group(2)), f"{f}, {c.locator}")
            if m := re.search(r"Night-time loss: .*?between (\d+) ?PM and (\d+) ?AM", t):
                self.night_window = (int(m.group(1)) + 12, int(m.group(2)))
                self.manual_src["night"] = f"{f}, {c.locator}"
            if m := re.search(r"odometer reading exceeds ([\d,]+) km.*?referred to a Claims Manager", t):
                self.odometer_refer_km = money(m.group(1))
                self.manual_src["odometer"] = f"{f}, {c.locator}"
            if re.search(r"night-time loss.*?always surveyed physically", t, re.I):
                self.manual_src["night_survey"] = f"{f}, {c.locator}"
            if m := re.search(r"towing up to ₹([\d,]+) per claim when the loss happens within a Metro City.*?up to "
                              r"₹([\d,]+) per claim when it happens anywhere else", t):
                self.towing_base = (money(m.group(1)), money(m.group(2)))
                self.manual_src["towing"] = f"{f}, {c.locator}"
            if re.search(r"Labour is paid at the rates in the Labour Rate Card", t):
                self.manual_src["labour"] = f"{f}, {c.locator}"
            if re.search(r"complaint made on a recorded call is raised on the date of the call", t):
                self.manual_src["call_complaint"] = f"{f}, {c.locator}"
        self._manual_tolerant(f)
        self.endorsements = {}
        for c in self.by_file[f]:
            if m := re.match(r"Annexure C, endorsement (E-\d+)", c.locator):
                t = norm(c.text)
                status = ("withdrawn" if re.search(r"Withdrawn", t) else "proposed" if re.search(r"Proposed", t)
                          else "approved" if re.search(r"Approved", t) else "unknown")
                am = re.search(r"E-\d+\s+(\d+\.\d+|Annexure \w)", t)
                self.endorsements[m.group(1)] = {"status": status, "effective": parse_date(t),
                                                 "amends": am.group(1) if am else None, "text": t,
                                                 "src": f"{f}, {c.locator}"}

    def _manual_tolerant(self, f):
        """Second pass for the rules the exact patterns missed: find the clause by its key words, read the figure
        from it. A clause found but not read goes to self.missing."""
        body = [(c, norm(c.text)) for c in self.by_file[f] if not c.locator.startswith("Annexure")]
        if self.night_window is None:
            for c, t in body:
                if re.search(r"Night-time loss:", t):
                    if m := re.search(r"Night-time loss:.*?(\d+)\s*PM\b.{0,25}?(\d+)\s*AM\b", t):
                        self.night_window = (int(m.group(1)) + 12, int(m.group(2)))
                        self.manual_src["night"] = f"{f}, {c.locator}"
                    else:
                        self.missing.add("night")
        if self.odometer_refer_km is None:
            for c, t in body:
                if re.search(r"odometer", t, re.I) and re.search(r"Claims Manager", t):
                    if m := re.search(r"([\d,]{5,})\s*km", t):
                        self.odometer_refer_km = money(m.group(1))
                        self.manual_src["odometer"] = f"{f}, {c.locator}"
                    else:
                        self.missing.add("odometer")
        if self.towing_base is None:
            for c, t in body:
                if re.search(r"\btow", t, re.I) and re.search(r"metro", t, re.I) and "₹" in t:
                    metro, other = split_by_place(t)
                    if metro and other:
                        self.towing_base = (metro, other)
                        self.manual_src["towing"] = f"{f}, {c.locator}"
                        break
            else:
                self.missing.add("towing")

    def region_of(self, city):
        return self.regions.get((city or "").strip().title()) or self.regions.get(city)

    def is_metro(self, city):
        return (city or "").strip().title() in self.metro

    def endorsements_in_force(self, section, on):
        return [e for e in self.endorsements.values() if e["amends"] == section and e["status"] == "approved"
                and e["effective"] and e["effective"] <= on]

    def towing_cap(self, city, on):
        metro, other = self.towing_base
        src = [self.manual_src["towing"]]
        for e in sorted(self.endorsements_in_force(self.manual_src["towing"].split()[-1], on), key=lambda e: e["effective"]):
            amt = re.search(r"₹([\d,]+)", e["text"])
            if not amt:
                continue
            if re.search(r"outside a Metro City", e["text"]):
                other = money(amt.group(1)); src.append(e["src"])
            elif re.search(r"within a Metro City", e["text"]):
                metro = money(amt.group(1)); src.append(e["src"])
        is_m = self.is_metro(city)
        if "metro" in self.manual_src:
            src.append(self.manual_src["metro"])
        if is_m:
            src = [s for s in src if "endorsement" not in s or any(
                e["src"] == s and "within a Metro" in e["text"] for e in self.endorsements.values())]
        return (metro if is_m else other), src

    # ---------- SOP (base photo limit, approval limits, update frequency) ----------
    def _sop(self):
        self.sop = next(iter(self._docs("sop")), None)
        self.base_photo, self.base_limits, self.update_every = None, None, None
        if not self.sop:
            return
        if f := self._chunk(self.sop, r"physical survey when the garage estimate exceeds ₹\s*([\d,]+)"):
            self.base_photo = (money(f[2].group(1)), f"{self.sop}, {f[0]}")
        if f := self._chunk(self.sop, r"Claims Executive approves a payable amount up to ₹?\s*([\d,]+)"):
            mgr = re.search(r"Claims Manager approves up to ₹\s*([\d,]+)", f[1])
            self.base_limits = (money(f[2].group(1)), money(mgr.group(1)) if mgr else INF, f"{self.sop}, {f[0]}")
        if f := self._chunk(self.sop, r"Update the customer at least every (\d+ (?:hours|days))"):
            self.update_every = (f[2].group(1), f"{self.sop}, {f[0]}")

    # ---------- circulars and memos (overrides with periods, places, causes) ----------
    def _circulars(self):
        self.overrides = {"approval": [], "relief": [], "photo": []}
        cities = set(self.regions) | set(self.metro)
        for name, m in self.meta.items():
            if m["doc_type"] not in ("circular", "memo") or m["status"] not in ("in_force", "withdrawn"):
                continue
            full = norm(" ".join(c.text for c in self.by_file.get(name, [])))
            issued, until = m["effective_from"], m["effective_to"]
            region = m["region"] if m["region"] != "all" else (re.search(r"Region ([A-Z][a-z]+-\d)", full) or [None, None])[1]
            causes = {w for w in ("flood", "rain", "waterlog", "collision") if w in full.lower()}
            places = {c for c in cities if re.search(rf"\b{re.escape(c)}\b", full)}

            def loc(pattern):
                f = self._chunk(name, pattern)
                return f"{name}, {f[0]}" if f else name

            if a := re.search(r"Claims Executive (?:may )?approves? a payable amount up to ₹?\s*([\d,]+)", full):
                w = re.search(r"intimated on or after (" + DATE_RE + r")(?: and before (" + DATE_RE + "))?", full)
                mg = re.search(r"up to ₹?\s*([\d,]+) is approved by a Claims Manager", full)
                self.overrides["approval"].append({
                    "file": name, "issued": issued, "until": until, "region": region, "places": places,
                    "causes": causes - {"collision"}, "exec": money(a.group(1)),
                    "mgr": money(mg.group(1)) if mg else None,
                    "from": parse_date(w.group(1)) if w else None, "before": parse_date(w.group(5)) if w and w.group(5) else None,
                    "src": loc(r"Claims Executive (?:may )?approves?")})
            if r := re.search(r"intimated within (\d+) days of the loss is treated as intimated on time", full):
                w = re.search(r"between (" + DATE_RE + r") and (" + DATE_RE + ")", full)
                self.overrides["relief"].append({
                    "file": name, "issued": issued, "until": until, "region": region, "places": places,
                    "causes": causes, "days": int(r.group(1)),
                    "loss_from": parse_date(w.group(1)) if w else None, "loss_to": parse_date(w.group(5)) if w else None,
                    "src": loc(r"intimated within \d+ days")})
            p = re.search(r"assessed on photographs when the (?:garage )?estimate is up to ₹?\s*([\d,]+)", full)
            if not p:  # any phrasing: one sentence naming photographs, the estimate and a rupee figure
                p = next((m for s in re.split(r"(?<=\.)\s", full) if re.search(r"photo", s, re.I)
                          and re.search(r"estimate", s, re.I) and (m := re.search(r"₹\s*([\d,]+)", s))), None)
            if p:
                eff = (re.search(r"(?:With effect from|from) (" + DATE_RE + ")", full)
                       or re.search(r"(?:With effect from|from) (" + DATE_RE + ")", full, re.I))
                self.overrides["photo"].append({
                    "file": name, "from": parse_date(eff.group(1)) if eff else issued, "until": until,
                    "amount": money(p.group(1)), "causes": causes, "src": loc(r"photograph")})

    @staticmethod
    def _cause_match(rule_causes, claim_cause):
        cc = (claim_cause or "").lower()
        if not rule_causes:
            return True
        return any(c in cc or (c == "rain" and "flood" in cc) or (c == "flood" and "rain" in cc) for c in rule_causes)

    def approver(self, amount, claim, on, ctl):
        exec_lim, mgr_lim, base_src = self.base_limits
        src = [base_src]
        if ctl:
            return "Head of Claims", src
        region = self.region_of(claim["loss_city"])
        intimated = date.fromisoformat(claim["intimation_date"])
        best = None
        for o in self.overrides["approval"]:
            if o["region"] and o["region"] != region:
                continue  # manual 2.6: a regional instruction applies only in its region
            if not self._cause_match(o["causes"], claim["cause"]):
                continue
            if o["from"] and intimated < o["from"] or o["before"] and intimated >= o["before"]:
                continue
            if o["issued"] and on < o["issued"] or o["until"] and on > o["until"]:
                continue
            if best is None or o["issued"] > best["issued"]:  # 2.3: the later circular wins
                best = o
        if best:
            exec_lim, mgr_lim = best["exec"], best["mgr"] or mgr_lim
            src = [best["src"], base_src]
        role = "Claims Executive" if amount <= exec_lim else "Claims Manager" if amount <= mgr_lim else "Head of Claims"
        return role, src

    def photo_limit(self, on, cause="collision"):
        amount, src = self.base_photo
        best = None
        for o in self.overrides["photo"]:
            if o["from"] and o["from"] > on or o["until"] and on >= o["until"]:
                continue
            if not self._cause_match(o["causes"], cause):
                continue
            if best is None or o["from"] > best["from"]:
                best = o
        return (best["amount"], best["src"]) if best else (amount, src)

    def intimation_ok(self, claim, wording):
        loss, intim = date.fromisoformat(claim["loss_date"]), date.fromisoformat(claim["intimation_date"])
        delay = (intim - loss).days
        n, unit = wording.intimation.split()
        limit_days = int(n) / 24 if unit.startswith("hour") else int(n)
        src = [wording.src("clause F1")] if self._chunk(wording.file, r"^F1\b") else [wording.file]
        if delay <= limit_days:
            return True, src
        region = self.region_of(claim["loss_city"])
        for o in self.overrides["relief"]:
            in_place = claim["loss_city"] in o["places"] or (o["region"] and o["region"] == region)
            in_time = o["loss_from"] and o["loss_from"] <= loss <= o["loss_to"]
            if in_place and in_time and self._cause_match(o["causes"] - {"collision"}, claim["cause"]):
                return delay <= o["days"], [o["src"]] + src
        return False, src

    # ---------- garages (register + bulletin events + corrections) ----------
    def _garages(self):
        self.register, self.register_src, self.events = {}, None, []
        for name in self._docs("garage_register"):
            doc = self.kb.docs[name]
            for sheet, s in doc.extra.get("sheets", {}).items():
                rows = s["rows"]
                hi = next((i for i, r in enumerate(rows) if r and "garage_id" in [str(x).lower() for x in r]), None)
                if hi is None:
                    continue
                head = [str(x).lower() for x in rows[hi]]
                as_of = parse_date(" ".join(str(x) for r in rows[:hi] for x in r if x)) or self.meta[name]["effective_from"]
                for r in rows[hi + 1:]:
                    d = dict(zip(head, r))
                    if d.get("garage_id"):
                        self.register[d["garage_id"]] = {"cashless": str(d.get("cashless", "")).lower().startswith("y"),
                                                        "as_of": as_of, "row": d}
                self.register_src = f"{name}, sheet {sheet}"
        corrections = []
        for name in self._docs("bulletin"):
            for line in self.kb.docs[name].text.splitlines():
                t = norm(line)
                if c := re.search(r"[Cc]orrection.*?garage (G-\d{3}).*?from (" + DATE_RE + r"), not (" + DATE_RE + ")", t):
                    corrections.append((c.group(1), parse_date(c.group(6)), parse_date(c.group(2)), name))
                    continue
                if e := re.search(r"From (" + DATE_RE + r"), garage (G-\d{3}).*?\b(suspended|removed|back in|"
                                  r"reinstated|rejoined|joined|returned)\b", t):
                    on = e.group(6) not in ("suspended", "removed")
                    self.events.append([parse_date(e.group(1)), e.group(5), on, name])
        for gid, wrong, right, name in corrections:  # 2.9-style: the later bulletin corrects the earlier one
            for ev in self.events:
                if ev[1] == gid and ev[0] == wrong:
                    ev[0], ev[3] = right, name
        self.events.sort()

    def garage_cashless(self, gid, on):
        evs = [e for e in self.events if e[1] == gid]
        before = [e for e in evs if e[0] <= on]
        if before:
            e = before[-1]
            return e[2], [e[3]]
        reg = self.register.get(gid)
        if evs:  # only later events: the state before the first one is its opposite
            return (not evs[0][2]), [evs[0][3]] + ([self.register_src] if reg else [])
        if reg:
            return reg["cashless"], [self.register_src]
        return None, []

    def labour_rate(self, gid, operation):
        g = self.kb.db.garage(gid) if self.kb.db else None
        tier = g["city_tier"] if g else None
        for name in self._docs("labour_rates"):
            sheets = self.kb.docs[name].extra.get("sheets", {})
            mult = {}
            mult_sheet = None
            for sname, s in sheets.items():
                for r in s["rows"]:
                    if r and re.fullmatch(r"Tier \d", str(r[0]).strip()) and len(r) > 1 and isinstance(r[1], (int, float)):
                        mult[int(str(r[0]).split()[-1])] = r[1]
                        mult_sheet = sname
            for sname, s in sheets.items():
                if s["state"] != "visible" or "supersed" in sname.lower():
                    continue
                head = [str(x).lower() for x in (s["rows"][0] if s["rows"] else [])]
                bi = next((i for i, h in enumerate(head) if "base" in h), None)
                for r in s["rows"][1:]:
                    if bi is not None and r and str(r[0]).lower() in operation.lower():
                        if tier in mult:
                            src = [f"{name}, sheet {sname}", f"{name}, sheet {mult_sheet}"]
                            if "labour" in self.manual_src:
                                src.append(self.manual_src["labour"])
                            return round(r[bi] * mult[tier]), src
        return None, []

    # ---------- grievance policy (R2) ----------
    def _grievance(self):
        self.resolve_days = self.ack_days = None
        for name in self._docs("grievance_policy"):
            if f := self._chunk(name, r"resolves it within (\d+) days"):
                self.resolve_days = (int(f[2].group(1)), f"{name}, {f[0]}")
            elif f := self._chunk(name, r"\b(?:resolv|clos|settl)\w*\b\D{0,40}?(\d+)\s+(?:calendar\s+)?days"):
                self.resolve_days = (int(f[2].group(1)), f"{name}, {f[0]}")
            else:
                self.missing.add("grievance")
            if f := self._chunk(name, r"acknowledg\w* \w+ grievance within (\w+) working days?"):
                self.ack_days = (WORDS.get(f[2].group(1).lower()) or int(f[2].group(1)), f"{name}, {f[0]}")

    def add_working_days(self, d, n):
        """The date n working days after d (manual 1.29). shortcut: no public-holiday list is in the data, so
        none is skipped; read one here when a holiday notice appears."""
        while n > 0:
            d += timedelta(days=1)
            n -= d.weekday() in self.workdays
        return d

    def complaint_deadline(self, raised):
        days, src = self.resolve_days
        return raised + timedelta(days=days), [src]

    # ---------- rate addenda (future Schedule A) and the part -> material table ----------
    def _addenda(self):
        self.addenda = []
        for name in self._docs("rate_addendum"):
            lines = [l for c in self.by_file.get(name, []) for l in c.text.splitlines()]
            rates, bands = parse_schedule_a(lines)
            if rates:
                loc = next((c.locator for c in self.by_file[name] if "%" in c.text), "table")
                self.addenda.append({"file": name, "from": self.meta[name]["effective_from"], "rates": rates,
                                     "metal_bands": bands, "src": f"{name}, {loc}"})

    def _parts(self):
        self.part_material, self.parts_src = {}, None
        known = {"plastic", "metal", "fibreglass", "glass", "rubber", "tyre", "battery", "consumable", "nylon", "tube"}
        for c in self.by_file.get(self.manual, []) if self.manual else []:
            for line in c.text.splitlines():
                words = line.strip().split()
                if len(words) >= 2 and words[-1].lower() in known and not re.search(r"\d", line):
                    self.part_material[" ".join(words[:-1]).lower()] = words[-1].lower()
                    self.parts_src = f"{self.manual}, {c.locator}"

    def schedule_for(self, start):
        """(rates, metal_bands, source) for a policy starting on start: an approved addendum in effect, else the
        governing wording's Schedule A."""
        for a in sorted(self.addenda, key=lambda a: a["from"] or date.min, reverse=True):
            if a["from"] and a["from"] <= start:
                return a["rates"], a["metal_bands"], a["src"]
        w = self.wording_for(start)
        return w.rates, w.metal_bands, w.src("Schedule A")
