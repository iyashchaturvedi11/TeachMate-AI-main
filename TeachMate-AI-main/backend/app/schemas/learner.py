from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional

class LearnerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    level: str
    preferred_language: str = "English"

class LearnerResponse(BaseModel):
    id: int
    name: str
    level: str
    preferred_language: str
    created_at: datetime
    
    model_config = {"from_attributes": True}
