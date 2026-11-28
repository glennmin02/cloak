import io
from typing import Dict, Iterator

import pandas as pd

from .detector import detect_column
from .strategies import apply_strategy

CHUNK_SIZE = 50_000


def get_preview(file_bytes: bytes, filename: str) -> Dict:
    is_csv = filename.lower().endswith(".csv")

    if is_csv:
        df = pd.read_csv(
            io.BytesIO(file_bytes), nrows=5, dtype=str, keep_default_na=False
        )
    else:
        df = pd.read_excel(io.BytesIO(file_bytes), nrows=5, dtype=str)
        df = df.fillna("")

    columns = list(df.columns)
    rows = df.to_dict(orient="records")

    suggestions = {
        col: detect_column(col, [row.get(col, "") for row in rows])
        for col in columns
    }

    return {"columns": columns, "rows": rows, "suggestions": suggestions}


def process_file(file_bytes: bytes, filename: str, column_config: Dict) -> bytes:
    is_csv = filename.lower().endswith(".csv")
    drop_cols = {col for col, cfg in column_config.items() if cfg.get("treatment") == "drop"}

    # Shared pseudonym mappings kept consistent across chunks
    contexts = {
        col: {}
        for col, cfg in column_config.items()
        if cfg.get("treatment") == "pseudonym"
    }

    if is_csv:
        chunks = pd.read_csv(
            io.BytesIO(file_bytes),
            chunksize=CHUNK_SIZE,
            dtype=str,
            keep_default_na=False,
        )
    else:
        full_df = pd.read_excel(io.BytesIO(file_bytes), dtype=str).fillna("")
        chunks = _iter_chunks(full_df, CHUNK_SIZE)

    processed: list = []
    for chunk in chunks:
        for col, cfg in column_config.items():
            if col not in chunk.columns:
                continue
            treatment = cfg.get("treatment", "none")
            if treatment in ("none", "drop"):
                continue
            options = cfg.get("options", {})
            context = contexts.get(col, {})
            chunk[col] = chunk[col].apply(
                lambda v, s=treatment, o=options, c=context: apply_strategy(v, s, o, c)
            )

        to_drop = [c for c in drop_cols if c in chunk.columns]
        if to_drop:
            chunk = chunk.drop(columns=to_drop)

        processed.append(chunk)

    result = pd.concat(processed, ignore_index=True)

    if is_csv:
        return result.to_csv(index=False).encode("utf-8")

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        result.to_excel(writer, index=False)
    return buf.getvalue()


def _iter_chunks(df: pd.DataFrame, size: int) -> Iterator[pd.DataFrame]:
    for start in range(0, len(df), size):
        yield df.iloc[start : start + size].copy()
