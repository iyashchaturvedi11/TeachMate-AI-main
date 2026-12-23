from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.orm import relationship
from datetime import datetime
from ..database import Base

class Learner(Base):
    __tablename__ = "learners"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    level = Column(String, nullable=False)
    preferred_language = Column(String, nullable=False, default="English")
    created_at = Column(DateTime, default=datetime.utcnow)
    
    sessions = relationship("LearningSession", back_populates="learner")
