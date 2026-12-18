"""Endpoints and models added on the Models page, next to models.yaml.

A user adds an OpenAI-compatible endpoint (a base URL ending in /v1, how the key is sent, the key) and
model names on it. The key is encrypted with the deployment's ZEUS_LAB_SECRET_KEY (Fernet) before it is
stored, and no page or API answer shows it again (only its last four characters). The gateway decrypts it
when it forwards a call; a run uses the endpoint as "<endpoint>:<model id>" or by a model name added here,
always through the gateway, so the run itself never holds the key.

    zeus-lab secret-key            # prints a new ZEUS_LAB_SECRET_KEY, once per deployment
"""
from __future__ import annotations

import datetime as dt
import os
import re

from sqlalchemy import delete, insert, select
from sqlalchemy.engine import Engine

from . import schema as s

NAME = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")
AUTH_STYLES = {                              # how the key is sent: (header, prefix)
    "bearer": ("Authorization", "Bearer "),  # OpenAI, Anthropic, Gemini, GenAI4Science, most others
    "x-bf-vk": ("x-bf-vk", ""),              # Bifrost virtual keys
    "x-api-key": ("x-api-key", ""),
    "none": ("none", ""),
}
SETTINGS = ("temperature", "max_tokens", "max_concurrency", "timeout")


class EndpointError(ValueError):
    """A wrong value on the Models page; the message is shown to the user."""


def _fernet(key: str | None = None):
    key = key or os.environ.get("ZEUS_LAB_SECRET_KEY", "")
    if not key:
        return None
    from cryptography.fernet import Fernet
    try:
        return Fernet(key.encode())
    except ValueError as exc:
        raise EndpointError("ZEUS_LAB_SECRET_KEY is not a valid key (make one with zeus-lab secret-key)") from exc


def new_secret_key() -> str:
    from cryptography.fernet import Fernet
    return Fernet.generate_key().decode()


def can_store_keys() -> bool:
    try:
        return _fernet() is not None
    except EndpointError:
        return False


def _now():
    return dt.datetime.now(dt.timezone.utc)


def add_endpoint(engine: Engine, name: str, base_url: str, auth: str = "bearer", key: str | None = None,
                 note: str | None = None, created_by: str | None = None, reserved: set | None = None) -> None:
    """Add or replace an endpoint. `reserved`: names that models.yaml already uses."""
    name = (name or "").strip().lower()
    base_url = (base_url or "").strip().rstrip("/")
    if not NAME.fullmatch(name):
        raise EndpointError("the name may have lower-case letters, digits, - and _ (e.g. elte-llama)")
    if reserved and name in reserved:
        raise EndpointError(f"{name} is a provider of models.yaml already; choose another name")
    if not re.match(r"https?://[^\s/]+", base_url):
        raise EndpointError("the address must start with http:// or https:// (e.g. https://api.example.org/v1)")
    if auth not in AUTH_STYLES:
        raise EndpointError(f"the key is sent as one of {', '.join(AUTH_STYLES)}")
    key = (key or "").strip()
    encrypted = hint = None
    if key and auth != "none":
        fernet = _fernet()
        if fernet is None:
            raise EndpointError("keys cannot be stored: the deployment has no ZEUS_LAB_SECRET_KEY")
        encrypted, hint = fernet.encrypt(key.encode()).decode(), key[-4:]
    header, prefix = AUTH_STYLES[auth]
    with engine.begin() as conn:
        conn.execute(delete(s.endpoint).where(s.endpoint.c.name == name))
        conn.execute(insert(s.endpoint).values(name=name, base_url=base_url, auth_header=header,
                                               auth_prefix=prefix, key_encrypted=encrypted, key_hint=hint,
                                               note=(note or "").strip() or None, created_by=created_by,
                                               created_at=_now()))


def remove_endpoint(engine: Engine, name: str) -> bool:
    with engine.begin() as conn:
        conn.execute(delete(s.custom_model).where(s.custom_model.c.provider == name))
        return bool(conn.execute(delete(s.endpoint).where(s.endpoint.c.name == name)).rowcount)


def list_endpoints(engine: Engine) -> list[dict]:
    """Endpoints without their keys: has_key and key_hint only."""
    with engine.connect() as conn:
        rows = conn.execute(select(s.endpoint).order_by(s.endpoint.c.name)).all()
    out = []
    for r in rows:
        d = dict(r._mapping)
        d["has_key"] = d.pop("key_encrypted") is not None
        out.append(d)
    return out


def add_model(engine: Engine, name: str, provider: str, model: str, settings: dict | None = None,
              providers: set | None = None, reserved: set | None = None, created_by: str | None = None) -> None:
    """Add or replace a model name. `providers`: the names it may use (models.yaml's and the endpoints');
    `reserved`: the model names of models.yaml."""
    name, provider, model = (name or "").strip().lower(), (provider or "").strip(), (model or "").strip()
    if not NAME.fullmatch(name):
        raise EndpointError("the model name may have lower-case letters, digits, - and _ (e.g. elte-llama-70b)")
    if reserved and name in reserved:
        raise EndpointError(f"{name} is a model of models.yaml already; choose another name")
    if providers is not None and provider not in providers:
        raise EndpointError(f"unknown endpoint {provider!r}")
    if not model:
        raise EndpointError("the model id is missing (as the endpoint's /v1/models lists it)")
    clean = {}
    for k, v in (settings or {}).items():
        if k not in SETTINGS or v in (None, ""):
            continue
        try:
            clean[k] = float(v) if k == "temperature" else int(v)
        except (TypeError, ValueError) as exc:
            raise EndpointError(f"{k} must be a number") from exc
    with engine.begin() as conn:
        conn.execute(delete(s.custom_model).where(s.custom_model.c.name == name))
        conn.execute(insert(s.custom_model).values(name=name, provider=provider, model=model, settings_json=clean,
                                                   created_by=created_by, created_at=_now()))


def remove_model(engine: Engine, name: str) -> bool:
    with engine.begin() as conn:
        return bool(conn.execute(delete(s.custom_model).where(s.custom_model.c.name == name)).rowcount)


def list_models(engine: Engine) -> list[dict]:
    with engine.connect() as conn:
        rows = conn.execute(select(s.custom_model).order_by(s.custom_model.c.name)).all()
    return [dict(r._mapping) for r in rows]


def registry(engine: Engine, models_yaml: dict, with_keys: bool = False) -> tuple[dict, dict, dict]:
    """(providers, models, secrets): models.yaml merged with the endpoints and models of the store, in
    models.yaml's shape. An endpoint becomes a provider whose key is the secret ENDPOINT_<NAME>_KEY;
    with_keys=True decrypts those keys (the gateway only)."""
    providers = dict(models_yaml.get("providers") or {})
    models = dict(models_yaml.get("models") or {})
    secrets = {}
    fernet = _fernet() if with_keys else None
    for e in list_endpoints_raw(engine):
        if e["name"] in providers:
            continue
        env = f"ENDPOINT_{e['name'].upper().replace('-', '_')}_KEY"
        p = {"base_url": e["base_url"], "endpoint": True}
        if e["auth_header"] != "none":
            p.update(api_key_env=env, auth_header=e["auth_header"], auth_prefix=e["auth_prefix"],
                     api_key_optional=e["key_encrypted"] is None)
        providers[e["name"]] = p
        if with_keys and e["key_encrypted"] and fernet is not None:
            secrets[env] = fernet.decrypt(e["key_encrypted"].encode()).decode()
    for m in list_models(engine):
        if m["name"] not in models and m["provider"] in providers:
            models[m["name"]] = {"provider": m["provider"], "model": m["model"], **(m["settings_json"] or {})}
    return providers, models, secrets


def list_endpoints_raw(engine: Engine) -> list[dict]:
    with engine.connect() as conn:
        return [dict(r._mapping) for r in conn.execute(select(s.endpoint)).all()]
