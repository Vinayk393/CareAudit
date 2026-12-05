from app.code_rules import find_code_questions
from app.schemas import Bill, BillLineItem, FindingType


def test_unknown_code_and_em_question_are_conservative() -> None:
    bill = Bill(line_items=(BillLineItem(line_number=1, code="99999"), BillLineItem(line_number=2, code="99214")), source_hash="b" * 64, extraction_complete=True)
    kinds = {finding.finding_type for finding in find_code_questions(bill, {"99214"})}
    assert FindingType.CODE_QUALITY in kinds
    assert FindingType.EM_LEVEL_QUESTION in kinds
