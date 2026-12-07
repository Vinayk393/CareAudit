"""In-memory PDF bill extraction. Uploaded bytes are never persisted or logged."""

from io import BytesIO

import pdfplumber

from app.extraction import extract_bill
from app.privacy import redact_pii
from app.schemas import Bill

MAX_PDF_BYTES = 5 * 1024 * 1024
MAX_PDF_PAGES = 10


class PDFExtractionError(ValueError):
    """A safe, user-facing PDF intake error."""


def _table_text(page: pdfplumber.page.Page) -> list[str]:
    rows: list[str] = []
    for table in page.extract_tables():
        for row in table:
            cells = [cell.strip() for cell in row if cell and cell.strip()]
            if cells:
                rows.append(" | ".join(cells))
    return rows


def extract_pdf_bill(contents: bytes, content_type: str | None) -> tuple[str, Bill]:
    """Validate, redact, and parse a PDF entirely from a ``BytesIO`` buffer."""
    if content_type not in {"application/pdf", "application/x-pdf"}:
        raise PDFExtractionError("Upload a PDF file with content type application/pdf.")
    if not contents.startswith(b"%PDF-"):
        raise PDFExtractionError("The uploaded file is not a valid PDF.")
    if len(contents) > MAX_PDF_BYTES:
        raise PDFExtractionError("PDF uploads must be 5 MB or smaller.")
    try:
        with pdfplumber.open(BytesIO(contents)) as pdf:
            if len(pdf.pages) > MAX_PDF_PAGES:
                raise PDFExtractionError("PDF uploads must have 10 pages or fewer.")
            pieces: list[str] = []
            for page in pdf.pages:
                text = page.extract_text() or ""
                if text.strip():
                    pieces.append(text)
                pieces.extend(_table_text(page))
    except PDFExtractionError:
        raise
    except Exception as error:
        raise PDFExtractionError("We could not read that PDF. Try a standard text-based PDF.") from error
    raw_text = "\n".join(pieces).strip()
    if not raw_text:
        raise PDFExtractionError(
            "No selectable text was found. This appears to be a scanned or image-only PDF; use a text-based PDF or paste redacted itemized text."
        )
    redacted_text = redact_pii(raw_text)
    try:
        return redacted_text, extract_bill(redacted_text)
    except ValueError as error:
        raise PDFExtractionError(
            "We found selectable text but could not identify an itemized billing line. Review the redacted text manually."
        ) from error
