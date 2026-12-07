"""Train a local QLoRA adapter for CareAudit's synthetic extraction benchmark.

This is intentionally separate from the live product: it reads only generated
synthetic data and writes an adapter locally. It never uploads models or data.
"""

from __future__ import annotations

import argparse
import json
import random
from dataclasses import asdict, dataclass
from pathlib import Path

DEFAULT_MODEL = "Qwen/Qwen3-4B"
DEFAULT_SEED = 20261205


@dataclass(frozen=True)
class TrainingPlan:
    model: str
    dataset: Path
    output_dir: Path
    seed: int
    epochs: int
    learning_rate: float
    batch_size: int
    gradient_accumulation: int
    max_length: int
    lora_r: int
    lora_alpha: int


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Fine-tune a QLoRA adapter on synthetic CareAudit data.")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=Path("ml/outputs/careaudit-lora"))
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--learning-rate", type=float, default=2e-4)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--gradient-accumulation", type=int, default=16)
    parser.add_argument("--max-length", type=int, default=768)
    parser.add_argument("--lora-r", type=int, default=16)
    parser.add_argument("--lora-alpha", type=int, default=32)
    return parser


def plan_from_args(args: argparse.Namespace) -> TrainingPlan:
    if args.epochs < 1 or args.batch_size < 1 or args.gradient_accumulation < 1 or args.max_length < 128 or args.lora_r < 1 or args.lora_alpha < 1:
        raise ValueError("epochs, batch size, accumulation, and max length must be positive (max length >= 128)")
    if args.learning_rate <= 0:
        raise ValueError("learning rate must be positive")
    return TrainingPlan(**vars(args))


def _load_rows(dataset: Path) -> list[dict[str, str]]:
    return [json.loads(line) for line in dataset.read_text(encoding="utf-8").splitlines() if line.strip()]


def train(plan: TrainingPlan) -> None:
    """Run QLoRA. Imports stay here so metadata/tests need no GPU packages."""
    try:
        import torch
        from datasets import Dataset
        from peft import LoraConfig, TaskType, get_peft_model, prepare_model_for_kbit_training
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, TrainingArguments
        from trl import SFTTrainer
    except ImportError as error:  # pragma: no cover - exercised in a GPU notebook
        raise SystemExit("Install ml/requirements.txt in a CUDA notebook before training.") from error

    random.seed(plan.seed)
    torch.manual_seed(plan.seed)
    rows = [row for row in _load_rows(plan.dataset) if row["split"] == "train"]
    if not rows:
        raise ValueError("dataset has no train rows")
    tokenizer = AutoTokenizer.from_pretrained(plan.model, trust_remote_code=True)
    tokenizer.pad_token = tokenizer.pad_token or tokenizer.eos_token
    quantization = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_compute_dtype=torch.float16)
    model = AutoModelForCausalLM.from_pretrained(plan.model, quantization_config=quantization, device_map="auto", trust_remote_code=True)
    model = prepare_model_for_kbit_training(model)
    model = get_peft_model(model, LoraConfig(r=plan.lora_r, lora_alpha=plan.lora_alpha, lora_dropout=0.05, bias="none", task_type=TaskType.CAUSAL_LM, target_modules=["q_proj", "k_proj", "v_proj", "o_proj"]))

    def tokenize(row: dict[str, str]) -> dict[str, list[int]]:
        prompt = row["prompt"] + "\n\nJSON:\n"
        full = prompt + row["completion"] + tokenizer.eos_token
        encoded = tokenizer(full, truncation=True, max_length=plan.max_length)
        prompt_tokens = tokenizer(prompt, truncation=True, max_length=plan.max_length)["input_ids"]
        encoded["labels"] = [-100] * len(prompt_tokens) + encoded["input_ids"][len(prompt_tokens) :]
        return encoded

    dataset = Dataset.from_list(rows).map(tokenize, remove_columns=list(rows[0]))
    arguments = TrainingArguments(
        output_dir=str(plan.output_dir), num_train_epochs=plan.epochs, learning_rate=plan.learning_rate,
        per_device_train_batch_size=plan.batch_size, gradient_accumulation_steps=plan.gradient_accumulation,
        fp16=True, logging_steps=10, save_strategy="epoch", report_to=[], seed=plan.seed,
    )
    trainer = SFTTrainer(model=model, args=arguments, train_dataset=dataset, processing_class=tokenizer)
    trainer.train()
    plan.output_dir.mkdir(parents=True, exist_ok=True)
    model.save_pretrained(plan.output_dir)
    tokenizer.save_pretrained(plan.output_dir)
    (plan.output_dir / "training_plan.json").write_text(json.dumps(asdict(plan), default=str, indent=2) + "\n")
    metrics = {
        "status": "complete",
        "hyperparameters": asdict(plan),
        "loss_history": [entry for entry in trainer.state.log_history if "loss" in entry],
        "peak_vram_bytes": int(torch.cuda.max_memory_allocated()) if torch.cuda.is_available() else None,
    }
    (plan.output_dir / "training_metrics.json").write_text(json.dumps(metrics, default=str, indent=2) + "\n")


def main() -> None:
    plan = plan_from_args(build_parser().parse_args())
    train(plan)


if __name__ == "__main__":
    main()
