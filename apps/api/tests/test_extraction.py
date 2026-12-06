from decimal import Decimal

from app.extraction import extract_bill
from eval.synth.generate import samples


def test_extracts_all_synthetic_layouts() -> None:
    for sample in samples():
        bill = extract_bill(sample.text)
        assert tuple(item.code for item in bill.line_items) == sample.expected_codes, sample.layout
        assert bill.extraction_complete is True
        assert bill.needs_confirmation is True


def test_extracts_modifier_and_amount() -> None:
    bill = extract_bill("01/15/2026\n99214 59 1 $185.00 Separate service")
    assert bill.line_items[0].modifiers == ("59",)
    assert str(bill.line_items[0].charge) == "185.00"


def test_extracts_iso_date_for_confirmed_line_round_trip() -> None:
    bill = extract_bill("2026-01-02\n99214 1 $185.00 Office")
    assert str(bill.line_items[0].service_date) == "2026-01-02"


def test_extracts_commas_inline_modifiers_and_description_first_layout() -> None:
    bill = extract_bill(
        "02/14/2026\n"
        "71046-26 1 $2,450.00 Chest X-ray two views\n"
        "99214 Established patient office visit 1 325.00"
    )
    assert [(item.line_number, item.code, item.modifiers, item.charge) for item in bill.line_items] == [
        (1, "71046", ("26",), Decimal("2450.00")),
        (2, "99214", (), Decimal("325.00")),
    ]


def test_date_header_does_not_shift_user_facing_bill_line_numbers() -> None:
    bill = extract_bill("02/14/2026\n99214 1 $185.00 Office visit")
    assert bill.line_items[0].line_number == 1


def test_uses_hash_instead_of_retaining_source_text() -> None:
    bill = extract_bill("99214 1 $185.00 Office")
    assert len(bill.source_hash) == 64
