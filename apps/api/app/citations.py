"""Reject findings whose cited public evidence cannot be resolved."""

import os

import psycopg

from app.schemas import Citation, Finding


def _exists(database_url: str, table: str, source_file: str, row: int) -> bool:
    with psycopg.connect(database_url) as connection:
        result = connection.execute(
            f"SELECT EXISTS(SELECT 1 FROM {table} WHERE source_file = %s AND source_row = %s)", (source_file, row)
        ).fetchone()
    return bool(result and result[0])


def citation_resolves(citation: Citation, database_url: str | None = None) -> bool:
    if citation.source_id.startswith("bill:"):
        return citation.locator.startswith("line ") and bool(citation.matched_value)
    if citation.source_id.startswith("price:"):
        source_file, _, row = citation.locator.partition(":")
        if not row.isdigit():
            return False
        return _exists(database_url or os.environ["DATABASE_URL"], "prices", source_file, int(row))
    if citation.source_id.startswith("ncci:"):
        source_file, _, row = citation.locator.partition(":")
        if not row.isdigit():
            return False
        return _exists(database_url or os.environ["DATABASE_URL"], "ncci_ptp_edits", source_file, int(row))
    if citation.source_id.startswith("policy:"):
        return citation.document.startswith("CMS ") and bool(citation.matched_value)
    return False


def verified_findings(findings: tuple[Finding, ...], database_url: str | None = None) -> tuple[Finding, ...]:
    return tuple(
        finding
        for finding in findings
        if all(citation_resolves(citation, database_url) for citation in finding.citations)
    )
