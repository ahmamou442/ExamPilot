from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_course_or_404
from app.db.session import get_db
from app.models.models import TeachingSession
from app.services.concepts import find_concept, load_knowledge
from app.services.teaching_service import advance, check, create, serialize

router = APIRouter(prefix="/teaching-sessions", tags=["teaching"])


class CreateTeachingSession(BaseModel):
    course_id: str
    concept_id: str


class TeachingCheck(BaseModel):
    choice: Optional[str] = None
    reflection: Optional[str] = None
    # Older clients sent {"answer": {"text": "..."}}.
    answer: Optional[dict] = None


def get_session_or_404(db, sid):
    session = db.get(TeachingSession, sid)
    if not session:
        raise HTTPException(status_code=404, detail="Lesson not found.")
    return session


def concept_or_404(course, cid):
    concept = find_concept(load_knowledge(course), cid)
    if not concept:
        raise HTTPException(status_code=404, detail="This concept is not part of the course.")
    return concept


@router.post("")
async def create_session(payload: CreateTeachingSession, db: Session = Depends(get_db)):
    course = get_course_or_404(db, payload.course_id, ready=True)
    concept = concept_or_404(course, payload.concept_id)
    session = await create(db, course, concept)
    return serialize(session)


@router.get("/{sid}")
def get_session(sid: str, db: Session = Depends(get_db)):
    return serialize(get_session_or_404(db, sid))


@router.post("/{sid}/advance")
async def advance_session(sid: str, db: Session = Depends(get_db)):
    session = get_session_or_404(db, sid)
    if session.status == "completed":
        return serialize(session)
    course = get_course_or_404(db, session.course_id, ready=True)
    session = await advance(db, course, session, concept_or_404(course, session.concept_id))
    return serialize(session)


@router.post("/{sid}/check")
def check_answer(sid: str, payload: TeachingCheck, db: Session = Depends(get_db)):
    session = get_session_or_404(db, sid)
    reflection = payload.reflection
    if reflection is None and payload.answer:
        reflection = str(payload.answer.get("text", ""))
    if payload.choice is None and reflection is None:
        raise HTTPException(status_code=400, detail="Send an answer choice or a reflection.")
    try:
        return check(db, session, payload.choice, reflection)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
