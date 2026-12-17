# Security Test Instructions

Security Baseline is enabled, **scoped to a local single-user app** (aidlc-state.md → Extension
Configuration). The tests below are part of the default `uv run pytest`; none needs a key.

| Rule | What is tested | Where |
|---|---|---|
| SECURITY-03 | Log lines carry event names and counts only, never resume, JD or letter text | `tests/unit/test_log.py` and the per-service log tests |
| SECURITY-04 | Security headers on every response, including 404, 422 and 500 | `tests/api/test_security_headers.py` |
| SECURITY-05 | Input limits: upload size and pages, pasted text and JD length, requirement and answer length, export characters | `tests/unit/test_resume_intake.py`, `tests/api/test_requirements.py`, `tests/unit/test_export_characters.py` and the other API tests |
| SECURITY-08 (partial) | CORS allows only `http://localhost:5173`; an unknown session ID returns 404 | CORS: `tests/api/test_errors.py`; 404: `tests/api/test_sessions.py` |
| SECURITY-09 | The uniform error message; no stack trace or internal detail in a response | `tests/api/test_errors.py` |
| SECURITY-10 (partial) | Locked dependencies: `uv lock --check` exits 0, and `npm ci` refuses a mismatched lock | Build instructions step 4 |
| SECURITY-12 | No key in code or history; the key is never logged or returned | History scan in Part 4 of Build and Test (summary) |
| SECURITY-13 | Model output is parsed into Pydantic models; no `eval`, no pickle | Code review; structured-output tests |
| NFR-106 | Contact details never reach a prompt | `tests/unit/test_parse_resume.py`, `test_contact_extraction.py`, `test_wrap.py` and the prompt tests (`test_suggestions_prompt.py`, `test_cover_letter_prompt.py`) |

**Not applicable here, with reasons**:
- **Vulnerability scanning and SBOM** (part of SECURITY-10) are N/A by the project's scoping
  decision: no deployment, and no service account to run a scanner.
- **Authentication, authorization and rate-limit tests**: there are no accounts and no public
  endpoint (SECURITY-08, SECURITY-11 rate limiting, SECURITY-12 login rules).
- **Penetration testing**: the server listens on `127.0.0.1` only (NFR-201).

Run them all with:
```bash
cd backend
uv run pytest
cd ..
```
