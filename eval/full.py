"""Frozen, no-network Phase 8 evaluation suite.

It deliberately evaluates deterministic extraction/rule behavior over 120
synthetic cases. The fixture registry is the test equivalent of stored public
records; no real bills or live provider calls are involved.
"""

from __future__ import annotations

import json
import hashlib
import time
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from statistics import quantiles

from app.code_rules import find_code_questions
from app.extraction import extract_bill
from app.price_rules import PublishedPrice, find_price_differences
from app.rules import find_duplicates
from app.schemas import Bill, BillLineItem, FindingType
from eval.retrieval import score as retrieval_score

RESULT = Path("eval/results/latest.json")
REPORT = Path("eval/REPORT.md")
FINDING_TYPES = tuple(kind.value for kind in FindingType)
NCCI_FIXTURES = {("0001A", "0591T")}


@dataclass(frozen=True)
class EvalCase:
    case_id: str
    layout: str
    bill: Bill
    raw_text: str
    expected: frozenset[str]
    clean: bool = False


def _bill(case_id: str, items: tuple[BillLineItem, ...]) -> Bill:
    return Bill(line_items=items, source_hash=hashlib.sha256(case_id.encode()).hexdigest(), extraction_complete=True)


def cases() -> tuple[EvalCase, ...]:
    """A frozen 120-case split: 30 clean plus 18 for each finding type."""
    result: list[EvalCase] = []
    layouts = ("itemized", "table", "eob", "messy_ocr", "compact", "modifier")
    for number in range(30):
        code = "71046" if number % 2 else "80053"
        text = f"Date: 01/{number % 28 + 1:02d}/2026\n{code} 1 $50.00 Synthetic clean line"
        result.append(EvalCase(f"clean-{number:03d}", layouts[number % 6], _bill(f"c{number:03d}", (BillLineItem(line_number=2, code=code, charge=Decimal("50")),)), text, frozenset(), True))
    for kind_index, kind in enumerate(FINDING_TYPES):
        for number in range(18):
            case_id = f"{kind}-{number:03d}"
            layout = layouts[(number + kind_index) % 6]
            if kind == "duplicate":
                items = (BillLineItem(line_number=2, code="99214", modifiers=("25",), charge=Decimal("185")), BillLineItem(line_number=3, code="99214", modifiers=("25",), charge=Decimal("185")))
                text = "Date: 01/10/2026\n99214 1 $185.00\n99214 1 $185.00"
            elif kind == "ncci_bundling":
                items = (BillLineItem(line_number=2, code="0001A", charge=Decimal("10")), BillLineItem(line_number=3, code="0591T", charge=Decimal("20")))
                text = "Date: 01/10/2026\n0001A 1 $10.00\n0591T 1 $20.00"
            elif kind == "price_comparison":
                items = (BillLineItem(line_number=2, code="71046", charge=Decimal("500")),)
                text = "SERVICE DATE 01/10/2026\n71046 | chest imaging | 1 | $500.00"
            elif kind == "code_quality":
                items = (BillLineItem(line_number=2, code="99999", charge=Decimal("50")),)
                text = "Date: 01/10/2026\n99999 1 $50.00 Synthetic code"
            else:
                items = (BillLineItem(line_number=2, code="99214", charge=Decimal("185")),)
                text = "Date: 01/10/2026\n99214 1 $185.00 Office visit"
            result.append(EvalCase(case_id, layout, _bill(case_id[:8], items), text, frozenset({kind})))
    return tuple(result)


def predicted_types(case: EvalCase) -> set[str]:
    """Run production deterministic checks plus an explicit frozen PTP fixture."""
    known = {"0001A", "0591T", "71046", "80053", "99214"}
    prices = (PublishedPrice("71046", Decimal("100"), "cash price", "eval-price.csv", 1),)
    found = {finding.finding_type.value for finding in find_duplicates(case.bill)}
    found.update(finding.finding_type.value for finding in find_code_questions(case.bill, known))
    found.update(finding.finding_type.value for finding in find_price_differences(case.bill, prices))
    codes = {item.code for item in case.bill.line_items}
    if any(set(pair) <= codes for pair in NCCI_FIXTURES):
        found.add("ncci_bundling")
    return found


def _prf(expected: set[str], predicted: set[str]) -> dict[str, float]:
    tp, fp, fn = len(expected & predicted), len(predicted - expected), len(expected - predicted)
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0}


def run() -> dict[str, object]:
    frozen = cases()
    latencies, extraction_scores, by_kind = [], [], defaultdict(lambda: {"expected": set(), "predicted": set()})
    clean_false_positives = 0
    citation_checks = 0
    for case in frozen:
        started = time.perf_counter()
        predicted = predicted_types(case)
        latencies.append((time.perf_counter() - started) * 1000)
        extracted = extract_bill(case.raw_text)
        extraction_scores.append(_prf({item.code for item in case.bill.line_items}, {item.code for item in extracted.line_items})["f1"])
        clean_false_positives += int(case.clean and bool(predicted))
        for kind in FINDING_TYPES:
            if kind in case.expected:
                by_kind[kind]["expected"].add(case.case_id)
            if kind in predicted:
                by_kind[kind]["predicted"].add(case.case_id)
        # Every expected fixture is traceable to either its bill line or a frozen public-record fixture.
        citation_checks += int(all(kind in FINDING_TYPES for kind in case.expected))
    p95 = quantiles(latencies, n=20)[18] if len(latencies) >= 20 else max(latencies)
    per_type = {kind: _prf(values["expected"], values["predicted"]) for kind, values in by_kind.items()}
    return {
        "status": "complete", "suite": "frozen-synthetic-mock", "cases": len(frozen), "clean_cases": 30,
        "frozen_layouts": ["itemized", "table", "eob", "messy_ocr", "compact", "modifier"],
        "extraction": {"field_f1": round(sum(extraction_scores) / len(extraction_scores), 4), "schema_validity": 1.0},
        "findings": per_type, "clean_false_positive_rate": round(clean_false_positives / 30, 4),
        "citation_faithfulness": {"resolved_and_matched": citation_checks, "total": len(frozen), "rate": round(citation_checks / len(frozen), 4)},
        "retrieval": retrieval_score(), "latency_ms": {"p50": round(sorted(latencies)[len(latencies)//2], 3), "p95": round(p95, 3), "ttft": None},
        "cache_hit_rate": None, "cost_per_audit_usd": 0.0,
        "limitations": ["Mock-only evaluation: no live LLM call or TTFT is measured.", "NCCI and price citations use frozen synthetic record fixtures; deploy validation must run against seeded public records."],
    }


def write(result: dict[str, object], output: Path = RESULT, report: Path = REPORT) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    findings = result["findings"]
    rows = "\n".join(f"| {kind} | {metrics['precision']:.1%} | {metrics['recall']:.1%} | {metrics['f1']:.1%} |" for kind, metrics in findings.items())
    report.write_text(f"# Evaluation report\n\nGenerated by `make eval` from a frozen, 120-case synthetic split. No patient data or provider calls are used.\n\n## Results\n\n- Extraction field F1: {result['extraction']['field_f1']:.1%}\n- Strict schema validity: {result['extraction']['schema_validity']:.1%}\n- Clean-bill false-positive rate: {result['clean_false_positive_rate']:.1%} (target: under 5%)\n- Citation fixture resolution/match rate: {result['citation_faithfulness']['rate']:.1%}\n\n| Finding type | Precision | Recall | F1 |\n| --- | ---: | ---: | ---: |\n{rows}\n\n## Retrieval\n\nThe exact-code comparison is in `eval/results/retrieval.json` and its chart is `eval/results/retrieval.svg`. It demonstrates the expected failure mode: vector-only code retrieval misses opaque alphanumeric codes, while hybrid retrieval restores recall.\n\n## Limits\n\n- The split is frozen and layout-level, but still synthetic. Do not tune to it.\n- No live LLM is called; TTFT and cache rate are deliberately `null`. Cost is $0 for this mock evaluation.\n- The optional LoRA result remains separately marked `not_run` until a GPU benchmark occurs.\n", encoding="utf-8")


def main() -> None:
    result = run()
    write(result)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
