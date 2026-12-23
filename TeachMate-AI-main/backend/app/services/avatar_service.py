"""AI Teacher avatar presentation service.

The avatar is a pure *presentation layer* on top of the existing teaching flow.
It consumes the teacher response text that the teaching system already produces
and tries to generate optional talking-head media via the D-ID Talks API.

Zero-credit handling (IMPORTANT):
  - If the D-ID account has no credits, the API returns HTTP 402
    ("InsufficientCreditsError"). That is NOT a crash: we map it to
    status "insufficient_credits" so the frontend immediately falls back to
    browser TTS. We cache that terminal status so every subsequent identical
    request is served instantly (no retry storm, no spending).

Design rules (per requirements):
  - Keep the route non-blocking: D-ID work runs via an async route using
    asyncio.to_thread. Each individual D-ID HTTP call has a strict timeout.
  - Return FAST. No long blocking poll here: each frontend poll re-enters the
    endpoint, reunites with the single in-flight talk, and does ONE quick
    status check. The frontend owns the total bounded presentation window.
  - Deduplicate: one in-flight talk per exact teacher text. Completed results
    are cached forever (keyed by exact text) so reuse removes duplicate D-ID.
  - Never expose the key or internal secrets.

Response statuses: "ready" | "processing" | "not_configured" |
"insufficient_credits" | "error".
"""
import json
import logging
import base64
import time
import urllib.request
import urllib.error

from ..config import DID_API_KEY, DID_ENABLED, DID_MODE

logger = logging.getLogger(__name__)

DID_BASE_URL = "https://api.d-id.com"
DID_TALKS_URL = f"{DID_BASE_URL}/talks"

# Documented default presenter (Alice demo image).
DID_SOURCE_URL = "https://d-id-public-bucket.s3.amazonaws.com/alice.jpg"
DID_VOICE_ID = "en-US-JennyNeural"

# Strict per-call timeouts so a stalled/hung D-ID request cannot hang a lesson.
CREATE_TIMEOUT_SECONDS = 12

# Each endpoint call performs at most ONE quick status poll. The frontend drives
# the total bounded presentation window (~25s) and then falls back to TTS.
POLL_ATTEMPTS = 1
POLL_TIMEOUT_SECONDS = 10

PLACEHOLDER_DID_KEYS = {
    "your_did_key",
    "your_did_api_key_here",
    "sk-placeholder",
    "replace_me",
}

# In-flight D-ID talk id per teacher text (dedupe so a single text yields a
# single D-ID talk). Bounded.
_PENDING_TALKS = {}
_MAX_PENDING = 64

# Terminal results per teacher text: {"status", "url", "ts"}. Prevents duplicate
# D-ID spends and makes repeated polls for a finished text instant. Bounded.
_COMPLETED = {}
_MAX_COMPLETED = 128


class AvatarNotConfigured(Exception):
    """Raised when D-ID is not usable (missing/placeholder/disabled/unauthorized)."""


class InsufficientCredits(Exception):
    """Raised when D-ID reports HTTP 402 (not enough credits)."""


class AvatarProcessing(Exception):
    """Raised when the talk is not ready yet (keep polling)."""


def _did_configured() -> bool:
    if not DID_ENABLED:
        return False
    if not DID_API_KEY:
        return False
    if DID_API_KEY.strip() in PLACEHOLDER_DID_KEYS:
        return False
    return True


def generate_avatar_talk(text: str) -> dict:
    """Generate/poll avatar media for a teacher response.

    Returns a safe, structured result (never the D-ID key):
      {"status": "ready", "url": "<public video url>", "provider": "did"}
      {"status": "processing", "url": None, "provider": "did"}
      {"status": "insufficient_credits", "url": None, "provider": "did"}
      {"status": "not_configured", "url": None, "provider": None}
      {"status": "error", "url": None, "provider": "did"}
    """
    if not text or not text.strip():
        return {"status": "not_configured", "url": None, "provider": None}

    key = text.strip()

    # 1) Fast path: a terminal result for this exact text already exists. Serve
    #    it instantly — no duplicate D-ID spend, no retry storm.
    cached = _COMPLETED.get(key)
    if cached:
        return {"status": cached["status"], "url": cached.get("url"), "provider": "did" if cached.get("provider") else None}

    if not _did_configured():
        _remember(key, {"status": "not_configured", "url": None, "provider": None})
        logger.info("D-ID avatar not configured; returning not_configured")
        return {"status": "not_configured", "url": None, "provider": None}

    # 2) Reuse the in-flight talk for this text so that repeated frontend polls
    #    converge on ONE D-ID talk instead of creating a new one every time.
    talk_id = _PENDING_TALKS.get(key)
    if not talk_id:
        try:
            talk_id = _create_talk(text)
        except InsufficientCredits:
            _remember(key, {"status": "insufficient_credits", "url": None, "provider": "did"})
            logger.warning("D-ID out of credits (402); returning insufficient_credits")
            return {"status": "insufficient_credits", "url": None, "provider": "did"}
        except AvatarNotConfigured as e:
            _remember(key, {"status": "not_configured", "url": None, "provider": None})
            logger.warning(f"D-ID not usable: {e}")
            return {"status": "not_configured", "url": None, "provider": None}
        except Exception as e:
            logger.warning(f"D-ID talk creation failed safely: {type(e).__name__}")
            return {"status": "error", "url": None, "provider": "did"}
        _PENDING_TALKS[key] = talk_id
        if len(_PENDING_TALKS) > _MAX_PENDING:
            _PENDING_TALKS.pop(next(iter(_PENDING_TALKS)), None)

    # 3) ONE quick status check (bounded). The route drives the total window.
    try:
        result = _get_talk_result(talk_id)
    except AvatarProcessing:
        # Not ready yet; keep the in-flight id so the next poll reuses it.
        return {"status": "processing", "url": None, "provider": "did"}
    except Exception as e:
        logger.warning(f"D-ID talk polling failed safely: {type(e).__name__}")
        return {"status": "error", "url": None, "provider": "did"}

    if result["status"] == "done" and result.get("url"):
        _PENDING_TALKS.pop(key, None)
        _remember(key, {"status": "ready", "url": result["url"], "provider": "did"})
        return {"status": "ready", "url": result["url"], "provider": "did"}
    if result["status"] in ("error", "rejected"):
        _PENDING_TALKS.pop(key, None)
        _remember(key, {"status": "not_configured", "url": None, "provider": None})
        logger.warning(f"D-ID talk finished with status={result['status']}")
        return {"status": "not_configured", "url": None, "provider": None}

    return {"status": "processing", "url": None, "provider": "did"}


def _remember(key: str, entry: dict) -> None:
    entry = dict(entry)
    entry["ts"] = time.monotonic()
    _COMPLETED[key] = entry
    if len(_COMPLETED) > _MAX_COMPLETED:
        _COMPLETED.pop(next(iter(_COMPLETED)), None)


def _auth_header() -> str:
    token = base64.b64encode(f"{DID_API_KEY}:".encode("utf-8")).decode("ascii")
    return f"Basic {token}"


# --------------------------------------------------------------------------- #
# D-ID HTTP helpers
# --------------------------------------------------------------------------- #
def _create_talk(text: str) -> str:
    body = {
        "source_url": DID_SOURCE_URL,
        "script": {
            "type": "text",
            "input": text.strip(),
            "provider": {
                "type": "microsoft",
                "voice_id": DID_VOICE_ID,
                "language": "en-US",
            },
        },
        "config": {
            "result_format": "mp4",
            "fluent": True,
        },
        "name": "TeachMate AI teacher response",
    }

    req = urllib.request.Request(
        DID_TALKS_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": _auth_header(),
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )

    code, payload = _request(req, CREATE_TIMEOUT_SECONDS)

    # 402 = InsufficientCreditsError from the account — handled specially.
    if code == 402:
        raise InsufficientCredits("not enough credits")
    if code == 401 or code == 403:
        raise AvatarNotConfigured(f"authorization failed (http {code})")

    try:
        data = json.loads(payload)
    except (ValueError, TypeError):
        raise AvatarNotConfigured("invalid D-ID response")

    talk_id = data.get("id")
    if not talk_id:
        logger.warning(f"D-ID create talk: no id (http {code})")
        raise AvatarNotConfigured("no talk id returned")

    status = data.get("status", "")
    if status in ("error", "rejected"):
        logger.warning(f"D-ID talk rejected at creation (status={status})")
        raise AvatarNotConfigured(f"talk rejected ({status})")

    return talk_id


def _get_talk_result(talk_id: str) -> dict:
    # GET /talks/{id} — the documented read endpoint. On completion the response
    # carries a playable HTTPS mp4 in `result_url`.
    link_req = urllib.request.Request(
        f"{DID_TALKS_URL}/{talk_id}",
        headers={
            "Authorization": _auth_header(),
            "Accept": "application/json",
        },
        method="GET",
    )
    code, payload = _request(link_req, POLL_TIMEOUT_SECONDS)
    if code == 402:
        raise InsufficientCredits("not enough credits")

    try:
        data = json.loads(payload)
    except (ValueError, TypeError):
        raise AvatarProcessing("invalid D-ID poll response")

    status = data.get("status", "")
    result_url = data.get("result_url")

    if status == "done" and result_url:
        return {"status": "done", "url": result_url}
    if status in ("error", "rejected"):
        return {"status": status, "url": None}
    # "created"/"started" or no result yet -> keep polling
    raise AvatarProcessing(f"talk not ready (status={status})")


def _request(req: urllib.request.Request, timeout: float):
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        # Recover the error body when present; never log secrets.
        try:
            detail = e.read().decode("utf-8", errors="replace")
        except Exception:
            detail = ""
        return e.code, detail
    except Exception as e:
        logger.warning(f"D-ID request error: {type(e).__name__}")
        raise AvatarProcessing(f"request error: {type(e).__name__}")
