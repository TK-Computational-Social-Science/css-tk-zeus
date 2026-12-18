"""Endpoints and model names added on the Models page: keys stored encrypted, never shown again, used by
the gateway and by the worker's runs."""
from __future__ import annotations

import httpx
import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import select

from zeus_lab import endpoints as ep
from zeus_lab import schema as s
from zeus_lab.api import create_app
from zeus_lab.gateway import GatewayConfig, create_gateway, create_token
from zeus_lab.worker import Worker

from test_gateway import MODELS, upstream_app


@pytest.fixture
def secret(monkeypatch):
    key = ep.new_secret_key()
    monkeypatch.setenv("ZEUS_LAB_SECRET_KEY", key)
    return key


def test_a_key_is_stored_encrypted_and_never_listed(engine, secret):
    ep.add_endpoint(engine, "Elte-Llama", "https://llm.example.org/v1/", "bearer", "sk-elte-123456", note="ELTE")
    with engine.connect() as conn:
        row = conn.execute(select(s.endpoint)).one()._mapping
    assert row["name"] == "elte-llama" and row["base_url"] == "https://llm.example.org/v1"
    assert "sk-elte" not in row["key_encrypted"] and row["key_hint"] == "3456"
    listed, = ep.list_endpoints(engine)
    assert listed["has_key"] and "key_encrypted" not in listed and "sk-elte-123456" not in str(listed)
    providers, models, keys = ep.registry(engine, MODELS, with_keys=True)
    assert providers["elte-llama"]["api_key_env"] == "ENDPOINT_ELTE_LLAMA_KEY"
    assert keys == {"ENDPOINT_ELTE_LLAMA_KEY": "sk-elte-123456"}
    assert ep.registry(engine, MODELS)[2] == {}                       # only the gateway decrypts


def test_wrong_values_are_refused(engine, secret, monkeypatch):
    with pytest.raises(ep.EndpointError, match="address"):
        ep.add_endpoint(engine, "x", "ftp://nope")
    with pytest.raises(ep.EndpointError, match="models.yaml"):
        ep.add_endpoint(engine, "bifrost", "https://a/v1", reserved={"bifrost"})
    with pytest.raises(ep.EndpointError, match="unknown endpoint"):
        ep.add_model(engine, "m", "nowhere", "id", providers={"bifrost"})
    with pytest.raises(ep.EndpointError, match="number"):
        ep.add_model(engine, "m", "bifrost", "id", {"temperature": "hot"}, providers={"bifrost"})
    monkeypatch.delenv("ZEUS_LAB_SECRET_KEY")
    with pytest.raises(ep.EndpointError, match="ZEUS_LAB_SECRET_KEY"):
        ep.add_endpoint(engine, "y", "https://a/v1", "bearer", "sk-1")
    ep.add_endpoint(engine, "y", "https://a/v1", "none")                # no key: fine without a secret key


def test_the_gateway_forwards_to_an_endpoint_of_the_page_with_its_key(tmp_path, engine, secret):
    (tmp_path / "models.yaml").write_text(yaml.safe_dump(MODELS))
    (tmp_path / "gateway.yaml").write_text(yaml.safe_dump({"models_file": "models.yaml", "bodies_dir": "bodies"}))
    seen: list = []
    app = create_gateway(engine, GatewayConfig.load(tmp_path / "gateway.yaml"),
                         transport=httpx.ASGITransport(app=upstream_app(seen)))
    token = create_token(engine, "balint")
    ep.add_endpoint(engine, "elte", "http://elte.test/v1", "bearer", "sk-elte-999999")
    ep.add_model(engine, "elte-big", "elte", "llama-70b", {"max_concurrency": 2}, providers={"elte"})
    with TestClient(app) as client:
        r = client.post("/v1/chat/completions", headers={"Authorization": f"Bearer {token}"},
                        json={"model": "elte-big", "messages": [{"role": "user", "content": "hi"}]})
        assert r.status_code == 200, r.text
        r = client.post("/elte/v1/chat/completions", headers={"Authorization": f"Bearer {token}"},
                        json={"model": "llama-8b", "messages": [{"role": "user", "content": "hi"}]})
        assert r.status_code == 200, r.text
    assert [x["body"]["model"] for x in seen] == ["llama-70b", "llama-8b"]
    assert all(x["headers"]["authorization"] == "Bearer sk-elte-999999" for x in seen)


def test_a_run_gets_the_page_models_in_its_models_yaml_without_keys(tmp_path, engine, secret):
    ep.add_endpoint(engine, "elte", "http://elte.test/v1", "bearer", "sk-elte-999999")
    ep.add_model(engine, "elte-big", "elte", "llama-70b", providers={"elte"})
    worker = Worker(engine, tmp_path / "runs")
    job = {"id": "j1", "spec_json": {"kind": "pipeline", "config": {"mode": "live"}}}
    argv, folder, _, _ = worker.prepare(job)
    config = yaml.safe_load((folder / "config.yaml").read_text())
    models = yaml.safe_load((folder / "models.yaml").read_text())
    assert config["models"] == str(folder / "models.yaml")
    assert models["models"]["elte-big"] == {"provider": "elte", "model": "llama-70b"}
    assert "sci-glm" in models["models"] and "bifrost" in models["providers"]
    assert "sk-elte" not in (folder / "models.yaml").read_text()


def test_the_models_page_adds_and_removes_without_echoing_keys(engine, secret):
    client = TestClient(create_app(engine, roots=[]))
    page = client.get("/models")
    assert page.status_code == 200 and "sci-glm" in page.text and "None yet" in page.text
    r = client.post("/models/endpoint", data={"name": "elte", "base_url": "https://elte.example/v1",
                                              "auth": "bearer", "key": "sk-secret-abcd"}, follow_redirects=False)
    assert r.status_code == 303
    page = client.get("/models").text
    assert "https://elte.example/v1" in page and "…abcd" in page and "sk-secret" not in page
    bad = client.post("/models/endpoint", data={"name": "bad", "base_url": "nope", "key": "sk-other-key"})
    assert "Not saved" in bad.text and "sk-other-key" not in bad.text
    assert client.post("/models/model", data={"name": "elte-big", "provider": "elte", "model": "llama-70b",
                                              "temperature": "0.5"}, follow_redirects=False).status_code == 303
    assert "llama-70b" in client.get("/models").text
    client.post("/models/endpoint/elte/delete")
    assert ep.list_endpoints(engine) == [] and ep.list_models(engine) == []
