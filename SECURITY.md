# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 1.0.x   | Yes       |

Only the latest release receives security fixes.

## Scope

Cloak processes files entirely in the browser. No data is transmitted to any
server. The relevant attack surface is:

- **Standalone HTML file** — malicious input files that could cause the
  browser-side JS to behave unexpectedly (e.g. formula injection in output,
  logic errors in redaction treatments that leave sensitive values partially
  exposed)
- **Server version** (`main.py`) — the FastAPI endpoint that accepts file
  uploads from `localhost`; relevant only to users running the server locally
- **Redaction correctness** — bugs where a treatment (hash, partial mask,
  pseudonym, etc.) does not fully obscure the original value as documented

Out of scope:
- Vulnerabilities requiring physical access to the user's machine
- Brute-forcing hashed values (SHA-256 truncated to 16 hex chars is documented
  as a one-way transform, not encryption)
- Issues in third-party dependencies (SheetJS, FastAPI) — report those upstream

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Report privately via one of these channels:

1. **GitHub private security advisory** — go to the repository's Security tab
   and click "Report a vulnerability"
2. **Email** — send details to **kaungzayarmin71@gmail.com** with the subject
   line `[Cloak Security]`

Include:
- A description of the vulnerability and its potential impact
- Steps to reproduce (a minimal test file or proof of concept is helpful)
- The version of Cloak affected

You will receive an acknowledgement within **5 business days**. If the report is
confirmed, a fix will be prioritised for the next release and you will be
credited in the release notes unless you prefer otherwise.
