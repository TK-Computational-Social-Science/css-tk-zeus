from __future__ import annotations

import json

import pytest
from conftest import make_study

from zeus.llm import BackendError, BudgetExceeded, Generation, LLMClient, MockBackend, ModelRegistry, OpenAICompatibleBackend
from zeus.llm.backends import chat_completions_url
from zeus.store import Run
from zeus.validate import validate_run

MSG = [{"role": "user", "content": "hi"}]


@pytest.fixture
def run(tmp_path):
    return Run.create(make_study(), root=tmp_path)


def test_calls_are_logged_and_cached(run):
    backend = MockBackend()
    client = LLMClient(run, backend=backend)
    a = client.chat("m", MSG, stage="test")
    b = client.chat("m", MSG, stage="test")
    c = client.chat("m", MSG, stage="test", replicate=1)
    assert a.call_id == b.call_id != c.call_id
    assert backend.n_calls == 2
    assert len(run.read("calls.jsonl")) == 2
    # A new client on the same run resumes from the log instead of paying again.
    backend2 = MockBackend()
    assert LLMClient(run, backend=backend2).chat("m", MSG, stage="test").call_id == a.call_id
    assert backend2.n_calls == 0


def test_budget(run):
    client = LLMClient(run, backend=MockBackend(), max_calls=2)
    client.chat("m", MSG, stage="t", replicate=0)
    client.chat("m", MSG, stage="t", replicate=1)
    with pytest.raises(BudgetExceeded):
        client.chat("m", MSG, stage="t", replicate=2)


class Flaky:
    provider = "flaky"

    def __init__(self, fail_times, retryable=True):
        self.fail_times, self.retryable, self.n = fail_times, retryable, 0

    def generate(self, model, messages, **params):
        self.n += 1
        if self.n <= self.fail_times:
            raise BackendError("HTTP 503", retryable=self.retryable, status_code=503)
        return Generation(text="ok", model=model, provider="flaky", latency_s=0.0)


def test_retries_then_success(run):
    rec = LLMClient(run, backend=Flaky(2), retry_backoff_s=0).chat("m", MSG, stage="t")
    assert rec.status == "ok" and rec.attempts == 3


def test_errors_are_logged_not_cached(run):
    client = LLMClient(run, backend=Flaky(10, retryable=False), retry_backoff_s=0)
    rec = client.chat("m", MSG, stage="t")
    assert rec.status == "error" and "503" in rec.error and rec.attempts == 1
    assert run.read("calls.jsonl")[0].status == "error"


def test_api_key_never_logged(run):
    class FakeResponse:
        status_code = 200
        text = ""

        @staticmethod
        def json():
            return {"model": "x", "choices": [{"message": {"content": "hello"}, "finish_reason": "stop"}], "usage": {}}

    class FakeSession:
        def post(self, url, json, headers, timeout):
            assert headers["Authorization"] == "Bearer fake-SECRET-test-key-0123456789"
            return FakeResponse()

    backend = OpenAICompatibleBackend("https://api.example.org/v1", "fake-SECRET-test-key-0123456789", session=FakeSession())
    rec = LLMClient(run, backend=backend).chat("m", MSG, stage="t", temperature=0.5)
    assert rec.response_text == "hello"
    log = run.file("calls.jsonl").read_text()
    assert "SECRET" not in log and "SECRET" not in repr(backend)
    assert validate_run(run.path).ok


def test_registry_reads_keys_from_env_only(monkeypatch):
    cfg = {"providers": {"p": {"base_url": "https://api.example.org/v1", "api_key_env": "ZEUS_TEST_KEY"}},
           "models": {"alias": {"provider": "p", "model": "vendor/model-1", "defaults": {"temperature": 0.7}}}}
    reg = ModelRegistry(config=cfg)
    assert reg.model("alias").model_id == "vendor/model-1"
    monkeypatch.delenv("ZEUS_TEST_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ZEUS_TEST_KEY"):
        reg.backend("p")
    monkeypatch.setenv("ZEUS_TEST_KEY", "k")
    assert reg.backend("p").url == "https://api.example.org/v1/chat/completions"
    with pytest.raises(KeyError, match="Unknown model alias"):
        reg.model("nope")


@pytest.mark.parametrize("base,url", [
    ("https://h", "https://h/v1/chat/completions"),
    ("https://h/v1/", "https://h/v1/chat/completions"),
    ("https://generativelanguage.googleapis.com/v1beta/openai", "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"),
    ("https://api.groq.com/openai/v1", "https://api.groq.com/openai/v1/chat/completions"),
])
def test_chat_completions_url(base, url):
    assert chat_completions_url(base) == url


def test_shipped_models_yaml_parses():
    reg = ModelRegistry()
    for alias in reg.config["models"]:
        spec = reg.model(alias)
        assert spec.provider in reg.config["providers"]
    assert json.dumps(reg.config)  # no YAML oddities


def test_simulate_retries_infrastructure_failures_on_resume(tmp_path):
    """A rate-limited silicon call leaves no response record, so the next simulate() retries it."""
    from conftest import make_study

    from zeus.contracts import Arm, Persona, PreregArm, ProducedBy
    from zeus.pipeline import preregister, simulate

    run = Run.create(make_study(), root=tmp_path)
    run.append("arms.jsonl", [Arm(arm_id="control", study_id="toy", arm_type="control", produced_by=ProducedBy(kind="code")),
                              Arm(arm_id="placebo", study_id="toy", arm_type="placebo", text="Gardening is calm. " * 30,
                                  produced_by=ProducedBy(kind="human"))])
    preregister(run, [PreregArm(arm_id="control", role="control", predicted_effect="none"),
                      PreregArm(arm_id="placebo", role="placebo", predicted_effect="none")],
                respondent_models=["m"], n_personas=2, selection_rule="test")
    personas = [Persona(persona_id=f"p{i}", source="t", attributes={"age": 30 + i}) for i in range(2)]
    simulate(run, LLMClient(run, backend=Flaky(10, retryable=False), retry_backoff_s=0), personas, workers=1)
    assert run.read("responses.jsonl") == []
    assert len(run.read("calls.jsonl")) == 4
    simulate(run, LLMClient(run, backend=MockBackend()), personas, workers=1)
    assert len(run.read("responses.jsonl")) == 4
    report = validate_run(run.path)
    assert report.ok and any(f.rule == "R-CALLS" for f in report.warnings)
