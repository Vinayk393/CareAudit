"""Bounded Gemini-first, Groq-fallback client for redacted audit drafts."""

import os
from dataclasses import dataclass

import httpx


# USD per million tokens; source/date are recorded in docs/DECISIONS.md.
REFERENCE_RATES_USD_PER_MILLION = {
    ("gemini", "gemini-2.5-flash"): (0.30, 2.50),
    ("groq", "openai/gpt-oss-20b"): (0.17, 0.36),
}


def reference_cost_usd(response: "LLMResponse") -> float:
    input_rate, output_rate = REFERENCE_RATES_USD_PER_MILLION.get(
        (response.provider, response.model), (0.0, 0.0)
    )
    return (response.input_tokens * input_rate + response.output_tokens * output_rate) / 1_000_000


class QuotaExceeded(Exception):
    """All configured providers rejected work because of quota or availability."""


@dataclass(frozen=True)
class LLMResponse:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    provider: str = "mock"
    model: str = "mock"


class LLMClient:
    """Call Gemini, then Groq, with finite retries and no background work."""

    def __init__(self, timeout_seconds: float = 12, retries: int = 2, client: httpx.Client | None = None) -> None:
        self.timeout_seconds = timeout_seconds
        self.retries = max(1, retries)
        self._client = client or httpx.Client(timeout=timeout_seconds)

    def draft(self, prompt: str) -> LLMResponse:
        providers = (
            ("gemini", os.getenv("GEMINI_API_KEY"), os.getenv("GEMINI_MODEL", "gemini-2.5-flash")),
            ("groq", os.getenv("GROQ_API_KEY"), os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")),
        )
        attempted = False
        for provider, key, model in providers:
            if not key:
                continue
            attempted = True
            for _ in range(self.retries):
                try:
                    return self._request(provider, key, model, prompt)
                except (httpx.HTTPError, ValueError):
                    continue
        if attempted:
            raise QuotaExceeded("configured providers are unavailable or quota-limited")
        raise QuotaExceeded("no LLM provider is configured")

    def _request(self, provider: str, api_key: str, model: str, prompt: str) -> LLMResponse:
        if provider == "gemini":
            response = self._client.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": api_key},
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=self.timeout_seconds,
            )
            response.raise_for_status()
            payload = response.json()
            text = payload["candidates"][0]["content"]["parts"][0]["text"]
            usage = payload.get("usageMetadata", {})
            return LLMResponse(text, usage.get("promptTokenCount", 0), usage.get("candidatesTokenCount", 0), provider, model)

        response = self._client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json={"model": model, "messages": [{"role": "user", "content": prompt}]},
            timeout=self.timeout_seconds,
        )
        response.raise_for_status()
        payload = response.json()
        usage = payload.get("usage", {})
        return LLMResponse(payload["choices"][0]["message"]["content"], usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0), provider, model)


class MockLLMClient(LLMClient):
    """Test double which records only the normalized prompt supplied by the app."""

    def __init__(self) -> None:
        self.prompts: list[str] = []

    def draft(self, prompt: str) -> LLMResponse:
        self.prompts.append(prompt)
        return LLMResponse("Please review the listed billing questions.", 10, 20, "mock", "mock")
