import pytest

import calc

KEY = {"CL-26-0004802": 35970, "CL-26-0001231": 12800, "CL-26-0002389": 274000, "CL-26-0004501": 31210,
       "CL-26-0002263": 31590, "CL-26-0001847": 19940, "CL-26-0003895": 109200}


@pytest.mark.parametrize("claim_no,expect", KEY.items())
def test_payable(kb, claim_no, expect):
    p = calc.payable(claim_no, kb)
    assert abs(p.amount - expect) <= 1, "\n".join(p.steps)


def test_b4_steps(kb):
    p = calc.payable("CL-26-0004802", kb)
    text = "\n".join(p.steps)
    assert "6,030" in text and "1,500" in text and p.version == 4
    assert any("Private_Car_v4.pdf, clause C8" in s for s in p.sources)
    assert any("Schedule A" in s for s in p.sources)


def test_b6_ctl(kb):
    p = calc.payable("CL-26-0002389", kb)
    assert p.ctl is True and any("clause C7" in s for s in p.sources)


def test_d7_cap(kb):
    w5 = kb.rules.wordings[5]
    assert calc.consumables_payable(6800, w5, True)[0] == 5000
    assert calc.consumables_payable(6800, kb.rules.wordings[4], True)[0] == 6800
    assert calc.consumables_payable(6800, w5, False)[0] == 0


def test_months():
    from datetime import date
    assert calc.completed_months(date(2024, 11, 26), date(2026, 12, 17)) == 24
    assert calc.completed_months(date(2024, 11, 26), date(2026, 11, 25)) == 23
