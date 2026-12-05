from app.core.config import DATA_DIR, QUESTION_CONTEXT_CHARS
from app.rag.vector_store import CourseVectorStore


def course_store(course_id):
    return CourseVectorStore(DATA_DIR / "courses" / course_id / "vectors")


def retrieve(course_id, query, k=5):
    return course_store(course_id).search(query, k)


def retrieve_for_concepts(course_id, concepts, per_concept=2, max_chars=QUESTION_CONTEXT_CHARS):
    """Collect course passages that cover every given concept (no duplicates).

    Returns the joined context text, with a source label before each passage.
    """
    queries = [
        f"{concept.get('name', '')}. {concept.get('definition', '')}".strip()
        for concept in concepts
    ] or ["main ideas, definitions and learning objectives of the course"]

    seen = set()
    passages = []
    for results in course_store(course_id).search_many(queries, per_concept):
        for chunk in results:
            if chunk["id"] not in seen:
                seen.add(chunk["id"])
                passages.append(chunk)

    # Each passage gets an equal share of the budget, so every concept is represented.
    share = max(600, max_chars // max(1, len(passages)))
    parts = [
        f"[{chunk['document_name']} p.{chunk['page_start']}]\n{chunk['text'][:share]}"
        for chunk in passages
    ]
    return "\n\n".join(parts)[:max_chars]
