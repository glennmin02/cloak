import logging
import re

logger = logging.getLogger(__name__)

MAX_FILE_MB    = 100
MAX_FILE_BYTES = MAX_FILE_MB * 1_048_576
MAX_CONFIG_COLUMNS = 500

# File magic bytes
_XLSX_MAGIC = b"\x50\x4b\x03\x04"  # ZIP (all OOXML files)
_XLS_MAGIC  = b"\xd0\xcf\x11\xe0"  # OLE2 compound document

VALID_TREATMENTS = frozenset({
    "none", "mask", "partial", "generalize",
    "zeroise", "pseudonym", "hash", "drop",
})
VALID_PARTIAL_TYPES = frozenset({
    "auto", "nric", "fin", "passport", "email", "phone", "name",
})

_SAFE_PREFIX  = re.compile(r"^[A-Za-z0-9_]{1,10}$")
# Dots excluded from base so path-traversal sequences (../../) can't survive
_UNSAFE_BASE  = re.compile(r"[^\w\-]")
_UNSAFE_EXT   = re.compile(r"[^\w]")


# ── File checks ───────────────────────────────────────────────────────────

def check_size(data: bytes) -> None:
    if len(data) > MAX_FILE_BYTES:
        raise ValueError(f"File exceeds the {MAX_FILE_MB} MB limit.")


def check_magic(data: bytes, filename: str) -> None:
    """Confirm file bytes match the declared extension."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext == "xlsx":
        if data[:4] != _XLSX_MAGIC:
            raise ValueError("File content does not match an XLSX file.")
    elif ext == "xls":
        if data[:4] != _XLS_MAGIC:
            raise ValueError("File content does not match an XLS file.")
    elif ext == "csv":
        # Null bytes are present in virtually every binary format but never in text CSVs
        if b"\x00" in data[:4096]:
            raise ValueError("CSV file contains binary data (null bytes found).")
        try:
            data[:4096].decode("utf-8")
        except UnicodeDecodeError:
            try:
                data[:4096].decode("latin-1")
            except UnicodeDecodeError:
                raise ValueError("CSV file does not appear to contain valid text.")
    else:
        raise ValueError(f"Unsupported file type '.{ext}'. Upload XLSX, XLS, or CSV.")


# ── Config validation ─────────────────────────────────────────────────────

def validate_config(config: object) -> None:
    if not isinstance(config, dict):
        raise ValueError("Config must be a JSON object.")
    if len(config) > MAX_CONFIG_COLUMNS:
        raise ValueError(f"Config exceeds the {MAX_CONFIG_COLUMNS}-column limit.")

    for col, cfg in config.items():
        if not isinstance(col, str) or len(col) > 255:
            raise ValueError("Column names must be strings under 255 characters.")
        if not isinstance(cfg, dict):
            raise ValueError(f"Config entry for '{col}' must be an object.")

        treatment = cfg.get("treatment", "none")
        if treatment not in VALID_TREATMENTS:
            raise ValueError(f"Unknown treatment '{treatment}' for column '{col}'.")

        opts = cfg.get("options", {})
        if not isinstance(opts, dict):
            raise ValueError(f"Options for '{col}' must be an object.")

        if treatment == "partial":
            ptype = opts.get("type", "auto")
            if ptype not in VALID_PARTIAL_TYPES:
                raise ValueError(f"Unknown partial type '{ptype}' for column '{col}'.")

        elif treatment == "generalize":
            bucket = opts.get("bucket_size", 10000)
            try:
                b = int(bucket)
                if not (1 <= b <= 10_000_000):
                    raise ValueError()
            except (TypeError, ValueError):
                raise ValueError(f"bucket_size for '{col}' must be an integer between 1 and 10,000,000.")

        elif treatment == "pseudonym":
            prefix = opts.get("prefix", "ID")
            if not isinstance(prefix, str) or not _SAFE_PREFIX.match(prefix):
                raise ValueError(
                    f"Prefix for '{col}' must be 1–10 alphanumeric/underscore characters."
                )


# ── Output filename ───────────────────────────────────────────────────────

def sanitize_output_filename(user_filename: str) -> str:
    """Strip characters that could inject into a Content-Disposition header."""
    base, sep, ext = user_filename.rpartition(".")
    if not sep:
        # No extension — sanitize the whole name and return without one
        safe = _UNSAFE_BASE.sub("_", user_filename).strip("_") or "output"
        return f"{safe}_redacted"
    # Strip dots from base too (prevents ../../ path traversal surviving as .._.._)
    safe_base = _UNSAFE_BASE.sub("_", base).strip("_") or "output"
    safe_ext  = _UNSAFE_EXT.sub("", ext)[:10] or "xlsx"
    return f"{safe_base}_redacted.{safe_ext}"
