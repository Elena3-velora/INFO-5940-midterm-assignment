"""Unit 4 Step 10: scripted HTTP walkthrough through the Vite proxy (live backend, real LLM).

Not a pytest file (no test_ prefix): it needs both servers running.

    backend:  .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
    frontend: npm run dev            (Vite on 127.0.0.1:5173, proxying /api)
    then, from backend/:  .venv/bin/python -m tests.eval.walkthrough_cover_letter

Every check asserts the message the user sees, not only the status. The model is
not deterministic: the "flagged paragraph" checks need it to write at least one
flagged paragraph and print NOT REACHED when it does not.

Prints statuses, messages, IDs and fictional resume text only. Never touches the key.
"""

from typing import Any

import httpx

from tests.eval.sample_jd import SAMPLE_JD
from tests.eval.sample_resume_weak import SAMPLE_RESUME_WEAK

BASE = "http://127.0.0.1:5173/api/sessions"
c = httpx.Client(timeout=200)
results: list[tuple[str, bool, str]] = []

FLAGGED_REASON = "Your cover letter has warnings to resolve."
STALE_REASON = "Your cover letter is out of date."  # Unit 6 D-7


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}")


def msg(r: httpx.Response) -> str:
    try:
        return str(r.json()["error"]["message"])
    except Exception:
        return f"<no envelope: {r.text[:120]}>"


def expect_error(name: str, r: httpx.Response, status: int, message: str) -> None:
    check(name, r.status_code == status and msg(r) == message, f"{r.status_code} {msg(r)!r}")


def ok(r: httpx.Response) -> dict[str, Any]:
    assert r.status_code == 200, (r.status_code, msg(r))
    body: dict[str, Any] = r.json()
    return body


sid = c.post(BASE).json()["session_id"]
S = f"{BASE}/{sid}"
LETTER = f"{S}/cover-letter"
print("session created")


def edit(pid: str, text: str) -> httpx.Response:
    return c.patch(f"{LETTER}/paragraphs/{pid}", json={"text": text})


ok(c.post(f"{S}/resume", data={"text": SAMPLE_RESUME_WEAK}))
ok(c.post(f"{S}/jd", json={"text": SAMPLE_JD}))
expect_error("generate before matching refused", c.post(LETTER, json={}), 409,
             "Please check your requirements first.")  # fmt: skip
ok(c.post(f"{S}/requirements/match"))
expect_error("generate before suggestions refused", c.post(LETTER, json={}), 409,
             "Please review the suggestions first.")  # fmt: skip

st = ok(c.post(f"{S}/suggestions"))
accepted = []
for s in st["suggestions"]:
    if not s["flags"]:
        ok(c.patch(f"{S}/suggestions/{s['id']}", json={"decision": "accept"}))
        accepted.append(s["id"])
print(f"  {len(st['suggestions'])} suggestions, {len(accepted)} accepted")

r = c.post(LETTER, json={"company": "x" * 101, "role_title": None})
check("company over 100 characters refused (422)", r.status_code == 422, str(r.status_code))

st = ok(c.post(LETTER, json={"company": "Lakeside Mutual Insurance", "role_title": "Data Analyst"}))
letter = st["cover_letter"]
paras = letter["paragraphs"]
print(f"\n  letter: {len(paras)} paragraphs")
for p in paras:
    print(f"    {p['id']} flags={p['flags']} sources={p['source_ids']}")
check("letter has greeting, closing and 3-4 paragraphs",
      letter["greeting"] == "Dear Hiring Manager," and letter["closing"] == "Sincerely,"
      and 3 <= len(paras) <= 4)  # fmt: skip
check(
    "company and role stored as typed",
    (letter["company"], letter["role_title"]) == ("Lakeside Mutual Insurance", "Data Analyst"),
)
check("letter is current after generating", st["stale"]["cover_letter"] is False)
final = {i["id"]: i["text"] for i in st["final_resume_items"]}
check("final_resume_items carry accepted text",
      all(final[s["original_id"]] == s["proposed_text"]
          for s in st["suggestions"] if s["id"] in accepted))  # fmt: skip
check("reload returns the same letter", c.get(S).json()["cover_letter"] == letter)
any_flag = any(p["flags"] for p in paras)
check("flagged-letter export reason matches the flags",
      (FLAGGED_REASON in st["letter_export_block_reasons"]) == any_flag)  # fmt: skip

clean = next((p for p in paras if not p["flags"]), None)
expect_error("empty edit refused", edit(paras[0]["id"], "   "), 422,
             "Please type your version of this paragraph.")  # fmt: skip
r = edit(paras[0]["id"], "x" * 1001)
check("edit over 1,000 characters refused (422)", r.status_code == 422, str(r.status_code))

flagged = [p for p in paras if p["flags"]]
if flagged:
    first = flagged[0]
    expect_error("save flagged paragraph unchanged refused", edit(first["id"], first["text"]), 422,
                 "Please change the flagged part, or regenerate the letter.")  # fmt: skip
    for p in flagged:
        st = ok(edit(p["id"], p["text"] + " (edited by hand)"))
    after = {p["id"]: p for p in st["cover_letter"]["paragraphs"]}
    check(
        "edits clear flags and mark edited",
        all(after[p["id"]]["flags"] == [] and after[p["id"]]["edited"] for p in flagged),
    )
    check("flagged-letter export reason gone once every flag is edited",
          FLAGGED_REASON not in st["letter_export_block_reasons"])  # fmt: skip
    check("an edit marks nothing stale", st["stale"]["cover_letter"] is False)
else:
    for name in ("save flagged paragraph unchanged refused", "edits clear flags and mark edited"):
        check(name, False, "NOT REACHED: the real model wrote no flagged paragraph")

if clean:
    st = ok(edit(clean["id"], clean["text"]))
    p = next(x for x in st["cover_letter"]["paragraphs"] if x["id"] == clean["id"])
    check("an unflagged paragraph may be saved unchanged", p["edited"] and p["flags"] == [])

# A suggestion decision change makes the letter out of date (FR-903.1).
if accepted:
    st = ok(c.patch(f"{S}/suggestions/{accepted[0]}", json={"decision": "reject"}))
    check(
        "changing a suggestion decision makes the letter out of date",
        st["stale"]["cover_letter"] is True and STALE_REASON in st["letter_export_block_reasons"],
    )
    expect_error("editing an out-of-date letter refused", edit(paras[0]["id"], "New words."), 409,
                 "Your letter is out of date. Please regenerate it first.")  # fmt: skip
else:
    check("changing a suggestion decision makes the letter out of date", False,
          "NOT REACHED: no suggestion was accepted")  # fmt: skip

old_ids = [p["id"] for p in paras]
st = ok(c.post(LETTER, json={}))
new_ids = [p["id"] for p in st["cover_letter"]["paragraphs"]]
check("regenerate gives new IDs only", not (set(new_ids) & set(old_ids)),
      f"old={old_ids} new={new_ids}")  # fmt: skip
check("regenerated letter is current and has no company", st["stale"]["cover_letter"] is False
      and st["cover_letter"]["company"] is None)  # fmt: skip
expect_error("old paragraph ID after regenerate refused", edit(old_ids[0], "x"), 422,
             "That paragraph no longer exists. Please reload.")  # fmt: skip

# Remove (D-5), while out of date.
if accepted:  # the letter stays out of date: re-accepting is another decision change
    ok(c.patch(f"{S}/suggestions/{accepted[0]}", json={"decision": "accept"}))
st = c.get(S).json()
print(
    f"  before remove: stale={st['stale']['cover_letter']}"
    f" reasons={st['letter_export_block_reasons']}"
)
st = ok(c.delete(LETTER))
check("remove clears the letter and every letter export reason",
      st["cover_letter"] is None and st["stale"]["cover_letter"] is False
      and FLAGGED_REASON not in st["letter_export_block_reasons"]
      and STALE_REASON not in st["letter_export_block_reasons"],
      f"reasons={st['letter_export_block_reasons']}")  # fmt: skip
st = ok(c.delete(LETTER))
check("removing again changes nothing", st["cover_letter"] is None)
expect_error("editing after remove refused", edit(new_ids[0], "x"), 422,
             "That paragraph no longer exists. Please reload.")  # fmt: skip

print(f"\n  {sum(ok_ for _, ok_, _ in results)} of {len(results)} checks passed")
