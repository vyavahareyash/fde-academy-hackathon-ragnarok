import os

import pytest

import config
import ingest


@pytest.fixture(scope="session")
def docs():
    return {d.name: d for d in ingest.load_all(config.DATA_DIR)}


def test_text_pdf(docs):
    d = docs["01_Policy_Wording_Private_Car_v4.pdf"]
    assert d.read_status == "ok" and "F1" in d.text
    lines = [l for l in d.text.splitlines() if l.strip()]
    assert all(a != b for a, b in zip(lines, lines[1:]))


def test_scan_without_layer(docs):
    d = docs["Circular_LS-CL-2026-41_scanned.pdf"]
    assert d.read_status == "ok"
    assert "30 days" in d.text and "West-3" in d.text


def test_scan_noisy_layer_uses_image(docs):
    t = docs["Circular_LS-CL-2026-44_scanned.pdf"].text
    assert "1,00,000" in t and "1,60,000" not in t


def test_docx_tracked_changes(docs):
    d = docs["25_Claims_Desk_SOP_v2.4_under_review.docx"]
    assert "24" in " ".join(d.extra["inserted"])
    assert "48" in d.text


def test_xlsx_hidden_sheets(docs):
    sheets = docs["26_Labour_Rate_Card_2026.xlsx"].extra["sheets"]
    assert sheets["Multipliers"]["state"] == "hidden"
    assert sheets["Rates_2025_superseded"]["state"] == "veryHidden"


def test_csv_cp1252(docs):
    assert docs["24_IT_Service_Desk_Export_Dec2026.csv"].read_status == "ok"


def test_encrypted_decrypts(docs):
    assert "CL-26-0005252" in docs["23_SIU_Case_Summaries_Nov2026.pdf"].text
    secrets = ingest.secrets()
    assert secrets
    for d in docs.values():
        assert not any(s in d.text for s in secrets), d.name


def test_redaction_is_narrow(docs):
    assert "Issued 1 August 2026" in docs["05_Surveyor_Guidelines.pdf"].text
    assert all(len(s) >= 6 for s in ingest.secrets())


def test_damaged_is_unreadable(docs):
    assert docs["22_Garage_Audit_G-114_Nov2026.pdf"].read_status == "unreadable"


def test_unknown_file_survives(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CACHE_DIR", str(tmp_path / "cache"))
    d = tmp_path / "documents"
    d.mkdir()
    (d / "x.bin").write_bytes(os.urandom(200))
    (d / "empty.pdf").write_bytes(b"")
    out = ingest.load_all(str(tmp_path))
    assert len(out) == 2 and all(x.read_status == "unreadable" for x in out)
