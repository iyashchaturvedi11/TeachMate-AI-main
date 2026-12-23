from pydantic import BaseModel
from datetime import datetime
from typing import List, Optional


class DocumentUploadResponse(BaseModel):
    document_id: int
    filename: str
    status: str
    pages: int
    chunks: int


class DocumentResponse(BaseModel):
    id: int
    filename: str
    status: str
    page_count: int
    chunk_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class RetrievedChunk(BaseModel):
    document_id: int
    chunk_id: int
    chunk_index: int
    page_number: int
    text: str
    score: float


class RetrievalResponse(BaseModel):
    document_id: int
    query: str
    top_k: int
    chunks: List[RetrievedChunk]
