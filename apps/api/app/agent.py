"""Checkpointed LangGraph audit flow with a required confirmation boundary."""

import os
from typing import Any, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.graph import END, START, StateGraph

from app.citations import verified_findings
from app.code_rules import find_code_questions
from app.price_rules import PublishedPrice, find_price_differences, published_prices_for_codes
from app.rules import find_duplicates, find_ncci_conflicts, find_unit_limit_questions
from app.schemas import Bill, Finding


class AuditState(TypedDict, total=False):
    bill: Bill
    confirmed: bool
    known_codes: set[str]
    published_prices: tuple[PublishedPrice, ...]
    database_url: str
    findings: tuple[Finding, ...]
    draft: str
    stage: str


def extract(state: AuditState) -> AuditState:
    return {"stage": "awaiting_confirmation", "findings": ()}


def verify_codes(state: AuditState) -> AuditState:
    if not state.get("confirmed"):
        raise ValueError("Bill-line confirmation is required before the audit can continue.")
    return {"stage": "verifying", "findings": find_code_questions(state["bill"], state.get("known_codes", set()))}


def audit_rules(state: AuditState) -> AuditState:
    bill = state["bill"]
    database_url = state.get("database_url") or os.getenv("DATABASE_URL")
    published = state.get("published_prices") or ()
    findings = [*state.get("findings", ()), *find_duplicates(bill), *find_unit_limit_questions(bill)]
    findings.extend(find_ncci_conflicts(bill, database_url))
    if database_url:
        published = published or published_prices_for_codes({item.code for item in bill.line_items}, database_url)
    findings.extend(find_price_differences(bill, published))
    return {"stage": "auditing", "findings": tuple(findings)}


def draft_appeal(state: AuditState) -> AuditState:
    verified = verified_findings(state.get("findings", ()))
    return {
        "stage": "done",
        "findings": verified,
        "draft": "Please review the attached questions and published-source citations. I am requesting an explanation of the listed bill lines.",
    }


def build_graph() -> Any:
    graph = StateGraph(AuditState)
    graph.add_node("extract", extract)
    graph.add_node("verify_codes", verify_codes)
    graph.add_node("audit_rules", audit_rules)
    graph.add_node("draft_appeal", draft_appeal)
    graph.add_edge(START, "extract")
    graph.add_edge("extract", "verify_codes")
    graph.add_edge("verify_codes", "audit_rules")
    graph.add_edge("audit_rules", "draft_appeal")
    graph.add_edge("draft_appeal", END)
    # The pinned LangGraph serializer has no module allowlist API. Explicitly
    # disabling its pickle fallback keeps checkpoints on the JSON/msgpack path.
    checkpoint_serde = JsonPlusSerializer(pickle_fallback=False)
    return graph.compile(checkpointer=MemorySaver(serde=checkpoint_serde), interrupt_before=["verify_codes"])
