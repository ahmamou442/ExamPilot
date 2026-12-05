"""Small helpers for working with the concepts of a course knowledge map.

A concept is identified by its name (the "concept id" used everywhere).
"""

import json
import re


def load_knowledge(course) -> dict:
    try:
        knowledge = json.loads(course.knowledge_json or "{}")
    except (TypeError, ValueError):
        knowledge = {}
    return knowledge if isinstance(knowledge, dict) else {}


def flatten_concepts(knowledge: dict) -> list[dict]:
    concepts = []
    for chapter in knowledge.get("chapters", []) or []:
        if not isinstance(chapter, dict):
            continue
        for concept in chapter.get("concepts", []) or []:
            if isinstance(concept, dict) and concept.get("name"):
                concepts.append({**concept, "chapter": chapter.get("title", "")})
    return concepts


def concept_id(concept: dict) -> str:
    return str(concept.get("id") or concept.get("name") or "").strip()


def normalize_knowledge(knowledge: dict) -> dict:
    """Give every concept an id and a unique name, and drop empty chapters."""
    used: set[str] = set()
    chapters = []
    for chapter in knowledge.get("chapters", []) or []:
        if not isinstance(chapter, dict):
            continue
        concepts = []
        for concept in chapter.get("concepts", []) or []:
            if not isinstance(concept, dict):
                continue
            name = str(concept.get("name", "")).strip()
            if not name:
                continue
            unique = name
            number = 2
            while unique.lower() in used:
                unique = f"{name} ({number})"
                number += 1
            used.add(unique.lower())
            concepts.append({**concept, "name": unique, "id": unique})
        if concepts:
            chapters.append({**chapter, "concepts": concepts})
    return {**knowledge, "chapters": chapters}


def _words(text: str) -> set[str]:
    return {word for word in re.findall(r"[^\W_]+", text.lower()) if len(word) > 2}


def match_concept(name: str, concepts: list[dict]) -> str | None:
    """Find the course concept an AI-written concept name refers to."""
    if not concepts:
        return None
    wanted = (name or "").strip().lower()
    ids = [concept_id(concept) for concept in concepts]

    for cid in ids:
        if cid.lower() == wanted:
            return cid
    for cid in ids:
        if wanted and (wanted in cid.lower() or cid.lower() in wanted):
            return cid

    wanted_words = _words(wanted)
    best, best_score = None, 0
    for cid in ids:
        score = len(wanted_words & _words(cid))
        if score > best_score:
            best, best_score = cid, score
    return best


def find_concept(knowledge: dict, cid: str) -> dict | None:
    for concept in flatten_concepts(knowledge):
        if concept_id(concept) == cid or concept.get("name") == cid:
            return concept
    return None


def spread_pick(items: list, count: int) -> list:
    """Pick `count` items spread evenly over the list (keeps chapter variety)."""
    if count >= len(items):
        return list(items)
    step = len(items) / count
    return [items[int(i * step)] for i in range(count)]
