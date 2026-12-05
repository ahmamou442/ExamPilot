import hashlib
import json
import re

from app.agents.prompts import QUESTIONS_PROMPT, TEACH_PROMPT
from app.agents.runner import structured_agent
from app.core.errors import AIServiceError
from app.schemas.schemas import QuestionsOutput, TeachStageOutput
from app.services.concepts import concept_id, match_concept

LETTERS = ["A", "B", "C", "D"]


# ---------------------------------------------------------------------------
# Question checking: AI output is never trusted blindly.
# ---------------------------------------------------------------------------

def clean_question(raw: dict, concepts: list[dict], fallback_concept: str = "") -> dict | None:
    """Return a valid A-D question, or None if it cannot be repaired."""
    text = str(raw.get("question", "")).strip()
    options = raw.get("options") or {}
    if not text or not isinstance(options, dict):
        return None

    # Accept keys like "a", "A)", "Option A" and re-label them A-D in order.
    values = [str(value).strip() for value in options.values() if str(value).strip()]
    original_keys = [str(key) for key, value in options.items() if str(value).strip()]
    if len(values) < 3 or len(values) > 4 or len(set(v.lower() for v in values)) != len(values):
        return None

    answer = str(raw.get("correct_answer", "")).strip()
    correct_index = None
    for index, key in enumerate(original_keys):
        if answer.upper() == key.strip().upper():
            correct_index = index
    if correct_index is None:
        letter = re.match(r"^\s*(?:option\s*)?([A-D])\b", answer, re.IGNORECASE)
        if letter:
            wanted = letter.group(1).upper()
            for index, key in enumerate(original_keys):
                if re.sub(r"[^A-Za-z]", "", key).upper().endswith(wanted):
                    correct_index = index
    if correct_index is None:
        # The model may have written the answer text instead of the letter.
        for index, value in enumerate(values):
            if answer.lower() == value.lower():
                correct_index = index
    if correct_index is None:
        return None

    concept = match_concept(str(raw.get("concept_id", "")), concepts) or fallback_concept or "General"
    difficulty = str(raw.get("difficulty", "medium")).lower()

    return {
        "question": text,
        "options": {LETTERS[i]: value for i, value in enumerate(values)},
        "correct_answer": LETTERS[correct_index],
        "explanation": str(raw.get("explanation", "")).strip(),
        "concept_id": concept,
        "difficulty": difficulty if difficulty in {"easy", "medium", "hard"} else "medium",
        "source_refs": [str(ref) for ref in raw.get("source_refs", []) or []][:3],
    }


def clean_questions(raw_questions, concepts, count):
    cleaned, seen = [], set()
    for index, raw in enumerate(raw_questions):
        # A question whose concept can't be matched is attributed to one of the targets.
        fallback = concept_id(concepts[index % len(concepts)]) if concepts else ""
        question = clean_question(raw, concepts, fallback_concept=fallback)
        if question and question["question"].lower() not in seen:
            seen.add(question["question"].lower())
            cleaned.append(question)
    return cleaned[:count]


async def generate_questions(context, concepts, count=5, kind="diagnostic"):
    names = [concept_id(concept) for concept in concepts]
    if kind == "diagnostic":
        goal = (
            "This is a diagnostic check: find out what the student already understands. "
            "Cover as many different concepts as possible, mostly easy and medium questions."
        )
    else:
        goal = (
            "This is a practice exam: mix easy, medium and hard questions, "
            "including some that apply the concept to a new situation."
        )

    prompt = (
        f"Write {count} multiple-choice questions. {goal}\n"
        f"Concepts to cover (use these exact names in concept_id): {json.dumps(names, ensure_ascii=False)}\n\n"
        f"Course context:\n{context}"
    )
    output = await structured_agent("Question writer", QUESTIONS_PROMPT, QuestionsOutput, prompt)
    if output is None:
        return demo_questions(concepts, count)

    questions = clean_questions([q.model_dump() for q in output.questions], concepts, count)
    if len(questions) < max(1, count // 2):
        raise AIServiceError("The AI wrote questions that could not be checked. Please try again.")
    return questions


# ---------------------------------------------------------------------------
# Demo questions: built from the knowledge map so they still make sense.
# ---------------------------------------------------------------------------

def _stable_order(items, seed):
    return sorted(items, key=lambda item: hashlib.md5(f"{seed}|{item}".encode()).hexdigest())


def _short(text, limit=170):
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "..."


def demo_question(concept, all_concepts, seed=""):
    name = concept_id(concept)
    correct = _short(concept.get("definition")) or f"The idea the course calls {name}."
    others = [_short(c.get("definition")) for c in all_concepts if concept_id(c) != name and c.get("definition")]
    others = [text for text in _stable_order(others, name + seed) if text.lower() != correct.lower()]
    generic = [
        f"A rule that only applies when {name} is not used.",
        f"Another name for the opposite of {name}.",
        f"A historical note that is unrelated to {name}.",
    ]
    distractors = (others + generic)[:3]
    options = _stable_order([correct] + distractors, name + seed + "options")
    return {
        "question": f"Which statement best describes “{name}”?",
        "options": {LETTERS[i]: value for i, value in enumerate(options)},
        "correct_answer": LETTERS[options.index(correct)],
        "explanation": f"From your course: {correct}",
        "concept_id": name,
        "difficulty": "easy",
        "source_refs": concept.get("source_refs", [])[:1],
        "demo": True,
    }


def demo_questions(concepts, count):
    if not concepts:
        raise ValueError("This course has no concepts to ask about.")
    # One question per concept: demo questions would repeat otherwise.
    count = min(count, len(concepts))
    return [
        demo_question(concepts[i % len(concepts)], concepts, seed=str(i // len(concepts)))
        for i in range(count)
    ]


# ---------------------------------------------------------------------------
# Teaching
# ---------------------------------------------------------------------------

async def teach_stage(concept, stage, context, previous="", all_concepts=None, course_id=None):
    all_concepts = all_concepts or []
    name = concept_id(concept)
    details = {
        key: concept.get(key)
        for key in ("definition", "learning_objective", "prerequisites", "misconceptions")
        if concept.get(key)
    }
    prompt = (
        f"Concept: {name}\n"
        f"Concept details from the knowledge map: {json.dumps(details, ensure_ascii=False)}\n"
        f"Stage to write now: {stage}\n"
        f"What the student already saw in earlier stages: {previous or 'nothing yet'}\n\n"
        f"Course context:\n{context}"
    )
    tools, run_context = [], None
    if course_id:
        # The Tutor can look up more of the course itself (e.g. a prerequisite).
        from app.agents.tools import CourseContext, search_course

        tools, run_context = [search_course], CourseContext(course_id)
    output = await structured_agent("Tutor", TEACH_PROMPT, TeachStageOutput, prompt, tools, run_context)
    if output is None:
        return demo_stage(concept, stage, context, all_concepts)

    result = {"content": output.content.strip(), "check_question": None}
    if stage == "verify":
        raw = output.check_question.model_dump() if output.check_question else {}
        result["check_question"] = clean_question(raw, [concept], fallback_concept=name) if raw else None
        if result["check_question"] is None:
            result["check_question"] = demo_question(concept, all_concepts)
    return result


def demo_stage(concept, stage, context, all_concepts):
    name = concept_id(concept)
    definition = concept.get("definition") or "See the course excerpt below."
    # Quote only the best matching passage, without its "[file p.N]" label.
    first_passage = context.split("\n\n[")[0]
    first_passage = re.sub(r"^\[[^\]]*\]\s*", "", first_passage)
    excerpt = _short(first_passage, 600)
    objective = concept.get("learning_objective") or f"Explain {name} in your own words."

    if stage == "motivate":
        content = (
            f"Before reading any definition, think about a situation from your course where "
            f"**{name}** would be needed.\n\n"
            f"Your goal for this lesson: {objective}\n\n"
            f"Question to keep in mind: *what problem would be hard to solve without {name}?*"
        )
    elif stage == "establish":
        content = f"**{name}**: {definition}\n\nFrom your course:\n\n> {excerpt}"
    elif stage == "connect":
        links = concept.get("prerequisites") or []
        mistakes = concept.get("misconceptions") or []
        content = f"How does **{name}** fit with the rest of the course?\n\n"
        if links:
            content += "It builds on: " + ", ".join(f"**{link}**" for link in links) + ".\n\n"
        if mistakes:
            content += "A common mistake: " + mistakes[0] + "\n\n"
        content += "Try to explain to yourself how this idea connects to the previous chapter."
    else:
        content = (
            f"Quick recap of **{name}**:\n\n- {definition}\n- {objective}\n\n"
            "Answer the question below to check your understanding."
        )

    return {
        "content": content,
        "check_question": demo_question(concept, all_concepts) if stage == "verify" else None,
    }
