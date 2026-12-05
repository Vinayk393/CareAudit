"""Conservative code/modifier and E/M informational checks."""

from decimal import Decimal

from app.rules import bill_citation
from app.schemas import Bill, Finding, FindingType, Severity


def find_code_questions(bill: Bill, known_codes: set[str]) -> tuple[Finding, ...]:
    findings: list[Finding] = []
    for item in bill.line_items:
        if item.code not in known_codes:
            findings.append(
                Finding(
                    finding_type=FindingType.CODE_QUALITY,
                    severity=Severity.LOW,
                    confidence=Decimal("0.7"),
                    affected_line_numbers=(item.line_number,),
                    estimated_amount=item.charge,
                    assumption="The code was not found in the currently ingested public source set.",
                    explanation=f"Code {item.code} was not found in the available public records. Ask the billing office to confirm the code and modifier.",
                    citations=(bill_citation(bill, item.line_number, item.code),),
                )
            )
        elif item.code.startswith("99") and not item.modifiers:
            findings.append(
                Finding(
                    finding_type=FindingType.EM_LEVEL_QUESTION,
                    severity=Severity.INFO,
                    confidence=Decimal("0.35"),
                    affected_line_numbers=(item.line_number,),
                    estimated_amount=None,
                    assumption="CareAudit cannot review clinical documentation or medical necessity.",
                    explanation="This evaluation-and-management line may be worth asking about. CareAudit cannot determine whether the documented level was appropriate.",
                    citations=(bill_citation(bill, item.line_number, item.code),),
                )
            )
    return tuple(findings)
