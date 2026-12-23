from fastapi import APIRouter, UploadFile, File, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import List

from ..database import get_db
from ..schemas.lesson import LessonPlanRequest, LessonPlanResponse
from ..schemas.document import (
    DocumentUploadResponse,
    DocumentResponse,
    RetrievedChunk,
    RetrievalResponse,
)
from ..models import Learner, LearningSession, Document
from ..services import document_service
from ..services.pdf_extractor import PDFExtractionError, ScannedPDFError
from ..services.retrieval_service import (
    retrieve_context,
    build_context,
    collect_source_pages,
    get_document_or_404,
    RetrievalError,
)
from ..services.lesson_planner import generate_lesson_plan
import logging

router = APIRouter()
logger = logging.getLogger(__name__)


def _error_to_http(e: Exception) -> HTTPException:
    if isinstance(e, ScannedPDFError):
        return HTTPException(status_code=422, detail=str(e))
    if isinstance(e, PDFExtractionError):
        return HTTPException(status_code=422, detail=str(e))
    if isinstance(e, RetrievalError):
        return HTTPException(status_code=404, detail=str(e))
    if isinstance(e, ValueError):
        return HTTPException(status_code=422, detail=str(e))
    logger.error(f"Document endpoint error: {type(e).__name__}: {e}")
    return HTTPException(status_code=500, detail="An unexpected error occurred.")


@router.post("/upload", response_model=DocumentUploadResponse)
def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    filename = file.filename or "document.pdf"
    content_type = file.content_type or ""
    try:
        data = file.file.read()
    except Exception as e:
        raise HTTPException(status_code=400, detail="Could not read uploaded file.")

    size = len(data)
    try:
        document_service.validate_upload(content_type, filename, size)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    try:
        result = document_service.process_document(db, data, filename)
    except (ScannedPDFError, PDFExtractionError, ValueError) as e:
        raise _error_to_http(e)
    except Exception as e:
        logger.error(f"Document processing failed: {type(e).__name__}: {e}")
        raise HTTPException(
            status_code=500, detail="Document could not be processed. Please try again."
        )
    return result


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(document_id: int, db: Session = Depends(get_db)):
    try:
        document = get_document_or_404(db, document_id)
    except RetrievalError as e:
        raise _error_to_http(e)
    return document


@router.get("/{document_id}/retrieve", response_model=RetrievalResponse)
def retrieve_document(
    document_id: int,
    query: str,
    top_k: int = 5,
    db: Session = Depends(get_db),
):
    try:
        chunks = retrieve_context(db, document_id, query, top_k=top_k)
    except RetrievalError as e:
        raise _error_to_http(e)
    except Exception as e:
        logger.error(f"Retrieval failed: {type(e).__name__}: {e}")
        raise HTTPException(status_code=500, detail="Retrieval failed. Please try again.")
    return RetrievalResponse(
        document_id=document_id,
        query=query,
        top_k=len(chunks),
        chunks=[RetrievedChunk(**c) for c in chunks],
    )


@router.post("/{document_id}/lessons/plan", response_model=LessonPlanResponse)
def create_document_lesson(
    document_id: int,
    request: LessonPlanRequest,
    db: Session = Depends(get_db),
):
    try:
        get_document_or_404(db, document_id)
    except RetrievalError as e:
        raise _error_to_http(e)

    try:
        chunks = retrieve_context(db, document_id, request.topic, top_k=5)
    except RetrievalError as e:
        raise _error_to_http(e)
    except Exception as e:
        logger.error(f"Retrieval failed for lesson: {type(e).__name__}: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve context.")


    learner = db.query(Learner).filter(
        Learner.level == request.level.value,
        Learner.preferred_language == request.language.value,
    ).first()
    if not learner:
        learner = Learner(
            name=f"Student ({request.level.value})",
            level=request.level.value,
            preferred_language=request.language.value,
        )
        db.add(learner)
        db.flush()

    session = LearningSession(
        learner_id=learner.id,
        topic=request.topic,
        objective=request.objective,
        duration_minutes=request.duration_minutes,
        teaching_style=request.teaching_style.value,
    )
    db.add(session)
    db.commit()

    context = build_context(chunks)
    source_pages = collect_source_pages(chunks)
    grounded = len(chunks) > 0

    learner_profile = {
        "level": learner.level,
        "preferred_language": learner.preferred_language,
    }

    try:
        lesson_plan = generate_lesson_plan(
            learner_profile,
            topic=request.topic,
            level=request.level.value,
            language=request.language.value,
            duration_minutes=request.duration_minutes,
            objective=request.objective,
            teaching_style=request.teaching_style.value,
            context=context,
            source_pages=source_pages,
            grounded=grounded,
        )
    except ValueError as e:
        logger.error(f"Document lesson plan generation failed: {e}")
        if "LLM_API_KEY" in str(e) or "LLM_MODEL" in str(e):
            raise HTTPException(
                status_code=503,
                detail="AI is not configured. Set LLM_API_KEY and LLM_MODEL.",
            )
        raise HTTPException(status_code=500, detail="The AI could not generate a valid lesson plan. Please try again.")
    except Exception as e:
        logger.error(f"Unexpected error generating document lesson: {e}")
        raise HTTPException(status_code=500, detail="An unexpected error occurred while planning the lesson.")

    if source_pages and "source_pages" not in lesson_plan:
        lesson_plan["source_pages"] = source_pages
    return lesson_plan
