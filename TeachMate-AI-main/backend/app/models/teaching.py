from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import relationship
from datetime import datetime
from ..database import Base


class TeachingSession(Base):
    __tablename__ = "teaching_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_key = Column(String(64), unique=True, nullable=False, index=True)
    learner_id = Column(Integer, ForeignKey("learners.id"), nullable=True)
    lesson_id = Column(Integer, nullable=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=True)
    topic = Column(String(200), nullable=False)
    language = Column(String(32), nullable=False, default="English")
    sections = Column(JSON, nullable=True, default=list)
    document_context = Column(Text, nullable=True)
    source_pages = Column(JSON, nullable=True, default=list)
    state = Column(String(32), nullable=False, default="INTRODUCTION")
    current_section_index = Column(Integer, nullable=False, default=0)
    current_concept = Column(String(500), nullable=True)
    concepts_taught = Column(JSON, nullable=True, default=list)
    concepts_understood = Column(JSON, nullable=True, default=list)
    concepts_needing_practice = Column(JSON, nullable=True, default=list)
    section_states = Column(JSON, nullable=True, default=dict)
    adaptation_count = Column(Integer, nullable=False, default=0)
    interaction_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    interactions = relationship(
        "TeachingInteraction",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="TeachingInteraction.created_at",
    )


class TeachingInteraction(Base):
    __tablename__ = "teaching_interactions"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("teaching_sessions.id"), nullable=False)
    role = Column(String(16), nullable=False)
    message = Column(Text, nullable=False)
    section_id = Column(Integer, nullable=True)
    concept = Column(String(500), nullable=True)
    interaction_type = Column(String(32), nullable=True)
    correctness = Column(String(32), nullable=True)
    reasoning_quality = Column(String(32), nullable=True)
    misconception = Column(JSON, nullable=True)
    feedback = Column(Text, nullable=True)
    adaptation_strategy = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    session = relationship("TeachingSession", back_populates="interactions")