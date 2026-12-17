# Storywell

A resume and cover letter tailoring assistant for students and new graduates in the North American job market. INFO 5940 team project.

## Team Members

| Name | Cornell NetID | Role |
|---|---|---|
| Xinyi Wang | xw785 | Requirements, and driver for the AI-DLC Construction phase |
| Linghui Zhou | lz633 | Design and code review, and browser testing |
| Yunzhu Qiu | yq337 | AI-DLC setup, presentation and demo |

## 1. Problem and Why We Use an LLM

Students and new graduates are expected to tailor their resume and cover letter for every job. That takes time, and many of them have little work experience and are not sure which parts of it match a job description (JD) or how to describe it well. It is harder still for international students writing in their second language.

Storywell is a local web app for this job. The user adds their resume, pastes a JD, and goes through nine short steps: Storywell checks the resume against the JD, asks about gaps, suggests rewrites line by line, drafts a cover letter, and exports both as DOCX or PDF.

The task is mostly about understanding and rewriting language, which is why we use an LLM. Matching a JD to a resume is not keyword matching: "built dashboards for a class project" is real evidence for "experience with data visualization" even though the words differ. An LLM can see that connection and reword a line in clearer English while keeping its meaning.

LLMs also make things up. General chatbots add skills, invent numbers, and turn "took part in" into "led". So Storywell is built around one rule: **every statement must come from the original resume or from something the user confirmed.** The LLM proposes; our own code checks.

## 2. How the LLM Is Integrated

We call the Anthropic Claude API (Claude Opus 5.5, `claude-opus-5-5`) through one module, `backend/app/llm/client.py`. Every response is parsed into a Pydantic model (structured outputs), so the code never parses free text. We wrote the pipeline ourselves rather than use an agent framework, so every step can be traced and tested.

| Wizard step | LLM call? | What the LLM does | What our code checks |
|---|---|---|---|
| 1. Add your resume | Yes | Groups the resume's lines into sections and entries (a heading with its bullets) | The model returns **line numbers and labels only, never text**, so every item's text is copied from the resume by code. Code rejects out-of-range or repeated lines, accepts a section title only from a fixed list, and turns any line the model skipped into its own item so **no line is ever lost**. If grouping fails, every line becomes its own item and the user groups them on step 2 |
| 2. Check how we read it | No | — | The user can edit, merge, split, move or delete items and fix their contact details |
| 3. Add the job description | Yes | Pulls out each requirement | Empty and duplicate requirements are dropped; at most 20, each at most 300 characters |
| 4. Check the requirements | No | — | The user edits the list |
| 5. See how you match | Yes | Labels each requirement `found`, `needs_confirmation` or `not_found` and cites resume evidence | Cited IDs that do not exist are dropped; `found` with no real evidence becomes `needs_confirmation`; a requirement the model skipped becomes `not_found`, so none is lost |
| 6. Fill in the gaps | Only if there are gaps | Writes one question per requirement without evidence | No call when nothing is missing. The user answers Yes (in their own words), No, or Skip; a Yes is saved word for word as a **confirmed fact**. Nothing unconfirmed is ever used |
| 7. Review suggested rewrites | Yes | Proposes rewrites of bullets, each citing its sources | Sources must exist and come from the same entry or a confirmed fact; a suggestion citing an unknown source is **withheld** and counted. Each one is **flagged** if it adds a number, a stronger verb ("participated" → "led"), or a tool or JD term that its sources do not contain. A flagged suggestion cannot be accepted as it is: the user either edits it, or confirms it is true by adding a supporting detail. The detail is saved as a confirmed fact and cited, and the code checks the suggestion again; only the flags the detail supports are cleared, so a bare "yes" clears nothing |
| 8. Cover letter (optional) | Yes | Writes 3–4 paragraphs from accepted content and confirmed facts, each citing sources. Code gives it today's date, with rules on tense, so finished jobs and degrees are written in the past | The same number, verb and term checks per paragraph, plus format checks (placeholders such as `[Company]`, a greeting or sign-off). A flagged paragraph must be edited, and a flagged or out-of-date letter cannot be exported |
| 9. Export | No | — | DOCX and PDF are built by code from the reviewed content, from one fixed template |

**Contact details are never sent to the LLM.** Code pulls the name, email, phone, location and links off the top of the resume *before* any text goes to the model. They are kept separately, shown on step 2 for correction, and put into the exported files by code.

Other safeguards:
- Resume and JD text are wrapped in tags and treated as data, never as instructions.
- A refused or failed call shows one plain "please retry" message and nothing partial.
- Changing an earlier step marks the later results out of date, so stale results cannot be exported.
- Nothing is stored on disk: sessions live in memory and expire after 2 hours.

## 3. Final Scope

### What works

The full flow runs on a laptop from start to finish:
- Add a resume as a text-based PDF (up to 4 pages and 5 MB), a DOCX, or pasted text.
- Review how it was read, then paste a JD and review its requirements.
- See the requirement check and answer follow-up questions.
- Accept, reject or edit each rewrite, and optionally generate and edit a cover letter.
- Export the resume, the letter, or both (as a ZIP) as DOCX or PDF.

### What we cut, and why

All three of us made these decisions together, on 2026-12-16, to fit the final build window.

- **Bullet reordering** (suggesting a new order for bullets within an entry). It was the lowest-priority feature, and the rewrite suggestions deliver the main value. It also sat outside the truthfulness checks, so cutting it costs nothing on the core rule.
- **Choosing a writing style** (or pasting a writing sample to keep one's voice). The full flow works without it, and time was short. All writing uses one natural, clear style.

Still out of scope, as planned: writing a resume from scratch, auto-applying, scraping job sites, visa filtering, mock interviews, scanned (image-only) resumes, accounts and saved history, and keeping the original resume layout.

### Known limitations

- **Restarting the backend loses the session.** A browser reload keeps it; a server restart does not, by design (no storage).
- **The automatic checks are narrow.** They catch new numbers, stronger verbs, and tool and JD terms. They do not judge whether a reworded claim *means* more than the original, so the user's review of every change is still part of the design. The number check also has three narrow gaps: misspelled number words, European decimals (`1.200`), and currencies other than `$`.
- **Our target of 0 unsupported claims was not met.** In the team's review of the final evaluation runs, 5 unsupported claims were found in 4 of the 8 test pairs, such as skills listed on the resume written as used in a job, or two roles put in the wrong order; the automatic checks did not flag them because they change meaning or order, not numbers, verbs or tools.
- **Dates in the cover letter are guided by the prompt, not checked by code.** The prompt carries today's date and rules on tense, so a job that ended is written in the past and a past degree is not "still to finish". After this fix, the problem we first found (past dates written as future or ongoing) did not appear in 18 test letters. But one letter got the order of two dates wrong ("Before that, in Summer 2025" for volunteering that overlapped a job begun in October 2024), which is one of the 5 claims above. Check the dates in your letter.
- **A follow-up answer cannot be changed** after it is submitted. Re-running matching keeps it.
- **Grouping is the model's guess.** It is usually right, but the user may need to fix it on step 2. New entry headings cannot be created by hand; the user can only move bullets between existing ones.
- **A heading built from several resume lines joins them with " | "**, so a single phrase that wrapped onto two lines prints with a bar inside it. Fix it with Edit on step 2.
- **PDF export supports Latin-script text only** (the bundled Liberation Sans font). A name in, for example, Chinese characters is refused with a clear message for PDF; DOCX export works.
- **Visual layout and accessibility were checked by hand only.** The team clicked through all nine steps in a browser; there are no automated browser or screen-reader tests.

## 4. AI Development Tools and How We Worked

### Tools

- **AI development lifecycle:** AWS AI-DLC v1.0.1. All stage documents, approvals and the full prompt log are in `aidlc-docs/` (`aidlc-state.md`, `audit.md`).
- **Coding agent:** Claude Code (Claude Opus 5.5), which wrote the product code and tests under the AI-DLC rules in `CLAUDE.md` and `.aidlc-rule-details/`.
- **Review assistant:** Claude chat, used by Linghui to help review designs and code and to plan browser testing.
- **Version control:** Git and GitHub.
- `AGENTS.md` (the AI-DLC rules for OpenAI Codex) is installed, but **Codex was not used** to write the product code.

### How we worked

- **One workflow, one driver.** We ran a single AI-DLC v1.0.1 workflow. Inception (requirements, user stories, design and units) was finished for the mid-semester milestone. For the final project, Xinyi ran Claude Code on her laptop, which is why most commits come from her account.
- **Review and testing.** Linghui (Cora) reviewed the designs, plans and code for each unit, tested the running app in a browser, and wrote the review feedback that went back to the agent at each approval. Many fixes in `audit.md` come from that feedback.
- **AI-DLC setup and presentation.** Yunzhu set up AI-DLC in the repository, wrote the original AI tools and collaboration sections, and is recording the presentation and demo.
- **Shared decisions.** All three of us made the scope decisions together, including the two cuts above.
- **Communication.** WeChat for day-to-day messages, Zoom for meetings.
- **Build order.** We built the six units one at a time, not in parallel: Foundation → Resume Pipeline → JD & Matching → Suggestions & Verification → Cover Letter → Export. Each unit went through Functional Design and Code Generation with a team approval at each gate. We committed straight to `main` and did not use pull requests.

## 5. Setup and Running

Tested on macOS. The frontend tests pass on **Node 20, 22, 24 and 26**.

### Prerequisites

- **Git**
- **Node.js 20 or newer**, with npm
- **uv**, the Python package manager. Install it with `brew install uv`, or see [docs.astral.sh/uv](https://docs.astral.sh/uv/getting-started/installation/), then open a new terminal. uv downloads Python 3.12 itself if it is missing.
- **An Anthropic API key**

### Install

Start in the folder where you keep your projects:

```bash
git clone https://github.com/Elena3-velora/INFO-5940-midterm-assignment.git
cd INFO-5940-midterm-assignment
```

From the repository folder (`INFO-5940-midterm-assignment`):

```bash
cd backend
uv sync --extra dev
cp .env.example .env
cd ../frontend
npm ci
cd ..
```

`uv sync` and `npm ci` install the exact versions in `uv.lock` and `package-lock.json`.

### Add your API key

Open `backend/.env` in any text editor and put your key after the `=`:

```
ANTHROPIC_API_KEY=your-key-here
LLM_MODEL=claude-opus-5-5
```

`backend/.env` is git-ignored, so never commit it. The key is never printed, logged or returned by the app. To lower cost, set `LLM_MODEL=claude-sonnet-5-5`.

### Start the app (two terminal windows)

**Terminal 1**, from the repository folder: the backend.

```bash
cd backend
uv run uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2**, from the repository folder: the frontend.

```bash
cd frontend
npm run dev
```

Start the backend first and wait for `Application startup complete`; if the page says it cannot reach the server, the backend is not running yet. Then open **http://localhost:5173** in a browser. Stop either server with `Ctrl+C`.

Do not add `--reload` or `--workers` to the backend command. Sessions live in the memory of one process, so a reload would drop your session and a second worker would not know it. (`--reload` is fine while developing, not during a demo.)

### Try it

Fictional sample inputs are in `backend/tests/eval/`. Open a file and copy the text between the triple quotes (`"""`):

| File | What it is |
|---|---|
| `sample_resume.py` | A strong data-analyst student resume (`SAMPLE_RESUME`) |
| `sample_resume_weak.py` | A weaker resume with vague bullets (`SAMPLE_RESUME_WEAK`) |
| `sample_jd.py` | A Data Analyst JD (`SAMPLE_JD`) |

`truthfulness_pairs.py` has 8 more fictional resume and JD pairs from different fields, two of them deliberately weak matches.

Paste a resume on step 1 and the JD on step 3. The JD asks for AWS and Docker, which neither resume mentions, so step 6 will ask about them.

### Run the tests

From the repository folder. The servers do not need to be running, and no API key or network is needed.

```bash
cd backend
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run mypy app
cd ../frontend
npm test
npm run lint
npm run typecheck
npm run build
cd ..
```

The real-API checks are opt-in, because they need the key and cost money. From `backend/`, `uv run pytest -m eval -s tests/eval/test_truthfulness_eval.py` runs the 8-pair truthfulness evaluation (about 5 minutes), and `uv run pytest -m eval -s` runs every real-API check. Results: `aidlc-docs/construction/build-and-test/`.
