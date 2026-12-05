import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import require_concepts, get_course_or_404, serialize_assessment
from app.db.session import get_db
from app.models.models import Course, Exam
from app.services.exam_service import start, submit

router = APIRouter(prefix="/exams", tags=["exams"])


class ExamRequest(BaseModel):
    count: int = Field(default=8, ge=3, le=20)


class ExamSubmission(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)


def get_exam_or_404(db, eid):
    exam = db.get(Exam, eid)
    if not exam:
        raise HTTPException(status_code=404, detail="Practice exam not found.")
    return exam


@router.post("/course/{cid}")
async def create_exam(cid: str, payload: ExamRequest | None = None, db: Session = Depends(get_db)):
    course = get_course_or_404(db, cid, ready=True)
    require_concepts(course)
    exam = await start(db, course, (payload or ExamRequest()).count)
    return serialize_assessment(exam, "exam", course, "graded")


@router.get("/{eid}")
def get_exam(eid: str, db: Session = Depends(get_db)):
    exam = get_exam_or_404(db, eid)
    return serialize_assessment(exam, "exam", db.get(Course, exam.course_id), "graded")


@router.post("/{eid}/submit")
def submit_exam(eid: str, payload: ExamSubmission, db: Session = Depends(get_db)):
    exam = get_exam_or_404(db, eid)
    questions = json.loads(exam.questions_json or "[]")
    valid_ids = {question.get("id") for question in questions}
    if set(payload.answers) - valid_ids:
        raise HTTPException(status_code=400, detail="Submission contains an unknown question.")
    for question in questions:
        answer = payload.answers.get(question.get("id"))
        if answer is not None and answer not in question.get("options", {}):
            raise HTTPException(status_code=400, detail="Submission contains an invalid answer option.")
    return submit(db, exam, payload.answers)


@router.get("/{eid}/results")
def exam_results(eid: str, db: Session = Depends(get_db)):
    exam = get_exam_or_404(db, eid)
    if exam.status != "graded":
        raise HTTPException(status_code=409, detail="This exam has not been submitted yet.")
    return json.loads(exam.results_json or "{}")
