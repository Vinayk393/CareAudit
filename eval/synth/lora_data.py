"""Deterministic synthetic instruction data for the local LoRA benchmark.

The corpus is deliberately derived only from ``samples()`` in this package.
It contains no patient data and holds out entire visual layouts, rather than
near-duplicate records, to avoid overstating generalization.
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from eval.synth.generate import SyntheticBill, samples

DEFAULT_SEED = 20261205
DEFAULT_RECORDS = 3600
HELD_OUT_LAYOUTS = frozenset({"messy_ocr", "modifier"})
SYSTEM_PROMPT = (
    "Extract only medical-bill line items. Return strict JSON with a line_items array; "
    "each item must contain code and line_number. Do not infer details not shown."
)


def _completion(sample: SyntheticBill) -> str:
    """Make a strict, intentionally small target contract from known synthetic codes."""
    payload = {
        "line_items": [
            {"line_number": number, "code": code} for number, code in enumerate(sample.expected_codes, 1)
        ]
    }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True)


def _variant_text(sample: SyntheticBill, rng: random.Random, number: int) -> str:
    """Perturb whitespace and headings without creating extra clinical facts."""
    lines = sample.text.splitlines()
    if rng.random() < 0.5:
        lines = [line.replace(" ", "  ") if index % 2 else line for index, line in enumerate(lines)]
    if rng.random() < 0.4:
        lines.insert(0, f"SYNTHETIC STATEMENT {number:04d}")
    if rng.random() < 0.3:
        lines.append("Synthetic training example — not a real bill")
    return "\n".join(lines)


def generate_records(total: int = DEFAULT_RECORDS, seed: int = DEFAULT_SEED) -> list[dict[str, str]]:
    """Return a reproducible 3k–5k corpus with a layout-level train/test split."""
    if not 3000 <= total <= 5000:
        raise ValueError("total must be between 3000 and 5000")
    rng = random.Random(seed)
    source = samples()
    records: list[dict[str, str]] = []
    for number in range(total):
        sample = source[number % len(source)]
        split = "test" if sample.layout in HELD_OUT_LAYOUTS else "train"
        records.append(
            {
                "id": f"synthetic-{number:05d}",
                "split": split,
                "layout": sample.layout,
                "prompt": f"{SYSTEM_PROMPT}\n\nBill text:\n{_variant_text(sample, rng, number)}",
                "completion": _completion(sample),
            }
        )
    return records


def write_dataset(output: Path, total: int = DEFAULT_RECORDS, seed: int = DEFAULT_SEED) -> dict[str, int]:
    """Write JSONL and a reproducibility manifest, returning split counts."""
    output.parent.mkdir(parents=True, exist_ok=True)
    records = generate_records(total=total, seed=seed)
    with output.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True) + "\n")
    counts = {split: sum(record["split"] == split for record in records) for split in ("train", "test")}
    manifest = {"seed": seed, "records": total, "held_out_layouts": sorted(HELD_OUT_LAYOUTS), **counts}
    output.with_suffix(".manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate deterministic synthetic LoRA JSONL data.")
    parser.add_argument("--output", type=Path, default=Path("data/generated/lora_synthetic.jsonl"))
    parser.add_argument("--records", type=int, default=DEFAULT_RECORDS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()
    counts = write_dataset(args.output, total=args.records, seed=args.seed)
    print(f"Wrote {args.records} synthetic records to {args.output} ({counts['train']} train, {counts['test']} held out).")


if __name__ == "__main__":
    main()
