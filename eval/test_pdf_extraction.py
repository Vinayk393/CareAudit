from eval.pdf_extraction import run, synthetic_cases


def test_pdf_fixture_benchmark_has_twenty_cases_and_honest_label() -> None:
    result = run()
    assert len(synthetic_cases()) == 20
    assert result["benchmark"] == "synthetic_pdf_fixture_extraction"
    assert result["schema_validity"] == 1.0
    assert "not a real document" in str(result["disclaimer"])
