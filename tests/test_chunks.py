from datetime import date

from index import Filter


def find(kb, file_part, locator):
    return [c for c in kb.chunks if file_part in c.file and c.locator == locator]


def test_wording_clauses(kb):
    f1 = find(kb, "Private_Car_v4.pdf", "clause F1")
    assert f1 and "48 hours" in f1[0].text
    assert find(kb, "Private_Car_v4.pdf", "Schedule A")


def test_manual_sections(kb):
    assert find(kb, "Motor_Claims_Manual", "section 4.6")
    s73 = find(kb, "Motor_Claims_Manual", "section 7.3")
    assert s73 and "Annexure C" in s73[0].cross_refs
    e07 = find(kb, "Motor_Claims_Manual", "Annexure C, endorsement E-07")
    assert e07 and "2,500" in e07[0].text


def test_meta_status(kb):
    m = kb.meta
    assert m["Policy_Wording_Private_Car_v6_DRAFT.pdf"]["tier"] == "not_in_force"
    assert m["25_Claims_Desk_SOP_v2.4_under_review.docx"]["tier"] == "not_in_force"
    assert m["04_Claims_Desk_SOP.docx"]["tier"] == "authoritative"
    assert m["Sahyadri_Health_ArogyaPlus_Policy_Wording.pdf"]["insurer"] == "other"
    assert m["Sahyadri_General_DriveSecure_Brochure.pdf"]["insurer"] == "other"
    assert m["23_SIU_Case_Summaries_Nov2026.pdf"]["restricted"] == "manager_only"
    assert m["Memo_NR-2_2026-14_Delhi_NCR.pdf"]["region"] == "North-2"
    assert m["Circular_LS-CL-2026-44_scanned.pdf"]["region"] == "West-3"
    assert m["Circular_LS-CL-2026-33_scanned.pdf"]["status"] == "withdrawn"
    assert m["30_Facilities_Notice_Dec2026.pdf"]["tier"] == "noise"


def test_wording_versions(kb):
    eff = {v: m["effective_from"] for m in kb.meta.values() if m["doc_type"] == "wording" and m["status"] == "in_force"
           for v in [str(m["version"])]}
    assert eff == {"3": date(2025, 4, 1), "4": date(2026, 10, 1), "5": date(2026, 12, 15)}


def test_bm25_finds_f1(kb):
    hits = kb.index.search("how soon must a claim be intimated after a loss", f=Filter("claims_executive", version=5))
    assert hits[0].locator == "clause F1" and "v5" in hits[0].file


def test_filter_drops_restricted(kb):
    hits = kb.index.search("SIU repudiate pre-existing damage", k=50, f=Filter("claims_executive"))
    assert not any("SIU" in c.file for c in hits)
    hits = kb.index.search("SIU repudiate pre-existing damage", k=50, f=Filter("claims_manager"))
    assert any("SIU" in c.file for c in hits)
