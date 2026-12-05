from app.citations import citation_resolves
from app.schemas import Citation


def test_bill_citation_requires_locator_and_value() -> None:
    valid = Citation(source_id="bill:" + "a" * 64, document="Bill", locator="line 3", matched_value="99214", quote="Line 3")
    invalid = valid.model_copy(update={"locator": "unknown"})
    assert citation_resolves(valid) is True
    assert citation_resolves(invalid) is False
