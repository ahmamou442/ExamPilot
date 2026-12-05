import json

from app.agents.prompts import COACH_PROMPT
from app.agents.runner import structured_agent
from app.schemas.schemas import StudyPlanOutput

PRIORITY = {"misconception": "high", "uncertain": "medium", "not_assessed": "medium", "established": "low"}


async def create_plan(context, concepts_with_status):
    output = await structured_agent(
        "Study Coach",
        COACH_PROMPT,
        StudyPlanOutput,
        f"Learner results per concept:\n{json.dumps(concepts_with_status, ensure_ascii=False)}\n\n"
        f"Course context:\n{context}",
    )
    if output:
        return output.model_dump()
    return demo_plan(concepts_with_status)


def demo_plan(concepts_with_status):
    """A plan computed from the results only (used without an AI key)."""
    order = ["misconception", "uncertain", "not_assessed"]
    weak = sorted(
        (item for item in concepts_with_status if item["status"] in order),
        key=lambda item: order.index(item["status"]),
    )
    tasks = []
    for item in weak[:4]:
        if item["status"] == "not_assessed":
            title = f"Learn {item['name']}"
            description = "You have not been tested on this yet. Open the guided lesson, then answer its check question."
        elif item["status"] == "misconception":
            title = f"Relearn {item['name']}"
            description = "Your answers show a misunderstanding. Reread the definition, then redo the lesson's check question."
        else:
            title = f"Strengthen {item['name']}"
            description = "You are partly there. Write the definition from memory, then compare it with the course."
        tasks.append({"title": title, "description": description, "concept_id": item["name"], "priority": PRIORITY[item["status"]]})

    tasks.append({
        "title": "Take a practice exam",
        "description": "Mixed questions show what stuck. Review every explanation, even for right answers.",
        "concept_id": None,
        "priority": "medium" if weak else "high",
    })
    summary = (
        f"Focus on {len(weak)} concept{'s' if len(weak) != 1 else ''} that need work, then test yourself."
        if weak
        else "Everything assessed so far looks solid. Keep it fresh with a practice exam."
    )
    return {"summary": summary, "tasks": tasks}
