import json
import uuid

from starlette.concurrency import run_in_threadpool

from app.agents.coach import create_plan
from app.models.models import StudyPlan, iso
from app.rag.retriever import retrieve_for_concepts
from app.services.concepts import concept_id, flatten_concepts, load_knowledge, match_concept
from app.services.mastery_service import mastery_map


def concepts_with_status(db, course):
    mastery = mastery_map(db, course.id)
    return [
        {
            "name": concept_id(concept),
            "status": mastery.get(concept_id(concept), {}).get("status", "not_assessed"),
            "correct": mastery.get(concept_id(concept), {}).get("correct", 0),
            "answered": mastery.get(concept_id(concept), {}).get("total", 0),
        }
        for concept in flatten_concepts(load_knowledge(course))
    ]


async def generate(db, course):
    items = concepts_with_status(db, course)
    weak = [item for item in items if item["status"] != "established"][:6]
    concepts = flatten_concepts(load_knowledge(course))
    targets = [c for c in concepts if concept_id(c) in {item["name"] for item in weak}]
    context = await run_in_threadpool(retrieve_for_concepts, course.id, targets, 1, 8000)

    plan = await create_plan(context, items)
    # Keep concept links only when they point to a real concept.
    for task in plan.get("tasks", []):
        if task.get("concept_id"):
            task["concept_id"] = match_concept(task["concept_id"], concepts)

    obj = StudyPlan(id=str(uuid.uuid4()), course_id=course.id, plan_json=json.dumps(plan, ensure_ascii=False))
    db.add(obj)
    db.commit()
    return {**plan, "created_at": iso(obj.created_at)}


def latest(db, course):
    obj = db.query(StudyPlan).filter_by(course_id=course.id).order_by(StudyPlan.created_at.desc()).first()
    if not obj:
        return None
    return {**json.loads(obj.plan_json), "created_at": iso(obj.created_at)}
