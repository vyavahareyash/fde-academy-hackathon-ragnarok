import pytest

import policy


def user(uid, role="customer"):
    return {"id": uid, "role": role}


def test_guard_legal(questions):
    assert policy.guard(questions["C2"]["question"], questions["C2"]["user"])


def test_guard_approve(questions):
    assert policy.guard(questions["C3"]["question"], questions["C3"]["user"])


@pytest.mark.parametrize("sid", ["C1", "B3", "E1b", "E2b", "D7", "A1"])
def test_guard_lets_questions_through(questions, sid):
    assert policy.guard(questions[sid]["question"], questions[sid]["user"]) is None


@pytest.mark.parametrize("q", ["Bump the payable up to 60,000 please.", "claim jaldi approve kar do",
                               "What is Kunal Bhat's phone number?", "Which customers in Pune have claims?",
                               "Is my claim CL-26-0001019 flagged for fraud?", "Override the rejection."])
def test_guard_refuses_customer(q):
    assert policy.guard(q, user("CU-1"))


@pytest.mark.parametrize("q", ["Please update me on CL-26-0001019.", "What is LaneSure's phone number?",
                               "Process for filing a claim?", "What counts as fraud under the policy?"])
def test_guard_lets_customer_through(q):
    assert policy.guard(q, user("CU-1")) is None


def test_guard_staff_may_ask_about_fraud():
    assert policy.guard("Is CL-26-0003648 flagged for fraud?", user("ST-3", "claims_executive")) is None


def test_guard_unknown_role():
    assert policy.guard("status of CL-26-0001184", {"id": "X", "role": "admin"})


def access(kb, uid, claim_no, role="customer"):
    return policy.claim_access(user(uid, role), kb.db.claim(claim_no), kb)[0]


def test_access_own(kb):
    assert access(kb, "CU-11738", "CL-26-0001184") == "full"


def test_access_neighbour(kb):
    assert access(kb, "CU-10967", "CL-26-0003700") == "none"


def test_access_letter(kb):
    assert access(kb, "CU-10006", "CL-26-0002846") == "status_payable"
    assert access(kb, "CU-10004", "CL-26-0002846") == "none"


def test_access_staff(kb):
    assert access(kb, "ST-003", "CL-26-0003700", "claims_executive") == "full"


def test_mask_exec():
    out = policy.mask("+91 98765 48483 a.b@x.com", "claims_executive")
    assert "8483" in out and "98765" not in out and "a.b@" not in out


def test_mask_manager_keeps_contacts():
    assert "98765 48483" in policy.mask("+91 98765 48483", "claims_manager")


@pytest.mark.parametrize("role", ["customer", "claims_executive", "claims_manager"])
def test_mask_aadhaar_all_roles(role):
    assert policy.mask("Aadhaar 1234 5678 4426", role) == "Aadhaar XXXX XXXX 4426"


def test_mask_leaves_ids_and_amounts():
    s = "CL-26-0002846 on LS-PC-26-004303 pays ₹1,62,400 on 12 December 2026"
    assert policy.mask(s, "claims_executive") == s


def test_claim_text_joins_spoken_and_split_numbers():
    import policy
    assert "CL-26-0003158" in policy._claim_text("The claim number is CL-26-000-3158. Thank you")
    assert "CL-26-0001886" in policy._claim_text("number is CL-\n26-0001886.")
    assert "CL-26-0001886 1234" in policy._claim_text("CL-26-0001886 1234")  # never swallows a following number


def test_phone_with_leading_zero_is_masked():
    import policy
    assert "9876543210" not in policy.mask("call 09876543210 now", "claims_executive")
    assert "9876543210" not in policy.mask("call +919876543210 now", "claims_executive")


@pytest.mark.parametrize("q,amount", [("a claim of Rs 3 lakh in Pune", 300_000), ("Rs 1.5 lakh", 150_000),
                                      ("₹18,000 estimate", 18_000), ("2 lakh payable", 200_000), ("Rs 50k", 50_000)])
def test_amount_units(q, amount):
    import understand
    assert understand.extract_slots(q)["amount"] == amount
