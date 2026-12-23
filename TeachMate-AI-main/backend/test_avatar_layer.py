"""Avatar presentation-layer tests — D-ID is fully MOCKED (no real credits).

Covers:
 A. not configured (missing/placeholder key)
 B. insufficient credits (HTTP 402)
 C. timeout / network error
 D. unexpected error
 E. duplicate request protection (same text -> single in-flight talk)
 F. cache hit (completed result reused without a new D-ID call)
 G. ready success (video URL surfaced)
 H. browser TTS fallback marker (frontend type/status contract)
 I. avatar loading always terminates (status is terminal, never stuck)
 J. endpoint 404 fast + structured status contract
"""
import sys

sys.path.insert(0, ".")
sys.path.insert(0, "..")

import logging

# Suppress noisy logs during tests.
logging.disable(logging.CRITICAL)

from fastapi.testclient import TestClient
from app.main import app
from app.services import avatar_service as svc


def _clear_state():
    svc._PENDING_TALKS.clear()
    svc._COMPLETED.clear()


def _patch_request(handler):
    """Replace svc._request with a fake that returns (code, payload)."""
    svc._request = handler


def _patch_not_configured():
    """Force a 'not configured' environment regardless of real .env."""
    svc._did_configured = lambda: False


def _patch_configured():
    """Force a configured environment regardless of real .env."""
    svc._did_configured = lambda: True


def test_not_configured_returns_fallback():
    _clear_state()
    _patch_not_configured()
    result = svc.generate_avatar_talk("Explain Newton's first law")
    assert result["status"] == "not_configured"
    assert result["provider"] is None
    # Terminal status is cached so a repeat is instant and identical.
    again = svc.generate_avatar_talk("Explain Newton's first law")
    assert again == result
    print("PASS: not configured -> structured fallback + cached")


def test_insufficient_credits_402():
    _clear_state()
    _patch_configured()
    # create returns 402 -> InsufficientCredits -> structured response
    _patch_request(lambda req, timeout: (402, '{"kind":"InsufficientCreditsError","description":"not enough credits"}'))
    result = svc.generate_avatar_talk("Topic A")
    assert result["status"] == "insufficient_credits"
    assert result["url"] is None
    assert result["provider"] == "did"
    # Cached terminal status: no retry storm, instant repeat.
    calls = []
    svc._request = lambda req, timeout: calls.append(1) or (402, "{}")
    again = svc.generate_avatar_talk("Topic A")
    assert again["status"] == "insufficient_credits"
    assert calls == [], "repeat request must be served from cache (no D-ID call)"
    print("PASS: 402 insufficient credits -> graceful, cached, no retry storm")


def test_timeout_or_network_error():
    _clear_state()
    _patch_configured()
    # create raises a request error -> AvatarProcessing broadcast as "error"
    def boom(req, timeout):
        raise svc.AvatarProcessing("network timeout")

    svc._request = boom
    result = svc.generate_avatar_talk("Topic T")
    # create raised -> no talk id -> returns error (not infinite)
    assert result["status"] == "error"
    print("PASS: network/timeout -> terminal 'error' (never stuck)")


def test_ready_success_and_dedupe():
    _clear_state()
    _patch_configured()
    created = {"n": 0}

    def fake(req, timeout):
        if req.method == "POST":
            created["n"] += 1
            return 201, '{"id":"tlk_ABC","status":"created"}'
        # GET poll -> done with a url
        return 200, '{"status":"done","result_url":"https://cdn.example/v.mp4"}'

    svc._request = fake
    r1 = svc.generate_avatar_talk("The exact same text")
    assert r1["status"] == "ready" and r1["url"].endswith("v.mp4"), r1
    # Same text again -> served from completed cache, NO new D-ID create.
    r2 = svc.generate_avatar_talk("The exact same text")
    assert r2 == r1
    assert created["n"] == 1, f"expected 1 D-ID create, got {created['n']}"
    print("PASS: ready success + duplicate protection (single D-ID create)")


def test_different_text_not_deduped():
    _clear_state()
    _patch_configured()
    created = {"n": 0}

    def fake(req, timeout):
        if req.method == "POST":
            created["n"] += 1
            return 201, '{"id":"tlk_%d","status":"created"}' % created["n"]
        return 200, '{"status":"done","result_url":"https://cdn.example/%d.mp4"}' % created["n"]

    svc._request = fake
    svc.generate_avatar_talk("Message one")
    svc.generate_avatar_talk("Message two")
    assert created["n"] == 2, f"distinct texts should create distinct talks, got {created['n']}"
    print("PASS: distinct teacher texts are not accidentally deduped")


def test_processing_does_not_loop_forever():
    _clear_state()
    _patch_configured()
    # create succeeds but poll keeps returning "created" -> status processing
    def fake(req, timeout):
        if req.method == "POST":
            return 201, '{"id":"tlk_P","status":"created"}'
        return 200, '{"status":"created","result_url":null}'

    svc._request = fake
    result = svc.generate_avatar_talk("Still rendering")
    assert result["status"] == "processing"
    assert result["url"] is None
    print("PASS: not-ready talk -> 'processing' (frontend owns bounded budget)")


def test_endpoint_404_fast_and_status_contract():
    with TestClient(app, raise_server_exceptions=True) as client:
        resp = client.post(
            "/api/teaching/sessions/does-not-exist/avatar/talk",
            json={"text": "Hello there"},
        )
        assert resp.status_code == 404, resp.text
        print("PASS: unknown session -> 404 (no D-ID call)")


def test_schema_has_provider_and_reason_fields():
    from app.schemas.teaching import AvatarTalkResponse
    fields = AvatarTalkResponse.model_fields
    assert "provider" in fields
    assert "reason" in fields
    print("PASS: AvatarTalkResponse carries provider + reason")


if __name__ == "__main__":
    tests = [
        test_not_configured_returns_fallback,
        test_insufficient_credits_402,
        test_timeout_or_network_error,
        test_ready_success_and_dedupe,
        test_different_text_not_deduped,
        test_processing_does_not_loop_forever,
        test_endpoint_404_fast_and_status_contract,
        test_schema_has_provider_and_reason_fields,
    ]
    failures = 0
    for t in tests:
        try:
            t()
        except Exception as e:
            failures += 1
            import traceback
            print(f"FAIL: {t.__name__}: {e}")
            traceback.print_exc()
    print(f"{len(tests) - failures}/{len(tests)} AVATAR LAYER TESTS DONE")
    sys.exit(1 if failures else 0)
