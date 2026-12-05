import json
import uuid

from starlette.concurrency import run_in_threadpool

from app.agents.tutor import generate_questions
from app.core.errors import CourseGoneError
from app.models.models import Course, Exam
from app.rag.retriever import retrieve_for_concepts
from app.services.concepts import concept_id, flatten_concepts, load_knowledge, spread_pick
from app.services.grading_service import grade
from app.services.mastery_service import mastery_map, record_result

# Weak concepts come first in an exam.
WEAKNESS_ORDER = {"misconception": 0, "uncertain": 1, "not_assessed": 2, "established": 3}


def pick_exam_concepts(concepts, mastery, count):
    """Half the exam targets the weakest concepts, the rest covers the whole course."""
    weak_first = sorted(
        concepts,
        key=lambda c: WEAKNESS_ORDER.get(mastery.get(concept_id(c), {}).get("status", "not_assessed"), 2),
    )
    focus = [c for c in weak_first if mastery.get(concept_id(c), {}).get("status") in ("misconception", "uncertain")]
    focus = focus[: count // 2]
    rest = [c for c in concepts if c not in focus]
    return focus + spread_pick(rest, count - len(focus))


async def start(db, course, count=8):
    concepts = flatten_concepts(load_knowledge(course))
    targets = pick_exam_concepts(concepts, mastery_map(db, course.id), count)
    context = await run_in_threadpool(retrieve_for_concepts, course.id, targets, 2)

    questions = await generate_questions(context, targets or concepts, count, "exam")
    for question in questions:
        question["id"] = str(uuid.uuid4())

    # The course may have been deleted while the AI was writing.
    if db.get(Course, course.id) is None:
        raise CourseGoneError("This course was deleted.")
    exam = Exam(id=str(uuid.uuid4()), course_id=course.id, questions_json=json.dumps(questions, ensure_ascii=False), status="active")
    db.add(exam)
    db.commit()
    return exam


def submit(db, exam, answers):
    if exam.status == "graded":
        return json.loads(exam.results_json)
    questions = json.loads(exam.questions_json)
    result = grade(questions, answers)
    # Only one request may grade the exam (protects against double submits).
    updated = (
        db.query(Exam)
        .filter_by(id=exam.id, status="active")
        .update({"status": "graded", "answers_json": json.dumps(answers), "results_json": json.dumps(result, ensure_ascii=False)})
    )
    db.commit()
    if updated:
        record_result(db, exam.course_id, result)
        return result
    db.refresh(exam)
    return json.loads(exam.results_json)
