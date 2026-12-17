# Execution Plan: Storywell

**Stage**: INCEPTION — Workflow Planning
**Date**: 2026-11-22
**Basis**: `requirements.md` (approved, incl. the FR-222/FR-223 change of 2026-11-22),
`stories.md` (26 stories, approved), `personas.md` (3 personas, approved)

---

## Detailed Analysis Summary

### Transformation Scope
Not applicable — **greenfield** project (per Workspace Detection; no existing codebase).

### Change Impact Assessment
- **User-facing changes**: Yes — the entire product is new and user-facing; all 26 stories in
  `stories.md` describe direct user interaction across the 8-step wizard.
- **Structural changes**: Yes — new system architecture being established from scratch:
  FastAPI backend, React frontend, an LLM boundary module, and a deterministic verification
  layer (`requirements.md` NFR-301, NFR-603).
- **Data model changes**: Yes — the core Pydantic models from `technical-environment.md` §5,
  as refined by `requirements.md` §7 (the `RequirementMatch.evidence_ids` invariants,
  including the `found`-requires-evidence rule added 2026-11-22, and the new
  `ReorderSuggestion` type — the latter withdrawn by the 2026-12-16 scope cut).
- **API changes**: Yes — new endpoints across every unit of work (session creation, resume
  upload/parsing, JD/matching, follow-up questions and confirmed facts, suggestions and
  verification, cover letter, export; reordering cut 2026-12-16).
- **NFR impact**: Yes — extensive NFRs across privacy, security, reliability/LLM handling,
  performance/cost, testability, maintainability, and prohibited technologies
  (`requirements.md` §6).

### Component Relationships
Not a brownfield component graph, but `requirements.md` §11 already defines the unit
relationships that Units Generation will formalize:
- **Foundation unit** (built first): Pydantic data models, in-memory session store, LLM client
  wrapper, API contract, wizard shell. Owned by Linghui Zhou, who also owns final integration.
- **Five vertical feature slices** (built in parallel once the foundation unit lands): Resume
  Pipeline, JD & Matching, Suggestions & Verification, Cover Letter, Export. Slice ownership
  beyond the foundation unit is deferred to Units Generation (`requirements.md` A-5).
- **One flagged cross-slice dependency**: the `POST /api/sessions/{sid}/facts` endpoint
  (FR-330) is owned by the JD/Matching slice but is invoked from the Suggestions &
  Verification screen (`requirements.md` §11 note; `stories.md` US-SUGGEST-05). Units
  Generation must assign this an explicit owner in the dependency map.

### Risk Assessment
- **Risk Level**: **Medium**. Not Low — the truthfulness rule (PR-1) is a correctness-critical
  constraint cutting across nearly every feature, three developers are coordinating on
  vertical slices built in parallel, and there is one explicit cross-slice dependency
  (FR-330) that needs careful sequencing. Not High/Critical — the system is local-only, has no
  production deployment, no persistent data store, and (being greenfield) carries no
  regression risk against an existing system.
- **Rollback Complexity**: Easy — greenfield, no production system to roll back; version
  control alone is the safety net.
- **Testing Complexity**: Moderate — `FakeLLMClient`-based unit/API tests, an 80% coverage
  floor on `app/services` and `app/verification`, Hypothesis property-based tests (Partial
  mode: PBT-02/03/07/08/09), and a manual truthfulness evaluation set (NFR-505) all add real
  but well-scoped testing surface.

---

## Workflow Visualization

### Mermaid Diagram

```mermaid
flowchart TD
    Start(["User Request"])

    subgraph INCEPTION["INCEPTION PHASE"]
        WD["Workspace Detection<br/><b>COMPLETED</b>"]
        RA["Requirements Analysis<br/><b>COMPLETED</b>"]
        US["User Stories<br/><b>COMPLETED</b>"]
        WP["Workflow Planning<br/><b>IN PROGRESS</b>"]
        AD["Application Design<br/><b>EXECUTE</b>"]
        UG["Units Generation<br/><b>EXECUTE</b>"]
    end

    subgraph UNIT1["CONSTRUCTION PHASE - Unit 1 Foundation"]
        FD1["Functional Design<br/><b>EXECUTE</b>"]
        NFRA["NFR Requirements<br/><b>EXECUTE ONCE</b>"]
        NFRD["NFR Design<br/><b>EXECUTE ONCE</b>"]
        ID["Infrastructure Design<br/><b>SKIP</b>"]
        CG1["Code Generation<br/><b>EXECUTE</b>"]
    end

    subgraph UNITS26["CONSTRUCTION PHASE - Units 2 to 6, per unit"]
        FD2["Functional Design<br/><b>EXECUTE</b>"]
        CG2["Code Generation<br/><b>EXECUTE</b>"]
    end

    BT["Build and Test<br/><b>EXECUTE</b><br/>after all units"]

    subgraph OPERATIONS["OPERATIONS PHASE"]
        OPS["Operations<br/><b>PLACEHOLDER</b>"]
    end

    Start --> WD
    WD --> RA
    RA --> US
    US --> WP
    WP --> AD
    AD --> UG
    UG --> FD1
    FD1 --> NFRA
    NFRA --> NFRD
    NFRD --> ID
    ID --> CG1
    CG1 --> FD2
    FD2 --> CG2
    CG2 --> BT
    NFRD -.->|"NFR docs reused"| CG2
    BT --> End(["Complete"])
    BT --> OPS

    style WD fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style RA fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style US fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style WP fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style AD fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style UG fill:#4CAF50,stroke:#1B5E20,stroke-width:3px,color:#fff
    style FD1 fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style NFRA fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style NFRD fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style ID fill:#BDBDBD,stroke:#424242,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style CG1 fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style FD2 fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style CG2 fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style BT fill:#FFA726,stroke:#E65100,stroke-width:3px,stroke-dasharray: 5 5,color:#000
    style OPS fill:#FFF59D,stroke:#F57F17,stroke-width:2px,stroke-dasharray: 5 5,color:#000
    style Start fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000
    style End fill:#CE93D8,stroke:#6A1B9A,stroke-width:3px,color:#000

    linkStyle default stroke:#333,stroke-width:2px
```

### Text Alternative

```
INCEPTION PHASE
- Workspace Detection — COMPLETED
- Requirements Analysis — COMPLETED
- User Stories — COMPLETED
- Workflow Planning — COMPLETED (this document)
- Application Design — COMPLETED
- Units Generation — COMPLETED

CONSTRUCTION PHASE — Unit 1 (Foundation) only
- Functional Design — EXECUTE
- NFR Requirements — EXECUTE ONCE (covers all six units)
- NFR Design — EXECUTE ONCE (covers all six units)
- Infrastructure Design — SKIP
- Code Generation — EXECUTE

CONSTRUCTION PHASE — Units 2 to 6 (repeats per unit)
- Functional Design — EXECUTE
- NFR Requirements — SKIP (reuses Unit 1's nfr-requirements/ artifacts)
- NFR Design — SKIP (reuses Unit 1's nfr-design/ artifacts)
- Infrastructure Design — SKIP
- Code Generation — EXECUTE

CONSTRUCTION PHASE — after all six units complete
- Build and Test — EXECUTE (always)

OPERATIONS PHASE
- Operations — PLACEHOLDER (future expansion)
```

---

## Milestone Boundary

**STATUS: SATISFIED AND RELEASED 2026-12-16.** Units Generation was approved 2026-11-22, the
session stopped there as required, and the user deliberately started the CONSTRUCTION phase in
a new session on 2026-12-16 for the final project. The constraint below is retained as the
historical record of the mid-semester milestone.

**This workflow run stops after Units Generation is approved.** Per the course schedule:

- The **mid-semester milestone** covers the INCEPTION phase only, through Units Generation.
  Once Units Generation is generated and the user explicitly approves it, this workflow
  **does not automatically continue** into the CONSTRUCTION phase (Functional Design, NFR
  Requirements, NFR Design, Code Generation, Build and Test).
- **Construction and the final project deliverable happen later**, in a separate work
  session, started deliberately by the user — not chained automatically off of Units
  Generation's approval.
- The "Phases to Execute" list below still documents the full plan (including Construction)
  for completeness and for the final project to resume from, but the stages under
  CONSTRUCTION PHASE are **not entered in this session**.

---

## Phases to Execute

### 🔵 INCEPTION PHASE
- [x] Workspace Detection (COMPLETED)
- [ ] Reverse Engineering (SKIPPED — greenfield, no existing codebase) *(left unticked 2026-12-17: skipped, not done)*
- [x] Requirements Analysis (COMPLETED)
- [x] User Stories (COMPLETED)
- [x] Workflow Planning (IN PROGRESS — this document)
- [x] Application Design — **EXECUTE** *(ticked 2026-12-17: approved 2026-11-22T01:20:00Z, audit.md "Application Design — Approved")*
  - **Rationale**: `requirements.md` §13 explicitly defers "component boundaries, service
    signatures, endpoint refinement" to this stage. Six new units of work (foundation + 5
    slices) all need their component methods, business rules, and inter-component
    dependencies defined before Units Generation can assign responsibilities concretely.
- [x] Units Generation — **EXECUTE** *(ticked 2026-12-17: approved 2026-11-22T01:50:00Z, audit.md "Units Generation — Approved")*
  - **Rationale**: `requirements.md` §11 already calls for a structured breakdown (shared
    foundation unit + five vertical feature slices) and explicitly defers "unit decomposition
    and dependency map" to this stage, including the one flagged cross-slice dependency
    (FR-330).

### 🟢 CONSTRUCTION PHASE

**AMENDED 2026-12-16** — see "Revision History" below. The NFR stages no longer repeat per
unit: they execute **once, inside Unit 1 (Foundation)**, and Units 2 to 6 reuse those
artifacts. Functional Design and Code Generation still execute per unit, unchanged.

#### Stages that execute ONCE, inside Unit 1 (Foundation)

- [x] NFR Requirements — **EXECUTE ONCE (Unit 1)** *(ticked 2026-12-17: approved 2026-12-16T17:39:37Z, audit.md "CONSTRUCTION — NFR Requirements APPROVAL")*
  - **Rationale**: The technology stack is already fixed by `technical-environment.md`, so the
    tech-stack-selection half of this stage has no per-unit decision left to make. The NFR
    surface is almost entirely Foundation-owned: `requirements.md` NFR-101 to NFR-105 live in
    `app/store.py`; NFR-201, 202, 205, 209, 210, 304, 305 in `app/main.py`; NFR-203 in the
    session dependency; NFR-206, NFR-301 to NFR-303, NFR-306, NFR-501 in `app/llm/client.py`;
    NFR-207 in `app/verification/` — all Unit 1 per `unit-of-work.md`. NFR-402 to NFR-403,
    NFR-502 to NFR-508, NFR-601 to NFR-605 and NFR-701 are project-wide. Units 2 to 6 are thin
    `services/*.py` plus `api/*.py` layers that **consume** this machinery rather than
    implement their own.
  - **Scope requirement**: because this is the only pass, Unit 1's NFR Requirements MUST carry
    the per-unit content that a per-unit pass would have produced — see "Cross-Unit NFR
    Constraints" below.
- [x] NFR Design — **EXECUTE ONCE (Unit 1)** *(ticked 2026-12-17: approved 2026-12-16, audit.md "CONSTRUCTION — NFR Design APPROVED with corrections" and "NFR Design APPROVED; Code Generation COMPLETE")*
  - **Rationale**: Follows directly from NFR Requirements. The Security Baseline and
    Property-Based Testing extension patterns (both enabled, per `aidlc-state.md`) are
    incorporated once, as a **binding contract** that every later unit inherits.
- [ ] Infrastructure Design — **SKIP** *(left unticked 2026-12-17: skipped by plan; no cloud or infrastructure)*
  - **Rationale**: No cloud resources, deployment architecture, or infrastructure services to
    map — the system binds to `127.0.0.1` only, has no persistent store, and explicitly
    excludes cloud deployment (`requirements.md` NFR-701, out of MVP scope). The local run
    commands are already specified in `technical-environment.md`'s directory layout.

#### Stages that execute PER UNIT (all six units)

- [x] Functional Design — **EXECUTE (per unit)** *(ticked 2026-12-17: approved for all six units; see the per-unit entries in aidlc-state.md and audit.md)*
  - **Rationale**: Unchanged. Every unit involves new data models or non-trivial business
    logic — the truthfulness verification rules (`verify_suggestion`, flag types), the JD
    matching and evidence-status logic (including the 2026-11-22 `found`-requires-evidence
    invariant) and the follow-up-question rounds all need detailed design before code
    generation. *(The reorder permutation check was also listed here; cut 2026-12-16.)* `requirements.md` §13 also defers prompt text,
    per-prompt schemas, and the PBT-01 "Testable Properties" sections to this stage, per unit.
- [x] Code Generation — **EXECUTE (ALWAYS, per unit)** *(ticked 2026-12-17: approved for all six units; last, Unit 6 on 2026-12-17T01:12:58Z)*
  - **Rationale**: Unchanged. Implementation planning and code generation needed for every
    unit. For Units 2 to 6, Step 1 ("Analyze Unit Context") reads Unit 1's
    `nfr-requirements/` and `nfr-design/` artifacts in place of its own. `code-generation.md`
    Prerequisites already permit this: *"NFR Implementation (if executed) must be complete for
    the unit."*

#### Stage that executes ONCE, after all six units

- [x] Build and Test — **EXECUTE (ALWAYS)** *(ticked 2026-12-17: approved 2026-12-17T03:01:56Z, audit.md "Build and Test — Approval")*
  - **Rationale**: Build, unit/integration/performance test instructions needed across all
    units once Code Generation completes for each.

---

## Cross-Unit NFR Constraints (required by the 2026-12-16 amendment)

Because NFR Requirements and NFR Design run only once, the following per-unit content — which
a per-unit NFR pass would have produced for Units 2 to 6 — MUST be captured in Unit 1's NFR
artifacts. These are binding on every later unit and are verified at each unit's Functional
Design and Code Generation gates.

1. **NFR-306 per-call effort levels.** Unit 1's `nfr-requirements.md` must contain a table
   assigning the effort level for every LLM call across all six units: `medium` for extraction
   and matching (Unit 2 matching, Unit 5 resume parsing), `high` for rewriting and cover
   letters (Unit 3 suggestions, Unit 4 cover letter).
2. **SECURITY-05 input validation as a binding contract.** Unit 1's `nfr-design-patterns.md`
   must state the input-validation pattern (Pydantic schema on every endpoint, explicit
   max-length bounds on every string field, request body size limit at the framework level) as
   a contract that Units 2 to 6 inherit — not merely as a description of Unit 1's own
   endpoints.
3. **NFR-102 export privacy surface.** Unit 1's NFR artifacts must record that Unit 6's
   `services/export.py` may not write resume content to disk or temp files — generated DOCX and
   PDF bytes must be streamed in-memory. This is Unit 6's one genuinely unit-specific NFR
   consideration.

---

## Extension Enforcement Map After the 2026-12-16 Amendment

Both enabled extensions remain fully enforced. `security-baseline.md` and
`property-based-testing.md` attach their rules to stages that still run per unit, so dropping
the NFR stages for Units 2 to 6 reduces each of those units from four enforcement gates to two
(Functional Design and Code Generation) — not to zero. Blocking-finding behaviour is unchanged
at every remaining gate.

### Security Baseline (scoped per `requirements.md` §8.1)

`security-baseline.md` "Enforcement Integration" declares these rules cross-cutting across
**every** AI-DLC stage, so they are evaluated at Functional Design and Code Generation too.

| Rule | Scoped status | Where enforced for Units 2 to 6 after the amendment |
|---|---|---|
| SECURITY-03 Application logging | Enforced | Code Generation, per unit — each unit's log statements carry IDs, counts, timings only, never content (NFR-103) |
| SECURITY-04 HTTP security headers | Enforced | Unit 1 only — middleware in `app/main.py`. No per-unit surface |
| SECURITY-05 Input validation | Enforced | Functional Design and Code Generation, per unit — request models, Pydantic schemas, max-length bounds. Pattern pinned by Cross-Unit Constraint 2 |
| SECURITY-08 Access control | Partially enforced | CORS: Unit 1 only. 404-on-unknown-session (NFR-203): Unit 1 defines the dependency, per-unit Code Generation verifies each unit's endpoints use it |
| SECURITY-09 Hardening | Enforced | Global error shape: Unit 1. Per-unit Code Generation: no unit leaks stack traces or internal paths (NFR-209) |
| SECURITY-10 Supply chain | Partially enforced | Project level — `uv.lock`, `package-lock.json` (NFR-604). Re-checked at Build and Test |
| SECURITY-11 Secure design | Partially enforced | `app/verification/` isolation: Unit 1 (NFR-603). Per-unit Functional Design: each unit must call verification, never reimplement checks |
| SECURITY-12 Credentials | Partially enforced | Code Generation, every unit — no hardcoded credentials (NFR-205) |
| SECURITY-13 Integrity | Partially enforced | Code Generation, every unit — no `eval`/`exec`/`pickle` (NFR-208) |
| SECURITY-15 Exception handling | Enforced | Global handler: Unit 1 (NFR-305). Per-unit Code Generation: every external call in that unit's services has explicit error handling and fails closed (NFR-304) |

SECURITY-01, 02, 06, 07 and 14 remain **N/A** per `requirements.md` §8.1 — unaffected by this
amendment.

### Property-Based Testing (Partial mode: PBT-02, 03, 07, 08, 09)

Per `property-based-testing.md` "Enforcement Integration":

| Enforced rule | Attached stage | Status after the amendment |
|---|---|---|
| PBT-02 Round-trip | Code Generation | Unaffected — gated per unit |
| PBT-03 Invariants | Code Generation | Unaffected — gated per unit, including Unit 2's FR-222/223 evidence invariants and Unit 3's FR-504 permutation check |
| PBT-07 Generator quality | Code Generation | Unaffected — gated per unit |
| PBT-08 Shrinking and reproducibility | Code Generation, Build and Test | Unaffected — gated per unit and at Build and Test (CI sub-requirement already waived per C1 = A) |
| PBT-09 Framework selection | **NFR Requirements** | The only enforced PBT rule attached to a once-only stage. Hypothesis with pytest is a project-level decision already recorded in `requirements.md` §8.2 and `aidlc-state.md`; one check in Unit 1 is correct, not a reduction |

PBT-01 (property identification at Functional Design) is **advisory** in Partial mode per
`requirements.md` §8.2, and Functional Design still runs per unit regardless.

### 🟡 OPERATIONS PHASE
- [ ] Operations — **PLACEHOLDER** *(left unticked 2026-12-17: not started and not required for this project, team decision 2026-12-17T03:01:56Z)*
  - **Rationale**: Future deployment and monitoring workflows; not applicable to this
    local-only MVP.

---

## Unit Build Sequence (from `requirements.md` §11)

1. **Foundation unit** (must complete first) — Pydantic data models, in-memory session store,
   LLM client wrapper, API contract, wizard shell. Owner: Linghui Zhou.
2. **Five vertical feature slices** (parallel, after the foundation unit): Resume Pipeline,
   JD & Matching, Suggestions & Verification, Cover Letter, Export. Per-slice ownership
   (beyond the foundation unit) is assigned during Units Generation.
3. **Final integration** (after all slices complete) — owned by Linghui Zhou.

The explicit cross-slice dependency (FR-330, the confirmed-fact-from-suggestions-screen
endpoint) must be resolved to a single named owner during Units Generation before that slice's
Functional Design begins.

**Sizing constraint for Units Generation**: the five feature slices must be sized so that
three developers, each owning one slice end to end, can build theirs in **about three
weeks** (the gap between the Construction start and the final project deadline below). Units
Generation should take this into account when deciding whether any slice needs further
splitting or rebalancing.

---

## Course Deadlines

| Milestone | Scope | Due |
|---|---|---|
| **Mid-semester milestone** | INCEPTION phase, through Units Generation (this workflow run) | **November 24, 2026** |
| **Final project** | CONSTRUCTION phase (per-unit Functional Design → Code Generation) and Build and Test | **December 16, 2026** |

- **Stages executed in the mid-semester run**: 2 (Application Design, Units Generation).
- **Stages to execute in the final-project run (as amended 2026-12-16)**: 15 —
  Unit 1 Foundation (Functional Design, NFR Requirements, NFR Design, Code Generation = 4),
  Units 2 to 6 (Functional Design + Code Generation = 2 each = 10), plus one shared Build and
  Test pass. The pre-amendment count was 25 (Functional Design / NFR Requirements / NFR Design
  / Code Generation × 6 units, plus Build and Test); the amendment removes 10 stages.
- **Available build time after Inception**: the original plan assumed about three weeks between
  Construction starting and the December 16, 2026 deadline — the basis for the slice-sizing
  constraint above. **This assumption did not hold**: Construction actually started on
  2026-12-16, the deadline date itself, which is the schedule pressure that motivated the
  2026-12-16 amendment (see Revision History).

## Success Criteria

- **Primary Goal**: Construction proceeds unit by unit, **one at a time by a single driver**
  in the 2026-12-16 build order (Foundation → Resume Pipeline → JD & Matching → Suggestions &
  Verification → Cover Letter → Export), producing working code that satisfies all **68 active
  functional requirements and 24 user stories** without violating the truthfulness rule (PR-1).
  *(Pre-2026-12-16: 73 requirements and 26 stories, built by three developers in parallel.)*
- **Key Deliverables**: Application design doc (component boundaries + service signatures);
  unit decomposition and dependency map; per-unit functional designs; **one shared set of NFR
  requirements and NFR design artifacts, produced in Unit 1 and reused by Units 2 to 6** (as
  amended 2026-12-16); generated backend and frontend code; passing build/test instructions
  (unit, integration, and the manual truthfulness eval set).
- **Quality Gates**: `ruff`/`mypy`/`eslint`/`tsc --noEmit` clean; ≥ 80% line coverage on
  `app/services` and `app/verification`; every truthfulness rule has at least one test proving
  a violation is caught (NFR-504); the enforced PBT properties (PBT-02/03/07/08/09) pass,
  including the two invariants added during requirements/story review (`not_found` ⟺ empty
  `evidence_ids`, `found` ⟺ non-empty `evidence_ids`). *(The reorder exact-permutation check was
  removed from this list by the 2026-12-16 scope cut.)*

---

## Revision History

### 2026-12-16 — Scope cut and sequential construction (team-approved)

**Change type**: `workflow-changes.md` §8 (removing scope from a unit) plus a construction-mode
change. Taken after the NFR consolidation below, on the same day.

**Change 1 — Bullet reordering cut.** US-SUGGEST-06, US-SUGGEST-07 and FR-501 to FR-505 are out
of the MVP, with `ReorderSuggestion`, `verify_reorder()`, `services/reordering.py`,
`api/reordering.py`, the `ReorderReview` screen and their tests. `app/verification/` ships 2
modules instead of 3. Active totals: **68 functional requirements** (from 73) and **24 stories**
(from 26). Both cut stories were **Could** priority — the lowest MoSCoW tier — so no Must or
Should story was affected.

**Change 2 — Sequential, single-driver construction.** Build order fixed as **Foundation →
Resume Pipeline → JD & Matching → Suggestions & Verification → Cover Letter → Export**, one unit
at a time by one driver, replacing the three-developer parallel model. Unit **numbers** are
unchanged (Resume Pipeline remains Unit 5) so existing cross-references stay valid; build
**order** and unit **number** are now separate things.

**Team's stated reason**: "Cut bullet reordering … as agreed in `unit-of-work-plan.md`" and
"Units are built one at a time with one driver, not in parallel", both so all six units can be
finished on 2026-12-16.

**Impact notes**:
- *The cut was pre-agreed.* `unit-of-work-plan.md` Question 1 and Unit 3's tiered definition of
  done both named US-SUGGEST-06/07 as the first thing to cut if the window proved tight. This
  change executes that mitigation rather than inventing a new one.
- *No effect on the truthfulness guarantee (PR-1).* Reordering was deliberately kept outside
  `verify_suggestion` (`requirements.md` §7.2) because it changes no text, so removing it takes
  nothing from the rewrite-verification path.
- *The new build order is a dependency improvement.* Resume Pipeline now precedes JD & Matching,
  which consumes the `ResumeItem` list it produces; Export stays last.
- *Architecture held up.* `services/suggestions.py` and `services/reordering.py` were split in
  Application Design (Q1) precisely so Reordering could be cut without touching Suggestions —
  and the cut touched no suggestions code.
- *Residual risk accepted*: after the cut there is no way, suggested or manual, to reorder
  bullets within an entry (FR-130 covers edit/merge/split/delete only).

**Artifacts affected**: `vision.md`, `requirements.md`, `stories.md`, `personas.md`,
`components.md`, `component-methods.md`, `component-dependency.md`, `services.md`,
`application-design.md`, `unit-of-work.md`, `unit-of-work-dependency.md`,
`unit-of-work-story-map.md`, this file, `aidlc-state.md`,
`construction/plans/foundation-functional-design-plan.md`, `audit.md`.

---

### 2026-12-16 — NFR stages consolidated into Unit 1 (team-approved)

**Change type**: `workflow-changes.md` §2 — Skipping a Planned Stage, scoped to Units 2 to 6.

**Change**: NFR Requirements and NFR Design no longer execute once per unit. They execute
**once, inside Unit 1 (Foundation)**, and Units 2 to 6 reuse Unit 1's `nfr-requirements/` and
`nfr-design/` artifacts. Functional Design and Code Generation continue to execute per unit for
all six units. Infrastructure Design remains SKIP. Build and Test remains a single pass after
all units.

**Team's stated reason**: the technology stack is already fixed in `technical-environment.md`,
so the tech-stack-selection half of NFR Requirements has no per-unit decision left to make; and
all six units must be completed on 2026-12-16.

**Impact assessed before approval**:
- *Mechanically safe*. `code-generation.md` Prerequisites already read "NFR Implementation
  **(if executed)** must be complete for the unit", and its Step 1 references unit design
  artifacts generically rather than path-referencing `{unit-name}/nfr-design/`.
- *No orphaned requirements*. `requirements.md` §13 "Deferred to Later Stages" defers items to
  Application Design, Units Generation, Functional Design (per unit) and Code Generation —
  **nothing** is deferred to NFR Requirements or NFR Design.
- *Content genuinely reusable*. Per `unit-of-work.md`, Unit 1 owns the files implementing
  nearly every NFR (`store.py`, `main.py`, `llm/client.py`, `verification/`); Units 2 to 6 are
  thin `services/` + `api/` layers consuming that machinery.
- *Extensions remain enforced*. Both enabled extensions attach their rules to stages that still
  run per unit — see "Extension Enforcement Map" above. Units 2 to 6 go from four enforcement
  gates to two, not to zero.
- *Three gaps identified and mitigated* by the mandatory "Cross-Unit NFR Constraints" section
  above (NFR-306 effort levels, SECURITY-05 as a binding contract, NFR-102 export privacy).
- *Residual accepted risk*: Units 2 to 6 lose their own NFR review gates, so three developers
  working in parallel share one NFR contract reviewed once. Accepted by the team given the
  schedule.

**Impact on `requirements.md` and `stories.md`**: none. §13 defers nothing to the NFR stages;
§8.1 and §8.2 record per-rule scope without naming stages; no story's acceptance criteria
depend on an NFR-stage artifact. Assessed per the Construction standing rules recorded in
`aidlc-state.md`.

**Artifacts affected**: this file, `aidlc-docs/aidlc-state.md`, `aidlc-docs/audit.md`.
