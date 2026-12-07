"""Evidence-honest three-way extraction evaluator.

It defines one report for base Qwen3-4B, its local QLoRA adapter, and an
opt-in hosted baseline.  Without explicitly supplied model runners this
committed report remains pending rather than inventing benchmark values.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from eval.full import cases
from eval.pdf_extraction import synthetic_cases

RESULT_PATH = Path("eval/results/three_way.json")
MODELS = ("base_qwen3_4b", "qwen3_4b_lora", "hosted_api_baseline")


def pending_report() -> dict[str, Any]:
    return {
        "benchmark": "three_way_extraction",
        "status": "pending_model_runs",
        "corpora": {"synthetic_cases": len(cases()), "pdf_fixture_cases": len(synthetic_cases())},
        "metrics_planned": ["schema_validity", "extraction_field_f1", "clean_bill_false_positive_rate", "latency_ms_p50", "latency_ms_p95"],
        "models": {model: {"status": "pending", "metrics": None} for model in MODELS},
        "disclaimer": "No GPU or hosted-provider benchmark was run. PDF fixtures are synthetic text-based extraction fixtures, not OCR or real-bill results.",
    }


def write_report(report: dict[str, Any], output: Path = RESULT_PATH) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    report = pending_report()
    write_report(report)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
