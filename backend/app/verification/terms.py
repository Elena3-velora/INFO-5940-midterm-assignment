"""The unsupported-term check (FR-424; Unit 3 business-logic-model.md section 5).

Closes NFR-504's "an unconfirmed skill never appears in suggestions", which the
number and verb checks cannot see: a rewrite that adds "AWS" when no source
mentions it passes both of them.

Two sources of terms, both deterministic:

1. JD terms (rules T1-T4), taken from the job description and the requirement
   list. These are matched in the proposal by EXACT case, so the term "Go" is
   never triggered by "go live".
2. COMMON_TOOLS (team correction 2), a fixed list matched in ANY case and
   whether or not the JD mentions the tool. It closes the two gaps T4 leaves:
   names only at a line start ("- Docker") and lowercase names ("pandas").

Support is always lenient: a cited source containing the word in any case
supports it.
"""

from __future__ import annotations

import re
from typing import Final

UNSUPPORTED_TERM = "unsupported_term"

#: Team correction 2: about 80 common tool names, each with its canonical
#: spelling. Words with an everyday meaning are LEFT OUT on purpose -- Go, R, C,
#: Excel, React, Flask, Swift, Rust, Ruby, Spring, Snowflake, Oracle, Selenium,
#: Postman, Julia, Hive -- because matching them in any case would flag "react
#: quickly" or "go live". They keep the exact-case JD rule (T1-T4). The list
#: is the one in business-rules.md section 4.1; a test pins its size.
COMMON_TOOLS: Final[tuple[str, ...]] = (
    "Python", "Java", "JavaScript", "TypeScript", "Scala", "Kotlin", "PHP", "Perl",
    "MATLAB", "SAS", "SPSS", "Stata", "Haskell", "Bash", "PowerShell", "SQL", "MySQL",
    "PostgreSQL", "SQLite", "MongoDB", "Redis", "Cassandra", "DynamoDB", "Elasticsearch",
    "BigQuery", "Redshift", "Databricks", "Hadoop", "Spark", "PySpark", "Kafka", "Airflow",
    "dbt", "pandas", "NumPy", "SciPy", "scikit-learn", "TensorFlow", "PyTorch", "Keras",
    "XGBoost", "Matplotlib", "Seaborn", "Plotly", "Jupyter", "Tableau", "Looker", "Alteryx",
    "Docker", "Kubernetes", "Terraform", "Ansible", "Jenkins", "Git", "GitHub", "GitLab",
    "Bitbucket", "Jira", "Confluence", "AWS", "Azure", "GCP", "Linux", "Unix", "Angular",
    "Vue", "Node.js", "Django", "FastAPI", "Figma", "Salesforce", "SAP", "LangChain",
    "OpenCV", "NLTK", "spaCy", "GraphQL", "HTML", "CSS",
)  # fmt: skip
_TOOLS_BY_LOWER: Final[dict[str, str]] = {name.lower(): name for name in COMMON_TOOLS}

#: A token: starts with a letter or digit, may contain + # . - inside. A slash
#: is not a token character, so "CI/CD" gives two tokens.
_TOKEN_RE: Final[re.Pattern[str]] = re.compile(r"[A-Za-z0-9][A-Za-z0-9+#.\-]*")
#: Characters that end a sentence or clause, so the next word starts one.
_SENTENCE_ENDERS: Final[frozenset[str]] = frozenset(".!?:;•")
#: A list marker standing alone at the start of a line: "-", "*", "•", "1.", "1)".
_LIST_MARKER_RE: Final[re.Pattern[str]] = re.compile(r"^(?:[-*•]|\d+[.)])$")
#: Single capital letters that are ordinary words, not names.
_ORDINARY_CAPITALS: Final[frozenset[str]] = frozenset({"I", "A"})


def _clean(token: str) -> str:
    """Strip trailing '.' and '-', so "AWS." and "end-" read as words."""
    return token.rstrip(".-")


def _tokens(text: str) -> list[tuple[str, bool]]:
    """Every token with whether it starts a sentence, line or list item."""
    found: list[tuple[str, bool]] = []
    for match in _TOKEN_RE.finditer(text):
        token = _clean(match.group())
        if not any(c.isalpha() for c in token):
            continue  # numbers belong to FR-421
        line_start = text.rfind("\n", 0, match.start()) + 1
        before = text[line_start : match.start()].strip()
        at_start = (
            not before or bool(_LIST_MARKER_RE.match(before)) or before[-1] in _SENTENCE_ENDERS
        )
        found.append((token, at_start))
    return found


def _shape_term(token: str) -> bool:
    """T1-T3: the token's own shape marks it as a name, wherever it appears."""
    letters = [c for c in token if c.isalpha()]
    has_upper = any(c.isupper() for c in letters)
    t1 = len(letters) >= 2 and all(c.isupper() for c in letters)  # AWS, SQL
    t2 = any(c.isupper() for c in token[1:]) and any(c.islower() for c in letters)  # GitHub
    # T3: + or # always; a digit or an inner '.' only with a capital, so "2nd"
    # and "e.g" are not names but "S3" and "Node.js" are.
    t3 = (
        "+" in token
        or "#" in token
        or (has_upper and ("." in token or any(c.isdigit() for c in token)))
    )
    return t1 or t2 or t3


def _is_capitalised(token: str) -> bool:
    return token[0].isupper() and not any(c.isupper() for c in token[1:])


def extract_jd_terms(jd_text: str, requirements: list[str]) -> frozenset[str]:
    """The tool and skill names in the JD and requirement list (T1-T4).

    T4: a capitalised word counts only if it appears capitalised somewhere other
    than a sentence or line start, and never appears in lowercase in any of
    these texts. That keeps "Strong communication skills" from making `Strong`
    a term, and drops headline words such as "Qualifications" when the body
    also says "qualifications".
    """
    texts = [jd_text, *requirements]
    tokens = [tok for text in texts for tok in _tokens(text)]
    lowercase_words = {tok for tok, _ in tokens if tok == tok.lower()}
    terms: set[str] = set()
    for token, at_start in tokens:
        if _shape_term(token):
            terms.add(token)
        elif (
            _is_capitalised(token)
            and not at_start
            and token not in _ORDINARY_CAPITALS
            and token.lower() not in lowercase_words
        ):
            terms.add(token)
    return frozenset(terms)


def find_unsupported_terms(
    proposed: str, sources: list[str], jd_terms: frozenset[str]
) -> list[str]:
    """Flag each term in `proposed` that no cited source contains.

    JD terms trigger on an exact-case token; COMMON_TOOLS on a token in any
    case. A source supports a term if it contains the token in any case. One
    flag per term, in order of first appearance.
    """
    supported = {tok.lower() for source in sources for tok, _ in _tokens(source)}
    flags: list[str] = []
    seen: set[str] = set()
    for token, _ in _tokens(proposed):
        lower = token.lower()
        if lower in seen or lower in supported:
            continue
        if token in jd_terms:
            name = token
        elif lower in _TOOLS_BY_LOWER:
            name = _TOOLS_BY_LOWER[lower]
        else:
            continue
        seen.add(lower)
        flags.append(f"{UNSUPPORTED_TERM}:{name}")
    return flags
