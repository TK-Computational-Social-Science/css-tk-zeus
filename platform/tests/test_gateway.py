"""Step 2.1: the model gateway, in front of a stand-in upstream (no network)."""
from __future__ import annotations

import asyncio
import json

import httpx
import pytest
import yaml
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.testclient import TestClient
from sqlalchemy import select

from zeus_lab import api, cli
from zeus_lab import schema as s
from zeus_lab.gateway import GatewayConfig, PriorityLimiter, create_gateway, create_token, revoke_token

MODELS = {
    "providers": {
        "bifrost": {"base_url_env": "BIFROST_BASE_URL", "api_key_env": "BIFROST_VIRTUAL_KEY",
                    "auth_header": "x-bf-vk", "auth_prefix": "", "model_defaults": {"max_concurrency": 2}},
        "mock": {"mock": True},
    },
    "models": {
        "tk-fast": {"provider": "bifrost", "model": "vllm/fast-model", "max_concurrency": 3,
                    "extra_body": {"chat_template_kwargs": {"enable_thinking": False}}},
        "mock-a": {"provider": "mock", "model": "mock-a"},
    },
}


def upstream_app(seen: list) -> FastAPI:
    app = FastAPI()

    @app.post("/v1/chat/completions")
    async def chat(request: Request):
        body = await request.json()
        seen.append({"headers": dict(request.headers), "body": body})
        if body.get("messages", [{}])[0].get("content") == "fail":
            return JSONResponse({"error": "boom"}, status_code=500)
        if body.get("stream"):
            async def events():
                for word in ("Hello", " world"):
                    yield f'data: {json.dumps({"choices": [{"delta": {"content": word}}]})}\n\n'
                yield f'data: {json.dumps({"choices": [], "usage": {"prompt_tokens": 7, "completion_tokens": 2}})}\n\n'
                yield "data: [DONE]\n\n"
            return StreamingResponse(events(), media_type="text/event-stream")
        return {"choices": [{"message": {"role": "assistant", "content": "an answer"}}],
                "usage": {"prompt_tokens": 11, "completion_tokens": 3,
                          "completion_tokens_details": {"reasoning_tokens": 1}}}

    @app.get("/v1/models")
    def models():
        return {"data": [{"id": "vllm/fast-model"}]}
    return app


@pytest.fixture
def gw(tmp_path, engine):
    (tmp_path / "models.yaml").write_text(yaml.safe_dump(MODELS))
    (tmp_path / "gateway.env").write_text("BIFROST_BASE_URL=http://bifrost.test/v1\nBIFROST_VIRTUAL_KEY=sk-bf-upstream\n")
    (tmp_path / "gateway.yaml").write_text(yaml.safe_dump({
        "models_file": "models.yaml", "secrets_file": "gateway.env", "bodies_dir": "bodies"}))
    config = GatewayConfig.load(tmp_path / "gateway.yaml")
    seen: list = []
    app = create_gateway(engine, config, transport=httpx.ASGITransport(app=upstream_app(seen)))
    token = create_token(engine, "balint", kind="person")
    return TestClient(app), token, seen, engine


def chat(client, token, model="tk-fast", content="hi", path="/v1/chat/completions", **extra):
    headers = {"Authorization": f"Bearer {token}", **extra.pop("headers", {})}
    return client.post(path, headers=headers, json={"model": model, "messages": [{"role": "user", "content": content}], **extra})


def test_a_call_needs_a_valid_token(gw):
    client, token, _, engine = gw
    assert chat(client, "nope").status_code == 401
    assert client.post("/v1/chat/completions", json={"model": "tk-fast"}).status_code == 401
    revoke_token(engine, "balint")
    assert chat(client, token).status_code == 401


def test_a_models_yaml_name_goes_upstream_with_the_upstream_key_and_is_traced(gw):
    client, token, seen, engine = gw
    r = chat(client, token, headers={"X-Zeus-Run": "unified-live-1", "X-Zeus-Stage": "evidence_review"})
    assert r.status_code == 200 and r.json()["choices"][0]["message"]["content"] == "an answer"
    sent = seen[-1]
    assert sent["body"]["model"] == "vllm/fast-model"
    assert sent["body"]["chat_template_kwargs"] == {"enable_thinking": False}       # the model's extra_body
    assert sent["headers"]["x-bf-vk"] == "sk-bf-upstream"                            # the gateway's key
    assert "authorization" not in sent["headers"] and "x-zeus-run" not in sent["headers"]
    with engine.connect() as conn:
        call = dict(conn.execute(select(s.llm_call, s.span.c.run_id, s.span.c.name, s.span.c.status)
                                 .join(s.span, s.span.c.id == s.llm_call.c.span_id)).one()._mapping)
        run = dict(conn.execute(select(s.run).where(s.run.c.id == call["run_id"])).one()._mapping)
    assert run["run_id"] == "unified-live-1" and run["layout"] == "gateway" and run["model_calls"] == 1
    assert call["name"] == "evidence_review" and call["status"] == "ok"
    assert (call["prompt_tokens"], call["completion_tokens"], call["reasoning_tokens"]) == (11, 3, 1)
    assert call["ttfb_ms"] is not None and call["latency_ms"] >= 0
    detail = api.call_detail(engine, call["span_id"])                # the body file, through the API
    assert detail["request"]["messages"][0]["content"] == "hi" and detail["request"]["output"] == "an answer"


def test_the_provider_path_takes_the_providers_own_id_and_a_bifrost_style_token(gw):
    client, token, seen, _ = gw
    r = client.post("/bifrost/v1/chat/completions", headers={"x-bf-vk": token},
                    json={"model": "vllm/other-model", "messages": [{"role": "user", "content": "hi"}]})
    assert r.status_code == 200 and seen[-1]["body"]["model"] == "vllm/other-model"
    assert seen[-1]["headers"]["x-bf-vk"] == "sk-bf-upstream"
    assert client.get("/bifrost/v1/models", headers={"x-bf-vk": token}).json()["data"][0]["id"] == "vllm/fast-model"
    assert chat(client, token, path="/mock/v1/chat/completions").status_code == 404


def test_streaming_passes_through_and_is_traced(gw):
    client, token, _, engine = gw
    with client.stream("POST", "/v1/chat/completions", headers={"Authorization": f"Bearer {token}"},
                       json={"model": "tk-fast", "stream": True, "messages": [{"role": "user", "content": "hi"}]}) as r:
        text = "".join(r.iter_text())
    assert "Hello" in text and "[DONE]" in text
    with engine.connect() as conn:
        call = conn.execute(select(s.llm_call)).one()._mapping
    assert (call["prompt_tokens"], call["completion_tokens"]) == (7, 2) and call["ttfb_ms"] is not None


def test_an_upstream_error_is_passed_on_and_recorded(gw):
    client, token, _, engine = gw
    assert chat(client, token, content="fail").status_code == 500
    with engine.connect() as conn:
        span = conn.execute(select(s.span)).one()._mapping
    assert span["status"] == "error" and span["attrs_json"]["error"] == "HTTP 500"


def test_a_daily_cap_stops_a_token(gw):
    client, _, _, engine = gw
    capped = create_token(engine, "gena-sandbox", kind="sandbox", daily_call_cap=2)
    assert [chat(client, capped).status_code for _ in range(3)] == [200, 200, 429]


def test_the_model_list_leaves_out_mock_models(gw):
    client, token, _, _ = gw
    names = [m["id"] for m in client.get("/v1/models", headers={"Authorization": f"Bearer {token}"}).json()["data"]]
    assert names == ["tk-fast"]


def test_waiting_requests_are_served_by_priority_and_the_sandbox_keeps_to_its_share():
    async def scenario():
        lim = PriorityLimiter(capacity=2, sandbox_cap=1)
        order = []
        await lim.acquire(30, False)
        await lim.acquire(30, False)                     # full
        async def wait(name, priority, sandbox):
            await lim.acquire(priority, sandbox)
            order.append(name)
        tasks = [asyncio.create_task(wait("sandbox-1", 10, True)),
                 asyncio.create_task(wait("sandbox-2", 10, True)),
                 asyncio.create_task(wait("background", 20, False)),
                 asyncio.create_task(wait("pipeline", 30, False))]
        await asyncio.sleep(0)
        lim.release(False)                               # one slot: the pipeline request
        await asyncio.sleep(0)
        lim.release(False)                               # next: background
        await asyncio.sleep(0)
        assert order == ["pipeline", "background"]
        lim.release(False)                               # a slot: one sandbox request, the other is at its cap
        await asyncio.sleep(0)
        assert order == ["pipeline", "background", "sandbox-1"] and lim.sandbox_active == 1
        lim.release(True)
        await asyncio.sleep(0)
        assert order[-1] == "sandbox-2"
        await asyncio.gather(*tasks)
    asyncio.run(scenario())


def test_tokens_from_the_command_line(tmp_path, capsys):
    db = f"sqlite:///{tmp_path / 'tok.db'}"
    assert cli.main(["--db", db, "token", "create", "gena", "--kind", "sandbox", "--daily-cap", "5000"]) == 0
    token = capsys.readouterr().out.strip().splitlines()[-1]
    assert token.startswith("zl-")
    assert cli.main(["--db", db, "token", "list"]) == 0
    listing = capsys.readouterr().out
    assert "gena" in listing and "sandbox" in listing and token not in listing
    assert cli.main(["--db", db, "token", "revoke", "gena"]) == 0


def test_a_deployment_sets_its_service_token_and_keys_from_the_environment(tmp_path, engine, monkeypatch, capsys):
    # deploy/portainer: no files on the host, so the worker's token and the provider keys come from the
    # stack's environment
    db = f"sqlite:///{tmp_path / 'env.db'}"
    monkeypatch.setenv("ZEUS_WORKER_TOKEN", "w" * 32)
    assert cli.main(["--db", db, "init"]) == 0
    assert cli.main(["--db", db, "token", "ensure", "worker", "--from-env", "ZEUS_WORKER_TOKEN"]) == 0
    assert cli.main(["--db", db, "token", "ensure", "worker", "--from-env", "ZEUS_WORKER_TOKEN"]) == 0
    monkeypatch.setenv("ZEUS_WORKER_TOKEN", "v" * 32)
    assert cli.main(["--db", db, "token", "ensure", "worker", "--from-env", "ZEUS_WORKER_TOKEN"]) == 0
    out = capsys.readouterr().out
    assert [line.rsplit(": ", 1)[1] for line in out.splitlines() if "token worker" in line] == \
        ["created", "unchanged", "updated"]
    monkeypatch.delenv("ZEUS_WORKER_TOKEN")
    assert cli.main(["--db", db, "token", "ensure", "worker", "--from-env", "ZEUS_WORKER_TOKEN"]) == 1

    (tmp_path / "models.yaml").write_text(yaml.safe_dump(MODELS))
    (tmp_path / "gateway.yaml").write_text(yaml.safe_dump({
        "models_file": "models.yaml", "secrets_from_env": True, "bodies_dir": "bodies"}))
    monkeypatch.setenv("BIFROST_BASE_URL", "http://bifrost.test/v1")
    monkeypatch.setenv("BIFROST_VIRTUAL_KEY", "sk-bf-from-env")
    seen: list = []
    app = create_gateway(engine, GatewayConfig.load(tmp_path / "gateway.yaml"),
                         transport=httpx.ASGITransport(app=upstream_app(seen)))
    from zeus_lab.gateway import ensure_token
    assert ensure_token(engine, "worker", "t" * 30) == "created"
    with TestClient(app) as client:
        assert chat(client, "t" * 30).status_code == 200
    assert seen[0]["headers"]["x-bf-vk"] == "sk-bf-from-env"
