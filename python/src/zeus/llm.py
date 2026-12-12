"""Model calls: one function for every OpenAI-compatible API, logged and cached in calls.jsonl.

The same request (model, messages, temperature, replicate) is answered from the log instead of
being paid for again, also across R and Python (both compute the same cache key).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import random
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import requests


class BudgetExceeded(RuntimeError):
    pass


def model_config(run, model: str) -> tuple[dict, dict]:
    models = run.models.get("models", {})
    if model not in models:
        raise KeyError(f"unknown model '{model}': add it to models.yaml")
    m = models[model]
    p = run.models.get("providers", {}).get(m["provider"])
    if p is None:
        raise KeyError(f"model '{model}' uses unknown provider '{m['provider']}'")
    return m, p


def _num(x: Any, fmt: str) -> str:
    return "default" if x is None else fmt % x


def cache_key(provider: str, model_id: str, temperature, max_tokens, replicate: int,
              messages: list[dict]) -> str:
    s = "\n".join([provider, model_id, _num(None if temperature is None else float(temperature), "%.4f"),
                   _num(None if max_tokens is None else int(max_tokens), "%d"), str(int(replicate))])
    s += "".join(f"\n<{m['role']}>\n{m['content']}" for m in messages)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def chat(run, model: str, messages: list[dict], stage: str, replicate: int = 0,
         temperature: float | None = None, max_tokens: int | None = None,
         hint: dict | None = None) -> dict:
    """One model call. Returns the logged record; check record['status'] == 'ok'."""
    return chat_many(run, [dict(model=model, messages=messages, stage=stage, replicate=replicate,
                                temperature=temperature, max_tokens=max_tokens, hint=hint)])[0]


def chat_many(run, jobs: list[dict], workers: int | None = None) -> list[dict]:
    """Several calls, in parallel threads. Results come back in the order of `jobs`."""
    prepared = [_prepare(run, **j) for j in jobs]
    todo = [i for i, p in enumerate(prepared) if p["cache_key"] not in run.cache]
    # dedupe identical requests inside one batch
    first: dict[str, int] = {}
    for i in todo:
        first.setdefault(prepared[i]["cache_key"], i)
    if run.max_calls is not None and run.new_calls + len(first) > run.max_calls:
        raise BudgetExceeded(f"this step needs {len(first)} new calls; budget left "
                             f"{run.max_calls - run.new_calls} (max_calls={run.max_calls})")
    with ThreadPoolExecutor(max_workers=workers or run.workers) as ex:
        list(ex.map(lambda i: _execute(run, prepared[i]), first.values()))
    out = []
    for p in prepared:
        rec = run.cache.get(p["cache_key"]) or p.get("_failed") or \
            prepared[first[p["cache_key"]]].get("_failed")
        out.append(rec)
    return out


def _prepare(run, model, messages, stage, replicate=0, temperature=None, max_tokens=None, hint=None):
    m, p = model_config(run, model)
    t = temperature if temperature is not None else m.get("temperature")
    mt = max_tokens if max_tokens is not None else m.get("max_tokens")
    key = cache_key(m["provider"], str(m["model"]), t, mt, replicate, messages)
    return dict(model=model, provider=m["provider"], model_id=str(m["model"]), mcfg=m, pcfg=p,
                messages=messages, stage=stage, replicate=int(replicate), temperature=t,
                max_tokens=mt, hint=hint or {}, cache_key=key)


def _execute(run, p: dict) -> None:
    t0 = time.time()
    output, usage, error = None, {}, None
    try:
        if p["pcfg"].get("mock"):
            output = mock_answer(p["stage"], p["cache_key"], p["hint"])
        else:
            output, usage = _http(p)
    except Exception as e:  # noqa: BLE001  logged, not raised: one failure must not stop a batch
        error = f"{type(e).__name__}: {e}"[:500]
    rec = {
        "call_id": p["cache_key"][:16], "cache_key": p["cache_key"],
        "time": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "stage": p["stage"], "model": p["model"], "provider": p["provider"],
        "model_id": p["model_id"], "temperature": p["temperature"], "max_tokens": p["max_tokens"],
        "replicate": p["replicate"], "messages": p["messages"], "output": output,
        "status": "ok" if error is None and output is not None else "error", "error": error,
        "latency_s": round(time.time() - t0, 3),
        "prompt_tokens": usage.get("prompt_tokens"), "completion_tokens": usage.get("completion_tokens"),
    }
    with run.lock:
        run.new_calls += 1
        with open(run.path("calls.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        if rec["status"] == "ok":
            run.cache[p["cache_key"]] = rec
        else:
            p["_failed"] = rec


def _http(p: dict) -> tuple[str, dict]:
    pc, mc = p["pcfg"], p["mcfg"]
    base = pc.get("base_url") or os.environ.get(pc.get("base_url_env", ""), "")
    if not base:
        raise RuntimeError(f"no base URL for provider '{p['provider']}' (set {pc.get('base_url_env')})")
    headers = {"Content-Type": "application/json", **(pc.get("headers") or {})}
    if pc.get("api_key_env"):
        key = os.environ.get(pc["api_key_env"], "")
        if not key:
            raise RuntimeError(f"{pc['api_key_env']} is not set (put it in .env)")
        headers[pc.get("auth_header", "Authorization")] = pc.get("auth_prefix", "Bearer ") + key
    body: dict[str, Any] = {"model": p["model_id"], "messages": p["messages"]}
    if p["temperature"] is not None:
        body["temperature"] = p["temperature"]
    if p["max_tokens"] is not None:
        body["max_tokens"] = p["max_tokens"]
    body.update(mc.get("extra_body") or {})
    url = base.rstrip("/") + "/chat/completions"
    for attempt in range(5):
        try:
            r = requests.post(url, json=body, headers=headers, timeout=180)
        except requests.RequestException:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)
            continue
        if r.status_code in (429, 500, 502, 503, 504) and attempt < 4:
            wait = r.headers.get("Retry-After")
            time.sleep(float(wait) if wait and wait.replace(".", "").isdigit() else 2 ** (attempt + 1))
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        data = r.json()
        content = data["choices"][0]["message"].get("content")
        if content is None:
            raise RuntimeError("empty answer")
        return content, data.get("usage") or {}
    raise RuntimeError("unreachable")


# --- offline mock: fake but well-formed answers, for trying the pipeline without keys ---------

_WORDS = ("people often notice how small daily choices shape the way communities learn work "
          "and spend time together many families describe routines that help children focus "
          "while teachers report calmer mornings and clearer conversations in shared spaces").split()


def _text(rng: random.Random, lo: int, hi: int) -> str:
    return " ".join(rng.choice(_WORDS) for _ in range(rng.randint(lo, hi))).capitalize() + "."


def mock_answer(stage: str, key: str, hint: dict) -> str:
    rng = random.Random(int(key[:12], 16))
    lo, hi = hint.get("words", [80, 120])

    def idea(i):
        return {"title": f"Mock idea {key[:4]}-{i}", "mechanism": _text(rng, 8, 15),
                "description": _text(rng, 30, 50), "predicted_direction": "increase"}

    if stage == "ideas":
        return json.dumps({"ideas": [idea(i + 1) for i in range(hint.get("n", 10))]})
    if stage == "idea_iteration":
        return json.dumps(idea(1))
    if stage in ("idea_review", "treatment_review"):
        overall = rng.randint(2, 9)
        r = {"summary": _text(rng, 10, 20), "strengths": _text(rng, 5, 10),
             "weaknesses": _text(rng, 5, 10), "overall": overall,
             "confidence": rng.randint(2, 5), "ethics_concern": rng.random() < 0.03,
             "ethics_notes": "", "decision": "accept" if overall >= 5 else "reject"}
        fields = (["originality", "quality", "promise", "soundness", "contribution"]
                  if stage == "idea_review" else
                  ["alignment", "external_validity", "internal_validity", "originality",
                   "contribution", "soundness"])
        r.update({f: rng.randint(1, 4) for f in fields})
        return "Here is my review:\n```json\n" + json.dumps(r) + "\n```"
    if stage == "treatments":
        return json.dumps({"treatments": [{"text": _text(rng, lo, hi)} for _ in range(hint.get("n", 3))]})
    if stage == "placebo":
        return json.dumps({"text": _text(rng, lo, hi)})
    if stage == "respondent":
        return str(rng.randint(1, hint.get("n_options", 4)))
    return "mock"
