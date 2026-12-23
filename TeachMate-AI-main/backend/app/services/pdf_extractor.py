from typing import List, Dict
import logging

logger = logging.getLogger(__name__)


class PDFExtractionError(Exception):
    pass


class ScannedPDFError(PDFExtractionError):
    pass


def extract_pdf_text(file_path: str) -> List[Dict[str, object]]:
    """Extract text page-by-page from a PDF file.

    Returns a list of {"page": int, "text": str} dicts. Pages with no usable
    text are included with an empty string so page numbers stay aligned.
    Raises ScannedPDFError if no page yielded usable text.
    """
    try:
        import pymupdf
    except ImportError:
        raise PDFExtractionError("PDF extraction library (PyMuPDF) is not installed.")

    try:
        doc = pymupdf.open(file_path)
    except Exception as e:
        raise PDFExtractionError(f"Could not open PDF: {e}")

    pages = []
    total_chars = 0
    for page_index in range(len(doc)):
        try:
            page = doc.load_page(page_index)
            text = (page.get_text("text") or "").strip()
        except Exception as e:
            logger.warning(f"Failed to extract page {page_index}: {e}")
            text = ""
        pages.append({"page": page_index + 1, "text": text})
        total_chars += len(text)

    doc.close()

    usable = [p for p in pages if p["text"]]
    if not usable:
        raise ScannedPDFError(
            "No extractable text was found in this PDF. The document may be "
            "scanned or image-only. OCR is not supported in this version."
        )

    logger.info(
        f"Extracted {len(pages)} pages, {total_chars} characters "
        f"from {len(usable)} pages with text"
    )
    return pages
