from eval.adversarial import evaluate


def test_adversarial_eval_reports_non_trivial_metrics() -> None:
    report = evaluate()
    assert report["suite"] == "noisy-adversarial-eval"
    retrieval = report["retrieval"]
    assert 0.0 < retrieval["hybrid"]["mrr_at_5"] < 1.0
    assert 0.0 < retrieval["hybrid"]["recall_at_5"] <= 1.0
    pii = report["pii_redaction"]
    assert pii["false_negative_rate"] > 0.0
    assert pii["false_positive_rate"] > 0.0
    assert report["adversarial_extraction"]["injection_isolation_rate"] == 1.0
