from decimal import Decimal

from app.price_rules import PublishedPrice, find_price_differences
from app.schemas import Bill, BillLineItem


def test_price_rule_compares_only_to_cited_published_evidence() -> None:
    bill = Bill(line_items=(BillLineItem(line_number=4, code="71046", charge=Decimal("500")),), source_hash="a" * 64, extraction_complete=True)
    evidence = (PublishedPrice("71046", Decimal("437"), "gross charge", "prices.csv", 15),)
    finding = find_price_differences(bill, evidence)[0]
    assert finding.estimated_amount == Decimal("63")
    assert finding.citations[0].locator == "prices.csv:15"


def test_price_rule_groups_repeated_codes_into_one_question() -> None:
    bill = Bill(
        line_items=(
            BillLineItem(line_number=1, code="99214", charge=Decimal("185")),
            BillLineItem(line_number=2, code="99214", charge=Decimal("185")),
        ),
        source_hash="a" * 64,
        extraction_complete=True,
    )
    evidence = (PublishedPrice("99214", Decimal("125"), "discounted cash price", "prices.csv", 15),)
    findings = find_price_differences(bill, evidence)
    assert len(findings) == 1
    assert findings[0].affected_line_numbers == (1, 2)
    assert findings[0].estimated_amount == Decimal("120")
