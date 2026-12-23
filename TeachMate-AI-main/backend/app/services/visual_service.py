"""AI Teacher visual service — single-call animated SVG.

Generates an educational animated whiteboard SVG directly from the teacher
explanation in ONE OpenRouter request. There is no separate storyboard
round-trip (that two-step design caused 10+ minute generation latencies).

Timeout architecture (IMPORTANT):
- The visual LLM call uses AsyncOpenAI (genuinely async httpx transport).
- The ROUTE calls the async function directly inside asyncio.wait_for() to
  guarantee a hard HTTP response bound (~20s). When wait_for times out it
  cancels the coroutine, which propagates into httpx-async and closes the TCP
  connection — no abandoned threads, no lingering workers.

Cache keyed by (session_id, section_index) ensures at most one generation per
section and near-instant subsequent calls.
"""
import logging
import re
import time
from typing import Dict, Tuple

from ..config import LLM_API_KEY, LLM_MODEL, LLM_PROVIDER, LLM_BASE_URL, validate_llm_config
from ..services.ai_service import get_provider
from ..prompts.visual import get_animated_visual_prompt, get_visual_svg_prompt

logger = logging.getLogger(__name__)

# Per-request SDK timeout for the visual call. Short + no retries.
VISUAL_LLM_TIMEOUT = 15.0

# Hard HTTP bound enforced by the route via asyncio.wait_for.
VISUAL_HTTP_BOUND = 20.0

# Simple limit so the model cannot return an enormous response.
MAX_SVG_LENGTH = 25_000

# Cache: (session_id, section_index) -> sanitized svg string.
_VISUAL_CACHE: Dict[Tuple[str, int], str] = {}


def cached_visual(session_id: str, section_index: int):
    """Return a cached SVG for a section, or None."""
    return _VISUAL_CACHE.get((session_id, section_index))


def generate_visual_svg(
    session_id: str,
    section_index: int,
    visual_type: str,
    concept: str = "",
    section_title: str = "",
    teacher_message: str = "",
) -> dict:
    """Generate a sanitized SVG diagram for a section (single LLM call, bounded).

    Returns:
      {"status": "ready", "svg": "<sanitized svg string>"}
      {"status": "unavailable", "svg": None}
    """
    if not visual_type or not visual_type.strip():
        return {"status": "unavailable", "svg": None}

    # Cache hit → return immediately, never call the LLM again.
    cache_key = (session_id, section_index)
    cached = _VISUAL_CACHE.get(cache_key)
    if cached:
        return {"status": "ready", "svg": cached}

    try:
        validate_llm_config()
        provider = get_provider(LLM_PROVIDER, LLM_API_KEY, LLM_MODEL, LLM_BASE_URL)
    except Exception as e:
        logger.info(f"Visual generation not configured: {type(e).__name__}")
        return {"status": "unavailable", "svg": None}

    start = time.monotonic()

    # ONE animated LLM call driven by the teacher explanation.
    svg = ""
    if teacher_message and teacher_message.strip():
        prompt = get_animated_visual_prompt(
            teacher_message=teacher_message,
            visual_type=visual_type,
            concept=concept,
            section_title=section_title,
        )
        svg = _attempt(provider, prompt)

    if not svg:
        # Only the animated call is attempted (single LLM request). On failure/
        # timeout we simply return unavailable so the frontend shows fallback
        # text immediately. No second network round-trip for fallback content.
        logger.info(f"Visual generation unavailable after {time.monotonic() - start:.1f}s")
        return {"status": "unavailable", "svg": None}

    _VISUAL_CACHE[cache_key] = svg
    logger.info(f"Visual generated in {time.monotonic() - start:.1f}s")
    return {"status": "ready", "svg": svg}


def _attempt(provider, prompt: str) -> str:
    """Run ONE synchronous LLM call, bounded by SDK timeout + no retries."""
    try:
        raw = provider.generate(prompt, timeout=VISUAL_LLM_TIMEOUT, max_retries=0) or ""
    except Exception as e:
        logger.warning(f"Visual LLM call failed (bounded {VISUAL_LLM_TIMEOUT}s): {type(e).__name__}: {e}")
        return ""

    try:
        svg = _extract_and_sanitize_svg(raw)
        if not svg:
            logger.info("Visual: no usable SVG produced")
            return ""
        if len(svg) > MAX_SVG_LENGTH:
            logger.info(f"Visual SVG too large ({len(svg)}), discarding")
            return ""
        return svg
    except Exception as e:
        logger.warning(f"Visual SVG extraction failed: {type(e).__name__}")
        return ""


# --------------------------------------------------------------------------- #
# Async path — uses AsyncOpenAI so wait_for can genuinely cancel the request
# --------------------------------------------------------------------------- #

async def generate_visual_svg_async(
    session_id: str,
    section_index: int,
    visual_type: str,
    concept: str = "",
    section_title: str = "",
    teacher_message: str = "",
) -> dict:
    """Async variant: same contract as generate_visual_svg but cancellable.

    Returns:
      {"status": "ready", "svg": "<sanitized svg string>"}
      {"status": "unavailable", "svg": None}
    """
    if not visual_type or not visual_type.strip():
        return {"status": "unavailable", "svg": None}

    cache_key = (session_id, section_index)
    cached = _VISUAL_CACHE.get(cache_key)
    if cached:
        return {"status": "ready", "svg": cached}

    try:
        validate_llm_config()
    except Exception as e:
        logger.info(f"Visual generation not configured: {type(e).__name__}")
        return {"status": "unavailable", "svg": None}

    if not teacher_message or not teacher_message.strip():
        return {"status": "unavailable", "svg": None}

    prompt = get_animated_visual_prompt(
        teacher_message=teacher_message,
        visual_type=visual_type,
        concept=concept,
        section_title=section_title,
    )

    start = time.monotonic()
    svg = await _attempt_async(prompt)

    if not svg:
        logger.info(f"[VISUAL_GEN_UNAVAILABLE] after {time.monotonic() - start:.1f}s")
        return {"status": "unavailable", "svg": None}

    _VISUAL_CACHE[cache_key] = svg
    logger.info(f"[VISUAL_GEN_READY] cached in {time.monotonic() - start:.1f}s, len={len(svg)}")
    return {"status": "ready", "svg": svg}


async def _attempt_async(prompt: str) -> str:
    """ONE async LLM call with hard httpx timeout + no retries.

    Uses AsyncOpenAI so that asyncio.wait_for cancellation propagates into the
    httpx async transport and genuinely closes the TCP connection.
    """
    try:
        from openai import AsyncOpenAI
        import httpx as _httpx

        client = AsyncOpenAI(
            api_key=LLM_API_KEY,
            base_url=LLM_BASE_URL,
            timeout=_httpx.Timeout(VISUAL_LLM_TIMEOUT),
            max_retries=0,
        )
        logger.info(f"[VISUAL_LLM_START] model={LLM_MODEL}")
        response = await client.chat.completions.create(
            model=LLM_MODEL,
            messages=[
                {"role": "system", "content": "You are an expert adaptive AI teacher. Return only valid JSON."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
        )
        if not response.choices:
            raise ValueError("OpenRouter returned no choices")
        message = response.choices[0].message
        if message is None or message.content is None:
            raise ValueError("OpenRouter returned an empty message (content is None)")
        raw = message.content
        logger.info(f"[VISUAL_LLM_RESPONSE] length={len(raw)}")
    except Exception as e:
        logger.warning(f"[VISUAL_LLM_ERROR] {VISUAL_LLM_TIMEOUT}s: {type(e).__name__}: {e}")
        return ""

    try:
        logger.info("[VISUAL_SANITIZE_START]")
        svg = _extract_and_sanitize_svg(raw)
        if not svg:
            logger.info("[VISUAL_SANITIZE_NO_SVG] no usable SVG produced")
            return ""
        if len(svg) > MAX_SVG_LENGTH:
            logger.info(f"[VISUAL_SANITIZE_TOO_LARGE] {len(svg)} > {MAX_SVG_LENGTH}")
            return ""
        logger.info(f"[VISUAL_SANITIZE_DONE] len={len(svg)}")
        return svg
    except Exception as e:
        logger.warning(f"[VISUAL_SANITIZE_ERROR] {type(e).__name__}")
        return ""


# --------------------------------------------------------------------------- #
# SVG extraction + sanitization (defense in depth)
# --------------------------------------------------------------------------- #

def _extract_and_sanitize_svg(raw: str) -> str:
    text = raw or ""
    # Strip code fences if the model wrapped the markup.
    text = re.sub(r"```[a-zA-Z]*", "", text)
    text = text.strip()

    # Isolate the <svg ...> ... </svg> element (tolerant of surrounding text).
    start = text.find("<svg")
    end = text.find("</svg>")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("No complete <svg> element in LLM response")
    svg = text[start:end + len("</svg>")]

    # Drop XML prolog / comments.
    svg = re.sub(r"<\?xml[^>]*\?>", "", svg)
    svg = re.sub(r"<!--.*?-->", "", svg, flags=re.DOTALL)

    # Remove dangerous / undesirable elements outright (with their content).
    # <style> is ALLOWED for CSS animations — only <script> is stripped.
    for tag in (
        "script", "foreignObject", "foreignobject", "image",
        "a", "iframe", "frame", "form", "link", "meta", "object",
        "embed", "html", "body", "head",
    ):
        svg = _strip_element(svg, tag)

    # Remove event handlers and any URL-bearing attributes (no external refs).
    svg = re.sub(r"\son\w+\s*=\s*(\"[^\"]*\"|'[^']*')", "", svg, flags=re.IGNORECASE)
    svg = re.sub(r"\s(?:xlink:)?href\s*=\s*(\"[^\"]*\"|'[^']*')", "", svg, flags=re.IGNORECASE)

    # Neutralize any javascript/media data URIs that slipped through.
    svg = re.sub(r"[a-zA-Z]*javascript:", "", svg, flags=re.IGNORECASE)

    # Must remain a well-formed-ish svg root after sanitization.
    if not re.search(r"<svg[^>]*xmlns", svg):
        raise ValueError("Sanitized SVG lost its namespace")
    return svg


def _strip_element(svg: str, tag: str) -> str:
    """Remove every occurrence of <tag ...>...</tag> (case-insensitive)."""
    pattern = re.compile(
        r"<%s\b[^>]*>.*?</%s\s*>|<%s\b[^>]*/>" % (re.escape(tag), re.escape(tag), re.escape(tag)),
        re.DOTALL | re.IGNORECASE,
    )
    return pattern.sub("", svg)
