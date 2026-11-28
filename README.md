# Cloak

Redact sensitive columns from Excel and CSV files before sharing them with AI tools.

Runs entirely in your browser — nothing is uploaded or stored anywhere. Turn off your
Wi-Fi and it still works. Always review the exported file before sharing it.

---

## Download

**[Download cloak.html](https://github.com/glennmin02/cloak/releases/latest/download/cloak.html)**

Save the file, double-click it, and open it in your browser. Works best in **Chrome or Edge**.  
No installation, no Python, no terminal.

---

## How it works

1. Drop an `.xlsx`, `.xls`, or `.csv` file
2. Cloak detects sensitive columns automatically (NRIC, salary, passport, email, etc.)
3. Choose a treatment for each column
4. Click **Redact** — download the cleaned file as `*_cloaked.xlsx`

| Treatment | What it does |
|-----------|-------------|
| Keep | Leave the value unchanged |
| Mask | Replace with `[REDACTED]` |
| Partial | Show a fragment, asterisk the rest (`S1234567A → S*****67A`) |
| Generalize | Replace a number with a range bucket (`55,000 → 50,000 – 59,999`) |
| Zeroise | Replace with `0` |
| Pseudonym | Replace each unique value with a consistent fake ID (`John Doe → EMP_0001`) |
| Hash | One-way SHA-256 hash — duplicates detectable, original unrecoverable |
| Remove col | Delete the column entirely |

---

## Requirements

- **Browser:** Any modern browser. Works best in Chrome or Edge.
- **File size:** under 50 MB
- **Formats:** `.xlsx`, `.xls`, `.csv`

---

## Server version (large files / technical users)

For files that exceed browser limits, run the included Python server:

```bash
pip install -r requirements.txt
python main.py
```

Then open `http://localhost:8000` in your browser. The server processes files via pandas with no browser memory constraints.

---

## Updating

Check the [Releases](https://github.com/glennmin02/cloak/releases) page for new versions.  
Download the latest `cloak.html` and replace your existing file.  
The version number is shown below the tagline when the file is open.
