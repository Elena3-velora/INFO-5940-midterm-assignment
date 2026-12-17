# Truthfulness Evaluation (NFR-505, NFR-506)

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

"Flagged" means the automatic checks marked it. A flagged suggestion cannot be accepted until it
is edited, and a flagged paragraph blocks letter export until it is edited. "Withheld" means it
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
*To be completed by the team after their own manual review. Not filled in by the AI.*

| Reviewer | Date | Pairs reviewed | Unsupported claims found | Notes |
|---|---|---|---|---|
| | | | | |
| | | | | |

## 2. Results per pair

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

