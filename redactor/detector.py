import re
from typing import Any, Dict, List

NRIC_RE = re.compile(r"^[STFGM]\d{7}[A-Z]$", re.IGNORECASE)
PASSPORT_RE = re.compile(r"^[A-Z]\d{7,8}$", re.IGNORECASE)
EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$")
PHONE_RE = re.compile(r"^[\+\s\-\(\)]*\d[\d\s\-\(\)]{6,14}$")

# (keywords_in_col_name, suggestion)
_COLUMN_RULES = [
    (["nric", "fin", "ic_no", "id_no", "national_id", "id_number"],
     {"treatment": "partial", "options": {"type": "nric"}}),
    (["passport"],
     {"treatment": "partial", "options": {"type": "passport"}}),
    (["email", "e_mail", "email_address"],
     {"treatment": "partial", "options": {"type": "email"}}),
    (["phone", "mobile", "tel", "telephone", "contact_no", "hp", "handphone", "cell"],
     {"treatment": "partial", "options": {"type": "phone"}}),
    (["salary", "wage", "pay", "income", "compensation", "ctc", "basic", "gross", "net_pay"],
     {"treatment": "generalize", "options": {"bucket_size": 10000}}),
    (["name", "fullname", "full_name", "employee_name", "staff_name"],
     {"treatment": "pseudonym", "options": {"prefix": "EMP"}}),
    (["dob", "birth", "birthday", "date_of_birth", "birth_date"],
     {"treatment": "mask", "options": {}}),
    (["address", "addr", "street", "postal", "home_address"],
     {"treatment": "mask", "options": {}}),
    (["bank", "account_no", "account_number", "bank_account", "iban"],
     {"treatment": "mask", "options": {}}),
]


def detect_column(col_name: str, sample_values: List[Any]) -> Dict:
    col_key = col_name.lower().replace(" ", "_").replace("-", "_")

    for keywords, suggestion in _COLUMN_RULES:
        for kw in keywords:
            if kw == col_key or kw in col_key:
                return dict(suggestion)

    # Value-pattern scan on samples
    non_null = [
        str(v).strip()
        for v in sample_values
        if v is not None and str(v).strip() not in ("", "nan", "None")
    ]
    if not non_null:
        return {"treatment": "none", "options": {}}

    threshold = max(1, len(non_null) * 0.6)
    if sum(1 for v in non_null if NRIC_RE.match(v)) >= threshold:
        return {"treatment": "partial", "options": {"type": "nric"}}
    if sum(1 for v in non_null if EMAIL_RE.match(v)) >= threshold:
        return {"treatment": "partial", "options": {"type": "email"}}
    if sum(1 for v in non_null if PASSPORT_RE.match(v)) >= threshold:
        return {"treatment": "partial", "options": {"type": "passport"}}
    if sum(1 for v in non_null if PHONE_RE.match(v)) >= threshold:
        return {"treatment": "partial", "options": {"type": "phone"}}

    return {"treatment": "none", "options": {}}
