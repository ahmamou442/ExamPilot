
from app.agents.prompts import ANALYST_PROMPT
from app.agents.runner import structured_agent
from app.schemas.schemas import CourseAnalysis


async def analyze_course(title, chunks):
    context = "\n\n".join(
        f"[{c['document_name']} p.{c['page_start']}] "
        f"{c['text'][:2500]}"
        for c in chunks[:12]
    )

    output = await structured_agent(
        "Course Analyst",
        ANALYST_PROMPT,
        CourseAnalysis,
        f"Course title: {title}\n\nCourse context:\n{context}",
    )

    if output:
        return output.model_dump()

    # Demo mode fallback: approximate structure from extracted text.
    sample = chunks[:12]
    concepts = []

    for i, chunk in enumerate(sample[:8]):
        txt = chunk["text"][:240].replace("\n", " ")

        if len(txt) < 35:
            continue

        name = txt.split(".")[0][:90] or f"Course concept {i + 1}"

        concepts.append({
            "name": name,
            "definition": txt,
            "learning_objective": f"Explain and apply: {name}",
            "prerequisites": [],
            "misconceptions": [],
            "source_refs": [
                f"{chunk['document_name']} page {chunk['page_start']}"
            ],
        })

    return {
        "title": title,
        "description": (
            "Demo-mode analysis generated from extracted text. "
            "Configure a working LLM provider for full AI analysis."
        ),
        "chapters": [
            {
                "title": "Extracted course concepts",
                "description": "Approximate structure in demo mode.",
                "concepts": concepts,
            }
        ],
    }
