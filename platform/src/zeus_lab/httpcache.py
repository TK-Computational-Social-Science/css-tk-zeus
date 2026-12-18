"""The scholarly HTTP cache (step 2.2; 04, section 3.3): one caching proxy for Semantic Scholar, OpenAlex,
Crossref, CORE and Europe PMC.

    zeus-lab cache --config /srv/zeus/secrets/httpcache.yaml            # port 15100

A module asks `http://<cache>/<host>/<path>?<query>` instead of `https://<api>/<path>?<query>`:
`http://faramir:15100/s2/graph/v1/paper/search?query=...`. The cache:
- answers a request it has seen within the time to live from its store (search results: days; records:
  weeks), the same answer for everyone;
- otherwise forwards it, adding the API key from its secret file (modules need none), and keeps a 200
  answer;
- keeps to one rate per host for all modules together (S2 with a key: about 1 request a second);
- passes 429 and 5xx answers on and keeps none of them.

The store is one SQLite file (it can be rebuilt: deleting it only costs requests). Keys never enter the
cache key or the store.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import sqlite3
import threading
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlencode

import httpx
import yaml
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from .gateway import read_env_file

DAY = 86400
# Defaults for the hosts the team's modules use; httpcache.yaml can change or add any of them.
HOSTS = {
    "s2": {"base": "https://api.semanticscholar.org", "key_env": "S2_API_KEY", "key_header": "x-api-key",
           "rate": 1.0, "ttl_days": 30, "search_ttl_days": 3},
    "openalex": {"base": "https://api.openalex.org", "key_env": "OPENALEX_API_KEY", "key_param": "api_key",
                 "rate": 10.0, "ttl_days": 30, "search_ttl_days": 3},
    "crossref": {"base": "https://api.crossref.org", "mailto_env": "CROSSREF_MAILTO", "rate": 5.0,
                 "ttl_days": 30, "search_ttl_days": 3},
    "core": {"base": "https://api.core.ac.uk", "key_env": "CORE_API_KEY", "key_header": "Authorization",
             "key_prefix": "Bearer ", "rate": 1.0, "ttl_days": 30, "search_ttl_days": 3},
    "europepmc": {"base": "https://www.ebi.ac.uk/europepmc", "rate": 5.0, "ttl_days": 30, "search_ttl_days": 3},
}
SEARCH = re.compile(r"search|query|autocomplete", re.I)
PASS_HEADERS = {"accept", "content-type", "user-agent"}


@dataclass
class CacheConfig:
    hosts: dict
    secrets: dict
    store: Path
    timeout: float = 120.0
    extra: dict = field(default_factory=dict)

    @classmethod
    def load(cls, path) -> "CacheConfig":
        path = Path(path)
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        base = path.parent
        hosts = {name: dict(spec) for name, spec in HOSTS.items()}
        for name, spec in (raw.get("hosts") or {}).items():
            hosts[name] = {**hosts.get(name, {}), **(spec or {})}
        secrets_file = raw.get("secrets_file")
        if secrets_file and not Path(secrets_file).is_absolute():
            secrets_file = base / secrets_file
        store = Path(raw.get("store") or "httpcache.sqlite")
        return cls(hosts=hosts, secrets={**(dict(os.environ) if raw.get("secrets_from_env") else {}),
                                                **read_env_file(secrets_file)}, timeout=float(raw.get("timeout", 120)),
                   store=store if store.is_absolute() else base / store)


class Store:
    """The cached answers: key -> status, content type, body, time stored."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.lock = threading.Lock()
        with self.lock:
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("CREATE TABLE IF NOT EXISTS answer (key TEXT PRIMARY KEY, host TEXT, url TEXT, "
                            "status INTEGER, content_type TEXT, body BLOB, stored_at REAL)")
            self.db.commit()

    def get(self, key: str, max_age: float):
        with self.lock:
            row = self.db.execute("SELECT status, content_type, body, stored_at FROM answer WHERE key = ?",
                                  (key,)).fetchone()
        if row and time.time() - row[3] <= max_age:
            return row
        return None

    def put(self, key: str, host: str, url: str, status: int, content_type: str, body: bytes) -> None:
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO answer VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (key, host, url, status, content_type, body, time.time()))
            self.db.commit()

    def stats(self) -> dict:
        with self.lock:
            rows = self.db.execute("SELECT host, COUNT(*), SUM(LENGTH(body)) FROM answer GROUP BY host").fetchall()
        return {h: {"answers": n, "bytes": b or 0} for h, n, b in rows}


class RateGate:
    """At most `rate` requests a second to one host, for every caller together."""

    def __init__(self, rate: float):
        self.interval = 1.0 / rate if rate and rate > 0 else 0.0
        self.next = 0.0
        self.lock = asyncio.Lock()

    async def wait(self) -> None:
        if not self.interval:
            return
        async with self.lock:
            now = time.monotonic()
            delay = self.next - now
            self.next = max(now, self.next) + self.interval
        if delay > 0:
            await asyncio.sleep(delay)


def cache_key(method: str, host: str, path: str, query: list[tuple[str, str]], body: bytes) -> str:
    q = urlencode(sorted(query))
    return hashlib.sha256(f"{method} {host}/{path}?{q}\n".encode("utf-8") + body).hexdigest()


def create_cache(config: CacheConfig, transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    store = Store(config.store)
    gates = {name: RateGate(float(spec.get("rate") or 0)) for name, spec in config.hosts.items()}
    client = httpx.AsyncClient(transport=transport, timeout=config.timeout, follow_redirects=True)
    counters = {"hits": 0, "misses": 0, "errors": 0}

    @asynccontextmanager
    async def lifespan(_app):
        yield
        await client.aclose()

    app = FastAPI(title="Zeus Lab scholarly HTTP cache", lifespan=lifespan)

    @app.get("/health")
    def health():
        return {"status": "ok", **counters, "store": store.stats(), "hosts": sorted(config.hosts)}

    @app.api_route("/{host}/{path:path}", methods=["GET", "POST"])
    async def proxy(host: str, path: str, request: Request):
        spec = config.hosts.get(host)
        if spec is None:
            raise HTTPException(404, f"unknown host {host!r}; known: {', '.join(sorted(config.hosts))}")
        drop = {spec.get("key_param"), "api_key", "mailto"} - {None}
        query = [(k, v) for k, v in request.query_params.multi_items() if k not in drop]
        body = await request.body() if request.method == "POST" else b""
        key = cache_key(request.method, host, path, query, body)
        ttl = float(spec.get("search_ttl_days" if SEARCH.search(path) else "ttl_days", 30)) * DAY
        if request.headers.get("cache-control", "").lower() != "no-cache":
            hit = store.get(key, ttl)
            if hit:
                counters["hits"] += 1
                return Response(content=hit[2], status_code=hit[0], media_type=hit[1],
                                headers={"x-zeus-cache": "hit"})
        counters["misses"] += 1
        headers = {k: v for k, v in request.headers.items() if k.lower() in PASS_HEADERS}
        params = list(query)
        secret = config.secrets.get(spec.get("key_env", ""), "")
        if secret and spec.get("key_header"):
            headers[spec["key_header"]] = spec.get("key_prefix", "") + secret
        if secret and spec.get("key_param"):
            params.append((spec["key_param"], secret))
        mailto = config.secrets.get(spec.get("mailto_env", ""), "")
        if mailto:
            params.append(("mailto", mailto))
        await gates[host].wait()
        url = f"{spec['base'].rstrip('/')}/{path}"
        try:
            resp = await client.request(request.method, url, params=params, headers=headers,
                                        content=body or None)
        except httpx.HTTPError as exc:
            counters["errors"] += 1
            raise HTTPException(502, f"{host} unreachable: {type(exc).__name__}")
        media = resp.headers.get("content-type", "application/json")
        if resp.status_code == 200:
            store.put(key, host, f"{path}?{urlencode(sorted(query))}", 200, media, resp.content)
        out = {"x-zeus-cache": "miss"}
        if "retry-after" in resp.headers:
            out["retry-after"] = resp.headers["retry-after"]
        return Response(content=resp.content, status_code=resp.status_code, media_type=media, headers=out)

    @app.exception_handler(HTTPException)
    async def error(_request: Request, exc: HTTPException):
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

    return app


def describe(config: CacheConfig) -> str:
    return json.dumps({h: spec["base"] for h, spec in config.hosts.items()}, indent=2)
