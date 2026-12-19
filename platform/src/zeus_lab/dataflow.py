"""The dataflow between agents of one run, from its trace (zeus.trace, imported from spans.jsonl).

    GET /api/runs/{run}/dataflow                  # one node per agent, tool or step invocation
    GET /api/runs/{run}/dataflow?collapse=agent   # one node per agent (role + configuration)

A node is an invocation span; an edge runs from the span that produced an entity to each span that read
it (entity.produced_by_span -> span_input.span_id). Nodes carry the fields of the run graph's contract
(kind model | code | gate, layer, agent, status, started_at / ended_at / offset_ms, latency_ms, tokens,
group_key, count), so the graph page can draw agents the way it draws stages. Edges carry entity,
entity_kind, role and count. A run imported without spans.jsonl has no nodes here: its graph stays at
the stage level. Not paged: the client computes lineage from the edges.
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict

from sqlalchemy import case, func, select
from sqlalchemy.engine import Engine

from . import api
from . import schema as s

NODE_KINDS = {"agent": "model", "tool": "code", "step": "code"}
GATE_WORDS = ("gate", "check", "audit")


def _aware(t):
    return None if t is None else (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc))


def _node_kind(span: dict) -> str:
    name = (span.get("name") or "").lower()
    if span["kind"] != "agent" and any(w in name for w in GATE_WORDS):
        return "gate"
    return NODE_KINDS.get(span["kind"], "code")


def build(engine: Engine, ref: str, collapse: str | None = None) -> dict:
    if collapse not in (None, "", "agent"):
        raise api.HTTPException(400, "collapse must be 'agent'")
    with engine.connect() as conn:
        run = api.get_run(conn, ref)
        key = run["id"]
        stages = dict(conn.execute(select(s.stage_run.c.id, s.stage_run.c.stage)
                                   .where(s.stage_run.c.run_id == key)).all())
        positions = dict(conn.execute(select(s.stage_run.c.stage, s.stage_run.c.position)
                                      .where(s.stage_run.c.run_id == key)).all())
        spans = api._rows(conn, select(s.span).where(s.span.c.run_id == key,
                                                     s.span.c.kind.in_(tuple(NODE_KINDS))))
        agents = api._rows(conn, select(s.agent).where(s.agent.c.run_id == key).order_by(s.agent.c.role,
                                                                                        s.agent.c.name))
        usage = {row[0]: row[1:] for row in conn.execute(
            select(s.span.c.parent_id, func.count(), func.sum(s.llm_call.c.prompt_tokens),
                   func.sum(s.llm_call.c.completion_tokens), func.sum(s.llm_call.c.latency_ms),
                   func.sum(case((func.coalesce(s.span.c.status, "ok") != "ok", 1), else_=0)))
            .join(s.llm_call, s.llm_call.c.span_id == s.span.c.id)
            .where(s.span.c.run_id == key).group_by(s.span.c.parent_id)).all()}
        flows = conn.execute(
            select(s.entity.c.produced_by_span, s.span_input.c.span_id, s.entity.c.key, s.entity.c.kind,
                   s.span_input.c.role)
            .join(s.span_input, s.span_input.c.entity_id == s.entity.c.id)
            .where(s.entity.c.run_id == key, s.entity.c.produced_by_span.is_not(None))).all()
        produced = defaultdict(list)
        for span_id, ekey in conn.execute(select(s.entity.c.produced_by_span, s.entity.c.key)
                                          .where(s.entity.c.run_id == key)).all():
            produced[span_id].append(ekey)

    start = _aware(run["started_at"])
    nodes = []
    for sp in spans:
        attrs = sp["attrs_json"] or {}
        calls, tin, tout, latency, failed = usage.get(sp["id"], (0, None, None, None, 0))
        begun, ended = _aware(sp["started_at"]), _aware(sp["ended_at"])
        layer = stages.get(sp["stage_run_id"])
        rnd = attrs.get("zeus.round")
        nodes.append(dict(
            id=sp["id"], kind=_node_kind(sp), span_kind=sp["kind"], name=sp["name"],
            layer=layer, layer_position=positions.get(layer), round=rnd, agent=attrs.get("agent"),
            status="error" if (sp["status"] not in (None, "ok") or failed) else "ok",
            started_at=begun, ended_at=ended,
            offset_ms=round((begun - start).total_seconds() * 1000) if begun and start else None,
            latency_ms=round((ended - begun).total_seconds() * 1000) if begun and ended else latency,
            calls=calls or 0, cached_calls=attrs.get("cached_calls", 0), failed_calls=int(failed or 0),
            tokens=(tin or 0) + (tout or 0) if (tin or tout) else None,
            group_key=attrs.get("zeus.group_key"), count=1, produces=sorted(produced.get(sp["id"], [])),
        ))
    node_ids = {n["id"] for n in nodes}
    edges = [dict(**{"from": src, "to": dst}, entity=ekey, entity_kind=kind, role=role, count=1)
             for src, dst, ekey, kind, role in flows if src in node_ids and dst in node_ids and src != dst]
    out = {"run": {"id": key, "run_id": run["run_id"], "status": run["status"], "started_at": start},
           "agents": agents, "nodes": nodes, "edges": edges, "collapse": collapse or None}
    if collapse == "agent":
        out["nodes"], out["edges"] = _collapse(nodes, edges)
    return out


def _collapse(nodes: list[dict], edges: list[dict]):
    """One node per agent (per name for tools and steps) and layer; an edge per pair, its count the
    entities that went across."""
    group_of, groups = {}, {}
    for n in nodes:
        gid = f"{n['layer'] or ''}|{n['agent'] or n['span_kind'] + ':' + (n['name'] or '')}"
        group_of[n["id"]] = gid
        g = groups.get(gid)
        if g is None:
            groups[gid] = g = dict(n, id=gid, count=0, calls=0, cached_calls=0, failed_calls=0, tokens=None,
                                   produces=[], members=[])
        g["count"] += 1
        g["members"].append(n["id"])
        g["calls"] += n["calls"]
        g["cached_calls"] += n["cached_calls"]
        g["failed_calls"] += n["failed_calls"]
        if n["tokens"]:
            g["tokens"] = (g["tokens"] or 0) + n["tokens"]
        g["produces"].extend(n["produces"])
        if n["status"] == "error":
            g["status"] = "error"
        for field, pick in (("started_at", min), ("ended_at", max), ("offset_ms", min)):
            vals = [v for v in (g[field], n[field]) if v is not None]
            g[field] = pick(vals) if vals else None
    for g in groups.values():
        if g["started_at"] and g["ended_at"]:
            g["latency_ms"] = round((g["ended_at"] - g["started_at"]).total_seconds() * 1000)
        g["group_key"] = None
        g["produces"] = sorted(set(g["produces"]))
    merged: dict[tuple, dict] = {}
    for e in edges:
        k = (group_of[e["from"]], group_of[e["to"]], e["entity_kind"], e["role"])
        if k[0] == k[1]:
            continue
        m = merged.get(k)
        if m is None:
            merged[k] = m = {"from": k[0], "to": k[1], "entity": e["entity_kind"], "entity_kind": e["entity_kind"],
                             "role": e["role"], "count": 0, "entities": set()}
        m["entities"].add(e["entity"])
    for m in merged.values():
        m["count"] = len(m["entities"])
        m["entities"] = sorted(m["entities"])
    return list(groups.values()), list(merged.values())
