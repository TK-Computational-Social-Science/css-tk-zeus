"""The model gateway (step 2.1; 04, section 3.2): one OpenAI-compatible endpoint in front of Bifrost,
GenAI4Science, the scorer service and any provider of models.yaml.

    zeus-lab gateway --config /srv/zeus/secrets/gateway.yaml          # port 8200

What it does for every call:
- **Keys**: the provider keys live only in the gateway's secret file. Clients send a gateway token
  (`Authorization: Bearer <token>`, or Bifrost's `x-bf-vk: <token>`, so code written for Bifrost works
  unchanged). A token is revoked in one place (`zeus-lab token revoke`).
- **Routing**: `POST /v1/chat/completions` with a model name of models.yaml (`tk-mistral`), or
  `POST /<provider>/v1/chat/completions` with the provider's own model id (`vllm/...`): point
  BIFROST_BASE_URL (Zeus), LLM_LINK (Levente's workflow) or OPENAI_BASE_URL (agents) at
  `http://<gateway>/bifrost/v1` and nothing else changes.
- **Budgets**: at most N requests at a time per upstream model, across all runs and people; waiting
  requests are served by priority (pipeline > background > sandbox, from the token); sandbox tokens get a
  smaller share; a token can have a daily call cap.
- **Trace**: one span and llm_call row per call, with time to first byte, latency, tokens and status;
  run tags from `X-Zeus-Run`, `X-Zeus-Stage`, `X-Zeus-Module`. The request and the answer go to a
  compressed file under bodies_dir; the store keeps the path.
- **Streaming** passes through; time to first byte is measured on the first chunk.

The thin own proxy was chosen over LiteLLM (decision A4) because run tags, per-upstream priorities and
the trace into this store are a few hundred lines here, with no extra services.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import gzip
import hashlib
import heapq
import itertools
import json
import os
import secrets
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path

import httpx
import yaml
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from sqlalchemy import func, insert, select, update
from sqlalchemy.engine import Engine

from . import schema as s

QUEUE_PRIORITY = {"pipeline": 30, "background": 20, "sandbox": 10}
REFRESH_S = 5.0                 # how often the gateway rereads the Models page's endpoints
HOP_HEADERS = {"host", "content-length", "authorization", "x-bf-vk", "connection", "accept-encoding",
               "transfer-encoding", "keep-alive"}
RESPONSE_DROP = {"content-length", "content-encoding", "transfer-encoding", "connection"}


# ------------------------------------------------------------------------------------------------ tokens

def _sha(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _check_token_args(kind: str, queue: str | None, token: str | None) -> str:
    if kind not in {"person", "run", "sandbox", "service"}:
        raise ValueError("kind must be person, run, sandbox or service")
    queue = queue or ("sandbox" if kind == "sandbox" else "pipeline")
    if queue not in QUEUE_PRIORITY:
        raise ValueError("queue must be pipeline, background or sandbox")
    if token is not None and len(token) < 24:
        raise ValueError("a given token must have at least 24 characters")
    return queue


def create_token(engine: Engine, name: str, kind: str = "person", queue: str | None = None,
                 daily_call_cap: int | None = None, token: str | None = None) -> str:
    """Make a token; returns it once (only its hash is stored). `token` sets its value (at least 24
    characters) instead of drawing one, for a token that the deployment's environment already holds."""
    queue = _check_token_args(kind, queue, token)
    token = token or "zl-" + secrets.token_urlsafe(32)
    with engine.begin() as conn:
        conn.execute(insert(s.gateway_token).values(
            id=secrets.token_hex(8), name=name, kind=kind, token_sha256=_sha(token), queue=queue,
            daily_call_cap=daily_call_cap, active=True, created_at=dt.datetime.now(dt.timezone.utc)))
    return token


def ensure_token(engine: Engine, name: str, token: str, kind: str = "service", queue: str | None = None,
                 daily_call_cap: int | None = None) -> str:
    """Make sure the token `name` exists, is active and has this value: "created", "updated" (the value,
    kind, queue or cap changed, e.g. a new value in the deployment's environment) or "unchanged". For
    service tokens that a deployment sets from its environment at every start (deploy/portainer)."""
    queue = _check_token_args(kind, queue, token)
    want = dict(kind=kind, token_sha256=_sha(token), queue=queue, daily_call_cap=daily_call_cap, active=True)
    with engine.begin() as conn:
        row = conn.execute(select(s.gateway_token).where(s.gateway_token.c.name == name)).first()
        if row is None:
            conn.execute(insert(s.gateway_token).values(id=secrets.token_hex(8), name=name,
                                                        created_at=dt.datetime.now(dt.timezone.utc), **want))
            return "created"
        if all(row._mapping[k] == v for k, v in want.items()):
            return "unchanged"
        conn.execute(update(s.gateway_token).where(s.gateway_token.c.name == name).values(**want))
        return "updated"


def revoke_token(engine: Engine, name: str) -> bool:
    with engine.begin() as conn:
        return bool(conn.execute(update(s.gateway_token).where(s.gateway_token.c.name == name)
                                 .values(active=False)).rowcount)


def list_tokens(engine: Engine) -> list[dict]:
    with engine.connect() as conn:
        rows = conn.execute(select(s.gateway_token).order_by(s.gateway_token.c.name)).all()
    return [{k: v for k, v in r._mapping.items() if k != "token_sha256"} for r in rows]


# ------------------------------------------------------------------------------------------------ config

def read_env_file(path) -> dict:
    """KEY=value lines (the gateway's secret file); comments and blank lines skipped."""
    out = {}
    if not path or not Path(path).is_file():
        return out
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.removeprefix("export ").partition("=")
        out[key.strip()] = value.strip().strip("'\"")
    return out


@dataclass
class GatewayConfig:
    """gateway.yaml: where models.yaml and the secrets are, where bodies go, and the limits."""
    models: dict
    providers: dict
    secrets: dict
    bodies_dir: Path
    default_concurrency: int = 4
    concurrency: dict = field(default_factory=dict)     # "<provider>:<model id>" or model name -> limit
    sandbox_share: float = 0.5                           # share of a model's slots a sandbox token may hold
    timeout: float = 600.0
    base: dict = field(default_factory=dict)             # models.yaml and the file's secrets, before refresh()

    def refresh(self, engine: Engine) -> None:
        """Add the endpoints and models of the Models page (zeus_lab.endpoints) to models.yaml's."""
        from .endpoints import registry
        if not self.base:
            self.base = {"models": self.models, "providers": self.providers, "secrets": self.secrets}
        providers, models, keys = registry(engine, self.base, with_keys=True)
        self.providers, self.models, self.secrets = providers, models, {**self.base["secrets"], **keys}

    @classmethod
    def load(cls, path) -> "GatewayConfig":
        path = Path(path)
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        base = path.parent
        models_file = Path(raw.get("models_file") or "models.yaml")
        models_file = models_file if models_file.is_absolute() else base / models_file
        registry = yaml.safe_load(models_file.read_text(encoding="utf-8")) or {}
        secrets_file = raw.get("secrets_file")
        if secrets_file and not Path(secrets_file).is_absolute():
            secrets_file = base / secrets_file
        bodies = Path(raw.get("bodies_dir") or "bodies")
        return cls(models=registry.get("models") or {}, providers=registry.get("providers") or {},
                   secrets={**(dict(os.environ) if raw.get("secrets_from_env") else {}),
                            **read_env_file(secrets_file), **(raw.get("secrets") or {})},
                   bodies_dir=bodies if bodies.is_absolute() else base / bodies,
                   default_concurrency=int(raw.get("default_concurrency", 4)),
                   concurrency=dict(raw.get("concurrency") or {}),
                   sandbox_share=float(raw.get("sandbox_share", 0.5)),
                   timeout=float(raw.get("timeout", 600)))

    def provider(self, name: str) -> dict:
        p = self.providers.get(name)
        if p is None or p.get("mock"):
            raise HTTPException(404, f"unknown provider {name!r}")
        return p

    def base_url(self, name: str) -> str:
        p = self.provider(name)
        base = p.get("base_url") or self.secrets.get(p.get("base_url_env", ""), "")
        if not base:
            raise HTTPException(503, f"no base URL for provider {name!r} in the gateway's secrets")
        return base.rstrip("/")

    def upstream_headers(self, name: str) -> dict:
        p = self.provider(name)
        headers = dict(p.get("headers") or {})
        if p.get("api_key_env"):
            key = self.secrets.get(p["api_key_env"], "")
            if key:
                headers[p.get("auth_header", "Authorization")] = p.get("auth_prefix", "Bearer ") + key
            elif not p.get("api_key_optional"):
                raise HTTPException(503, f"no key for provider {name!r} in the gateway's secrets")
        return headers

    def resolve(self, provider: str | None, model: str) -> tuple[str, str, dict]:
        """(provider, upstream model id, model settings) for a models.yaml name, "<provider>:<id>", or, with
        a provider in the path, the provider's own id."""
        if provider is None:
            if model in self.models:
                m = self.models[model]
                return m["provider"], str(m["model"]), m
            if ":" in model:
                provider, model = model.split(":", 1)
            else:
                raise HTTPException(404, f"unknown model {model!r}: use a name of models.yaml or <provider>:<id>")
        self.provider(provider)
        settings = next((m for m in self.models.values()
                         if m.get("provider") == provider and str(m.get("model")) == model), None)
        return provider, model, settings or (self.providers[provider].get("model_defaults") or {})

    def limit(self, provider: str, model_id: str, settings: dict) -> int:
        name = next((k for k, m in self.models.items() if m is settings), None)
        for key in (name, f"{provider}:{model_id}"):
            if key and key in self.concurrency:
                return int(self.concurrency[key])
        return int(settings.get("max_concurrency") or self.default_concurrency)


# ---------------------------------------------------------------------------------- the priority limiter

class PriorityLimiter:
    """At most `capacity` holders; waiters are served highest priority first, then in arrival order. A
    sandbox holder counts against its own smaller cap as well."""

    def __init__(self, capacity: int, sandbox_cap: int):
        self.capacity = max(1, capacity)
        self.sandbox_cap = max(1, sandbox_cap)
        self.active = 0
        self.sandbox_active = 0
        self._waiters: list = []
        self._order = itertools.count()

    def _fits(self, sandbox: bool) -> bool:
        return self.active < self.capacity and (not sandbox or self.sandbox_active < self.sandbox_cap)

    async def acquire(self, priority: int, sandbox: bool) -> float:
        start = time.monotonic()
        if not self._waiters and self._fits(sandbox):
            self._take(sandbox)
            return 0.0
        future = asyncio.get_running_loop().create_future()
        heapq.heappush(self._waiters, (-priority, next(self._order), sandbox, future))
        try:
            await future
        except asyncio.CancelledError:
            if future.done() and not future.cancelled():
                self.release(sandbox)                       # granted while being cancelled: give it back
            else:
                self._waiters = [w for w in self._waiters if w[3] is not future]
                heapq.heapify(self._waiters)
            raise
        return time.monotonic() - start

    def _take(self, sandbox: bool) -> None:
        self.active += 1
        self.sandbox_active += int(sandbox)

    def release(self, sandbox: bool) -> None:
        self.active -= 1
        self.sandbox_active -= int(sandbox)
        skipped = []
        while self._waiters and self.active < self.capacity:
            entry = heapq.heappop(self._waiters)
            _, _, sb, future = entry
            if future.done():
                continue
            if not self._fits(sb):
                skipped.append(entry)                      # a sandbox waiter at its cap: let others pass
                continue
            self._take(sb)
            future.set_result(None)
        for entry in skipped:
            heapq.heappush(self._waiters, entry)

    def state(self) -> dict:
        return {"capacity": self.capacity, "active": self.active, "waiting": len(self._waiters),
                "sandbox_cap": self.sandbox_cap, "sandbox_active": self.sandbox_active}


# ------------------------------------------------------------------------------------------------ trace

def _gateway_run(engine: Engine, bodies_dir: Path, tag: str) -> str:
    """The trace store's run row that gateway calls with this run tag belong to (made on first use)."""
    key = "gw-" + hashlib.sha256(tag.encode("utf-8")).hexdigest()[:13]
    folder = bodies_dir / key
    with engine.begin() as conn:
        if conn.execute(select(s.run.c.id).where(s.run.c.id == key)).first() is None:
            folder.mkdir(parents=True, exist_ok=True)
            t = dt.datetime.now(dt.timezone.utc)
            conn.execute(insert(s.run).values(id=key, run_id=tag, folder=str(folder), layout="gateway",
                                              source="gateway", mode="live", status="running", started_at=t,
                                              ended_at=t, model_calls=0, imported_at=t))
    return key


def _usage_from_stream(chunks: bytes) -> dict:
    usage = {}
    for line in chunks.decode("utf-8", errors="replace").splitlines():
        if line.startswith("data:") and '"usage"' in line:
            try:
                usage = json.loads(line[5:].strip()).get("usage") or usage
            except ValueError:
                continue
    return usage


def create_gateway(engine: Engine, config: GatewayConfig, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    client = httpx.AsyncClient(transport=transport, timeout=httpx.Timeout(config.timeout, connect=15.0))

    @asynccontextmanager
    async def lifespan(_app):
        yield
        await client.aclose()

    app = FastAPI(title="Zeus Lab model gateway", docs_url="/docs", lifespan=lifespan)
    limiters: dict[tuple[str, str], PriorityLimiter] = {}
    refreshed = [float("-inf")]

    def refresh() -> None:
        """Endpoints added on the Models page count within a few seconds."""
        if time.monotonic() - refreshed[0] > REFRESH_S:
            config.refresh(engine)
            refreshed[0] = time.monotonic()

    def token_of(request: Request) -> dict:
        auth = request.headers.get("authorization", "")
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else request.headers.get("x-bf-vk", "")
        if not token:
            raise HTTPException(401, "a gateway token is required (Authorization: Bearer <token>)")
        with engine.connect() as conn:
            row = conn.execute(select(s.gateway_token).where(s.gateway_token.c.token_sha256 == _sha(token),
                                                             s.gateway_token.c.active.is_(True))).first()
        if row is None:
            raise HTTPException(401, "unknown or revoked gateway token")
        return dict(row._mapping)

    def check_cap(tok: dict) -> None:
        if not tok["daily_call_cap"]:
            return
        today = dt.datetime.now(dt.timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        with engine.connect() as conn:
            used = conn.execute(select(func.count()).select_from(s.llm_call)
                                .join(s.span, s.span.c.id == s.llm_call.c.span_id)
                                .where(s.llm_call.c.token_id == tok["id"], s.span.c.started_at >= today)).scalar_one()
        if used >= tok["daily_call_cap"]:
            raise HTTPException(429, f"daily call cap of token {tok['name']!r} reached ({used})")

    def limiter(provider: str, model_id: str, settings: dict) -> PriorityLimiter:
        key = (provider, model_id)
        if key not in limiters:
            cap = config.limit(provider, model_id, settings)
            limiters[key] = PriorityLimiter(cap, max(1, int(cap * config.sandbox_share)))
        return limiters[key]

    def record(tok: dict, request: Request, provider: str, model: str, model_id: str, started: dt.datetime,
               ended: dt.datetime, ttfb: float | None, waited: float, status: str, body: dict,
               answer, usage: dict, error: str | None) -> str:
        tag = request.headers.get("x-zeus-run") or f"token:{tok['name']}:{started.date().isoformat()}"
        run_key = _gateway_run(engine, config.bodies_dir, tag)
        span_id = f"{run_key}:gw:{secrets.token_hex(6)}"
        rel = f"{started.date().isoformat()}/{span_id.rsplit(':', 1)[1]}.json.gz"
        path = config.bodies_dir / run_key / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as f:
            json.dump({"messages": body.get("messages"), "request": body, "output": answer,
                       "provider": provider, "model": model, "model_id": model_id, "error": error,
                       "stage": request.headers.get("x-zeus-stage"), "time": ended.isoformat()}, f)
        details = (usage.get("completion_tokens_details") or {}) if isinstance(usage, dict) else {}
        attrs = {k: v for k, v in {"stage": request.headers.get("x-zeus-stage"),
                                   "module": request.headers.get("x-zeus-module"), "token": tok["name"],
                                   "queue_wait_ms": round(waited * 1000, 1), "error": error}.items() if v}
        with engine.begin() as conn:
            conn.execute(insert(s.span).values(id=span_id, run_id=run_key, kind="llm",
                                               name=request.headers.get("x-zeus-stage") or model,
                                               started_at=started, ended_at=ended, status=status,
                                               attrs_json=attrs))
            conn.execute(insert(s.llm_call).values(
                span_id=span_id, upstream=provider, model=model, model_id=model_id, token_id=tok["id"],
                ttfb_ms=round(ttfb * 1000, 1) if ttfb is not None else None,
                latency_ms=round((ended - started).total_seconds() * 1000, 1),
                prompt_tokens=usage.get("prompt_tokens"), completion_tokens=usage.get("completion_tokens"),
                reasoning_tokens=details.get("reasoning_tokens"), retries=0, cache_hit=False,
                request_path=rel, response_path=rel, call_id=span_id.rsplit(":", 1)[1]))
            conn.execute(update(s.run).where(s.run.c.id == run_key)
                         .values(ended_at=ended, model_calls=s.run.c.model_calls + 1))
            conn.execute(update(s.gateway_token).where(s.gateway_token.c.id == tok["id"]).values(last_used_at=ended))
        return span_id

    async def forward(request: Request, provider_in_path: str | None):
        tok = token_of(request)
        check_cap(tok)
        try:
            body = await request.json()
        except ValueError:
            raise HTTPException(400, "the body must be JSON")
        if not isinstance(body, dict) or not body.get("model"):
            raise HTTPException(400, "the body needs a model")
        model = str(body["model"])
        refresh()
        provider, model_id, settings = config.resolve(provider_in_path, model)
        upstream = dict(body, model=model_id)
        for key, value in (settings.get("extra_body") or {}).items():
            upstream.setdefault(key, value)
        stream = bool(upstream.get("stream"))
        if stream:
            upstream.setdefault("stream_options", {"include_usage": True})
        headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP_HEADERS
                   and not k.lower().startswith("x-zeus-")}
        headers.update(config.upstream_headers(provider))
        url = config.base_url(provider) + "/chat/completions"
        lim = limiter(provider, model_id, settings)
        sandbox = tok["kind"] == "sandbox" or tok["queue"] == "sandbox"
        waited = await lim.acquire(QUEUE_PRIORITY[tok["queue"]], sandbox)
        started = dt.datetime.now(dt.timezone.utc)
        t0 = time.monotonic()
        try:
            req = client.build_request("POST", url, json=upstream, headers=headers)
            resp = await client.send(req, stream=True)
        except httpx.HTTPError as exc:
            lim.release(sandbox)
            ended = dt.datetime.now(dt.timezone.utc)
            record(tok, request, provider, model, model_id, started, ended, None, waited, "error", body, None, {},
                   f"{type(exc).__name__}: {exc}"[:500])
            raise HTTPException(502, f"upstream {provider} unreachable: {type(exc).__name__}")
        out_headers = {k: v for k, v in resp.headers.items() if k.lower() not in RESPONSE_DROP}

        if not stream:
            try:
                data = await resp.aread()
                ttfb = time.monotonic() - t0
            finally:
                await resp.aclose()
                lim.release(sandbox)
            ended = dt.datetime.now(dt.timezone.utc)
            try:
                parsed = json.loads(data)
            except ValueError:
                parsed = None
            usage = (parsed or {}).get("usage") or {} if isinstance(parsed, dict) else {}
            answer = None
            if isinstance(parsed, dict) and parsed.get("choices"):
                answer = (parsed["choices"][0].get("message") or {}).get("content")
            ok = resp.status_code < 400
            record(tok, request, provider, model, model_id, started, ended, ttfb, waited, "ok" if ok else "error",
                   body, answer if ok else data.decode("utf-8", errors="replace")[:2000], usage,
                   None if ok else f"HTTP {resp.status_code}")
            return Response(content=data, status_code=resp.status_code, headers=out_headers)

        async def relay():
            first = None
            collected = bytearray()
            try:
                async for chunk in resp.aiter_bytes():
                    if first is None:
                        first = time.monotonic() - t0
                    collected.extend(chunk)
                    yield chunk
            finally:
                await resp.aclose()
                lim.release(sandbox)
                ended = dt.datetime.now(dt.timezone.utc)
                text = []
                for line in collected.decode("utf-8", errors="replace").splitlines():
                    if line.startswith("data:") and line[5:].strip() not in {"", "[DONE]"}:
                        try:
                            delta = json.loads(line[5:].strip())["choices"][0].get("delta") or {}
                            text.append(delta.get("content") or "")
                        except (ValueError, KeyError, IndexError, TypeError):
                            continue
                ok = resp.status_code < 400
                record(tok, request, provider, model, model_id, started, ended, first, waited,
                       "ok" if ok else "error", body, "".join(text) if ok else bytes(collected[:2000]).decode(
                           "utf-8", errors="replace"), _usage_from_stream(bytes(collected)),
                       None if ok else f"HTTP {resp.status_code}")

        return StreamingResponse(relay(), status_code=resp.status_code, headers=out_headers,
                                 media_type=resp.headers.get("content-type", "text/event-stream"))

    @app.post("/v1/chat/completions")
    async def chat(request: Request):
        return await forward(request, None)

    @app.post("/{provider}/v1/chat/completions")
    async def chat_provider(provider: str, request: Request):
        return await forward(request, provider)

    @app.get("/v1/models")
    def models(request: Request):
        token_of(request)
        refresh()
        return {"object": "list", "data": [{"id": name, "object": "model", "owned_by": m.get("provider")}
                                           for name, m in config.models.items()
                                           if not (config.providers.get(m.get("provider")) or {}).get("mock")]}

    @app.get("/{provider}/v1/models")
    async def provider_models(provider: str, request: Request):
        token_of(request)
        refresh()
        resp = await client.get(config.base_url(provider) + "/models", headers=config.upstream_headers(provider))
        return Response(content=resp.content, status_code=resp.status_code,
                        media_type=resp.headers.get("content-type", "application/json"))

    @app.get("/health")
    def health():
        return {"status": "ok", "limits": {f"{p}:{m}": lim.state() for (p, m), lim in limiters.items()}}

    @app.exception_handler(HTTPException)
    async def error(_request: Request, exc: HTTPException):
        return JSONResponse({"error": {"message": exc.detail, "type": "gateway"}}, status_code=exc.status_code)

    return app


def config_from_env() -> GatewayConfig:
    return GatewayConfig.load(os.environ["ZEUS_GATEWAY_CONFIG"])
