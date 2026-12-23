import re
from typing import List, Dict
import logging

logger = logging.getLogger(__name__)

# Target chunk size. Kept modest so retrieved context stays small enough
# for the LLM while covering a meaningful unit of content.
CHUNK_SIZE = 700
CHUNK_OVERLAP = 80


def _split_into_paragraphs(text: str) -> List[str]:
    """Split text on blank-line boundaries into paragraphs."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    return paragraphs


def _split_long_paragraph(paragraph: str, max_size: int) -> List[str]:
    """Break an over-long paragraph on sentence boundaries."""
    if len(paragraph) <= max_size:
        return [paragraph]

    sentences = re.split(r"(?<=[.!?])\s+", paragraph)
    chunks: List[str] = []
    current = ""
    for sentence in sentences:
        if current and len(current) + len(sentence) > max_size:
            chunks.append(current.strip())
            current = sentence
        else:
            current = (current + " " + sentence).strip()
    if current:
        chunks.append(current.strip())
    return chunks


def chunk_text_pages(
    pages: List[Dict[str, object]],
    document_id: int,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> List[Dict[str, object]]:
    """Turn page-extracted text into overlapping chunks with metadata.

    Chunk boundaries prefer paragraphs and sentences. Each returned chunk has:
    document_id, page_number, chunk_index, and text.
    """
    chunks: List[Dict[str, object]] = []
    chunk_index = 0

    for page in pages:
        page_number = page["page"]
        text = page["text"]
        if not text:
            continue

        paragraphs = _split_into_paragraphs(text)
        for paragraph in paragraphs:
            units = _split_long_paragraph(paragraph, chunk_size)
            if not units:
                continue
            if len(units) == 1:
                chunks.append(
                    _make_chunk(document_id, page_number, chunk_index, units[0])
                )
                chunk_index += 1
                continue

            previous_tail = ""
            for part in units:
                overlapping = (previous_tail + " " + part).strip() if previous_tail else part
                chunks.append(
                    _make_chunk(document_id, page_number, chunk_index, overlapping)
                )
                chunk_index += 1
                previous_tail = _tail_of(part)

    merged = _coalesce_small_chunks(chunks)
    # Re-number chunk_index sequentially after coalescing.
    for i, c in enumerate(merged):
        c["chunk_index"] = i
    logger.info(f"Chunked document {document_id} into {len(merged)} chunks")
    return merged


def _make_chunk(document_id, page_number, chunk_index, text) -> Dict[str, object]:
    return {
        "document_id": document_id,
        "page_number": page_number,
        "chunk_index": chunk_index,
        "text": text,
    }


def _tail_of(text: str, n: int = 40) -> str:
    """Return the trailing tail of a chunk to seed the next chunk's overlap."""
    words = text.split()
    if len(words) <= n:
        return " ".join(words)
    return " ".join(words[-n:])


def _coalesce_small_chunks(chunks: List[Dict[str, object]]) -> List[Dict[str, object]]:
    """Merge chunks shorter than a threshold with the following chunk on the
    same page, preserving page metadata."""
    if not chunks:
        return []
    merged: List[Dict[str, object]] = []
    buffer = None
    for chunk in chunks:
        if buffer is None:
            buffer = chunk
            continue
        if len(buffer["text"]) < 120 and buffer["page_number"] == chunk["page_number"]:
            buffer = {
                "document_id": buffer["document_id"],
                "page_number": buffer["page_number"],
                "chunk_index": buffer["chunk_index"],
                "text": buffer["text"] + " " + chunk["text"],
            }
        else:
            merged.append(buffer)
            buffer = chunk
    if buffer is not None:
        merged.append(buffer)
    return [c for c in merged if c["text"].strip()]
