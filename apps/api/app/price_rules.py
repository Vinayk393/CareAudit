"""Deterministic comparison against hospital-published price evidence."""

from dataclasses import dataclass
from decimal import Decimal

from app.schemas import Bill, Citation, Finding, FindingType, Severity


@dataclass(frozen=True)
class PublishedPrice:
    code: str
    amount: Decimal
    kind: str
    source_file: str
    source_row: int


def find_price_differences(bill: Bill, published: tuple[PublishedPrice, ...]) -> tuple[Finding, ...]:
    by_code: dict[str, list[PublishedPrice]] = {}
    for row in published:
        by_code.setdefault(row.code, []).append(row)
    findings: list[Finding] = []
    for item in bill.line_items:
        if item.charge is None or item.code not in by_code:
            continue
        comparison = min(by_code[item.code], key=lambda row: row.amount)
        if item.charge <= comparison.amount:
            continue
        difference = item.charge - comparison.amount
        findings.append(
            Finding(
                finding_type=FindingType.PRICE_COMPARISON,
                severity=Severity.LOW,
                confidence=Decimal("0.75"),
                affected_line_numbers=(item.line_number,),
                estimated_amount=difference,
                assumption=f"Compares the bill line to the hospital's published {comparison.kind}; individual coverage may differ.",
                explanation=f"The billed {item.code} charge is higher than a published {comparison.kind} in the hospital price file. This looks worth asking about, not proof of what you owe.",
                citations=(
                    Citation(
                        source_id=f"price:{comparison.source_file}:{comparison.source_row}",
                        document="Hospital machine-readable price file",
                        locator=f"{comparison.source_file}:{comparison.source_row}",
                        matched_value=str(comparison.amount),
                        quote=f"Published {comparison.kind}: {comparison.amount}",
                    ),
                ),
            )
        )
    return tuple(findings)
