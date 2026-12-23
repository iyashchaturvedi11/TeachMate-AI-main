from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum

class LevelEnum(str, Enum):
    beginner = "beginner"
    intermediate = "intermediate"
    advanced = "advanced"

class LanguageEnum(str, Enum):
    english = "English"
    hindi = "Hindi"
    hinglish = "Hinglish"

class TeachingStyleEnum(str, Enum):
    simple_examples = "Simple Examples"
    visual = "Visual"
    practical = "Practical"
    interview = "Interview"
    conceptual = "Conceptual"

class LessonPlanRequest(BaseModel):
    topic: str = Field(..., min_length=1, max_length=200)
    level: LevelEnum
    language: LanguageEnum
    duration_minutes: int = Field(..., ge=5, le=120)
    objective: str = Field(..., min_length=1, max_length=500)
    teaching_style: TeachingStyleEnum

class Interaction(BaseModel):
    type: str = "question"
    question: str
    expected_concept: str

class Section(BaseModel):
    section_id: int
    title: str
    duration_minutes: int
    concept: str
    explanation_goal: str
    example: str
    visual_type: str
    interaction: Interaction

class LessonPlanResponse(BaseModel):
    title: str
    overview: str
    target_level: str
    language: str
    duration_minutes: int
    learning_objectives: List[str]
    sections: List[Section]
    source_pages: Optional[List[int]] = None
