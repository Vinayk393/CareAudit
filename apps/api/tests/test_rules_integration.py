import os
from datetime import date
from decimal import Decimal

import pytest

from app.agent import audit_rules, draft_appeal, verify_codes
from app.schemas import Bill, BillLineItem, FindingType


@pytest.mark.skipif("@postgres:" not in os.environ.get("DATABASE_URL", ""), reason="requires local seeded Docker Postgres")
def test_seeded_rules_cover_all_v1_finding_types() -> None:
    service_date = date(2023, 1, 1)
    bill = Bill(
        line_items=(
            BillLineItem(line_number=1, code="0001A", service_date=service_date, charge=Decimal("10")),
            BillLineItem(line_number=2, code="0591T", service_date=service_date, charge=Decimal("20")),
            BillLineItem(line_number=3, code="71046", service_date=service_date, charge=Decimal("500")),
            BillLineItem(line_number=4, code="99999", service_date=service_date, charge=Decimal("10")),
            BillLineItem(line_number=5, code="99214", service_date=service_date, charge=Decimal("185")),
            BillLineItem(line_number=6, code="99214", service_date=service_date, charge=Decimal("185")),
        ),
        source_hash="d" * 64,
        extraction_complete=True,
    )
    verified = verify_codes({"bill": bill, "confirmed": True, "known_codes": {"0001A", "0591T", "71046", "99214"}})
    audited = audit_rules({"bill": bill, **verified})
    completed = draft_appeal(audited)
    kinds = {finding.finding_type for finding in completed["findings"]}
    assert {
        FindingType.DUPLICATE,
        FindingType.NCCI_BUNDLING,
        FindingType.PRICE_COMPARISON,
        FindingType.CODE_QUALITY,
        FindingType.EM_LEVEL_QUESTION,
    } <= kinds
