"""Agent tracing in the store: spans.jsonl imported into span, agent, entity and span_input, and the
dataflow between agents at GET /api/runs/{run}/dataflow."""
from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from zeus_lab import importer
from zeus_lab import schema as s
from zeus_lab.api import create_app

TRACE = "4bf92f3577b34da6a3ce929d0e0e4736"


def span(sid, kind, name, parent=None, start="2026-12-19T10:00:00.000+00:00", end="2026-12-19T10:00:01.000+00:00",
         status="ok", attributes=None, reads=(), produces=()):
    return {"trace_id": TRACE, "span_id": sid, "parent_span_id": parent, "name": name, "kind": kind,
            "start": start, "end": end, "status": status, "error": None, "attributes": attributes or {},
            "reads": list(reads), "produces": list(produces)}


def reviewer(sid, rep):
    return span(sid, "agent", "reviewer", "00000000000000b2",
                attributes={"zeus.agent.role": "reviewer", "gen_ai.agent.name": "reviewer",
                            "gen_ai.request.model": "mock-b", "zeus.group_key": "idea:1"},
                reads=[{"entity": "idea:1", "role": "subject"}], produces=[f"review:1:mock-b:{rep}"])


@pytest.fixture
def traced(tmp_path, engine):
    folder = tmp_path / "runs" / "traced"
    folder.mkdir(parents=True)
    spans = [
        span("00000000000000a0", "invocation", "zeus-run"),
        span("00000000000000b1", "stage", "ideas", "00000000000000a0", attributes={"zeus.stage": "ideas"}),
        span("00000000000000b2", "stage", "review", "00000000000000a0", attributes={"zeus.stage": "review"}),
        span("00000000000000c1", "agent", "ideator", "00000000000000b1",
             attributes={"zeus.agent.role": "ideator", "gen_ai.request.model": "mock-a"}),
        span("00000000000000d1", "llm", "chat mock-a", "00000000000000c1", attributes={"zeus.call_id": "c1"}),
        reviewer("00000000000000c2", 1),
        span("00000000000000d2", "llm", "chat mock-b", "00000000000000c2", status="error",
             attributes={"zeus.call_id": "c2"}),
        reviewer("00000000000000c3", 2),
        span("00000000000000d3", "llm", "chat mock-b", "00000000000000c3",
             attributes={"zeus.call_id": "c3", "zeus.cache_hit": True}),
        {"kind": "link", "trace_id": TRACE, "call_id": "c1", "produces": ["idea:1"]},
    ]
    (folder / "spans.jsonl").write_text("".join(json.dumps(x) + "\n" for x in spans))
    calls = [
        dict(call_id="c1", cache_key="k1", time="2026-12-19T10:00:01+00:00", stage="ideas", model="mock-a",
             provider="mock", model_id="a", status="ok", latency_s=1.0, prompt_tokens=10, completion_tokens=5,
             span_id="00000000000000d1", parent_span_id="00000000000000c1", trace_id=TRACE),
        dict(call_id="c2", cache_key="k2", time="2026-12-19T10:00:01+00:00", stage="idea_review",
             model="mock-b", provider="mock", model_id="b", status="error", error="TimeoutError", latency_s=1.0,
             span_id="00000000000000d2", parent_span_id="00000000000000c2", trace_id=TRACE),
    ]
    (folder / "calls.jsonl").write_text("".join(json.dumps(x) + "\n" for x in calls))
    summary = importer.import_run(engine, folder, contracts=False)
    return TestClient(create_app(engine, roots=[folder.parent])), engine, summary


def test_the_trace_fills_agents_entities_and_inputs(traced):
    _, engine, summary = traced
    assert summary["agents"] == 2 and summary["entities"] == 3
    with engine.connect() as conn:
        kinds = sorted(r.kind for r in conn.execute(select(s.span.c.kind).where(s.span.c.kind != "module")))
        idea = conn.execute(select(s.entity).where(s.entity.c.key == "idea:1")).one()
        ideator = conn.execute(select(s.span).where(s.span.c.name == "ideator")).one()
        inputs = conn.execute(select(s.span_input)).all()
        c1 = conn.execute(select(s.span).join(s.llm_call, s.llm_call.c.span_id == s.span.c.id)
                          .where(s.llm_call.c.call_id == "c1")).one()
    assert kinds == ["agent", "agent", "agent", "invocation", "llm", "llm"]   # the cached call is no row
    assert idea.produced_by_span == ideator.id and idea.kind == "idea"        # from the link of call c1
    assert len(inputs) == 2 and {i.role for i in inputs} == {"subject"}
    assert c1.parent_id == ideator.id                                         # the call hangs under its agent


def test_dataflow_has_a_node_per_agent_call_and_an_edge_per_entity(traced):
    client, _, _ = traced
    data = client.get("/api/runs/traced/dataflow").json()
    assert len(data["nodes"]) == 3 and {n["kind"] for n in data["nodes"]} == {"model"}
    by_name = {}
    for n in data["nodes"]:
        by_name.setdefault(n["name"], []).append(n)
    assert by_name["ideator"][0]["layer"] == "ideas" and by_name["ideator"][0]["produces"] == ["idea:1"]
    reviewers = by_name["reviewer"]
    assert {n["layer"] for n in reviewers} == {"review"}
    assert sorted(n["status"] for n in reviewers) == ["error", "ok"]
    assert sorted(n["cached_calls"] for n in reviewers) == [0, 1]
    assert all(n["group_key"] == "idea:1" for n in reviewers)
    edges = data["edges"]
    assert len(edges) == 2 and {e["entity"] for e in edges} == {"idea:1"}
    assert {e["from"] for e in edges} == {by_name["ideator"][0]["id"]}
    assert len(data["agents"]) == 2


def test_collapsed_dataflow_counts_calls_and_entities(traced):
    client, _, _ = traced
    data = client.get("/api/runs/traced/dataflow?collapse=agent").json()
    assert len(data["nodes"]) == 2
    rev = next(n for n in data["nodes"] if n["name"] == "reviewer")
    assert rev["count"] == 2 and rev["status"] == "error" and rev["failed_calls"] == 1
    edge, = data["edges"]
    assert edge["count"] == 1 and edge["entities"] == ["idea:1"] and edge["entity_kind"] == "idea"
    assert client.get("/api/runs/traced/dataflow?collapse=stage").status_code == 400


def test_a_run_without_a_trace_has_no_dataflow(tmp_path, engine):
    folder = tmp_path / "runs" / "plain"
    folder.mkdir(parents=True)
    (folder / "calls.jsonl").write_text(json.dumps(dict(call_id="c1", cache_key="k", stage="ideas",
                                                        model="m", status="ok", time="2026-12-19T10:00:00+00:00")) + "\n")
    importer.import_run(engine, folder, contracts=False)
    data = TestClient(create_app(engine, roots=[folder.parent])).get("/api/runs/plain/dataflow").json()
    assert data["nodes"] == [] and data["edges"] == [] and data["agents"] == []
