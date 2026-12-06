"""Deterministic-first bill parsing; raw bill text never enters logs."""

import hashlib
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Protocol

from pydantic import ValidationError

from app.schemas import Bill, BillLineItem

CODE = r"(?P<code>[A-Z]\d{4}|\d{5}|\d{4}[A-Z]|[A-Z]\d{3,5})(?:-(?P<inline_modifier>[A-Z0-9]{2}))?"
MONEY = r"\$?\s*(?P<charge>[0-9][0-9,]*(?:\.\d{2})?)"
LINE_PATTERNS = (
    re.compile(rf"^{CODE}(?:\s+(?P<modifier>[A-Z0-9]{{2}}))?\s+(?P<units>\d+(?:\.\d+)?)\s+{MONEY}(?:\s+(?P<description>.+))?$", re.I),
    re.compile(rf"^{CODE}(?:\s+(?P<modifier>[A-Z0-9]{{2}}))?\s+(?P<description>.+?)\s+(?P<units>\d+(?:\.\d+)?)\s+{MONEY}$", re.I),
    re.compile(rf"^{CODE}\s*\|\s*(?P<description>[^|]*)\|\s*(?P<units>\d+(?:\.\d+)?)\s*\|\s*{MONEY}$", re.I),
)
DATE_PATTERN = re.compile(r"\b(\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b")


class ExtractionCompleter(Protocol):
    def complete(self, redacted_text: str, validation_error: str | None = None) -> dict[str, Any]: ...


class NoopCompleter:
    """Safe local default; live provider integration is introduced later."""

    def complete(self, redacted_text: str, validation_error: str | None = None) -> dict[str, Any]:
        return {"line_items": []}


def _amount(value: str | None) -> Decimal | None:
    if not value:
        return None
    try:
        return Decimal(value.replace(",", ""))
    except InvalidOperation:
        return None


def _date(text: str) -> date | None:
    match = DATE_PATTERN.search(text)
    if not match:
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%m-%d-%Y", "%m/%d/%y"):
        try:
            return datetime.strptime(match.group(1), fmt).date()
        except ValueError:
            continue
    return None


def _parse_lines(redacted_text: str) -> tuple[BillLineItem, ...]:
    items: list[BillLineItem] = []
    current_date: date | None = None
    for raw_line in redacted_text.splitlines():
        line = raw_line.strip()
        maybe_date = _date(line)
        if maybe_date:
            current_date = maybe_date
        for pattern in LINE_PATTERNS:
            match = pattern.match(line)
            if not match:
                continue
            groups = match.groupdict()
            charge = _amount(groups.get("charge"))
            if charge is None:
                break
            modifier = groups.get("inline_modifier") or groups.get("modifier")
            items.append(
                BillLineItem(
                    # Bill-line positions are user-facing positions, not raw-text
                    # positions. A standalone date header must not make the first
                    # editable item or its citation read "line 2".
                    line_number=len(items) + 1,
                    code=groups["code"].upper(),
                    modifiers=(modifier.upper(),) if modifier else (),
                    units=Decimal(groups.get("units") or "1"),
                    charge=charge,
                    service_date=current_date,
                    description=(groups.get("description") or "").strip() or None,
                )
            )
            break
    return tuple(items)


def _from_completion(payload: dict[str, Any], source_hash: str) -> Bill:
    items = tuple(
        BillLineItem(
            line_number=int(item["line_number"]),
            code=str(item["code"]).upper(),
            modifiers=tuple(str(modifier).upper() for modifier in item.get("modifiers", [])),
            units=Decimal(str(item.get("units", "1"))),
            charge=_amount(str(item["charge"])) if item.get("charge") is not None else None,
            description=item.get("description"),
        )
        for item in payload["line_items"]
    )
    return Bill(
        line_items=items,
        hospital_name=payload.get("hospital_name"),
        source_hash=source_hash,
        extraction_complete=False,
        needs_confirmation=True,
    )


def extract_bill(redacted_text: str, completer: ExtractionCompleter | None = None) -> Bill:
    """Extract a redacted bill locally, retrying a structured fallback at most twice."""
    source_hash = hashlib.sha256(redacted_text.encode()).hexdigest()
    line_items = _parse_lines(redacted_text)
    if line_items:
        return Bill(
            line_items=line_items,
            source_hash=source_hash,
            extraction_complete=True,
            needs_confirmation=True,
        )

    fallback = completer or NoopCompleter()
    validation_error: str | None = None
    for _ in range(2):
        try:
            bill = _from_completion(fallback.complete(redacted_text, validation_error), source_hash)
            if bill.line_items:
                return bill
            validation_error = "line_items must contain at least one item"
        except (KeyError, TypeError, ValueError, ValidationError) as error:
            validation_error = str(error)
    raise ValueError(
        "We could not read an itemized line. Use one line per service, for example "
        "'99214 1 $185.00 Office visit' or '99214 Office visit 1 $185.00'."
    )
