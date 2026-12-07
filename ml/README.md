# Local LoRA benchmark

This optional benchmark trains a **local adapter only**. It does not change the live Gemini/Groq demo, upload an adapter, or use real bills. The default base model is `Qwen/Qwen3-4B`, checked on 2026-12-05 as Apache-2.0 in its official model card.

## Free T4 notebook run

In a fresh Colab or Kaggle T4 notebook, clone this repository and run:

```bash
pip install -r ml/requirements.txt
python -m eval.synth.lora_data --output data/generated/lora_synthetic.jsonl --records 3600 --seed 20261205
python ml/train_lora.py --dataset data/generated/lora_synthetic.jsonl
```

The fixed plan uses PyTorch, Transformers, PEFT and TRL's `SFTTrainer` with 4-bit NF4 quantization, PEFT LoRA (`r=16`, `alpha=32`, `dropout=0.05`), a batch size of one, gradient accumulation of 16, two epochs, and seed `20261205`. Its adapter, tokenizer, `training_plan.json`, and `training_metrics.json` (loss history, hyperparameters, and peak VRAM) are written to `ml/outputs/careaudit-lora/`, which is ignored by Git. The same commands work on a single T4/A10G in Colab, Modal, or RunPod.

The generated data splits by layout: `messy_ocr` and `modifier` are completely held out. This makes the reported benchmark more useful than a random split but does not establish production safety.

After training, run `python -m eval.lora_benchmark --adapter ml/outputs/careaudit-lora`. It records code-level F1, strict JSON schema validity, exact-code accuracy, and p50/p95 generation latency in `eval/results/lora_benchmark.json`.
