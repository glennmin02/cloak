import hashlib
import re
from typing import Any, Dict


def apply_strategy(value: Any, strategy: str, options: Dict = None, context: Dict = None) -> Any:
    if options is None:
        options = {}
    if context is None:
        context = {}

    # Keep None/NaN/empty as-is
    if value is None:
        return value
    str_val = str(value).strip()
    if str_val in ("", "nan", "None", "NaN"):
        return value

    if strategy == "none":
        return value
    elif strategy == "mask":
        return "[REDACTED]"
    elif strategy == "drop":
        return value  # column removed at DataFrame level
    elif strategy == "hash":
        return hashlib.sha256(str_val.encode()).hexdigest()[:16]
    elif strategy == "pseudonym":
        mapping = context.setdefault("mapping", {})
        if str_val not in mapping:
            prefix = options.get("prefix", "ID")
            mapping[str_val] = f"{prefix}_{len(mapping) + 1:04d}"
        return mapping[str_val]
    elif strategy == "partial":
        return _partial_redact(str_val, options.get("type", "auto"))
    elif strategy == "generalize":
        return _generalize_number(value, int(options.get("bucket_size", 10000)))
    elif strategy == "zeroise":
        return 0
    return value


def _partial_redact(value: str, ptype: str) -> str:
    if ptype in ("nric", "fin"):
        # S1234567A → S*****67A
        if len(value) > 4:
            return value[0] + "*" * (len(value) - 4) + value[-3:]
        return "****"

    elif ptype == "passport":
        # A1234567 → A****567
        if len(value) > 4:
            return value[0] + "****" + value[-3:]
        return "****"

    elif ptype == "email":
        if "@" in value:
            local, domain = value.split("@", 1)
            masked_local = (local[0] + "***") if local else "***"
            if "." in domain:
                ext = domain.rsplit(".", 1)[1]
                masked_domain = f"***.{ext}"
            else:
                masked_domain = "***"
            return f"{masked_local}@{masked_domain}"
        return "***@***"

    elif ptype == "phone":
        digits = re.sub(r"\D", "", value)
        if len(digits) >= 4:
            return "****" + digits[-4:]
        return "****"

    elif ptype == "name":
        parts = value.split()
        return " ".join((p[0] + "***") if p else "***" for p in parts)

    else:  # auto — keep first and last chars
        if len(value) > 2:
            keep = max(1, len(value) // 4)
            return value[0] + "*" * (len(value) - keep - 1) + value[-keep:]
        return "**"


def _generalize_number(value: Any, bucket_size: int) -> str:
    try:
        clean = re.sub(r"[$,\s]", "", str(value))
        num = float(clean)
        lower = int(num // bucket_size) * bucket_size
        upper = lower + bucket_size - 1
        return f"{lower:,} – {upper:,}"
    except (ValueError, TypeError):
        return "[REDACTED]"
