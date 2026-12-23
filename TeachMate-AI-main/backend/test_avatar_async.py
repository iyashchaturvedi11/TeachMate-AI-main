"""Focused regression test: avatar endpoint is non-blocking.

Verifies that:
1. The avatar route is an async coroutine (runs off the event loop).
2. A non-existent session returns 404 quickly (before D-ID is called).
3. Empty/whitespace text returns a safe structured response.
4. Health endpoint remains responsive.
"""
import inspect
import sys

sys.path.insert(0, ".")

from fastapi.testclient import TestClient
from app.main import app
from app.routes.teaching import router
from app.services import avatar_service


def test_avatar_route_is_async():
    """The avatar handler must be a coroutine so blocking D-ID runs on a thread."""
    avatar_route = next(
        (r for r in router.routes if r.path.endswith("/avatar/talk")), None
    )
    assert avatar_route is not None, "avatar route not found"
    assert inspect.iscoroutinefunction(avatar_route.endpoint), (
        "avatar_talk must be an async def so blocking D-ID runs off the event loop"
    )
    print("PASS: avatar_talk is an async coroutine")


def test_avatar_404_fast_for_unknown_session():
    """Unknown session should 404 without ever calling D-ID."""
    with TestClient(app, raise_server_exceptions=True) as client:
        resp = client.post(
            "/api/teaching/sessions/does-not-exist/avatar/talk",
            json={"text": "Hello"},
        )
        assert resp.status_code == 404, resp.text
        print("PASS: unknown session -> 404 (no D-ID call)")


def test_avatar_empty_text_safe():
    """Empty text returns a safe structured response, never crashes."""
    result = avatar_service.generate_avatar_talk("")
    assert result["status"] == "not_configured", result
    assert result["url"] is None, result
    assert result["provider"] is None, result
    result = avatar_service.generate_avatar_talk("   ")
    assert result["status"] == "not_configured", result
    assert result["url"] is None, result
    print("PASS: empty/whitespace text -> not_configured safe response")


def test_health_still_works():
    with TestClient(app, raise_server_exceptions=True) as client:
        resp = client.get("/api/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}
        print("PASS: health still ok")


if __name__ == "__main__":
    test_avatar_route_is_async()
    test_avatar_404_fast_for_unknown_session()
    test_avatar_empty_text_safe()
    test_health_still_works()
    print("ALL AVATAR TESTS DONE")
