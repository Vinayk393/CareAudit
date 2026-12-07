from eval.three_way import pending_report


def test_pending_three_way_report_counts_fixture_corpora() -> None:
    report = pending_report()
    assert report["status"] == "pending_model_runs"
    assert report["corpora"]["synthetic_cases"] == 138
    assert report["corpora"]["pdf_fixture_cases"] == 20
    assert report["models"]["qwen3_4b_lora"]["status"] == "pending"
