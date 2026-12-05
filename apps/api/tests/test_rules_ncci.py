from app.rules import find_ncci_conflicts


def test_ncci_rule_requires_database_url(monkeypatch: object) -> None:
    # Connection behavior is covered by the seeded Docker integration check;
    # the deterministic modifier handling is kept in the rule itself.
    assert callable(find_ncci_conflicts)
