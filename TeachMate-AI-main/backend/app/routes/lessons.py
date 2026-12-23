from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from ..schemas import LessonPlanRequest, LessonPlanResponse
from ..models import Learner, LearningSession
from ..database import get_db
from ..services.lesson_planner import generate_lesson_plan
import logging

router = APIRouter()
logger = logging.getLogger(__name__)

def get_or_create_learner(db: Session, request: LessonPlanRequest) -> Learner:
    learner = db.query(Learner).filter(
        Learner.level == request.level.value,
        Learner.preferred_language == request.language.value
    ).first()
    if not learner:
        learner = Learner(
            name=f"Student ({request.level.value})",
            level=request.level.value,
            preferred_language=request.language.value
        )
        db.add(learner)
        db.commit()
        db.refresh(learner)
    return learner

@router.post("/plan", response_model=LessonPlanResponse)
def create_lesson_plan(request: LessonPlanRequest, db: Session = Depends(get_db)):
    learner = get_or_create_learner(db, request)

    session = LearningSession(
        learner_id=learner.id,
        topic=request.topic,
        objective=request.objective,
        duration_minutes=request.duration_minutes,
        teaching_style=request.teaching_style.value
    )
    db.add(session)
    db.commit()

    learner_profile = {
        "level": learner.level,
        "preferred_language": learner.preferred_language
    }

    try:
        lesson_plan = generate_lesson_plan(
            learner_profile,
            topic=request.topic,
            level=request.level.value,
            language=request.language.value,
            duration_minutes=request.duration_minutes,
            objective=request.objective,
            teaching_style=request.teaching_style.value
        )
    except ValueError as e:
        logger.error(f"Lesson plan generation failed: {e}")
        if "LLM_API_KEY" in str(e) or "LLM_MODEL" in str(e):
            raise HTTPException(
                status_code=503,
                detail="AI is not configured. The server administrator must set the LLM_API_KEY and LLM_MODEL environment variables."
            )
        raise HTTPException(status_code=500, detail="The AI could not generate a valid lesson plan. Please try again.")
    except Exception as e:
        logger.error(f"Unexpected error generating lesson plan: {e}")
        raise HTTPException(status_code=500, detail="An unexpected error occurred while planning the lesson.")

    return lesson_plan
