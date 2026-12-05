import json
import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_course_or_404
from app.core.config import MAX_UPLOAD_MB
from app.core.errors import AIServiceError
from app.db.session import get_db
from app.models.models import Course, Diagnostic, Exam, iso
from app.services import study_plan_service
from app.services.concepts import concept_id, flatten_concepts, load_knowledge
from app.services.course_service import delete_course, document_summaries, process_course, remove_failed_course
from app.services.mastery_service import mastery_map, summarize

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/courses", tags=["courses"])

MAX_FILES = 10


def course_summary(db, course: Course) -> dict:
    concepts = [concept_id(c) for c in flatten_concepts(load_knowledge(course))]
    return {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "status": course.status,
        "created_at": iso(course.created_at),
        "concepts_count": len(concepts),
        "mastery_summary": summarize(concepts, mastery_map(db, course.id)),
    }


def assessment_history(db, course_id: str) -> list[dict]:
    items = []
    for kind, model, done in (("diagnostic", Diagnostic, "completed"), ("exam", Exam, "graded")):
        for obj in db.query(model).filter_by(course_id=course_id).order_by(model.created_at.desc()).limit(10):
            results = json.loads(obj.results_json or "{}") if obj.status == done else {}
            items.append({
                "id": obj.id,
                "kind": kind,
                "status": "completed" if obj.status == done else "active",
                "percentage": results.get("percentage"),
                "score": results.get("score"),
                "total": results.get("total") or len(json.loads(obj.questions_json or "[]")),
                "created_at": iso(obj.created_at),
            })
    items.sort(key=lambda item: item["created_at"], reverse=True)
    return items[:10]


@router.post("/upload")
async def upload_course(
    files: list[UploadFile] = File(...),
    title: str = Form(default=""),
    db: Session = Depends(get_db),
):
    if not files:
        raise HTTPException(status_code=400, detail="Upload at least one PDF.")
    if len(files) > MAX_FILES:
        raise HTTPException(status_code=400, detail=f"Upload at most {MAX_FILES} PDFs at a time.")

    uploads: list[tuple[str, bytes]] = []
    limit = MAX_UPLOAD_MB * 1024 * 1024
    for file in files:
        filename = Path(file.filename or "").name
        if not filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail=f"{filename or 'This file'} is not a PDF. Only PDF files are supported.")
        data = await file.read(limit + 1)
        await file.close()
        if not data:
            raise HTTPException(status_code=400, detail=f"{filename} is empty.")
        if len(data) > limit:
            raise HTTPException(status_code=413, detail=f"{filename} is larger than the {MAX_UPLOAD_MB} MB limit.")
        if not data.startswith(b"%PDF"):
            raise HTTPException(status_code=400, detail=f"{filename} is not a valid PDF file.")
        uploads.append((filename, data))

    course = Course(
        id=str(uuid.uuid4()),
        title=title.strip()[:160] or Path(uploads[0][0]).stem or "Untitled course",
        status="processing",
    )
    db.add(course)
    db.commit()

    try:
        await process_course(db, course, uploads)
    except ValueError as exc:
        remove_failed_course(db, course.id)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except AIServiceError:
        remove_failed_course(db, course.id)
        raise
    except Exception as exc:
        logger.exception("Unexpected error while processing course %s", course.id)
        remove_failed_course(db, course.id)
        raise HTTPException(
            status_code=500,
            detail="Something went wrong while reading these files. The backend terminal shows the details.",
        ) from exc

    return get_course(course.id, db)


@router.get("")
def list_courses(db: Session = Depends(get_db)):
    courses = db.query(Course).order_by(Course.created_at.desc()).all()
    return [course_summary(db, course) for course in courses]


@router.get("/{cid}")
def get_course(cid: str, db: Session = Depends(get_db)):
    course = get_course_or_404(db, cid)
    return {
        **course_summary(db, course),
        "knowledge_map": load_knowledge(course),
        "mastery": mastery_map(db, course.id),
        "documents": document_summaries(course.id),
        "assessments": assessment_history(db, course.id),
        "study_plan": study_plan_service.latest(db, course),
    }


@router.get("/{cid}/knowledge-map")
def get_knowledge_map(cid: str, db: Session = Depends(get_db)):
    return load_knowledge(get_course_or_404(db, cid))


@router.post("/{cid}/study-plan")
async def create_study_plan(cid: str, db: Session = Depends(get_db)):
    course = get_course_or_404(db, cid, ready=True)
    return await study_plan_service.generate(db, course)


@router.get("/{cid}/study-plan")
def get_study_plan(cid: str, db: Session = Depends(get_db)):
    return study_plan_service.latest(db, get_course_or_404(db, cid))


@router.delete("/{cid}")
def remove_course(cid: str, db: Session = Depends(get_db)):
    delete_course(db, get_course_or_404(db, cid))
    return {"deleted": True}
