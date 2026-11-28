# Cloak — Development Log

Personal notes on how this project was built, what problems came up, and how they were solved.

---

## What it is

Cloak is a browser-based tool that redacts sensitive columns from Excel and CSV files before users share them with AI tools (ChatGPT, Copilot, etc.). It detects columns like NRIC, salary, passport number, and email address, lets the user choose a treatment per column, and exports a clean file.

It started as **myRedactor** — a FastAPI + vanilla HTML/JS app. Over time the requirements changed completely.

---

## How it started

The original design assumed users were technical: clone the repo, run `python main.py`, open `localhost:8000`. The Python backend used pandas to read and process files.

The problem: the actual target users are non-technical HR and ops staff on Windows. They don't have Python installed. They've never opened a terminal.

This forced a rethink.

---

## The pivot: standalone single HTML file

The solution was to move all file processing into the browser using **SheetJS (xlsx.js)**. With SheetJS bundled inline, a single `.html` file can:

- Read `.xlsx`, `.xls`, and `.csv` files
- Detect sensitive columns with heuristics
- Apply all 8 redaction treatments in JS
- Write out a new `.xlsx` file for download

The user experience becomes: download `cloak.html`, double-click it, done. No Python, no terminal, no install.

We kept the FastAPI server version for technical users who need to process files beyond browser limits.

---

## Build process

The standalone file is built by `build_standalone.py`:

1. Reads `dist/cloak-src.html` (the source template, uses CDN SheetJS)
2. Downloads SheetJS from cdnjs
3. Inlines the full SheetJS source into a `<script>` tag
4. Writes `dist/cloak.html` (~903 KB, works with no internet)

**Bug we hit:** SheetJS minified JS contains `\x` escape sequences. Python's `re.sub()` with a string replacement tried to interpret those as regex escape sequences and crashed. Fixed by passing a lambda as the replacement instead of a string:

```python
result = SCRIPT_TAG_RE.sub(lambda _: inline_tag, html)
```

---

## Browser compatibility problem

Safari on macOS blocks local `file://` HTML pages from making certain operations. Users got "Safari cannot open the file" errors. We tried a `.command` launcher (Python HTTP server), but macOS also blocked execution of that file unless the user manually ran `chmod +x` and `xattr -d com.apple.quarantine`.

Decision: drop Safari support entirely. Cloak is Chrome and Edge only. The `.command` launcher was deleted. The UI shows a "Chrome & Edge" badge.

---

## Large file problem (the hardest one)

### Round 1: 90 MB file → "File appears to be empty"

SheetJS loaded the entire workbook on the main thread. For a 90 MB file this caused an out-of-memory crash on the main thread. The workbook came back empty.

Fix: moved SheetJS parsing into a **Web Worker**. The Worker runs in a separate thread with its own memory heap. The ArrayBuffer is transferred zero-copy to the Worker via transferable objects:

```javascript
worker.postMessage({ ab, ext, maxRows }, [ab]);
```

Also added two-phase reading: preview reads only 50 rows (`sheetRows: 51`) for fast column detection. The full file is only re-read when the user clicks Redact.

### Round 2: 450K rows × 30 cols → "The first sheet is empty or unreadable"

Even with the Web Worker, the file still crashed. Root cause: SheetJS always loads the full **shared strings table (SST)** before `sheetRows` limits anything. An XLSX file with 450K rows of unique strings has an SST that can be 200–400 MB alone — enough to OOM the Worker's isolated heap.

Fix: lean SheetJS options to reduce overhead:
```javascript
{ cellFormula:false, cellHTML:false, cellNF:false, cellStyles:false }
```

Also added batch row processing with progress percentage so the spinner stays alive during redaction of large files:

```javascript
const BATCH = 10_000;
for (let i = 0; i < rows.length; i += BATCH) {
  // process slice
  await new Promise(r => setTimeout(r, 0)); // yield to UI
}
```

**Verified working ceiling: ~50 MB / 200,000 rows × 30 columns** (stress tested at 47 MB, 200K rows — passes). Files beyond 50 MB are blocked at upload with a clear error message.

---

## Redaction treatments

8 treatments are supported, all implemented in browser JS:

| Treatment | How it works |
|-----------|-------------|
| Keep | Pass through unchanged |
| Mask | Replace with `[REDACTED]` |
| Partial | Show fragment, asterisk the rest. Handles NRIC, email, phone, generic patterns |
| Generalize | Bucket a number into a range (e.g. 55,000 → 50,000–59,999) |
| Zeroise | Replace with `0` |
| Pseudonym | Assign a consistent fake ID per unique value. Same person = same ID. Uses a counter map |
| Hash | Web Crypto SHA-256 (`crypto.subtle.digest`), truncated to 16 hex chars. FNV-1a sync fallback if crypto unavailable |
| Remove col | Column is excluded entirely from output |

---

## Auto-detection

On file load, the app samples up to 20 values per column and runs heuristic detection:

- Column name matching (regex on header: "nric", "salary", "passport", etc.)
- Value pattern matching (NRIC format `S/T/F/G + 7 digits + letter`, email regex, phone patterns)
- Numeric column detection (salary, age ranges)

Detection suggests a default treatment — users can override any column.

---

## Branding

Renamed from myRedactor to **Cloak**. Design decisions:

- **Palette:** `#EDEDEB` cool stone background, `#1446F5` sharp electric blue for interactions only, `#0D0D0D` near-black text
- **Typography:** Space Grotesk (Google Fonts) — geometric but not cold
- **Logo:** a solid 28×7px black bar (`████`) referencing the redaction bar itself, next to the word "Cloak"
- **Radius:** 4px — crisp, not the rounded SaaS-card look
- Avoided warm cream + terracotta (default AI-generated aesthetic), avoided all-caps labels, avoided numbered markers

---

## GitHub release setup

- Repo: `https://github.com/glennmin02/cloak` (public)
- Distribution: users download `cloak.html` from GitHub Releases
- `.gitignore` excludes `.claude/`, `.idea/`, `.DS_Store`, `__pycache__`
- Version stamped in the UI (`v1.0.0` below the tagline)
- Update flow: manual — user checks Releases page, downloads new `cloak.html`, replaces old file

---

## File structure

```
cloak/
├── dist/
│   ├── cloak-src.html      # source template (CDN SheetJS)
│   └── cloak.html          # built distributable (SheetJS inlined, 903 KB)
├── static/
│   └── index.html          # server version UI
├── redactor/
│   ├── detector.py         # column detection heuristics
│   ├── engine.py           # redaction logic
│   ├── strategies.py       # treatment implementations
│   └── validator.py        # input validation
├── main.py                 # FastAPI server
├── build_standalone.py     # builds cloak.html from cloak-src.html
├── requirements.txt
└── requirements-dev.txt
```

---

## Key decisions summary

| Decision | Reason |
|----------|--------|
| Standalone HTML over web app | Target users can't install Python or run a server |
| Chrome & Edge only | Safari blocks local file:// execution; no workaround without a server |
| Web Worker for SheetJS | Main thread OOM on large files; Worker isolates memory |
| 50 MB hard cap | Verified ceiling; above this SheetJS SST causes Worker OOM |
| SheetJS 0.18.5 | Latest open-source version; Pro version needed for streaming (not viable) |
| Two-phase read | 50-row preview is instant even on 90 MB files; full parse only on Redact |
| MIT license | Code is fully visible in the HTML anyway; open source is the right call |
