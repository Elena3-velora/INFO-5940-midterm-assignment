"""Step 16's walkthrough, driven against a RUNNING server over real HTTP.

Not a test and not collected by pytest. Run it by hand, with the server up:

    uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
    uv run python -m tests.eval.walkthrough

HONEST SCOPE LIMIT, stated here so the report cannot overclaim: this drives the
server half of the app through its real routes, with real LLM calls and real
validation. It does NOT click the screens -- no browser driver is installed, and
adding one is not in this unit's scope. The four screens are covered instead by
the 35 React Testing Library tests in `frontend/src/components/unit2.test.tsx`,
which assert the request each control sends. What this script can prove, and the
component tests cannot, is that the routes accept those exact requests and that
the state transitions survive a real round trip.

Every step prints PASS or FAIL against what the design says should happen, so a
wrong answer is visible rather than something a reader has to infer.
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from typing import Any

from tests.eval.sample_jd import SAMPLE_JD
from tests.eval.sample_resume import SAMPLE_RESUME

BASE = "http://127.0.0.1:8000/api"

passed = 0
failed: list[str] = []


def check(label: str, condition: bool, detail: str = "") -> None:
    global passed
    if condition:
        passed += 1
        print(f"  PASS  {label}")
    else:
        failed.append(label)
        print(f"  FAIL  {label}  {detail}")


def call(method: str, path: str, body: Any = None) -> tuple[int, Any]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(f"{BASE}{path}", data=data, method=method)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def post_resume(session_id: str, text: str) -> tuple[int, Any]:
    """Multipart, because that is what the real step 1 screen sends."""
    boundary = "----storywell-walkthrough"
    payload = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="text"\r\n\r\n'
        f"{text}\r\n"
        f"--{boundary}--\r\n"
    ).encode()
    request = urllib.request.Request(
        f"{BASE}/sessions/{session_id}/resume", data=payload, method="POST"
    )
    request.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def main() -> int:
    print("\n=== 1. Session and resume (Unit 5, to have something to match) ===")
    status, session = call("POST", "/sessions")
    sid = session["session_id"]
    check("POST /sessions returns a session", status == 201 or status == 200, str(status))

    status, state = post_resume(sid, SAMPLE_RESUME)
    check("POST /resume accepts pasted text", status == 200, str(status))
    items = state["resume_items"]
    check("the resume parsed into items", len(items) > 0, f"{len(items)} items")
    check("grouping did not fall back", state["grouping_failed"] is False)
    entries = {i["entry_id"] for i in items if i["entry_id"]}
    print(f"        {len(items)} items, {len(entries)} entries")

    print("\n=== 2. Step 3: the JD (FR-210) ===")
    status, state = call("POST", f"/sessions/{sid}/jd", {"text": SAMPLE_JD})
    check("POST /jd accepts the JD", status == 200, str(status))
    requirements = state["requirements"]
    check("requirements came back", len(requirements) > 0, f"{len(requirements)}")
    check("at most 20 (FR-210)", len(requirements) <= 20)
    check("the JD text is stored for back-navigation", bool(state["jd_text"]))
    for n, text in enumerate(requirements, start=1):
        print(f"        {n}. {text}")

    status, rejected = call("POST", f"/sessions/{sid}/jd", {"text": "x" * 15_001})
    check("a 15,001-character JD is refused (J2)", status == 422, str(status))
    print(f"        message: {rejected.get('error', {}).get('message', rejected)}")

    print("\n=== 3. Step 4: one batch of edits, pre-batch indices (R9) ===")
    before = list(requirements)
    print(f"        before ({len(before)}): {[r[:34] for r in before]}")

    status, duplicate = call(
        "PATCH", f"/sessions/{sid}/requirements", [{"op": "add", "text": before[0]}]
    )
    message = duplicate.get("error", {}).get("message", "")
    # Asserting the STATUS ALONE is not enough, and my first version of this
    # script proved it: sending the batch as {"edits": [...]} instead of a bare
    # list also returns 422, from FastAPI's body validation, so the check passed
    # while never reaching R8 at all. The message is what distinguishes the two.
    check("adding an existing requirement is refused (R8)", status == 422, str(status))
    check(
        "and refused BY R8, with its own message, not a generic 422",
        "already have that requirement" in message,
        f"got: {message!r}",
    )

    status, state = call("PATCH", f"/sessions/{sid}/requirements", [])
    check("the refused batch changed nothing (all or nothing)", state["requirements"] == before)

    # One add, one edit, and TWO DELETES IN ONE BATCH -- the correction-4 case.
    # Indices 0 and 1 both refer to `before`, so this must remove the first two
    # requirements, not the first and the third.
    edits = [
        {"op": "delete", "index": 0},
        {"op": "delete", "index": 1},
        {"op": "edit", "index": 2, "text": "Builds dashboards a non-technical manager can read"},
        {"op": "add", "text": "Writes a monthly report without being chased"},
    ]
    status, state = call("PATCH", f"/sessions/{sid}/requirements", edits)
    check("the batch was accepted", status == 200, str(status))
    after = state["requirements"]
    print(f"        after ({len(after)}): {[r[:34] for r in after]}")

    expected = [
        *[r for n, r in enumerate(before) if n not in {0, 1} and n != 2],
        "Writes a monthly report without being chased",
    ]
    expected.insert(0, "Builds dashboards a non-technical manager can read")
    check(
        "two deletes removed requirements 1 and 2, not 1 and 3 (R9)",
        before[0] not in after and before[1] not in after and before[2] not in after,
        f"{after}",
    )
    check("the edit landed on the third requirement", expected[0] in after)
    check("the add landed last (never shifting an index)", after[-1] == expected[-1])
    check("no duplicate survived (R8)", len(after) == len(set(after)))

    print("\n=== 4. Step 5: matching from the button (FR-220) ===")
    status, state = call("POST", f"/sessions/{sid}/requirements/match")
    check("POST /requirements/match succeeds", status == 200, str(status))
    matches = state["matches"]
    check("every requirement has exactly one match (MI-1)", len(matches) == len(after))
    check(
        "the match order is the requirement order (MI-7)",
        [m["requirement"] for m in matches] == after,
    )
    known = {i["id"] for i in items}
    for m in matches:
        print(f"        [{m['status']:18}] {m['requirement'][:52]}  {m['evidence_ids']}")
    check(
        "every found match has evidence (MI-2)",
        all(m["evidence_ids"] for m in matches if m["status"] == "found"),
    )
    check(
        "no not_found match has evidence (MI-3)",
        all(not m["evidence_ids"] for m in matches if m["status"] == "not_found"),
    )
    check(
        "every evidence ID resolves to a real item (MI-4)",
        all(set(m["evidence_ids"]) <= known for m in matches),
    )
    check("matches are not stale after a fresh run", state["stale"]["matches"] is False)

    print("\n=== 5. Step 6: questions from the button (FR-301) ===")
    status, state = call("POST", f"/sessions/{sid}/questions")
    check("POST /questions succeeds", status == 200, str(status))
    questions = state["questions"]
    gaps = [m["requirement"] for m in matches if m["status"] != "found"]
    check(
        "a question exists for every gap (MI-10)",
        len(questions) == len(gaps),
        f"{len(questions)} vs {len(gaps)}",
    )
    check(
        "no question is about a found requirement (MI-5)",
        not (
            {q["requirement"] for q in questions}
            & {m["requirement"] for m in matches if m["status"] == "found"}
        ),
    )
    check("every question starts unanswered", all(q["state"] == "unanswered" for q in questions))
    check("and carries no fact yet (MI-6)", all(q["fact_id"] is None for q in questions))
    for q in questions:
        print(f"        {q['id']}  [{q['requirement'][:30]:32}] {q['question'][:62]}")

    if len(questions) < 3:
        print("  NOTE  fewer than 3 questions, so answer/no/skip cannot all be exercised")
        return report()

    print("\n=== 6. Answer one, say no to one, skip one (FR-320) ===")
    answered, said_no, skipped = questions[0], questions[1], questions[2]
    answer_text = "Yes - I tuned the warehouse queries behind the weekly clinic dashboard."

    status, state = call(
        "POST",
        f"/sessions/{sid}/questions/{answered['id']}/answer",
        {"outcome": "answer", "answer": answer_text},
    )
    check("an answer is accepted", status == 200, str(status))
    facts = state["facts"]
    check("exactly one fact was created", len(facts) == 1, f"{len(facts)}")
    check("the answer is stored verbatim", facts[0]["answer"] == answer_text)
    check(
        "the fact carries its requirement (correction 1)",
        facts[0]["requirement"] == answered["requirement"],
        str(facts[0]["requirement"]),
    )
    stored = next(q for q in state["questions"] if q["id"] == answered["id"])
    check("the question is now answered", stored["state"] == "answered")
    check("and points at the fact (MI-6)", stored["fact_id"] == facts[0]["id"])
    status_now = next(m for m in state["matches"] if m["requirement"] == answered["requirement"])
    was = next(m for m in matches if m["requirement"] == answered["requirement"])
    check(
        "the match status did NOT change (decision 5)",
        status_now["status"] == was["status"],
        f"{was['status']} -> {status_now['status']}",
    )

    status, state = call(
        "POST", f"/sessions/{sid}/questions/{said_no['id']}/answer", {"outcome": "no"}
    )
    check("'no' is accepted with no text (A5)", status == 200, str(status))
    check("it created no fact", len(state["facts"]) == 1)
    check(
        "and is recorded on the question",
        next(q for q in state["questions"] if q["id"] == said_no["id"])["state"] == "no",
    )

    status, state = call(
        "POST", f"/sessions/{sid}/questions/{skipped['id']}/answer", {"outcome": "skip"}
    )
    check("'skip' is accepted", status == 200, str(status))
    check(
        "and is recorded on the question",
        next(q for q in state["questions"] if q["id"] == skipped["id"])["state"] == "skipped",
    )
    check("still exactly one fact", len(state["facts"]) == 1)

    status, again = call(
        "POST",
        f"/sessions/{sid}/questions/{answered['id']}/answer",
        {"outcome": "answer", "answer": "Actually, no."},
    )
    check("an answered question cannot be answered again (A2)", status == 422, str(status))
    print(f"        message: {again.get('error', {}).get('message', again)}")

    status, long = call(
        "POST",
        f"/sessions/{sid}/questions/{questions[-1]['id']}/answer",
        {"outcome": "answer", "answer": "x" * 1_001},
    )
    check("a 1,001-character answer is refused (SECURITY-05)", status == 422, str(status))

    print("\n=== 7. Back on step 5: 'You confirmed' still has its data ===")
    _, state = call("GET", f"/sessions/{sid}")
    fact = next((f for f in state["facts"] if f["requirement"] == answered["requirement"]), None)
    check("the fact is findable by requirement text, as the screen looks it up", fact is not None)
    check("and still holds the answer the screen renders", bool(fact and fact["answer"]))

    print("\n=== 8. Re-run matching (§4.1 and the team's addition) ===")
    facts_before = state["facts"]
    status, state = call("POST", f"/sessions/{sid}/requirements/match")
    check("the re-run succeeds", status == 200, str(status))
    check("the questions were cleared", state["questions"] == [], str(len(state["questions"])))
    check("the facts survived", state["facts"] == facts_before, f"{len(state['facts'])}")

    status, state = call("POST", f"/sessions/{sid}/questions")
    check("questions regenerate", status == 200, str(status))
    repeats = [q for q in state["questions"] if q["requirement"] == answered["requirement"]]
    check(
        "the answered requirement is NOT asked again (correction 2)",
        not repeats,
        f"{[q['question'] for q in repeats]}",
    )
    asked = answered["requirement"][:40]
    print(f"        {len(state['questions'])} questions now, none about {asked!r}")

    still = next((f for f in state["facts"] if f["requirement"] == answered["requirement"]), None)
    check("and the confirmation still renders after the re-run", still is not None)

    print("\n=== 9. A new JD resets the derived work, keeps the facts (decision 6) ===")
    status, state = call("POST", f"/sessions/{sid}/jd", {"text": SAMPLE_JD})
    check("the new JD is accepted", status == 200, str(status))
    check("matches were cleared", state["matches"] == [])
    check("questions were cleared", state["questions"] == [])
    check("facts were kept", len(state["facts"]) == 1)

    return report()


def report() -> int:
    print(f"\n=== {passed} passed, {len(failed)} failed ===")
    for label in failed:
        print(f"  FAILED: {label}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
