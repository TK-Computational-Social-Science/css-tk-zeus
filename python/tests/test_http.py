"""The real HTTP path against a small local OpenAI-compatible server (no network, no keys).

Covers what the mock models cannot: base URL from an environment variable, optional keys,
cut-off and empty answers, wrong model names, the model registry calls, and the same in R.
"""
import json
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

import zeus
from zeus.llm import AllCallsFailed

SERVED = ["vllm/good", "vllm/cut", "vllm/thinker"]


class _Handler(BaseHTTPRequestHandler):
    seen_keys: list = []
    seen_formats: list = []
    seen_tags: list = []
    seen_routes: list = []

    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        self._send(200, {"data": [{"id": i} for i in SERVED]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        _Handler.seen_keys.append(self.headers.get("x-bf-vk"))
        _Handler.seen_tags.append((self.headers.get("X-Zeus-Run"), self.headers.get("X-Zeus-Stage")))
        _Handler.seen_routes.append((self.path, self.headers.get("Authorization")))
        m = body["model"]
        if m not in SERVED:
            return self._send(404, {"error": {"message": f"model {m} not found"}})
        if m == "vllm/cut":
            return self._send(200, {"choices": [{"message": {"content": None, "reasoning_content": "hmm"},
                                                 "finish_reason": "length"}]})
        if m == "vllm/thinker":
            return self._send(200, {"choices": [{"message": {"content": "", "reasoning": "hmm"},
                                                 "finish_reason": "stop"}]})
        if response_format := body.get("response_format"):
            _Handler.seen_formats.append(response_format)
            winner = body["messages"][-1]["content"]
            answer = dict(winner_mechanism="A", winner_purity="A", winner=winner, reason="Example.")
            content = "{" if winner == "malformed" else json.dumps(answer)
            return self._send(200, {"choices": [{"message": {"content": content}, "finish_reason": "stop"}]})
        return self._send(200, {"choices": [{"message": {"content": "<think>x</think>\n2"}, "finish_reason": "stop"}],
                                "usage": {"prompt_tokens": 3, "completion_tokens": 1}})


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}/v1"
    srv.shutdown()


@pytest.fixture
def models():
    return {"providers": {"gw": {"base_url_env": "ZEUS_TEST_URL", "api_key_env": "ZEUS_TEST_KEY",
                                 "api_key_optional": True, "auth_header": "x-bf-vk", "auth_prefix": "",
                                 "model_defaults": {"max_concurrency": 2}},
                          "strict": {"base_url_env": "ZEUS_TEST_URL", "api_key_env": "ZEUS_TEST_KEY"}},
            "models": {"good": {"provider": "gw", "model": "vllm/good", "max_concurrency": 2},
                       "typo": {"provider": "gw", "model": "vllm/goood"}}}


@pytest.fixture
def run(tmp_path, study_path, models, server, monkeypatch):
    monkeypatch.setenv("ZEUS_TEST_URL", server)
    monkeypatch.delenv("ZEUS_TEST_KEY", raising=False)
    return zeus.start_run(study_path, root=tmp_path, run_id="h", models=models, env_file=tmp_path / "none")


def _ask(run, model):
    return zeus.chat(run, model, [{"role": "user", "content": "hi"}], stage="respondent")


def test_base_url_from_env_and_optional_key(run):
    _Handler.seen_keys.clear()
    rec = _ask(run, "good")
    assert rec["status"] == "ok" and rec["output"].endswith("2")
    assert _Handler.seen_keys == [None]          # no key set: no auth header, no error


def test_structured_json_request_validation_and_cache(run):
    _Handler.seen_formats.clear()

    def judge(content):
        return zeus.chat(run, "good", [{"role": "user", "content": content}], stage="treatment_review")

    plain = judge("A")
    run.structured_outputs = True
    valid = judge("A")
    assert valid["call_id"] != plain["call_id"] and valid["json_valid"] is True
    assert judge("A") == valid and len(_Handler.seen_formats) == 1
    response_format, = _Handler.seen_formats
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    assert set(response_format["json_schema"]["schema"]["required"]) == {
        "winner_mechanism", "winner_purity", "winner", "reason",
    }
    assert judge("wrong enum")["json_valid"] is False
    assert judge("malformed")["json_valid"] is False


def test_key_is_sent_when_set(run, monkeypatch):
    monkeypatch.setenv("ZEUS_TEST_KEY", "vk-123")
    _Handler.seen_keys.clear()
    _ask(run, "gw:vllm/good")
    assert _Handler.seen_keys == ["vk-123"]


def test_a_run_started_by_the_platform_tags_its_calls_for_the_gateway(run, monkeypatch):
    """The Zeus Lab worker sets ZEUS_RUN_ID; the gateway files each call under that run and stage."""
    _Handler.seen_tags.clear()
    _ask(run, "good")
    monkeypatch.setenv("ZEUS_RUN_ID", "lab-20261218")
    zeus.chat(run, "good", [{"role": "user", "content": "tagged"}], stage="respondent")
    assert _Handler.seen_tags == [(None, None), ("lab-20261218", "respondent")]


def test_with_a_gateway_every_provider_goes_through_it_with_the_gateway_token(run, server, monkeypatch):
    """ZEUS_GATEWAY_URL routes a provider's calls to <gateway>/<provider>/v1 with the gateway token, so the
    provider's own key (required for 'strict') is not needed in this process."""
    monkeypatch.setenv("ZEUS_GATEWAY_URL", server.removesuffix("/v1") + "/")
    with pytest.raises(AllCallsFailed, match="ZEUS_GATEWAY_TOKEN"):
        _ask(run, "strict:vllm/good")
    monkeypatch.setenv("ZEUS_GATEWAY_TOKEN", "zl-token")
    _Handler.seen_routes.clear()
    rec = zeus.chat(run, "strict:vllm/good", [{"role": "user", "content": "via gateway"}], stage="respondent")
    assert rec["status"] == "ok"
    assert _Handler.seen_routes == [("/strict/v1/chat/completions", "Bearer zl-token")]


def test_required_key_missing_fails_with_clear_message(run):
    with pytest.raises(AllCallsFailed, match="ZEUS_TEST_KEY is not set"):
        _ask(run, "strict:vllm/good")


def test_cut_off_and_reasoning_only_answers_are_errors(run):
    with pytest.raises(AllCallsFailed, match="finish_reason=length"):
        _ask(run, "gw:vllm/cut")
    with pytest.raises(AllCallsFailed, match="only reasoned"):
        _ask(run, "gw:vllm/thinker")


def test_wrong_model_name_points_to_list_models(run):
    with pytest.raises(AllCallsFailed, match="list_models"):
        _ask(run, "typo")
    with pytest.raises(KeyError, match="provider"):
        _ask(run, "nosuchprovider:x")


def test_registry_calls(run, models):
    assert zeus.list_models("gw", models) == sorted(SERVED)
    rows = zeus.check_models(["good", "typo", "gw:vllm/cut", "nope"], models)
    assert [r["ok"] for r in rows] == [True, False, True, False]
    assert "similar: vllm/good" in rows[1]["note"]


def test_failed_calls_are_not_cached(run):
    with pytest.raises(AllCallsFailed):
        _ask(run, "gw:vllm/cut")
    assert not run.cache


def _r_available():
    try:
        return subprocess.run(["Rscript", "-e", "library(zeus)"], capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


@pytest.mark.skipif(not _r_available(), reason="R or the zeus R package is not installed")
def test_r_http_path(tmp_path, server, models):
    """R reads the base URL from base_url_env (R's $ once matched base_url to base_url_env)."""
    import yaml
    (tmp_path / "models.yaml").write_text(yaml.safe_dump(models))
    script = f"""
      library(zeus)
      Sys.setenv(ZEUS_TEST_URL = "{server}")
      m <- yaml::read_yaml("{tmp_path / 'models.yaml'}")
      stopifnot(identical(list_models("gw", m), sort(c("vllm/good", "vllm/cut", "vllm/thinker"))))
      chk <- check_models(c("good", "typo"), m)
      stopifnot(identical(chk$ok, c(TRUE, FALSE)))
      run <- start_run("{tmp_path.parent / 'x.yaml'}", root = "{tmp_path}", run_id = "r", models = m)
      rec <- chat(run, "good", list(list(role = "user", content = "hi")), stage = "respondent")
      stopifnot(identical(rec$status, "ok"))
      e <- tryCatch(chat(run, "gw:vllm/cut", list(list(role = "user", content = "hi")), stage = "x"),
                    error = function(e) conditionMessage(e))
      stopifnot(grepl("finish_reason=length", e))
      cat("R OK\\n")
    """
    from .conftest import ROOT
    (tmp_path.parent / "x.yaml").write_text((ROOT / "examples" / "phoneless_schools" / "study.yaml").read_text())
    out = subprocess.run(["Rscript", "-e", script], capture_output=True, text=True)
    assert "R OK" in out.stdout, out.stderr[-2000:]


def test_unreachable_provider_fails_fast(tmp_path, study_path, models, monkeypatch):
    import time
    monkeypatch.setenv("ZEUS_TEST_URL", "http://127.0.0.1:9/v1")      # nothing listens on port 9
    run = zeus.start_run(study_path, root=tmp_path, run_id="u", models=models, env_file=tmp_path / "none")
    t = time.time()
    with pytest.raises(ConnectionError, match="VPN"):
        _ask(run, "good")
    assert time.time() - t < 5
