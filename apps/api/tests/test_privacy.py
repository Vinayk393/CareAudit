from app.privacy import raw_fallback_is_safe


def test_raw_fallback_refuses_common_pii() -> None:
    assert raw_fallback_is_safe("CPT 99214 for a redacted person") is True
    assert raw_fallback_is_safe("SSN 123-45-6789") is False
    assert raw_fallback_is_safe("email fake.patient@example.test") is False
    assert raw_fallback_is_safe("DOB: 01/02/1980") is False
    assert raw_fallback_is_safe("member ID AB-12345678") is False
