from decimal import Decimal

from app.privacy import normalized_prompt, raw_fallback_is_safe
from app.schemas import Bill, BillLineItem


def test_raw_fallback_refuses_common_pii() -> None:
    assert raw_fallback_is_safe("CPT 99214 for a redacted person") is True
    assert raw_fallback_is_safe("SSN 123-45-6789") is False
    assert raw_fallback_is_safe("email fake.patient@example.test") is False
    assert raw_fallback_is_safe("DOB: 01/02/1980") is False
    assert raw_fallback_is_safe("member ID AB-12345678") is False


def test_normalized_live_prompt_never_contains_user_description() -> None:
    bill = Bill(
        line_items=(BillLineItem(line_number=1, code="99214", charge=Decimal("185"), description="UNIQUE USER FREE TEXT"),),
        source_hash="a" * 64,
        extraction_complete=True,
    )
    assert "UNIQUE USER FREE TEXT" not in normalized_prompt(bill)
