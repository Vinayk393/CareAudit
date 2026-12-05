from app.price_rules import published_prices_for_codes


def test_empty_price_query_skips_database_connection() -> None:
    assert published_prices_for_codes(set()) == ()
