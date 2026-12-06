import json

from eval.synth.lora_data import HELD_OUT_LAYOUTS, generate_records, write_dataset


def test_dataset_is_reproducible_and_holds_out_whole_layouts() -> None:
    first = generate_records(total=3000, seed=7)
    assert first == generate_records(total=3000, seed=7)
    assert {row["layout"] for row in first if row["split"] == "test"} == HELD_OUT_LAYOUTS
    assert not ({row["layout"] for row in first if row["split"] == "train"} & HELD_OUT_LAYOUTS)
    assert all(json.loads(row["completion"])["line_items"] for row in first)


def test_writer_emits_manifest(tmp_path) -> None:
    output = tmp_path / "synthetic.jsonl"
    counts = write_dataset(output, total=3000, seed=9)
    assert sum(counts.values()) == 3000
    manifest = json.loads(output.with_suffix(".manifest.json").read_text())
    assert manifest["held_out_layouts"] == sorted(HELD_OUT_LAYOUTS)
