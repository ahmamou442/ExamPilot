import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import router
from app.api.routes.dashboard import ai_status
from app.core.config import CORS_ORIGINS
from app.core.errors import AIServiceError, CourseGoneError
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models import models

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

Base.metadata.create_all(bind=engine)


def mark_interrupted_uploads():
    """A course still 'processing' at startup was interrupted by a restart."""
    with SessionLocal() as db:
        db.query(models.Course).filter_by(status="processing").update({"status": "failed"})
        db.commit()


mark_interrupted_uploads()

app = FastAPI(
    title="ExamPilot API",
    version="0.2.0",
    description="Upload course PDFs, map the concepts, test yourself and learn what you missed.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)


@app.exception_handler(AIServiceError)
async def ai_error_handler(request: Request, exc: AIServiceError):
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(CourseGoneError)
async def course_gone_handler(request: Request, exc: CourseGoneError):
    return JSONResponse(status_code=404, content={"detail": str(exc) or "This course no longer exists."})


@app.get("/health")
def health():
    return ai_status()
