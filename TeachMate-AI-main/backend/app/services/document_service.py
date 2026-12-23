import os
import re
import uuid
import logging
from typing import Dict, List

from sqlalchemy.orm import Session

from ..models.document import Document, DocumentChunk
from ..services.pdf_extractor import (
    extract_pdf_text,
    PDFExtractionError,
    ScannedPDFError,
)
from ..services.chunking_service import chunk_text_pages
from ..services.embedding_service import EmbeddingService
from ..services.vector_store import VectorStore

logger = logging.getLogger(__name__)

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "uploads")
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB
ALLOWED_EXT = ".pdf"
MAX_CHUNKS_PER_DOCUMENT = 2000


def ensure_upload_dir() -> str:
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    return UPLOAD_DIR


def validate_upload(content_type: str, filename: str, size: int) -> None:
    if not filename:
        raise ValueError("No file provided.")
    if size <= 0:
        raise ValueError("Uploaded file is empty.")
    if size > MAX_FILE_SIZE:
        raise ValueError("PDF file is too large. Maximum size is 20 MB.")
    name = filename.lower()
    if not name.endswith(ALLOWED_EXT):
        raise ValueError("Only PDF files are allowed.")
    if content_type and content_type != "application/pdf" and content_type not in (
        "application/x-pdf",
        "application/octet-stream",
    ):
        raise ValueError("File must be a PDF.")


def sanitize_filename(filename: str) -> str:
    base = os.path.basename(filename.replace("\\", "/"))
    base = re.sub(r"[^\w.\- ]", "_", base)
    base = base.strip()
    if not base:
        base = "document.pdf"
    return base


def process_document(db: Session, file_bytes: bytes, filename: str) -> Dict[str, object]:
    """Run the full ingestion pipeline and persist the result.

    Returns a summary dict without exposing local filesystem paths.
    """
    ensure_upload_dir()

    stored_name = f"{uuid.uuid4().hex}_{sanitize_filename(filename)}"
    stored_path = os.path.join(UPLOAD_DIR, stored_name)

    with open(stored_path, "wb") as f:
        f.write(file_bytes)

    raw_pages = extract_pdf_text(stored_path)
    text_pages = [p for p in raw_pages if p["text"]]
    if not text_pages:
        raise ScannedPDFError(
            "No extractable text was found in this PDF. The document may be "
            "scanned or image-only. OCR is not supported in this version."
        )

    document = Document(
        filename=sanitize_filename(filename),
        stored_path=stored_path,
        status="processed",
        page_count=len(raw_pages),
        chunk_count=0,
    )
    db.add(document)
    db.flush()

    chunks = chunk_text_pages(text_pages, document_id=document.id)
    if not chunks:
        db.delete(document)
        db.commit()
        raise ValueError("No text chunks could be created from this document.")
    if len(chunks) > MAX_CHUNKS_PER_DOCUMENT:
        db.delete(document)
        db.commit()
        raise ValueError("Document is too large to process. Please upload a smaller file.")

    embedder = EmbeddingService()
    texts = [c["text"] for c in chunks]
    vectors = embedder.generate_embeddings(texts)

    for chunk, vector in zip(chunks, vectors):
        db.add(
            DocumentChunk(
                document_id=document.id,
                page_number=chunk["page_number"],
                chunk_index=chunk["chunk_index"],
                text=chunk["text"],
                embedding=VectorStore.serialize(vector),
            )
        )

    document.chunk_count = len(chunks)
    db.commit()

    try:
        os.remove(stored_path)
    except OSError:
        pass

    logger.info(
        f"Processed document {document.id}: {document.page_count} pages, "
        f"{document.chunk_count} chunks"
    )
    return {
        "document_id": document.id,
        "filename": document.filename,
        "status": document.status,
        "pages": document.page_count,
        "chunks": document.chunk_count,
    }
