from pathlib import Path

import pytest

from ml.train_lora import DEFAULT_MODEL, build_parser, plan_from_args


def test_default_training_plan_is_t4_conservative() -> None:
    args = build_parser().parse_args(["--dataset", "data/generated/example.jsonl"])
    plan = plan_from_args(args)
    assert plan.model == DEFAULT_MODEL
    assert plan.batch_size == 1
    assert plan.gradient_accumulation == 16
    assert plan.output_dir == Path("ml/outputs/careaudit-lora")


def test_training_plan_rejects_invalid_learning_rate() -> None:
    args = build_parser().parse_args(["--dataset", "x.jsonl", "--learning-rate", "0"])
    with pytest.raises(ValueError, match="learning rate"):
        plan_from_args(args)
