import pytest


@pytest.fixture(scope="session")
def db(kb):
    return kb.db


def test_counts(db):
    assert db.count_claims(status="referred") == 70
    assert db.count_claims(status="settled", city="pune") == 78


def test_readonly(db):
    with pytest.raises(Exception):
        db._con.execute("DELETE FROM claims")
    with pytest.raises(Exception):
        db._con.execute("CREATE TABLE x(a)")


def test_claims_on_policy_order(db):
    c = db.claim("CL-26-0004501")
    rows = db.claims_on_policy(c["policy_no"])
    assert [r["intimation_date"] for r in rows] == sorted(r["intimation_date"] for r in rows)


def test_open_claims(db):
    got = {c["claim_no"] for c in db.claims_of_customer("CU-10625", open_only=True)}
    assert {"CL-26-0005404", "CL-26-0002100"} <= got


def test_lookups(db):
    assert db.claim("CL-26-0001184")["status"] == "settled"
    assert db.claim("CL-00-0000000") is None
    assert db.items("CL-26-0004802")
    assert db.policy(db.claim("CL-26-0004802")["policy_no"])["engine_cc"] == 1462
    assert "referred" in db.statuses() and "Pune" in db.cities()
