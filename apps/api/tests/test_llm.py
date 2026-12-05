import httpx

from app.llm import LLMClient, MockLLMClient


def test_mock_llm_never_calls_network() -> None:
    response = MockLLMClient().draft("redacted")
    assert response.provider == "mock"
    assert response.output_tokens == 20


def test_gemini_then_groq_fallback_uses_mock_transport(monkeypatch) -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        if "generativelanguage" in str(request.url):
            return httpx.Response(429, request=request)
        return httpx.Response(200, json={"choices": [{"message": {"content": "Groq draft"}}], "usage": {"prompt_tokens": 3, "completion_tokens": 4}}, request=request)

    monkeypatch.setenv("GEMINI_API_KEY", "test-gemini")
    monkeypatch.setenv("GROQ_API_KEY", "test-groq")
    client = LLMClient(retries=1, client=httpx.Client(transport=httpx.MockTransport(handler)))
    response = client.draft("normalized only")
    assert response.provider == "groq"
    assert response.input_tokens == 3
    assert len(seen) == 2
