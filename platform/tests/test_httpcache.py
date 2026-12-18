"""Step 2.2: the scholarly HTTP cache, in front of a stand-in API (no network)."""
from __future__ import annotations

import time

import httpx
import yaml
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from zeus_lab.httpcache import CacheConfig, RateGate, create_cache


def api(seen: list) -> FastAPI:
    app = FastAPI()

    @app.api_route("/graph/v1/{path:path}", methods=["GET", "POST"])
    async def s2(path: str, request: Request):
        seen.append({"path": path, "query": dict(request.query_params), "headers": dict(request.headers),
                     "body": (await request.body()).decode()})
        if request.query_params.get("query") == "busy":
            return JSONResponse({"message": "too many"}, status_code=429, headers={"retry-after": "3"})
        return {"data": [{"paperId": "p1"}], "n": len(seen)}

    @app.get("/works")
    async def works(request: Request):
        seen.append({"path": "works", "query": dict(request.query_params)})
        return {"results": []}
    return app


def make(tmp_path, seen, rate=None):
    (tmp_path / "cache.env").write_text("S2_API_KEY=s2-secret\nOPENALEX_API_KEY=oa-secret\nCROSSREF_MAILTO=team@example.org\n")
    hosts = {"s2": {"base": "http://s2.test"}, "openalex": {"base": "http://oa.test"}}
    if rate:
        hosts["s2"]["rate"] = rate
    (tmp_path / "httpcache.yaml").write_text(yaml.safe_dump({"secrets_file": "cache.env", "store": "store.sqlite",
                                                             "hosts": hosts}))
    config = CacheConfig.load(tmp_path / "httpcache.yaml")
    return TestClient(create_cache(config, transport=httpx.ASGITransport(app=api(seen))))


def test_the_same_request_is_answered_from_the_store_and_the_key_is_added_by_the_cache(tmp_path):
    seen: list = []
    client = make(tmp_path, seen)
    first = client.get("/s2/graph/v1/paper/search", params={"query": "polarization", "limit": 10})
    again = client.get("/s2/graph/v1/paper/search", params={"limit": 10, "query": "polarization"})
    assert first.status_code == again.status_code == 200
    assert first.headers["x-zeus-cache"] == "miss" and again.headers["x-zeus-cache"] == "hit"
    assert first.json() == again.json() and len(seen) == 1
    assert seen[0]["headers"]["x-api-key"] == "s2-secret"
    assert client.get("/health").json()["hits"] == 1


def test_a_key_sent_by_a_module_does_not_split_the_cache_or_reach_the_store(tmp_path):
    seen: list = []
    client = make(tmp_path, seen)
    client.get("/openalex/works", params={"filter": "x", "api_key": "module-key"})
    client.get("/openalex/works", params={"filter": "x"})
    assert len(seen) == 1 and seen[0]["query"]["api_key"] == "oa-secret"
    assert b"module-key" not in (tmp_path / "store.sqlite").read_bytes()


def test_errors_are_passed_on_and_not_kept(tmp_path):
    seen: list = []
    client = make(tmp_path, seen)
    busy = client.get("/s2/graph/v1/paper/search", params={"query": "busy"})
    assert busy.status_code == 429 and busy.headers["retry-after"] == "3"
    client.get("/s2/graph/v1/paper/search", params={"query": "busy"})
    assert len(seen) == 2
    assert client.get("/nowhere/x").status_code == 404


def test_a_post_is_cached_by_its_body(tmp_path):
    seen: list = []
    client = make(tmp_path, seen)
    for ids in (["a", "b"], ["a", "b"], ["c"]):
        client.post("/s2/graph/v1/paper/batch", json={"ids": ids})
    assert len(seen) == 2


def test_no_cache_forces_a_fresh_answer(tmp_path):
    seen: list = []
    client = make(tmp_path, seen)
    client.get("/s2/graph/v1/paper/p1")
    client.get("/s2/graph/v1/paper/p1", headers={"cache-control": "no-cache"})
    assert len(seen) == 2


def test_the_rate_gate_spaces_requests_for_all_callers():
    import asyncio

    async def scenario():
        gate = RateGate(20.0)                     # 50 ms apart
        start = time.monotonic()
        await asyncio.gather(*(gate.wait() for _ in range(5)))
        return time.monotonic() - start
    assert asyncio.run(scenario()) >= 0.19


def test_keys_can_come_from_the_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("S2_API_KEY", "s2-from-env")
    (tmp_path / "httpcache.yaml").write_text("secrets_from_env: true\nstore: answers.sqlite\n")
    assert CacheConfig.load(tmp_path / "httpcache.yaml").secrets["S2_API_KEY"] == "s2-from-env"
    (tmp_path / "httpcache.yaml").write_text("store: answers.sqlite\n")
    assert "S2_API_KEY" not in CacheConfig.load(tmp_path / "httpcache.yaml").secrets
