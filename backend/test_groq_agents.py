
import asyncio
from app.agents.analyst import analyze_course
from app.agents.tutor import generate_questions, teach_stage
from app.agents.coach import create_plan


chunks = [
    {
        "document_name": "Python_Basics.pdf",
        "page_start": 1,
        "text": (
            "A variable is a named reference to a value. "
            "Python supports integers, floats, strings and booleans. "
            "A function is a reusable block of code defined using def."
        )
    },
    {
        "document_name": "Python_Basics.pdf",
        "page_start": 2,
        "text": (
            "A conditional statement uses if, elif and else to control "
            "program execution. A loop repeats instructions. "
            "Python provides for loops and while loops."
        )
    }
]


async def main():
    context = "\n\n".join(chunk["text"] for chunk in chunks)

    print("\n========== COURSE ANALYST ==========")
    try:
        result = await analyze_course("Python Basics", chunks)
        print("Title:", result["title"])
        print("Chapters:", len(result["chapters"]))
        print("Result:", result)
        assert result["chapters"], "No chapters returned"
        print("PASS")
    except Exception as error:
        print("FAIL:", repr(error))

    concepts = [
        {"name": "Variables"},
        {"name": "Functions"},
        {"name": "Conditionals"}
    ]

    print("\n========== LEARNING TUTOR: QUESTIONS ==========")
    try:
        result = await generate_questions(context, concepts, 2, "diagnostic")
        print("Questions generated:", len(result))
        print("Result:", result)
        assert len(result) == 2, "Expected 2 questions"
        print("PASS")
    except Exception as error:
        print("FAIL:", repr(error))

    print("\n========== LEARNING TUTOR: TEACHING ==========")
    try:
        result = await teach_stage(
            "Python variables",
            "establish",
            context
        )
        print("Result:", result)
        assert result["content"], "Empty teaching content"
        print("PASS")
    except Exception as error:
        print("FAIL:", repr(error))

    print("\n========== STUDY COACH ==========")
    try:
        result = await create_plan(
            context,
            {
                "weak_concepts": ["Functions"],
                "strong_concepts": ["Variables"],
                "score": 50
            }
        )
        print("Result:", result)
        assert result["summary"], "Empty plan summary"
        assert result["tasks"], "No study tasks returned"
        print("PASS")
    except Exception as error:
        print("FAIL:", repr(error))


if __name__ == "__main__":
    asyncio.run(main())
