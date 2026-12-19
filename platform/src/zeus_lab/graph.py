"""The run as a computation graph: stages are nodes, the tables they hand to each other are edges.

    GET /api/runs/{run}/graph            # nodes, edges, layers; not paged
    /runs/{run}/graph?select=<stage>     # the page: the node, its lineage and its side panel
    /runs/{run}/graph?call=<span_id>     # a failed call: its stage's lineage and the traceback

The view chosen on 19 December 2026 (concept B of the run visualization design): minimal, one ink colour,
one accent for the selection and its lineage, red only for failure. The data contract follows the agent
tracing proposal (nodes with kind model | code | gate, started_at / ended_at / offset_ms, group_key and
count; edges with entity and count). Until the agent tracer writes spans per agent invocation, a node is
a stage; the counts on edges are the rows of the table that the edge carries, read from the artifact
index.

The edges of the zeus-run pipeline are written out below from zeus.unified._locked_run and the tables
each step reads (steps.py, stats.py). A run of another layout, or a stage this list does not know, gets
a plain chain in pipeline order.
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict
from pathlib import PurePosixPath

from sqlalchemy import select
from sqlalchemy.engine import Engine

from . import api
from . import schema as s

# (from, to, entity): entity is the table (file stem) the edge carries.
ZEUS_EDGES = (
    ("setup", "concept", "study"),
    ("setup", "sample", "population"),
    ("concept", "ideas", "evidence"),
    ("ideas", "review", "ideas"),
    ("review", "treatments", "selection_feedback"),
    ("treatments", "reports", "design"),
    ("treatments", "room", "design"),
    ("sample", "room", "personas"),
    ("treatments", "responses", "design"),
    ("room", "responses", "room_check"),
    ("responses", "analysis", "responses"),
    ("treatments", "analysis", "treatment_ranking"),
)
GATES = {"room"}                     # a check that lets the run go on, not a producer of data
# Grid positions of the zeus-run stages: (column, row). Column 0 is the idea branch, 1 the population
# branch; 0.5 sits between them.
ZEUS_GRID = {"setup": (0.5, 0), "concept": (0, 1), "sample": (1, 1), "ideas": (0, 2), "review": (0, 3),
             "treatments": (0, 4), "reports": (0, 5), "room": (1, 5), "responses": (0.5, 6),
             "analysis": (0.5, 7)}
FAILED = {"error", "failed", "no answer"}


def _aware(t):
    return None if t is None else (t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc))


def build(engine: Engine, ref: str) -> dict:
    """The graph of one run, as GET /api/runs/{run}/graph returns it."""
    detail = api.run_detail(engine, ref)
    run, stages = detail["run"], detail["stages"]
    with engine.connect() as conn:
        calls = [dict(r._mapping) for r in conn.execute(
            select(s.span.c.id, s.span.c.name, s.span.c.status, s.span.c.started_at, s.span.c.ended_at,
                   s.span.c.attrs_json, s.stage_run.c.stage, s.llm_call.c.model, s.llm_call.c.latency_ms,
                   s.llm_call.c.prompt_tokens, s.llm_call.c.completion_tokens, s.llm_call.c.retries,
                   s.llm_call.c.call_id)
            .join(s.llm_call, s.llm_call.c.span_id == s.span.c.id)
            .outerjoin(s.stage_run, s.stage_run.c.id == s.span.c.stage_run_id)
            .where(s.span.c.run_id == run["id"]).order_by(s.span.c.started_at, s.span.c.id))]
        files = [dict(r._mapping) for r in conn.execute(
            select(s.artifact.c.path, s.artifact.c.stage, s.artifact.c.rows).where(s.artifact.c.run_id == run["id"]))]

    names = [st["stage"] for st in stages]
    known = set(names) <= set(ZEUS_GRID) and run.get("layout") == "zeus_run"
    if known:
        pairs = [(a, b, e) for a, b, e in ZEUS_EDGES if a in names and b in names]
    else:
        pairs = [(a, b, None) for a, b in zip(names, names[1:])]

    t0 = _aware(run.get("started_at")) or min((_aware(c["started_at"]) for c in calls if c["started_at"]), default=None)
    by_stage = defaultdict(list)
    for c in calls:
        by_stage[c["stage"]].append(c)
    files_by_stage = defaultdict(list)
    for f in files:
        files_by_stage[f["stage"]].append(f["path"])

    nodes = []
    for st in stages:
        own = by_stage.get(st["stage"], [])
        models = defaultdict(int)
        for c in own:
            models[c["model"] or "?"] += 1
        kind = "gate" if st["stage"] in GATES else ("model" if own else "code")
        start, end = _aware(st["started_at"]), _aware(st["ended_at"])
        nodes.append({
            "id": st["stage"], "layer": st["stage"], "kind": kind, "status": st["status"],
            "agent": None, "group_key": None, "count": len(own) or 1,
            "calls": len(own), "failed_calls": sum(c["status"] in FAILED for c in own),
            "files": len(files_by_stage.get(st["stage"], [])),
            "models": dict(sorted(models.items())),
            "started_at": start, "ended_at": end,
            "offset_ms": (start - t0).total_seconds() * 1000 if start and t0 else None,
            "latency_ms": sum(c["latency_ms"] or 0 for c in own) or None,
            "tokens": sum((c["prompt_tokens"] or 0) + (c["completion_tokens"] or 0) for c in own) or None,
            "failed": [{"span_id": c["id"], "name": c["name"], "model": c["model"], "status": c["status"],
                        "error": (c["attrs_json"] or {}).get("error")} for c in own if c["status"] in FAILED],
        })

    rows = {}
    for f in files:
        stem = PurePosixPath(f["path"]).stem
        if f["rows"] is not None and PurePosixPath(f["path"]).parent == PurePosixPath("."):
            rows[stem] = f["rows"]
    edges = [{"from": a, "to": b, "entity": e, "role": "subject", "count": rows.get(e) if e else None,
              "gate": a in GATES} for a, b, e in pairs]
    return {"run": {k: run[k] for k in ("id", "run_id", "status", "layout", "started_at", "ended_at")},
            "layers": names, "agents": [], "nodes": nodes, "edges": edges, "layout": "zeus" if known else "chain"}


def lineage(graph: dict, node: str) -> tuple[list[str], list[str]]:
    """The stages a node came from (nearest first) and the stages it fed, along the edges."""
    up, down = defaultdict(list), defaultdict(list)
    for e in graph["edges"]:
        up[e["to"]].append(e["from"])
        down[e["from"]].append(e["to"])

    def walk(start, step):
        seen, order, queue = {start}, [], [start]
        while queue:
            current = queue.pop(0)
            for nxt in step[current]:
                if nxt not in seen:
                    seen.add(nxt)
                    order.append(nxt)
                    queue.append(nxt)
        return order
    return walk(node, up), walk(node, down)


def layout(graph: dict, selected: str | None = None) -> dict:
    """Positions for the SVG: boxes on a grid, edges as curves bottom to top. Edges that skip a row run
    along a lane between the columns so that they never cross a box."""
    bw, bh, unit, row_h, top, left_pad = 200, 40, 260, 88, 24, 140
    if graph["layout"] == "zeus":
        grid = {n["id"]: ZEUS_GRID[n["id"]] for n in graph["nodes"]}
        # rows close up when stages are missing (a run stopped early)
        used = sorted({r for _, r in grid.values()})
        grid = {k: (c, used.index(r)) for k, (c, r) in grid.items()}
    else:
        grid = {n["id"]: (0, i) for i, n in enumerate(graph["nodes"])}
    cols = [c for c, _ in grid.values()] or [0]
    min_c = min(cols)
    cx = lambda c: left_pad + (c - min_c) * unit + bw / 2  # noqa: E731
    cy = lambda r: top + r * row_h  # noqa: E731
    up, down = lineage(graph, selected) if selected else ([], [])
    hot = set(up) | set(down) | ({selected} if selected else set())

    boxes = {}
    for n in graph["nodes"]:
        c, r = grid[n["id"]]
        x, y = cx(c) - bw / 2, cy(r)
        boxes[n["id"]] = {**n, "x": x, "y": y, "w": bw, "h": bh, "selected": n["id"] == selected,
                          "hot": n["id"] in hot, "tag": _tag(n)}
    skip = {(e["from"], e["to"]): grid[e["to"]][1] - grid[e["from"]][1] > 1 for e in graph["edges"]}
    # Edges between neighbouring rows leave and enter boxes at spread-out ports, ordered by the other end's x,
    # so that a box with several inputs or outputs does not stack its arrows on one point.
    lane_x = min(bx["x"] for bx in boxes.values()) - 28 if boxes else 0
    clear = {k: (not v) or _clear_column(boxes, boxes[k[1]]["x"] + bw / 2, boxes[k[0]]["y"] + bh,
                                         boxes[k[1]]["y"], k[1]) for k, v in skip.items()}
    # One output port per table a box hands on (a table read by several stages leaves as one arrow that
    # branches, labelled once), and one input port per arrow between neighbouring rows; ports are spread
    # along the box's edge in the order of the other end's x, lane arrows first.
    bundle = lambda e: (e["from"], e["entity"] or e["to"])  # noqa: E731
    out_ports, in_ports, members = defaultdict(list), defaultdict(list), defaultdict(list)
    for e in graph["edges"]:
        k = (e["from"], e["to"])
        members[bundle(e)].append(e)
        if bundle(e) not in out_ports[e["from"]]:
            out_ports[e["from"]].append(bundle(e))
        if not skip[k]:
            in_ports[e["to"]].append(e)

    def out_key(key):
        targets = members[key]
        if any(not clear[(t["from"], t["to"])] for t in targets):
            return -1e9
        return min(boxes[t["to"]]["x"] + bw / 2 for t in targets)

    def spread(box, i, n):
        return box["x"] + box["w"] * (i + 1) / (n + 1)

    edges = []
    for e in graph["edges"]:
        a, b, k = boxes[e["from"]], boxes[e["to"]], (e["from"], e["to"])
        ports = sorted(out_ports[e["from"]], key=out_key)
        x1, y1 = spread(a, ports.index(bundle(e)), len(ports)), a["y"] + bh
        if e in in_ports[e["to"]]:
            ins = sorted(in_ports[e["to"]], key=lambda x: boxes[x["from"]]["x"])
            x2 = spread(b, ins.index(e), len(ins))
        else:
            x2 = b["x"] + bw / 2
        y2 = b["y"] - 6
        shared = len(members[bundle(e)]) > 1
        first = members[bundle(e)][0] is e
        rotate = False
        stem = f"M{x1:.0f} {y1:.0f} L{x1:.0f} {y1 + 16:.0f} " if shared else ""
        y1s = y1 + 16 if shared else y1       # a branching arrow first runs straight down past its label
        if not skip[k]:
            my = (y1s + y2) / 2
            d = f"{stem or f'M{x1:.0f} {y1s:.0f} '}C{x1:.0f} {my:.0f} {x2:.0f} {my:.0f} {x2:.0f} {y2:.0f}"
            # the label sits beside the arrowhead, on the side the arrow does not come from
            lx, ly, anchor = (x2 - 8, y2 - 8, "end") if x1 > x2 + 1 else (x2 + 8, y2 - 8, "start")
        elif clear[k]:
            # the target's column is free between the two rows: curve over to it, then straight down
            d = (f"{stem or f'M{x1:.0f} {y1s:.0f} '}C{x1:.0f} {y1s + 24:.0f} {x2:.0f} {y1s + 24:.0f} {x2:.0f} {y1s + 48:.0f} "
                 f"L{x2:.0f} {y2:.0f}")
            lx, ly, anchor = x2 + 8, (y1s + 48 + y2) / 2, "start"
        else:
            # down a lane left of every box, then in from the left
            ty = b["y"] + bh / 2
            d = (f"{stem or f'M{x1:.0f} {y1s:.0f} '}C{x1:.0f} {y1s + 24:.0f} {lane_x:.0f} {y1s + 8:.0f} {lane_x:.0f} {y1s + 40:.0f} "
                 f"L{lane_x:.0f} {ty - 20:.0f} Q{lane_x:.0f} {ty:.0f} {lane_x + 20:.0f} {ty:.0f} L{b['x'] - 6:.0f} {ty:.0f}")
            lx, ly, anchor, rotate = lane_x - 8, (y1 + 40 + ty) / 2, "middle", True
        if shared:
            lx, ly, anchor, rotate = x1 + 8, y1 + 13, "start", False
        label = (e["entity"] or "") if (first or not shared) else ""
        if label and e["count"] is not None:
            label += f" [{e['count']}]"
        on_path = bool(selected) and ((e["to"] in set(up) | {selected} and e["from"] in up)
                                      or (e["from"] in set(down) | {selected} and e["to"] in down))
        edges.append({**e, "d": d, "label": label, "lx": lx, "ly": ly, "anchor": anchor, "rotate": rotate,
                      "hot": on_path})
    width = max(b["x"] + bw for b in boxes.values()) + 180 if boxes else 400
    height = max(b["y"] + bh for b in boxes.values()) + 24 if boxes else 100
    return {"boxes": list(boxes.values()), "edges": edges, "width": width, "height": height,
            "up": up, "down": down}


def _clear_column(boxes: dict, x: float, y1: float, y2: float, target: str) -> bool:
    return not any(b["id"] != target and b["x"] - 8 < x < b["x"] + b["w"] + 8 and y1 < b["y"] < y2
                   for b in boxes.values())


def _tag(node: dict) -> str:
    if node["kind"] == "gate":
        return "check"
    if node["calls"]:
        models = node["models"]
        name = next(iter(models)) if len(models) == 1 else f"{len(models)} models"
        return f"{name} ×{node['calls']}"
    return f"{node['files']} file" + ("" if node["files"] == 1 else "s")
