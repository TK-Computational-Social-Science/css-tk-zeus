"""Model backends. Adapted from noosphere.providers (OpenAI-compatible + offline mock).

One backend covers OpenAI, Anthropic, Gemini, xAI, Groq, OpenRouter, Ollama, vLLM and the
Bifrost gateway, because all of them expose ``POST /v1/chat/completions``. Credentials stay
in the request headers and are never written to results, logs or ``repr``.
"""

from __future__ import annotations

import hashlib
import json
import random
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol, runtime_checkable

import requests

Message = dict[str, Any]
RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504, 529}


class BackendError(RuntimeError):
    """A failed call. ``retryable`` hints whether trying again may help."""

    def __init__(self, message: str, *, retryable: bool = False, status_code: int | None = None,
                 retry_after: float | None = None):
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code
        self.retry_after = retry_after  # seconds, from the server's Retry-After header


@dataclass
class Generation:
    text: str
    model: str
    provider: str
    latency_s: float
    finish_reason: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    reasoning: str | None = None


@runtime_checkable
class Backend(Protocol):
    provider: str

    def generate(self, model: str, messages: list[Message], **params: Any) -> Generation: ...


def chat_completions_url(base_url: str) -> str:
    """Accept ``https://host``, ``https://host/v1``, ``.../openai`` or the full endpoint URL."""
    url = base_url.rstrip("/")
    if url.endswith("/chat/completions"):
        return url
    if url.endswith(("/v1", "/openai", "/v1beta/openai")):
        return url + "/chat/completions"
    return url + "/v1/chat/completions"


def _retry_after(resp: requests.Response) -> float | None:
    value = (getattr(resp, "headers", None) or {}).get("retry-after")
    try:
        return float(value) if value is not None else None
    except ValueError:
        return None


class OpenAICompatibleBackend:
    provider = "openai_compatible"

    def __init__(
        self,
        base_url: str,
        api_key: str | None = None,
        *,
        provider: str | None = None,
        auth_header: str = "Authorization",
        auth_prefix: str = "Bearer ",
        extra_headers: dict[str, str] | None = None,
        default_timeout: float = 120.0,
        session: requests.Session | None = None,
    ):
        if not base_url:
            raise ValueError("base_url is empty: set the provider's base URL env var in .env")
        self.url = chat_completions_url(base_url)
        if provider:
            self.provider = provider
        self.default_timeout = default_timeout
        self._headers = {"Content-Type": "application/json", **(extra_headers or {})}
        if api_key:
            self._headers[auth_header] = f"{auth_prefix}{api_key}"
        self._session = session or requests.Session()

    def __repr__(self) -> str:
        return f"{type(self).__name__}(provider={self.provider!r}, url={self.url!r})"

    def generate(self, model: str, messages: list[Message], **params: Any) -> Generation:
        timeout = params.pop("timeout", None) or self.default_timeout
        extra_body = params.pop("extra_body", None) or {}
        body = {"model": model, "messages": messages, **{k: v for k, v in params.items() if v is not None}, **extra_body}
        t0 = time.perf_counter()
        try:
            resp = self._session.post(self.url, json=body, headers=self._headers, timeout=timeout)
        except requests.Timeout as e:
            raise BackendError(f"timeout after {timeout}s", retryable=True) from e
        except requests.ConnectionError as e:
            raise BackendError(f"connection error: {type(e).__name__}", retryable=True) from e
        latency = time.perf_counter() - t0
        if resp.status_code != 200:
            raise BackendError(
                f"HTTP {resp.status_code} from {self.url}: {resp.text[:500]}",
                retryable=resp.status_code in RETRYABLE_STATUS,
                status_code=resp.status_code,
                retry_after=_retry_after(resp),
            )
        try:
            data = resp.json()
            choice = data["choices"][0]
            message = choice["message"]
            content = message.get("content") or ""
            if isinstance(content, list):  # content parts
                content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
            reasoning = message.get("reasoning_content") or message.get("reasoning")
        except (ValueError, KeyError, IndexError, TypeError) as e:
            raise BackendError(f"unexpected response shape: {resp.text[:500]}") from e
        return Generation(
            text=content,
            model=data.get("model", model),
            provider=self.provider,
            latency_s=round(latency, 4),
            finish_reason=choice.get("finish_reason"),
            usage=data.get("usage") or {},
            reasoning=reasoning if isinstance(reasoning, str) else None,
        )


Responder = Callable[[list[Message], random.Random], str]


class MockBackend:
    """Offline backend for tests and dry runs. Its answers are NOT model output.

    Pass ``responder(messages, rng) -> text`` to script answers; the rng is seeded from the
    request, so the same request gives the same answer.
    """

    provider = "mock"

    def __init__(self, responder: Responder | None = None):
        self.responder = responder or (lambda msgs, rng: '{"answer": 1}')
        self.n_calls = 0

    def generate(self, model: str, messages: list[Message], **params: Any) -> Generation:
        self.n_calls += 1
        key = json.dumps([model, messages, params.get("seed")], sort_keys=True, default=str).encode()
        rng = random.Random(int(hashlib.sha256(key).hexdigest()[:12], 16))
        return Generation(text=self.responder(messages, rng), model=model, provider="mock", latency_s=0.0, finish_reason="stop")
