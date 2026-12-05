from decimal import Decimal
from pathlib import Path

from app.data.ingest import rows_from_csv
from app.data.normalize import code_candidates, normalize_price_row


def test_normalizes_cms_csv_price_row() -> None:
    actual = normalize_price_row(
        {
            "billing_code": "99214",
            "billing_code_type": "CPT",
            "description": "office visit",
            "gross_charge": "1,250.00",
            "discounted_cash_price": "600.00",
        },
        11,
    )

    assert actual is not None
    assert actual["code"] == "99214"
    assert actual["gross"] == Decimal("1250.00")
    assert actual["cash"] == Decimal("600.00")
    assert actual["source_row"] == 11


def test_rejects_price_without_code() -> None:
    assert normalize_price_row({"description": "no billing code"}, 2) is None


def test_finds_all_cms_wide_code_columns() -> None:
    assert code_candidates({"code|1": "SUP-1", "code|1|type": "CDM", "code|2": "99214"}) == [
        "SUP-1",
        "99214",
    ]


def test_skips_cms_csv_metadata_rows(tmp_path: Path) -> None:
    source = tmp_path / "prices.csv"
    source.write_text("metadata\nvalue\ncode|1,code|1|type,description\n99214,CPT,Office visit\n")
    assert list(rows_from_csv(source)) == [
        {"code|1": "99214", "code|1|type": "CPT", "description": "Office visit"}
    ]
