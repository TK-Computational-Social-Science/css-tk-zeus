#!/usr/bin/env python3
"""Serve our trained scorers in the OpenAI chat format, so that Zeus calls them like any model.

    python tools/scorer_service.py --mock                       # made-up scores, to try things out
    python tools/scorer_service.py --backend idea_backend.py    # the real models (see below)
    python tools/scorer_service.py --backend idea_backend.py --backend paper_backend.py --host 0.0.0.0

    GET  /v1/models             the scorers that are served
    POST /v1/chat/completions   {"model": "<scorer>", "messages": [{"role": "user", "content": "<text>"}]}
                                the content of the answer is JSON:
                                {"p": [0.73, 0.24, 0.03], "classes": ["bad", "ok", "great"], "scorer": "..."}

A backend is a Python file with a function load() that returns {name: score}. score(text) returns
{"p": [probabilities], "classes": [labels], "scorer": "which model and checkpoint"} and raises
ValueError for a text it cannot score. The models are loaded once, at the start; each scorer takes
one text at a time, and two scorers (on two graphics cards) work side by side. Any other field of
the result ("cut", "tokens", ...) is passed on. This file needs only the standard library: whatever a
backend needs (torch, the model's own code) stays with the backend, next to the model.

In Zeus: put ZEUS_SCORER_URL=http://<host>:<port>/v1 in .env; the scorers' names are in
models.yaml (provider "scorer"). If ZEUS_SCORER_KEY is set where the service runs, every request
needs that key (the same variable in the caller's .env).
"""
from __future__ import annotations

import argparse
import hashlib
import hmac
import importlib.util
import json
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MOCK_CLASSES = {"idea-grader": ["bad", "ok", "great"],
                "paper-scorer": [str(i) for i in range(30)] + ["30+"]}


def mock_scorer(classes: list[str]):
    """A scorer that makes up probabilities from the text alone (the same text, the same answer)."""
    def score(text: str) -> dict:
        h = hashlib.sha256(text.encode("utf-8")).digest()
        w = [1 + h[i % len(h)] for i in range(len(classes))]
        return {"p": [round(x / sum(w), 4) for x in w], "classes": list(classes), "scorer": "mock"}
    return score


def load_backend(path: str) -> dict:
    spec = importlib.util.spec_from_file_location("scorer_backend_" + os.path.basename(path).split(".")[0], path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    scorers = module.load()
    if not isinstance(scorers, dict) or not scorers or not all(callable(f) for f in scorers.values()):
        raise SystemExit(f"{path}: load() must return {{name: score function}}")
    return scorers


def _text(body: dict) -> str:
    """The text to score: the last user message of the request."""
    for m in reversed(body.get("messages") or []):
        if isinstance(m, dict) and m.get("role") == "user":
            c = m.get("content")
            if isinstance(c, list):                      # the OpenAI "parts" form
                c = "\n".join(str(p.get("text") or "") for p in c if isinstance(p, dict))
            return str(c or "")
    return ""


def make_handler(scorers: dict, key: str = "", verbose: bool = False):
    locks = {name: threading.Lock() for name in scorers}  # one text at a time for each scorer

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt, *args):
            if verbose:
                sys.stderr.write(time.strftime("%H:%M:%S ") + fmt % args + "\n")

        def _send(self, code: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _error(self, code: int, message: str) -> None:
            self._send(code, {"error": {"message": message, "code": code}})

        def _allowed(self) -> bool:
            given = self.headers.get("Authorization", "")
            return not key or hmac.compare_digest(given.encode(), ("Bearer " + key).encode())

        def _body(self):
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
            except ValueError:
                return None
            return body if isinstance(body, dict) else None

        def do_GET(self):
            if self.path.split("?")[0].rstrip("/") not in ("/v1/models", "/models"):
                return self._error(404, "not found")
            if not self._allowed():
                return self._error(401, "wrong or missing key")
            self._send(200, {"object": "list", "data": [{"id": n, "object": "model"} for n in sorted(scorers)]})

        def do_POST(self):
            body = self._body()                          # read the request before any answer
            if self.path.split("?")[0].rstrip("/") not in ("/v1/chat/completions", "/chat/completions"):
                return self._error(404, "not found")
            if not self._allowed():
                return self._error(401, "wrong or missing key")
            if body is None:
                return self._error(400, "the request is not a JSON object")
            name = body.get("model")
            if name not in scorers:
                return self._error(404, f"model '{name}' is not served here (served: {', '.join(sorted(scorers))})")
            text = _text(body)
            if not text.strip():
                return self._error(400, "no text to score (send it as the user message)")
            t0 = time.time()
            try:
                with locks[name]:
                    result = dict(scorers[name](text))
            except ValueError as e:                      # the scorer refuses this text: trying again will not help
                return self._error(422, str(e))
            except Exception as e:  # noqa: BLE001
                return self._error(500, f"{type(e).__name__}: {e}")
            usage = {"prompt_tokens": int(result.pop("tokens", 0) or 0), "completion_tokens": 0}
            self._send(200, {"id": "score-" + hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
                             "object": "chat.completion", "created": int(t0), "model": name,
                             "choices": [{"index": 0, "finish_reason": "stop",
                                          "message": {"role": "assistant",
                                                      "content": json.dumps(result, ensure_ascii=False)}}],
                             "usage": usage, "seconds": round(time.time() - t0, 3)})

    return Handler


def serve(scorers: dict, host: str = "127.0.0.1", port: int = 8077, key: str = "", verbose: bool = False):
    """The running server (call .serve_forever(); .server_address gives the port when port is 0)."""
    return ThreadingHTTPServer((host, port), make_handler(scorers, key, verbose))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Serve our trained scorers in the OpenAI chat format.")
    ap.add_argument("--backend", action="append", help="a Python file whose load() returns {name: score function}; "
                    "give it once per file to serve several")
    ap.add_argument("--mock", action="store_true", help="made-up scores for idea-grader and paper-scorer")
    ap.add_argument("--host", default="127.0.0.1", help="address to listen on (default: this machine only)")
    ap.add_argument("--port", type=int, default=8077)
    ap.add_argument("--quiet", action="store_true", help="do not print one line per request")
    a = ap.parse_args(argv)
    if bool(a.backend) == bool(a.mock):
        ap.error("give either --backend FILE or --mock")
    scorers = {n: mock_scorer(c) for n, c in MOCK_CLASSES.items()} if a.mock else {}
    for path in a.backend or []:
        scorers.update(load_backend(path))
    server = serve(scorers, a.host, a.port, os.environ.get("ZEUS_SCORER_KEY", ""), not a.quiet)
    print(f"SCORER_SERVICE_READY {', '.join(sorted(scorers))} at http://{a.host}:{server.server_address[1]}/v1",
          flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
