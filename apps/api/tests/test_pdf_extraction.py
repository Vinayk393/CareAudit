from io import BytesIO

import pytest
from reportlab.pdfgen.canvas import Canvas
from fastapi.testclient import TestClient

from app.main import app
from app.pdf_extraction import PDFExtractionError, extract_pdf_bill


def pdf_bytes(lines: list[str]) -> bytes:
    stream = BytesIO()
    canvas = Canvas(stream)
    for index, line in enumerate(lines):
        canvas.drawString(72, 740 - index * 22, line)
    canvas.save()
    return stream.getvalue()


def test_pdf_extraction_redacts_before_returning_or_parsing() -> None:
    contents = pdf_bytes([
        "Patient Name: Test Person",
        "DOB: 01/02/1980",
        "MRN: ABC123456",
        "99214 1 $185.00 Established patient office visit",
    ])
    text, bill = extract_pdf_bill(contents, "application/pdf")
    assert "Test Person" not in text
    assert "01/02/1980" not in text
    assert "ABC123456" not in text
    assert "[REDACTED" in text
    assert bill.line_items[0].code == "99214"


def test_pdf_extraction_rejects_invalid_content_type_and_magic_bytes() -> None:
    contents = pdf_bytes(["99214 1 $185.00 Office visit"])
    with pytest.raises(PDFExtractionError, match="content type"):
        extract_pdf_bill(contents, "text/plain")
    with pytest.raises(PDFExtractionError, match="not a valid PDF"):
        extract_pdf_bill(b"not-a-pdf", "application/pdf")


def test_pdf_extraction_reports_image_only_pdf() -> None:
    contents = pdf_bytes([])
    with pytest.raises(PDFExtractionError, match="No selectable text"):
        extract_pdf_bill(contents, "application/pdf")


def test_pdf_endpoint_returns_redacted_editable_bill() -> None:
    response = TestClient(app).post(
        "/extract-pdf",
        files={"file": ("synthetic.pdf", pdf_bytes(["MRN: ABC123456", "99214 1 $185.00 Office visit"]), "application/pdf")},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["storage"] == "in_memory_only"
    assert "ABC123456" not in payload["redacted_text"]
    assert payload["bill"]["line_items"][0]["code"] == "99214"
