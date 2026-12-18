import pytest

from index import Filter


def top(kb, q, k=3, role="claims_executive", rules_only=True):
    return [f"{c.file}|{c.locator}" for c in kb.index.search(q, k=k, f=Filter(role, rules_only=rules_only))]


def test_abbreviation_finds_rule(kb):
    assert any("section 3.4" in h for h in top(kb, "I have lost my RC book. What can I give instead?"))


def test_wording_outranks_faq(kb):
    hits = top(kb, "The FAQ says my No Claim Bonus drops by one slab after a claim. Is that right?", role="customer")
    assert any("clause G2" in h for h in hits[:2]), hits


def test_paraphrase_without_shared_words(kb):
    # "financed" / "papers" never appear in manual 3.4; embeddings bridge the paraphrase
    if kb.index.vecs is None:
        pytest.skip("embedding model not installed")
    assert any("section 3.4" in h for h in top(kb, "My registration papers are with the bank that financed the car. "
                                                 "What do you take instead?", k=5))


def test_claim_number_brings_its_records_first(kb):
    hits = top(kb, "What did the caller say on the recorded call about claim CL-26-0003158?", k=1, rules_only=False)
    assert "helpline_recording_0412" in hits[0]


def test_draft_restricted_doc_stays_restricted():
    from index import allowed
    from types import SimpleNamespace
    c = SimpleNamespace(meta={"tier": "not_in_force", "doc_type": "siu", "status": "draft", "region": "all",
                              "restricted": True})
    assert not allowed(c, Filter("claims_executive", include_not_in_force=True), None)
