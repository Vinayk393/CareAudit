"""Evaluate a local LoRA adapter on held-out synthetic bill layouts.

No metric is fabricated: until a GPU run supplies predictions, the committed
result is marked ``not_run`` and the UI says so.
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from statistics import median
from typing import Any

from eval.synth.lora_data import DEFAULT_SEED, generate_records

RESULT_PATH = Path("eval/results/lora_benchmark.json")


def _codes(payload: str) -> set[str]:
    try:
        parsed = json.loads(payload)
        return {str(item["code"]) for item in parsed["line_items"]}
    except (TypeError, ValueError, KeyError):
        return set()


def score_predictions(rows: list[dict[str, str]], predictions: list[str], latencies_ms: list[float]) -> dict[str, Any]:
    """Return exact-code F1, strict schema validity, and generation latency."""
    if len(rows) != len(predictions) or len(rows) != len(latencies_ms):
        raise ValueError("rows, predictions, and latencies must have the same length")
    true_positive = false_positive = false_negative = valid = exact = 0
    for row, predicted in zip(rows, predictions, strict=True):
        expected_codes, predicted_codes = _codes(row["completion"]), _codes(predicted)
        try:
            parsed = json.loads(predicted)
            is_valid = isinstance(parsed.get("line_items"), list) and all(
                isinstance(item.get("code"), str) and isinstance(item.get("line_number"), int)
                for item in parsed["line_items"]
            )
        except (TypeError, ValueError, AttributeError):
            is_valid = False
        valid += int(is_valid)
        exact += int(expected_codes == predicted_codes)
        true_positive += len(expected_codes & predicted_codes)
        false_positive += len(predicted_codes - expected_codes)
        false_negative += len(expected_codes - predicted_codes)
    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0.0
    return {
        "status": "complete",
        "examples": len(rows),
        "held_out_layouts": sorted({row["layout"] for row in rows}),
        "code_f1": round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0,
        "exact_code_accuracy": round(exact / len(rows), 4) if rows else 0.0,
        "schema_validity": round(valid / len(rows), 4) if rows else 0.0,
        "latency_ms": {"p50": round(median(latencies_ms), 2), "p95": round(sorted(latencies_ms)[max(0, int(len(latencies_ms) * 0.95) - 1)], 2)},
    }


def not_run_result() -> dict[str, Any]:
    return {
        "status": "not_run",
        "reason": "A local GPU run is required; no benchmark figures are claimed before then.",
        "model": "Qwen/Qwen3-4B with a local PEFT QLoRA adapter",
        "seed": DEFAULT_SEED,
        "held_out_layouts": ["messy_ocr", "modifier"],
        "metrics_planned": ["code_f1", "schema_validity", "exact_code_accuracy", "latency_ms"],
    }


def write_result(result: dict[str, Any], output: Path = RESULT_PATH) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _predict(adapter: Path, rows: list[dict[str, str]]) -> tuple[list[str], list[float]]:
    try:
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer
    except ImportError as error:  # pragma: no cover - requires a GPU notebook
        raise SystemExit("Install ml/requirements.txt to run a GPU benchmark.") from error
    plan = json.loads((adapter / "training_plan.json").read_text())
    tokenizer = AutoTokenizer.from_pretrained(adapter)
    base = AutoModelForCausalLM.from_pretrained(plan["model"], torch_dtype=torch.float16, device_map="auto", trust_remote_code=True)
    model = PeftModel.from_pretrained(base, adapter)
    predictions, latencies = [], []
    for row in rows:
        inputs = tokenizer(row["prompt"] + "\n\nJSON:\n", return_tensors="pt").to(model.device)
        started = time.perf_counter()
        output = model.generate(**inputs, max_new_tokens=160, do_sample=False)
        latencies.append((time.perf_counter() - started) * 1000)
        predictions.append(tokenizer.decode(output[0][inputs["input_ids"].shape[1] :], skip_special_tokens=True))
    return predictions, latencies


def main() -> None:
    parser = argparse.ArgumentParser(description="Run or record the local LoRA benchmark.")
    parser.add_argument("--adapter", type=Path)
    parser.add_argument("--output", type=Path, default=RESULT_PATH)
    parser.add_argument("--records", type=int, default=3600)
    args = parser.parse_args()
    if args.adapter is None:
        result = not_run_result()
    else:
        rows = [row for row in generate_records(args.records) if row["split"] == "test"]
        predictions, latencies = _predict(args.adapter, rows)
        result = {"model": "local adapter", "seed": DEFAULT_SEED, **score_predictions(rows, predictions, latencies)}
    write_result(result, args.output)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
