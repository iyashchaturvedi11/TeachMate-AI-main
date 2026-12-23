"""Verify the async visual endpoint enforces a hard timeout."""
import asyncio
import inspect
import sys
import time
from unittest.mock import MagicMock, patch

sys.path.insert(0, ".")

from fastapi.testclient import TestClient
from app.main import app
from app.services import visual_service

client = TestClient(app, raise_server_exceptions=True)

TEACHER_MSG = "Data flows from input through processing to output. This is the fundamental pipeline."


def _create_session_with_mock_llm():
    """Create a session using mock LLM for the teacher message."""
    mock_reply = MagicMock()
    mock_reply.choices = [MagicMock()]
    mock_reply.choices[0].message.content = (
        '{"teacher_message": "' + TEACHER_MSG + '", "state": "QUESTIONING", '
        '"section_id": 1, "concept": "test", "visual_type": "Simple flowchart"}'
    )
    with patch("openai.OpenAI") as MockSync:
        mc = MagicMock()
        mc.chat.completions.create.return_value = mock_reply
        MockSync.return_value = mc
        resp = client.post(
            "/api/teaching/sessions",
            json={
                "lesson_plan": {
                    "title": "Test",
                    "sections": [{
                        "section_id": 1,
                        "title": "Intro",
                        "duration_minutes": 2,
                        "concept": "test",
                        "explanation_goal": "test",
                        "example": "test",
                        "visual_type": "Simple flowchart",
                        "interaction": {"type": "question", "question": "q", "expected_concept": "c"},
                    }],
                }
            },
        )
    assert resp.status_code == 200, f"session creation failed: {resp.text}"
    return resp.json()["session_id"]


def test_visual_route_is_async():
    from app.routes.teaching import router
    visual_route = next(
        (r for r in router.routes if hasattr(r, "path") and r.path.endswith("/visual")), None
    )
    assert visual_route is not None
    assert inspect.iscoroutinefunction(visual_route.endpoint), "visual route must be async def"
    print("PASS: /visual is an async coroutine")


def test_404_unknown_session():
    resp = client.post("/api/teaching/sessions/does-not-exist/visual", json={"visual_type": "x"})
    assert resp.status_code == 404
    print("PASS: unknown session -> 404")


def test_empty_visual_type_unavailable():
    resp = client.post(
        "/api/teaching/sessions/does-not-exist/visual",
        json={"visual_type": ""},
    )
    assert resp.status_code == 404
    print("PASS: empty visual_type with bad session -> 404")


def test_sanitization():
    bad = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500">'
        '<script>alert(1)</script>'
        '<image href="https://evil.example/x.png"/>'
        '<a href="javascript:alert(1)">link</a>'
        '<foreignObject>wee</foreignObject>'
        "</svg>"
    )
    cleaned = visual_service._extract_and_sanitize_svg(bad)
    low = cleaned.lower()
    assert "<script" not in low
    assert "javascript:" not in low
    assert "href=" not in low
    assert "foreignobject" not in low
    assert "evil.example" not in low
    print("PASS: sanitization strips dangerous elements")


def test_hanging_llm_enforced_timeout():
    """When the LLM hangs, the route returns unavailable within ~22s."""
    session_id = _create_session_with_mock_llm()
    visual_service._VISUAL_CACHE.clear()

    async def hanging_create(*a, **kw):
        await asyncio.sleep(999)
        return MagicMock(choices=[])

    with patch("openai.AsyncOpenAI") as MockAOAI:
        mc = MagicMock()
        mc.chat.completions.create = hanging_create
        MockAOAI.return_value = mc

        start = time.monotonic()
        resp = client.post(
            f"/api/teaching/sessions/{session_id}/visual",
            json={
                "visual_type": "Simple flowchart",
                "concept": "test",
                "section_title": "Intro",
                "teacher_message": TEACHER_MSG,
            },
        )
        elapsed = time.monotonic() - start

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "unavailable", f"expected unavailable, got {data['status']}"
    assert elapsed < 25, f"elapsed {elapsed:.1f}s exceeds 25s limit"
    print(f"PASS: hanging LLM -> unavailable in {elapsed:.1f}s")
    return elapsed


def test_429_fails_fast():
    """When OpenRouter returns 429, no retry and immediate fallback."""
    session_id = _create_session_with_mock_llm()
    visual_service._VISUAL_CACHE.clear()
    call_count = [0]

    async def raise_429(*a, **kw):
        call_count[0] += 1
        raise Exception("HTTP 429 Too Many Requests")

    with patch("openai.AsyncOpenAI") as MockAOAI:
        mc = MagicMock()
        mc.chat.completions.create = raise_429
        MockAOAI.return_value = mc

        start = time.monotonic()
        resp = client.post(
            f"/api/teaching/sessions/{session_id}/visual",
            json={"visual_type": "Simple flowchart", "teacher_message": TEACHER_MSG},
        )
        elapsed = time.monotonic() - start

    assert resp.status_code == 200
    assert resp.json()["status"] == "unavailable"
    assert call_count[0] == 1, f"expected 1 call, got {call_count[0]}"
    assert elapsed < 5, f"429 should fail fast, took {elapsed:.1f}s"
    print(f"PASS: 429 -> unavailable in {elapsed:.1f}s, {call_count[0]} call(s)")


def test_cache_instant():
    """Cache hit returns immediately."""
    session_id = _create_session_with_mock_llm()
    visual_service._VISUAL_CACHE.clear()
    safe_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500" '
        'width="800" height="500"><rect width="100" height="100"/></svg>'
    )
    visual_service._VISUAL_CACHE[(session_id, 0)] = safe_svg

    start = time.monotonic()
    resp = client.post(f"/api/teaching/sessions/{session_id}/visual", json={})
    elapsed = time.monotonic() - start

    assert resp.json()["status"] == "ready"
    assert resp.json()["svg"] == safe_svg
    assert elapsed < 1, f"cache should be instant, took {elapsed:.3f}s"
    print(f"PASS: cache hit in {elapsed * 1000:.0f}ms")
    visual_service._VISUAL_CACHE.clear()


def test_empty_teacher_message_unavailable():
    """Empty teacher_message returns unavailable without calling LLM."""
    session_id = _create_session_with_mock_llm()
    visual_service._VISUAL_CACHE.clear()
    resp = client.post(
        f"/api/teaching/sessions/{session_id}/visual",
        json={"visual_type": "Simple flowchart", "teacher_message": ""},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "unavailable"
    print("PASS: empty teacher_message -> unavailable")


def test_sync_path_still_works():
    """The synchronous generate_visual_svg is not broken."""
    r = visual_service.generate_visual_svg("x", 0, "   ")
    assert r == {"status": "unavailable", "svg": None}
    print("PASS: sync path still works")


if __name__ == "__main__":
    tests = [
        test_visual_route_is_async,
        test_404_unknown_session,
        test_empty_visual_type_unavailable,
        test_sanitization,
        test_hanging_llm_enforced_timeout,
        test_429_fails_fast,
        test_cache_instant,
        test_empty_teacher_message_unavailable,
        test_sync_path_still_works,
    ]
    failures = 0
    timeout_measured = None
    for t in tests:
        try:
            result = t()
            if t == test_hanging_llm_enforced_timeout:
                timeout_measured = result
        except Exception as e:
            failures += 1
            print(f"FAIL: {t.__name__}: {e}")
            import traceback
            traceback.print_exc()
    print(f"\n{len(tests) - failures}/{len(tests)} TESTS PASSED")
    if timeout_measured is not None:
        print(f"Timeout enforced at: {timeout_measured:.1f}s")
    sys.exit(1 if failures else 0)
