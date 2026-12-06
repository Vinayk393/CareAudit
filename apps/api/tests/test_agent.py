import pytest

from app.agent import JsonPlusSerializer, build_graph, verify_codes
from app.schemas import Bill, BillLineItem


def test_graph_pauses_after_extraction_for_confirmation() -> None:
    graph = build_graph()
    state = graph.invoke(
        {"bill": Bill(line_items=(BillLineItem(line_number=1, code="99214"),), source_hash="c" * 64, extraction_complete=True)},
        {"configurable": {"thread_id": "test-confirmation"}},
    )
    assert state["stage"] == "awaiting_confirmation"


def test_verify_stage_rejects_unconfirmed_bill() -> None:
    with pytest.raises(ValueError, match="confirmation"):
        verify_codes({})


def test_checkpoint_serializer_disables_pickle_fallback() -> None:
    assert JsonPlusSerializer(pickle_fallback=False).pickle_fallback is False
