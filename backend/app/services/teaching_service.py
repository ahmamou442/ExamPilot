"""Guided lessons: motivate -> establish -> connect -> verify.

The backend controls the stage order. The verify stage ends with a
multiple-choice check question that is graded here and counts as evidence.
"""

import json
import uuid

from starlette.concurrency import run_in_threadpool

from app.agents.tutor import teach_stage
from app.models.models import TeachingSession
from app.rag.retriever import course_store, retrieve_for_concepts
from app.services.concepts import concept_id, flatten_concepts, load_knowledge
from app.services.mastery_service import record_lesson_result

STAGES = ["motivate", "establish", "connect", "verify"]


def read_data(session) -> dict:
    try:
        data = json.loads(session.data_json or "{}")
    except (TypeError, ValueError):
        data = {}
    data.setdefault("history", [])
    return data


def public_question(question):
    if not question:
        return None
    return {key: question[key] for key in ("question", "options", "concept_id", "difficulty") if key in question}


def serialize(session) -> dict:
    data = read_data(session)
    history = data["history"]
    check = data.get("check")
    return {
        "id": session.id,
        "course_id": session.course_id,
        "concept_id": session.concept_id,
        "stage": session.current_stage,
        "status": session.status,
        "stages": STAGES,
        "history": history,
        "content": history[-1]["content"] if history else "",
        "check_question": public_question(data.get("check_question")),
        "check_result": check,
        "reflection": data.get("reflection", ""),
        "sources": data.get("context_refs", []),
    }


async def _stage_content(course, concept, stage, previous=""):
    context = await run_in_threadpool(retrieve_for_concepts, course.id, [concept], 4, 9000)
    all_concepts = flatten_concepts(load_knowledge(course))
    return await teach_stage(concept, stage, context, previous, all_concepts, course_id=course.id)


def _sources(course_id, concept):
    refs = []
    for chunk in course_store(course_id).search(f"{concept.get('name', '')}. {concept.get('definition', '')}", 3):
        ref = {"document_name": chunk["document_name"], "page": chunk["page_start"]}
        if ref not in refs:
            refs.append(ref)
    return refs


async def create(db, course, concept):
    content = await _stage_content(course, concept, "motivate")
    data = {
        "history": [{"stage": "motivate", "content": content["content"]}],
        "context_refs": await run_in_threadpool(_sources, course.id, concept),
    }
    session = TeachingSession(
        id=str(uuid.uuid4()),
        course_id=course.id,
        concept_id=concept_id(concept),
        current_stage="motivate",
        data_json=json.dumps(data, ensure_ascii=False),
    )
    db.add(session)
    db.commit()
    return session


async def advance(db, course, session, concept):
    data = read_data(session)
    index = STAGES.index(session.current_stage) if session.current_stage in STAGES else 0

    if index >= len(STAGES) - 1:
        session.status = "completed"
        db.commit()
        return session

    stage = STAGES[index + 1]
    previous = "\n\n".join(f"[{item['stage']}] {item['content'][:600]}" for item in data["history"][-2:])
    content = await _stage_content(course, concept, stage, previous)

    data["history"].append({"stage": stage, "content": content["content"]})
    if content.get("check_question"):
        data["check_question"] = content["check_question"]
    session.current_stage = stage
    session.data_json = json.dumps(data, ensure_ascii=False)
    db.commit()
    return session


def check(db, session, choice: str | None, reflection: str | None):
    """Grade the verify question (once) and/or save a written reflection."""
    data = read_data(session)
    response = {}

    if reflection is not None:
        data["reflection"] = reflection.strip()[:4000]
        response["reflection_saved"] = True

    if choice is not None:
        question = data.get("check_question")
        if not question:
            raise ValueError("This lesson has no check question yet.")
        if choice not in question.get("options", {}):
            raise ValueError("Choose one of the answer options.")
        # The first answer is final: the correct one is shown right after it.
        if "check" not in data:
            correct = choice == question.get("correct_answer")
            data["check"] = {
                "answer": choice,
                "correct": correct,
                "correct_answer": question.get("correct_answer"),
                "explanation": question.get("explanation", ""),
            }
            record_lesson_result(db, session.course_id, session.concept_id, correct)
        response["check_result"] = data["check"]

    session.data_json = json.dumps(data, ensure_ascii=False)
    db.commit()
    return response
