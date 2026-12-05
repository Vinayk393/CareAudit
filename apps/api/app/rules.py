"""Deterministic, evidence-first audit checks."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
import os

import psycopg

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


def find_ncci_conflicts(bill: Bill, database_url: str | None = None) -> tuple[Finding, ...]:
    """Find same-day PTP pairs, retaining the official CMS row as evidence."""
    findings: list[Finding] = []
    url = database_url or os.environ["DATABASE_URL"]
    with psycopg.connect(url) as connection, connection.cursor() as cursor:
        for left_index, left in enumerate(bill.line_items):
            for right in bill.line_items[left_index + 1 :]:
                if left.service_date != right.service_date:
                    continue
                row = cursor.execute(
                    """SELECT modifier_indicator, source_file, source_row
                       FROM ncci_ptp_edits
                       WHERE code_1 = %s AND code_2 = %s
                         AND (effective_date IS NULL OR effective_date <= %s)
                         AND (deletion_date IS NULL OR deletion_date >= %s)
                       LIMIT 1""",
                    (left.code, right.code, left.service_date, left.service_date),
                ).fetchone()
                if not row or row[0] == "9":
                    continue
                modifier_indicator, source_file, source_row = row
                modifiers = set(left.modifiers) | set(right.modifiers)
                bypass = modifier_indicator == "1" and bool(modifiers & {"59", "XE", "XS", "XP", "XU"})
                if bypass:
                    continue
                finding_amount = right.charge
                findings.append(
                    Finding(
                        finding_type=FindingType.NCCI_BUNDLING,
                        severity=Severity.MEDIUM if modifier_indicator == "1" else Severity.HIGH,
                        confidence=Decimal("0.9"),
                        affected_line_numbers=(left.line_number, right.line_number),
                        estimated_amount=finding_amount,
                        assumption="Applies the CMS PTP edit to two lines on the same listed service date.",
                        explanation=f"CMS lists {left.code}/{right.code} as a PTP edit (modifier indicator {modifier_indicator}). This looks worth asking the billing office to explain.",
                        citations=(
                            Citation(
                                source_id=f"ncci:{source_file}:{source_row}",
                                document="CMS Hospital NCCI PTP edits",
                                locator=f"{source_file}:{source_row}",
                                matched_value=f"{left.code}/{right.code}",
                                quote=f"PTP edit {left.code}/{right.code}; modifier indicator {modifier_indicator}",
                            ),
                        ),
                    )
                )
    return tuple(findings)
