"""Modular external LLM provider clients with secret-safe structured error handling."""

import json
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


def sanitize_error_text(text: str, secret_values: list[str] | None = None) -> str:
    """Strip API keys, Bearer tokens, and key query parameters from any error text."""
    cleaned = str(text or "")
    for secret in secret_values or []:
        if secret and len(secret.strip()) >= 4:
            cleaned = cleaned.replace(secret.strip(), "[REDACTED]")
    # Redact common query parameter and header patterns
    cleaned = re.sub(r"([?&]key=)[^&\s\"']+", r"\1[REDACTED]", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1[REDACTED]", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"(sk-[A-Za-z0-9_\-]{8,})", "[REDACTED]", cleaned)
    cleaned = re.sub(r"(AIza[A-Za-z0-9_\-]{8,})", "[REDACTED]", cleaned)
    return cleaned[:400]


def _extract_json_block(text: str) -> dict | None:
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        match = re.search(r"\{[\s\S]*\}", text or "")
        if match:
            try:
                parsed = json.loads(match.group(0))
                return parsed if isinstance(parsed, dict) else None
            except Exception:
                return None
    return None


@dataclass
class LLMCallResult:
    """Structured outcome from an external AI provider call (never contains credentials)."""

    ok: bool
    provider: str
    model: str
    status: str  # ok | configuration_required | invalid_api_key | rate_limited | timeout | network_error | api_error | invalid_response
    data: dict | None = None
    error_message: str | None = None


def _classify_http_status(provider: str, model: str, status_code: int) -> LLMCallResult:
    if status_code in (401, 403):
        return LLMCallResult(
            ok=False,
            provider=provider,
            model=model,
            status="invalid_api_key",
            error_message=(
                f"Authentication failed with {provider} (HTTP {status_code}). "
                "Please verify the API key configured in backend/.env."
            ),
        )
    if status_code == 429:
        return LLMCallResult(
            ok=False,
            provider=provider,
            model=model,
            status="rate_limited",
            error_message=(
                f"{provider} API rate limit or quota exceeded (HTTP 429). "
                "Please retry shortly or check your provider billing quota."
            ),
        )
    return LLMCallResult(
        ok=False,
        provider=provider,
        model=model,
        status="api_error",
        error_message=f"{provider} API returned HTTP {status_code}.",
    )


class LLMProvider(ABC):
    name: str = "none"
    model: str = "none"

    @abstractmethod
    def evaluate_rubric_result(self, prompt: str) -> LLMCallResult:
        """Execute a rubric evaluation request and return a structured LLMCallResult."""

    def evaluate_rubric(self, prompt: str) -> dict | None:
        """Backward-compatible helper returning only the parsed JSON dict or None."""
        res = self.evaluate_rubric_result(prompt)
        return res.data if res.ok else None

    def _run_with_retries(self, request_fn, api_key: str) -> LLMCallResult:
        attempts = max(1, settings.AI_MAX_RETRIES + 1)
        last_result: LLMCallResult | None = None

        for attempt in range(attempts):
            try:
                resp = request_fn()
                if resp.status_code >= 400:
                    result = _classify_http_status(self.name, self.model, resp.status_code)
                    # Do not retry authentication failures
                    if result.status == "invalid_api_key":
                        return result
                    last_result = result
                    if attempt < attempts - 1 and result.status in ("rate_limited", "api_error"):
                        continue
                    return result

                parsed = self._parse_response_json(resp.json())
                if parsed is None:
                    return LLMCallResult(
                        ok=False,
                        provider=self.name,
                        model=self.model,
                        status="invalid_response",
                        error_message=f"{self.name} returned a response that could not be parsed as valid JSON.",
                    )
                return LLMCallResult(
                    ok=True,
                    provider=self.name,
                    model=self.model,
                    status="ok",
                    data=parsed,
                )
            except httpx.TimeoutException:
                last_result = LLMCallResult(
                    ok=False,
                    provider=self.name,
                    model=self.model,
                    status="timeout",
                    error_message=f"{self.name} API request timed out after {settings.AI_API_TIMEOUT_SECONDS}s.",
                )
            except httpx.RequestError as exc:
                safe_detail = sanitize_error_text(str(exc), [api_key])
                logger.warning("AI provider %s network failure: %s", self.name, safe_detail)
                last_result = LLMCallResult(
                    ok=False,
                    provider=self.name,
                    model=self.model,
                    status="network_error",
                    error_message=f"Unable to reach {self.name} API due to a network error.",
                )
            except Exception as exc:
                safe_detail = sanitize_error_text(str(exc), [api_key])
                logger.warning("AI provider %s unexpected error: %s", self.name, safe_detail)
                return LLMCallResult(
                    ok=False,
                    provider=self.name,
                    model=self.model,
                    status="api_error",
                    error_message=f"Unexpected error communicating with {self.name} API.",
                )

        return last_result or LLMCallResult(
            ok=False,
            provider=self.name,
            model=self.model,
            status="api_error",
            error_message=f"{self.name} API request failed.",
        )

    @abstractmethod
    def _parse_response_json(self, body: dict) -> dict | None:
        """Extract JSON evaluation object from provider response body."""


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self):
        self.model = settings.OPENAI_MODEL

    def _parse_response_json(self, body: dict) -> dict | None:
        content = body.get("choices", [{}])[0].get("message", {}).get("content", "")
        return _extract_json_block(content)

    def evaluate_rubric_result(self, prompt: str) -> LLMCallResult:
        api_key = settings.OPENAI_API_KEY.strip()
        if not api_key:
            return LLMCallResult(
                ok=False,
                provider=self.name,
                model=self.model,
                status="configuration_required",
                error_message="OPENAI_API_KEY is not configured in backend/.env.",
            )

        def _req():
            return httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {api_key}"},
                json={
                    "model": self.model,
                    "temperature": 0.0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are a strict CBSE Class 12 board examiner. Score ONLY according to the "
                                "provided official marking scheme points. Return valid JSON only. Never invent "
                                "requirements and never award marks for missing points."
                            ),
                        },
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=settings.AI_API_TIMEOUT_SECONDS,
            )

        return self._run_with_retries(_req, api_key)


class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self):
        self.model = settings.GEMINI_MODEL

    def _parse_response_json(self, body: dict) -> dict | None:
        parts = body.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = parts[0].get("text", "") if parts else ""
        return _extract_json_block(text)

    def evaluate_rubric_result(self, prompt: str) -> LLMCallResult:
        api_key = settings.GEMINI_API_KEY.strip()
        if not api_key:
            return LLMCallResult(
                ok=False,
                provider=self.name,
                model=self.model,
                status="configuration_required",
                error_message="GEMINI_API_KEY is not configured in backend/.env.",
            )

        def _req():
            # Send API key in header instead of URL query string so it never appears in URL logs
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
            return httpx.post(
                url,
                headers={"x-goog-api-key": api_key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.0, "responseMimeType": "application/json"},
                },
                timeout=settings.AI_API_TIMEOUT_SECONDS,
            )

        return self._run_with_retries(_req, api_key)


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self):
        self.model = settings.ANTHROPIC_MODEL

    def _parse_response_json(self, body: dict) -> dict | None:
        content = body.get("content", [])
        text = content[0].get("text", "") if content else ""
        return _extract_json_block(text)

    def evaluate_rubric_result(self, prompt: str) -> LLMCallResult:
        api_key = settings.ANTHROPIC_API_KEY.strip()
        if not api_key:
            return LLMCallResult(
                ok=False,
                provider=self.name,
                model=self.model,
                status="configuration_required",
                error_message="ANTHROPIC_API_KEY is not configured in backend/.env.",
            )

        def _req():
            return httpx.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                },
                json={
                    "model": self.model,
                    "max_tokens": 1200,
                    "temperature": 0.0,
                    "messages": [{"role": "user", "content": prompt}],
                },
                timeout=settings.AI_API_TIMEOUT_SECONDS,
            )

        return self._run_with_retries(_req, api_key)


def get_llm_provider() -> LLMProvider | None:
    """Return configured external LLM provider instance when provider + API key are present."""
    provider = settings.LLM_PROVIDER.lower().strip()
    if provider == "openai" and settings.OPENAI_API_KEY.strip():
        return OpenAIProvider()
    if provider == "gemini" and settings.GEMINI_API_KEY.strip():
        return GeminiProvider()
    if provider == "anthropic" and settings.ANTHROPIC_API_KEY.strip():
        return AnthropicProvider()
    return None
