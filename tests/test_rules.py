from datetime import date

import pytest

TODAY = date(2026, 12, 18)


@pytest.fixture(scope="session")
def R(kb):
    return kb.rules


def test_wording_terms(R):
    w = R.wordings
    assert w[3].intimation == "7 days" and w[4].intimation == "48 hours" and w[5].intimation == "48 hours"
    assert w[3].rates["plastic"] == 50 and w[5].rates["plastic"] == 40 and w[4].rates["fibreglass"] == 30
    assert w[4].rates["glass"] == 0 and w[4].rates["tyre"] == 50
    assert w[5].c4a_cap == 5000 and w[4].c4a_cap is None


def test_metal_bands(R):
    w = R.wordings[4]
    assert [w.metal_rate(m) for m in (3, 6, 7, 12, 24, 25, 60, 61, 120, 121)] == [0, 0, 5, 5, 10, 15, 35, 40, 40, 50]


def test_deductibles(R):
    assert R.wordings[4].deductible(1462) == 1500 and R.wordings[4].deductible(1501) == 2500
    assert R.wordings[3].deductible(1462) == 1000


def test_wording_for(R):
    assert R.wording_for(TODAY).version == 5
    assert R.wording_for(date(2026, 3, 4)).version == 3
    assert R.wording_for(date(2026, 10, 27)).version == 4


def test_addons(R):
    zd = R.addons["ZD"]
    assert zd["max_age_years"] == 5 and zd["max_claims"] == 2
    assert {"tyre", "tube", "battery"} <= set(zd["excluded"])
    assert R.addons["EP"]["cap"] is None


def test_approver(R, kb):
    assert R.approver(54400, kb.db.claim("CL-26-0002235"), TODAY, False)[0] == "Claims Executive"
    role, src = R.approver(109200, kb.db.claim("CL-26-0003895"), TODAY, False)
    assert role == "Claims Manager" and any("LS-CL-2026-44" in s for s in src)
    assert R.approver(10000, kb.db.claim("CL-26-0002235"), TODAY, True)[0] == "Head of Claims"
    assert R.approver(600000, kb.db.claim("CL-26-0002235"), TODAY, False)[0] == "Head of Claims"


def test_region_memo_not_applied_elsewhere(R, kb):
    # NR-2 memo raises the executive limit to 2,00,000 only in North-2; a West-3 flood claim stays under circular 44
    assert R.approver(180000, kb.db.claim("CL-26-0003895"), TODAY, False)[0] == "Claims Manager"


def test_photo_limit(R):
    amount, src = R.photo_limit(TODAY)
    assert amount == 60000 and "2026-43" in src
    assert R.photo_limit(date(2026, 11, 1))[0] == 50000


def test_intimation_relief(R, kb):
    c = kb.db.claim("CL-26-0002255")
    ok, src = R.intimation_ok(c, R.wording_for(date.fromisoformat(kb.db.policy(c["policy_no"])["start_date"])))
    assert ok is True and any("2026-41" in s for s in src)


def test_towing(R):
    amount, src = R.towing_cap("Pune", TODAY)
    assert amount == 2500 and any("E-07" in s for s in src)
    amount, src = R.towing_cap("Mumbai", TODAY)
    assert amount == 3000 and not any("E-09" in s for s in src)


@pytest.mark.parametrize("gid,on,expect", [
    ("G-114", TODAY, False), ("G-131", TODAY, True), ("G-185", date(2026, 8, 20), False),
    ("G-185", TODAY, True), ("G-220", date(2026, 6, 10), False), ("G-220", date(2026, 6, 16), True)])
def test_garage_cashless(R, gid, on, expect):
    assert R.garage_cashless(gid, on)[0] is expect


def test_labour_rate(R):
    amount, src = R.labour_rate("G-180", "painting one panel")
    assert amount == 2040 and any("Multipliers" in s for s in src)


def test_complaint_deadline(R):
    assert R.complaint_deadline(date(2026, 12, 9))[0] == date(2026, 12, 23)


def test_places(R):
    assert R.region_of("Kolhapur") == "West-3" and R.region_of("Gurugram") == "North-2"
    assert R.is_metro("Mumbai") and not R.is_metro("Pune")
    assert R.night_window == (23, 5) and R.odometer_refer_km == 150000


def test_addon_clauses_belong_to_their_own_addon(R):
    # each add-on heading closes the clause before it; it must not pull that clause into the next add-on
    assert "N5" in R.addons["ZD"]["clauses"] and "K2" in R.addons["CON"]["clauses"]
    assert set(R.addons["EP"]["clauses"]) == {"P1", "P2"}
    assert "Consumables add-on" not in R.addons["ZD"]["clauses"]["N5"]


def test_working_days_follow_the_manual(R):
    assert R.workdays == set(range(6))  # manual 1.29: Monday to Saturday
    assert R.add_working_days(date(2026, 12, 19), 1) == date(2026, 12, 21)  # Saturday + 1: Sunday is skipped
    assert R.add_working_days(date(2026, 12, 18), 2) == date(2026, 12, 21)  # Friday + 2: Saturday, then Monday
    assert R.ack_days[0] == 2 and R.survey_assign[:2] == (1, 2)
