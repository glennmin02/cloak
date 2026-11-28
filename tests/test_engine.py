import io
import pytest
import pandas as pd

from redactor.engine import get_preview, process_file

CSV_BASIC = b"Name,NRIC,Salary,Email\nJohn Doe,S1234567A,55000,john@example.com\nJane Smith,T7654321B,72000,jane@co.sg\n"


# ── Preview ───────────────────────────────────────────────────────────────

def test_preview_returns_columns():
    result = get_preview(CSV_BASIC, "test.csv")
    assert result["columns"] == ["Name", "NRIC", "Salary", "Email"]

def test_preview_returns_rows():
    result = get_preview(CSV_BASIC, "test.csv")
    assert len(result["rows"]) == 2

def test_preview_auto_detects_nric():
    result = get_preview(CSV_BASIC, "test.csv")
    assert result["suggestions"]["NRIC"]["treatment"] == "partial"
    assert result["suggestions"]["NRIC"]["options"]["type"] == "nric"

def test_preview_auto_detects_email():
    result = get_preview(CSV_BASIC, "test.csv")
    assert result["suggestions"]["Email"]["treatment"] == "partial"

def test_preview_auto_detects_salary():
    result = get_preview(CSV_BASIC, "test.csv")
    assert result["suggestions"]["Salary"]["treatment"] == "generalize"


# ── Redaction correctness ─────────────────────────────────────────────────

def _redact(csv_bytes, config):
    return pd.read_csv(io.BytesIO(process_file(csv_bytes, "test.csv", config)))

def test_mask_treatment():
    df = _redact(CSV_BASIC, {"Name": {"treatment": "mask", "options": {}}})
    assert all(v == "[REDACTED]" for v in df["Name"])

def test_partial_nric():
    df = _redact(CSV_BASIC, {"NRIC": {"treatment": "partial", "options": {"type": "nric"}}})
    assert df["NRIC"].iloc[0].startswith("S")
    assert "*" in df["NRIC"].iloc[0]
    assert "1234567" not in df["NRIC"].iloc[0]

def test_generalize_salary():
    df = _redact(CSV_BASIC, {"Salary": {"treatment": "generalize", "options": {"bucket_size": 10000}}})
    assert "55,000" not in str(df["Salary"].iloc[0])
    assert "–" in str(df["Salary"].iloc[0])

def test_zeroise_salary():
    df = _redact(CSV_BASIC, {"Salary": {"treatment": "zeroise", "options": {}}})
    assert all(str(v) == "0" for v in df["Salary"])

def test_pseudonym_consistency():
    df = _redact(CSV_BASIC, {"Name": {"treatment": "pseudonym", "options": {"prefix": "EMP"}}})
    assert df["Name"].iloc[0].startswith("EMP_")
    assert df["Name"].iloc[0] != df["Name"].iloc[1]  # different people get different IDs

def test_drop_removes_column():
    df = _redact(CSV_BASIC, {"Email": {"treatment": "drop", "options": {}}})
    assert "Email" not in df.columns

def test_none_treatment_keeps_value():
    df = _redact(CSV_BASIC, {"Name": {"treatment": "none", "options": {}}})
    assert df["Name"].iloc[0] == "John Doe"

def test_hash_treatment():
    df = _redact(CSV_BASIC, {"NRIC": {"treatment": "hash", "options": {}}})
    assert len(df["NRIC"].iloc[0]) == 16
    assert df["NRIC"].iloc[0] != "S1234567A"

def test_hash_is_deterministic():
    df1 = _redact(CSV_BASIC, {"NRIC": {"treatment": "hash", "options": {}}})
    df2 = _redact(CSV_BASIC, {"NRIC": {"treatment": "hash", "options": {}}})
    assert df1["NRIC"].iloc[0] == df2["NRIC"].iloc[0]

def test_empty_cells_preserved():
    csv = b"Name,NRIC\nJohn,S1234567A\n,\nJane,T7654321B\n"
    df = _redact(csv, {"NRIC": {"treatment": "partial", "options": {"type": "nric"}}})
    assert pd.isna(df["NRIC"].iloc[1]) or df["NRIC"].iloc[1] == ""

def test_unknown_column_in_config_is_ignored():
    df = _redact(CSV_BASIC, {"NonExistentCol": {"treatment": "mask", "options": {}}})
    assert list(df.columns) == ["Name", "NRIC", "Salary", "Email"]
