"""Quick check that the AI provider in backend/.env works with every agent.

Run from the backend folder:
    python -m scripts.check_ai
"""

import asyncio

from app.agents.analyst import analyze_course
from app.agents.coach import create_plan
from app.agents.tutor import generate_questions, teach_stage
from app.core.config import AI_ENABLED, LLM_PROVIDER, MODEL

CHUNKS = [
    {
        "id": "chunk-1",
        "document_name": "Python_Basics.pdf",
        "page_start": 1,
        "text": "A variable is a named reference to a value. Python supports integers, floats, strings "
        "and booleans. A function is a reusable block of code defined using def.",
    },
    {
        "id": "chunk-2",
        "document_name": "Python_Basics.pdf",
        "page_start": 2,
        "text": "A conditional statement uses if, elif and else to control program execution. "
        "A loop repeats instructions. Python provides for loops and while loops.",
    },
]
CONTEXT = "\n\n".join(chunk["text"] for chunk in CHUNKS)
CONCEPTS = [
    {"name": "Variables", "definition": "A named reference to a value."},
    {"name": "Functions", "definition": "A reusable block of code defined with def."},
    {"name": "Conditionals", "definition": "if / elif / else control which code runs."},
]


async def step(title, coroutine, check):
    print(f"\n== {title}")
    try:
        result = await coroutine
        check(result)
        print("PASS")
        print(result)
    except Exception as error:  # show every failure, keep going
        print("FAIL:", repr(error))


async def main():
    print(f"AI enabled: {AI_ENABLED} ({LLM_PROVIDER} / {MODEL})")
    await step("Course analyst", analyze_course("Python Basics", CHUNKS), lambda r: r["chapters"] or 1 / 0)
    await step("Question writer", generate_questions(CONTEXT, CONCEPTS, 2, "diagnostic"), lambda r: len(r) == 2 or 1 / 0)
    await step("Tutor (verify stage)", teach_stage(CONCEPTS[0], "verify", CONTEXT, "", CONCEPTS), lambda r: r["check_question"] or 1 / 0)
    await step(
        "Study coach",
        create_plan(CONTEXT, [{"name": "Functions", "status": "misconception"}, {"name": "Variables", "status": "established"}]),
        lambda r: r["tasks"] or 1 / 0,
    )


if __name__ == "__main__":
    asyncio.run(main())
