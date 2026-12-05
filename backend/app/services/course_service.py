import json
import re
import shutil
import uuid

from starlette.concurrency import run_in_threadpool

from app.agents.analyst import analyze_course
from app.core.config import DATA_DIR
from app.models.models import Course, Diagnostic, Document, Exam, Mastery, StudyPlan, TeachingSession
from app.rag.chunker import chunk_pages
from app.rag.pdf_extractor import extract_pdf
from app.rag.text_cleaner import clean_text
from app.rag.vector_store import CourseVectorStore
from app.services.concepts import normalize_knowledge


def course_folder(course_id):
    return DATA_DIR / "courses" / course_id


def safe_filename(name: str, used: set[str]) -> str:
    """Keep a readable file name that is safe on every OS and unique in this course."""
    stem, _, ext = name.rpartition(".")
    stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", stem or name).strip(" .") or "document"
    candidate = f"{stem}.pdf"
    number = 2
    while candidate.lower() in used:
        candidate = f"{stem} ({number}).pdf"
        number += 1
    used.add(candidate.lower())
    return candidate


def _extract_and_index(folder, uploads):
    """Slow, blocking work (PDF parsing + embeddings). Runs in a worker thread."""
    (folder / "documents").mkdir(parents=True, exist_ok=True)
    (folder / "extracted").mkdir(parents=True, exist_ok=True)

    all_pages = []
    saved = []
    used: set[str] = set()
    for original_name, data in uploads:
        filename = safe_filename(original_name, used)
        pages = extract_pdf(data, filename)
        for page in pages:
            page["text"] = clean_text(page["text"])
        pages = [page for page in pages if page["text"]]
        all_pages.extend(pages)

        path = folder / "documents" / filename
        path.write_bytes(data)
        (folder / "extracted" / f"{filename}.json").write_text(
            json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        saved.append((filename, path))

    chunks = chunk_pages(all_pages)
    if not chunks:
        raise ValueError("No readable text was found in these PDFs.")
    (folder / "corpus.json").write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    CourseVectorStore(folder / "vectors").build(chunks)
    return saved, chunks


async def process_course(db, course, uploads):
    folder = course_folder(course.id)
    saved, chunks = await run_in_threadpool(_extract_and_index, folder, uploads)

    for filename, path in saved:
        db.add(Document(id=str(uuid.uuid4()), course_id=course.id, filename=filename, file_path=str(path)))

    analysis = normalize_knowledge(await analyze_course(course.title, chunks))
    course.knowledge_json = json.dumps(analysis, ensure_ascii=False)
    course.description = analysis.get("description", "")
    course.status = "ready"
    db.commit()
    return analysis


def document_summaries(course_id):
    """File names and number of readable pages of each uploaded PDF."""
    folder = course_folder(course_id) / "extracted"
    result = []
    if folder.exists():
        for file in sorted(folder.glob("*.json")):
            try:
                pages = json.loads(file.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pages = []
            result.append({"filename": file.name[:-5], "pages": len(pages)})
    return result


def delete_course(db, course):
    """Delete a course with everything that belongs to it."""
    for model in (Diagnostic, Exam, TeachingSession, StudyPlan, Mastery, Document):
        db.query(model).filter(model.course_id == course.id).delete(synchronize_session=False)
    db.delete(course)
    db.commit()
    shutil.rmtree(course_folder(course.id), ignore_errors=True)


def remove_failed_course(db, course_id):
    db.rollback()
    course = db.get(Course, course_id)
    if course:
        delete_course(db, course)
    else:
        shutil.rmtree(course_folder(course_id), ignore_errors=True)
