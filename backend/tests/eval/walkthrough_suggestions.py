"""Unit 3 Step 11: scripted HTTP walkthrough through the Vite proxy (live backend, real LLM).

Not a pytest file (no test_ prefix): it needs both servers running.

    backend:  .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
    frontend: npm run dev            (Vite on 127.0.0.1:5173, proxying /api)
    then, from backend/:  .venv/bin/python -m tests.eval.walkthrough_suggestions

The follow-up answer is vague on purpose ("Amazon cloud storage", never "AWS"),
so a rewrite that writes "AWS" is a genuine unsupported_term flag. The model is
not deterministic: some runs produce no flag, and those checks then print
NOT REACHED rather than pass.

Prints statuses, messages, IDs and fictional resume text only. Never touches the key.
"""

import httpx

from tests.eval.sample_jd import SAMPLE_JD
from tests.eval.sample_resume import SAMPLE_RESUME

BASE = "http://127.0.0.1:5173/api/sessions"
c = httpx.Client(timeout=200)
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}")


def msg(r: httpx.Response) -> str:
    try:
        return r.json()["error"]["message"]
    except Exception:
        return f"<no envelope: {r.text[:120]}>"


def expect_error(name: str, r: httpx.Response, status: int, message: str) -> None:
    check(name, r.status_code == status and msg(r) == message, f"{r.status_code} {msg(r)!r}")


sid = c.post(BASE).json()["session_id"]
S = f"{BASE}/{sid}"
print("session created")

# Before generation: the continue gate is closed.
st = c.get(S).json()
check("gate closed before generation", st["suggestions_generated"] is False)

r = c.post(f"{S}/resume", data={"text": SAMPLE_RESUME})
assert r.status_code == 200, (r.status_code, msg(r))
r = c.post(f"{S}/jd", json={"text": SAMPLE_JD})
assert r.status_code == 200, (r.status_code, msg(r))

# Generating before matching: G1.
expect_error(
    "generate before matching refused",
    c.post(f"{S}/suggestions"),
    409,
    "Please check your requirements first.",
)

r = c.post(f"{S}/requirements/match")
assert r.status_code == 200, (r.status_code, msg(r))
st = c.post(f"{S}/questions").json()
aws = next((q for q in st["questions"] if "AWS" in q["requirement"]), None)
assert aws, [q["requirement"] for q in st["questions"]]
# A vague answer on purpose: it never says "AWS" or "S3", so a rewrite that
# writes them has no source for the term and the real check must flag it.
r = c.post(
    f"{S}/questions/{aws['id']}/answer",
    json={
        "outcome": "answer",
        "answer": "Yes, I kept the tracker's raw data in Amazon cloud storage.",
    },
)
assert r.status_code == 200, (r.status_code, msg(r))

flagged = None
for attempt in range(1, 4):
    r = c.post(f"{S}/suggestions")
    assert r.status_code == 200, (r.status_code, msg(r))
    st = r.json()
    sugg = st["suggestions"]
    withheld = st["withheld_suggestion_count"]
    print(f"\n  generation {attempt}: {len(sugg)} suggestions, withheld={withheld}")
    for s in sugg:
        print(f"    {s['id']} {s['original_id']} ({s['group']}) flags={s['flags']}")
        print(f"       {s['proposed_text']}")
    flagged = next((s for s in sugg if s["flags"]), None)
    if flagged:
        break

check(
    "gate open after generation",
    st["suggestions_generated"] is True and st["stale"]["suggestions"] is False,
)
check("all pending after generation", all(s["status"] == "pending" for s in sugg))
first_ids = [s["id"] for s in sugg]


def patch(sid_: str, body: dict) -> httpx.Response:
    return c.patch(f"{S}/suggestions/{sid_}", json=body)


def find(state: dict, sug_id: str) -> dict:
    return next(s for s in state["suggestions"] if s["id"] == sug_id)


clean = next((s for s in sugg if not s["flags"]), None)
if clean:
    r = patch(clean["id"], {"decision": "accept"})
    check(
        "accept a clean suggestion",
        r.status_code == 200 and find(r.json(), clean["id"])["status"] == "accepted",
    )
    expect_error(
        "confirm on an unflagged suggestion refused",
        c.post(f"{S}/facts", json={"suggestion_id": clean["id"], "answer": "It is true."}),
        422,
        "This suggestion has no warning to confirm.",
    )
else:
    print("  (no clean suggestion in this generation; clean checks run after regenerating)")
clean_checked = clean is not None

if flagged:
    fid = flagged["id"]
    expect_error(
        "accept a flagged suggestion refused",
        patch(fid, {"decision": "accept"}),
        422,
        "Please edit this suggestion before accepting it.",
    )
    expect_error(
        "save flagged text unchanged refused",
        patch(fid, {"decision": "edit", "text": flagged["proposed_text"]}),
        422,
        "Please change the flagged part, or reject this suggestion.",
    )
    expect_error(
        "empty edit refused",
        patch(fid, {"decision": "edit", "text": "   "}),
        422,
        "Please type your version of this line.",
    )
    expect_error(
        "empty confirm refused",
        c.post(f"{S}/facts", json={"suggestion_id": fid, "answer": "  "}),
        422,
        "Please tell us what makes this true.",
    )

    facts_before = len(c.get(S).json()["facts"])
    r = c.post(f"{S}/facts", json={"suggestion_id": fid, "answer": "yes"})
    after = find(r.json(), fid)
    check(
        "confirm 'yes' keeps the flag",
        r.status_code == 200 and bool(after["flags"]),
        f"flags={after['flags']}",
    )
    check(
        "confirm 'yes' adds a fact as a source",
        len(r.json()["facts"]) == facts_before + 1
        and r.json()["facts"][-1]["id"] in after["source_ids"],
    )
    check("confirm leaves status pending", after["status"] == "pending")

    def detail_for(flag: str) -> str:
        kind, _, value = flag.partition(":")
        if kind == "verb_inflation":
            return f"I {value} it myself, from start to finish."
        if kind == "unsupported_term":
            return f"I used {value} for this work."
        return f"The figure {value} is correct; it comes from my own records."

    detail = " ".join(detail_for(f) for f in flagged["flags"])
    print(f"  confirm detail: {detail!r}")
    r = c.post(f"{S}/facts", json={"suggestion_id": fid, "answer": detail})
    after = find(r.json(), fid)
    check(
        "confirm with the real detail clears the flag",
        r.status_code == 200 and after["flags"] == [],
        f"flags={after['flags']}",
    )
    r = patch(fid, {"decision": "accept"})
    check(
        "accept after confirming",
        r.status_code == 200 and find(r.json(), fid)["status"] == "accepted",
    )
    if not clean:
        clean = flagged
else:
    for name in (
        "accept a flagged suggestion refused",
        "save flagged text unchanged refused",
        "confirm 'yes' keeps the flag",
        "confirm with the real detail clears the flag",
    ):
        check(
            name,
            False,
            "NOT REACHED: the real model produced no flagged suggestion in 3 generations",
        )

# Edit: any suggestion; the user's words replace the text and leave no flags.
target = sugg[-1]
new_text = target["proposed_text"] + " (edited by hand)"
r = patch(target["id"], {"decision": "edit", "text": new_text})
after = find(r.json(), target["id"])
check(
    "edit replaces the text, status edited, no flags",
    r.status_code == 200
    and after["status"] == "edited"
    and after["proposed_text"] == new_text
    and after["flags"] == [],
)
expect_error(
    "edit over 1,000 characters refused",
    patch(target["id"], {"decision": "edit", "text": "x" * 1000 + "y"}),
    422,
    "Please keep this line under 1,000 characters.",
)

# Change a decision.
if clean:
    r = patch(clean["id"], {"decision": "reject"})
    check(
        "change a decision (accepted -> rejected)",
        r.status_code == 200 and find(r.json(), clean["id"])["status"] == "rejected",
    )
    r = patch(clean["id"], {"decision": "accept"})
    check(
        "change it back (rejected -> accepted)",
        r.status_code == 200 and find(r.json(), clean["id"])["status"] == "accepted",
    )

check("continue gate open with decisions made", c.get(S).json()["suggestions_generated"] is True)

# Regenerate: old IDs are gone, everything resets.
r = c.post(f"{S}/suggestions")
st = r.json()
new_ids = [s["id"] for s in st["suggestions"]]
check(
    "regenerate gives new IDs only",
    r.status_code == 200 and not (set(new_ids) & set(first_ids)),
    f"old={first_ids} new={new_ids}",
)
check("regenerate resets every status", all(s["status"] == "pending" for s in st["suggestions"]))
expect_error(
    "old ID after regenerate refused",
    patch(first_ids[0], {"decision": "accept"}),
    422,
    "That suggestion no longer exists. Please reload.",
)
expect_error(
    "unknown ID refused",
    patch("sugg999", {"decision": "reject"}),
    422,
    "That suggestion no longer exists. Please reload.",
)

if not clean_checked:
    late = next((s for s in st["suggestions"] if not s["flags"]), None)
    if late:
        r = patch(late["id"], {"decision": "accept"})
        check(
            "accept a clean suggestion (after regenerate)",
            r.status_code == 200 and find(r.json(), late["id"])["status"] == "accepted",
        )
        expect_error(
            "confirm on an unflagged suggestion refused",
            c.post(f"{S}/facts", json={"suggestion_id": late["id"], "answer": "It is true."}),
            422,
            "This suggestion has no warning to confirm.",
        )
    else:
        check(
            "accept a clean suggestion",
            False,
            "NOT REACHED: no clean suggestion in either generation",
        )

# Re-matching makes suggestions stale: the gate closes and decide is refused.
c.post(f"{S}/requirements/match")
st = c.get(S).json()
check("re-matching closes the gate (suggestions stale)", st["stale"]["suggestions"] is True)
if new_ids:
    r = patch(new_ids[0], {"decision": "reject"})
    check(
        "decide on stale suggestions refused (409)",
        r.status_code == 409,
        f"{r.status_code} {msg(r)!r}",
    )

print(f"\n  {sum(ok for _, ok, _ in results)} of {len(results)} checks passed")
