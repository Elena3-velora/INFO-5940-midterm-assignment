"""Shared fixtures and generators for the Unit 6 export tests.

Everything is made up. The resume mirrors `SAMPLE_RESUME_WEAK`'s shape (two jobs,
an `other` section, an entry-less skills line) without its exact text.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime

from hypothesis import strategies as st

from app.models import ContactInfo, CoverLetter, CoverLetterParagraph, DocLine, ResumeItem
from app.store import SessionState

CONTACT = ContactInfo(
    name="Priya Natarajan",
    email="priya.natarajan@example.com",
    phone="(315) 555-0187",
    location="Syracuse, NY",
    links=["linkedin.com/in/priya-example"],
)


def item(id_: str, section: str, text: str, *, entry: str | None = None,
         heading: bool = False) -> ResumeItem:  # fmt: skip
    return ResumeItem(
        id=id_, entry_id=entry, kind="heading" if heading else "bullet",
        section=section, text=text,  # type: ignore[arg-type]
    )  # fmt: skip


#: Document order deliberately interleaves sections (skills before projects, `other`
#: in the middle) so the layout's fixed order is visible.
ITEMS = [
    item("edu1.h", "education", "Lakeview State College — B.S. Data Analytics", entry="edu1",
         heading=True),
    item("edu1.b1", "education", "Expected May 2027 · GPA 3.6", entry="edu1"),
    item("exp1.h", "experience", "Student Assistant, Admissions Office", entry="exp1",
         heading=True),
    item("exp1.b1", "experience", "Wrote SQL queries that pulled weekly applicant numbers",
         entry="exp1"),
    item("exp1.b2", "experience", "Presented the “weekly numbers” at team meetings",
         entry="exp1"),
    item("oth1.h", "other", "Data Science Club", entry="oth1", heading=True),
    item("oth1.b1", "other", "Helped run a Python workshop for about 30 students", entry="oth1"),
    item("sk1", "skills", "Python, SQL, Excel, Tableau"),
    item("exp2.h", "experience", "Summer Intern, Greenway Grocery Co-op", entry="exp2",
         heading=True),
    item("exp2.b1", "experience", "Cleaned sales files in Python – about 12 a week",
         entry="exp2"),
]  # fmt: skip

RESUME_LINES = [
    DocLine(kind="name", text="Priya Natarajan"),
    DocLine(kind="contact", text="priya.natarajan@example.com | (315) 555-0187 | Syracuse, NY"
                                 " | linkedin.com/in/priya-example"),
    DocLine(kind="section", text="Education"),
    DocLine(kind="entry", text="Lakeview State College — B.S. Data Analytics"),
    DocLine(kind="bullet", text="Expected May 2027 · GPA 3.6"),
    DocLine(kind="section", text="Experience"),
    DocLine(kind="entry", text="Student Assistant, Admissions Office"),
    DocLine(kind="bullet", text="Wrote SQL queries that pulled weekly applicant numbers"),
    DocLine(kind="bullet", text="Presented the “weekly numbers” at team meetings"),
    DocLine(kind="entry", text="Summer Intern, Greenway Grocery Co-op"),
    DocLine(kind="bullet", text="Cleaned sales files in Python – about 12 a week"),
    DocLine(kind="section", text="Skills"),
    DocLine(kind="line", text="Python, SQL, Excel, Tableau"),
    DocLine(kind="section", text="Additional"),
    DocLine(kind="entry", text="Data Science Club"),
    DocLine(kind="bullet", text="Helped run a Python workshop for about 30 students"),
]  # fmt: skip

PARAGRAPHS = [
    "I am applying for the data analyst internship because my work with weekly reports fits "
    "what your team does.",
    "At the admissions office I wrote SQL queries that pulled weekly applicant numbers, and I "
    "presented those numbers at team meetings.",
    "I also cleaned sales files in Python during a summer internship, about 12 a week.",
    "I would welcome the chance to talk about how I could help your team.",
]


def letter(paragraphs: list[str] | None = None) -> CoverLetter:
    texts = paragraphs or PARAGRAPHS
    return CoverLetter(
        paragraphs=[CoverLetterParagraph(id=f"para{i}", text=t) for i, t in enumerate(texts, 1)]
    )


LETTER_LINES = [
    RESUME_LINES[0],
    RESUME_LINES[1],
    DocLine(kind="line", text="Dear Hiring Manager,"),
    *[DocLine(kind="paragraph", text=t) for t in PARAGRAPHS],
    DocLine(kind="line", text="Sincerely,"),
    DocLine(kind="line", text="Priya Natarajan"),
]


def session(*, name: str = "Priya Natarajan", with_letter: bool = False) -> SessionState:
    s = SessionState(session_id="s", last_touched=datetime.now(UTC))
    s.contact = CONTACT.model_copy(update={"name": name})
    s.resume_items = list(ITEMS)
    if with_letter:
        s.cover_letter = letter()
        s.mark_generated("cover_letter")
    return s


# --- Generators (PBT-07: domain generators, not raw strings) ----------------------------

#: Characters the bundled font shows (Step 0's set), minus the two that are not text.
#: U+00AD (soft hyphen) is excluded here and tested on its own in Step 5.
FONT_ALPHABET = (
    [chr(c) for c in range(0x21, 0x7F)]
    + [chr(c) for c in range(0xA1, 0x180) if c != 0xAD]
    + list("‘’“”–—•…")
)

word = st.text(alphabet=FONT_ALPHABET, min_size=1, max_size=12)
#: Occasionally a very long unbroken word, so wrapping inside a word is exercised.
long_word = st.text(alphabet=FONT_ALPHABET, min_size=60, max_size=140)
line_text = st.lists(st.one_of(word, word, word, long_word), min_size=1, max_size=40).map(" ".join)

SECTIONS = ["education", "experience", "project", "skills", "other"]


@st.composite
def contacts(draw: st.DrawFn) -> ContactInfo:
    optional = st.none() | st.text(alphabet=FONT_ALPHABET, min_size=1, max_size=30)
    return ContactInfo(
        name=draw(st.lists(word, min_size=1, max_size=3).map(" ".join)),
        email=draw(optional),
        phone=draw(optional),
        location=draw(optional),
        links=draw(st.lists(st.text(alphabet=FONT_ALPHABET, min_size=1, max_size=40),
                            max_size=2)),
    )  # fmt: skip


@st.composite
def resume_items(draw: st.DrawFn, *, max_entries: int = 6) -> list[ResumeItem]:
    """Entries (heading + bullets) and entry-less bullets, sections interleaved."""
    items: list[ResumeItem] = []
    for n in range(draw(st.integers(0, max_entries))):
        section = draw(st.sampled_from(SECTIONS))
        if draw(st.booleans()):
            entry = f"e{n}"
            items.append(item(f"{entry}.h", section, draw(line_text), entry=entry, heading=True))
            for b in range(draw(st.integers(0, 3))):
                items.append(item(f"{entry}.b{b}", section, draw(line_text), entry=entry))
        else:
            items.append(item(f"loose{n}", section, draw(line_text)))
    return items


@st.composite
def letters(draw: st.DrawFn) -> CoverLetter:
    paragraph = st.lists(st.one_of(word, word, word, long_word), min_size=1, max_size=6).map(
        " ".join
    )  # at most 6 x 140 + 5 = 845 < 1,000 characters (CL-3)
    texts = draw(st.lists(paragraph, min_size=3, max_size=4))
    return letter(texts)


def squash(text: str) -> str:
    """All whitespace removed: how a wrapped PDF line compares with its source (EX-2)."""
    return re.sub(r"\s+", "", text)
