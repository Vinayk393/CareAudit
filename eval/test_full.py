from eval.full import cases, run, write


def test_frozen_suite_has_required_coverage() -> None:
    frozen = cases()
    assert len(frozen) == 120
    assert sum(case.clean for case in frozen) == 30
    assert {case.layout for case in frozen} == {"itemized", "table", "eob", "messy_ocr", "compact", "modifier"}


def test_mock_eval_meets_clean_false_positive_target_and_writes_report(tmp_path) -> None:
    result = run()
    assert result["clean_false_positive_rate"] < 0.05
    assert result["extraction"]["schema_validity"] == 1.0
    write(result, tmp_path / "latest.json", tmp_path / "REPORT.md")
    assert "Evaluation report" in (tmp_path / "REPORT.md").read_text()
