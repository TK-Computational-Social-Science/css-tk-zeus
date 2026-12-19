"""Agent-level tracing: who did what, inside what, and from which inputs, in spans.jsonl.

A run folder is one trace. Every piece of work in it is a span with a parent: the invocation of a
runner, a stage, a step, an agent (one role doing one job: "reviewer#2 reviews idea 7"), a tool call,
and the model calls under them. Besides the parent, a span names the entities it read and produced
(`reads`, `produces`: "idea:7", "review:7:r2"). The platform joins the two into a dataflow graph:
span A produced what span B read.

One line of spans.jsonl is written when a span ends:

    {"trace_id": 32 hex, "span_id": 16 hex, "parent_span_id": 16 hex or null, "name": ..., "kind": ...,
     "start": ISO time, "end": ISO time, "status": "ok" | "error" | ..., "error": text or null,
     "attributes": {...}, "reads": [...], "produces": [...]}

Ids and attribute names follow OpenTelemetry (W3C trace ids, the GenAI semantic conventions:
gen_ai.operation.name, gen_ai.agent.name, gen_ai.request.model, gen_ai.usage.input_tokens), so the
same spans can be sent to Langfuse or any other OTLP collector later. Zeus-specific attributes start
with "zeus.". Prompts and answers are not copied here: an llm span names its line in calls.jsonl.

Use:

    from zeus import trace
    with trace.agent(run, "reviewer", name="reviewer#2", model="gpt-x", reads=["idea:7"]) as a:
        rec = chat(run, ...)                       # an llm span under the agent span
        a.produces("review:7:r2")

The current span travels in a context variable; zeus.llm hands it to its worker threads. Tracing
never stops a run: a span that cannot be written is dropped with a warning. ZEUS_TRACE=0 turns it off.
"""
from __future__ import annotations

import contextlib
import contextvars
import datetime as _dt
import hashlib
import json
import os
import sys
import threading
from pathlib import Path
from typing import Iterable, Iterator

SPANS_FILE = "spans.jsonl"
KINDS = ("invocation", "stage", "step", "agent", "tool", "llm")

_current: contextvars.ContextVar["Span | None"] = contextvars.ContextVar("zeus_trace_span", default=None)


def _now() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)


def _iso(t: _dt.datetime) -> str:
    return t.isoformat(timespec="milliseconds")


def _new_id(nbytes: int) -> str:
    return os.urandom(nbytes).hex()


def enabled() -> bool:
    return os.environ.get("ZEUS_TRACE", "1").strip().lower() not in {"0", "false", "no", "off"}


def prompt_sha(text) -> str:
    """A short hash of a prompt template or message list: the same agent configuration, the same hash."""
    if not isinstance(text, str):
        text = json.dumps(text, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


class Tracer:
    """The spans.jsonl of one run folder. The trace id is kept across resumes: it is read back from
    the first span already in the file."""

    def __init__(self, directory: str | Path):
        self.path = Path(directory) / SPANS_FILE
        self.lock = threading.Lock()
        self.trace_id = self._existing_trace_id() or _new_id(16)

    def _existing_trace_id(self) -> str | None:
        try:
            with self.path.open(encoding="utf-8") as f:
                for line in f:
                    try:
                        tid = json.loads(line).get("trace_id")
                    except json.JSONDecodeError:
                        continue
                    if isinstance(tid, str) and len(tid) == 32:
                        return tid
        except OSError:
            pass
        return None

    def start(self, name: str, kind: str, parent: "Span | None" = None, attributes: dict | None = None,
              reads: Iterable[str] = (), start: _dt.datetime | None = None) -> "Span":
        """A span that the caller ends. Its parent is the current span of this trace unless given."""
        if kind not in KINDS:
            raise ValueError(f"unknown span kind {kind!r}; one of {', '.join(KINDS)}")
        if parent is None:
            cur = _current.get()
            parent = cur if cur is not None and cur.tracer is self else None
        return Span(self, name, kind, parent.span_id if parent else None, attributes, reads, start)

    @contextlib.contextmanager
    def span(self, name: str, kind: str, attributes: dict | None = None,
             reads: Iterable[str] = ()) -> Iterator["Span"]:
        """A span around a block: current inside it, ended when it leaves (status error on an exception)."""
        s = self.start(name, kind, attributes=attributes, reads=reads)
        token = _current.set(s)
        try:
            yield s
        except BaseException as e:
            s.end("error", f"{type(e).__name__}: {e}")
            raise
        else:
            s.end()
        finally:
            _current.reset(token)

    def write(self, record: dict) -> None:
        try:
            line = json.dumps(record, ensure_ascii=False, default=str)
            with self.lock, self.path.open("a", encoding="utf-8") as f:
                f.write(line + "\n")
        except (OSError, TypeError, ValueError) as e:
            print(f"[trace] span {record.get('name')!r} not written: {e}", file=sys.stderr)


class Span:
    def __init__(self, tracer: Tracer, name: str, kind: str, parent_span_id: str | None,
                 attributes: dict | None, reads: Iterable[str], start: _dt.datetime | None):
        self.tracer = tracer
        self.name = name
        self.kind = kind
        self.span_id = _new_id(8)
        self.parent_span_id = parent_span_id
        self.attributes = dict(attributes or {})
        self.reads = list(reads)
        self.produced: list[str] = []
        self.started = start or _now()
        self.ended = False

    @property
    def trace_id(self) -> str:
        return self.tracer.trace_id

    def traceparent(self) -> str:
        """The W3C Trace Context header value that makes a remote call a child of this span."""
        return f"00-{self.trace_id}-{self.span_id}-01"

    def set(self, **attributes) -> "Span":
        self.attributes.update({k.replace("__", "."): v for k, v in attributes.items()})
        return self

    def read(self, *entities: str) -> "Span":
        self.reads.extend(e for e in entities if e not in self.reads)
        return self

    def produces(self, *entities: str) -> "Span":
        self.produced.extend(e for e in entities if e not in self.produced)
        return self

    def end(self, status: str = "ok", error: str | None = None, end: _dt.datetime | None = None) -> None:
        if self.ended:
            return
        self.ended = True
        self.tracer.write({
            "trace_id": self.trace_id, "span_id": self.span_id, "parent_span_id": self.parent_span_id,
            "name": self.name, "kind": self.kind, "start": _iso(self.started), "end": _iso(end or _now()),
            "status": status, "error": error, "attributes": self.attributes,
            "reads": self.reads, "produces": self.produced,
        })


class _NullSpan:
    """What the helpers yield when tracing is off: every method does nothing."""
    span_id = parent_span_id = trace_id = None
    attributes: dict = {}

    def traceparent(self):
        return None

    def set(self, **_):
        return self

    def read(self, *_):
        return self

    def produces(self, *_):
        return self

    def end(self, *_, **__):
        pass


NULL_SPAN = _NullSpan()


def tracer(run) -> Tracer | None:
    """The run's tracer, made on first use (a Run, or anything with a `dir`). None when tracing is off."""
    if not enabled() or run is None or getattr(run, "dir", None) is None:
        return None
    t = run.__dict__.get("_tracer")
    if t is None or t.path.parent != Path(run.dir):
        t = Tracer(run.dir)
        run.__dict__["_tracer"] = t
    return t


def current():
    """The current span, or None."""
    return _current.get()


@contextlib.contextmanager
def _block(run, name, kind, attributes=None, reads=()):
    t = tracer(run)
    if t is None:
        yield NULL_SPAN
        return
    with t.span(name, kind, attributes={k: v for k, v in (attributes or {}).items() if v is not None},
                reads=reads) as s:
        yield s


def stage(run, name: str, **attributes):
    """A stage of a pipeline (zeus-run's setup ... analysis)."""
    return _block(run, name, "stage", dict(attributes, **{"zeus.stage": name}))


def step(run, name: str, reads: Iterable[str] = (), **attributes):
    """A piece of code that is not an agent: drawing the sample, a gate, an analysis."""
    return _block(run, name, "step", attributes, reads)


def agent_attributes(role: str, name: str | None = None, model: str | None = None, prompt=None,
                     persona_template: str | None = None, round: int | None = None, group_key: str | None = None,
                     produces=None, **extra) -> dict:
    """The attributes of an agent span. The agent is its role plus its configuration (model, prompt
    template, persona template); a concrete persona is an entity it reads, not part of the agent."""
    attrs = {
        "gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": name or role, "zeus.agent.role": role,
        "gen_ai.request.model": model, "zeus.agent.prompt_sha": prompt_sha(prompt) if prompt is not None else None,
        "zeus.agent.persona_template": persona_template, "zeus.round": round, "zeus.group_key": group_key,
    }
    attrs.update(extra)
    return {k: v for k, v in attrs.items() if v is not None}


def agent(run, role: str, name: str | None = None, model: str | None = None, prompt=None,
          persona_template: str | None = None, reads: Iterable = (), **attributes):
    """One agent doing one job, around a block. For a batch of calls, give each job of zeus.llm.chat_many
    an `agent` dict instead (role, name, reads, produces, round, group_key): each call then gets its own
    agent span."""
    attrs = agent_attributes(role, name, model, prompt, persona_template, **attributes)
    return _block(run, name or role, "agent", attrs, reads)


def link(run, call_id: str | None, *entities: str) -> None:
    """Record that the agent behind a logged call produced these entities, once their ids are known
    (an idea gets its id after the answer is parsed). The importer adds them to the agent span whose
    call has this call_id."""
    t = tracer(run)
    if t is None or not call_id or not entities:
        return
    t.write({"kind": "link", "trace_id": t.trace_id, "call_id": str(call_id), "produces": list(entities)})


def link_rows(run, rows, kind: str, *id_columns: str) -> None:
    """link() for a table of produced rows that carry call_id: entity key = kind:id1[:id2...]."""
    if tracer(run) is None or rows is None or len(rows) == 0:
        return
    records = rows.to_dict("records") if hasattr(rows, "to_dict") else list(rows)
    by_call: dict[str, list[str]] = {}
    for r in records:
        cid = r.get("call_id")
        if cid is None or cid != cid or not all(r.get(c) is not None for c in id_columns):
            continue
        by_call.setdefault(str(cid), []).append(":".join([kind, *(str(r[c]) for c in id_columns)]))
    for cid, keys in by_call.items():
        link(run, cid, *dict.fromkeys(keys))


def tool(run, name: str, reads: Iterable[str] = (), **attributes):
    """A tool an agent uses: a literature search, a scorer, a novelty index."""
    attrs = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name}
    attrs.update(attributes)
    return _block(run, name, "tool", attrs, reads)


class StageClock:
    """Stage spans for a runner whose stages follow each other in straight-line code (zeus-run):
    begin("ideas") ends the open stage and opens the next; end(status) closes the open one.
    Every stage span hangs under one invocation span, which close() ends."""

    def __init__(self, run, name: str, **attributes):
        self.t = tracer(run)
        self.root = self.t.start(name, "invocation", attributes=attributes) if self.t else None
        self.open: Span | None = None
        self._token = _current.set(self.root) if self.root else None
        self._stage_token = None

    def begin(self, stage_name: str) -> str:
        if self.t is not None:
            self.end()
            self.open = self.t.start(stage_name, "stage", parent=self.root, attributes={"zeus.stage": stage_name})
            self._stage_token = _current.set(self.open)
        return stage_name

    def end(self, status: str = "ok", error: str | None = None) -> None:
        if self.open is not None:
            self.open.end(status, error)
            self.open = None
            if self._stage_token is not None:
                _current.reset(self._stage_token)
                self._stage_token = None

    def finish(self, stage_name: str, status: str, error: str | None = None) -> None:
        """End a stage with the runner's own status word (complete, partial, failed, no_design ...),
        kept as zeus.stage_status. A stage that was never begun (skipped: no eligible ideas) gets a
        zero-length span, so that the graph shows every stage the manifest names."""
        if self.t is None:
            return
        if self.open is None or self.open.name != stage_name:
            self.begin(stage_name)
        self.open.set(**{"zeus.stage_status": status})
        self.end("error" if error is not None else "ok", error)

    def close(self, status: str = "ok", error: str | None = None) -> None:
        self.end(status, error)
        if self.root is not None:
            self.root.end(status, error)
            _current.reset(self._token)
            self.root = None
