from app.agents.tutor import clean_question, demo_questions
from app.services.concepts import match_concept, normalize_knowledge
from app.services.mastery_service import status_for

CONCEPTS = [{"name": "Photosynthesis"}, {"name": "Cell division"}]


def test_clean_question_repairs_letter_formats():
    raw = {
        "question": "What makes glucose?",
        "options": {"a)": "Respiration", "b)": "Photosynthesis", "c)": "Mitosis", "d)": "Diffusion"},
        "correct_answer": "Option B",
        "concept_id": "photosynthesis",
    }
    question = clean_question(raw, CONCEPTS)
    assert question["options"]["B"] == "Photosynthesis"
    assert question["correct_answer"] == "B"
    assert question["concept_id"] == "Photosynthesis"


def test_clean_question_rejects_unknown_answer():
    raw = {"question": "Q?", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_answer": "E"}
    assert clean_question(raw, CONCEPTS) is None


def test_match_concept_by_words():
    assert match_concept("Stages of cell division", CONCEPTS) == "Cell division"


def test_normalize_knowledge_makes_names_unique():
    knowledge = {"chapters": [{"title": "One", "concepts": [{"name": "Cells"}, {"name": "cells"}]}, {"title": "Empty", "concepts": []}]}
    result = normalize_knowledge(knowledge)
    assert [c["id"] for c in result["chapters"][0]["concepts"]] == ["Cells", "cells (2)"]
    assert len(result["chapters"]) == 1


def test_demo_questions_have_varied_answers():
    concepts = [{"name": f"Concept {i}", "definition": f"Definition number {i} of the course."} for i in range(6)]
    questions = demo_questions(concepts, 6)
    assert len({q["correct_answer"] for q in questions}) > 1
    for question in questions:
        assert question["options"][question["correct_answer"]].startswith("Definition number")


def test_demo_questions_do_not_repeat():
    concepts = [{"name": f"Concept {i}", "definition": f"Definition number {i} of the course."} for i in range(3)]
    questions = demo_questions(concepts, 8)
    assert len(questions) == 3
    assert len({q["question"] for q in questions}) == 3


def test_old_evidence_keeps_its_ratio():
    from types import SimpleNamespace
    from app.services.mastery_service import read_evidence

    evidence = read_evidence(SimpleNamespace(evidence_json='{"total": 12, "correct": 8}'))
    assert len(evidence) == 12 and sum(evidence) == 8
    assert status_for(evidence) == "uncertain"  # 4 of the last 6 right


def test_passed_lesson_replaces_old_mistakes():
    from app.services.mastery_service import LESSON_PASSED

    # wrong in the knowledge check, then the lesson is passed -> understood
    assert status_for(LESSON_PASSED) == "established"
    # one later mistake brings it back to review
    assert status_for(LESSON_PASSED + [0]) == "uncertain"


def test_mastery_status_uses_recent_answers():
    assert status_for([]) == "not_assessed"
    assert status_for([1]) == "uncertain"
    assert status_for([0]) == "misconception"
    assert status_for([0, 0, 1, 1, 1, 1, 1, 1]) == "established"


from agents import Model  # noqa: E402  (OpenAI Agents SDK)


class FakeModel(Model):
    """Stands in for OpenAI: plays back scripted answers and records what it was sent."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    async def get_response(self, system_instructions, input, model_settings, tools, output_schema, handoffs, tracing, **kwargs):
        from agents import ModelResponse, Usage

        self.calls.append({"input": input, "tools": [t.name for t in tools]})
        return ModelResponse(output=[self.replies.pop(0)], usage=Usage(), response_id=None)

    def stream_response(self, *args, **kwargs):
        raise NotImplementedError


def _message(text):
    from openai.types.responses import ResponseOutputMessage, ResponseOutputText

    return ResponseOutputMessage(
        id="msg", role="assistant", status="completed", type="message",
        content=[ResponseOutputText(text=text, type="output_text", annotations=[])],
    )


def _tool_call(name, arguments):
    from openai.types.responses import ResponseFunctionToolCall

    return ResponseFunctionToolCall(call_id="call_1", name=name, arguments=arguments, type="function_call", id="fc")


def _use_fake_model(monkeypatch, model):
    from agents import set_tracing_disabled
    from app.agents import runner

    set_tracing_disabled(True)
    monkeypatch.setattr(runner, "LLM_API_KEY", "test-key")
    monkeypatch.setattr(runner, "get_model", lambda: model)


def test_tutor_agent_can_search_the_course(monkeypatch):
    import asyncio
    import json

    from app.agents import tools, tutor

    monkeypatch.setattr(tools, "retrieve", lambda course_id, query, k: [
        {"document_name": "cours.pdf", "page_start": 4, "text": f"Passage about {query} in {course_id}"}
    ])
    model = FakeModel([
        _tool_call("search_course", json.dumps({"query": "adresses mémoire"})),
        _message(json.dumps({"content": "Un pointeur contient une adresse.", "check_question": None})),
    ])
    _use_fake_model(monkeypatch, model)

    concept = {"name": "Pointeurs", "definition": "Variable qui contient une adresse."}
    result = asyncio.run(tutor.teach_stage(concept, "connect", "context", course_id="course-42"))

    assert result["content"] == "Un pointeur contient une adresse."
    assert model.calls[0]["tools"] == ["search_course"]
    # The tool's answer (from the right course) was sent back to the model.
    assert "Passage about adresses mémoire in course-42" in json.dumps(model.calls[1]["input"], ensure_ascii=False)


def test_agent_retries_once_after_an_invalid_answer(monkeypatch):
    import asyncio
    import json

    from app.agents.runner import structured_agent
    from app.schemas.schemas import TeachStageOutput

    model = FakeModel([_message("not json at all"), _message(json.dumps({"content": "ok"}))])
    _use_fake_model(monkeypatch, model)

    output = asyncio.run(structured_agent("Tutor", "Teach.", TeachStageOutput, "Concept: X"))
    assert output.content == "ok" and len(model.calls) == 2

def test_ai_questions_are_cleaned(monkeypatch):
    import asyncio

    from app.agents import tutor
    from app.schemas.schemas import QuestionsOutput

    raw = {"questions": [
        {"question": "Q1?", "options": {"a)": "1", "b)": "2", "c)": "3", "d)": "4"}, "correct_answer": "Option B", "concept_id": "PHOTOSYNTHESIS"},
        {"question": "Q2?", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_answer": "3", "concept_id": "cell division stages"},
        {"question": "Broken?", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_answer": "Z"},
        {"question": "Q3?", "options": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_answer": "D"},
    ]}

    async def fake_agent(*args, **kwargs):
        return QuestionsOutput.model_validate(raw)

    monkeypatch.setattr(tutor, "structured_agent", fake_agent)
    questions = asyncio.run(tutor.generate_questions("context", CONCEPTS, 2, "exam"))
    assert [q["correct_answer"] for q in questions] == ["B", "C"]
    assert [q["concept_id"] for q in questions] == ["Photosynthesis", "Cell division"]


def test_streak_counts_days_in_a_row():
    from datetime import date

    from app.services.rewards_service import streak_length

    today = date(2026, 12, 5)
    assert streak_length(set(), today) == 0
    assert streak_length({date(2026, 12, 5), date(2026, 12, 4), date(2026, 12, 3)}, today) == 3
    # Nothing yet today: yesterday's streak still counts.
    assert streak_length({date(2026, 12, 4), date(2026, 12, 3)}, today) == 2
    # A missed day breaks the streak.
    assert streak_length({date(2026, 12, 5), date(2026, 12, 3)}, today) == 1


def test_offline_map_skips_code_and_document_structure():
    from app.agents.analyst import _looks_like_heading

    assert _looks_like_heading("Déréférencement")
    assert _looks_like_heading("Le modèle TCP/IP")
    for line in ["*p = 10; /* modifie x */", "int x = 42;", "Chapitre 1 — Mémoire et adresses",
                 "Résumé", "Exercices", "Les pointeurs en C · page 2 / 5", "Objectifs du cours"]:
        assert not _looks_like_heading(line), line
