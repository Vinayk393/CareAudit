import json

from eval.lora_benchmark import not_run_result, score_predictions, write_result
from eval.synth.lora_data import generate_records


def test_scores_strict_json_and_code_metrics() -> None:
    rows = [row for row in generate_records(3000) if row["split"] == "test"][:2]
    predictions = [rows[0]["completion"], "not json"]
    result = score_predictions(rows, predictions, [10.0, 20.0])
    assert result["schema_validity"] == 0.5
    assert result["exact_code_accuracy"] == 0.5
    assert result["latency_ms"]["p50"] == 15.0


def test_not_run_result_is_explicit_and_serializable(tmp_path) -> None:
    output = tmp_path / "result.json"
    write_result(not_run_result(), output)
    assert json.loads(output.read_text())["status"] == "not_run"
