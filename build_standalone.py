#!/usr/bin/env python3
"""
Builds dist/cloak.html — a fully self-contained version of Cloak that works
without an internet connection.

Usage:
    python build_standalone.py

What it does:
1. Downloads SheetJS (xlsx.full.min.js) from the cdnjs CDN.
2. Reads dist/cloak-src.html (the CDN-linked source template).
3. Replaces the <script src="...xlsx..."> tag with an inline <script> block.
4. Writes the result to dist/cloak.html.

The build is ~900 KB but opens instantly with no network needed.
"""

import re
import sys
import urllib.request
from pathlib import Path

SHEETJS_URL = "https://cdnjs.cloudflare.com/ajax/libs/xlsx/0.18.5/xlsx.full.min.js"
SRC_FILE    = Path(__file__).parent / "dist" / "cloak-src.html"
OUT_FILE    = Path(__file__).parent / "dist" / "cloak.html"

SCRIPT_TAG_RE = re.compile(
    r'<script\s+src="[^"]*xlsx[^"]*"[^>]*></script>',
    re.IGNORECASE,
)


def download(url: str) -> str:
    print(f"Downloading SheetJS from {url} …")
    req = urllib.request.Request(url, headers={"User-Agent": "cloak-build/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read().decode("utf-8")
    print(f"  {len(data):,} bytes")
    return data


def build() -> None:
    if not SRC_FILE.exists():
        sys.exit(f"Error: {SRC_FILE} not found. Run from the project root.")

    sheetjs_code = download(SHEETJS_URL)
    html = SRC_FILE.read_text(encoding="utf-8")

    if not SCRIPT_TAG_RE.search(html):
        sys.exit("Error: Could not find the SheetJS <script src=...> tag in the HTML.")

    inline_tag = f"<script>/* SheetJS {SHEETJS_URL} */\n{sheetjs_code}\n</script>"
    result     = SCRIPT_TAG_RE.sub(lambda _: inline_tag, html)

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(result, encoding="utf-8")

    size_kb = OUT_FILE.stat().st_size // 1024
    print(f"Written → {OUT_FILE}  ({size_kb:,} KB)")
    print("Done. Share dist/cloak.html — no internet required.")


if __name__ == "__main__":
    build()
