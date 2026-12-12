"""LLMClient: every model call is logged to calls.jsonl, cached, retried and budgeted.

    client = LLMClient(run)                                   # uses configs/models.yaml
    call = client.chat("gemini-flash", messages, stage="ideas")
    call.response_text, call.call_id                          # cite call_id in produced_by

- **Logged:** success or failure, one ``LLMCall`` record per attempt sequence (never the API key).
- **Cached / resumable:** the same (model, messages, params, replicate) returns the logged
  answer instead of paying again. Use ``replicate=0..k-1`` for independent repeated samples
  (e.g. 5 reviews of one idea by the same model).
- **Budgeted:** ``max_calls`` stops a runaway loop before it spends money.
"""

from __future__ import annotations

import hashlib
import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Callable, Iterable, TypeVar

from ..contracts import LLMCall
from ..store import Run, read_jsonl, utcnow
from .backends import Backend, BackendError, Message
from .registry import ModelRegistry, ModelSpec

T = TypeVar("T")
R = TypeVar("R")


class BudgetExceeded(RuntimeError):
    pass


def cache_key(provider: str, model_id: str, messages: list[Message], params: dict[str, Any], replicate: int) -> str:
    blob = json.dumps([provider, model_id, messages, params, replicate], sort_keys=True, default=str)
    return hashlib.sha256(blob.encode()).hexdigest()[:24]


def derive_seed(key: str) -> int:
    return int(key[:8], 16) & 0x7FFFFFFF


class LLMClient:
    def __init__(
        self,
        run: Run,
        *,
        registry: ModelRegistry | None = None,
        backend: Backend | None = None,
        max_calls: int | None = 500,
        max_retries: int = 5,
        retry_backoff_s: float = 2.0,
        max_backoff_s: float = 120.0,
        use_cache: bool = True,
    ):
        self.run = run
        self.registry = registry or ModelRegistry()
        self._backend_override = backend
        self.max_calls = max_calls
        self.max_retries = max_retries
        self.retry_backoff_s = retry_backoff_s
        self.max_backoff_s = max_backoff_s
        self.use_cache = use_cache
        self.calls_made = 0
        self._lock = threading.Lock()
        self._cache: dict[str, LLMCall] = {}
        if use_cache:
            records, _ = read_jsonl(run.file("calls.jsonl"))
            for r in records:
                if r.get("status") == "ok" and r.get("cache_key"):
                    self._cache[r["cache_key"]] = LLMCall.model_validate(r)

    def spec(self, model: str) -> ModelSpec:
        if self._backend_override is not None and model not in (self.registry.config.get("models") or {}):
            return ModelSpec(alias=model, model_id=model, provider=self._backend_override.provider)
        return self.registry.model(model)

    def chat(
        self,
        model: str,
        messages: list[Message],
        *,
        stage: str,
        replicate: int = 0,
        prompt_id: str | None = None,
        prompt_hash: str | None = None,
        **params: Any,
    ) -> LLMCall:
        """One logged call. Returns the LLMCall record; check ``.status`` ('ok' or 'error')."""
        spec = self.spec(model)
        backend = self._backend_override or self.registry.backend(spec.provider)
        gen_params = {**spec.defaults, **params}
        key = cache_key(backend.provider, spec.model_id, messages, gen_params, replicate)
        if gen_params.get("seed") == "auto":
            gen_params["seed"] = derive_seed(key)

        if self.use_cache and key in self._cache:
            return self._cache[key]

        with self._lock:
            if self.max_calls is not None and self.calls_made >= self.max_calls:
                raise BudgetExceeded(
                    f"max_calls={self.max_calls} reached for this client. Raise it deliberately if the run is meant to be larger."
                )
            self.calls_made += 1

        started = utcnow()
        gen, error, attempts = None, None, 0
        while attempts <= self.max_retries:
            attempts += 1
            try:
                gen = backend.generate(spec.model_id, messages, **gen_params, extra_body=spec.extra_body or None)
                break
            except BackendError as e:
                error = str(e)
                if not e.retryable or attempts > self.max_retries:
                    break
                wait = max(self.retry_backoff_s * 2 ** (attempts - 1), e.retry_after or 0.0)
                time.sleep(min(wait, self.max_backoff_s))
            except Exception as e:  # record, don't crash a whole batch
                error = f"{type(e).__name__}: {e}"
                break

        record = LLMCall(
            call_id=uuid.uuid4().hex[:16],
            timestamp=started,
            stage=stage,
            model_alias=spec.alias,
            model_id=gen.model if gen else spec.model_id,
            provider=backend.provider,
            params={k: v for k, v in gen_params.items()},
            messages=messages,
            response_text=gen.text if gen else None,
            reasoning_text=gen.reasoning if gen else None,
            finish_reason=gen.finish_reason if gen else None,
            usage=gen.usage if gen else {},
            latency_s=gen.latency_s if gen else None,
            status="ok" if gen else "error",
            error=None if gen else (error or "unknown error"),
            attempts=attempts,
            replicate=replicate,
            cache_key=key,
            prompt_id=prompt_id,
            prompt_hash=prompt_hash,
        )
        self.run.append("calls.jsonl", record)
        if gen is not None and self.use_cache:
            self._cache[key] = record
        return record


def parallel_map(fn: Callable[[T], R], items: Iterable[T], workers: int = 4) -> list[R]:
    """Run ``fn`` over items with a thread pool, keeping input order. Exceptions propagate."""
    items = list(items)
    if workers <= 1:
        return [fn(x) for x in items]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(fn, items))
