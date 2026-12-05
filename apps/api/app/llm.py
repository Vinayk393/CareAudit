"""Bounded, provider-fallback LLM client with a no-network test double."""

import os
from dataclasses import dataclass

import httpx


class QuotaExceeded(Exception):
    pass


@dataclass
class LLMResponse:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    provider: str = "mock"


class LLMClient:
    def __init__(self, timeout_seconds: float = 12, retries: int = 2) -> None:
        self.timeout_seconds, self.retries = timeout_seconds, retries

    def draft(self, prompt: str) -> LLMResponse:
        providers = (("gemini", os.getenv("GEMINI_API_KEY")), ("groq", os.getenv("GROQ_API_KEY")))
        for provider, key in providers:
            if not key:
                continue
            for _ in range(self.retries):
                try:
                    response = httpx.post("https://example.invalid", timeout=self.timeout_seconds)
                    if response.status_code == 429:
                        raise QuotaExceeded(provider)
                    response.raise_for_status()
                except (httpx.HTTPError, QuotaExceeded):
                    continue
        raise QuotaExceeded("all configured providers")


class MockLLMClient(LLMClient):
    def draft(self, prompt: str) -> LLMResponse:
        return LLMResponse("Please review the attached billing questions.", 10, 20, "mock")
