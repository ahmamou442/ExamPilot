"""Rewards that keep students coming back: points, levels, a daily streak and badges.

Everything is computed from what the student already did (quizzes, lessons,
mastery), so there is nothing extra to store and nothing can get out of sync.
"""

import json
from datetime import date, datetime, timedelta, timezone

from app.models.models import Diagnostic, Exam, Mastery, TeachingSession

POINTS_PER_CORRECT_ANSWER = 10
POINTS_PER_LESSON_PASSED = 50
POINTS_PER_CONCEPT_UNDERSTOOD = 25
POINTS_PER_LEVEL = 200

BADGES = [
    ("first_step", "First step", "Finish your first knowledge check."),
    ("lesson_learned", "Lesson learned", "Answer a lesson's check question correctly."),
    ("five_concepts", "Five concepts", "Get five concepts marked as understood."),
    ("exam_ready", "Exam ready", "Score 80% or more on a practice exam."),
    ("perfect_score", "Perfect score", "Get every question right in a quiz."),
    ("streak_3", "Three-day streak", "Study three days in a row."),
]


def _results(row) -> dict:
    try:
        data = json.loads(row.results_json or "{}")
    except (TypeError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _day(value: datetime | None) -> date | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).date()


def streak_length(days: set[date], today: date) -> int:
    """Days in a row with some study, ending today (or yesterday: today isn't over yet)."""
    current = today if today in days else today - timedelta(days=1)
    length = 0
    while current in days:
        length += 1
        current -= timedelta(days=1)
    return length


def compute_rewards(db, today: date | None = None) -> dict:
    today = today or datetime.now(timezone.utc).date()
    days: set[date] = set()
    correct_answers = 0
    checks_done = 0
    perfect = False
    great_exam = False

    for kind, model, done in (("check", Diagnostic, "completed"), ("exam", Exam, "graded")):
        for row in db.query(model).filter_by(status=done).all():
            result = _results(row)
            score, total = int(result.get("score", 0) or 0), int(result.get("total", 0) or 0)
            correct_answers += score
            perfect = perfect or (total > 0 and score == total)
            if kind == "check":
                checks_done += 1
            elif total and score / total >= 0.8:
                great_exam = True
            days.add(_day(row.created_at))

    passed = set()  # each concept's lesson counts once, so points can't be farmed
    for session in db.query(TeachingSession).all():
        try:
            check = json.loads(session.data_json or "{}").get("check") or {}
        except (TypeError, ValueError, AttributeError):
            check = {}
        if check:
            days.add(_day(session.created_at))
            if check.get("correct"):
                passed.add((session.course_id, session.concept_id))

    lessons_passed = len(passed)
    understood = db.query(Mastery).filter_by(status="established").count()
    days.discard(None)
    streak = streak_length(days, today)

    points = (
        correct_answers * POINTS_PER_CORRECT_ANSWER
        + lessons_passed * POINTS_PER_LESSON_PASSED
        + understood * POINTS_PER_CONCEPT_UNDERSTOOD
    )
    earned = {
        "first_step": checks_done > 0,
        "lesson_learned": lessons_passed > 0,
        "five_concepts": understood >= 5,
        "exam_ready": great_exam,
        "perfect_score": perfect,
        "streak_3": streak >= 3,
    }
    return {
        "points": points,
        "level": points // POINTS_PER_LEVEL + 1,
        "level_progress": points % POINTS_PER_LEVEL,
        "points_per_level": POINTS_PER_LEVEL,
        "streak_days": streak,
        "lessons_passed": lessons_passed,
        "concepts_understood": understood,
        "badges": [
            {"id": key, "name": name, "description": description, "earned": earned[key]}
            for key, name, description in BADGES
        ],
    }
