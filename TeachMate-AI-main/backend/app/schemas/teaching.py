from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum


class TeachingState(str, Enum):
    INTRODUCTION = "INTRODUCTION"
    EXPLAINING = "EXPLAINING"
    QUESTIONING = "QUESTIONING"
    EVALUATING = "EVALUATING"
    ADAPTING = "ADAPTING"
    CONTINUING = "CONTINUING"
    COMPLETED = "COMPLETED"


class CorrectnessLevel(str, Enum):
    correct = "correct"
    partially_correct = "partially_correct"
    incorrect = "incorrect"


class MisconceptionInfo(BaseModel):
    detected: bool = False
    description: Optional[str] = None
    related_concept: Optional[str] = None


class EvaluationResult(BaseModel):
    correctness: CorrectnessLevel
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning_quality: str = "unknown"
    misconception: Optional[MisconceptionInfo] = None
    missing_concepts: List[str] = []
    feedback: str = ""
    recommended_action: str = "continue"


class AdaptationInfo(BaseModel):
    strategy: str
    reason: str
    explanation: str


class ProgressInfo(BaseModel):
    current_section: int
    total_sections: int
    current_section_title: str = ""
    concepts_understood: int
    concepts_needing_practice: int
    questions_answered: int
    adaptations_used: int = 0


class QuestionInfo(BaseModel):
    text: str
    type: str = "conceptual"
    expected_concept: str = ""


class TeacherMessage(BaseModel):
    session_id: str
    state: TeachingState
    section_id: int
    section_title: str = ""
    concept: str
    visual_type: str = ""
    teacher_message: str
    question: Optional[QuestionInfo] = None
    feedback: Optional[str] = None
    evaluation: Optional[EvaluationResult] = None
    adaptation: Optional[AdaptationInfo] = None
    progress: ProgressInfo


class CreateTeachingSessionRequest(BaseModel):
    lesson_plan: Dict[str, Any]
    document_id: Optional[int] = None
    document_context: Optional[str] = None
    source_pages: Optional[List[int]] = None
    learner_id: Optional[int] = None


class SubmitAnswerRequest(BaseModel):
    answer: str = Field(..., min_length=1, max_length=2000)


class GenerateAvatarTalkRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)


class AvatarTalkResponse(BaseModel):
    status: str  # "ready" | "processing" | "not_configured" | "insufficient_credits" | "error"
    url: Optional[str] = None
    provider: Optional[str] = None  # "did" | "browser_tts" | None
    reason: Optional[str] = None


class GenerateVisualRequest(BaseModel):
    visual_type: Optional[str] = Field(default="", max_length=2000)
    concept: str = ""
    section_title: str = ""
    teacher_message: str = ""


class VisualResponse(BaseModel):
    status: str  # "ready" | "unavailable"
    visual_type: str = ""
    svg: Optional[str] = None


class SessionSummary(BaseModel):
    session_id: str
    topic: str
    state: TeachingState
    total_sections: int
    concepts_understood: List[str]
    concepts_needing_practice: List[str]
    questions_answered: int
    adaptations_used: int
    created_at: str
    updated_at: str
