"""Shared helpers for the API routes."""

import json

from fastapi import HTTPException

from app.models.models import Course, iso


def get_course_or_404(db, cid: str, *, ready: bool = False) -> Course:
    course = db.get(Course, cid)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found.")
    if ready and course.status != "ready":
        raise HTTPException(status_code=409, detail="This course is not ready yet.")
    return course


def require_concepts(course: Course):
    """Quizzes need at least one concept to ask about."""
    from app.services.concepts import flatten_concepts, load_knowledge

    if not flatten_concepts(load_knowledge(course)):
        raise HTTPException(
            status_code=422,
            detail="No concepts were found in this course, so there is nothing to quiz you on. "
            "Upload PDFs with more text (or add an AI key) and try again.",
        )


def public_questions(questions: list[dict]) -> list[dict]:
    """Questions without their answers, safe to send to the browser."""
    hidden = {"correct_answer", "explanation", "source_refs"}
    return [{key: value for key, value in question.items() if key not in hidden} for question in questions]


def serialize_assessment(obj, kind: str, course: Course | None, done_status: str) -> dict:
    questions = json.loads(obj.questions_json or "[]")
    done = obj.status == done_status
    return {
        "id": obj.id,
        "kind": kind,
        "course_id": obj.course_id,
        "course_title": course.title if course else "",
        "status": "completed" if done else "active",
        "questions": public_questions(questions),
        "answers": json.loads(obj.answers_json or "{}"),
        "results": json.loads(obj.results_json or "{}") if done else None,
        "created_at": iso(obj.created_at),
    }
