import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import require_concepts, get_course_or_404, serialize_assessment
from app.db.session import get_db
from app.models.models import Course, Diagnostic
from app.services.diagnostic_service import start, submit

router = APIRouter(tags=["diagnostics"])


class DiagnosticAnswer(BaseModel):
    question_id: str
    answer: str


def get_diagnostic_or_404(db, did):
    obj = db.get(Diagnostic, did)
    if not obj:
        raise HTTPException(status_code=404, detail="Knowledge check not found.")
    return obj


@router.post("/courses/{cid}/diagnostic")
async def start_diagnostic(cid: str, db: Session = Depends(get_db)):
    course = get_course_or_404(db, cid, ready=True)
    require_concepts(course)
    obj = await start(db, course)
    return serialize_assessment(obj, "diagnostic", course, "completed")


@router.get("/diagnostics/{did}")
def get_diagnostic(did: str, db: Session = Depends(get_db)):
    obj = get_diagnostic_or_404(db, did)
    return serialize_assessment(obj, "diagnostic", db.get(Course, obj.course_id), "completed")


@router.post("/diagnostics/{did}/answer")
def answer_diagnostic(did: str, payload: DiagnosticAnswer, db: Session = Depends(get_db)):
    obj = get_diagnostic_or_404(db, did)
    if obj.status != "active":
        raise HTTPException(status_code=409, detail="This knowledge check is already finished.")
    questions = json.loads(obj.questions_json or "[]")
    question = next((item for item in questions if item.get("id") == payload.question_id), None)
    if question is None or payload.answer not in question.get("options", {}):
        raise HTTPException(status_code=400, detail="Invalid question or answer option.")
    result = submit(db, obj, {payload.question_id: payload.answer})
    return {"saved": True, "completed": result is not None, "results": result}


@router.get("/diagnostics/{did}/results")
def diagnostic_results(did: str, db: Session = Depends(get_db)):
    obj = get_diagnostic_or_404(db, did)
    if obj.status != "completed":
        raise HTTPException(status_code=409, detail="This knowledge check is not finished yet.")
    return json.loads(obj.results_json or "{}")
