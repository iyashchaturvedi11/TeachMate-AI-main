"""Focused regression test: LLM-generated SVG visual aid.

Verifies:
1. The /visual route is an async coroutine (blocking LLM runs off the event loop).
2. A non-existent session returns 404 quickly.
3. Empty visual_type returns a safe not_configured response (never crashes).
4. generate_visual_svg returns a structurally valid, sanitized SVG when the
   LLM is configured, never leaking scripts/hrefs.
5. TeacherMessage carries the lesson's visual_type through the teaching flow.
6. Sanitization strips dangerous elements and attributes.
"""
import sys

sys.path.insert(0, ".")

from fastapi.testclient import TestClient
from app.main import app
from app.routes.teaching import router
from app.services import visual_service


VISUAL_TYPE = "flowchart diagram showing inputs -> function -> output"

SAFE_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500" '
    'width="800" height="500"><rect width="100" height="100"/></svg>'
)

MALICIOUS_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 500" '
    'width="800" height="500" onload="alert(1)">'
    "<script>alert('x')</script>"
    '<image href="https://evil.example/x.png"/>'
    '<a href="javascript:alert(1)">link</a>'
    "<foreignObject>weeeee</foreignObject>"
    "</svg>"
)


def test_visual_route_is_async():
    visual_route = next(
        (r for r in router.routes if r.path.endswith("/visual")), None
    )
    assert visual_route is not None, "visual route not found"
    assert inspect_isfunction(visual_route) is True, (
        "visual must be an async def so blocking LLM runs off the event loop"
    )
    print("PASS: /visual endpoint is an async coroutine")


def test_visual_404_fast_for_unknown_session():
    with TestClient(app, raise_server_exceptions=True) as client:
        resp = client.post(
            "/api/teaching/sessions/does-not-exist/visual",
            json={"visual_type": VISUAL_TYPE},
        )
        assert resp.status_code == 404, resp.text
        print("PASS: unknown session -> 404 (no LLM call)")


def test_visual_empty_type_safe():
    result = visual_service.generate_visual_svg("s", 0, "")
    assert result == {"status": "unavailable", "svg": None}, result
    result = visual_service.generate_visual_svg("s", 0, "   ")
    assert result == {"status": "unavailable", "svg": None}, result
    print("PASS: empty/whitespace visual_type -> unavailable safe response")


def test_sanitization_strips_dangerous_markup():
    cleaned = visual_service._extract_and_sanitize_svg(MALICIOUS_SVG)
    low = cleaned.lower()
    assert "onload" not in low, "event handler not removed"
    assert "<script" not in low, "script not removed"
    assert "javascript:" not in low, "javascript: URI not removed"
    assert "href=" not in low, "href not removed"
    assert "foreignobject" not in low, "foreignObject not removed"
    assert "evil.example" not in low, "external image not removed"
    print("PASS: sanitization removed dangerous elements/attributes")


def test_sanitization_keeps_plain_svg():
    cleaned = visual_service._extract_and_sanitize_svg(SAFE_SVG)
    assert cleaned.startswith("<svg"), cleaned[:30]
    assert 'xmlns="http://www.w3.org/2000/svg"' in cleaned
    print("PASS: plain SVG survives sanitization intact")


def test_live_visual_generation():
    """End-to-end: LLM produces a valid, sanitized SVG when configured."""
    result = visual_service.generate_visual_svg("sess", 0, VISUAL_TYPE, "functions")
    if result.get("status") == "unavailable":
        print("SKIP: LLM not configured for this environment")
        return
    assert result["status"] == "ready", result
    svg = result["svg"]
    assert svg.lstrip().lower().startswith("<svg"), svg[:60]
    low = svg.lower()
    assert "<script" not in low
    assert "javascript:" not in low
    print("PASS: live LLM SVG generated and sanitized")


def test_visual_cached_per_section():
    """Same (session, section) hits cache; different key stays empty."""
    visual_service._VISUAL_CACHE.clear()
    visual_service._VISUAL_CACHE[("sess", 0)] = SAFE_SVG
    # A seeded cache value proves the hit path (returns it verbatim, no LLM call).
    hit = visual_service.generate_visual_svg("sess", 0, VISUAL_TYPE, "x")
    assert hit["status"] == "ready" and hit["svg"] == SAFE_SVG, hit
    # A different (session, section) key must NOT share the cached value.
    assert visual_service.cached_visual("sess", 1) is None
    assert visual_service.cached_visual("other", 0) is None
    visual_service._VISUAL_CACHE.clear()
    print("PASS: visual cached per (session_id, section_index)")


def test_teacher_message_threads_visual_type():
    """visual_type from the lesson section must reach TeacherMessage."""
    from app.schemas.teaching import TeacherMessage, ProgressInfo

    msg = TeacherMessage(
        session_id="s",
        state="QUESTIONING",
        section_id=1,
        concept="functions",
        teacher_message="hi",
        visual_type=VISUAL_TYPE,
        progress=ProgressInfo(
            current_section=1,
            total_sections=1,
            current_section_title="Functions",
            concepts_understood=0,
            concepts_needing_practice=0,
            questions_answered=0,
            adaptations_used=0,
        ),
    )
    assert msg.visual_type == VISUAL_TYPE, msg.visual_type
    matter = msg.model_dump()
    assert matter["visual_type"] == VISUAL_TYPE
    print("PASS: TeacherMessage carries visual_type")


def inspect_isfunction(route):
    import inspect
    return inspect.iscoroutinefunction(route.endpoint)


if __name__ == "__main__":
    tests = [
        test_visual_route_is_async,
        test_visual_404_fast_for_unknown_session,
        test_visual_empty_type_safe,
        test_sanitization_strips_dangerous_markup,
        test_sanitization_keeps_plain_svg,
        test_live_visual_generation,
        test_visual_cached_per_section,
        test_teacher_message_threads_visual_type,
    ]
    failures = 0
    for t in tests:
        try:
            t()
        except Exception as e:  # noqa: BLE001
            failures += 1
            import traceback
            print(f"FAIL: {t.__name__}: {e}")
            traceback.print_exc()
    print(f"{len(tests) - failures}/{len(tests)} VISUAL TESTS DONE")
    sys.exit(1 if failures else 0)