import json
import uuid

from starlette.concurrency import run_in_threadpool

from app.agents.tutor import generate_questions
from app.core.errors import CourseGoneError
from app.models.models import Course, Diagnostic
from app.rag.retriever import retrieve_for_concepts
from app.services.concepts import flatten_concepts, load_knowledge, spread_pick
from app.services.grading_service import grade
from app.services.mastery_service import record_result

MAX_QUESTIONS = 8
MIN_QUESTIONS = 5


async def start(db, course):
    concepts = flatten_concepts(load_knowledge(course))
    count = min(MAX_QUESTIONS, max(MIN_QUESTIONS, len(concepts)))
    # One question per concept, spread over all chapters.
    targets = spread_pick(concepts, count)
    context = await run_in_threadpool(retrieve_for_concepts, course.id, targets, 1)

    questions = await generate_questions(context, targets or concepts, count, "diagnostic")
    for question in questions:
        question["id"] = str(uuid.uuid4())

    # The course may have been deleted while the AI was writing.
    if db.get(Course, course.id) is None:
        raise CourseGoneError("This course was deleted.")
    obj = Diagnostic(
        id=str(uuid.uuid4()),
        course_id=course.id,
        questions_json=json.dumps(questions, ensure_ascii=False),
        answers_json="{}",
        status="active",
    )
    db.add(obj)
    db.commit()
    return obj


def submit(db, obj, answer):
    """Save one answer. Grades the check once every question is answered."""
    questions = json.loads(obj.questions_json or "[]")
    answers = json.loads(obj.answers_json or "{}")
    answers.update(answer)
    obj.answers_json = json.dumps(answers)

    expected_ids = {question.get("id") for question in questions}
    if not (expected_ids and expected_ids.issubset(answers)):
        db.commit()
        return None

    result = grade(questions, answers)
    # Only one request may complete the check (protects against double grading).
    updated = (
        db.query(Diagnostic)
        .filter_by(id=obj.id, status="active")
        .update({"status": "completed", "answers_json": obj.answers_json, "results_json": json.dumps(result, ensure_ascii=False)})
    )
    db.commit()
    if updated:
        record_result(db, obj.course_id, result)
        return result
    db.refresh(obj)
    return json.loads(obj.results_json or "{}")
