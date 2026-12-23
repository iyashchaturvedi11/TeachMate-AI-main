import logging
from typing import List, Dict, Optional

from sqlalchemy.orm import Session

from ..models.document import Document, DocumentChunk
from ..services.embedding_service import EmbeddingService
from ..services.vector_store import VectorStore

logger = logging.getLogger(__name__)


class RetrievalError(Exception):
    pass


def get_document_or_404(db: Session, document_id: int) -> Document:
    document = db.query(Document).filter(Document.id == document_id).first()
    if not document:
        raise RetrievalError(f"Document {document_id} does not exist.")
    if document.status != "processed" or document.chunk_count == 0:
        raise RetrievalError("Document has not been processed successfully.")
    return document


def retrieve_context(
    db: Session,
    document_id: int,
    query: str,
    top_k: int = 5,
) -> List[Dict[str, object]]:
    """Retrieve the most relevant chunks for a query using vector similarity."""
    document = get_document_or_404(db, document_id)

    if not query or not query.strip():
        raise RetrievalError("A query/topic is required for retrieval.")

    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index)
        .all()
    )
    if not chunks:
        raise RetrievalError("Document has no indexed chunks to search.")

    # Ignore chunks without an embedding rather than failing the whole search.
    vectors = []
    for chunk in chunks:
        if not chunk.embedding:
            continue
        try:
            vector = VectorStore.deserialize(chunk.embedding)
        except Exception:
            continue
        vectors.append(
            {
                "id": chunk.id,
                "document_id": chunk.document_id,
                "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
                "vector": vector,
            }
        )

    if not vectors:
        raise RetrievalError("Document chunks have no embeddings available for search.")

    embedder = EmbeddingService()
    query_vector = embedder.generate_embedding(query.strip())

    store = VectorStore()
    results = store.search(query_vector, vectors, top_k=max(1, int(top_k)))
    logger.info(
        f"Retrieved {len(results)} chunks for document {document_id} "
        f"query={query.strip()!r}"
    )
    return results


def build_context(results: List[Dict[str, object]]) -> str:
    """Format retrieved chunks into a prompt context block with metadata."""
    if not results:
        return ""
    blocks = []
    for r in results:
        blocks.append(
            f"[Page {r['page_number']}]\n{r['text']}"
        )
    return "\n\n".join(blocks)


def collect_source_pages(results: List[Dict[str, object]]) -> List[int]:
    pages = sorted({int(r["page_number"]) for r in results if r.get("page_number")})
    return pages
