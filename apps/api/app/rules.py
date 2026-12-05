"""Deterministic, evidence-first audit checks."""

from collections import defaultdict
from datetime import date
from decimal import Decimal

from app.schemas import Bill, BillLineItem, Citation, Finding, FindingType, Severity


def bill_citation(bill: Bill, line_number: int, matched_value: str) -> Citation:
    return Citation(
        source_id=f"bill:{bill.source_hash}",
        document="User-confirmed redacted bill",
        locator=f"line {line_number}",
        matched_value=matched_value,
        quote=f"Line {line_number}: {matched_value}",
    )


def find_duplicates(bill: Bill) -> tuple[Finding, ...]:
    grouped: dict[tuple[str, date | None, tuple[str, ...]], list[BillLineItem]] = defaultdict(list)
    for item in bill.line_items:
        grouped[(item.code, item.service_date, item.modifiers)].append(item)

    findings: list[Finding] = []
    for (code, service_date, modifiers), items in grouped.items():
        if len(items) < 2:
            continue
        line_items = tuple(items)
        possible_amount = sum(((item.charge or Decimal("0")) for item in line_items[1:]), Decimal("0"))
        date_label = service_date.isoformat() if service_date else "the same listed date"
        modifier_label = ", ".join(modifiers) if modifiers else "no modifier"
        findings.append(
            Finding(
                finding_type=FindingType.DUPLICATE,
                severity=Severity.MEDIUM,
                confidence=Decimal("0.85"),
                affected_line_numbers=tuple(item.line_number for item in line_items),
                estimated_amount=possible_amount,
                assumption="Assumes the repeated code was not separately documented as a distinct service.",
                explanation=f"Code {code} appears {len(line_items)} times on {date_label} with {modifier_label}. This looks worth asking the billing office to explain.",
                citations=tuple(bill_citation(bill, item.line_number, code) for item in line_items),
            )
        )
    return tuple(findings)
