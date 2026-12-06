"""Deterministic comparison against hospital-published price evidence."""

from dataclasses import dataclass
from decimal import Decimal
import os

import psycopg

from app.schemas import Bill, BillLineItem, Citation, Finding, FindingType, Severity


@dataclass(frozen=True)
class PublishedPrice:
    code: str
    amount: Decimal
    kind: str
    source_file: str
    source_row: int


def search_published_prices(code: str, hospital: str | None = None, database_url: str | None = None) -> tuple[dict[str, object], ...]:
    """Return cited public prices for the lookup screen; never infer insurance responsibility."""
    with psycopg.connect(database_url or os.environ["DATABASE_URL"]) as connection:
        rows = connection.execute(
            """SELECT p.code, h.name, p.cash, p.gross, p.negotiated, p.source_file, p.source_row
               FROM prices AS p JOIN hospitals AS h ON h.id = p.hospital_id
               WHERE p.code = %s
                 AND (%s IS NULL OR LOWER(h.name) LIKE LOWER(%s))
               ORDER BY h.name, p.source_row
               LIMIT 100""",
            (code.upper(), hospital, f"%{hospital}%" if hospital else None),
        ).fetchall()
    return tuple(
        {
            "code": row[0], "hospital": row[1], "cash": row[2], "gross": row[3],
            "negotiated": row[4], "source_file": row[5], "source_row": row[6],
        }
        for row in rows
    )


def published_prices_for_codes(codes: set[str], database_url: str | None = None) -> tuple[PublishedPrice, ...]:
    if not codes:
        return ()
    with psycopg.connect(database_url or os.environ["DATABASE_URL"]) as connection:
        rows = connection.execute(
            """SELECT code, COALESCE(cash, gross, negotiated),
                      CASE WHEN cash IS NOT NULL THEN 'discounted cash price'
                           WHEN gross IS NOT NULL THEN 'gross charge'
                           ELSE 'negotiated charge' END,
                      source_file, source_row
               FROM prices
               WHERE code = ANY(%s) AND COALESCE(cash, gross, negotiated) IS NOT NULL""",
            (list(codes),),
        ).fetchall()
    return tuple(PublishedPrice(*row) for row in rows)


def find_price_differences(bill: Bill, published: tuple[PublishedPrice, ...]) -> tuple[Finding, ...]:
    by_code: dict[str, list[PublishedPrice]] = {}
    for row in published:
        by_code.setdefault(row.code, []).append(row)
    findings: list[Finding] = []
    grouped_items: dict[str, list[BillLineItem]] = {}
    for item in bill.line_items:
        if item.charge is not None and item.code in by_code:
            grouped_items.setdefault(item.code, []).append(item)
    for code, items in grouped_items.items():
        comparison = min(by_code[code], key=lambda row: row.amount)
        overcharges = [item for item in items if item.charge is not None and item.charge > comparison.amount]
        if not overcharges:
            continue
        difference = sum((item.charge - comparison.amount for item in overcharges if item.charge is not None), Decimal("0"))
        line_numbers = tuple(item.line_number for item in overcharges)
        findings.append(
            Finding(
                finding_type=FindingType.PRICE_COMPARISON,
                severity=Severity.LOW,
                confidence=Decimal("0.75"),
                affected_line_numbers=line_numbers,
                estimated_amount=difference,
                assumption=f"Compares the bill line to the hospital's published {comparison.kind}; individual coverage may differ.",
                explanation=f"The billed {code} charge is higher than a published {comparison.kind} in the hospital price file. This looks worth asking about, not proof of what you owe.",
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
