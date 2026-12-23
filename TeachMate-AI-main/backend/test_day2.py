"""Day 2 backend integration tests (PDF -> RAG) using TestClient.

Does not require the LLM for the retrieval/pipeline verification. Also tests
the Day 1 endpoint still responds.
"""
import io
import os

import pymupdf
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def make_test_pdf(path: str) -> None:
    """Create a multi-page PDF with distinctive content for RAG verification."""
    doc = pymupdf.open()
    pages_text = [
        "Introduction to the Aurora Observability Platform.\n"
        "The Aurora platform is a distributed system used for observing "
        "sensor networks and predicting hardware failure in wind turbines.\n",

        "Project Aurora uses a three-stage pipeline:\n"
        "Stage 1 collects sensor data from thousands of vibration sensors.\n"
        "Stage 2 filters the data to remove noise and outliers.\n"
        "Stage 3 sends the processed data to the prediction engine.\n",

        "The prediction engine in Project Aurora uses a Random Forest classifier "
        "trained on historical failure data to predict when a turbine blade is "
        "likely to require maintenance. The engine outputs an alert with a "
        "confidence score between 0 and 1.\n",

        "Common sensor types monitored by Aurora include vibration, temperature "
        "and acoustic emission sensors. Alerts are routed to the maintenance "
        "dashboard within 30 seconds of detection.\n",
    ]
    for text in pages_text:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    doc.save(path)
    doc.close()


def test_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200, resp.text
    print("PASS health:", resp.json())


def test_upload_non_pdf():
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    print("PASS non-PDF status:", resp.status_code)
    assert resp.status_code == 422
    assert "PDF" in resp.json()["detail"]


def test_upload_corrupted_pdf():
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("broken.pdf", b"this is not a real pdf", "application/pdf")},
    )
    print("PASS corrupted PDF status:", resp.status_code)
    assert resp.status_code in (422, 500)
    assert "traceback" not in resp.text.lower()


def test_upload_empty_pdf():
    import pymupdf as fitz_copy
    p = os.path.join("uploads", "_empty.pdf")
    os.makedirs("uploads", exist_ok=True)
    d = fitz_copy.open()
    page = d.new_page()
    page.draw_rect((72, 72, 300, 300))  # visible object but no text
    d.save(p)
    d.close()
    with open(p, "rb") as f:
        data = f.read()
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("empty.pdf", data, "application/pdf")},
    )
    print("PASS textless PDF status:", resp.status_code)
    assert resp.status_code == 422
    assert "OCR" in resp.json()["detail"]


def test_upload_no_file():
    resp = client.post("/api/documents/upload")
    print("PASS missing file status:", resp.status_code)
    assert resp.status_code == 422


def test_upload_oversized_is_rejected_by_validation():
    # Create a large fake "PDF" payload to trip the size guard.
    # The size check runs before extraction, so a plain byte blob maps to a
    # content-type error or size error depending on path taken.
    big = b"x" * (21 * 1024 * 1024)
    resp = client.post(
        "/api/documents/upload",
        files={"file": ("big.pdf", big, "application/pdf")},
    )
    print("PASS oversized status:", resp.status_code)
    assert resp.status_code == 422
    assert "large" in resp.json()["detail"].lower()


def test_upload_and_retrieve():
    path = os.path.join("uploads", "_test_aurora.pdf")
    os.makedirs("uploads", exist_ok=True)
    make_test_pdf(path)
    with open(path, "rb") as f:
        data = f.read()

    resp = client.post(
        "/api/documents/upload",
        files={"file": ("aurora_platform.pdf", data, "application/pdf")},
    )
    print("PASS upload status:", resp.status_code)
    print("PASS upload body:", resp.json())
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["status"] == "processed"
    assert body["pages"] >= 4
    assert body["chunks"] > 0
    document_id = body["document_id"]

    # Distinctive query that must match the Project Aurora pipeline chunk.
    ret = client.get(
        f"/api/documents/{document_id}/retrieve",
        params={"query": "Teach me the Project Aurora pipeline", "top_k": 5},
    )
    print("PASS retrieve status:", ret.status_code)
    assert ret.status_code == 200, ret.text
    rj = ret.json()
    assert rj["document_id"] == document_id
    assert len(rj["chunks"]) > 0
    top = rj["chunks"][0]
    print("PASS top chunk page:", top["page_number"], "score:", round(top["score"], 3))
    combined = " ".join(c["text"] for c in rj["chunks"])
    assert "three-stage" in combined or "Stage 1" in combined, "RAG did not retrieve the distinctive pipeline content"
    print("PASS retrieved content contains distinctive Pipeline text")

    # Verify not just the first chunk - pipeline content is on page 2.
    assert any(c["page_number"] == 2 for c in rj["chunks"]), "Pipeline page not retrieved"

    # Non-existent document
    bad = client.get("/api/documents/999999/retrieve", params={"query": "x"})
    print("PASS missing doc status:", bad.status_code)
    assert bad.status_code == 404

    return document_id


def test_day1_plan_route_still_works():
    payload = {
        "topic": "Random Forest",
        "level": "beginner",
        "language": "English",
        "duration_minutes": 10,
        "objective": "understand the fundamentals",
        "teaching_style": "Simple Examples",
    }
    resp = client.post("/api/lessons/plan", json=payload)
    print("PASS Day1 plan route status:", resp.status_code)
    assert resp.status_code in (200, 503)


if __name__ == "__main__":
    test_health()
    test_upload_non_pdf()
    test_upload_corrupted_pdf()
    test_upload_empty_pdf()
    test_upload_no_file()
    test_upload_oversized_is_rejected_by_validation()
    test_upload_and_retrieve()
    test_day1_plan_route_still_works()
    print("ALL DAY2 BACKEND TESTS DONE")
