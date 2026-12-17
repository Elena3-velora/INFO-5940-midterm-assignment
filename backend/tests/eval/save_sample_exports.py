"""Unit 6 Step 13: save one DOCX and one PDF made from the weak sample resume.

Opt-in, like the other eval checks: it needs the API key (the resume is parsed,
matched and rewritten by the real model) and both servers running.

    backend:  .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
    frontend: npm run dev            (Vite on 127.0.0.1:5173, proxying /api)
    then, from backend/:  .venv/bin/python -m tests.eval.save_sample_exports

Goes through the HTTP API exactly as the Download button does and saves the
response bytes unchanged to `<repo>/exports/` (git-ignored). Writing files is
this script's job; the app itself writes nothing (EX-10). Each file is read
back and compared with the server's `export_preview` before it is saved.
Everything in the sample is fictional.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx

from app.models import DocLine
from tests.eval.sample_jd import SAMPLE_JD
from tests.eval.sample_resume_weak import SAMPLE_RESUME_WEAK
from tests.unit.export_readback import assert_docx_matches, assert_pdf_matches, pdf_pages

BASE = "http://127.0.0.1:5173/api/sessions"
OUT = Path(__file__).resolve().parents[3] / "exports"


def ok(r: httpx.Response) -> dict[str, Any]:
    assert r.status_code == 200, (r.status_code, r.text[:200])
    body: dict[str, Any] = r.json()
    return body


def main() -> None:
    c = httpx.Client(timeout=200)
    S = f"{BASE}/{c.post(BASE).json()['session_id']}"
    ok(c.post(f"{S}/resume", data={"text": SAMPLE_RESUME_WEAK}))
    ok(c.post(f"{S}/jd", json={"text": SAMPLE_JD}))
    ok(c.post(f"{S}/requirements/match"))
    st = ok(c.post(f"{S}/suggestions"))
    accepted = 0
    for s in st["suggestions"]:
        if not s["flags"]:  # accept every unflagged suggestion, so the file shows final text
            ok(c.patch(f"{S}/suggestions/{s['id']}", json={"decision": "accept"}))
            accepted += 1
    st = ok(c.get(S))
    print(f"parsed {len(st['resume_items'])} items; {len(st['suggestions'])} suggestions, "
          f"{accepted} accepted; export blocked: {st['export_block_reasons'] or 'no'}")  # fmt: skip
    expected = [DocLine(**line) for line in st["export_preview"]["resume"]]

    OUT.mkdir(exist_ok=True)
    for fmt, check in (("docx", assert_docx_matches), ("pdf", assert_pdf_matches)):
        r = c.post(f"{S}/export", json={"contents": "resume", "format": fmt})
        assert r.status_code == 200, (r.status_code, r.text[:200])
        name = r.headers["content-disposition"].split('filename="')[1].rstrip('"')
        check(r.content, expected)  # EX-2, before anything is saved
        path = OUT / name
        path.write_bytes(r.content)
        pages = f", {pdf_pages(r.content)} page(s)" if fmt == "pdf" else ""
        print(f"saved {path}  ({len(expected)} lines{pages}, {len(r.content):,} bytes)")

    print("\nThe resume as both files print it:")
    for line in expected:
        print(f"  [{line.kind:>8}] {'• ' if line.kind == 'bullet' else ''}{line.text}")


if __name__ == "__main__":
    main()
