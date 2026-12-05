from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import AI_ENABLED, DEMO_MODE, LLM_PROVIDER, MODEL
from app.db.session import get_db
from app.models.models import Course, Diagnostic, Exam
from app.services.concepts import concept_id, flatten_concepts, load_knowledge
from app.services.mastery_service import mastery_map, summarize
from app.services.rewards_service import compute_rewards

router = APIRouter(tags=["dashboard"])

STATUS_ORDER = {"misconception": 0, "uncertain": 1, "not_assessed": 2}


def ai_status():
    return {
        "status": "ok",
        "demo_mode": DEMO_MODE,
        "ai_enabled": AI_ENABLED,
        "provider": LLM_PROVIDER if AI_ENABLED else None,
        "model": MODEL if AI_ENABLED else None,
    }


@router.get("/health")
def health():
    return ai_status()


@router.get("/rewards")
def rewards(db: Session = Depends(get_db)):
    """Points, level, daily streak and badges earned so far."""
    return compute_rewards(db)


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)):
    """Progress across all courses, plus the concepts worth studying next."""
    rows = []
    next_up = []
    for course in db.query(Course).order_by(Course.created_at.desc()).all():
        concepts = flatten_concepts(load_knowledge(course))
        ids = [concept_id(c) for c in concepts]
        mastery = mastery_map(db, course.id)
        rows.append({
            "id": course.id,
            "title": course.title,
            "status": course.status,
            "concepts_count": len(ids),
            "mastery_summary": summarize(ids, mastery),
            "exams_count": db.query(Exam).filter_by(course_id=course.id, status="graded").count(),
            "checks_count": db.query(Diagnostic).filter_by(course_id=course.id, status="completed").count(),
        })
        for concept in concepts:
            status = mastery.get(concept_id(concept), {}).get("status", "not_assessed")
            if status in STATUS_ORDER:
                next_up.append({
                    "course_id": course.id,
                    "course_title": course.title,
                    "concept_id": concept_id(concept),
                    "definition": concept.get("definition", ""),
                    "status": status,
                })

    # Wrong answers first, then shaky ones, then untouched concepts.
    next_up.sort(key=lambda item: STATUS_ORDER[item["status"]])
    return {**ai_status(), "courses": rows, "next_up": next_up[:5]}
