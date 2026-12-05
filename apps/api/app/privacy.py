"""Keep raw bill text out of live-provider prompts whenever possible."""

import json
import re

from app.schemas import Bill

_PII_PATTERNS = (
    r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
    r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b",  # email
    r"\b(?:\+?1[-. ]?)?\(?\d{3}\)?[-. ]?\d{3}[-. ]?\d{4}\b",  # phone
    r"\b(?:dob|date of birth)\s*[:#-]?\s*\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b",
    r"\b\d{8,}\b",  # account-like long number
    r"\b(?:account|member)\s*(?:number|id|#)?\s*[:#-]?\s*[A-Za-z0-9-]{5,}\b",
)


def normalized_prompt(bill: Bill) -> str:
    """Build the only prompt form sent to a live provider: line-item fields only."""
    line_items = [
        {
            "code": item.code,
            "modifiers": list(item.modifiers),
            "units": str(item.units),
            "charge": str(item.charge) if item.charge is not None else None,
            "service_date": item.service_date.isoformat() if item.service_date else None,
        }
        for item in bill.line_items
    ]
    return "Draft a concise patient appeal based only on these normalized billing line items:\n" + json.dumps(line_items, sort_keys=True)


def raw_fallback_is_safe(text: str) -> bool:
    """Raw-text fallback is rejected when common direct identifiers are present."""
    return not any(re.search(pattern, text, flags=re.IGNORECASE) for pattern in _PII_PATTERNS)
