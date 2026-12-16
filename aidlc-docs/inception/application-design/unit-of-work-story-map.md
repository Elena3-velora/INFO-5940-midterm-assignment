# Unit of Work Story Map: Storywell

**Stage**: INCEPTION — Units Generation
**Date**: 2026-11-22
**Basis**: `stories.md` (23 stories as amended 2026-12-16), `unit-of-work.md`

> **Amendment 2026-12-16**: US-SUGGEST-06 and US-SUGGEST-07 (bullet reordering, both Could)
> were cut from the MVP with FR-501 to FR-505. Unit 3 now carries 6 stories, and the project
> total is 24. Units are listed below in the 2026-12-16 build order; the "Unit N" labels are
> unchanged identities. See `requirements.md` §15.
>
> **Second amendment 2026-12-16**: US-SUGGEST-08 (writing style, Should) was cut with FR-601 to
> FR-604. Unit 3 now carries **5** stories and the project total is **23**.

Every story is assigned to exactly one unit. Priority and persona columns are carried from
`stories.md` for cross-check convenience — `stories.md` remains the source of truth for
acceptance criteria.

---

## Unit 1: Foundation (Linghui Zhou) — 4 stories

*Build position 1 of 6.*

| Story | Priority | Persona | Covers |
|---|---|---|---|
| US-FOUNDATION-01 | Must | New Graduate | FR-901, FR-902 |
| US-FOUNDATION-02 | Must | New Graduate | FR-903, FR-904 |
| US-FOUNDATION-03 | Must | Student Seeking an Internship | NFR-104, NFR-101, NFR-105 |
| US-FOUNDATION-04 | Must | Student Seeking an Internship | NFR-303, NFR-301 |

## Unit 2: JD & Matching (Xinyi Wang) — 5 stories

*Build position 3 of 6.*

| Story | Priority | Persona | Covers |
|---|---|---|---|
| US-MATCH-01 | Must | New Graduate | FR-201, FR-210, FR-113 |
| US-MATCH-02 | Must | New Graduate | FR-211, FR-212 |
| US-MATCH-03 | Must | Student Seeking an Internship | FR-220–224 (FR-222/223 per 2026-11-22 change) |
| US-MATCH-04 | Must | Student Seeking an Internship | FR-301, FR-310, FR-311, FR-312 |
| US-MATCH-05 | Must | Student Seeking an Internship | FR-320, FR-321 |

## Unit 3: Suggestions & Verification (Xinyi Wang) — 5 stories

*Build position 4 of 6. US-SUGGEST-06 and US-SUGGEST-07 cut 2026-12-16; US-SUGGEST-08 cut later the same day.*

| Story | Priority | Persona | Covers |
|---|---|---|---|
| US-SUGGEST-01 | Must | International Student | FR-401, FR-410, FR-411, FR-413, PR-2.1–2.3, NFR-505 |
| US-SUGGEST-02 | Must | International Student | FR-420–424, NFR-504 |
| US-SUGGEST-03 | Must | International Student | FR-430, FR-431 |
| US-SUGGEST-04 | Must | New Graduate | FR-440, FR-441, FR-412, FR-444 |
| US-SUGGEST-05 | **Should** | Student Seeking an Internship | FR-330–334, FR-432 |

## Unit 4: Cover Letter (Linghui Zhou) — 3 stories

*Build position 5 of 6.*

| Story | Priority | Persona | Covers |
|---|---|---|---|
| US-COVER-01 | Must | New Graduate | FR-701, FR-702, PR-2.1–2.3, NFR-505 |
| US-COVER-02 | Must | New Graduate | FR-703, FR-704 |
| US-COVER-03 | Must | International Student | FR-705, FR-706 |

## Unit 5: Resume Pipeline (Linghui Zhou) — 2 stories

*Build position 2 of 6.*

| Story | Priority | Persona | Covers |
|---|---|---|---|
| US-RESUME-01 | Must | Student Seeking an Internship | FR-110–114 |
| US-RESUME-02 | Must | International Student | FR-120, FR-130, FR-131 |

## Unit 6: Export (Yunzhu Qiu) — 4 stories

*Build position 6 of 6.*

| Story | Priority | Persona | Covers |
|---|---|---|---|
| US-EXPORT-01 | Must | New Graduate | FR-801, FR-802 |
| US-EXPORT-02 | Must | Student Seeking an Internship | FR-803, FR-806, FR-807 |
| US-EXPORT-03 | Must | International Student | FR-805, FR-804 |
| US-EXPORT-04 | Must | New Graduate | FR-808, FR-412 |

---

## Completeness Check

Re-checked 2026-12-16 after both cuts. Rows in build order.

| Build # | Unit | Stories assigned | Stories in `stories.md` for this group | Match |
|---|---|---|---|---|
| 1 | Foundation | 4 | 4 | ✓ |
| 2 | Resume Pipeline | 2 | 2 | ✓ |
| 3 | JD & Matching | 5 | 5 | ✓ |
| 4 | Suggestions & Verification | 5 | 5 | ✓ |
| 5 | Cover Letter | 3 | 3 | ✓ |
| 6 | Export | 4 | 4 | ✓ |
| | **Total** | **23** | **23** | ✓ |

All 23 remaining stories from `stories.md` are assigned to exactly one unit; none are missing,
and none are duplicated across units. The 3 cut stories (US-SUGGEST-06, US-SUGGEST-07, US-SUGGEST-08) were
all in Unit 3 and are assigned nowhere — intentionally, as they are out of MVP scope.
