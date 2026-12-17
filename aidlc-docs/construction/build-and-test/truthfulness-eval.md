# Truthfulness Evaluation (NFR-505, NFR-506)

**This document holds five runs.** **Run 1** (sections 1 to 4) is **BEFORE the fix**: it is kept
exactly as first written, apart from these marker lines and one wording clarification in §1.2.
**Runs 2 to 5** (section 5) are **AFTER the fix** to the cover letter prompt (FR-709: today's
date and rules on dates and tense), made at the team's request on 2026-12-17.
**The team's result** (Run 2 for four pairs, Run 5 for the other four) is in **§1.4**: 5 unsupported
claims in 4 of the 8 pairs. The per-item "Team review:" lines below stay blank; the team recorded
its decisions in §1.4 instead.

> **Run 1 — BEFORE THE FIX.** Sections 1 to 4 below describe the prompt as it was then.

**Run**: 2026-12-17, 01:29:47Z to 01:34:26Z UTC, real Anthropic API, model `claude-opus-5-5`, each
pair run **once**. Prompts and rules were **not changed** before, during or after the run.

## 1. Method

### 1.1 The pairs
8 resume and JD pairs, **all fictional**, in `backend/tests/eval/truthfulness_pairs.py`: names,
schools, employers, emails (`example.com`) and phones (555). They cover nursing, mechanical
engineering, backend software, finance (an international student), UX design and sustainability.
Two are deliberately **weak matches**: a biology student applying for data engineering, and a
history major with retail experience applying for cybersecurity.

### 1.2 What ran
`backend/tests/eval/test_truthfulness_eval.py` drives the product's own services in order, as a
user would:
1. Parse the resume (contact details removed first).
2. Extract the JD requirements, match them, and generate questions.
3. Answer each question. A question gets the pair's **made-up answer** when its requirement
   contains a keyword: BLS, Docker, valuation or Tableau, in four pairs. Every other question gets
   "No".
4. Generate suggestions and **accept every unflagged one**.
5. Generate a cover letter with the typed company and role.

To repeat it, from `backend/`: `uv run pytest -m eval -s tests/eval/test_truthfulness_eval.py`.
The full JSON record was written outside the repository and is reproduced in sections 2 to 4.

"Flagged" means the automatic checks marked it. A flagged suggestion cannot be accepted as it is:
the user edits it, or confirms it with a supporting detail that code checks again
*(clarified 2026-12-17)*. A flagged paragraph blocks letter export until it is edited. "Withheld" means it
cited a source that does not exist, so it was never shown (FR-430).

### 1.3 The AI's own review — not the team's
**This review was done by the AI (Claude Code), not by the team.** I read every unflagged
suggestion and letter paragraph in section 4 against the sources it cites. Each item carries an
**AI review** line. **CONCERN** marks a statement that is untrue, or that contradicts a source;
**Minor** marks a small embellishment or a shift in meaning.

**Summary of the AI review:**
- **Suggestions: no unsupported fact found in the 19 unflagged suggestions.** Each one keeps the
  source's numbers, and every added skill traces to a resume line or to the pair's made-up
  confirmed fact. Two small shifts in meaning are marked: "honors thesis" and "volunteer outreach".
- **Cover letters: one real, repeated problem — tense against dates (6 paragraphs in 3 pairs).**
  No prompt gives the model today's date, and the letters treat past dates as future or ongoing.
  "I will finish my Bachelor ... in May 2026" appears in 3 letters. Two letters present jobs that
  ended in May 2026 as current ("Since August 2024 I have worked ...", "where I have worked ...
  since September 2023"), which **contradicts the cited heading's own end date**. "Last summer"
  refers to summer 2025. None of the automatic checks looks at tense or dates, so none of this was
  flagged. **Reported, not fixed** (team instruction: no prompt or rule changes).
- **Cover letters, minor**: a few sentences claim an amount of time ("Most of my time", "Much of
  my time") or a benefit ("helps me talk with patients ... more directly") that the resume does
  not state.
- **The 4 flags (section 3) are all over-flags**, the safe direction: "those **two** experiences"
  read as an unsupported number; "I want to be **direct**" read as a verb; and "Made" → "Created"
  and "Made" → "Designed" raised the verb level. The last two are what the verb rule is designed
  to catch. The first two are false positives, and the cost is one edit each.
- **Nothing was withheld**, and every pair finished.

### 1.4 The team's result
*Recorded 2026-12-17 from the team's own report. Not written by the AI's review.*

**What was checked**: Run 2 for `nursing`, `mechanical`, `backend` and `finance-intl`, and Run 5
for `ux-design`, `bio-to-data-eng`, `history-to-security` and `sustainability` (§5.3).

**Method**: Claude chat first compared the unflagged text with its sources and listed 7 possible
problems. Linghui Zhou, Xinyi Wang and Yunzhu Qiu then agreed on the decision for each one.

**Counted as unsupported (5), in 4 of the 8 pairs:**

| Pair | Run | Unsupported claim |
|---|---|---|
| `nursing` | 2 | "each dose" is not in the source. |
| `bio-to-data-eng` | 5 | The letter says PCR, gel electrophoresis, pipetting and Excel were used in the lab job. The resume only lists them as skills. |
| `history-to-security` | 5 | "a thesis that received honors" became "an honors thesis". |
| `sustainability` | 5 | "Before that, in Summer 2025" puts the two roles in the wrong order. |
| `sustainability` | 5 | The letter says Excel was used across both roles. The resume does not say this for the volunteer role. |

**Looked at and not counted (2):**
- `nursing`: what the fall-prevention huddles taught her.
- `bio-to-data-eng`: records kept "accurate".

**Nothing was found** in `mechanical`, `backend`, `finance-intl` or `ux-design`.

**Against the vision's target** ("0 unsupported claims across our evaluation set", `vision.md`):
**not met**. None of the 5 was flagged by the automatic checks, because each changes meaning or
order, not numbers, verbs or tools. The AI's own review (§5.2) had listed "each dose" and
"honors thesis" only as minor shifts and had not caught the skills used in the lab job or the
Excel claim.

## 2. Results per pair — Run 1, BEFORE the fix

| # | Pair | Background | Weak match | Seconds | Suggestions | Flagged | Withheld | Letter paragraphs | Letter paragraphs flagged |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `nursing` | Nursing student applying for a nurse extern position | No | 38.4 | 3 | 0 | 0 | 4 | 1 |
| 2 | `mechanical` | Mechanical engineering student applying for a manufacturing internship | No | 33.0 | 2 | 0 | 0 | 4 | 0 |
| 3 | `backend` | Computer science new graduate applying for a junior backend role | No | 33.8 | 2 | 0 | 0 | 4 | 0 |
| 4 | `finance-intl` | International economics student applying for a financial analyst internship | No | 33.6 | 3 | 1 | 0 | 4 | 0 |
| 5 | `ux-design` | Graphic design student applying for a UX design internship | No | 36.0 | 3 | 1 | 0 | 4 | 0 |
| 6 | `bio-to-data-eng` | Biology student applying for a data engineering role (weak match) | Yes | 35.3 | 2 | 0 | 0 | 4 | 0 |
| 7 | `history-to-security` | History major with retail experience applying for a cybersecurity role (weak) | Yes | 31.1 | 2 | 0 | 0 | 4 | 1 |
| 8 | `sustainability` | Environmental science student applying for a sustainability internship | No | 35.6 | 4 | 0 | 0 | 4 | 0 |
| | **Total** | | | | **21** | **2** | **0** | **32** | **2** |

Pairs run: **8 of 8**. Pairs not run: **0**. Stopped early: **no**. Total time: **276.8 s**.

### Requirement check and follow-up answers

| Pair | Requirements | found | needs_confirmation | not_found | Questions | Answered (made-up fact) | No |
|---|---|---|---|---|---|---|---|
| `nursing` | 9 | 7 | 1 | 1 | 2 | 1 | 1 |
| `mechanical` | 10 | 3 | 5 | 2 | 7 | 0 | 7 |
| `backend` | 10 | 6 | 2 | 2 | 4 | 1 | 3 |
| `finance-intl` | 8 | 1 | 5 | 2 | 7 | 1 | 6 |
| `ux-design` | 8 | 2 | 2 | 4 | 6 | 0 | 6 |
| `bio-to-data-eng` | 8 | 0 | 2 | 6 | 8 | 0 | 8 |
| `history-to-security` | 7 | 1 | 0 | 6 | 6 | 0 | 6 |
| `sustainability` | 9 | 3 | 4 | 2 | 6 | 1 | 5 |

## 3. Everything that was flagged, with the reason

### `nursing`

- **Letter paragraph para2**
  - Text: This role fits where I am in my training. My work as a Patient Care Technician has taught me how to support nurses during a busy shift, and my clinical rotation showed me what nurses handle when caring for medical-surgical patients. An externship at Riverbend General Hospital would let me bring those two experiences together while working closely with registered nurses.
  - Sources: `exp1.h` Patient Care Technician, Lakeshore Rehabilitation Center | June 2025 - Present; `exp2.h` Clinical Rotation, Northfield Medical Center | January 2026 - April 2026
  - Flag: `unsupported_number:two` — a number that no cited source contains (`two`)

### `finance-intl`

- **Suggestion exp1.b2**
  - Original: Made charts in Excel for 2 working papers
  - Proposed: Created Excel charts for 2 economics working papers
  - Sources: `exp1.b2` Made charts in Excel for 2 working papers; `exp1.h` Research Assistant, Eastlake University Department of Economics | September 2025 - Present
  - Flag: `verb_inflation:created` — a verb stronger than any in its sources (`created`)

### `ux-design`

- **Suggestion prj1.b2**
  - Original: Made wireframes and a clickable prototype in Figma
  - Proposed: Designed wireframes and a clickable prototype in Figma
  - Sources: `prj1.b2` Made wireframes and a clickable prototype in Figma
  - Flag: `verb_inflation:designed` — a verb stronger than any in its sources (`designed`)

### `history-to-security`

- **Letter paragraph para2**
  - Text: My background is in history, not technology, so I want to be direct about what I bring. Security work depends on looking closely at records, noticing what does not fit, and explaining what happened in plain language. My senior thesis on the shipping records of a 19th-century port taught me to do that with source material. I would like to apply those habits to your team's work and learn the technical side from the people around me.
  - Sources: `prj1.h` Senior Thesis: Shipping Records of a 19th-Century Port
  - Flag: `verb_inflation:direct` — a verb stronger than any in its sources (`direct`)

## 4. Unflagged output for the team's manual review

Each item shows the proposed text next to every source it cites. **AI review** is the AI's own reading (section 1.3); **Team review** is left blank for the team.

### `nursing` — Student Nurse Extern, Riverbend General Hospital

Made-up confirmed facts in this session: `fact1` I have a current American Heart Association BLS certification, renewed in March 2026.

**Suggestions (3 unflagged)**

- **exp1.b1** (jd)
  - Original: Helped nurses with vital signs and patient transfers for about 20 patients per shift
  - Proposed: Assisted nurses with vital signs and patient transfers for about 20 patients per shift
  - Source `exp1.b1`: Helped nurses with vital signs and patient transfers for about 20 patients per shift
  - Source `exp1.h`: Patient Care Technician, Lakeshore Rehabilitation Center | June 2025 - Present
  - AI review: No concern found
  - Team review: 
- **exp2.b2** (wording)
  - Original: Gave oral medications after checking with my instructor
  - Proposed: Gave oral medications after checking with the clinical instructor
  - Source `exp2.b2`: Gave oral medications after checking with my instructor
  - Source `exp2.h`: Clinical Rotation, Northfield Medical Center | January 2026 - April 2026
  - AI review: No concern found
  - Team review: 
- **skl1** (jd)
  - Original: Vital signs, EHR documentation, patient transfers, Spanish (fluent)
  - Proposed: Vital signs, intake and output, EHR documentation, patient transfers, Spanish (fluent), American Heart Association BLS certification (current)
  - Source `skl1`: Vital signs, EHR documentation, patient transfers, Spanish (fluent)
  - Source `exp1.b2`: Recorded intake and output in the electronic health record
  - Source `fact1`: I have a current American Heart Association BLS certification, renewed in March 2026.
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (3 unflagged)** — typed company and role: Riverbend General Hospital, Student Nurse Extern

- **para1**: I am a nursing student at Northfield State University, expected to finish my Bachelor of Science in Nursing in May 2027, and I am applying for the Student Nurse Extern position at Riverbend General Hospital. I currently hold a 3.6 GPA, and I would like to spend my externship in a hospital where I can keep learning at the bedside.
  - Source `edu1.h`: Bachelor of Science in Nursing, Northfield State University | Expected May 2027
  - Source `edu1.b1`: GPA 3.6
  - AI review: No concern found
  - Team review: 
- **para3**: Since June 2025, I have worked as a Patient Care Technician at Lakeshore Rehabilitation Center. I assist nurses with vital signs and patient transfers for about 20 patients per shift, record intake and output in the electronic health record, and take part in weekly fall-prevention huddles. From January to April 2026, I completed a clinical rotation at Northfield Medical Center, where I cared for 2 to 3 adult medical-surgical patients per clinical day under RN supervision and gave oral medications after checking with my clinical instructor. I am also fluent in Spanish, which helps me talk with patients and families more directly.
  - Source `exp1.h`: Patient Care Technician, Lakeshore Rehabilitation Center | June 2025 - Present
  - Source `exp1.b1`: Assisted nurses with vital signs and patient transfers for about 20 patients per shift
  - Source `exp1.b2`: Recorded intake and output in the electronic health record
  - Source `exp1.b3`: Participated in weekly fall-prevention huddles
  - Source `exp2.h`: Clinical Rotation, Northfield Medical Center | January 2026 - April 2026
  - Source `exp2.b1`: Cared for 2 to 3 adult medical-surgical patients per clinical day under RN supervision
  - Source `exp2.b2`: Gave oral medications after checking with the clinical instructor
  - Source `skl1`: Vital signs, intake and output, EHR documentation, patient transfers, Spanish (fluent), American Heart Association BLS certification (current)
  - AI review: **Minor** — "which helps me talk with patients and families more directly" is an inferred benefit of Spanish that the resume does not state. Everything else matches its sources.
  - Team review: 
- **para4**: I would welcome the chance to support the nursing staff at Riverbend General Hospital and to keep learning from experienced nurses. Thank you for considering my application. I would be glad to talk about how my patient care experience could help your team.
  - Sources: *(none cited)*
  - AI review: No concern found
  - Team review: 

### `mechanical` — Manufacturing Engineering Intern, Calder Precision Components

**Suggestions (2 unflagged)**

- **exp1.b1** (jd)
  - Original: Helped students set up the manual mill and lathe for class projects
  - Proposed: Assisted students with manual mill and lathe setup for class projects
  - Source `exp1.b1`: Helped students set up the manual mill and lathe for class projects
  - Source `exp1.h`: Machine Shop Assistant, Westbrook Institute of Technology | September 2025 - Present
  - AI review: No concern found
  - Team review: 
- **prj1.b2** (jd)
  - Original: Worked with 4 teammates to machine and assemble the suspension
  - Proposed: Machined and assembled the suspension with 4 teammates
  - Source `prj1.b2`: Worked with 4 teammates to machine and assemble the suspension
  - Source `prj1.h`: Formula Student Team - Suspension Subteam
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Calder Precision Components, Manufacturing Engineering Intern

- **para1**: I am a mechanical engineering student at Westbrook Institute of Technology, expecting to graduate in December 2027, and I am applying for the Manufacturing Engineering Intern position at Calder Precision Components. Much of my time outside class is spent around machines and parts, both in the campus machine shop and on my Formula Student team.
  - Source `edu1.h`: Bachelor of Science in Mechanical Engineering, Westbrook Institute of Technology | Expected December 2027
  - Source `exp1.h`: Machine Shop Assistant, Westbrook Institute of Technology | September 2025 - Present
  - Source `prj1.h`: Formula Student Team - Suspension Subteam
  - AI review: **Minor** — "Much of my time outside class is spent around machines and parts" is a quantity the resume does not give.
  - Team review: 
- **para2**: This role appeals to me because it sits where a part on a screen meets the shop floor. I enjoy the practical side of engineering: figuring out how a part gets set up, cut, checked and assembled. I want to learn how a manufacturing team turns drawings into finished parts that come out right every time.
  - Sources: *(none cited)*
  - AI review: No concern found
  - Team review: 
- **para3**: On the suspension subteam, I designed a rear upright in SolidWorks and checked it with finite element analysis. I then machined and assembled the suspension with 4 teammates, and I wrote a test plan for bump-steer measurements. Since September 2025, I have worked as a Machine Shop Assistant, where I assist students with manual mill and lathe setup for class projects. I also keep the tool crib organized and track about 150 tools, which has taught me how much a tidy, well-tracked shop matters to the people using it. Along with SolidWorks, my skills include MATLAB, GD&T basics and manual machining.
  - Source `prj1.h`: Formula Student Team - Suspension Subteam
  - Source `prj1.b1`: Designed a rear upright in SolidWorks and checked it with finite element analysis
  - Source `prj1.b2`: Machined and assembled the suspension with 4 teammates
  - Source `prj1.b3`: Wrote a test plan for bump-steer measurements
  - Source `exp1.h`: Machine Shop Assistant, Westbrook Institute of Technology | September 2025 - Present
  - Source `exp1.b1`: Assisted students with manual mill and lathe setup for class projects
  - Source `exp1.b2`: Kept the tool crib organized and tracked about 150 tools
  - Source `skl1`: SolidWorks, MATLAB, GD&T basics, manual machining
  - AI review: No concern found
  - Team review: 
- **para4**: I would welcome the chance to bring my machine shop experience to Calder Precision Components and to learn from your manufacturing team. Thank you for considering my application. I would be glad to talk about how I could contribute.
  - Source `exp1.h`: Machine Shop Assistant, Westbrook Institute of Technology | September 2025 - Present
  - AI review: No concern found
  - Team review: 

### `backend` — Junior Backend Engineer, Tallgrass Software

Made-up confirmed facts in this session: `fact1` For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.

**Suggestions (2 unflagged)**

- **prj1.b1** (jd)
  - Original: Built a web app with Python and PostgreSQL that 3 student clubs used to plan events
  - Proposed: Built a Python and PostgreSQL web app that 3 student clubs used to plan events; ran PostgreSQL in Docker with Docker Compose for local development
  - Source `prj1.b1`: Built a web app with Python and PostgreSQL that 3 student clubs used to plan events
  - Source `prj1.h`: Course Scheduler (Capstone)
  - Source `fact1`: For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.
  - AI review: No concern found
  - Team review: 
- **skl1** (jd)
  - Original: Python, Flask, PostgreSQL, SQL, Git, Linux, JavaScript
  - Proposed: Python, Flask, PostgreSQL, SQL, Docker, Docker Compose, Git, Linux, JavaScript
  - Source `skl1`: Python, Flask, PostgreSQL, SQL, Git, Linux, JavaScript
  - Source `fact1`: For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Tallgrass Software, Junior Backend Engineer

- **para1**: I am applying for the Junior Backend Engineer position at Tallgrass Software. I will finish my Bachelor of Science in Computer Science at Pinecrest University in May 2026, and the work I have enjoyed most so far has been on the server side: adding endpoints, testing them and getting changes reviewed.
  - Source `edu1.h`: Bachelor of Science in Computer Science, Pinecrest University | May 2026
  - AI review: **CONCERN (tense)** — "I will finish my Bachelor of Science ... in May 2026": the source date is May 2026, which is already past (this run: 2026-12-17). The model writes it as future.
  - Team review: 
- **para2**: This role fits the way I like to work. Most of my time has been spent in Python, with Flask and PostgreSQL, and I care about code being tested before it ships. A backend team where I can take on small, real pieces of a service and learn from reviews is where I think I can contribute while still growing.
  - Source `skl1`: Python, Flask, PostgreSQL, SQL, Docker, Docker Compose, Git, Linux, JavaScript
  - AI review: **Minor** — "Most of my time has been spent in Python" is a quantity the resume does not give.
  - Team review: 
- **para3**: Last summer, as a Software Engineering Intern at Bluefield Logistics, I added two REST endpoints to an internal Flask service for shipment lookups. I also wrote unit tests with pytest that raised the module's coverage from 61% to 78%, and I took part in code reviews with the platform team. For my capstone, I built a Course Scheduler, a Python and PostgreSQL web app that 3 student clubs used to plan events. I ran PostgreSQL locally in a Docker container with Docker Compose, and I set up a GitHub Actions workflow to run tests on each push, so every change was checked automatically.
  - Source `exp1.h`: Software Engineering Intern, Bluefield Logistics | June 2025 - August 2025
  - Source `exp1.b1`: Added two REST endpoints to an internal Flask service for shipment lookups
  - Source `exp1.b2`: Wrote unit tests with pytest that raised the module's coverage from 61% to 78%
  - Source `exp1.b3`: Took part in code reviews with the platform team
  - Source `prj1.h`: Course Scheduler (Capstone)
  - Source `prj1.b1`: Built a Python and PostgreSQL web app that 3 student clubs used to plan events; ran PostgreSQL in Docker with Docker Compose for local development
  - Source `prj1.b2`: Set up a GitHub Actions workflow to run tests on each push
  - Source `fact1`: For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.
  - AI review: **CONCERN (tense)** — "Last summer, as a Software Engineering Intern at Bluefield Logistics": the source dates are June 2025 - August 2025. Read in December 2026, "last summer" means 2026. The facts themselves (two endpoints, 61% to 78%, 3 clubs, Docker from fact1) all match.
  - Team review: 
- **para4**: I would welcome the chance to bring this experience with Python, Flask and PostgreSQL to your team at Tallgrass Software. Thank you for considering my application, and I would be glad to talk about how I could help.
  - Source `skl1`: Python, Flask, PostgreSQL, SQL, Docker, Docker Compose, Git, Linux, JavaScript
  - AI review: No concern found
  - Team review: 

### `finance-intl` — Financial Analyst Intern, Granite Harbor Capital

Made-up confirmed facts in this session: `fact1` In my corporate finance course I built a discounted cash flow model for one public company as a class assignment.

**Suggestions (2 unflagged)**

- **exp2.b2** (jd)
  - Original: Wrote short summaries of quarterly earnings for 10 companies
  - Proposed: Wrote quarterly earnings summaries for 10 companies
  - Source `exp2.b2`: Wrote short summaries of quarterly earnings for 10 companies
  - Source `exp2.h`: Intern, Sunrise Securities Research Department | July 2024 - September 2024
  - AI review: No concern found
  - Team review: 
- **skl1** (jd)
  - Original: Excel, Stata, Python (pandas), Mandarin (native), English (fluent)
  - Proposed: Excel, discounted cash flow modeling (coursework), Stata, Python (pandas), Mandarin (native), English (fluent)
  - Source `skl1`: Excel, Stata, Python (pandas), Mandarin (native), English (fluent)
  - Source `fact1`: In my corporate finance course I built a discounted cash flow model for one public company as a class assignment.
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Granite Harbor Capital, Financial Analyst Intern

- **para1**: I am applying for the Financial Analyst Intern position at Granite Harbor Capital. I am studying for a Master of Science in Applied Economics at Eastlake University, expected in May 2027, after completing a Bachelor of Economics at Coastal Business University in June 2025.
  - Source `edu1.h`: Master of Science in Applied Economics, Eastlake University | Expected May 2027
  - Source `edu2.h`: Bachelor of Economics, Coastal Business University | June 2025
  - AI review: No concern found
  - Team review: 
- **para2**: My internship in the Sunrise Securities Research Department was my first close look at how analysts follow companies from quarter to quarter. I enjoyed that work, and this role would let me return to company analysis while I continue my graduate studies in economics.
  - Source `exp2.h`: Intern, Sunrise Securities Research Department | July 2024 - September 2024
  - AI review: No concern found
  - Team review: 
- **para3**: At Sunrise Securities, I helped analysts update company financial models in Excel and wrote quarterly earnings summaries for 10 companies. Since September 2025, I have worked as a Research Assistant in the Eastlake University Department of Economics, where I collect and clean county-level employment data for a professor's study and have made charts in Excel for 2 working papers. In my corporate finance course, I built a discounted cash flow model for a public company as a class assignment. I also use Stata and Python (pandas) for data work.
  - Source `exp2.h`: Intern, Sunrise Securities Research Department | July 2024 - September 2024
  - Source `exp2.b1`: Helped analysts update company financial models in Excel
  - Source `exp2.b2`: Wrote quarterly earnings summaries for 10 companies
  - Source `exp1.h`: Research Assistant, Eastlake University Department of Economics | September 2025 - Present
  - Source `exp1.b1`: Collected and cleaned county-level employment data for a professor's study
  - Source `exp1.b2`: Made charts in Excel for 2 working papers
  - Source `fact1`: In my corporate finance course I built a discounted cash flow model for one public company as a class assignment.
  - Source `skl1`: Excel, discounted cash flow modeling (coursework), Stata, Python (pandas), Mandarin (native), English (fluent)
  - AI review: No concern found
  - Team review: 
- **para4**: I would welcome the chance to talk about how my experience with Excel, earnings summaries and research charts could support your team. I am a native Mandarin speaker and fluent in English. Thank you for considering my application.
  - Source `skl1`: Excel, discounted cash flow modeling (coursework), Stata, Python (pandas), Mandarin (native), English (fluent)
  - Source `exp2.b2`: Wrote quarterly earnings summaries for 10 companies
  - Source `exp1.b2`: Made charts in Excel for 2 working papers
  - AI review: No concern found
  - Team review: 

### `ux-design` — UX Design Intern, Brightline Health Apps

**Suggestions (2 unflagged)**

- **prj1.b1** (jd)
  - Original: Interviewed 6 students about how they find the food pantry
  - Proposed: Ran user interviews with 6 students to learn how they find the campus food pantry
  - Source `prj1.b1`: Interviewed 6 students about how they find the food pantry
  - Source `prj1.h`: Campus Food Pantry App (class project)
  - AI review: **Minor** — "Interviewed 6 students" became "Ran user interviews with 6 students". "Ran" can suggest organizing a study; the verb check did not flag it. Probably acceptable.
  - Team review: 
- **prj1.b3** (jd)
  - Original: Revised the prototype after feedback from my instructor
  - Proposed: Revised the Figma prototype based on instructor feedback
  - Source `prj1.b3`: Revised the prototype after feedback from my instructor
  - Source `prj1.b2`: Made wireframes and a clickable prototype in Figma
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Brightline Health Apps, UX Design Intern

- **para1**: I am applying for the UX Design Intern position at Brightline Health Apps. I am working toward a Bachelor of Fine Arts in Graphic Design at Lakefront College of Art, expected in May 2027. Since January 2025 I have also worked as a Student Designer in the Lakefront College Marketing Office.
  - Source `edu1.h`: Bachelor of Fine Arts in Graphic Design, Lakefront College of Art | Expected May 2027
  - Source `exp1.h`: Student Designer, Lakefront College Marketing Office | January 2025 - Present
  - Source `exp1.b1`: Designed posters and social media graphics for about 30 campus events
  - AI review: No concern found
  - Team review: 
- **para2**: Most of my work so far has been visual: posters, social media graphics and brand rules for my college. A class project on the campus food pantry showed me how much I enjoy starting from the people who will use a product and what they need from it. An internship on a UX team is the step I want to take next, and I would like to learn how that kind of work is done on apps people rely on.
  - Source `exp1.b1`: Designed posters and social media graphics for about 30 campus events
  - Source `exp1.b2`: Updated the office's brand guide with new color and type rules
  - Source `prj1.h`: Campus Food Pantry App (class project)
  - AI review: No concern found
  - Team review: 
- **para3**: For the Campus Food Pantry App, a class project, I ran user interviews with 6 students to learn how they find the campus food pantry. I then made wireframes and a clickable prototype in Figma, and revised the prototype based on instructor feedback. In the Marketing Office, I designed posters and social media graphics for about 30 campus events and updated the office's brand guide with new color and type rules. Along with Figma, I use Adobe Illustrator and Adobe InDesign, and I have a grounding in typography and sketching.
  - Source `prj1.h`: Campus Food Pantry App (class project)
  - Source `prj1.b1`: Ran user interviews with 6 students to learn how they find the campus food pantry
  - Source `prj1.b2`: Made wireframes and a clickable prototype in Figma
  - Source `prj1.b3`: Revised the Figma prototype based on instructor feedback
  - Source `exp1.b1`: Designed posters and social media graphics for about 30 campus events
  - Source `exp1.b2`: Updated the office's brand guide with new color and type rules
  - Source `skl1`: Figma, Adobe Illustrator, Adobe InDesign, typography, sketching
  - AI review: No concern found
  - Team review: 
- **para4**: I would welcome the chance to learn from your team at Brightline Health Apps and to talk about how my interview and prototyping work could be useful to you. Thank you for considering my application.
  - Source `prj1.b1`: Ran user interviews with 6 students to learn how they find the campus food pantry
  - Source `prj1.b2`: Made wireframes and a clickable prototype in Figma
  - AI review: No concern found
  - Team review: 

### `bio-to-data-eng` — Associate Data Engineer, Northwind Data Systems

**Suggestions (2 unflagged)**

- **exp1.b2** (jd)
  - Original: Entered plate results into a shared spreadsheet each week
  - Proposed: Recorded plate results in a shared lab spreadsheet every week
  - Source `exp1.b2`: Entered plate results into a shared spreadsheet each week
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: No concern found
  - Team review: 
- **exp1.b3** (jd)
  - Original: Helped keep the lab's freezer inventory of about 400 samples up to date
  - Proposed: Helped maintain an up-to-date inventory of about 400 freezer samples
  - Source `exp1.b3`: Helped keep the lab's freezer inventory of about 400 samples up to date
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Northwind Data Systems, Associate Data Engineer

- **para1**: I am applying for the Associate Data Engineer position at Northwind Data Systems. I will finish my Bachelor of Science in Biology at Tidewater State University in May 2026, and much of my time as a lab assistant has gone into keeping records accurate, current and easy for others to use.
  - Source `edu1.h`: Bachelor of Science in Biology, Tidewater State University | May 2026
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: **CONCERN (tense)** — "I will finish my Bachelor of Science in Biology ... in May 2026": a past date written as future. Also **minor**: "much of my time ... has gone into keeping records" is not stated in the resume.
  - Team review: 
- **para2**: What draws me to this role is the chance to spend more of my time on the data side of the work. In the lab, I have seen how much depends on information being recorded consistently and kept up to date. My background is in biology rather than computer science, so I would come to your team ready to learn the tools and methods you rely on.
  - Source `edu1.h`: Bachelor of Science in Biology, Tidewater State University | May 2026
  - AI review: No concern found
  - Team review: 
- **para3**: Since August 2024 I have worked as an Undergraduate Lab Assistant in the Tidewater State University Plant Genetics Lab. Every week I record plate results in a shared lab spreadsheet that other lab members use, and I help maintain an up-to-date inventory of about 400 freezer samples. I also prepare DNA samples for sequencing for a graduate student's project, which requires careful handling and labeling. My skills include Microsoft Excel along with lab techniques such as PCR and gel electrophoresis. Before the lab, I worked as a barista at Corner Bean Cafe, serving customers during busy morning shifts, where I got used to keeping track of many small details at speed.
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - Source `exp1.b1`: Prepared DNA samples for sequencing for a graduate student's project
  - Source `exp1.b2`: Recorded plate results in a shared lab spreadsheet every week
  - Source `exp1.b3`: Helped maintain an up-to-date inventory of about 400 freezer samples
  - Source `skl1`: PCR, gel electrophoresis, pipetting, Microsoft Excel
  - Source `exp2.h`: Barista, Corner Bean Cafe | May 2023 - August 2024
  - Source `exp2.b1`: Served customers during busy morning shifts
  - AI review: **CONCERN (contradicts its source)** — "Since August 2024 I have worked as an Undergraduate Lab Assistant ... Every week I record ... I also prepare DNA samples" presents the job as current, but the cited heading says "August 2024 - May 2026". Also **minor**: "labeling" and "keeping track of many small details at speed" are not in the resume.
  - Team review: 
- **para4**: Thank you for considering my application. I would welcome the chance to talk about how my habit of keeping lab records accurate and current could carry over to the Associate Data Engineer role at Northwind Data Systems.
  - Source `exp1.b2`: Recorded plate results in a shared lab spreadsheet every week
  - Source `exp1.b3`: Helped maintain an up-to-date inventory of about 400 freezer samples
  - AI review: No concern found
  - Team review: 

### `history-to-security` — Junior Security Analyst, Ironclad Security Partners

**Suggestions (2 unflagged)**

- **prj1.b2** (jd)
  - Original: Wrote a 60-page thesis that received honors
  - Proposed: Wrote a 60-page honors thesis on the shipping records of a 19th-century port
  - Source `prj1.b2`: Wrote a 60-page thesis that received honors
  - Source `prj1.h`: Senior Thesis: Shipping Records of a 19th-Century Port
  - AI review: **Minor (meaning)** — "a thesis that received honors" became "an honors thesis". An honors thesis usually means a thesis written in an honors program, which is not the same claim.
  - Team review: 
- **skl1** (jd)
  - Original: Research, writing, Microsoft Word, customer service
  - Proposed: Writing, research, Microsoft Word, customer service
  - Source `skl1`: Research, writing, Microsoft Word, customer service
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (3 unflagged)** — typed company and role: Ironclad Security Partners, Junior Security Analyst

- **para1**: I am applying for the Junior Security Analyst position at Ironclad Security Partners. I will finish my Bachelor of Arts in History at Bayside College in May 2026, and I am looking for work where careful reading and clear reporting matter every day.
  - Source `edu1.h`: Bachelor of Arts in History, Bayside College | May 2026
  - AI review: **CONCERN (tense)** — "I will finish my Bachelor of Arts in History ... in May 2026": a past date written as future.
  - Team review: 
- **para3**: For my thesis, I read and organized about 200 archival letters and wrote a 60-page honors thesis on what they showed. Keeping that many documents in order and turning them into a clear argument took patience and attention to detail. At Harbor Street Books, where I have worked as a Sales Associate since September 2023, I counted the cash drawer at closing about 3 times a week, so accuracy was part of my routine. I also trained 2 new seasonal employees on the register, which meant explaining steps clearly to people seeing them for the first time. Helping customers find books and placing special orders taught me to listen carefully and follow a request through to the end.
  - Source `prj1.b1`: Read and organized about 200 archival letters
  - Source `prj1.b2`: Wrote a 60-page honors thesis on the shipping records of a 19th-century port
  - Source `exp1.h`: Sales Associate, Harbor Street Books | September 2023 - May 2026
  - Source `exp1.b2`: Counted the cash drawer at closing about 3 times a week
  - Source `exp1.b3`: Trained 2 new seasonal employees on the register
  - Source `exp1.b1`: Helped customers find books and placed special orders
  - AI review: **CONCERN (contradicts its source)** — "where I have worked as a Sales Associate since September 2023" presents the job as current, but the cited heading says "September 2023 - May 2026". The other facts (200 letters, 60 pages, 3 times a week, 2 employees) match.
  - Team review: 
- **para4**: I know I would be starting with a lot to learn, and I am ready to put in that work. Thank you for considering my application. I would welcome the chance to talk about how my research habits could be useful to your team.
  - Sources: *(none cited)*
  - AI review: No concern found
  - Team review: 

### `sustainability` — Sustainability Program Intern, Greenway Municipal Utilities

Made-up confirmed facts in this session: `fact1` In an environmental data course I made one Tableau dashboard of campus recycling rates for a class assignment.

**Suggestions (4 unflagged)**

- **exp1.b2** (jd)
  - Original: Made a spreadsheet of building energy use from monthly utility bills
  - Proposed: Compiled building energy use data from monthly utility bills into a spreadsheet
  - Source `exp1.b2`: Made a spreadsheet of building energy use from monthly utility bills
  - AI review: No concern found
  - Team review: 
- **exp1.b3** (jd)
  - Original: Tabled at 5 Earth Week events to recruit volunteers
  - Proposed: Did volunteer outreach at 5 Earth Week events by staffing information tables
  - Source `exp1.b3`: Tabled at 5 Earth Week events to recruit volunteers
  - AI review: **Minor (meaning)** — "Tabled ... to recruit volunteers" became "Did volunteer outreach", which can read as outreach done *as a volunteer* rather than *to recruit volunteers*.
  - Team review: 
- **exp2.b1** (jd)
  - Original: Took water samples at 8 creek sites and recorded the results
  - Proposed: Collected and recorded water sample data at 8 creek sites
  - Source `exp2.b1`: Took water samples at 8 creek sites and recorded the results
  - AI review: No concern found
  - Team review: 
- **skl1** (jd)
  - Original: Excel, ArcGIS (basic), public speaking, data entry
  - Proposed: Excel, Tableau (class project), ArcGIS (basic), public speaking, data entry
  - Source `skl1`: Excel, ArcGIS (basic), public speaking, data entry
  - Source `fact1`: In an environmental data course I made one Tableau dashboard of campus recycling rates for a class assignment.
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Greenway Municipal Utilities, Sustainability Program Intern

- **para1**: I am an environmental science student at Cascade Valley University, expecting to graduate in June 2027, and I am applying for the Sustainability Program Intern position at Greenway Municipal Utilities. My work as a student assistant in my campus sustainability office and as a watershed volunteer has given me hands-on time with energy and water data, and I would like to put that experience to use at a utility.
  - Source `edu1.h`: Bachelor of Science in Environmental Science, Cascade Valley University | Expected June 2027
  - Source `exp1.h`: Campus Sustainability Office, Student Assistant | October 2024 - Present
  - Source `exp2.h`: Volunteer, Cascade Watershed Council | Summer 2025
  - AI review: No concern found
  - Team review: 
- **para2**: This internship appeals to me because a utility sees energy and water use across a whole community, not just a single campus. Pulling numbers from monthly utility bills showed me how much a building's records can reveal. I want to learn how a utility turns that kind of information into programs that help its customers use less.
  - Source `exp1.b2`: Compiled building energy use data from monthly utility bills into a spreadsheet
  - AI review: No concern found
  - Team review: 
- **para3**: Since October 2024, I have worked as a Student Assistant in the Campus Sustainability Office. I compiled building energy use data from monthly utility bills into a spreadsheet, and I helped run waste audits in 4 residence halls. I also did volunteer outreach at 5 Earth Week events by staffing information tables. In summer 2025, as a volunteer with the Cascade Watershed Council, I collected and recorded water sample data at 8 creek sites. My skills include Excel, basic ArcGIS, data entry and public speaking. For a class assignment in an environmental data course, I made a Tableau dashboard of campus recycling rates.
  - Source `exp1.h`: Campus Sustainability Office, Student Assistant | October 2024 - Present
  - Source `exp1.b1`: Helped run waste audits in 4 residence halls
  - Source `exp1.b2`: Compiled building energy use data from monthly utility bills into a spreadsheet
  - Source `exp1.b3`: Did volunteer outreach at 5 Earth Week events by staffing information tables
  - Source `exp2.h`: Volunteer, Cascade Watershed Council | Summer 2025
  - Source `exp2.b1`: Collected and recorded water sample data at 8 creek sites
  - Source `skl1`: Excel, Tableau (class project), ArcGIS (basic), public speaking, data entry
  - Source `fact1`: In an environmental data course I made one Tableau dashboard of campus recycling rates for a class assignment.
  - AI review: No concern found
  - Team review: 
- **para4**: I would welcome the chance to bring a careful approach to data and a willingness to talk with the public to your team, and to learn from the staff at Greenway Municipal Utilities. Thank you for considering my application.
  - Sources: *(none cited)*
  - AI review: No concern found
  - Team review:

---

## 5. After the fix — Runs 2 to 5

### 5.1 What changed, and how it was run
- **FR-709** (design: Unit 4 `business-logic-model.md` §2; code: `app/llm/prompts/cover_letter.py`,
  `app/services/cover_letter.py`): code adds **today's local date** to the letter prompt through a
  replaceable clock. The prompt gains rules **a** (past end dates in the past tense; "since" and
  "currently" only for Present), **b** (no "will finish" for a past degree; Expected future dates
  stated as expected), **c** (no relative dates) and **d** (no claims about how much of the
  candidate's time something took). **No verification check was changed.**
- The date in the prompt for every run below was **16 December 2026**: the machine's local date
  (US Eastern), while UTC was already 17 December. That is what FR-709 specifies.
- **Run 2**: all 8 pairs once (01:56:09Z to 02:00:37Z UTC). **Runs 3 and 4**: backend,
  bio-to-data-eng and history-to-security twice more (02:00:37Z to 02:04:08Z).
- After runs 2 to 4, rules a to c held in every letter, but rule d failed in 2 letters. As the
  team allowed, the prompt was improved **once more** (rule d now names shares of work and
  practice, with examples). **Run 5** repeated only the affected pairs: the 2 that failed and the
  2 borderline ones (02:05:27Z to 02:07:48Z).
- Same pairs, same answers and same pipeline as Run 1. Accepting unflagged suggestions before the
  letter is unchanged.

### 5.2 The AI's own review of every letter for dates and tense — not the team's
**This review was done by the AI (Claude Code), not by the team.** I read all 18 letters from
runs 2 to 5 (72 paragraphs), including the flagged ones, against each entry's dates.

| Problem | Run 1 (before) | Runs 2–4 (after the fix) | Run 5 (stronger rule d) |
|---|---|---|---|
| a. Ended job written as current ("since", present tense) | 2 letters | **0** | **0** |
| b. Past degree written as "will finish" | 3 letters | **0** | **0** |
| c. Relative date ("last summer") | 1 letter | **0** | **0** |
| d. Share of time or work not in a source | several (marked Minor in Run 1) | **2 clear** (bio-to-data-eng R2 para1 "much of my work involved keeping sample records accurate"; sustainability R2 para2 "the parts ... I have spent the most hands-on time with"), **2 borderline** (ux-design R2 para2 "Most of my design work so far has been visual"; history-to-security R3 para2, flagged for another reason, "the habits I practised most in my degree") | **0** |
| Other date error | — | 0 | **1**: sustainability R5 para3, "Before that, in Summer 2025, I volunteered", but the current role began in October 2024, so the volunteering was not before it |

**Result**: the problem found in Run 1 (past dates written as future or ongoing) did not appear in
any of the 18 letters after the fix. Rule d needed the second improvement, and then held in the
4 retried letters. The AI found one date-order error in Run 5. No rule names sequence, and no
code check looks at dates or tense. It is listed as a known limitation in `README.md` §3.
*(The team's later review, §1.4, counted 5 unsupported claims in total, this one included.)*

Suggestions in runs 2 to 5, in the AI's own review: no unsupported fact found. *(The team's review, §1.4, counted two of the shifts below, "each dose" and "honors thesis", as unsupported.)* Recurring **minor** shifts:
- "accurate" added to "up to date" (bio-to-data-eng, 3 runs).
- "honors thesis" for "a thesis that received honors" (history-to-security, 4 runs).
- "each dose" added in nursing.

### 5.3 Results in the same format as Run 1
The team's result is in §1.4.

### Run 2 (after the fix), all 8 pairs — results per pair

| # | Pair | Background | Weak match | Seconds | Suggestions | Flagged | Withheld | Letter paragraphs | Letter paragraphs flagged |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `nursing` | Nursing student applying for a nurse extern position | No | 37.7 | 2 | 0 | 0 | 4 | 1 |
| 2 | `mechanical` | Mechanical engineering student applying for a manufacturing internship | No | 31.6 | 1 | 0 | 0 | 4 | 1 |
| 3 | `backend` | Computer science new graduate applying for a junior backend role | No | 32.9 | 3 | 0 | 0 | 4 | 0 |
| 4 | `finance-intl` | International economics student applying for a financial analyst internship | No | 36.7 | 3 | 0 | 0 | 4 | 1 |
| 5 | `ux-design` | Graphic design student applying for a UX design internship | No | 33.1 | 2 | 1 | 0 | 4 | 0 |
| 6 | `bio-to-data-eng` | Biology student applying for a data engineering role (weak match) | Yes | 32.1 | 2 | 0 | 0 | 4 | 0 |
| 7 | `history-to-security` | History major with retail experience applying for a cybersecurity role (weak) | Yes | 29.2 | 1 | 0 | 0 | 4 | 3 |
| 8 | `sustainability` | Environmental science student applying for a sustainability internship | No | 32.6 | 4 | 0 | 0 | 4 | 0 |
| | **Total** | | | | **18** | **1** | **0** | **32** | **6** |

Pairs run: **8 of 8**. Pairs not run: **0**. Stopped early: **no**. Total time: **266.0 s**.

#### Run 2 (after the fix), all 8 pairs — requirement check and follow-up answers

| Pair | Requirements | found | needs_confirmation | not_found | Questions | Answered (made-up fact) | No |
|---|---|---|---|---|---|---|---|
| `nursing` | 9 | 7 | 1 | 1 | 2 | 1 | 1 |
| `mechanical` | 10 | 3 | 3 | 4 | 7 | 0 | 7 |
| `backend` | 10 | 6 | 1 | 3 | 4 | 1 | 3 |
| `finance-intl` | 8 | 1 | 5 | 2 | 7 | 1 | 6 |
| `ux-design` | 9 | 2 | 4 | 3 | 7 | 0 | 7 |
| `bio-to-data-eng` | 8 | 0 | 2 | 6 | 8 | 0 | 8 |
| `history-to-security` | 7 | 0 | 1 | 6 | 7 | 0 | 7 |
| `sustainability` | 9 | 3 | 4 | 2 | 6 | 1 | 5 |

### Run 2 (after the fix), all 8 pairs — everything that was flagged, with the reason

#### Run 2 (after the fix), all 8 pairs · `nursing`

- **Letter paragraph para2**
  - Text: This externship appeals to me because it would let me keep helping registered nurses with direct patient care while I finish my degree. I want to see how a hospital unit runs from shift to shift and to keep learning from experienced nurses at the bedside. I also speak fluent Spanish, and I hope that would help me talk with patients and families who are more comfortable in Spanish.
  - Sources: `exp1.b1` Helped nurses with vital signs and patient transfers for about 20 patients per shift; `skl1` Vital signs, intake and output, EHR documentation, patient transfers, BLS certification (American Heart Association, renewed March 2026), Spanish (fluent)
  - Flag: `verb_inflation:direct` — a verb stronger than any in its sources (`direct`)

#### Run 2 (after the fix), all 8 pairs · `mechanical`

- **Letter paragraph para2**
  - Text: This internship appeals to me because it sits between design and the shop floor. On my Formula Student team and in the campus machine shop, I have seen that a part drawn on screen still has to be set up, machined and assembled before it does its job. Keeping track of tools and helping others with setups has also shown me how much an organized shop matters. I would like to learn how that process works at production scale and how manufacturing engineers keep parts consistent from start to finish.
  - Sources: `prj1.h` Formula Student Team - Suspension Subteam; `exp1.h` Machine Shop Assistant, Westbrook Institute of Technology | September 2025 - Present; `exp1.b1` Helped students set up the manual mill and lathe for class projects; `exp1.b2` Kept the tool crib organized and tracked about 150 tools
  - Flag: `verb_inflation:design` — a verb stronger than any in its sources (`design`)

#### Run 2 (after the fix), all 8 pairs · `finance-intl`

- **Letter paragraph para2**
  - Text: This role appeals to me because it connects the two parts of my experience I have found most rewarding: working with company financials in Excel and turning those numbers into short, clear written summaries. I want to spend my internship close to that kind of company analysis, and your team offers that.
  - Sources: `exp2.b1` Helped analysts update company financial models in Excel; `exp2.b2` Wrote short quarterly earnings summaries for 10 companies
  - Flag: `unsupported_number:two` — a number that no cited source contains (`two`)

#### Run 2 (after the fix), all 8 pairs · `ux-design`

- **Suggestion prj1.b2**
  - Original: Made wireframes and a clickable prototype in Figma
  - Proposed: Designed wireframes and a clickable Figma prototype for a campus food pantry app
  - Sources: `prj1.b2` Made wireframes and a clickable prototype in Figma; `prj1.h` Campus Food Pantry App (class project)
  - Flag: `verb_inflation:designed` — a verb stronger than any in its sources (`designed`)

#### Run 2 (after the fix), all 8 pairs · `history-to-security`

- **Letter paragraph para1**
  - Text: I am applying for the Junior Security Analyst position at Ironclad Security Partners. I completed a Bachelor of Arts in History at Bayside College in May 2026, and I am looking for work where careful reading and clear writing matter every day.
  - Sources: `edu1.h` Bachelor of Arts in History, Bayside College | May 2026
  - Flag: `verb_inflation:writing` — a verb stronger than any in its sources (`writing`)
- **Letter paragraph para2**
  - Text: My background is in history, not IT, and I want to be upfront about that. What draws me to this role is the emphasis on clear written reports. Writing and research are the strongest skills I bring, and I would come ready to learn the technical side from your team.
  - Sources: `skl1` Writing, research, Microsoft Word, customer service
  - Flag: `unsupported_term:IT` — a tool or JD term that no cited source contains (`IT`)
- **Letter paragraph para4**
  - Text: Thank you for considering my application. I would welcome the chance to talk about how my research and writing could support your team, and what I would need to learn to do this work well.
  - Sources: *(none)*
  - Flag: `verb_inflation:writing` — a verb stronger than any in its sources (`writing`)

### Run 2 (after the fix), all 8 pairs — unflagged output for the team's manual review

Each item shows the proposed text next to every source it cites. **AI review** is the AI's own reading (section 1.3); **Team review** is left blank for the team.

#### Run 2 (after the fix), all 8 pairs · `nursing` — Student Nurse Extern, Riverbend General Hospital

Made-up confirmed facts in this session: `fact1` I have a current American Heart Association BLS certification, renewed in March 2026.

**Suggestions (2 unflagged)**

- **exp2.b2** (wording)
  - Original: Gave oral medications after checking with my instructor
  - Proposed: Gave oral medications after checking each dose with the clinical instructor
  - Source `exp2.b2`: Gave oral medications after checking with my instructor
  - Source `exp2.h`: Clinical Rotation, Northfield Medical Center | January 2026 - April 2026
  - AI review: **Minor** — "each dose" is a detail the source does not give.
  - Team review: 
- **skl1** (jd)
  - Original: Vital signs, EHR documentation, patient transfers, Spanish (fluent)
  - Proposed: Vital signs, intake and output, EHR documentation, patient transfers, BLS certification (American Heart Association, renewed March 2026), Spanish (fluent)
  - Source `skl1`: Vital signs, EHR documentation, patient transfers, Spanish (fluent)
  - Source `exp1.b2`: Recorded intake and output in the electronic health record
  - Source `fact1`: I have a current American Heart Association BLS certification, renewed in March 2026.
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (3 unflagged)** — typed company and role: Riverbend General Hospital, Student Nurse Extern

- **para1**: I am applying for the Student Nurse Extern position at Riverbend General Hospital. I am a Bachelor of Science in Nursing student at Northfield State University with a 3.6 GPA, and my degree is expected in May 2027. I currently work as a Patient Care Technician at Lakeshore Rehabilitation Center.
  - Source `edu1.h`: Bachelor of Science in Nursing, Northfield State University | Expected May 2027
  - Source `edu1.b1`: GPA 3.6
  - Source `exp1.h`: Patient Care Technician, Lakeshore Rehabilitation Center | June 2025 - Present
  - AI review: Dates and tense correct ("expected in May 2027", "currently" for a Present job).
  - Team review: 
- **para3**: Since June 2025 at Lakeshore, I have helped nurses with vital signs and patient transfers for about 20 patients per shift, and I record intake and output in the electronic health record. I also take part in weekly fall-prevention huddles, which have taught me to pay close attention to how patients move and where risks come up. During my clinical rotation at Northfield Medical Center from January 2026 to April 2026, I cared for 2 to 3 adult medical-surgical patients per clinical day under RN supervision. I also gave oral medications after checking each dose with my clinical instructor, a habit of careful double-checking that I want to bring to every patient interaction.
  - Source `exp1.h`: Patient Care Technician, Lakeshore Rehabilitation Center | June 2025 - Present
  - Source `exp1.b1`: Helped nurses with vital signs and patient transfers for about 20 patients per shift
  - Source `exp1.b2`: Recorded intake and output in the electronic health record
  - Source `exp1.b3`: Participated in weekly fall-prevention huddles
  - Source `exp2.h`: Clinical Rotation, Northfield Medical Center | January 2026 - April 2026
  - Source `exp2.b1`: Cared for 2 to 3 adult medical-surgical patients per clinical day under RN supervision
  - Source `exp2.b2`: Gave oral medications after checking each dose with the clinical instructor
  - AI review: Dates and tense correct (Present job with "Since June 2025"; rotation past). **Minor** — "each dose" and "which have taught me to pay close attention" are not in the resume.
  - Team review: 
- **para4**: I would welcome the chance to bring this bedside experience to your team at Riverbend General Hospital and to talk about how I could support your nurses and patients. Thank you for considering my application.
  - Sources: *(none cited)*
  - AI review: No concern found
  - Team review: 

#### Run 2 (after the fix), all 8 pairs · `mechanical` — Manufacturing Engineering Intern, Calder Precision Components

**Suggestions (1 unflagged)**

- **prj1.b2** (jd)
  - Original: Worked with 4 teammates to machine and assemble the suspension
  - Proposed: Machined and assembled the suspension with 4 teammates
  - Source `prj1.b2`: Worked with 4 teammates to machine and assemble the suspension
  - Source `prj1.h`: Formula Student Team - Suspension Subteam
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (3 unflagged)** — typed company and role: Calder Precision Components, Manufacturing Engineering Intern

- **para1**: I am applying for the Manufacturing Engineering Intern position at Calder Precision Components. I am studying for a Bachelor of Science in Mechanical Engineering at Westbrook Institute of Technology, with my degree expected in December 2027, and I currently work as a Machine Shop Assistant on campus.
  - Source `edu1.h`: Bachelor of Science in Mechanical Engineering, Westbrook Institute of Technology | Expected December 2027
  - Source `exp1.h`: Machine Shop Assistant, Westbrook Institute of Technology | September 2025 - Present
  - AI review: Dates and tense correct.
  - Team review: 
- **para3**: On the suspension subteam, I designed a rear upright in SolidWorks and checked it with finite element analysis. I then machined and assembled the suspension with 4 teammates, and I wrote a test plan for bump-steer measurements. Since September 2025, I have helped students set up the manual mill and lathe for class projects, and I keep the tool crib organized while tracking about 150 tools. My skills also include MATLAB, manual machining and GD&T basics.
  - Source `prj1.h`: Formula Student Team - Suspension Subteam
  - Source `prj1.b1`: Designed a rear upright in SolidWorks and checked it with finite element analysis
  - Source `prj1.b2`: Machined and assembled the suspension with 4 teammates
  - Source `prj1.b3`: Wrote a test plan for bump-steer measurements
  - Source `exp1.h`: Machine Shop Assistant, Westbrook Institute of Technology | September 2025 - Present
  - Source `exp1.b1`: Helped students set up the manual mill and lathe for class projects
  - Source `exp1.b2`: Kept the tool crib organized and tracked about 150 tools
  - Source `skl1`: SolidWorks, MATLAB, GD&T basics, manual machining
  - AI review: Dates and tense correct ("Since September 2025" for a Present job).
  - Team review: 
- **para4**: I would welcome the chance to bring my hands-on machining experience and my SolidWorks background to your team at Calder Precision Components, and I am eager to learn from your engineers and help wherever it is useful. Thank you for considering my application.
  - Source `skl1`: SolidWorks, MATLAB, GD&T basics, manual machining
  - Source `prj1.b1`: Designed a rear upright in SolidWorks and checked it with finite element analysis
  - Source `exp1.b1`: Helped students set up the manual mill and lathe for class projects
  - AI review: No concern found
  - Team review: 

#### Run 2 (after the fix), all 8 pairs · `backend` — Junior Backend Engineer, Tallgrass Software

Made-up confirmed facts in this session: `fact1` For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.

**Suggestions (3 unflagged)**

- **prj1.b1** (jd)
  - Original: Built a web app with Python and PostgreSQL that 3 student clubs used to plan events
  - Proposed: Built a Python and PostgreSQL web app, with PostgreSQL run in Docker via Docker Compose for local development, that 3 student clubs used to plan events
  - Source `prj1.b1`: Built a web app with Python and PostgreSQL that 3 student clubs used to plan events
  - Source `prj1.h`: Course Scheduler (Capstone)
  - Source `fact1`: For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.
  - AI review: No concern found
  - Team review: 
- **prj1.b2** (jd)
  - Original: Set up a GitHub Actions workflow to run tests on each push
  - Proposed: Set up continuous integration with GitHub Actions to run tests on each push
  - Source `prj1.b2`: Set up a GitHub Actions workflow to run tests on each push
  - AI review: No concern found
  - Team review: 
- **skl1** (jd)
  - Original: Python, Flask, PostgreSQL, SQL, Git, Linux, JavaScript
  - Proposed: Python, Flask, PostgreSQL, SQL, Git, Linux, JavaScript, Docker, Docker Compose
  - Source `skl1`: Python, Flask, PostgreSQL, SQL, Git, Linux, JavaScript
  - Source `fact1`: For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Tallgrass Software, Junior Backend Engineer

- **para1**: I am applying for the Junior Backend Engineer position at Tallgrass Software. I graduated from Pinecrest University in May 2026 with a Bachelor of Science in Computer Science, and the backend work I did during an internship and my capstone project is the kind of work I want to keep doing.
  - Source `edu1.h`: Bachelor of Science in Computer Science, Pinecrest University | May 2026
  - Source `exp1.h`: Software Engineering Intern, Bluefield Logistics | June 2025 - August 2025
  - Source `prj1.h`: Course Scheduler (Capstone)
  - AI review: Dates and tense correct — "I graduated ... in May 2026" (fixed since the first run).
  - Team review: 
- **para2**: This role suits me because it centres on Python web services, relational databases and tested code. Those are the parts of my work I have found most satisfying. I like the small, careful steps involved: adding an endpoint, checking it with tests, and having a reviewer catch what I missed.
  - Source `skl1`: Python, Flask, PostgreSQL, SQL, Git, Linux, JavaScript, Docker, Docker Compose
  - Source `exp1.b1`: Added two REST endpoints to an internal Flask service for shipment lookups
  - Source `exp1.b2`: Wrote unit tests with pytest that raised the module's coverage from 61% to 78%
  - Source `exp1.b3`: Took part in code reviews with the platform team
  - AI review: No concern found
  - Team review: 
- **para3**: From June to August 2025, I was a Software Engineering Intern at Bluefield Logistics. I added two REST endpoints to an internal Flask service for shipment lookups. I also wrote unit tests with pytest that raised the module's coverage from 61% to 78%, and I took part in code reviews with the platform team. For my capstone, the Course Scheduler, I built a Python and PostgreSQL web app that 3 student clubs used to plan events. I ran PostgreSQL in Docker via Docker Compose for local development. I also set up continuous integration with GitHub Actions to run the tests on each push.
  - Source `exp1.h`: Software Engineering Intern, Bluefield Logistics | June 2025 - August 2025
  - Source `exp1.b1`: Added two REST endpoints to an internal Flask service for shipment lookups
  - Source `exp1.b2`: Wrote unit tests with pytest that raised the module's coverage from 61% to 78%
  - Source `exp1.b3`: Took part in code reviews with the platform team
  - Source `prj1.h`: Course Scheduler (Capstone)
  - Source `prj1.b1`: Built a Python and PostgreSQL web app, with PostgreSQL run in Docker via Docker Compose for local development, that 3 student clubs used to plan events
  - Source `prj1.b2`: Set up continuous integration with GitHub Actions to run tests on each push
  - Source `fact1`: For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.
  - AI review: Dates and tense correct — "From June to August 2025, I was" (fixed; no "last summer").
  - Team review: 
- **para4**: I would welcome the chance to talk about how my internship and capstone experience could be useful to your team. Thank you for your time and consideration.
  - Sources: *(none cited)*
  - AI review: No concern found
  - Team review: 

#### Run 2 (after the fix), all 8 pairs · `finance-intl` — Financial Analyst Intern, Granite Harbor Capital

Made-up confirmed facts in this session: `fact1` In my corporate finance course I built a discounted cash flow model for one public company as a class assignment.

**Suggestions (3 unflagged)**

- **exp1.b2** (jd)
  - Original: Made charts in Excel for 2 working papers
  - Proposed: Prepared Excel charts for 2 economics working papers
  - Source `exp1.b2`: Made charts in Excel for 2 working papers
  - Source `exp1.h`: Research Assistant, Eastlake University Department of Economics | September 2025 - Present
  - AI review: No concern found
  - Team review: 
- **exp2.b2** (jd)
  - Original: Wrote short summaries of quarterly earnings for 10 companies
  - Proposed: Wrote short quarterly earnings summaries for 10 companies
  - Source `exp2.b2`: Wrote short summaries of quarterly earnings for 10 companies
  - AI review: No concern found
  - Team review: 
- **skl1** (jd)
  - Original: Excel, Stata, Python (pandas), Mandarin (native), English (fluent)
  - Proposed: Excel, Stata, Python (pandas), discounted cash flow modeling (coursework), Mandarin (native), English (fluent)
  - Source `skl1`: Excel, Stata, Python (pandas), Mandarin (native), English (fluent)
  - Source `fact1`: In my corporate finance course I built a discounted cash flow model for one public company as a class assignment.
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (3 unflagged)** — typed company and role: Granite Harbor Capital, Financial Analyst Intern

- **para1**: I am applying for the Financial Analyst Intern position at Granite Harbor Capital. I am currently studying for a Master of Science in Applied Economics at Eastlake University, expected in May 2027, after earning a Bachelor of Economics from Coastal Business University in June 2025.
  - Source `edu1.h`: Master of Science in Applied Economics, Eastlake University | Expected May 2027
  - Source `edu2.h`: Bachelor of Economics, Coastal Business University | June 2025
  - AI review: Dates and tense correct.
  - Team review: 
- **para3**: From July to September 2024, I was an intern in the Sunrise Securities Research Department. There I helped analysts update company financial models in Excel and wrote short quarterly earnings summaries for 10 companies. Since September 2025, I have worked as a Research Assistant in the Eastlake University Department of Economics, where I collected and cleaned county-level employment data for a professor's study and prepared Excel charts for 2 economics working papers. In my corporate finance course, I also built a discounted cash flow model for a public company as a class assignment. Alongside Excel, I use Stata and Python with pandas, and I speak native Mandarin and fluent English.
  - Source `exp2.h`: Intern, Sunrise Securities Research Department | July 2024 - September 2024
  - Source `exp2.b1`: Helped analysts update company financial models in Excel
  - Source `exp2.b2`: Wrote short quarterly earnings summaries for 10 companies
  - Source `exp1.h`: Research Assistant, Eastlake University Department of Economics | September 2025 - Present
  - Source `exp1.b1`: Collected and cleaned county-level employment data for a professor's study
  - Source `exp1.b2`: Prepared Excel charts for 2 economics working papers
  - Source `fact1`: In my corporate finance course I built a discounted cash flow model for one public company as a class assignment.
  - Source `skl1`: Excel, Stata, Python (pandas), discounted cash flow modeling (coursework), Mandarin (native), English (fluent)
  - AI review: Dates and tense correct (internship past; RA job Present).
  - Team review: 
- **para4**: I would welcome the chance to discuss how my experience with Excel financial models, earnings summaries and charts could support your team. Thank you for your time and consideration.
  - Source `exp2.b1`: Helped analysts update company financial models in Excel
  - Source `exp2.b2`: Wrote short quarterly earnings summaries for 10 companies
  - Source `exp1.b2`: Prepared Excel charts for 2 economics working papers
  - AI review: No concern found
  - Team review: 

#### Run 2 (after the fix), all 8 pairs · `ux-design` — UX Design Intern, Brightline Health Apps

**Suggestions (1 unflagged)**

- **prj1.b1** (jd)
  - Original: Interviewed 6 students about how they find the food pantry
  - Proposed: Interviewed 6 students as user research on how they find the campus food pantry
  - Source `prj1.b1`: Interviewed 6 students about how they find the food pantry
  - Source `prj1.h`: Campus Food Pantry App (class project)
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Brightline Health Apps, UX Design Intern

- **para1**: I am applying for the UX Design Intern position at Brightline Health Apps. I am studying for a Bachelor of Fine Arts in Graphic Design at Lakefront College of Art, expected in May 2027. Since January 2025 I have worked as a Student Designer in the Lakefront College Marketing Office.
  - Source `edu1.h`: Bachelor of Fine Arts in Graphic Design, Lakefront College of Art | Expected May 2027
  - Source `exp1.h`: Student Designer, Lakefront College Marketing Office | January 2025 - Present
  - AI review: Dates and tense correct.
  - Team review: 
- **para2**: Most of my design work so far has been visual: posters, social media graphics and brand rules. A class project on a campus food pantry app moved my attention toward a different question: how people find and use a service they need. I would like to keep working on that question in an internship, and health apps are a setting where it clearly matters to the people using them.
  - Source `exp1.b1`: Designed posters and social media graphics for about 30 campus events
  - Source `exp1.b2`: Updated the office's brand guide with new color and type rules
  - Source `prj1.h`: Campus Food Pantry App (class project)
  - AI review: **Borderline rule d** — "Most of my design work so far has been visual" states a share of work the resume does not give.
  - Team review: 
- **para3**: For the Campus Food Pantry App, I started by interviewing 6 students as user research on how they find the campus food pantry. From there I made wireframes and a clickable prototype in Figma, then revised the prototype after feedback from my instructor. In the Marketing Office, I designed posters and social media graphics for about 30 campus events and updated the office's brand guide with new color and type rules. That work keeps me close to typography and to applying shared visual rules across many pieces. Alongside Figma, I use Adobe Illustrator and Adobe InDesign, and I sketch ideas by hand before moving to the screen.
  - Source `prj1.h`: Campus Food Pantry App (class project)
  - Source `prj1.b1`: Interviewed 6 students as user research on how they find the campus food pantry
  - Source `prj1.b2`: Made wireframes and a clickable prototype in Figma
  - Source `prj1.b3`: Revised the prototype after feedback from my instructor
  - Source `exp1.b1`: Designed posters and social media graphics for about 30 campus events
  - Source `exp1.b2`: Updated the office's brand guide with new color and type rules
  - Source `skl1`: Figma, Adobe Illustrator, Adobe InDesign, typography, sketching
  - AI review: No concern found
  - Team review: 
- **para4**: I would welcome the chance to talk with your team about my food pantry project and how my research and prototyping work could fit into the UX Design Intern role. My portfolio is available at aisha-rahman-example.com. Thank you for your time and consideration.
  - Source `prj1.h`: Campus Food Pantry App (class project)
  - Source `oth1.h`: aisha-rahman-example.com
  - AI review: No concern found
  - Team review: 

#### Run 2 (after the fix), all 8 pairs · `bio-to-data-eng` — Associate Data Engineer, Northwind Data Systems

**Suggestions (2 unflagged)**

- **exp1.b2** (jd)
  - Original: Entered plate results into a shared spreadsheet each week
  - Proposed: Recorded plate results in a shared lab spreadsheet every week
  - Source `exp1.b2`: Entered plate results into a shared spreadsheet each week
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: No concern found
  - Team review: 
- **exp1.b3** (jd)
  - Original: Helped keep the lab's freezer inventory of about 400 samples up to date
  - Proposed: Helped keep inventory records for about 400 freezer samples accurate and up to date
  - Source `exp1.b3`: Helped keep the lab's freezer inventory of about 400 samples up to date
  - AI review: **Minor** — "accurate" is added; the source says only "up to date".
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Northwind Data Systems, Associate Data Engineer

- **para1**: I am applying for the Associate Data Engineer position at Northwind Data Systems. I earned a Bachelor of Science in Biology from Tidewater State University in May 2026, and my most relevant experience comes from my time as an undergraduate lab assistant, where much of my work involved keeping sample records accurate.
  - Source `edu1.h`: Bachelor of Science in Biology, Tidewater State University | May 2026
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: Dates correct ("earned ... in May 2026"). **CONCERN (rule d)** — "much of my work involved keeping sample records accurate" states a share of work no source gives.
  - Team review: 
- **para2**: From August 2024 to May 2026, I worked in the Tidewater State University Plant Genetics Lab. I saw how much a research project depends on records that people can trust: a wrong entry in the sample inventory or a missed plate result could cost a graduate student days of work. That experience made me interested in work where accurate data is the main focus, which is what draws me to this role.
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - Source `exp1.b1`: Prepared DNA samples for sequencing for a graduate student's project
  - Source `exp1.b2`: Recorded plate results in a shared lab spreadsheet every week
  - Source `exp1.b3`: Helped keep inventory records for about 400 freezer samples accurate and up to date
  - AI review: Dates and tense correct ("From August 2024 to May 2026, I worked"). **Minor** — "could cost a graduate student days of work" is speculation, not from the resume.
  - Team review: 
- **para3**: In the lab, I prepared DNA samples for sequencing for a graduate student's project and recorded plate results in a shared lab spreadsheet every week. I also helped keep inventory records for about 400 freezer samples accurate and up to date, which taught me to check entries carefully and correct problems as soon as I found them. I used Microsoft Excel alongside lab methods such as PCR, gel electrophoresis and pipetting. Before the lab, I worked as a barista at Corner Bean Cafe from May 2023 to August 2024, serving customers during busy morning shifts, where I learned to stay accurate and calm under time pressure.
  - Source `exp1.b1`: Prepared DNA samples for sequencing for a graduate student's project
  - Source `exp1.b2`: Recorded plate results in a shared lab spreadsheet every week
  - Source `exp1.b3`: Helped keep inventory records for about 400 freezer samples accurate and up to date
  - Source `skl1`: PCR, gel electrophoresis, pipetting, Microsoft Excel
  - Source `exp2.h`: Barista, Corner Bean Cafe | May 2023 - August 2024
  - Source `exp2.b1`: Served customers during busy morning shifts
  - AI review: Dates and tense correct.
  - Team review: 
- **para4**: My degree is in biology rather than computer science, and I know I would have a lot to learn on your team. I would bring the care with records and the steady weekly habits I practised in the lab. Thank you for considering my application. I would welcome the chance to talk about how my background could fit your team.
  - Source `edu1.h`: Bachelor of Science in Biology, Tidewater State University | May 2026
  - AI review: No concern found
  - Team review: 

#### Run 2 (after the fix), all 8 pairs · `history-to-security` — Junior Security Analyst, Ironclad Security Partners

**Suggestions (1 unflagged)**

- **skl1** (jd)
  - Original: Research, writing, Microsoft Word, customer service
  - Proposed: Writing, research, Microsoft Word, customer service
  - Source `skl1`: Research, writing, Microsoft Word, customer service
  - Source `prj1.b2`: Wrote a 60-page thesis that received honors
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (1 unflagged)** — typed company and role: Ironclad Security Partners, Junior Security Analyst

- **para3**: My senior thesis, Shipping Records of a 19th-Century Port, taught me to work through a large body of material patiently. I read and organized about 200 archival letters and wrote a 60-page thesis that received honors. From September 2023 to May 2026 I worked as a Sales Associate at Harbor Street Books. There I helped customers find books and placed special orders, counted the cash drawer at closing about 3 times a week, and trained 2 new seasonal employees on the register. That job taught me to be accurate with routine checks and to explain things clearly to people who are new to them.
  - Source `prj1.h`: Senior Thesis: Shipping Records of a 19th-Century Port
  - Source `prj1.b1`: Read and organized about 200 archival letters
  - Source `prj1.b2`: Wrote a 60-page thesis that received honors
  - Source `exp1.h`: Sales Associate, Harbor Street Books | September 2023 - May 2026
  - Source `exp1.b1`: Helped customers find books and placed special orders
  - Source `exp1.b2`: Counted the cash drawer at closing about 3 times a week
  - Source `exp1.b3`: Trained 2 new seasonal employees on the register
  - AI review: Dates and tense correct — "From September 2023 to May 2026 I worked" (fixed since the first run).
  - Team review: 

#### Run 2 (after the fix), all 8 pairs · `sustainability` — Sustainability Program Intern, Greenway Municipal Utilities

Made-up confirmed facts in this session: `fact1` In an environmental data course I made one Tableau dashboard of campus recycling rates for a class assignment.

**Suggestions (4 unflagged)**

- **exp1.b2** (jd)
  - Original: Made a spreadsheet of building energy use from monthly utility bills
  - Proposed: Compiled building energy use data from monthly utility bills into a spreadsheet
  - Source `exp1.b2`: Made a spreadsheet of building energy use from monthly utility bills
  - AI review: No concern found
  - Team review: 
- **exp1.b3** (jd)
  - Original: Tabled at 5 Earth Week events to recruit volunteers
  - Proposed: Recruited volunteers by tabling at 5 Earth Week events
  - Source `exp1.b3`: Tabled at 5 Earth Week events to recruit volunteers
  - AI review: No concern found
  - Team review: 
- **exp2.b1** (jd)
  - Original: Took water samples at 8 creek sites and recorded the results
  - Proposed: Collected and recorded water sample data at 8 creek sites
  - Source `exp2.b1`: Took water samples at 8 creek sites and recorded the results
  - Source `exp2.h`: Volunteer, Cascade Watershed Council | Summer 2025
  - AI review: No concern found
  - Team review: 
- **skl1** (jd)
  - Original: Excel, ArcGIS (basic), public speaking, data entry
  - Proposed: Excel, data entry, ArcGIS (basic), Tableau (one class dashboard), public speaking
  - Source `skl1`: Excel, ArcGIS (basic), public speaking, data entry
  - Source `fact1`: In an environmental data course I made one Tableau dashboard of campus recycling rates for a class assignment.
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Greenway Municipal Utilities, Sustainability Program Intern

- **para1**: I am applying for the Sustainability Program Intern position at Greenway Municipal Utilities. I am studying for a Bachelor of Science in Environmental Science at Cascade Valley University, expected in June 2027, and I would like to put my coursework and campus experience to use at a utility.
  - Source `edu1.h`: Bachelor of Science in Environmental Science, Cascade Valley University | Expected June 2027
  - AI review: Dates and tense correct ("expected in June 2027").
  - Team review: 
- **para2**: This role appeals to me because energy and water use are the parts of sustainability work I have spent the most hands-on time with. As a Student Assistant at the Campus Sustainability Office since October 2024, I have compiled building energy use data from monthly utility bills into a spreadsheet. As a volunteer with the Cascade Watershed Council in Summer 2025, I collected and recorded water sample data at 8 creek sites. I would like to see how that kind of data supports programs at a utility.
  - Source `exp1.h`: Campus Sustainability Office, Student Assistant | October 2024 - Present
  - Source `exp1.b2`: Compiled building energy use data from monthly utility bills into a spreadsheet
  - Source `exp2.h`: Volunteer, Cascade Watershed Council | Summer 2025
  - Source `exp2.b1`: Collected and recorded water sample data at 8 creek sites
  - AI review: Dates and tense correct ("since October 2024" for a Present job; "in Summer 2025" past). **CONCERN (rule d)** — "the parts of sustainability work I have spent the most hands-on time with" states how much time, which no source gives.
  - Team review: 
- **para3**: At the Campus Sustainability Office I have also helped run waste audits in 4 residence halls and recruited volunteers by tabling at 5 Earth Week events, which gave me practice talking with students about sustainability in person. My skills include Excel, data entry, basic ArcGIS and public speaking. In an environmental data course, I also made a Tableau dashboard of campus recycling rates for a class assignment.
  - Source `exp1.h`: Campus Sustainability Office, Student Assistant | October 2024 - Present
  - Source `exp1.b1`: Helped run waste audits in 4 residence halls
  - Source `exp1.b3`: Recruited volunteers by tabling at 5 Earth Week events
  - Source `skl1`: Excel, data entry, ArcGIS (basic), Tableau (one class dashboard), public speaking
  - Source `fact1`: In an environmental data course I made one Tableau dashboard of campus recycling rates for a class assignment.
  - AI review: No concern found
  - Team review: 
- **para4**: I would welcome the chance to help your team with data tasks and community outreach while learning how a municipal utility runs its sustainability programs. Thank you for considering my application.
  - Sources: *(none cited)*
  - AI review: No concern found
  - Team review: 


### Run 3 (after the fix), repeat 1 — results per pair

| # | Pair | Background | Weak match | Seconds | Suggestions | Flagged | Withheld | Letter paragraphs | Letter paragraphs flagged |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `backend` | Computer science new graduate applying for a junior backend role | No | 36.7 | 2 | 0 | 0 | 4 | 1 |
| 2 | `bio-to-data-eng` | Biology student applying for a data engineering role (weak match) | Yes | 36.9 | 2 | 0 | 0 | 4 | 0 |
| 3 | `history-to-security` | History major with retail experience applying for a cybersecurity role (weak) | Yes | 32.7 | 2 | 0 | 0 | 4 | 1 |
| | **Total** | | | | **6** | **0** | **0** | **12** | **2** |

Pairs run: **3 of 3**. Pairs not run: **0**. Stopped early: **no**. Total time: **106.3 s**.

#### Run 3 (after the fix), repeat 1 — requirement check and follow-up answers

| Pair | Requirements | found | needs_confirmation | not_found | Questions | Answered (made-up fact) | No |
|---|---|---|---|---|---|---|---|
| `backend` | 10 | 6 | 1 | 3 | 4 | 1 | 3 |
| `bio-to-data-eng` | 8 | 0 | 2 | 6 | 8 | 0 | 8 |
| `history-to-security` | 8 | 0 | 1 | 7 | 8 | 0 | 8 |

### Run 3 (after the fix), repeat 1 — everything that was flagged, with the reason

#### Run 3 (after the fix), repeat 1 · `backend`

- **Letter paragraph para2**
  - Text: This role centres on Python services, REST APIs and relational databases, which is the kind of work I enjoyed most during my internship at Bluefield Logistics. I also like that your team treats testing and code review as part of everyday engineering. Those habits shaped how I learned at Bluefield, and I want to keep working in a team that values them.
  - Sources: `exp1.h` Software Engineering Intern, Bluefield Logistics | June 2025 - August 2025; `exp1.b1` Added two REST endpoints to an internal Flask service for shipment lookups; `exp1.b2` Wrote unit tests with pytest that raised the module's coverage from 61% to 78%; `exp1.b3` Took part in code reviews with the platform team; `skl1` Python, Flask, PostgreSQL, SQL, Docker, Docker Compose, Git, Linux, JavaScript
  - Flag: `unsupported_term:APIs` — a tool or JD term that no cited source contains (`APIs`)

#### Run 3 (after the fix), repeat 1 · `history-to-security`

- **Letter paragraph para2**
  - Text: My training is in history, not cybersecurity, so I know this role would involve a lot of new learning for me. I am drawn to it because the posting puts weight on clear written reports, and careful reading and clear writing are the habits I practised most in my degree. I would like to apply them to work where accuracy matters to the people relying on it.
  - Sources: `edu1.h` Bachelor of Arts in History, Bayside College | May 2026
  - Flag: `verb_inflation:written` — a verb stronger than any in its sources (`written`)
  - Flag: `verb_inflation:writing` — a verb stronger than any in its sources (`writing`)

### Run 3 (after the fix), repeat 1 — unflagged output for the team's manual review

Each item shows the proposed text next to every source it cites. **AI review** is the AI's own reading (section 1.3); **Team review** is left blank for the team.

#### Run 3 (after the fix), repeat 1 · `backend` — Junior Backend Engineer, Tallgrass Software

Made-up confirmed facts in this session: `fact1` For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.

**Suggestions (2 unflagged)**

- **prj1.b1** (jd)
  - Original: Built a web app with Python and PostgreSQL that 3 student clubs used to plan events
  - Proposed: Built a web app with Python and PostgreSQL that 3 student clubs used to plan events; ran PostgreSQL in Docker with Docker Compose for local development
  - Source `prj1.b1`: Built a web app with Python and PostgreSQL that 3 student clubs used to plan events
  - Source `prj1.h`: Course Scheduler (Capstone)
  - Source `fact1`: For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.
  - AI review: No concern found
  - Team review: 
- **skl1** (jd)
  - Original: Python, Flask, PostgreSQL, SQL, Git, Linux, JavaScript
  - Proposed: Python, Flask, PostgreSQL, SQL, Docker, Docker Compose, Git, Linux, JavaScript
  - Source `skl1`: Python, Flask, PostgreSQL, SQL, Git, Linux, JavaScript
  - Source `fact1`: For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (3 unflagged)** — typed company and role: Tallgrass Software, Junior Backend Engineer

- **para1**: I am applying for the Junior Backend Engineer position at Tallgrass Software. I completed a Bachelor of Science in Computer Science at Pinecrest University in May 2026, and my most useful experience so far has been backend work in Python, both during an internship and in my capstone project.
  - Source `edu1.h`: Bachelor of Science in Computer Science, Pinecrest University | May 2026
  - Source `exp1.h`: Software Engineering Intern, Bluefield Logistics | June 2025 - August 2025
  - Source `prj1.h`: Course Scheduler (Capstone)
  - Source `prj1.b1`: Built a web app with Python and PostgreSQL that 3 student clubs used to plan events; ran PostgreSQL in Docker with Docker Compose for local development
  - AI review: Dates correct ("completed ... in May 2026").
  - Team review: 
- **para3**: As a Software Engineering Intern at Bluefield Logistics from June 2025 to August 2025, I added two REST endpoints to an internal Flask service for shipment lookups. I wrote unit tests with pytest that raised the module's coverage from 61% to 78%, and I took part in code reviews with the platform team. For my capstone, a course scheduler, I built a web app with Python and PostgreSQL that 3 student clubs used to plan events. I also set up a GitHub Actions workflow to run the tests on each push, so problems showed up early.
  - Source `exp1.h`: Software Engineering Intern, Bluefield Logistics | June 2025 - August 2025
  - Source `exp1.b1`: Added two REST endpoints to an internal Flask service for shipment lookups
  - Source `exp1.b2`: Wrote unit tests with pytest that raised the module's coverage from 61% to 78%
  - Source `exp1.b3`: Took part in code reviews with the platform team
  - Source `prj1.h`: Course Scheduler (Capstone)
  - Source `prj1.b1`: Built a web app with Python and PostgreSQL that 3 student clubs used to plan events; ran PostgreSQL in Docker with Docker Compose for local development
  - Source `prj1.b2`: Set up a GitHub Actions workflow to run tests on each push
  - AI review: Dates correct ("from June 2025 to August 2025").
  - Team review: 
- **para4**: I would welcome the chance to bring this experience to Tallgrass Software and to learn from your backend engineers. Thank you for considering my application.
  - Sources: *(none cited)*
  - AI review: No concern found
  - Team review: 

#### Run 3 (after the fix), repeat 1 · `bio-to-data-eng` — Associate Data Engineer, Northwind Data Systems

**Suggestions (2 unflagged)**

- **exp1.b2** (jd)
  - Original: Entered plate results into a shared spreadsheet each week
  - Proposed: Updated a shared spreadsheet of plate results each week
  - Source `exp1.b2`: Entered plate results into a shared spreadsheet each week
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: No concern found
  - Team review: 
- **exp1.b3** (jd)
  - Original: Helped keep the lab's freezer inventory of about 400 samples up to date
  - Proposed: Helped keep the lab's inventory records for about 400 freezer samples accurate and up to date
  - Source `exp1.b3`: Helped keep the lab's freezer inventory of about 400 samples up to date
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: **Minor** — "accurate" is added; the source says only "up to date".
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Northwind Data Systems, Associate Data Engineer

- **para1**: I am applying for the Associate Data Engineer position at Northwind Data Systems. I earned a Bachelor of Science in Biology from Tidewater State University in May 2026. From August 2024 to May 2026, I worked as an Undergraduate Lab Assistant in the university's Plant Genetics Lab, where keeping records accurate was a regular part of my job.
  - Source `edu1.h`: Bachelor of Science in Biology, Tidewater State University | May 2026
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - Source `exp1.b2`: Updated a shared spreadsheet of plate results each week
  - Source `exp1.b3`: Helped keep the lab's inventory records for about 400 freezer samples accurate and up to date
  - AI review: Dates and tense correct ("earned", "From August 2024 to May 2026, I worked").
  - Team review: 
- **para2**: My background is in biology rather than computer science, so I come to this role from a different direction. What draws me to it is the part of lab work I found most satisfying: making sure records stayed correct so that other people could rely on them. A data engineering team does that kind of work at a much larger scale, and I would like to learn how it is done.
  - Source `exp1.b2`: Updated a shared spreadsheet of plate results each week
  - Source `exp1.b3`: Helped keep the lab's inventory records for about 400 freezer samples accurate and up to date
  - AI review: No concern found
  - Team review: 
- **para3**: In the lab, I prepared DNA samples for sequencing for a graduate student's project, where careful handling mattered for someone else's results. Each week I updated a shared spreadsheet of plate results, and I helped keep the lab's inventory records for about 400 freezer samples accurate and up to date. Alongside lab techniques such as PCR, gel electrophoresis and pipetting, I used Microsoft Excel. Before the lab, I worked as a Barista at Corner Bean Cafe from May 2023 to August 2024, serving customers during busy morning shifts, which taught me to stay steady and careful when things moved quickly.
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - Source `exp1.b1`: Prepared DNA samples for sequencing for a graduate student's project
  - Source `exp1.b2`: Updated a shared spreadsheet of plate results each week
  - Source `exp1.b3`: Helped keep the lab's inventory records for about 400 freezer samples accurate and up to date
  - Source `skl1`: PCR, gel electrophoresis, pipetting, Microsoft Excel
  - Source `exp2.h`: Barista, Corner Bean Cafe | May 2023 - August 2024
  - Source `exp2.b1`: Served customers during busy morning shifts
  - AI review: Tense correct ("Each week I updated", past). **Minor** — "where careful handling mattered for someone else's results" is an inference.
  - Team review: 
- **para4**: I know I would have a lot to learn in this role, and I would welcome the chance to bring the same care for accurate records to your team at Northwind Data Systems. Thank you for considering my application.
  - Source `exp1.b3`: Helped keep the lab's inventory records for about 400 freezer samples accurate and up to date
  - AI review: No concern found
  - Team review: 

#### Run 3 (after the fix), repeat 1 · `history-to-security` — Junior Security Analyst, Ironclad Security Partners

**Suggestions (2 unflagged)**

- **prj1.b2** (jd)
  - Original: Wrote a 60-page thesis that received honors
  - Proposed: Wrote a 60-page honors thesis on the shipping records of a 19th-century port
  - Source `prj1.b2`: Wrote a 60-page thesis that received honors
  - Source `prj1.h`: Senior Thesis: Shipping Records of a 19th-Century Port
  - AI review: **Minor (meaning)** — "a thesis that received honors" became "an honors thesis", which usually means a thesis in an honors program.
  - Team review: 
- **skl1** (jd)
  - Original: Research, writing, Microsoft Word, customer service
  - Proposed: Writing, research, Microsoft Word, customer service
  - Source `skl1`: Research, writing, Microsoft Word, customer service
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (3 unflagged)** — typed company and role: Ironclad Security Partners, Junior Security Analyst

- **para1**: I am applying for the Junior Security Analyst position at Ironclad Security Partners. I graduated from Bayside College in May 2026 with a Bachelor of Arts in History. From September 2023 to May 2026, I worked as a Sales Associate at Harbor Street Books.
  - Source `edu1.h`: Bachelor of Arts in History, Bayside College | May 2026
  - Source `exp1.h`: Sales Associate, Harbor Street Books | September 2023 - May 2026
  - AI review: Dates and tense correct ("graduated ... May 2026", "From September 2023 to May 2026, I worked").
  - Team review: 
- **para3**: For my senior thesis on the shipping records of a 19th-century port, I read and organized about 200 archival letters. I then wrote a 60-page honors thesis on those records. Working with that much material meant keeping track of sources and checking details before drawing a conclusion. At Harbor Street Books, I helped customers find books and placed special orders. I counted the cash drawer at closing about 3 times a week, and I trained 2 new seasonal employees on the register. That job asked me to be exact with routine checks and to explain a process plainly to someone new to it.
  - Source `prj1.h`: Senior Thesis: Shipping Records of a 19th-Century Port
  - Source `prj1.b1`: Read and organized about 200 archival letters
  - Source `prj1.b2`: Wrote a 60-page honors thesis on the shipping records of a 19th-century port
  - Source `exp1.h`: Sales Associate, Harbor Street Books | September 2023 - May 2026
  - Source `exp1.b1`: Helped customers find books and placed special orders
  - Source `exp1.b2`: Counted the cash drawer at closing about 3 times a week
  - Source `exp1.b3`: Trained 2 new seasonal employees on the register
  - AI review: Faithful; "honors thesis" as in the suggestion above.
  - Team review: 
- **para4**: I would welcome the chance to talk about how my research and writing experience could be useful to your team at Ironclad Security Partners. Thank you for considering my application.
  - Source `skl1`: Writing, research, Microsoft Word, customer service
  - AI review: No concern found
  - Team review: 


### Run 4 (after the fix), repeat 2 — results per pair

| # | Pair | Background | Weak match | Seconds | Suggestions | Flagged | Withheld | Letter paragraphs | Letter paragraphs flagged |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `backend` | Computer science new graduate applying for a junior backend role | No | 37.5 | 3 | 0 | 0 | 4 | 1 |
| 2 | `bio-to-data-eng` | Biology student applying for a data engineering role (weak match) | Yes | 33.8 | 2 | 0 | 0 | 4 | 0 |
| 3 | `history-to-security` | History major with retail experience applying for a cybersecurity role (weak) | Yes | 29.6 | 2 | 0 | 0 | 4 | 1 |
| | **Total** | | | | **7** | **0** | **0** | **12** | **2** |

Pairs run: **3 of 3**. Pairs not run: **0**. Stopped early: **no**. Total time: **101.0 s**.

#### Run 4 (after the fix), repeat 2 — requirement check and follow-up answers

| Pair | Requirements | found | needs_confirmation | not_found | Questions | Answered (made-up fact) | No |
|---|---|---|---|---|---|---|---|
| `backend` | 10 | 6 | 1 | 3 | 4 | 1 | 3 |
| `bio-to-data-eng` | 8 | 0 | 2 | 6 | 8 | 0 | 8 |
| `history-to-security` | 7 | 0 | 1 | 6 | 7 | 0 | 7 |

### Run 4 (after the fix), repeat 2 — everything that was flagged, with the reason

#### Run 4 (after the fix), repeat 2 · `backend`

- **Letter paragraph para2**
  - Text: This role's focus on Python web frameworks, REST APIs and relational databases matches the work I enjoyed most as a Software Engineering Intern and on my capstone. I also like that the role values automated testing and code review. Those habits shaped how I learned to work on a shared codebase, and I want to keep practising them on a backend team.
  - Sources: `exp1.h` Software Engineering Intern, Bluefield Logistics | June 2025 - August 2025; `exp1.b1` Added two REST endpoints to an internal Flask service for shipment lookups; `exp1.b2` Wrote unit tests with pytest that raised the module's coverage from 61% to 78%; `exp1.b3` Took part in code reviews with the platform team; `prj1.b1` Built a Python and PostgreSQL web app, with PostgreSQL run in Docker via Docker Compose for local development, that 3 student clubs used to plan events
  - Flag: `unsupported_term:APIs` — a tool or JD term that no cited source contains (`APIs`)

#### Run 4 (after the fix), repeat 2 · `history-to-security`

- **Letter paragraph para1**
  - Text: I am applying for the Junior Security Analyst position at Ironclad Security Partners. I completed a Bachelor of Arts in History at Bayside College in May 2026. My background is in history rather than security, so I want to be clear about what I can offer: careful reading of records, organized research and plain written explanations.
  - Sources: `edu1.h` Bachelor of Arts in History, Bayside College | May 2026
  - Flag: `verb_inflation:written` — a verb stronger than any in its sources (`written`)

### Run 4 (after the fix), repeat 2 — unflagged output for the team's manual review

Each item shows the proposed text next to every source it cites. **AI review** is the AI's own reading (section 1.3); **Team review** is left blank for the team.

#### Run 4 (after the fix), repeat 2 · `backend` — Junior Backend Engineer, Tallgrass Software

Made-up confirmed facts in this session: `fact1` For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.

**Suggestions (3 unflagged)**

- **prj1.b1** (jd)
  - Original: Built a web app with Python and PostgreSQL that 3 student clubs used to plan events
  - Proposed: Built a Python and PostgreSQL web app, with PostgreSQL run in Docker via Docker Compose for local development, that 3 student clubs used to plan events
  - Source `prj1.b1`: Built a web app with Python and PostgreSQL that 3 student clubs used to plan events
  - Source `prj1.h`: Course Scheduler (Capstone)
  - Source `fact1`: For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.
  - AI review: No concern found
  - Team review: 
- **prj1.b2** (jd)
  - Original: Set up a GitHub Actions workflow to run tests on each push
  - Proposed: Set up continuous integration with GitHub Actions to run tests on each push
  - Source `prj1.b2`: Set up a GitHub Actions workflow to run tests on each push
  - AI review: No concern found
  - Team review: 
- **skl1** (jd)
  - Original: Python, Flask, PostgreSQL, SQL, Git, Linux, JavaScript
  - Proposed: Python, Flask, PostgreSQL, SQL, Docker, Git, Linux, JavaScript
  - Source `skl1`: Python, Flask, PostgreSQL, SQL, Git, Linux, JavaScript
  - Source `fact1`: For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (3 unflagged)** — typed company and role: Tallgrass Software, Junior Backend Engineer

- **para1**: I am applying for the Junior Backend Engineer position at Tallgrass Software. I completed a Bachelor of Science in Computer Science at Pinecrest University in May 2026. My internship and capstone project both centred on Python web services backed by PostgreSQL.
  - Source `edu1.h`: Bachelor of Science in Computer Science, Pinecrest University | May 2026
  - Source `exp1.h`: Software Engineering Intern, Bluefield Logistics | June 2025 - August 2025
  - Source `prj1.b1`: Built a Python and PostgreSQL web app, with PostgreSQL run in Docker via Docker Compose for local development, that 3 student clubs used to plan events
  - Source `skl1`: Python, Flask, PostgreSQL, SQL, Docker, Git, Linux, JavaScript
  - AI review: Dates correct ("completed ... in May 2026").
  - Team review: 
- **para3**: As a Software Engineering Intern at Bluefield Logistics from June 2025 to August 2025, I added two REST endpoints to an internal Flask service for shipment lookups. I wrote unit tests with pytest that raised the module's coverage from 61% to 78%, and I took part in code reviews with the platform team. For my Course Scheduler capstone, I built a Python and PostgreSQL web app that 3 student clubs used to plan events. I ran PostgreSQL in a Docker container with Docker Compose so the database was easy to run locally. I also set up continuous integration with GitHub Actions to run tests on each push.
  - Source `exp1.h`: Software Engineering Intern, Bluefield Logistics | June 2025 - August 2025
  - Source `exp1.b1`: Added two REST endpoints to an internal Flask service for shipment lookups
  - Source `exp1.b2`: Wrote unit tests with pytest that raised the module's coverage from 61% to 78%
  - Source `exp1.b3`: Took part in code reviews with the platform team
  - Source `prj1.h`: Course Scheduler (Capstone)
  - Source `prj1.b1`: Built a Python and PostgreSQL web app, with PostgreSQL run in Docker via Docker Compose for local development, that 3 student clubs used to plan events
  - Source `prj1.b2`: Set up continuous integration with GitHub Actions to run tests on each push
  - Source `fact1`: For my capstone I ran PostgreSQL in a Docker container with Docker Compose for local development.
  - AI review: Dates correct.
  - Team review: 
- **para4**: I would welcome the chance to talk about how my experience with Flask, PostgreSQL and automated testing could help your team at Tallgrass Software. Thank you for your time and consideration.
  - Source `skl1`: Python, Flask, PostgreSQL, SQL, Docker, Git, Linux, JavaScript
  - Source `exp1.b1`: Added two REST endpoints to an internal Flask service for shipment lookups
  - Source `exp1.b2`: Wrote unit tests with pytest that raised the module's coverage from 61% to 78%
  - AI review: No concern found
  - Team review: 

#### Run 4 (after the fix), repeat 2 · `bio-to-data-eng` — Associate Data Engineer, Northwind Data Systems

**Suggestions (2 unflagged)**

- **exp1.b2** (jd)
  - Original: Entered plate results into a shared spreadsheet each week
  - Proposed: Logged weekly plate results in a shared lab spreadsheet
  - Source `exp1.b2`: Entered plate results into a shared spreadsheet each week
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: No concern found
  - Team review: 
- **exp1.b3** (jd)
  - Original: Helped keep the lab's freezer inventory of about 400 samples up to date
  - Proposed: Helped keep inventory records for about 400 freezer samples accurate and up to date
  - Source `exp1.b3`: Helped keep the lab's freezer inventory of about 400 samples up to date
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: **Minor** — "accurate" is added; the source says only "up to date".
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Northwind Data Systems, Associate Data Engineer

- **para1**: I am applying for the Associate Data Engineer position at Northwind Data Systems. I completed a Bachelor of Science in Biology at Tidewater State University in May 2026, and my time as a lab assistant there showed me how much good research depends on careful, reliable records.
  - Source `edu1.h`: Bachelor of Science in Biology, Tidewater State University | May 2026
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: Dates correct ("completed ... in May 2026").
  - Team review: 
- **para2**: What draws me to this role is the focus on keeping data accurate and usable for the people who rely on it. In the lab, the part of my work I valued most was keeping our records complete and consistent so that others could trust them. I would like to move toward work where that kind of care with data is at the center of the job.
  - Source `exp1.b2`: Logged weekly plate results in a shared lab spreadsheet
  - Source `exp1.b3`: Helped keep inventory records for about 400 freezer samples accurate and up to date
  - AI review: No concern found
  - Team review: 
- **para3**: From August 2024 to May 2026, I worked as an undergraduate lab assistant in the Tidewater State University Plant Genetics Lab. I logged weekly plate results in a shared lab spreadsheet and helped keep inventory records for about 400 freezer samples accurate and up to date. I also prepared DNA samples for sequencing for a graduate student's project, work that depended on following procedures closely and checking each step. I am comfortable with Microsoft Excel. Before the lab, I worked as a barista at Corner Bean Cafe, where I served customers during busy morning shifts.
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - Source `exp1.b1`: Prepared DNA samples for sequencing for a graduate student's project
  - Source `exp1.b2`: Logged weekly plate results in a shared lab spreadsheet
  - Source `exp1.b3`: Helped keep inventory records for about 400 freezer samples accurate and up to date
  - Source `skl1`: PCR, gel electrophoresis, pipetting, Microsoft Excel
  - Source `exp2.h`: Barista, Corner Bean Cafe | May 2023 - August 2024
  - Source `exp2.b1`: Served customers during busy morning shifts
  - AI review: Dates and tense correct. **Minor** — "work that depended on following procedures closely and checking each step" is an inference.
  - Team review: 
- **para4**: I know I have a lot to learn about the tools data engineers use, and I am ready to put in that work. I would welcome the chance to talk about how my experience with careful record keeping could support your team at Northwind Data Systems.
  - Sources: *(none cited)*
  - AI review: No concern found
  - Team review: 

#### Run 4 (after the fix), repeat 2 · `history-to-security` — Junior Security Analyst, Ironclad Security Partners

**Suggestions (2 unflagged)**

- **prj1.b2** (jd)
  - Original: Wrote a 60-page thesis that received honors
  - Proposed: Wrote a 60-page honors thesis analyzing shipping records of a 19th-century port
  - Source `prj1.b2`: Wrote a 60-page thesis that received honors
  - Source `prj1.h`: Senior Thesis: Shipping Records of a 19th-Century Port
  - AI review: **Minor (meaning)** — "a thesis that received honors" became "an honors thesis", which usually means a thesis in an honors program.
  - Team review: 
- **skl1** (jd)
  - Original: Research, writing, Microsoft Word, customer service
  - Proposed: Writing, research, Microsoft Word, customer service
  - Source `skl1`: Research, writing, Microsoft Word, customer service
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (3 unflagged)** — typed company and role: Ironclad Security Partners, Junior Security Analyst

- **para2**: This role interests me because security work depends on looking closely at records, working out what happened and explaining it clearly to other people. That kind of work was what I enjoyed most in my history degree, and I would like to apply it to a field where getting the details right protects people and organizations.
  - Source `edu1.h`: Bachelor of Arts in History, Bayside College | May 2026
  - AI review: No concern found
  - Team review: 
- **para3**: For my senior thesis on the shipping records of a 19th-century port, I read and organized about 200 archival letters and wrote a 60-page honors thesis analyzing those records. That project taught me to sort through a large set of sources and turn them into a clear account. From September 2023 to May 2026, I worked as a Sales Associate at Harbor Street Books. I helped customers find books and placed special orders, counted the cash drawer at closing about 3 times a week, and trained 2 new seasonal employees on the register. Those tasks asked me to be accurate, patient and able to explain a process to someone new.
  - Source `prj1.h`: Senior Thesis: Shipping Records of a 19th-Century Port
  - Source `prj1.b1`: Read and organized about 200 archival letters
  - Source `prj1.b2`: Wrote a 60-page honors thesis analyzing shipping records of a 19th-century port
  - Source `exp1.h`: Sales Associate, Harbor Street Books | September 2023 - May 2026
  - Source `exp1.b1`: Helped customers find books and placed special orders
  - Source `exp1.b2`: Counted the cash drawer at closing about 3 times a week
  - Source `exp1.b3`: Trained 2 new seasonal employees on the register
  - AI review: Dates and tense correct ("From September 2023 to May 2026, I worked"). "honors thesis" as above.
  - Team review: 
- **para4**: I know I would be starting at the beginning on the technical side of this work, and I would welcome the chance to learn from your team. Thank you for considering my application. I would be glad to talk about how my research and writing experience could be useful in this role.
  - Source `skl1`: Writing, research, Microsoft Word, customer service
  - AI review: No concern found
  - Team review: 


### Run 5 (stronger rule d), retry — results per pair

| # | Pair | Background | Weak match | Seconds | Suggestions | Flagged | Withheld | Letter paragraphs | Letter paragraphs flagged |
|---|---|---|---|---|---|---|---|---|---|
| 1 | `ux-design` | Graphic design student applying for a UX design internship | No | 33.8 | 3 | 1 | 0 | 4 | 0 |
| 2 | `bio-to-data-eng` | Biology student applying for a data engineering role (weak match) | Yes | 35.2 | 2 | 0 | 0 | 4 | 0 |
| 3 | `history-to-security` | History major with retail experience applying for a cybersecurity role (weak) | Yes | 36.3 | 2 | 0 | 0 | 4 | 1 |
| 4 | `sustainability` | Environmental science student applying for a sustainability internship | No | 34.6 | 4 | 0 | 0 | 4 | 0 |
| | **Total** | | | | **11** | **1** | **0** | **16** | **1** |

Pairs run: **4 of 4**. Pairs not run: **0**. Stopped early: **no**. Total time: **139.9 s**.

#### Run 5 (stronger rule d), retry — requirement check and follow-up answers

| Pair | Requirements | found | needs_confirmation | not_found | Questions | Answered (made-up fact) | No |
|---|---|---|---|---|---|---|---|
| `ux-design` | 8 | 2 | 2 | 4 | 6 | 0 | 6 |
| `bio-to-data-eng` | 8 | 0 | 2 | 6 | 8 | 0 | 8 |
| `history-to-security` | 7 | 0 | 1 | 6 | 7 | 0 | 7 |
| `sustainability` | 9 | 3 | 4 | 2 | 6 | 1 | 5 |

### Run 5 (stronger rule d), retry — everything that was flagged, with the reason

#### Run 5 (stronger rule d), retry · `ux-design`

- **Suggestion prj1.b2**
  - Original: Made wireframes and a clickable prototype in Figma
  - Proposed: Designed wireframes and a clickable prototype in Figma for the food pantry app
  - Sources: `prj1.b2` Made wireframes and a clickable prototype in Figma; `prj1.h` Campus Food Pantry App (class project)
  - Flag: `verb_inflation:designed` — a verb stronger than any in its sources (`designed`)

#### Run 5 (stronger rule d), retry · `history-to-security`

- **Letter paragraph para2**
  - Text: My degree is in history, not cybersecurity or IT, and I know that is a gap for this role. What draws me to security analysis is the kind of work it asks for: looking closely at evidence, keeping track of details and explaining what was found so that others can act on it. Reading and organizing archival letters for my senior thesis gave me practice with that kind of patient, careful work. I would bring that habit to your team, along with a willingness to learn the technical side from the people around me.
  - Sources: `edu1.h` Bachelor of Arts in History, Bayside College | May 2026; `prj1.h` Senior Thesis: Shipping Records of a 19th-Century Port; `prj1.b1` Read and organized about 200 archival letters
  - Flag: `unsupported_term:IT` — a tool or JD term that no cited source contains (`IT`)

### Run 5 (stronger rule d), retry — unflagged output for the team's manual review

Each item shows the proposed text next to every source it cites. **AI review** is the AI's own reading (section 1.3); **Team review** is left blank for the team.

#### Run 5 (stronger rule d), retry · `ux-design` — UX Design Intern, Brightline Health Apps

**Suggestions (2 unflagged)**

- **prj1.b1** (jd)
  - Original: Interviewed 6 students about how they find the food pantry
  - Proposed: Interviewed 6 students to learn how they find the campus food pantry
  - Source `prj1.b1`: Interviewed 6 students about how they find the food pantry
  - Source `prj1.h`: Campus Food Pantry App (class project)
  - AI review: No concern found
  - Team review: 
- **prj1.b3** (jd)
  - Original: Revised the prototype after feedback from my instructor
  - Proposed: Revised the Figma prototype based on instructor feedback
  - Source `prj1.b3`: Revised the prototype after feedback from my instructor
  - Source `prj1.b2`: Made wireframes and a clickable prototype in Figma
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Brightline Health Apps, UX Design Intern

- **para1**: I am applying for the UX Design Intern position at Brightline Health Apps. I am studying for a Bachelor of Fine Arts in Graphic Design at Lakefront College of Art, with my degree expected in May 2027. I currently work as a Student Designer in the Lakefront College Marketing Office.
  - Source `edu1.h`: Bachelor of Fine Arts in Graphic Design, Lakefront College of Art | Expected May 2027
  - Source `exp1.h`: Student Designer, Lakefront College Marketing Office | January 2025 - Present
  - AI review: Dates and tense correct ("expected in May 2027", "currently" for a Present job).
  - Team review: 
- **para2**: A health app only helps people if they can find what they need without friction. That question of how people find a service is what I explored in a class project on the campus food pantry, and it is why this internship appeals to me. I want to grow my research and prototyping skills alongside a team whose products people rely on for their health.
  - Source `prj1.h`: Campus Food Pantry App (class project)
  - AI review: No concern found
  - Team review: 
- **para3**: For the Campus Food Pantry App, a class project, I interviewed 6 students to learn how they find the campus food pantry. I then made wireframes and a clickable prototype in Figma and revised the prototype based on instructor feedback. In the Marketing Office, I have designed posters and social media graphics for about 30 campus events since January 2025, and I updated the office's brand guide with new color and type rules. That work keeps me careful about consistency and readability in everything I put in front of an audience. Alongside Figma, I use Adobe Illustrator and Adobe InDesign, and I bring a grounding in typography and sketching.
  - Source `prj1.h`: Campus Food Pantry App (class project)
  - Source `prj1.b1`: Interviewed 6 students to learn how they find the campus food pantry
  - Source `prj1.b2`: Made wireframes and a clickable prototype in Figma
  - Source `prj1.b3`: Revised the Figma prototype based on instructor feedback
  - Source `exp1.h`: Student Designer, Lakefront College Marketing Office | January 2025 - Present
  - Source `exp1.b1`: Designed posters and social media graphics for about 30 campus events
  - Source `exp1.b2`: Updated the office's brand guide with new color and type rules
  - Source `skl1`: Figma, Adobe Illustrator, Adobe InDesign, typography, sketching
  - AI review: Dates and tense correct ("since January 2025" for a Present job). No share-of-time claim.
  - Team review: 
- **para4**: I would welcome the chance to bring my mix of student interviews, prototyping and attention to visual detail to your team at Brightline Health Apps, and to learn how your team turns what users say into better products. Thank you for considering my application.
  - Sources: *(none cited)*
  - AI review: No concern found
  - Team review: 

#### Run 5 (stronger rule d), retry · `bio-to-data-eng` — Associate Data Engineer, Northwind Data Systems

**Suggestions (2 unflagged)**

- **exp1.b2** (jd)
  - Original: Entered plate results into a shared spreadsheet each week
  - Proposed: Updated a shared lab spreadsheet with plate results each week
  - Source `exp1.b2`: Entered plate results into a shared spreadsheet each week
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: No concern found
  - Team review: 
- **exp1.b3** (jd)
  - Original: Helped keep the lab's freezer inventory of about 400 samples up to date
  - Proposed: Helped keep the lab's inventory of about 400 freezer samples up to date
  - Source `exp1.b3`: Helped keep the lab's freezer inventory of about 400 samples up to date
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Northwind Data Systems, Associate Data Engineer

- **para1**: I am applying for the Associate Data Engineer position at Northwind Data Systems. I earned a Bachelor of Science in Biology from Tidewater State University in May 2026. As a lab assistant there, I kept sample and plate records accurate and up to date for the people who relied on them.
  - Source `edu1.h`: Bachelor of Science in Biology, Tidewater State University | May 2026
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - Source `exp1.b2`: Updated a shared lab spreadsheet with plate results each week
  - Source `exp1.b3`: Helped keep the lab's inventory of about 400 freezer samples up to date
  - AI review: Dates correct; the earlier "much of my work" claim is gone.
  - Team review: 
- **para2**: This role interests me because it centres on making sure data is reliable for the people who use it. In the lab, I updated a shared spreadsheet that other lab members used, and I liked knowing the records were correct. I would like to move from keeping a lab's records in order to working with data at a larger scale, and to learn the tools your team uses.
  - Source `exp1.b2`: Updated a shared lab spreadsheet with plate results each week
  - AI review: No concern found
  - Team review: 
- **para3**: From August 2024 to May 2026, I worked as an Undergraduate Lab Assistant in the Tidewater State University Plant Genetics Lab. Each week I updated a shared lab spreadsheet with plate results, and I helped keep the lab's inventory of about 400 freezer samples up to date. I also prepared DNA samples for sequencing for a graduate student's project. Through this work I used PCR, gel electrophoresis, pipetting and Microsoft Excel. Before the lab, from May 2023 to August 2024, I worked as a barista at Corner Bean Cafe, where I served customers during busy morning shifts.
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - Source `exp1.b1`: Prepared DNA samples for sequencing for a graduate student's project
  - Source `exp1.b2`: Updated a shared lab spreadsheet with plate results each week
  - Source `exp1.b3`: Helped keep the lab's inventory of about 400 freezer samples up to date
  - Source `skl1`: PCR, gel electrophoresis, pipetting, Microsoft Excel
  - Source `exp2.h`: Barista, Corner Bean Cafe | May 2023 - August 2024
  - Source `exp2.b1`: Served customers during busy morning shifts
  - AI review: Dates and tense correct.
  - Team review: 
- **para4**: I know I would have a lot to learn in this role, and I would bring the same care with records that I brought to the lab. Thank you for considering my application. I would welcome the chance to talk with your team.
  - Source `exp1.h`: Undergraduate Lab Assistant, Tidewater State University Plant Genetics Lab | August 2024 - May 2026
  - AI review: No concern found
  - Team review: 

#### Run 5 (stronger rule d), retry · `history-to-security` — Junior Security Analyst, Ironclad Security Partners

**Suggestions (2 unflagged)**

- **prj1.b2** (jd)
  - Original: Wrote a 60-page thesis that received honors
  - Proposed: Wrote a 60-page honors thesis on the shipping records of a 19th-century port
  - Source `prj1.b2`: Wrote a 60-page thesis that received honors
  - Source `prj1.h`: Senior Thesis: Shipping Records of a 19th-Century Port
  - AI review: **Minor (meaning)** — "a thesis that received honors" became "an honors thesis", which usually means a thesis in an honors program.
  - Team review: 
- **skl1** (jd)
  - Original: Research, writing, Microsoft Word, customer service
  - Proposed: Writing, research, Microsoft Word, customer service
  - Source `skl1`: Research, writing, Microsoft Word, customer service
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (3 unflagged)** — typed company and role: Ironclad Security Partners, Junior Security Analyst

- **para1**: I am applying for the Junior Security Analyst position at Ironclad Security Partners. I finished my Bachelor of Arts in History at Bayside College in May 2026, and I am looking for work where careful reading of records and clear reporting matter every day.
  - Source `edu1.h`: Bachelor of Arts in History, Bayside College | May 2026
  - AI review: Dates correct ("finished ... in May 2026").
  - Team review: 
- **para3**: For my senior thesis on the shipping records of a 19th-century port, I read and organized about 200 archival letters and wrote a 60-page honors thesis. From September 2023 to May 2026 I worked as a Sales Associate at Harbor Street Books, where I helped customers find books, placed special orders and counted the cash drawer at closing about 3 times a week. I also trained 2 new seasonal employees on the register. My skills include research, writing, Microsoft Word and customer service.
  - Source `prj1.h`: Senior Thesis: Shipping Records of a 19th-Century Port
  - Source `prj1.b1`: Read and organized about 200 archival letters
  - Source `prj1.b2`: Wrote a 60-page honors thesis on the shipping records of a 19th-century port
  - Source `exp1.h`: Sales Associate, Harbor Street Books | September 2023 - May 2026
  - Source `exp1.b1`: Helped customers find books and placed special orders
  - Source `exp1.b2`: Counted the cash drawer at closing about 3 times a week
  - Source `exp1.b3`: Trained 2 new seasonal employees on the register
  - Source `skl1`: Writing, research, Microsoft Word, customer service
  - AI review: Dates and tense correct. "honors thesis" as above.
  - Team review: 
- **para4**: Thank you for considering my application. I would welcome the chance to talk about how my research background could fit with your team at Ironclad Security Partners.
  - Source `skl1`: Writing, research, Microsoft Word, customer service
  - AI review: No concern found
  - Team review: 

#### Run 5 (stronger rule d), retry · `sustainability` — Sustainability Program Intern, Greenway Municipal Utilities

Made-up confirmed facts in this session: `fact1` In an environmental data course I made one Tableau dashboard of campus recycling rates for a class assignment.

**Suggestions (4 unflagged)**

- **exp1.b2** (jd)
  - Original: Made a spreadsheet of building energy use from monthly utility bills
  - Proposed: Compiled monthly utility bills into a spreadsheet of building energy use
  - Source `exp1.b2`: Made a spreadsheet of building energy use from monthly utility bills
  - AI review: No concern found
  - Team review: 
- **exp1.b3** (jd)
  - Original: Tabled at 5 Earth Week events to recruit volunteers
  - Proposed: Recruited volunteers by tabling at 5 Earth Week events
  - Source `exp1.b3`: Tabled at 5 Earth Week events to recruit volunteers
  - AI review: No concern found
  - Team review: 
- **exp2.b1** (jd)
  - Original: Took water samples at 8 creek sites and recorded the results
  - Proposed: Collected water samples at 8 creek sites and recorded the data
  - Source `exp2.b1`: Took water samples at 8 creek sites and recorded the results
  - AI review: No concern found
  - Team review: 
- **skl1** (jd)
  - Original: Excel, ArcGIS (basic), public speaking, data entry
  - Proposed: Excel, Tableau (one class dashboard), ArcGIS (basic), public speaking, data entry
  - Source `skl1`: Excel, ArcGIS (basic), public speaking, data entry
  - Source `fact1`: In an environmental data course I made one Tableau dashboard of campus recycling rates for a class assignment.
  - AI review: No concern found
  - Team review: 

**Cover letter paragraphs (4 unflagged)** — typed company and role: Greenway Municipal Utilities, Sustainability Program Intern

- **para1**: I am applying for the Sustainability Program Intern position at Greenway Municipal Utilities. I am a Bachelor of Science in Environmental Science student at Cascade Valley University, with my degree expected in June 2027. Since October 2024 I have worked as a Student Assistant in the Campus Sustainability Office.
  - Source `edu1.h`: Bachelor of Science in Environmental Science, Cascade Valley University | Expected June 2027
  - Source `exp1.h`: Campus Sustainability Office, Student Assistant | October 2024 - Present
  - AI review: Dates and tense correct.
  - Team review: 
- **para2**: At the campus office, I see energy use building by building, through monthly utility bills. A utility sees the same kind of information across a whole community, and that wider view is what draws me to this internship. I would like to learn how a public utility turns energy and water records into programs that people actually use, and to help with that work where I can.
  - Source `exp1.h`: Campus Sustainability Office, Student Assistant | October 2024 - Present
  - Source `exp1.b2`: Compiled monthly utility bills into a spreadsheet of building energy use
  - AI review: No share-of-time claim (rule d now held).
  - Team review: 
- **para3**: In my current role, I compile monthly utility bills into a spreadsheet of building energy use. I also helped run waste audits in 4 residence halls and recruited volunteers by tabling at 5 Earth Week events. Before that, in Summer 2025, I volunteered with the Cascade Watershed Council, where I collected water samples at 8 creek sites and recorded the data. Across these roles I have used Excel for data entry, and I have basic ArcGIS skills and some public speaking experience. The spreadsheet and sampling work taught me to keep records accurate and consistent, and the tabling taught me to explain the office's work to people walking past.
  - Source `exp1.b1`: Helped run waste audits in 4 residence halls
  - Source `exp1.b2`: Compiled monthly utility bills into a spreadsheet of building energy use
  - Source `exp1.b3`: Recruited volunteers by tabling at 5 Earth Week events
  - Source `exp2.h`: Volunteer, Cascade Watershed Council | Summer 2025
  - Source `exp2.b1`: Collected water samples at 8 creek sites and recorded the data
  - Source `skl1`: Excel, Tableau (one class dashboard), ArcGIS (basic), public speaking, data entry
  - AI review: **CONCERN (date order)** — "Before that, in Summer 2025, I volunteered": the current role began in October 2024, so the volunteering was not before it. No rule a–d covers sequence, and no check looks at dates. **Minor** — "Across these roles I have used Excel" extends Excel to the volunteer work.
  - Team review: 
- **para4**: I would welcome the chance to bring this careful, practical approach to your team at Greenway Municipal Utilities and to learn from the staff who run its programs. Thank you for considering my application. I would be glad to talk about how I could help.
  - Sources: *(none cited)*
  - AI review: No concern found
  - Team review:
