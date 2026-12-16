# Unit of Work Dependencies: Storywell

**Stage**: INCEPTION — Units Generation
**Date**: 2026-11-22
**Basis**: `application-design/component-dependency.md` (component-level matrix), aggregated
to the 6 units of work.

---

## Dependency Matrix

| Unit | Owner | Depends on | Depended on by |
|---|---|---|---|
| 1. Foundation | Linghui Zhou | — (built first) | All 5 feature units |
| 2. JD & Matching | Xinyi Wang | Foundation only | Unit 3 (shares the `facts` endpoint, FR-330, via Foundation's `services/shared.py` — not a direct Unit 2→3 code dependency) |
| 3. Suggestions & Verification | Xinyi Wang | Foundation only | — |
| 4. Cover Letter | Linghui Zhou | Foundation only | — |
| 5. Resume Pipeline | Linghui Zhou | Foundation only | — |
| 6. Export | Yunzhu Qiu | Foundation only | — |

**No feature unit depends on another feature unit's code.** Every "Depends on" cell names only
Foundation, confirming the coupling rule from Application Design (Q3) holds at the unit level,
not just the component level. The one apparent cross-unit relationship — Units 2 and 3 both
using the `POST /api/sessions/{sid}/facts` endpoint — is resolved through Foundation's
`services/shared.py::create_confirmed_fact()`, not through one unit calling the other.

---

## Build Sequencing (**amended 2026-12-16** — sequential, single driver)

Units are built **one at a time by one driver**, in this fixed order:

| # | Unit | Owner (accountable for content and review) |
|---|---|---|
| 1 | **Unit 1 — Foundation** | Linghui Zhou |
| 2 | **Unit 5 — Resume Pipeline** | Linghui Zhou |
| 3 | **Unit 2 — JD & Matching** | Xinyi Wang |
| 4 | **Unit 3 — Suggestions & Verification** | Xinyi Wang |
| 5 | **Unit 4 — Cover Letter** | Linghui Zhou |
| 6 | **Unit 6 — Export** | Yunzhu Qiu |

Then **final integration** (Linghui Zhou).

**Unit numbers are identities, not positions.** They are deliberately left unchanged so the
cross-references already embedded across the design documents (for example Unit 2's
`api/facts.py` note naming Unit 3) stay valid. Read the `#` column for build order and the
"Unit N" label for identity.

**The new order is a strict improvement on dependency grounds**, even though the matrix above
shows no feature-unit-to-feature-unit code edges:

- **Resume Pipeline now precedes JD & Matching.** `services/matching.py::match_requirements()`
  takes `items: list[ResumeItem]` — the list Resume Pipeline produces. Building the producer
  before the consumer means matching can be exercised against really-parsed items rather than
  only fixtures.
- **Suggestions & Verification follows JD & Matching**, whose `RequirementMatch` records it
  consumes.
- **Export remains last**, after every unit whose output `assemble_export_content()` gathers.
- **Cover Letter precedes Export**, since Export can include the cover letter draft (FR-802).

*Superseded*: the original sequencing had Foundation's frozen interfaces committed first, Units
2–6 then building **in parallel** against them with `FakeLLMClient`, Foundation's real
implementation landing concurrently, and each unit rebasing onto it before final integration —
which is what made genuine 3-developer parallelism possible within the ~3-week window. With one
driver and a single day, there is no parallelism to enable and no rebase step: Foundation is
finished before any feature unit begins.

---

## Dependency Diagram

### Mermaid Diagram

**Note (2026-12-16)**: the arrows now show **build order** under sequential construction, not
code dependencies. Code-wise every feature unit still depends on Unit 1 only — see the
Dependency Matrix above, which is unchanged.

```mermaid
flowchart TD
    Foundation["Unit 1 Foundation - Linghui Zhou - built first"]
    Matching["Unit 2 JD and Matching - Xinyi Wang"]
    Suggest["Unit 3 Suggestions and Verification - Xinyi Wang"]
    Cover["Unit 4 Cover Letter - Linghui Zhou"]
    Resume["Unit 5 Resume Pipeline - Linghui Zhou"]
    Export["Unit 6 Export - Yunzhu Qiu"]
    Integration["Final Integration - Linghui Zhou"]

    Foundation --> Resume
    Resume --> Matching
    Matching --> Suggest
    Suggest --> Cover
    Cover --> Export
    Export --> Integration

    style Foundation fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style Matching fill:#FFA726,stroke:#E65100,stroke-width:2px,color:#000
    style Suggest fill:#FFA726,stroke:#E65100,stroke-width:2px,color:#000
    style Cover fill:#FFA726,stroke:#E65100,stroke-width:2px,color:#000
    style Resume fill:#FFA726,stroke:#E65100,stroke-width:2px,color:#000
    style Export fill:#FFA726,stroke:#E65100,stroke-width:2px,color:#000
    style Integration fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000
```

### Text Alternative

```
Build order (amended 2026-12-16): one unit at a time, one driver.

  1. Unit 1 (Foundation, Linghui Zhou)        - built first and completely
  2. Unit 5 (Resume Pipeline, Linghui Zhou)   - depends only on Unit 1
  3. Unit 2 (JD & Matching, Xinyi Wang)       - depends only on Unit 1
  4. Unit 3 (Suggestions & Verification, Xinyi Wang) - depends only on Unit 1
  5. Unit 4 (Cover Letter, Linghui Zhou)      - depends only on Unit 1
  6. Unit 6 (Export, Yunzhu Qiu)              - depends only on Unit 1
  then Final Integration (Linghui Zhou).

Every feature unit still depends on Unit 1 ONLY. The arrows above show build ORDER, not code
dependencies - no feature unit imports another feature unit's code.
```

---

## Validation

- Every unit's dependency is satisfied by the build sequencing above — more strongly than
  before, since under sequential construction Foundation is **complete**, not merely
  interface-frozen, before any feature unit starts.
- No circular dependencies.
- The FR-330 cross-slice dependency has a named, non-circular resolution (shared Foundation
  function, not a Unit 2 ↔ Unit 3 edge).
- **Re-validated 2026-12-16** after the bullet-reordering cut: the cut removed
  `services/reordering.py`, `api/reordering.py` and `verification/reordering.py`, all of which
  were leaf nodes within Unit 3 and Unit 1. No unit-level dependency edge changed, and no unit
  lost a dependency it still needs.
