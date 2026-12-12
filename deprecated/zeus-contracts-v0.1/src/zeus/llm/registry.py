"""``configs/models.yaml`` -> model aliases and backends. Secrets come only from env vars."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .backends import Backend, MockBackend, OpenAICompatibleBackend


@dataclass
class ModelSpec:
    alias: str
    model_id: str
    provider: str
    family: str | None = None
    defaults: dict[str, Any] = field(default_factory=dict)
    extra_body: dict[str, Any] = field(default_factory=dict)


def load_env() -> None:
    try:
        from dotenv import find_dotenv, load_dotenv
    except ImportError:  # pragma: no cover
        return
    load_dotenv(find_dotenv(usecwd=True), override=False)


def default_models_path() -> Path:
    env = os.environ.get("ZEUS_MODELS")
    if env:
        return Path(env)
    for base in (Path.cwd(), *Path.cwd().parents):
        cand = base / "configs" / "models.yaml"
        if cand.exists():
            return cand
    return Path(__file__).resolve().parents[3] / "configs" / "models.yaml"


class ModelRegistry:
    def __init__(self, config: dict[str, Any] | None = None, path: str | Path | None = None):
        if config is None:
            p = Path(path) if path else default_models_path()
            config = yaml.safe_load(p.read_text()) if p.exists() else {}
        self.config = config or {}
        self._backends: dict[str, Backend] = {}

    def model(self, alias: str) -> ModelSpec:
        entry = (self.config.get("models") or {}).get(alias)
        if entry is None:
            raise KeyError(
                f"Unknown model alias {alias!r}. Add it to configs/models.yaml "
                f"(known: {sorted(self.config.get('models') or {})})"
            )
        return ModelSpec(
            alias=alias,
            model_id=entry["model"],
            provider=entry["provider"],
            family=entry.get("family"),
            defaults=dict(entry.get("defaults") or {}),
            extra_body=dict(entry.get("extra_body") or {}),
        )

    def backend(self, provider: str) -> Backend:
        if provider in self._backends:
            return self._backends[provider]
        load_env()
        if provider == "mock" or os.environ.get("ZEUS_BACKEND", "").lower() == "mock":
            return MockBackend()
        pcfg = (self.config.get("providers") or {}).get(provider)
        if pcfg is None:
            raise KeyError(f"Provider {provider!r} is not configured in models.yaml")

        def env(var_key: str, required: bool = True) -> str | None:
            var = pcfg.get(var_key)
            if var is None:
                return None
            value = os.environ.get(var, "")
            if not value and required:
                raise RuntimeError(f"Environment variable {var} is not set (copy .env.example to .env)")
            return value or None

        base_url = pcfg.get("base_url") or env("base_url_env")
        headers = dict(pcfg.get("headers") or {})
        backend = OpenAICompatibleBackend(
            base_url=base_url,
            api_key=env("api_key_env", required=not pcfg.get("api_key_optional", False)),
            provider=provider,
            auth_header=pcfg.get("auth_header", "Authorization"),
            auth_prefix=pcfg.get("auth_prefix", "Bearer "),
            extra_headers=headers,
            default_timeout=float(pcfg.get("timeout", 120)),
        )
        self._backends[provider] = backend
        return backend
