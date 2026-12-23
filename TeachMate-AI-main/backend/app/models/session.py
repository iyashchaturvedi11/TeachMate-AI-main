from sqlalchemy import Column, Integer, String, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from ..database import Base

class LearningSession(Base):
    __tablename__ = "learning_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    learner_id = Column(Integer, ForeignKey("learners.id"))
    topic = Column(String, nullable=False)
    objective = Column(String, nullable=False)
    duration_minutes = Column(Integer, nullable=False)
    teaching_style = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    learner = relationship("Learner", back_populates="sessions")
