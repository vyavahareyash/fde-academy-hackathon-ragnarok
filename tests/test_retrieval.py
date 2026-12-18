from index import Filter


def top(kb, q, k=3, role="claims_executive"):
    return [f"{c.file}|{c.locator}" for c in kb.index.search(q, k=k, f=Filter(role))]


def test_abbreviation_finds_rule(kb):
    assert any("section 3.4" in h for h in top(kb, "I have lost my RC book. What can I give instead?"))


def test_wording_outranks_faq(kb):
    hits = top(kb, "The FAQ says my No Claim Bonus drops by one slab after a claim. Is that right?", role="customer")
    assert any("clause G2" in h for h in hits[:2]), hits
