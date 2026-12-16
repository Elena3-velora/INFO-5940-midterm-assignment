# Units of Work: Storywell

**Stage**: INCEPTION — Units Generation
**Date**: 2026-11-22
**Basis**: `requirements.md` §11, `stories.md` (24 stories as amended), `application-design/`
(approved), `unit-of-work-plan.md` (2 questions, answered, no blocking ambiguity)

> **Amendment 2026-12-16 (team-approved)** — two changes, recorded in full in
> `requirements.md` §15:
>
> 1. **Bullet reordering cut.** US-SUGGEST-06, US-SUGGEST-07 and FR-501 to FR-505 are out of
>    the MVP, along with `ReorderSuggestion`, `verify_reorder()`, `services/reordering.py`,
>    `api/reordering.py`, the `ReorderReview` screen, and their tests.
> 2. **Sequential, single-driver construction.** Units are built **one at a time, by one
>    driver**, in this order: **Foundation → Resume Pipeline → JD & Matching → Suggestions &
>    Verification → Cover Letter → Export.** Unit *numbers* below are unchanged, so the
>    cross-references embedded across the design documents stay valid — **build order and unit
>    number are now separate things.** The Build Sequencing and Workload Summary sections below
>    are updated accordingly.

**Definition** (per `units-generation.md`): Storywell is a **monolith** — one backend process,
one frontend dev server (`technical-environment.md` §4). Each unit below is a **logical
module grouping** for development purposes, not an independently deployable service.

---

## Unit 1: Foundation

**Owner**: Linghui Zhou. **Built first.** Also owns final integration.

**Responsibilities**: `app/models/`, `app/store.py` (`SessionState`/`SessionStore`,
including the FR-903/904 staleness methods), `app/llm/client.py` (`LLMClient`,
`FakeLLMClient`), `app/verification/` (**2 shared check modules — `suggestions.py`,
`matching.py`**; `reordering.py` cut 2026-12-16), `app/services/shared.py` (confirmed-fact creation,
final-resume-content assembly; style context cut 2026-12-16), `app/main.py`/API contract,
and the frontend wizard shell.

**Stories covered** (4, all Must — see `component-dependency.md`'s coupling rule and
`application-design.md` for why these specific stories sit here rather than in a feature
slice): US-FOUNDATION-01, US-FOUNDATION-02, US-FOUNDATION-03, US-FOUNDATION-04.

**Build sequencing** (**amended 2026-12-16** — sequential, single-driver):
1. Foundation is built **first and completely**, interfaces and real implementations together:
   Pydantic models, `SessionState`/`SessionStore`, `LLMClient` + `FakeLLMClient`, and the
   `services/shared.py` / `verification/*` functions from `component-methods.md`.
2. **Governance rule (retained)**: once committed, any change to a frozen interface must be
   agreed by all three developers. Under sequential construction the driver will encounter
   these interfaces again in each later unit; the rule now protects against *unilateral
   mid-build redefinition* rather than against breaking five people's parallel work.
3. Each later unit is built, in build order, against the finished Foundation — using
   `FakeLLMClient` for its tests.
4. No rebasing step is needed: Foundation's real implementations exist before any feature unit
   starts, which is a strict simplification over the original Interface-Frozen Early Start.

*Superseded*: the original plan (Question 2 of `unit-of-work-plan.md`) had Linghui commit
frozen interfaces within the first few days, five slices then building in parallel against them
with `FakeLLMClient`, Foundation's real implementation landing concurrently, and each slice
rebasing onto it before final integration. That sequencing assumed three developers working at
once over about three weeks.

**Definition of done**: all 4 stories' acceptance criteria pass against the real (not fake)
implementations, and every frozen interface signature is unchanged from what later units were
built against (or any change was agreed by all three, per the governance rule).

---

## Unit 2: JD & Matching

**Owner**: Xinyi Wang.

**Responsibilities**: `app/services/matching.py`, `app/services/follow_up.py`,
`app/api/requirements.py`, `app/api/facts.py` (shared endpoint with Unit 3 per the FR-330
resolution), `JDInput`, `RequirementListReview`, `RequirementChecklist`,
`FollowUpQuestions`.

**Stories covered** (5, all Must): US-MATCH-01, US-MATCH-02, US-MATCH-03, US-MATCH-04,
US-MATCH-05.

**Definition of done**: all 5 stories' acceptance criteria pass, including the
`found`-requires-evidence / `not_found`-requires-no-evidence invariant (FR-222–223, verified
via `verification/matching.py`).

---

## Unit 3: Suggestions & Verification

**Owner**: Xinyi Wang (same owner as Unit 2 — her combined workload, agreed by the team,
covers both the matching and truthfulness-enforcement core of the product).

**Responsibilities** (**as amended 2026-12-16**): `app/services/suggestions.py`,
`app/api/suggestions.py`, `app/verification/terms.py` (FR-424), `SuggestionsReview`.
*Cut 2026-12-16*: `app/services/reordering.py`, `app/api/reordering.py`, `ReorderReview`; then the
`StyleChoice` screen with FR-601 to FR-604.

**Stories covered** (**5**): US-SUGGEST-01 through US-SUGGEST-05 — 4 Must (01–04), 1 Should (05).
US-SUGGEST-06, US-SUGGEST-07 and US-SUGGEST-08 were cut 2026-12-16.

**Definition of done** (**the MoSCoW mitigation below has now been executed**):
- **Required**: the 4 Must stories (01–04) and the Should story 05 pass. (08 was cut 2026-12-16,
  a second use of the same mitigation, applied to a Should story.) This is the
  unit's full scope as of 2026-12-16.
- **Executed mitigation**: the tiered definition of done originally marked the 2 Could stories
  (06, 07 — bullet reordering) as the **first to cut** if the build window proved tight. On
  2026-12-16 the team invoked exactly that mitigation and cut them. The "Required" tier above
  is unchanged, so this unit's obligations are the same as they always were minus the stretch
  tier — no Must or Should story was touched.

---

## Unit 4: Cover Letter

**Owner**: Linghui Zhou (bundled with Foundation and Resume Pipeline, per the team's agreed
allocation — all three sit naturally with the Foundation/integration owner, since Cover
Letter is a thin orchestrator over `services/shared.py`, per `services.md`).

**Responsibilities**: `app/services/cover_letter.py`, `app/api/cover_letter.py`,
`CoverLetterDraft`.

**Stories covered** (3, all Must): US-COVER-01, US-COVER-02, US-COVER-03.

**Definition of done**: all 3 stories' acceptance criteria pass, including the PR-2 natural-
writing criterion (checked manually via the NFR-505 eval set, not an automated check).

---

## Unit 5: Resume Pipeline

**Owner**: Linghui Zhou.

**Responsibilities**: `app/services/resume.py`, `app/api/resume.py` — including
**`PATCH /api/sessions/{sid}/contact`** (FR-133), transferred from Foundation 2026-12-16 because
only the step 2 review screen uses it — `ResumeUpload`, `ParsedResumeReview`, `ContactUpdate`.

**Stories covered** (2, all Must): US-RESUME-01, US-RESUME-02.

**Definition of done**: both stories' acceptance criteria pass.

---

## Unit 6: Export

**Owner**: Yunzhu Qiu.

**Responsibilities**: `app/services/export.py`, `app/api/export.py`, `ExportStep`.

**Stories covered** (4, all Must): US-EXPORT-01, US-EXPORT-02, US-EXPORT-03, US-EXPORT-04.

**Definition of done**: all 4 stories' acceptance criteria pass; no other unit depends on
this unit.

---

## Workload Summary (team-agreed, per `unit-of-work-plan.md` Question 1 and the approval
response)

**As amended 2026-12-16.** Under sequential single-driver construction this table no longer
describes concurrent workload; it records **who is accountable for each unit's content and
review**.

| Owner | Units | Must stories | Should | Could | Total |
|---|---|---|---|---|---|
| Linghui Zhou | Foundation, Resume Pipeline, Cover Letter (+ final integration) | 4+2+3=9 | 0 | 0 | 9 |
| Xinyi Wang | JD & Matching, Suggestions & Verification | 5+4=9 | 2 | 0 | **11** |
| Yunzhu Qiu | Export | 4 | 0 | 0 | 4 |
| **Total** | All six units | **22** | **2** | **0** | **24** |

Xinyi Wang's total falls from 13 to 11 because both cut stories (US-SUGGEST-06, US-SUGGEST-07)
were hers, in Unit 3. The original asymmetry (Xinyi Wang: 13, Linghui Zhou: 9 + Foundation +
integration, Yunzhu Qiu: 4) was **intentional and team-agreed**: per the team's explicit
confirmation, the role labels in `README.md`/`aidlc-state.md`'s Team section describe
responsibilities for the mid-semester AI-DLC documents, not Construction coding capacity — all
three developers write code in Construction, and Xinyi Wang specifically agreed to own the two
heaviest, most truthfulness-critical units. **The agreed mitigation — cut US-SUGGEST-06/07
first — was invoked on 2026-12-16 and is now executed**; see Unit 3's definition of done.

---

## Code Organization Strategy (Greenfield)

Already fixed by `technical-environment.md` §5 and `application-design/components.md` — not
reopened here. **Flat module files within shared packages**, not per-unit subdirectories:

```
backend/
  app/
    main.py
    api/            # resume.py, requirements.py, facts.py, suggestions.py,
                     # cover_letter.py, export.py — one file per unit's endpoints
    services/        # resume.py, matching.py, follow_up.py, suggestions.py,
                     # cover_letter.py, export.py, shared.py — one file per unit's logic
    verification/    # suggestions.py, matching.py — Foundation-owned, shared
    llm/             # client.py (Foundation-owned)
    models/          # Foundation-owned
    store.py         # Foundation-owned
  tests/
    unit/, api/, fixtures/, eval/   # mirrors the services/ and verification/ structure
frontend/
  src/
    api/, components/, pages/       # one page/component group per unit, per components.md
```

Each unit maps to a **specific, named set of files** above — no two units share a file. This
was originally chosen so three developers' parallel work could not collide despite everything
living in shared top-level packages. **Under the 2026-12-16 sequential, single-driver model the
collision risk is gone, but the property is still worth keeping**: it means each unit in the
build order touches only new files, so completing a unit cannot regress an earlier one, and the
per-unit Code Generation gates stay cleanly separable.
