import pymupdf as fitz
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

SECTIONS = [
    ("Photosynthesis", "Plants turn light energy into chemical energy stored in glucose. It happens in the chloroplasts of leaf cells."),
    ("Cellular Respiration", "Cells break down glucose to release energy as ATP. Oxygen is used and carbon dioxide is released."),
    ("Mitosis", "A cell divides its nucleus to make two identical daughter cells. It is used for growth and repair."),
    ("Meiosis", "A cell divides twice to make four sex cells with half the chromosomes. It creates genetic variation."),
    ("Enzymes", "Proteins that speed up chemical reactions without being used up. Each enzyme fits one substrate."),
    ("Diffusion", "Particles move from a high concentration to a low concentration until they are evenly spread."),
]


def make_pdf(sections=SECTIONS) -> bytes:
    doc = fitz.open()
    for heading, body in sections:
        page = doc.new_page()
        page.insert_text((72, 72), heading, fontsize=18)
        page.insert_textbox(fitz.Rect(72, 100, 520, 400), body + " " + body, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


@pytest.fixture(scope="module")
def course():
    response = client.post(
        "/api/courses/upload",
        files=[("files", ("biology.pdf", make_pdf(), "application/pdf"))],
        data={"title": "Biology 101"},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_health_reports_demo_mode():
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["demo_mode"] is True


def test_upload_builds_knowledge_map(course):
    assert course["status"] == "ready"
    assert course["title"] == "Biology 101"
    names = [c["name"] for ch in course["knowledge_map"]["chapters"] for c in ch["concepts"]]
    assert "Photosynthesis" in names and "Diffusion" in names
    assert course["documents"] == [{"filename": "biology.pdf", "pages": 6}]
    assert course["mastery_summary"]["not_assessed"] == len(names)


def test_rejects_non_pdf_and_empty_text():
    bad = client.post("/api/courses/upload", files=[("files", ("notes.txt", b"hello", "text/plain"))])
    assert bad.status_code == 400

    doc = fitz.open()
    doc.new_page()
    blank = doc.tobytes()
    response = client.post("/api/courses/upload", files=[("files", ("blank.pdf", blank, "application/pdf"))])
    assert response.status_code == 422
    # The failed upload must not stay in the library.
    assert all(item["title"] != "blank" for item in client.get("/api/courses").json())


def test_diagnostic_flow_updates_mastery(course):
    diag = client.post(f"/api/courses/{course['id']}/diagnostic").json()
    assert len(diag["questions"]) >= 5
    assert "correct_answer" not in diag["questions"][0]

    result = None
    for question in diag["questions"]:
        body = client.post(
            f"/api/diagnostics/{diag['id']}/answer",
            json={"question_id": question["id"], "answer": "A"},
        ).json()
        result = body["results"]
    assert result is not None and result["total"] == len(diag["questions"])
    assert result["details"][0]["question"]

    reloaded = client.get(f"/api/diagnostics/{diag['id']}").json()
    assert reloaded["status"] == "completed" and reloaded["results"]["score"] == result["score"]

    again = client.post(f"/api/diagnostics/{diag['id']}/answer", json={"question_id": diag["questions"][0]["id"], "answer": "A"})
    assert again.status_code == 409

    detail = client.get(f"/api/courses/{course['id']}").json()
    assert detail["mastery"]
    assert detail["assessments"][0]["kind"] == "diagnostic"


def test_exam_flow(course):
    exam = client.post(f"/api/exams/course/{course['id']}", json={"count": 6}).json()
    assert len(exam["questions"]) == 6
    answers = {q["id"]: "B" for q in exam["questions"]}
    result = client.post(f"/api/exams/{exam['id']}/submit", json={"answers": answers}).json()
    assert result["total"] == 6
    assert client.get(f"/api/exams/{exam['id']}").json()["status"] == "completed"


def test_lesson_flow_with_check_question(course):
    lesson = client.post("/api/teaching-sessions", json={"course_id": course["id"], "concept_id": "Mitosis"}).json()
    assert lesson["stage"] == "motivate" and lesson["content"]
    for expected in ("establish", "connect", "verify"):
        lesson = client.post(f"/api/teaching-sessions/{lesson['id']}/advance").json()
        assert lesson["stage"] == expected
    question = lesson["check_question"]
    assert question and "correct_answer" not in question

    choice = next(iter(question["options"]))
    checked = client.post(f"/api/teaching-sessions/{lesson['id']}/check", json={"choice": choice}).json()
    assert checked["check_result"]["correct_answer"] in question["options"]

    # The first answer is final, even if the correct one is sent afterwards.
    right = checked["check_result"]["correct_answer"]
    again = client.post(f"/api/teaching-sessions/{lesson['id']}/check", json={"choice": right}).json()
    assert again["check_result"] == checked["check_result"]

    done = client.post(f"/api/teaching-sessions/{lesson['id']}/advance").json()
    assert done["status"] == "completed"

    # A passed lesson marks the concept as understood; a failed one as needing work.
    status = client.get(f"/api/courses/{course['id']}").json()["mastery"]["Mitosis"]["status"]
    assert status == ("established" if checked["check_result"]["correct"] else "misconception")

    unknown = client.post("/api/teaching-sessions", json={"course_id": course["id"], "concept_id": "Not a concept"})
    assert unknown.status_code == 404


def test_study_plan_and_dashboard(course):
    plan = client.post(f"/api/courses/{course['id']}/study-plan").json()
    assert plan["summary"] and plan["tasks"]
    dashboard = client.get("/api/dashboard").json()
    assert dashboard["courses"][0]["mastery_summary"]["total"] > 0


def test_timestamps_include_utc_offset(course):
    created = client.get(f"/api/courses/{course['id']}").json()["created_at"]
    assert created.endswith("+00:00")


def test_course_without_concepts_cannot_be_quizzed():
    from app.db.session import SessionLocal
    from app.models.models import Course

    response = client.post("/api/courses/upload", files=[("files", ("small.pdf", make_pdf(SECTIONS[:1]), "application/pdf"))])
    cid = response.json()["id"]
    with SessionLocal() as db:
        db.get(Course, cid).knowledge_json = '{"chapters": []}'
        db.commit()
    assert client.post(f"/api/courses/{cid}/diagnostic").status_code == 422
    assert client.post(f"/api/exams/course/{cid}", json={"count": 5}).status_code == 422
    client.delete(f"/api/courses/{cid}")


def test_rewards_follow_progress(course):
    before = client.get("/api/rewards").json()
    lesson = client.post("/api/teaching-sessions", json={"course_id": course["id"], "concept_id": "Mitosis"}).json()
    for _ in range(3):
        lesson = client.post(f"/api/teaching-sessions/{lesson['id']}/advance").json()
    choice = next(iter(lesson["check_question"]["options"]))
    passed = client.post(f"/api/teaching-sessions/{lesson['id']}/check", json={"choice": choice}).json()["check_result"]["correct"]

    after = client.get("/api/rewards").json()
    badges = {badge["id"]: badge["earned"] for badge in after["badges"]}
    assert badges["lesson_learned"] == (after["lessons_passed"] > 0)
    assert after["points"] >= after["lessons_passed"] * 50 + after["concepts_understood"] * 25
    assert after["level"] == after["points"] // after["points_per_level"] + 1
    assert after["streak_days"] >= 1  # studied today
    if passed:
        assert after["points"] >= before["points"]


def test_delete_removes_everything(course):
    assert client.delete(f"/api/courses/{course['id']}").json() == {"deleted": True}
    assert client.get(f"/api/courses/{course['id']}").status_code == 404

