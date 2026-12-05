import re

from app.agents.prompts import ANALYST_PROMPT
from app.agents.runner import structured_agent
from app.core.config import ANALYSIS_CONTEXT_CHARS
from app.schemas.schemas import CourseAnalysis
from app.services.concepts import spread_pick

MAX_EXCERPTS = 16


def build_context(chunks):
    """Sample excerpts from the whole course (start, middle and end)."""
    picked = spread_pick(chunks, MAX_EXCERPTS)
    share = ANALYSIS_CONTEXT_CHARS // max(1, len(picked))
    return "\n\n".join(
        f"[{chunk['document_name']} p.{chunk['page_start']}]\n{chunk['text'][:share]}"
        for chunk in picked
    )


async def analyze_course(title, chunks):
    output = await structured_agent(
        "Course Analyst",
        ANALYST_PROMPT,
        CourseAnalysis,
        f"Course title: {title}\n\nCourse excerpts:\n{build_context(chunks)}",
    )
    if output:
        result = output.model_dump()
        if not any(chapter["concepts"] for chapter in result["chapters"]):
            return demo_analysis(title, chunks)
        return result
    return demo_analysis(title, chunks)


# ---------------------------------------------------------------------------
# Demo mode (no AI key): build an approximate map from the PDF's headings.
# ---------------------------------------------------------------------------

STRUCTURE = re.compile(
    r"^(chapitre|chapter|partie|part|section|unit|unité|module)\s+[\dIVX]+\b"
    r"|^(résumé|summary|exercices?|exercises?|objectifs?( du cours)?|learning objectives|"
    r"exemples?|examples?|erreur fréquente|à retenir|key points?|introduction|conclusion|"
    r"sommaire|table des matières|contents|bibliographie|references)\b",
    re.IGNORECASE,
)
SQL_START = re.compile(r"^(SELECT|FROM|WHERE|GROUP BY|ORDER BY|HAVING|CREATE|INSERT|UPDATE|DELETE|PRIMARY KEY|JOIN)\b")


def _looks_like_code(line: str) -> bool:
    """Lines of code: int *p = &x;  /* comment */  SELECT nom  CREATE TABLE t ("""
    return bool(SQL_START.match(line) or re.search(r"[;{}=#]|/\*|\*/|\($", line))


def _looks_like_heading(line: str) -> bool:
    line = line.strip()
    if not 3 <= len(line) <= 70:
        return False
    if line.endswith((".", ",", ";", ":", "?")) or line[0].islower():
        return False
    letters = [c for c in line if c.isalpha()]
    if len(letters) < 3 or len(line.split()) > 9:
        return False
    # Code, subtitles (Module · Year) and page footers (Course · page 2 / 5).
    if _looks_like_code(line) or " · " in line or re.search(r"\bpage\s*\d", line, re.IGNORECASE):
        return False
    # Structure of the document, not concepts: chapters, summaries, exercises...
    if STRUCTURE.match(line):
        return False
    # Skip page numbers, dates and similar noise.
    return not re.fullmatch(r"[\d\W]+", line)


def _first_sentences(text: str, limit=260) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    match = re.match(r"(.{40,%d}?[.!?])\s" % limit, text + " ")
    return match.group(1) if match else text[:limit]


def demo_analysis(title, chunks):
    concepts = []
    seen = set()

    for chunk in chunks:
        lines = [line.strip() for line in chunk["text"].splitlines() if line.strip()]
        for index, line in enumerate(lines):
            if not _looks_like_heading(line) or line.lower() in seen:
                continue
            # A real heading is followed by a paragraph, not by a table cell or code.
            following = lines[index + 1] if index + 1 < len(lines) else ""
            if len(following) < 40 or _looks_like_code(following):
                continue
            body = " ".join(lines[index + 1:index + 6])
            if len(body) < 40:
                continue
            seen.add(line.lower())
            concepts.append({
                "name": line.rstrip(":"),
                "definition": _first_sentences(body),
                "learning_objective": f"Explain {line.rstrip(':')} in your own words.",
                "prerequisites": [],
                "misconceptions": [],
                "source_refs": [f"{chunk['document_name']} p.{chunk['page_start']}"],
            })

    # No headings found: fall back to the first sentence of each passage.
    if len(concepts) < 3:
        for chunk in spread_pick(chunks, 8):
            sentence = _first_sentences(chunk["text"])
            name = " ".join(sentence.split()[:6]).strip(" .,:;")
            if len(sentence) < 35 or name.lower() in seen:
                continue
            seen.add(name.lower())
            concepts.append({
                "name": name,
                "definition": sentence,
                "learning_objective": f"Explain {name} in your own words.",
                "prerequisites": [],
                "misconceptions": [],
                "source_refs": [f"{chunk['document_name']} p.{chunk['page_start']}"],
            })

    concepts = spread_pick(concepts, 18)
    chapters = []
    # Split into chapters of about the same size (at most 6 concepts each).
    groups = max(1, -(-len(concepts) // 6))
    size = max(1, -(-len(concepts) // groups))
    for start in range(0, len(concepts), size):
        group = concepts[start:start + size]
        chapters.append({
            "title": f"Part {len(chapters) + 1}: {group[0]['name']}",
            "description": f"Pages {group[0]['source_refs'][0].split('p.')[-1]} onwards.",
            "concepts": group,
        })

    return {
        "title": title,
        "description": "Built from the headings of your PDF.",
        "chapters": chapters,
    }
