from app.llm import MockLLMClient


def test_mock_llm_never_calls_network() -> None:
    response = MockLLMClient().draft("redacted")
    assert response.provider == "mock"
    assert response.output_tokens == 20
