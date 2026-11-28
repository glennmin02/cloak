import pytest

from redactor.validator import (
    MAX_CONFIG_COLUMNS,
    MAX_FILE_BYTES,
    check_magic,
    check_size,
    sanitize_output_filename,
    validate_config,
)

XLSX_MAGIC = b"\x50\x4b\x03\x04"
XLS_MAGIC  = b"\xd0\xcf\x11\xe0"


# ── File size ─────────────────────────────────────────────────────────────

def test_size_ok():
    check_size(b"x" * 1024)

def test_size_exactly_at_limit():
    check_size(b"x" * MAX_FILE_BYTES)

def test_size_one_byte_over_limit():
    with pytest.raises(ValueError, match="limit"):
        check_size(b"x" * (MAX_FILE_BYTES + 1))

def test_size_zero_bytes():
    check_size(b"")


# ── Magic bytes ───────────────────────────────────────────────────────────

def test_xlsx_valid_magic():
    check_magic(XLSX_MAGIC + b"\x00" * 100, "payroll.xlsx")

def test_xlsx_elf_binary_rejected():
    with pytest.raises(ValueError, match="XLSX"):
        check_magic(b"\x7fELF\x00binary_data", "payroll.xlsx")

def test_xlsx_script_renamed_rejected():
    with pytest.raises(ValueError, match="XLSX"):
        check_magic(b"#!/usr/bin/python\nimport os\nos.system('rm -rf /')", "data.xlsx")

def test_xls_valid_magic():
    check_magic(XLS_MAGIC + b"\xa1\xb1" + b"\x00" * 100, "data.xls")

def test_xls_wrong_bytes_rejected():
    with pytest.raises(ValueError, match="XLS"):
        check_magic(XLSX_MAGIC + b"\x00" * 100, "data.xls")

def test_csv_valid_utf8():
    check_magic(b"Name,NRIC,Salary\nJohn,S1234567A,50000", "employees.csv")

def test_csv_valid_latin1():
    check_magic("Ñame,Value\nJosé,100".encode("latin-1"), "data.csv")

def test_csv_binary_data_rejected():
    with pytest.raises(ValueError):
        check_magic(bytes(range(256)) * 20, "data.csv")

def test_unsupported_extension_rejected():
    with pytest.raises(ValueError, match="Unsupported"):
        check_magic(b"hello world", "data.py")

def test_no_extension_rejected():
    with pytest.raises(ValueError, match="Unsupported"):
        check_magic(b"hello", "nodotfile")


# ── Config validation ─────────────────────────────────────────────────────

def test_valid_full_config():
    validate_config({
        "NRIC":       {"treatment": "partial",    "options": {"type": "nric"}},
        "Salary":     {"treatment": "generalize", "options": {"bucket_size": 10000}},
        "Name":       {"treatment": "pseudonym",  "options": {"prefix": "EMP"}},
        "Email":      {"treatment": "partial",    "options": {"type": "email"}},
        "DOB":        {"treatment": "mask",       "options": {}},
        "Dept":       {"treatment": "none",       "options": {}},
        "EmpID":      {"treatment": "hash",       "options": {}},
        "Bonus":      {"treatment": "zeroise",    "options": {}},
        "BankAcct":   {"treatment": "drop",       "options": {}},
    })

def test_unknown_treatment_rejected():
    with pytest.raises(ValueError, match="Unknown treatment"):
        validate_config({"col": {"treatment": "delete_all", "options": {}}})

def test_code_injection_as_treatment_rejected():
    with pytest.raises(ValueError, match="Unknown treatment"):
        validate_config({"col": {"treatment": "__import__('os').system('id')", "options": {}}})

def test_unknown_partial_type_rejected():
    with pytest.raises(ValueError, match="partial type"):
        validate_config({"col": {"treatment": "partial", "options": {"type": "unknown_type"}}})

def test_bad_prefix_path_traversal_rejected():
    with pytest.raises(ValueError, match="Prefix"):
        validate_config({"col": {"treatment": "pseudonym", "options": {"prefix": "../../etc"}}})

def test_bad_prefix_shell_injection_rejected():
    with pytest.raises(ValueError, match="Prefix"):
        validate_config({"col": {"treatment": "pseudonym", "options": {"prefix": "$(id)"}}})

def test_prefix_too_long_rejected():
    with pytest.raises(ValueError, match="Prefix"):
        validate_config({"col": {"treatment": "pseudonym", "options": {"prefix": "A" * 11}}})

def test_bucket_size_zero_rejected():
    with pytest.raises(ValueError):
        validate_config({"col": {"treatment": "generalize", "options": {"bucket_size": 0}}})

def test_bucket_size_too_large_rejected():
    with pytest.raises(ValueError):
        validate_config({"col": {"treatment": "generalize", "options": {"bucket_size": 99_000_000}}})

def test_too_many_columns_rejected():
    big = {f"col_{i}": {"treatment": "none", "options": {}} for i in range(MAX_CONFIG_COLUMNS + 1)}
    with pytest.raises(ValueError, match="limit"):
        validate_config(big)

def test_non_dict_config_rejected():
    with pytest.raises(ValueError):
        validate_config(["treatment", "mask"])

def test_non_dict_column_entry_rejected():
    with pytest.raises(ValueError):
        validate_config({"col": "mask"})


# ── Output filename sanitisation ──────────────────────────────────────────

def test_normal_filename():
    assert sanitize_output_filename("payroll.xlsx") == "payroll_redacted.xlsx"

def test_filename_with_spaces():
    result = sanitize_output_filename("HR Report Q4 2024.xlsx")
    assert " " not in result
    assert result.endswith("_redacted.xlsx")

def test_filename_header_injection():
    result = sanitize_output_filename('evil"; filename="malware.exe')
    assert '"' not in result
    assert ";" not in result

def test_filename_path_traversal():
    result = sanitize_output_filename("../../etc/passwd.csv")
    assert ".." not in result

def test_filename_no_extension():
    result = sanitize_output_filename("datafile")
    assert result == "datafile_redacted"  # no dot when there was no extension
