from datetime import date

from app.data.ingest import parse_date


def test_parses_cms_compact_dates() -> None:
    assert parse_date("20220101") == date(2022, 1, 1)
    assert parse_date("20231231") == date(2023, 12, 31)
