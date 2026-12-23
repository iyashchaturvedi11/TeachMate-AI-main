import asyncio
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import Dict, Any, Optional, List

from ..database import get_db
from ..schemas.teaching import (
    CreateTeachingSessionRequest,
    SubmitAnswerRequest,
    GenerateAvatarTalkRequest,
    AvatarTalkResponse,
    GenerateVisualRequest,
    VisualResponse,
    TeacherMessage,
)
from ..services.teaching_service import (
    create_teaching_session,
    get_teaching_state,
    submit_answer,
)
from ..services.avatar_service import generate_avatar_talk
from ..services.visual_service import generate_visual_svg, generate_visual_svg_async, VISUAL_HTTP_BOUND
import logging

router = APIRouter()
logger = logging.getLogger(__name__)
_visual_seq = 0


@router.post("/sessions", response_model=TeacherMessage)
def create_session(
    request: CreateTeachingSessionRequest,
    db: Session = Depends(get_db),
):
    try:
        result = create_teaching_session(
            db=db,
            lesson_plan=request.lesson_plan,
            document_id=request.document_id,
            document_context=request.document_context,
            source_pages=request.source_pages,
            learner_id=request.learner_id,
        )
        return result
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to create teaching session: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to create teaching session. Please try again.",
        )


@router.get("/sessions/{session_id}", response_model=TeacherMessage)
def get_session(
    session_id: str,
    db: Session = Depends(get_db),
):
    result = get_teaching_state(db, session_id)
    if not result:
        raise HTTPException(status_code=404, detail="Teaching session not found.")
    return result


@router.post("/sessions/{session_id}/answer", response_model=TeacherMessage)
def answer_question(
    session_id: str,
    request: SubmitAnswerRequest,
    db: Session = Depends(get_db),
):
    try:
        result = submit_answer(db, session_id, request.answer)
        return result
    except ValueError as e:
        if "not found" in str(e).lower():
            raise HTTPException(status_code=404, detail=str(e))
        raise HTTPException(status_code=422, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to process answer: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to process your answer. Please try again.",
        )


@router.post("/sessions/{session_id}/avatar/talk", response_model=AvatarTalkResponse)
async def avatar_talk(
    session_id: str,
    request: GenerateAvatarTalkRequest,
    db: Session = Depends(get_db),
):
    """Generate avatar media for a teacher response (presentation layer only).

    Consumes the teacher text the Day 3 teaching system already produced. Never
    exposes the D-ID key. If D-ID is missing, misconfigured, or fails, a safe
    structured response is returned and the teaching session is unaffected.
    """
    result = get_teaching_state(db, session_id)
    if not result:
        raise HTTPException(status_code=404, detail="Teaching session not found.")
    avatar = await asyncio.to_thread(generate_avatar_talk, request.text)
    status = avatar.get("status", "not_configured")
    return AvatarTalkResponse(
        status=status,
        url=avatar.get("url"),
        provider=avatar.get("provider"),
        reason=("insufficient_credits" if status == "insufficient_credits" else None),
    )


@router.post("/sessions/{session_id}/visual", response_model=VisualResponse)
async def create_visual(
    session_id: str,
    request: GenerateVisualRequest,
    db: Session = Depends(get_db),
):
    """Generate a sanitized SVG diagram for the current section's visual_type.

    This is a *presentation-layer* aid on top of the existing teaching flow:
    it reads the current section's visual_type from the session state, asks the
    existing LLM provider to draw it as a safe, self-contained SVG, and returns
    a structured response. It never alters teaching state.

    - The session is validated (404 if missing) and the current section is
      identified from session state (authoritative, not trusted from the client).
    - Generation is cached per (session_id, section_index), so answering
      questions or seeing adaptation feedback never regenerates the same visual.
    - Uses AsyncOpenAI so asyncio.wait_for cancellation genuinely closes the
      HTTP connection (no abandoned threads, no lingering workers).
    - Never exposes API keys. On any failure it returns status "unavailable"
      and the teaching session is completely unaffected (the frontend falls
      back to the existing "Suggested visual" text).
    """
    result = get_teaching_state(db, session_id)
    if not result:
        raise HTTPException(status_code=404, detail="Teaching session not found.")

    visual_type = result.visual_type or ""
    section_index = (result.section_id or 1) - 1

    global _visual_seq
    _visual_seq += 1
    seq = _visual_seq

    logger.info(f"[VISUAL {seq}] ROUTE_START session={session_id} section={section_index} visual_type={visual_type[:40]}")

    try:
        visual = await asyncio.wait_for(
            generate_visual_svg_async(
                session_id,
                section_index,
                visual_type,
                request.concept,
                request.section_title,
                request.teacher_message,
            ),
            timeout=VISUAL_HTTP_BOUND,
        )
    except asyncio.TimeoutError:
        logger.warning(f"[VISUAL {seq}] ROUTE_TIMEOUT exceeded {VISUAL_HTTP_BOUND}s")
        visual = {"status": "unavailable", "svg": None}
    except Exception as e:
        logger.error(f"[VISUAL {seq}] ROUTE_ERROR {type(e).__name__}: {e}")
        visual = {"status": "unavailable", "svg": None}

    status = visual.get("status", "unavailable")
    logger.info(f"[VISUAL {seq}] ROUTE_FINALLY status={status}")
    return VisualResponse(status=status, visual_type=visual_type, svg=visual.get("svg"))
