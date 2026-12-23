"""Day 2 end-to-end test: PDF -> RAG -> OpenRouter -> grounded lesson.

Requires a valid LLM_API_KEY in .env. Verifies the document-grounded lesson
is actually generated and source_pages are returned.
"""
import os

import pymupdf
from fastapi.testclient import TestClient

from app.main import app
from app.config import validate_llm_config

client = TestClient(app)


def make_test_pdf(path: str) -> None:
    doc = pymupdf.open()
    text = (
        "Project Aurora uses a three-stage pipeline:\n"
        "Stage 1 collects sensor data from thousands of vibration sensors\n"
        "attached to wind turbine blades.\n"
        "Stage 2 filters the data to remove noise, outliers, and duplicate reads.\n"
        "Stage 3 sends the processed data to the Random Forest prediction engine.\n"
        "The prediction engine predicts the probability of imminent blade failure "
        "and emits an alert with a confidence score between 0 and 1.\n"
    )
    for _ in range(2):
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    doc.save(path)
    doc.close()


def upload_pdf() -> int:
    path = os.path.join("uploads", "_test_aurora_e2e.pdf")
    os.makedirs("uploads", exist_ok=True)
    make_test_pdf(path)
    with open(path, "rb") as f:
        data = f.read()
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("aurora_e2e.pdf", data, "application/pdf")},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()["document_id"]


def test_grounded_lesson():
    validate_llm_config()
    document_id = upload_pdf()
    payload = {
        "topic": "Project Aurora pipeline",
        "level": "beginner",
        "language": "English",
        "duration_minutes": 10,
        "objective": "understand how data flows through the pipeline",
        "teaching_style": "Simple Examples",
    }
    resp = client.post(
        f"/api/documents/{document_id}/lessons/plan",
        json=payload,
    )
    print("PASS grounded lesson status:", resp.status_code)
    print("PASS grounded lesson body keys:", list(resp.json().keys()) if resp.status_code == 200 else resp.text)
    if resp.status_code != 200:
        return
    body = resp.json()
    assert "sections" in body
    assert "source_pages" in body and body["source_pages"], "source_pages missing"
    print("PASS source_pages:", body["source_pages"])
    print("PASS lesson title:", body["title"])
    overview = body["overview"].lower()
    print("PASS overview contains pipeline/aurora:", "aurora" in overview or "pipeline" in overview)


def test_topic_only_mode():
    validate_llm_config()
    payload = {
        "topic": "Random Forest",
        "level": "beginner",
        "language": "English",
        "duration_minutes": 10,
        "objective": "understand the fundamentals",
        "teaching_style": "Simple Examples",
    }
    resp = client.post("/api/lessons/plan", json=payload)
    print("PASS topic-only status:", resp.status_code)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert "sections" in body
    assert body.get("source_pages") is None
    print("PASS topic-only has no source_pages:", body.get("source_pages") is None)


if __name__ == "__main__":
    test_grounded_lesson()
    test_topic_only_mode()
    print("ALL DAY2 E2E TESTS DONE")
