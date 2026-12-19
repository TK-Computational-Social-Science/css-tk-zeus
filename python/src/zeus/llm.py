"""Model calls: one function for every OpenAI-compatible API, logged and cached in calls.jsonl.

The same request (model, messages, temperature, replicate) is answered from the log instead of
being paid for again, also across R and Python (both compute the same cache key).
"""
from __future__ import annotations

import datetime as _dt
import difflib
import hashlib
import json
import os
import random
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Callable

import requests

from . import trace
from .progress import log


class BudgetExceeded(RuntimeError):
    pass


class AllCallsFailed(RuntimeError):
    pass


DEFAULT_TIMEOUT = 600      # seconds; Bifrost itself cuts a request off at 600 s


def _object_schema(**properties):
    return dict(type="object", properties=properties, required=list(properties), additionalProperties=False)


# JSON schemas sent as response_format when run.structured_outputs is on (the unified runner's
# structured_outputs setting). The schema is then part of the cache key, and the record says
# whether the answer matched it (json_valid).
_STRING = {"type": "string"}
_WINNER = {"type": "string", "enum": ["A", "B", "TIE", "tie"]}
_RESPONSE_SCHEMAS = {
    "treatments": _object_schema(treatments={"type": "array", "items": _object_schema(text=_STRING)}),
    "placebo": _object_schema(text=_STRING),
    "treatment_ethics": _object_schema(ethics_concern={"type": "boolean"}),
    "treatment_review": _object_schema(       # the pairwise answer of prompts/treatment_review.txt
        winner_mechanism=_WINNER, winner_purity=_WINNER, winner=_WINNER, reason=_STRING,
    ),
    "report_writing": _object_schema(
        research_idea_title=_STRING, introduction_text=_STRING, theory_text=_STRING, methods_text=_STRING,
    ),
}


def _matches_response_schema(value, schema):
    """Validate the object, array, string, boolean and enum fields used by these stages."""
    kind = schema["type"]
    if kind == "object":
        properties = schema["properties"]
        return isinstance(value, dict) and value.keys() == properties.keys() and all(
            _matches_response_schema(value[name], field) for name, field in properties.items()
        )
    if kind == "array":
        return isinstance(value, list) and all(_matches_response_schema(item, schema["items"]) for item in value)
    if kind == "boolean":
        return isinstance(value, bool)
    return isinstance(value, str) and ("enum" not in schema or value in schema["enum"])


def resolve_model(models_cfg: dict, model: str) -> tuple[dict, dict]:
    """(model settings, provider settings) of a short name from models.yaml, or of an ad-hoc
    name 'provider:model id' (e.g. 'bifrost:vllm/Qwen3.8-27B'), which needs no models.yaml entry."""
    models = models_cfg.get("models") or {}
    providers = models_cfg.get("providers") or {}
    if model in models:
        m = models[model]
    elif ":" in model and model.split(":", 1)[0] in providers:
        prov, mid = model.split(":", 1)
        m = {"provider": prov, "model": mid, **(providers[prov].get("model_defaults") or {})}
    else:
        raise KeyError(f"unknown model '{model}': add it to models.yaml, or write it as "
                       f"'<provider>:<model id>' (providers: {', '.join(providers)})")
    p = providers.get(m["provider"])
    if p is None:
        raise KeyError(f"model '{model}' uses unknown provider '{m['provider']}'")
    return m, p


def model_config(run, model: str) -> tuple[dict, dict]:
    return resolve_model(run.models, model)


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


def chat_many(
    run,
    jobs: list[dict],
    workers: int | None = None,
    raise_if_all_failed: bool = True,
    on_result: Callable[[int, dict], None] | None = None,
) -> list[dict]:
    """Several calls, in parallel threads. Results come back in the order of `jobs`.

    If every call fails (wrong key, URL or model name, server down) this raises AllCallsFailed
    with the first error, instead of letting the step continue with nothing."""
    prepared = [_prepare(run, **j) for j in jobs]
    parent = trace.current()            # the agent or step span of the caller; worker threads get it here
    for p in prepared:
        p["_parent"] = parent
    todo = [i for i, p in enumerate(prepared) if p["cache_key"] not in run.cache]
    # dedupe identical requests inside one batch
    first: dict[str, int] = {}
    by_key: dict[str, list[int]] = {}
    for i in todo:
        k = prepared[i]["cache_key"]
        first.setdefault(k, i)
        by_key.setdefault(k, []).append(i)
    if getattr(run, "log_progress", False) and jobs:
        stages = ", ".join(sorted({job["stage"] for job in jobs}))
        log(f"[model] {stages}: {len(first)} new call(s), {len(jobs) - len(todo)} cached")
    _check_reachable(run, [prepared[i] for i in first.values()])
    if run.max_calls is not None and run.new_calls + len(first) > run.max_calls:
        raise BudgetExceeded(f"this step needs {len(first)} new calls; budget left "
                             f"{run.max_calls - run.new_calls} (max_calls={run.max_calls})")
    if on_result is not None:
        todo_set = set(todo)
        for i, p in enumerate(prepared):
            if i not in todo_set:
                on_result(i, run.cache[p["cache_key"]])
    todo_keys = set(first)
    for p in prepared:
        if p["cache_key"] not in todo_keys:            # answered from calls.jsonl: a span all the same
            _trace_call(run, p, run.cache[p["cache_key"]], cache_hit=True)
    with ThreadPoolExecutor(max_workers=workers or run.workers) as ex:
        fut_to_key = {ex.submit(_execute, run, prepared[i]): k for k, i in first.items()}
        for fut in as_completed(fut_to_key):
            fut.result()
            k = fut_to_key[fut]
            if getattr(run, "log_progress", False):
                rec = run.cache.get(k) or prepared[first[k]].get("_failed")
                if rec is not None:
                    status = "invalid structured JSON" if rec.get("json_valid") is False else rec["status"]
                    log(f"[model] {prepared[first[k]]['stage']}: {status} ({rec['call_id']})")
            if on_result is not None:
                rec = run.cache.get(k) or prepared[first[k]].get("_failed")
                if rec is not None:
                    for idx in by_key[k]:
                        on_result(idx, rec)
    for idxs in by_key.values():
        for idx in idxs[1:]:                           # the same request twice in one batch: answered once
            rec = run.cache.get(prepared[idx]["cache_key"]) or prepared[idxs[0]].get("_failed")
            if rec is not None:
                _trace_call(run, prepared[idx], rec, cache_hit=True)
    out = []
    for p in prepared:
        rec = run.cache.get(p["cache_key"]) or p.get("_failed") or \
            prepared[first[p["cache_key"]]].get("_failed")
        out.append(rec)
    if raise_if_all_failed and out and all(r["status"] != "ok" for r in out):
        errs = sorted({str(r.get("error")) for r in out})
        raise AllCallsFailed(f"all {len(out)} model call(s) of this step failed. First error: {errs[0]}"
                             + (f" (and {len(errs) - 1} other kind(s); see calls.jsonl)" if len(errs) > 1 else ""))
    return out


def _check_reachable(run, todo: list[dict]) -> None:
    """One quick connection test per provider before a batch, so that a wrong URL or a missing
    VPN stops the step at once instead of after minutes of retries. Any HTTP answer counts."""
    seen = set()
    for p in todo:
        if p["pcfg"].get("mock") or p["provider"] in seen:
            continue
        seen.add(p["provider"])
        try:
            base = _base_url(p["pcfg"], p["provider"])
            headers = _headers(p["pcfg"])
        except RuntimeError as e:          # no URL or no key: nothing can succeed
            raise AllCallsFailed(str(e)) from None
        try:
            requests.get(base + "/models", headers=headers, timeout=15)
        except requests.RequestException as e:
            raise ConnectionError(f"cannot reach provider '{p['provider']}' at {base} "
                                  f"({type(e).__name__}). On the TK network or VPN? Right URL in .env?") from None


def _semaphore(run, p: dict):
    """Per-model limit on parallel requests (max_concurrency in models.yaml), on top of workers."""
    n = p["mcfg"].get("max_concurrency") or p["pcfg"].get("max_concurrency")
    if not n:
        return None
    with run.lock:
        sems = run.__dict__.setdefault("_sems", {})
        key = (p["provider"], p["model_id"])
        if key not in sems:
            sems[key] = threading.BoundedSemaphore(int(n))
        return sems[key]


def _prepare(run, model, messages, stage, replicate=0, temperature=None, max_tokens=None, hint=None, agent=None):
    m, p = model_config(run, model)
    t = temperature if temperature is not None else m.get("temperature")
    mt = max_tokens if max_tokens is not None else m.get("max_tokens")
    key = cache_key(m["provider"], str(m["model"]), t, mt, replicate, messages)
    schema = _RESPONSE_SCHEMAS.get(stage) if getattr(run, "structured_outputs", False) else None
    response_format = None
    if schema:
        response_format = dict(type="json_schema", json_schema=dict(name=stage, strict=True, schema=schema))
        key = hashlib.sha256((key + json.dumps(response_format, sort_keys=True)).encode("utf-8")).hexdigest()
    return dict(model=model, provider=m["provider"], model_id=str(m["model"]), mcfg=m, pcfg=p,
                messages=messages, stage=stage, replicate=int(replicate), temperature=t,
                max_tokens=mt, hint=hint or {}, cache_key=key, response_format=response_format, agent=agent)


def _trace_call(run, p: dict, rec: dict | None = None, cache_hit: bool = False):
    """The llm span of one call, under the caller's span. Ended at once when `rec` is given (a cached
    answer); otherwise _execute ends it once the call is logged."""
    t = trace.tracer(run)
    if t is None:
        return None
    parent = p.get("_parent")
    parent = parent if parent is not None and parent.tracer is t else None
    if p.get("agent"):                 # the job names its agent: one agent span per call, the llm span under it
        a = dict(p["agent"])
        parent = t.start(a.get("name") or a["role"], "agent", parent=parent, reads=a.pop("reads", ()) or (),
                         attributes=trace.agent_attributes(model=p["model"], **a))
        parent.produces(*(p["agent"].get("produces") or ()))
    s = t.start(f"chat {p['model']}", "llm", parent=parent,
                attributes={
                    "gen_ai.operation.name": "chat", "gen_ai.provider.name": p["provider"],
                    "gen_ai.request.model": p["model_id"], "gen_ai.request.temperature": p["temperature"],
                    "gen_ai.request.max_tokens": p["max_tokens"], "zeus.model": p["model"],
                    "zeus.call_stage": p["stage"], "zeus.replicate": p["replicate"],
                    "zeus.call_id": p["cache_key"][:16], "zeus.cache_hit": cache_hit,
                })
    s.agent_span = parent if p.get("agent") else None
    if rec is not None:
        _end_call_span(s, rec)
    return s


def _end_call_span(s, rec: dict) -> None:
    s.set(**{"gen_ai.usage.input_tokens": rec.get("prompt_tokens"),
             "gen_ai.usage.output_tokens": rec.get("completion_tokens")})
    if not s.attributes.get("zeus.cache_hit"):
        s.set(**{"zeus.latency_s": rec.get("latency_s")})
    if rec.get("json_valid") is False:
        s.set(**{"zeus.json_valid": False})
    s.end("ok" if rec.get("status") == "ok" else "error", rec.get("error"))
    if getattr(s, "agent_span", None) is not None:
        s.agent_span.set(**{"zeus.call_id": rec.get("call_id")})
        s.agent_span.end("ok" if rec.get("status") == "ok" else "error", rec.get("error"))


def _execute(run, p: dict) -> None:
    span = _trace_call(run, p)
    t0 = time.time()
    output, usage, error = None, {}, None
    try:
        if p["pcfg"].get("mock"):
            output = mock_answer(p["stage"], p["cache_key"], p["hint"])
        else:
            sem = _semaphore(run, p)
            if sem is None:
                output, usage = _http(p)
            else:
                with sem:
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
    if span is not None:
        rec.update(trace_id=span.trace_id, span_id=span.span_id, parent_span_id=span.parent_span_id)
    if response_format := p["response_format"]:
        rec["response_format"] = response_format
        if rec["status"] == "ok":
            try:
                obj = json.loads(output)
            except (TypeError, json.JSONDecodeError):
                rec["json_valid"] = False
            else:
                rec["json_valid"] = _matches_response_schema(obj, response_format["json_schema"]["schema"])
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
    if span is not None:
        _end_call_span(span, rec)


def _gateway() -> str:
    """ZEUS_GATEWAY_URL: send every provider's calls through the Zeus Lab gateway (platform/), which holds
    the provider keys; this process then needs only ZEUS_GATEWAY_TOKEN."""
    return os.environ.get("ZEUS_GATEWAY_URL", "").rstrip("/")


def _base_url(pc: dict, provider: str) -> str:
    if _gateway() and not pc.get("mock"):
        return f"{_gateway()}/{provider}/v1"
    base = pc.get("base_url") or os.environ.get(pc.get("base_url_env") or "", "")
    if not base:
        raise RuntimeError(f"no base URL for provider '{provider}' (set {pc.get('base_url_env')} in .env)")
    return base.rstrip("/")


def _headers(pc: dict) -> dict:
    headers = {"Content-Type": "application/json", **(pc.get("headers") or {})}
    if _gateway():
        token = os.environ.get("ZEUS_GATEWAY_TOKEN", "")
        if not token:
            raise RuntimeError("ZEUS_GATEWAY_URL is set but ZEUS_GATEWAY_TOKEN is not (a token from zeus-lab token create)")
        headers["Authorization"] = "Bearer " + token
        return headers
    if pc.get("api_key_env"):
        key = os.environ.get(pc["api_key_env"], "")
        if key:
            headers[pc.get("auth_header", "Authorization")] = pc.get("auth_prefix", "Bearer ") + key
        elif not pc.get("api_key_optional"):
            raise RuntimeError(f"{pc['api_key_env']} is not set (put it in .env)")
    return headers


def _http(p: dict) -> tuple[str, dict]:
    pc, mc = p["pcfg"], p["mcfg"]
    base = _base_url(pc, p["provider"])
    headers = _headers(pc)
    if os.environ.get("ZEUS_RUN_ID"):          # set by the Zeus Lab worker: the gateway files the call under its run
        headers["X-Zeus-Run"] = os.environ["ZEUS_RUN_ID"]
        headers["X-Zeus-Stage"] = p["stage"]
    timeout = float(mc.get("timeout") or pc.get("timeout") or DEFAULT_TIMEOUT)
    body: dict[str, Any] = {"model": p["model_id"], "messages": p["messages"]}
    if p["temperature"] is not None:
        body["temperature"] = p["temperature"]
    if p["max_tokens"] is not None:
        body["max_tokens"] = p["max_tokens"]
    body.update(mc.get("extra_body") or {})
    if p["response_format"]:
        body["response_format"] = p["response_format"]
    url = base + "/chat/completions"
    for attempt in range(5):
        try:
            r = requests.post(url, json=body, headers=headers, timeout=timeout)
        except requests.Timeout:
            # do not resend a request the server may still be working on: it would only queue more
            raise RuntimeError(f"no answer within {timeout:.0f} s (raise 'timeout' in models.yaml)")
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
            hint = ""
            if r.status_code == 401:
                hint = f" (check {pc.get('api_key_env')} in .env)"
            elif r.status_code in (400, 404) and "model" in r.text.lower():
                hint = " (wrong model name? list the served names with zeus.list_models())"
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}{hint}")
        data = r.json()
        choice = (data.get("choices") or [{}])[0]
        msg = choice.get("message") or {}
        content = msg.get("content")
        finish = choice.get("finish_reason")
        if finish == "length":
            raise RuntimeError(f"answer cut off at max_tokens={p['max_tokens']} (finish_reason=length); "
                               "raise max_tokens for this model in models.yaml (reasoning models: 32768)")
        if content is None or not str(content).strip():
            thinking = msg.get("reasoning_content") or msg.get("reasoning")
            raise RuntimeError("empty answer" + (" (the model only reasoned: raise max_tokens)" if thinking else ""))
        return content, data.get("usage") or {}
    raise RuntimeError("unreachable")


# --- model registry: what does a provider serve right now? ------------------------------------

def list_models(provider: str = "bifrost", models=None) -> list[str]:
    """The model ids a provider serves right now (GET /v1/models). Use one as 'provider:<id>'."""
    from .config import load_dotenv, load_models
    load_dotenv()
    cfg = models if isinstance(models, dict) else load_models(models)
    pc = (cfg.get("providers") or {}).get(provider)
    if pc is None:
        raise KeyError(f"unknown provider '{provider}'")
    if pc.get("mock"):
        return sorted(m["model"] for m in (cfg.get("models") or {}).values() if m.get("provider") == provider)
    r = requests.get(_base_url(pc, provider) + "/models", headers=_headers(pc), timeout=30)
    if r.status_code >= 400:
        raise RuntimeError(f"{provider}: GET /models returned HTTP {r.status_code}: {r.text[:200]}")
    return sorted(str(m.get("id")) for m in r.json().get("data", []))


def check_models(names, models=None) -> "list[dict]":
    """Before a long run: is each model (short name or 'provider:id') served right now?
    Prints one line per model and returns the rows. Sends no chat request (costs nothing)."""
    from .config import load_dotenv, load_models
    load_dotenv()
    names = [names] if isinstance(names, str) else list(names)
    cfg = models.models if hasattr(models, "models") else (models if isinstance(models, dict) else load_models(models))
    served: dict[str, Any] = {}
    rows = []
    for n in names:
        try:
            m, pc = resolve_model(cfg, n)
        except KeyError as e:
            rows.append({"model": n, "model_id": None, "ok": False, "note": str(e).strip("'\"")})
            continue
        prov = m["provider"]
        if prov not in served:
            try:
                served[prov] = set(list_models(prov, cfg))
            except Exception as e:  # noqa: BLE001
                served[prov] = e
        s = served[prov]
        if isinstance(s, Exception):
            rows.append({"model": n, "model_id": m["model"], "ok": False, "note": f"{type(s).__name__}: {s}"[:200]})
        elif str(m["model"]) in s:
            rows.append({"model": n, "model_id": m["model"], "ok": True, "note": "served"})
        else:
            low = {x.lower(): x for x in s}
            near = [low[x] for x in difflib.get_close_matches(str(m["model"]).lower(), list(low), n=3, cutoff=0.6)]
            rows.append({"model": n, "model_id": m["model"], "ok": False,
                         "note": "NOT served" + (f"; similar: {', '.join(near)}" if near else "")})
    for r in rows:
        print(f"{'ok ' if r['ok'] else 'NO '} {r['model']:<28} {str(r['model_id']):<50} {r['note']}")
    return rows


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
                "description": _text(rng, 30, 50), "predicted_direction": hint.get("goal", "increase"),
                "predicted_effect": round(rng.uniform(0.1, 0.6), 2), "max_effect": round(rng.uniform(0.6, 1.5), 2),
                "effect_reasoning": _text(rng, 6, 12)}

    def expanded(i, score):
        return dict(idea(i), typicality_prob=score,
                    description=" ".join(f"{label}: {_text(rng, 8, 15)}"
                                         for label in ("Intuition", "Plan", "Ideal outcome")))

    # stages of the unified runner (zeus.unified)
    if stage == "unified_iteration":
        return json.dumps(dict(idea(1), predicted_direction=hint["goal"], description=
                               "Intuition: Address the feedback. Plan: Test the alternative. "
                               "Ideal outcome: Change the outcome."))
    if stage == "evidence_review":
        scores = {"theoretical_grounding": 4, "methodology": 4, "logical_consistency": 4}
        return json.dumps(dict(scores, strengths="The mechanism is testable.",
                               weaknesses="Clarify the comparison group.", ethical_compliance=True,
                               decision="keep", confidence=dict(scores, ethical_compliance=4, decision=4)))
    if stage == "pairwise_idea_review":
        return json.dumps({"reason": "Synthetic pairwise judgment.", "winner": rng.choice(["A", "B"])})
    if stage == "report_writing":
        return json.dumps({"research_idea_title": "Mock registered report " + key[:8],
                           "introduction_text": "This fictional study motivates a survey experiment.",
                           "theory_text": "We will test the proposed mechanism.",
                           "methods_text": "We will compare the intervention and control arms."})

    n = hint.get("n", 10)
    if stage in ("ideas", "ideas:propose_mechanisms"):
        audit = {"unexplored_gaps_and_speculation": ["Possible mock gap 1", "Possible mock gap 2", "Possible mock gap 3"],
                 "initial_titles_and_typicality": [f"Mock idea {i}: mock mechanism (0.05)" for i in range(1, n + 1)],
                 "overlap_and_cliche_revisions": []}
        if stage == "ideas":
            return json.dumps({"ideation_audit": audit, "ideas": [expanded(i, 0.05) for i in range(1, n + 1)]})
        return json.dumps({"ideation_audit": audit,
                           "candidates": [dict(candidate_id=i, title=f"Mock idea {key[:4]}-{i}",
                                               mechanism=_text(rng, 8, 15), intuition=_text(rng, 8, 15),
                                               typicality_prob=0.05) for i in range(1, n + 1)]})
    if stage == "idea_novelty":
        return json.dumps({"duplicates": []})
    if stage.startswith("ideas:"):
        scores = hint.get("candidate_typicalities", {i: 0.05 for i in range(1, n + 1)})
        return json.dumps({"ideas": [dict(expanded(i, score), candidate_id=i) for i, score in scores.items()]})
    if stage == "idea_iteration":
        return json.dumps(idea(1))
    if stage == "treatment_ethics":
        return json.dumps({"ethics_concern": False})
    if stage in ("idea_review", "treatment_review"):
        overall = rng.randint(2, 9)
        r = {"summary": _text(rng, 10, 20), "strengths": _text(rng, 5, 10),
             "weaknesses": _text(rng, 5, 10), "overall": overall,
             "confidence": rng.randint(2, 5), "ethics_concern": rng.random() < 0.03,
             "ethics_notes": "", "decision": "accept" if overall >= 5 else "reject"}
        fields = (["originality", "quality", "promise", "soundness", "contribution", "testability"]
                  if stage == "idea_review" else
                  ["alignment", "external_validity", "internal_validity", "originality",
                   "contribution", "soundness"])
        r.update({f: rng.randint(1, 4) for f in fields})
        if stage == "treatment_review":       # the pairwise answer of prompts/treatment_review.txt
            r["winner_mechanism"] = rng.choice(["A", "B", "tie"])
            r["winner_purity"] = rng.choice(["A", "B", "tie"])
            r["winner"] = r["winner_purity"] if r["winner_purity"] != "tie" else r["winner_mechanism"]  # purity first
            r["reason"] = _text(rng, 10, 20)
        return "Here is my review:\n```json\n" + json.dumps(r) + "\n```"
    if stage == "ideas_review":
        t_score = rng.randint(1, 5)
        m_score = rng.randint(1, 5)
        l_score = rng.randint(1, 5)
        ethical = rng.random() >= 0.05
        keep = ethical and ((t_score + m_score + l_score) / 3.0) >= 3.0
        payload = {
            "strengths": _text(rng, 8, 14),
            "weaknesses": _text(rng, 8, 14),
            "theoretical_grounding": t_score,
            "methodology": m_score,
            "logical_consistency": l_score,
            "ethical_compliance": ethical,
            "decision": "keep" if keep else "reject",
            "confidence": {
                "theoretical_grounding": rng.randint(2, 5),
                "methodology": rng.randint(2, 5),
                "logical_consistency": rng.randint(2, 5),
                "ethical_compliance": rng.randint(2, 5),
                "decision": rng.randint(2, 5),
            },
        }
        compare_refs = hint.get("compare_refs") or []
        if compare_refs:
            payload["comparisons"] = [
                {
                    "compared_to_title": str(ref.get("title", "")),
                    "compared_to_id": str(ref.get("idea_id", "")),
                    "strengths": [_text(rng, 4, 8), _text(rng, 4, 8)],
                    "weaknesses": [_text(rng, 4, 8), _text(rng, 4, 8)],
                }
                for ref in compare_refs
            ]
        return json.dumps(payload)
    if stage == "ethical_prescreening":
        ok = rng.random() >= 0.15
        return json.dumps({
            "reasoning": _text(rng, 10, 18),
            "violated_principles": [] if ok else ["No deception or coercion"],
            "ethical_pass": ok,
            "confidence": rng.randint(3, 5),
        })
    if stage == "treatments":
        return json.dumps({"treatments": [{"text": _text(rng, lo, hi)} for _ in range(hint.get("n", 3))]})
    if stage == "placebo":
        return json.dumps({"text": _text(rng, lo, hi)})
    if stage == "respondent":
        return str(rng.randint(1, hint.get("n_options", 4)))
    return "mock"
