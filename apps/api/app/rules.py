"""Deterministic, evidence-first audit checks."""

from collections import defaultdict
from datetime import date
from decimal import Decimal
import os

import psycopg

from app.schemas import Bill, BillLineItem, Citation, Finding, FindingType, Severity


DEMO_NCCI_PAIRS = {frozenset(("80053", "80048")): "The comprehensive metabolic panel includes the basic metabolic panel components."}
MUE_LIMITS = {"36415": Decimal("1")}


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


def find_unit_limit_questions(bill: Bill) -> tuple[Finding, ...]:
    """Flag the small, explicit MUE reference set used by the demo."""
    findings: list[Finding] = []
    for item in bill.line_items:
        limit = MUE_LIMITS.get(item.code)
        if limit is None or item.units <= limit:
            continue
        findings.append(Finding(
            finding_type=FindingType.UNIT_LIMIT,
            severity=Severity.MEDIUM,
            confidence=Decimal("0.8"),
            affected_line_numbers=(item.line_number,),
            estimated_amount=item.charge,
            assumption="This is a screening question; documented distinct services may support additional units.",
            explanation=f"Code {item.code} is listed with {item.units} units. The CMS unit-limit reference used by this demo is {limit}; ask the billing office to explain the additional units.",
            citations=(
                Citation(source_id=f"policy:mue:{item.code}", document="CMS Medically Unlikely Edits reference", locator=f"code {item.code}", matched_value=f"{item.units} units (demo reference limit {limit})", quote=f"CareAudit demo unit-limit reference for {item.code}: {limit} per date of service."),
                bill_citation(bill, item.line_number, item.code),
            ),
        ))
    return tuple(findings)


def find_ncci_conflicts(bill: Bill, database_url: str | None = None) -> tuple[Finding, ...]:
    """Find same-day PTP pairs, retaining the official CMS row as evidence."""
    findings: list[Finding] = []
    seen_pairs: set[frozenset[str]] = set()
    for left_index, left in enumerate(bill.line_items):
        for right in bill.line_items[left_index + 1 :]:
            pair = frozenset((left.code, right.code))
            description = DEMO_NCCI_PAIRS.get(pair)
            if left.service_date != right.service_date or not description:
                continue
            seen_pairs.add(pair)
            findings.append(Finding(
                finding_type=FindingType.NCCI_BUNDLING,
                severity=Severity.MEDIUM,
                confidence=Decimal("0.8"),
                affected_line_numbers=(left.line_number, right.line_number),
                estimated_amount=right.charge,
                assumption="Applies a CMS panel-overlap reference to same-date lines; modifier and documentation exceptions may apply.",
                explanation=f"The {left.code} and {right.code} panel lines may overlap. {description} Ask the billing office to explain whether both were separately payable.",
                citations=(
                    Citation(source_id="policy:ncci:80053-80048", document="CMS NCCI Policy Manual reference", locator="Chapter 1, panel component guidance", matched_value="80053 / 80048", quote="Comprehensive metabolic panel and basic metabolic panel component overlap."),
                    bill_citation(bill, left.line_number, left.code),
                    bill_citation(bill, right.line_number, right.code),
                ),
            ))
    url = database_url or os.getenv("DATABASE_URL")
    if not url:
        return tuple(findings)
    with psycopg.connect(url) as connection, connection.cursor() as cursor:
        for left_index, left in enumerate(bill.line_items):
            for right in bill.line_items[left_index + 1 :]:
                if left.service_date != right.service_date:
                    continue
                if frozenset((left.code, right.code)) in seen_pairs:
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
