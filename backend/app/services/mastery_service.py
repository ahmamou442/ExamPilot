"""Tracks how well the student knows each concept.

Every answer is stored as evidence (1 = right, 0 = wrong). Only the most
recent answers count, so a student who improves sees their status improve.

Statuses:
  not_assessed  - no answers yet
  misconception - mostly wrong answers
  uncertain     - some right answers, or only one right answer so far
  established   - at least 2 recent answers and 75% or more right

A passed lesson (right answer to its check question) is strong proof: it
replaces the older answers and marks the concept as established. A later
mistake in a quiz brings it back to uncertain.
"""

import json
import uuid

from app.models.models import Mastery

RECENT = 6
# Evidence left by a passed lesson: counts as two right answers.
LESSON_PASSED = [1, 1]


def read_evidence(row) -> list[int]:
    try:
        data = json.loads(row.evidence_json or "[]")
    except (TypeError, ValueError):
        return []
    # Older versions stored {"total": n, "correct": n}.
    if isinstance(data, dict):
        correct = int(data.get("correct", 0))
        total = int(data.get("total", 0))
        # Spread right and wrong answers evenly so the recent window keeps the same ratio.
        return [
            1 if round((i + 1) * correct / total) > round(i * correct / total) else 0
            for i in range(total)
        ] if total else []
    return [1 if value else 0 for value in data if value in (0, 1, True, False)]


def status_for(evidence: list[int]) -> str:
    recent = evidence[-RECENT:]
    if not recent:
        return "not_assessed"
    ratio = sum(recent) / len(recent)
    if len(recent) >= 2 and ratio >= 0.75:
        return "established"
    if ratio >= 0.5:
        return "uncertain"
    return "misconception"


def record_answers(db, course_id, answers: list[tuple[str, bool]]):
    """Add evidence. `answers` is a list of (concept_id, was_correct)."""
    rows = {}
    for concept, correct in answers:
        concept = str(concept)
        row = rows.get(concept) or db.query(Mastery).filter_by(course_id=course_id, concept_id=concept).first()
        if row is None:
            row = Mastery(id=str(uuid.uuid4()), course_id=course_id, concept_id=concept, evidence_json="[]")
            db.add(row)
        rows[concept] = row
        evidence = read_evidence(row) + [1 if correct else 0]
        row.evidence_json = json.dumps(evidence[-RECENT * 2:])
        row.status = status_for(evidence)
    db.commit()


def record_lesson_result(db, course_id, concept: str, correct: bool):
    """Evidence from a lesson's check question."""
    if not correct:
        record_answers(db, course_id, [(concept, False)])
        return
    concept = str(concept)
    row = db.query(Mastery).filter_by(course_id=course_id, concept_id=concept).first()
    if row is None:
        row = Mastery(id=str(uuid.uuid4()), course_id=course_id, concept_id=concept)
        db.add(row)
    # Mistakes made before the lesson no longer count.
    row.evidence_json = json.dumps(LESSON_PASSED)
    row.status = status_for(LESSON_PASSED)
    db.commit()


def record_result(db, course_id, result: dict):
    """Add the evidence of a graded quiz (see grading_service.grade)."""
    record_answers(db, course_id, [(item["concept_id"], item["correct"]) for item in result.get("details", [])])


def mastery_map(db, course_id) -> dict:
    """{concept_id: {"status", "correct", "total"}} using the recent answers."""
    result = {}
    for row in db.query(Mastery).filter_by(course_id=course_id).all():
        recent = read_evidence(row)[-RECENT:]
        result[row.concept_id] = {"status": status_for(recent), "correct": sum(recent), "total": len(recent)}
    return result


def summarize(concept_ids: list[str], mastery: dict) -> dict:
    counts = {"established": 0, "uncertain": 0, "misconception": 0, "not_assessed": 0}
    for cid in concept_ids:
        counts[mastery.get(cid, {}).get("status", "not_assessed")] += 1
    counts["total"] = len(concept_ids)
    return counts
