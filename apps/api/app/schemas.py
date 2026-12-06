"""Strict, PII-conscious domain contracts used across CareAudit."""

from datetime import date
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class FindingType(str, Enum):
    DUPLICATE = "duplicate"
    NCCI_BUNDLING = "ncci_bundling"
    UNIT_LIMIT = "unit_limit"
    PRICE_COMPARISON = "price_comparison"
    CODE_QUALITY = "code_quality"
    EM_LEVEL_QUESTION = "em_level_question"


class Severity(str, Enum):
    INFO = "info"
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class BillLineItem(StrictModel):
    line_number: int = Field(ge=1)
    code: str = Field(pattern=r"^[A-Z0-9]{4,7}$")
    modifiers: tuple[str, ...] = ()
    units: Decimal = Field(default=Decimal("1"), gt=0)
    charge: Decimal | None = Field(default=None, ge=0)
    service_date: date | None = None
    description: str | None = Field(default=None, max_length=240)


class Bill(StrictModel):
    line_items: tuple[BillLineItem, ...] = Field(min_length=1)
    hospital_name: str | None = Field(default=None, max_length=160)
    statement_date: date | None = None
    source_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    extraction_complete: bool
    needs_confirmation: bool = True


class Citation(StrictModel):
    source_id: str
    document: str
    locator: str
    matched_value: str
    quote: str = Field(max_length=240)


class Finding(StrictModel):
    finding_type: FindingType
    severity: Severity
    confidence: Decimal = Field(ge=0, le=1)
    affected_line_numbers: tuple[int, ...] = Field(min_length=1)
    estimated_amount: Decimal | None = Field(default=None, ge=0)
    assumption: str
    explanation: str
    citations: tuple[Citation, ...] = Field(min_length=1)


class AuditReport(StrictModel):
    bill: Bill
    findings: tuple[Finding, ...]
    disclaimer: str


class AppealLetter(StrictModel):
    subject: str
    body: str
    citations: tuple[Citation, ...]
    disclaimer: str
