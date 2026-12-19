"""Structured (JSON) answers from a language model. Port of R/llm.R.

Endpoints, first match wins (credentials are never printed):
  1. LLM_LINK / LLM_KEY_FILE (or LLM_KEY) / LLM_MODEL for one run;
  2. ZEUS_LITERATURE_BASE_URL / ZEUS_LITERATURE_API_KEY / ZEUS_LITERATURE_MODEL (Zeus's .env names);
  3. link= key= model= in .env of the work folder, as in the R workflow.
Fallbacks and an embedding endpoint come from llm_endpoints.json in the work folder (key files are
named there, never keys). Not ported: the Anthropic Messages path of R (use an OpenAI-compatible
endpoint, or the Zeus Lab gateway, for Claude).

Every request, answered or failed, is written to <output>/calls.jsonl (the R workflow keeps no log of
its model calls), and LLM_MOCK=1 gives placeholder answers of the schema's shape with no request.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from . import s2, util
from .util import message

DEFAULT_MODEL = "glm-5.3"
QUOTA_PAUSE_MIN = 10


class LLMError(RuntimeError):
    pass


def _read_env(path) -> dict:
    p = Path(path)
    if not p.is_file():
        return {}
    out = {}
    for line in p.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            out[k.strip()] = re.sub(r"[\"']", "", v).strip()
    return out


class Endpoints:
    """The configured endpoints, read once per work folder."""

    def __init__(self, folder="."):
        folder = Path(folder)
        e = _read_env(folder / ".env")
        link, k, model = e.get("link", ""), e.get("key", ""), e.get("model")
        if util.env("ZEUS_LITERATURE_BASE_URL"):
            link, k = util.env("ZEUS_LITERATURE_BASE_URL"), util.env("ZEUS_LITERATURE_API_KEY")
            model = util.env("ZEUS_LITERATURE_MODEL") or model
        if util.env("LLM_LINK"):
            link = util.env("LLM_LINK")
            k = util.read_key_file(util.env("LLM_KEY_FILE")) if util.env("LLM_KEY_FILE") else util.env("LLM_KEY")
            model = util.env("LLM_MODEL") or model
        if k.startswith("EXAMPLE-"):
            raise LLMError(".env still holds the example key: replace key= with your own API key.")
        self.list: list[dict] = []
        self.embed = None
        self.parallel = max(1, int(util.env("LLM_PARALLEL") or e.get("parallel") or 3))
        if link and k:
            self.list.append(dict(link=link, key=k, model=model or DEFAULT_MODEL,
                                  json_mode=util.env("LLM_JSON_MODE", e.get("json_mode", "schema"))))
        cfg_file = folder / "llm_endpoints.json"
        if cfg_file.exists():
            try:
                cfg = json.loads(cfg_file.read_text())
            except ValueError as err:
                message("Note: llm_endpoints.json could not be read: ", err)
                cfg = {}
            if self.list and util.env("LLM_FALLBACKS", "1") != "0":
                for f in cfg.get("fallbacks") or []:
                    fk = util.read_key_file(folder / f.get("key_file", "")) if f.get("key_file") else ""
                    dup = any(x["link"] == f.get("link") and x["model"] == f.get("model") for x in self.list)
                    if fk and not fk.startswith("EXAMPLE-") and not dup and f.get("link") and f.get("model"):
                        self.list.append(dict(link=f["link"], key=fk, model=f["model"], json_mode=f.get("json_mode", "schema")))
            order = cfg.get("order") or []
            if order and len(self.list) > 1 and not util.env("LLM_LINK"):
                pos = {m: i for i, m in enumerate(order)}
                self.list.sort(key=lambda x: pos.get(x["model"], len(order)))
            if cfg.get("embeddings"):
                ek = util.read_key_file(folder / cfg["embeddings"].get("key_file", ""))
                if ek:
                    self.embed = dict(link=cfg["embeddings"]["link"], key=ek, model=cfg["embeddings"]["model"])
        self.model = self.list[0]["model"] if self.list else ("mock" if util.mock() else DEFAULT_MODEL)
        self.health = None
        self.lock = threading.Lock()
        self.used: dict[str, int] = {}
        self.cooldown: dict[str, float] = {}
        self.quota: dict[str, float] = {}
        self.log_file: Path | None = None


EP: Endpoints | None = None


def setup(folder=".", log_file=None) -> Endpoints:
    global EP
    EP = Endpoints(folder)
    EP.log_file = Path(log_file) if log_file else None
    return EP


def ep() -> Endpoints:
    return EP or setup(s2.FOLDER)


def model_name() -> str:
    return ep().model


def models_used() -> str:
    e = ep()
    if not e.used:
        return e.model
    return ", ".join(f"{m} ({n} requests)" for m, n in sorted(e.used.items(), key=lambda kv: -kv[1]))


# ------------------------------------------------------------------ schema helpers
def str_array(desc: str) -> dict:
    return dict(type="array", items=dict(type="string"), description=desc)


def obj_schema(props: dict) -> dict:
    return dict(type="object", properties=props, required=list(props), additionalProperties=False)


def fix_field_names(x, schema):
    """A missing field is taken from one whose name differs only in case, spaces or punctuation."""
    if schema.get("type") == "array":
        if isinstance(x, list) and (schema.get("items") or {}).get("type") == "object":
            return [fix_field_names(i, schema["items"]) for i in x]
        return x
    if schema.get("type") != "object" or not isinstance(x, dict):
        return x
    plain = lambda n: re.sub(r"[^a-z0-9]", "", n.lower())          # noqa: E731
    want = list((schema.get("properties") or {}).keys())
    for w in [w for w in want if w not in x]:
        cand = [n for n in x if plain(n) == plain(w) and n not in want]
        if len(cand) == 1:
            x[w] = x.pop(cand[0])
    for w in want:
        if w in x and isinstance(x[w], (dict, list)):
            x[w] = fix_field_names(x[w], schema["properties"][w])
    return x


# ------------------------------------------------------------------ mock answers
def mock_json(prompt: str, schema: dict):
    """An object of the schema's shape with placeholder values; ids named 'paperId: ...' in the prompt are
    echoed so that per-study answers match the studies asked about."""
    ids = re.findall(r"(?<=paperId: )\S+", prompt)
    counter = [0]

    def fill(sc, key=""):
        if sc.get("enum"):
            return sc["enum"][0]
        t = sc.get("type", "string")
        if t == "object":
            return {n: fill(v, n) for n, v in (sc.get("properties") or {}).items()}
        if t == "array":
            items = sc.get("items") or {}
            n = len(ids) if "paperId" in (items.get("properties") or {}) and ids else 2
            out = []
            for i in range(1, n + 1):
                counter[0] = i
                out.append(fill(items))
            return out
        if t == "integer":
            return 1
        if t == "number":
            return 1
        if t == "boolean":
            return True
        if key == "paperId" and ids:
            return ids[min(max(counter[0], 1), len(ids)) - 1]
        return f"mock {key} {counter[0]}"
    return fill(schema)


# ------------------------------------------------------------------ requests
def _log(rec: dict) -> None:
    e = ep()
    if e.log_file is None:
        return
    with e.lock:
        e.log_file.parent.mkdir(parents=True, exist_ok=True)
        with open(e.log_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _wait_cooldown(server: str, seconds: float | None = None) -> None:
    e = ep()
    with e.lock:
        if seconds is not None:
            e.cooldown[server] = max(e.cooldown.get(server, 0), time.time() + seconds)
        until = e.cooldown.get(server, 0)
    while time.time() < until:
        time.sleep(min(until - time.time(), 5))


def _post(url: str, body: dict, key: str, stream: bool) -> dict:
    util.rate_gate("llm_" + re.sub(r"[^A-Za-z0-9]", "", re.sub(r"^https?://([^/]+).*", r"\1", url)))
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    stall = float(util.env("LLM_STALL", "180"))
    total = float(util.env("LLM_TIMEOUT", "900"))
    t0 = time.time()
    r = requests.post(url, json=body, headers=headers, timeout=(30, stall), stream=stream)
    ra = r.headers.get("retry-after")
    if r.status_code != 200:
        return dict(status=r.status_code, error_text=r.text, retry_after=float(ra) if ra and ra.isdigit() else None)
    if not stream or "text/event-stream" not in r.headers.get("content-type", ""):
        ch = r.json()["choices"][0]
        return dict(status=200, content=(ch.get("message") or {}).get("content") or "", finish_reason=ch.get("finish_reason"),
                    usage=r.json().get("usage"))
    parts, finish, usage = [], None, None
    for line in r.iter_lines(decode_unicode=True):
        if time.time() - t0 > total:
            r.close()
            raise LLMError("too slow: no complete answer within the time limit")
        line = (line or "").strip()
        if not line.startswith("data:"):
            continue
        d = line[5:].strip()
        if not d or d == "[DONE]":
            continue
        try:
            j = json.loads(d)
        except ValueError:
            continue
        usage = j.get("usage") or usage
        if not j.get("choices"):
            continue
        ch = j["choices"][0]
        if (ch.get("delta") or {}).get("content"):
            parts.append(ch["delta"]["content"])
        if ch.get("finish_reason"):
            finish = ch["finish_reason"]
    return dict(status=200, content="".join(parts), finish_reason=finish, usage=usage)


def _json_ep(e: dict, prompt: str, schema: dict, system=None, tries=3, effort=None):
    base = re.sub(r"/chat/completions/?$", "", e["link"]).rstrip("/")
    msgs = ([dict(role="system", content=system)] if system else []) + [dict(role="user", content=prompt)]
    prompt_mode = e.get("json_mode") == "prompt"
    if prompt_mode:
        msgs[-1]["content"] = (prompt + "\n\nAnswer with only a JSON object that matches this JSON schema, with every required "
                               "field, no other text:\n" + json.dumps(schema))
    body = dict(model=e["model"], messages=msgs, temperature=0)
    if not prompt_mode:
        body["response_format"] = dict(type="json_schema", json_schema=dict(name="output", strict=True, schema=schema))
    lv = util.env("LLM_EFFORT", "low")
    always = (effort or "").startswith("always_")
    eff = effort.replace("always_", "") if always else (effort if lv == "auto" else lv)
    if eff:
        body["reasoning_effort"] = eff
    stream = util.env("LLM_STREAM", "1") != "0"
    if stream:
        body["stream"] = True
    json_retry, attempt = False, 0
    while attempt < tries:
        attempt += 1
        _wait_cooldown(base)
        t0 = time.time()
        try:
            r = _post(base + "/chat/completions", body, e["key"], stream)
        except LLMError:
            raise
        except Exception as err:            # noqa: BLE001
            r = dict(status=None, error_text=str(err))
        rec = dict(time=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), model=e["model"], link_host=re.sub(r"^https?://([^/]+).*", r"\1", base),
                   prompt_sha=hashlib.sha256(prompt.encode()).hexdigest()[:16], status=r.get("status"),
                   latency_s=round(time.time() - t0, 3), usage=r.get("usage"), effort=body.get("reasoning_effort"))
        txt = r.get("error_text") or ""
        if r.get("status") in (402, 403, 429) and len(ep().list) > 1 and re.search(
                r"usage limit|quota|credit|balance|billing|insufficient", txt, re.I):
            ep().quota[e["link"] + e["model"]] = time.time() + QUOTA_PAUSE_MIN * 60
            _log(dict(rec, error="quota"))
            raise LLMError("usage limit of the plan reached")
        if r.get("status") is None or r["status"] in (429, 500, 502, 503, 504):
            _log(dict(rec, error=txt[:300]))
            if attempt == tries:
                break
            wait = r.get("retry_after") or (10, 20)[min(attempt, 2) - 1]
            message(f"  (server busy or request stalled: {(txt if r.get('status') is None else 'HTTP ' + str(r['status']))[:60]}; "
                    f"all requests pause {wait:.0f} s, then retry)")
            _wait_cooldown(base, wait)
            continue
        if r["status"] in (400, 422) and "reasoning_effort" in body and re.search(r"reasoning|effort|thinking", txt, re.I):
            message(f"  ({e['model']} does not accept the effort setting; asking without it)")
            body.pop("reasoning_effort")
            attempt -= 1
            continue
        if r["status"] != 200:
            _log(dict(rec, error=txt[:300]))
            raise LLMError(f"LLM endpoint HTTP {r['status']}: {txt[:300]}")
        if r.get("finish_reason") == "length":
            _log(dict(rec, error="cut off"))
            raise LLMError("The model's answer was cut off (length limit).")
        content = r["content"]
        if prompt_mode:
            content = re.sub(r"[^}]*$", "", re.sub(r"^[^{]*", "", content))
        try:
            out = json.loads(content)
        except ValueError:
            out = None
        if out is not None:
            out = fix_field_names(out, schema)
        lacks = [f for f in schema.get("required", []) if not isinstance(out, dict) or f not in out] if out is not None else []
        if out is not None and not lacks:
            _log(dict(rec, output=content))
            return out
        why = "was not valid JSON" if out is None else "lacked " + ", ".join(lacks)
        _log(dict(rec, error="answer " + why, output=content[:2000]))
        if json_retry:
            raise LLMError(f"The model's answer {why} (asked twice).")
        json_retry, attempt = True, attempt - 1
        message(f"  (answer {why}; asking again)")
    raise LLMError(f"{e['model']} did not answer after {tries} attempts (busy or unreachable).")


def _order() -> list[dict]:
    e = ep()
    if e.health is None:
        return e.list
    return [x for x, ok in zip(e.list, e.health) if ok] + [x for x, ok in zip(e.list, e.health) if not ok]


def health_check():
    e = ep()
    if not e.list or util.mock() or e.health is not None:
        return e.health
    old = {k: os.environ.get(k) for k in ("LLM_STALL", "LLM_TIMEOUT")}
    os.environ.update(LLM_STALL="30", LLM_TIMEOUT="60")
    ok = []
    for x in e.list:
        t0 = time.time()
        try:
            _json_ep(x, "Reply with the word ok.", obj_schema(dict(a=dict(type="string"))), tries=1)
            good = True
        except Exception:                   # noqa: BLE001
            good = False
        message(f"  model {x['model']}: " + (f"answers ({time.time() - t0:.0f} s)" if good else "no answer; kept as a last resort"))
        ok.append(good)
    for k, v in old.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v
    e.health = ok
    return ok


def llm_json(prompt: str, schema: dict, system: str | None = None, effort: str = "high"):
    """One request; the parsed JSON object that matches `schema`. The model that answered is in last_model()."""
    if util.mock():
        _note_model("mock")
        out = mock_json(prompt, schema)
        _log(dict(time=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), model="mock",
                  prompt_sha=hashlib.sha256(prompt.encode()).hexdigest()[:16], status=200, latency_s=0, effort=effort, output=json.dumps(out)[:2000]))
        return out
    eps = _order()
    if not eps:
        raise LLMError("No language model configured. Put link= and key= (OpenAI-compatible) in .env, or set "
                       "ZEUS_LITERATURE_BASE_URL and ZEUS_LITERATURE_API_KEY.")
    last = None
    for i, x in enumerate(eps):
        if i < len(eps) - 1 and ep().quota.get(x["link"] + x["model"], 0) > time.time():
            continue
        try:
            out = _json_ep(x, prompt, schema, system, tries=2 if len(eps) > 1 else 3, effort=effort)
        except Exception as err:            # noqa: BLE001
            last = str(err)
            if i < len(eps) - 1:
                message(f"  ({x['model']} failed: {last[:70]}; trying {eps[i + 1]['model']})")
            continue
        _note_model(x["model"])
        return out
    raise LLMError("No model endpoint gave a usable answer: " + str(last))


_local = threading.local()


def _note_model(m: str) -> None:
    e = ep()
    with e.lock:
        e.used[m] = e.used.get(m, 0) + 1
    _local.model = m


def last_model() -> str:
    return getattr(_local, "model", model_name())


def _same(a, b) -> bool:
    return json.dumps(a, default=str) == json.dumps(b, default=str)


def generate_cached(path, based_on, prompt, schema, system=None, effort="high"):
    """The cached answer if it was made from the same `based_on`, else ask the model and write the file."""
    path = Path(path)
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if _same(old.get("based_on"), json.loads(json.dumps(based_on, default=str))):
            message(f"  Using generated content in {path} (delete it to regenerate)")
            return old["generated"]
        message(f"  Inputs changed since {path} was generated; regenerating")
    message(f"  Asking the language model ({model_name()}) to generate {path.name}")
    gen = llm_json(prompt, schema, system, effort=effort)
    path.write_text(json.dumps(dict(note="Generated by a language model from 'based_on'. You may edit 'generated' by hand; it is "
                                         "reused until 'based_on' changes.",
                                    model=last_model(), generated_at=dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
                                    based_on=based_on, generated=gen), indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return gen


def llm_map(items, f):
    """f applied to each item in parallel threads (LLM_PARALLEL, parallel= in .env, else 3). A failed item
    gives None with a message, so one bad request does not stop the others."""
    items = list(items)
    if not items:
        return []

    def safe(x):
        try:
            return f(x)
        except Exception as err:            # noqa: BLE001
            message("  request failed: ", err)
            return None
    with ThreadPoolExecutor(min(ep().parallel, len(items))) as ex:
        return list(ex.map(safe, items))


def embed(texts: list[str]):
    """Embeddings from the configured endpoint (llm_endpoints.json 'embeddings'), or None."""
    e = ep().embed
    if e is None or util.mock():
        return None
    out = []
    for k in range(0, len(texts), 100):
        r = requests.post(e["link"].rstrip("/") + "/embeddings", json=dict(model=e["model"], input=texts[k:k + 100]),
                          headers={"Authorization": f"Bearer {e['key']}"}, timeout=120)
        r.raise_for_status()
        out += [d["embedding"] for d in sorted(r.json()["data"], key=lambda d: d["index"])]
    return out
