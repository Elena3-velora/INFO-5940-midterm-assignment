"""Unit 6 Step 11: scripted HTTP walkthrough through the Vite proxy (live backend, real LLM).

Not a pytest file (no test_ prefix): it needs both servers running.

    backend:  .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
    frontend: npm run dev            (Vite on 127.0.0.1:5173, proxying /api)
    then, from backend/:  .venv/bin/python -m tests.eval.walkthrough_export

The model is used only to parse, match, suggest and write the letter that the
export then prints; export itself makes no model call. Every check asserts the
message or the file content the user gets, not only the status. Every file is
read back and compared with the server's own `export_preview`.

Prints statuses, messages, file names and fictional resume text only.
"""

from __future__ import annotations

import zipfile
from io import BytesIO
from typing import Any

import httpx

from app.models import DocLine
from tests.eval.sample_jd import SAMPLE_JD
from tests.eval.sample_resume_weak import SAMPLE_RESUME_WEAK
from tests.unit.export_readback import assert_docx_matches, assert_pdf_matches, pdf_pages

BASE = "http://127.0.0.1:5173/api/sessions"
c = httpx.Client(timeout=200)
results: list[tuple[str, bool, str]] = []

NAME_REASON = "Your name is required before export."
LETTER_STALE = "Your cover letter is out of date."
NO_LETTER = "There is no cover letter to export. Choose the resume only."
CJK_PDF = (
    'The PDF font cannot show "李" (U+674E), "明" (U+660E) in "李明". '
    "Please export as DOCX instead."
)
SAFE_PARAGRAPH = "I would welcome the chance to talk with your team about this role."


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}")


def msg(r: httpx.Response) -> str:
    try:
        return str(r.json()["error"]["message"])
    except Exception:
        return f"<no envelope: {r.status_code}>"


def expect_error(name: str, r: httpx.Response, status: int, code: str, message: str) -> None:
    got = (r.status_code, r.json()["error"]["code"] if r.status_code >= 400 else "", msg(r))
    check(name, got == (status, code, message), f"{got[0]} {got[1]} {got[2]!r}")


def ok(r: httpx.Response) -> dict[str, Any]:
    assert r.status_code == 200, (r.status_code, msg(r))
    body: dict[str, Any] = r.json()
    return body


def lines(state: dict[str, Any], key: str) -> list[DocLine]:
    return [DocLine(**line) for line in state["export_preview"][key]]


def reads_back(name: str, data: bytes, fmt: str, expected: list[DocLine]) -> None:
    try:
        (assert_pdf_matches if fmt == "pdf" else assert_docx_matches)(data, expected)
        extra = f"{len(expected)} lines" + (f", {pdf_pages(data)} page(s)" if fmt == "pdf" else "")
        check(name, True, extra)
    except AssertionError as error:
        check(name, False, str(error)[:160])


sid = c.post(BASE).json()["session_id"]
S = f"{BASE}/{sid}"
EXPORT = f"{S}/export"
print("session created")


def export(contents: str, fmt: str) -> httpx.Response:
    return c.post(EXPORT, json={"contents": contents, "format": fmt})


# --- Build a real session ---------------------------------------------------------------
st = ok(c.post(f"{S}/resume", data={"text": SAMPLE_RESUME_WEAK}))
print(f"  parsed: {len(st['resume_items'])} items, name={st['contact']['name']!r}")
ok(c.post(f"{S}/jd", json={"text": SAMPLE_JD}))
ok(c.post(f"{S}/requirements/match"))
st = ok(c.post(f"{S}/suggestions"))
unflagged = [s for s in st["suggestions"] if not s["flags"]]
# Accept all unflagged but the last, which stays pending for the notice check.
for s in unflagged[:-1]:
    ok(c.patch(f"{S}/suggestions/{s['id']}", json={"decision": "accept"}))
st = ok(c.get(S))
pending = sum(1 for s in st["suggestions"] if s["status"] == "pending")
print(f"  {len(st['suggestions'])} suggestions, {len(unflagged) - 1 if unflagged else 0} "
      f"accepted, {pending} pending")  # fmt: skip

# --- Name required (B3) ------------------------------------------------------------------
original_name = st["contact"]["name"]
st = ok(c.patch(f"{S}/contact", json={"name": ""}))
check("empty name listed on the session", st["export_block_reasons"] == [NAME_REASON],
      str(st["export_block_reasons"]))  # fmt: skip
expect_error("empty name refuses export (409)", export("resume", "pdf"), 409, "EXPORT_BLOCKED",
             NAME_REASON)  # fmt: skip
st = ok(c.patch(f"{S}/contact", json={"name": original_name}))
check("name restored clears the reason", st["export_block_reasons"] == [])

# --- Resume exports, read back -----------------------------------------------------------
for fmt in ("docx", "pdf"):
    r = export("resume", fmt)
    disposition = r.headers.get("content-disposition", "")
    check(f"resume {fmt}: 200, file name, no-store",
          r.status_code == 200 and disposition.endswith(f'"Priya_Natarajan_Resume.{fmt}"')
          and r.headers.get("cache-control") == "no-store", disposition)  # fmt: skip
    reads_back(f"resume {fmt} reads back as the preview", r.content, fmt, lines(st, "resume"))

check(f"pending suggestions ({pending}) did not block export", pending == 0 or st["export_blocked"]
      is False, f"export_blocked={st['export_blocked']}")  # fmt: skip
expect_error("both without a letter refused (422)", export("both", "docx"), 422, "INVALID_INPUT",
             NO_LETTER)  # fmt: skip

# --- With a letter -----------------------------------------------------------------------
st = ok(c.post(f"{S}/cover-letter", json={"company": "Lakeside Mutual", "role_title": None}))
for p in st["cover_letter"]["paragraphs"]:
    if p["flags"]:
        print(f"  letter paragraph {p['id']} flagged {p['flags']}: replaced by a safe sentence")
        st = ok(c.patch(f"{S}/cover-letter/paragraphs/{p['id']}", json={"text": SAFE_PARAGRAPH}))
check("letter is exportable", st["letter_export_block_reasons"] == [],
      str(st["letter_export_block_reasons"]))  # fmt: skip

r = export("both", "pdf")
check("both pdf: one zip", r.status_code == 200 and r.headers["content-type"] == "application/zip"
      and r.headers["content-disposition"].endswith('"Priya_Natarajan_Application.zip"'),
      r.headers.get("content-disposition", ""))  # fmt: skip
with zipfile.ZipFile(BytesIO(r.content)) as archive:
    names = archive.namelist()
    check(
        "zip holds exactly the two files",
        names == ["Priya_Natarajan_Resume.pdf", "Priya_Natarajan_Cover_Letter.pdf"],
        str(names),
    )
    reads_back("zipped resume reads back", archive.read(names[0]), "pdf", lines(st, "resume"))
    reads_back("zipped letter reads back", archive.read(names[1]), "pdf",
               lines(st, "cover_letter"))  # fmt: skip
r = export("cover_letter", "docx")
reads_back("letter docx reads back", r.content, "docx", lines(st, "cover_letter"))
letter_text = [line.text for line in lines(st, "cover_letter")]
check("letter: name first, greeting, closing and name last; no placeholder",
      letter_text[0] == original_name and "Dear Hiring Manager," in letter_text[1:3]
      and letter_text[-2:] == ["Sincerely,", original_name]
      and not any("[" in t for t in letter_text),
      f"{letter_text[:3]} ... {letter_text[-2:]}")  # fmt: skip

# --- Letter out of date blocks only letter exports (B4, F2) ------------------------------
decided = next((s for s in st["suggestions"] if s["status"] == "accepted"), None)
if decided is None:
    check("letter out of date after a decision change", False, "NOT REACHED: nothing accepted")
else:
    st = ok(c.patch(f"{S}/suggestions/{decided['id']}", json={"decision": "reject"}))
    check("decision change makes the letter out of date",
          st["letter_export_block_reasons"] == [LETTER_STALE] and st["export_block_reasons"] == [],
          f"common={st['export_block_reasons']} "
          f"letter={st['letter_export_block_reasons']}")  # fmt: skip
    check("resume still exports", export("resume", "docx").status_code == 200)
    expect_error("both refused with the letter reason", export("both", "docx"), 409,
                 "EXPORT_BLOCKED", LETTER_STALE)  # fmt: skip
    reads_back("rejected line prints its original text", export("resume", "pdf").content, "pdf",
               lines(st, "resume"))  # fmt: skip

# --- A name the PDF font cannot show (C1) ------------------------------------------------
ok(c.patch(f"{S}/contact", json={"name": "李明"}))
expect_error("CJK name refuses PDF with the exact message", export("resume", "pdf"), 422,
             "INVALID_INPUT", CJK_PDF)  # fmt: skip
r = export("resume", "docx")
check("CJK name exports DOCX as Resume.docx",
      r.status_code == 200
      and r.headers["content-disposition"] == 'attachment; filename="Resume.docx"',
      r.headers.get("content-disposition", ""))  # fmt: skip
ok(c.patch(f"{S}/contact", json={"name": original_name}))

passed = sum(1 for _, good, _ in results if good)
print(f"\n{passed} of {len(results)} checks passed")
for name, good, detail in results:
    if not good:
        print(f"  FAILED: {name}  {detail}")
