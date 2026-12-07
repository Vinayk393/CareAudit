"""Generate synthetic, text-based portfolio PDFs. Never use patient data."""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


SAMPLES = {
    "sample-er-bill.pdf": (
        "Synthetic emergency department bill",
        [
            ("99285", "Emergency department visit, level 5", "1", "$2,450.00"),
            ("99285", "Emergency department visit, level 5", "1", "$2,450.00"),
            ("71046-26", "Chest X-ray, two views, professional component", "1", "$680.00"),
            ("80053", "Comprehensive metabolic panel", "1", "$420.00"),
        ],
    ),
    "sample-ncci-lab-panel.pdf": (
        "Synthetic outpatient clinic and lab bill",
        [
            ("99214", "Established patient office visit", "1", "$325.00"),
            ("80053", "Comprehensive metabolic panel", "1", "$420.00"),
            ("80048", "Basic metabolic panel", "1", "$310.00"),
            ("36415", "Collection of venous blood", "3", "$285.00"),
        ],
    ),
    "sample-wrapped-layout.pdf": (
        "Synthetic multi-column bill with wrapped service descriptions",
        [
            ("72148", "Magnetic resonance imaging, lumbar spine without contrast, with a deliberately wrapped description", "1", "$1,250.00"),
            ("93000", "Electrocardiogram complete, including tracing and interpretation", "1", "$450.00"),
            ("36415", "Collection of venous blood by venipuncture", "1", "$95.00"),
        ],
    ),
}


def write_pdf(path: Path, title: str, rows: list[tuple[str, str, str, str]]) -> None:
    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Paragraph("Service date: 03/10/2026", styles["Normal"]), Spacer(1, 0.18 * inch)]
    table_rows = [["Code", "Description", "Units", "Billed charge"]]
    table_rows.extend([[code, Paragraph(description, styles["BodyText"]), units, charge] for code, description, units, charge in rows])
    table = Table(table_rows, colWidths=[0.9 * inch, 3.65 * inch, 0.7 * inch, 1.15 * inch], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F2942")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#DCE5EE")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F4F8FB")]),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.extend([table, Spacer(1, 0.25 * inch), Paragraph("Synthetic demonstration document. No patient data.", styles["Italic"])])
    SimpleDocTemplate(str(path), pagesize=letter, rightMargin=42, leftMargin=42, topMargin=42, bottomMargin=42).build(story)


def generate(destination: Path) -> list[Path]:
    destination.mkdir(parents=True, exist_ok=True)
    created = []
    for filename, (title, rows) in SAMPLES.items():
        path = destination / filename
        write_pdf(path, title, rows)
        created.append(path)
    return created


if __name__ == "__main__":
    generate(Path(__file__).parents[1] / "apps" / "web" / "public" / "samples")
