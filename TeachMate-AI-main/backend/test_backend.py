from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    resp = client.get("/api/health")
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"status": "ok"}
    print("PASS health:", resp.json())


def test_plan_when_unconfigured():
    payload = {
        "topic": "Newton's Laws",
        "level": "beginner",
        "language": "English",
        "duration_minutes": 10,
        "objective": "understand the fundamentals",
        "teaching_style": "Simple Examples",
    }
    resp = client.post("/api/lessons/plan", json=payload)
    print("PASS plan status:", resp.status_code)
    print("PASS plan body:", resp.json())
    assert resp.status_code in (200, 503)


def test_plan_invalid():
    payload = {
        "topic": "",
        "level": "wrong",
        "language": "French",
        "duration_minutes": 1,
        "objective": "",
        "teaching_style": "bad",
    }
    resp = client.post("/api/lessons/plan", json=payload)
    print("PASS invalid status:", resp.status_code)
    assert resp.status_code == 422


if __name__ == "__main__":
    test_health()
    test_plan_when_unconfigured()
    test_plan_invalid()
    print("ALL TESTS DONE")
