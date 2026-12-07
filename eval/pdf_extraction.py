"""Synthetic PDF fixture benchmark; not a real-document or model benchmark."""

from io import BytesIO
from pathlib import Path
import sys

from reportlab.pdfgen.canvas import Canvas

sys.path.insert(0, str(Path(__file__).parents[1] / "apps" / "api"))

from app.pdf_extraction import extract_pdf_bill


def synthetic_cases() -> list[tuple[bytes, tuple[str, ...]]]:
    cases = []
    for index in range(20):
        stream = BytesIO()
        canvas = Canvas(stream)
        canvas.drawString(72, 740, f"Synthetic bill layout {index + 1}")
        canvas.drawString(72, 715, "03/10/2026")
        canvas.drawString(72, 690, "99214 1 $325.00 Established patient office visit")
        canvas.drawString(72, 665, "80053 1 $420.00 Comprehensive metabolic panel")
        canvas.drawString(72, 640, "36415 1 $95.00 Collection of venous blood")
        canvas.save()
        cases.append((stream.getvalue(), ("99214", "80053", "36415")))
    return cases


def run() -> dict[str, object]:
    total_expected = total_extracted = matched = schema_valid = 0
    for contents, expected_codes in synthetic_cases():
        _, bill = extract_pdf_bill(contents, "application/pdf")
        observed = tuple(item.code for item in bill.line_items)
        total_expected += len(expected_codes)
        total_extracted += len(observed)
        matched += sum(code in observed for code in expected_codes)
        schema_valid += int(bool(bill.line_items) and bill.needs_confirmation)
    precision = matched / total_extracted if total_extracted else 0.0
    recall = matched / total_expected if total_expected else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "benchmark": "synthetic_pdf_fixture_extraction",
        "case_count": len(synthetic_cases()),
        "field_f1": f1,
        "schema_validity": schema_valid / len(synthetic_cases()),
        "disclaimer": "Generated text-based fixture PDFs only; this is not a real document, OCR, or model benchmark.",
    }


if __name__ == "__main__":
    import json
    output = Path("eval/results/pdf_extraction.json")
    output.write_text(json.dumps(run(), indent=2) + "\n")
