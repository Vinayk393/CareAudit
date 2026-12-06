from datetime import date
from decimal import Decimal

from app.rules import find_duplicates, find_ncci_conflicts, find_unit_limit_questions
from app.schemas import Bill, BillLineItem, FindingType


def test_duplicate_check_cites_bill_lines() -> None:
    bill = Bill(
        line_items=(
            BillLineItem(line_number=3, code="99214", units=Decimal("1"), charge=Decimal("185"), service_date=date(2026, 1, 1)),
            BillLineItem(line_number=4, code="99214", units=Decimal("1"), charge=Decimal("185"), service_date=date(2026, 1, 1)),
        ),
        source_hash="a" * 64,
        extraction_complete=True,
    )
    findings = find_duplicates(bill)
    assert len(findings) == 1
    assert findings[0].finding_type is FindingType.DUPLICATE
    assert findings[0].estimated_amount == Decimal("185")
    assert [citation.locator for citation in findings[0].citations] == ["line 3", "line 4"]


def test_demo_policy_rules_flag_panel_overlap_and_excess_units() -> None:
    bill = Bill(
        line_items=(
            BillLineItem(line_number=1, code="80053", service_date=date(2026, 3, 10), charge=Decimal("420")),
            BillLineItem(line_number=2, code="80048", service_date=date(2026, 3, 10), charge=Decimal("310")),
            BillLineItem(line_number=3, code="36415", service_date=date(2026, 3, 10), units=Decimal("3"), charge=Decimal("285")),
        ),
        source_hash="a" * 64,
        extraction_complete=True,
    )
    assert find_ncci_conflicts(bill, database_url=None)[0].finding_type is FindingType.NCCI_BUNDLING
    assert find_unit_limit_questions(bill)[0].finding_type is FindingType.UNIT_LIMIT
