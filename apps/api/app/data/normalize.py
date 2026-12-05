"""Small, defensive normalizers for varying CMS machine-readable layouts."""

from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any


def text(value: Any) -> str | None:
    if value is None:
        return None
    rendered = str(value).strip()
    return rendered or None


def amount(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value).replace("$", "").replace(",", "").strip())
    except (InvalidOperation, ValueError):
        return None


def first(row: Mapping[str, Any], *names: str) -> Any:
    for name in names:
        if name in row and row[name] not in (None, ""):
            return row[name]
    return None


def normalize_price_row(row: Mapping[str, Any], row_number: int) -> dict[str, Any] | None:
    code = text(first(row, "code", "billing_code", "billing code", "hcpcs_code", "code|1"))
    if not code:
        return None
    return {
        "code": code.upper(),
        "code_type": text(first(row, "code_type", "billing_code_type", "billing code type")),
        "description": text(first(row, "description", "description", "billing_code_description")),
        "setting": text(first(row, "setting", "service_setting")),
        "payer": text(first(row, "payer_name", "payer", "payer")),
        "plan": text(first(row, "plan_name", "plan", "plan")),
        "gross": amount(first(row, "gross_charge", "gross", "standard_charge|gross")),
        "cash": amount(first(row, "discounted_cash_price", "cash", "standard_charge|discounted_cash")),
        "negotiated": amount(first(row, "negotiated_charge", "negotiated", "standard_charge|negotiated")),
        "min_neg": amount(first(row, "deidentified_minimum_negotiated_charge", "min_neg")),
        "max_neg": amount(first(row, "deidentified_maximum_negotiated_charge", "max_neg")),
        "source_row": row_number,
    }


def code_candidates(row: Mapping[str, Any]) -> list[str]:
    """Return every code column from a tall/wide CMS CSV row."""
    candidates: list[str] = []
    for key, value in row.items():
        if key == "code" or (key.startswith("code|") and not key.endswith("|type")):
            normalized = text(value)
            if normalized:
                candidates.append(normalized.upper())
    return candidates
