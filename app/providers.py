from __future__ import annotations

import os
from typing import Protocol

import httpx


MAX_MODEL_RESPONSE_CHARS = 20_000
MAX_MODEL_REQUEST_CHARS = 20_000
OLLAMA_TIMEOUT_SECONDS = 3.0


class ProviderUnavailableError(RuntimeError):
    pass


class ModelProvider(Protocol):
    name: str

    def generate(self, prompt: str) -> str:
        ...


class OllamaProvider:
    name = "ollama"

    def __init__(
        self,
        *,
        base_url: str | None = None,
        model: str | None = None,
        timeout_seconds: float = OLLAMA_TIMEOUT_SECONDS,
    ) -> None:
        self.base_url = (
            base_url
            or os.environ.get("SENTINELOPS_OLLAMA_URL", "http://127.0.0.1:11434")
        ).rstrip("/")
        self.model = model or os.environ.get("SENTINELOPS_OLLAMA_MODEL", "")
        self.timeout_seconds = timeout_seconds
        parsed = httpx.URL(self.base_url)
        if parsed.scheme != "http" or parsed.host not in {"127.0.0.1", "localhost"}:
            raise ProviderUnavailableError("ollama endpoint is not allow-listed")
        if not self.model:
            raise ProviderUnavailableError("ollama model is not explicitly configured")
        if (
            len(self.model) > 128
            or any(character.isspace() for character in self.model)
        ):
            raise ProviderUnavailableError("ollama model configuration is invalid")

    def generate(self, prompt: str) -> str:
        if len(prompt) > MAX_MODEL_REQUEST_CHARS:
            raise ProviderUnavailableError("model prompt exceeds the bounded size")
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(
                    f"{self.base_url}/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {"num_predict": 800, "temperature": 0},
                    },
                    follow_redirects=False,
                )
            if response.status_code >= 400:
                raise ProviderUnavailableError("ollama provider unavailable")
            body = response.json()
            output = body.get("response")
            if not isinstance(output, str) or not output:
                raise ProviderUnavailableError("ollama returned no text")
            if len(output) > MAX_MODEL_RESPONSE_CHARS:
                raise ProviderUnavailableError("model response exceeds the bounded size")
            return output
        except ProviderUnavailableError:
            raise
        except (httpx.HTTPError, ValueError, TypeError):
            raise ProviderUnavailableError("ollama provider unavailable") from None


class DeterministicFallbackProvider:
    name = "DETERMINISTIC_FALLBACK"

    def __init__(self, assessment_factory):
        self.assessment_factory = assessment_factory

    def generate(self, prompt: str) -> str:
        if len(prompt) > MAX_MODEL_REQUEST_CHARS:
            raise ProviderUnavailableError("model prompt exceeds the bounded size")
        import json

        context = json.loads(prompt)
        assessment = self.assessment_factory(context)
        output = assessment.model_dump_json()
        if len(output) > MAX_MODEL_RESPONSE_CHARS:
            raise ProviderUnavailableError("fallback response exceeds the bounded size")
        return output


def create_provider(assessment_factory) -> ModelProvider:
    provider_name = os.environ.get("SENTINELOPS_LLM_PROVIDER", "").strip().lower()
    fallback_enabled = os.environ.get(
        "SENTINELOPS_ALLOW_DETERMINISTIC_FALLBACK",
        "false",
    ).strip().lower() in {"1", "true", "yes"}
    if provider_name in {"", "deterministic"}:
        if provider_name == "deterministic":
            return DeterministicFallbackProvider(assessment_factory)
        if fallback_enabled:
            return DeterministicFallbackProvider(assessment_factory)
        raise ProviderUnavailableError(
            "no LLM provider configured; set SENTINELOPS_LLM_PROVIDER=ollama "
            "or deterministic"
        )
    if provider_name == "ollama":
        return OllamaProvider()
    raise ProviderUnavailableError("unsupported or unconfigured LLM provider")
