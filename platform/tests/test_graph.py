"""The computation-graph view of a run: GET /api/runs/{run}/graph and the page /runs/{run}/graph."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from zeus_lab import graph, importer
from zeus_lab.api import create_app

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"


@pytest.fixture
def site(tmp_path, engine):
    root = tmp_path / "runs"
    for name in ("zeus_run", "run_zeus"):
        shutil.copytree(FIXTURES / name, root / name)
    calls = root / "zeus_run" / "calls.jsonl"                   # one respondent call fails
    records = [json.loads(line) for line in calls.read_text().splitlines()]
    target = next(i for i, r in enumerate(records) if r["stage"].startswith("respondent"))
    records[target] |= {"status": "error", "error": "TimeoutError: gateway 504"}
    calls.write_text("".join(json.dumps(r) + "\n" for r in records))
    importer.import_tree(engine, root)
    return TestClient(create_app(engine, roots=[root])), engine


def test_the_graph_has_a_node_per_stage_and_the_tables_as_edges(site):
    client, _ = site
    data = client.get("/api/runs/zeus_run/graph").json()
    assert data["layout"] == "zeus"
    assert [n["id"] for n in data["nodes"]] == data["layers"] and len(data["layers"]) == 10
    kinds = {n["id"]: n["kind"] for n in data["nodes"]}
    assert kinds["ideas"] == "model" and kinds["setup"] == "code" and kinds["room"] == "gate"
    edges = {(e["from"], e["to"]): e for e in data["edges"]}
    assert edges[("sample", "room")]["entity"] == "personas"
    assert edges[("treatments", "responses")]["entity"] == "design"
    assert edges[("responses", "analysis")]["count"] == 32       # rows of responses.parquet
    responses = next(n for n in data["nodes"] if n["id"] == "responses")
    assert responses["failed_calls"] == 1 and "504" in responses["failed"][0]["error"]


def test_lineage_follows_the_edges_both_ways():
    g = {"edges": [{"from": a, "to": b} for a, b in
                   (("setup", "concept"), ("concept", "ideas"), ("setup", "sample"), ("ideas", "review"))]}
    up, down = graph.lineage(g, "ideas")
    assert up == ["concept", "setup"] and down == ["review"]


def test_a_run_of_another_layout_is_a_chain(site):
    client, _ = site
    data = client.get("/api/runs/run_zeus/graph").json()
    assert data["layout"] == "chain"
    assert [(e["from"], e["to"]) for e in data["edges"]] == list(zip(data["layers"], data["layers"][1:]))


def test_the_page_shows_a_stage_and_a_failed_call_with_its_traceback(site):
    client, _ = site
    page = client.get("/runs/zeus_run/graph")
    assert page.status_code == 200 and 'class="graph"' in page.text and "1 failed call" in page.text
    stage = client.get("/runs/zeus_run/graph", params={"select": "treatments"})
    assert "design [4]" in stage.text and "node model selected" in stage.text
    span = next(f["span_id"] for n in client.get("/api/runs/zeus_run/graph").json()["nodes"] for f in n["failed"])
    failed = client.get("/runs/zeus_run/graph", params={"call": span})
    assert "Failed call" in failed.text and "Traceback through the run" in failed.text
    assert "TimeoutError: gateway 504" in failed.text
    assert client.get("/runs/zeus_run/graph", params={"select": "nope"}).status_code == 404
    assert "/runs/" in client.get("/runs/zeus_run").text and "/graph" in client.get("/runs/zeus_run").text
