"""Step 2.5: the API's read side, on the module fixtures imported into a fresh store."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from zeus_lab import importer
from zeus_lab.api import create_app

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"


@pytest.fixture
def lab(tmp_path, engine):
    root = tmp_path / "runs"
    root.mkdir()
    for name in ("zeus_run", "run_zeus"):
        shutil.copytree(FIXTURES / name, root / name)
    summaries = {x["layout"]: x for x in importer.import_tree(engine, root)}
    client = TestClient(create_app(engine, roots=[root]))
    return client, summaries, root


def test_runs_and_the_run_page(lab):
    client, summaries, root = lab
    assert client.get("/api/health").json()["runs"] == 2
    runs = client.get("/api/runs").json()
    assert {r["layout"] for r in runs} == {"zeus_run", "run_zeus"}
    assert [r["layout"] for r in client.get("/api/runs", params={"status": "complete"}).json()] == ["zeus_run"]
    detail = client.get(f"/api/runs/{summaries['zeus_run']['key']}").json()
    manifest = json.loads((root / "zeus_run" / "manifest.json").read_text())
    assert [st["stage"] for st in detail["stages"]] == list(manifest["stages"])
    assert sum(st["calls"] for st in detail["stages"]) == manifest["model_calls"]
    assert {c["contract"]: c["ok"] for c in detail["contract_checks"]} == {"setup": True, "unified_pipeline": True}
    assert detail["release"]["manifest_json"] == manifest["source_revisions"]
    # the run_id works too while it names one run
    assert client.get("/api/runs/zeus_run").json()["run"]["id"] == summaries["zeus_run"]["key"]
    assert client.get("/api/runs/nope").status_code == 404


def test_the_timeline_and_the_calls_explorer(lab):
    client, summaries, _ = lab
    key = summaries["zeus_run"]["key"]
    timeline = client.get(f"/api/runs/{key}/timeline").json()
    assert len(timeline["spans"]) == summaries["zeus_run"]["calls"]
    assert all(sp["kind"] == "llm" and sp["model"] for sp in timeline["spans"])
    stage_ids = {st["id"] for st in timeline["stages"]}
    assert {sp["stage_run_id"] for sp in timeline["spans"]} <= stage_ids
    review = client.get(f"/api/runs/{key}/calls", params={"stage": "review"}).json()
    assert review and {c["stage"] for c in review} == {"review"}


def test_a_call_shows_its_prompt_its_answer_and_the_rows_that_cite_it(lab):
    client, summaries, root = lab
    key = summaries["zeus_run"]["key"]
    ideas = pd.read_parquet(root / "zeus_run" / "ideas.parquet")
    call_id = ideas["call_id"].dropna().iloc[0]
    found = client.get("/api/calls", params={"call_id": call_id}).json()
    assert len(found) == 1
    detail = client.get(f"/api/calls/{found[0]['span_id']}").json()
    assert detail["call"]["call_id"] == call_id and detail["call"]["stage"] == "ideas"
    assert detail["request"]["messages"] and detail["request"]["output"]
    cited = {c["path"]: c["rows"] for c in detail["cited_by"]}
    assert cited["ideas.parquet"] == [int(i) for i in ideas.index[ideas["call_id"] == call_id]]
    assert client.get(f"/api/calls/{key}:calls:999999").status_code == 404


def test_artifacts_as_files_and_as_rows(lab):
    client, summaries, root = lab
    key = summaries["zeus_run"]["key"]
    files = client.get(f"/api/runs/{key}/artifacts").json()
    paths = {f["path"] for f in files}
    assert {"manifest.json", "ideas.parquet", "calls.jsonl"} <= paths
    raw = client.get(f"/api/runs/{key}/artifacts/manifest.json")
    assert raw.status_code == 200 and raw.json()["run_id"] == "zeus_run"
    table = client.get(f"/api/runs/{key}/artifacts/ideas.parquet", params={"format": "rows", "limit": 1}).json()
    ideas = pd.read_parquet(root / "zeus_run" / "ideas.parquet")
    assert table["total"] == len(ideas) and table["columns"] == list(ideas.columns) and len(table["rows"]) == 1
    assert client.get(f"/api/runs/{key}/artifacts/manifest.json", params={"format": "rows"}).status_code == 400
    assert client.get(f"/api/runs/{key}/artifacts/../../lab.db").status_code == 404


def test_a_rescan_picks_up_a_changed_run(lab):
    client, summaries, root = lab
    key = summaries["zeus_run"]["key"]
    manifest = json.loads((root / "zeus_run" / "manifest.json").read_text())
    manifest["stages"]["analysis"] = "failed"
    manifest["last_error"] = "analysis crashed"
    (root / "zeus_run" / "manifest.json").write_text(json.dumps(manifest))
    assert client.post("/api/import").status_code == 200
    run = client.get(f"/api/runs/{key}").json()["run"]
    assert run["status"] == "failed" and run["error"] == "analysis crashed"


def test_the_login_guards_everything_but_the_health_check(engine, monkeypatch):
    from zeus_lab.auth import check_password, hash_password
    stored = hash_password("s3cret", iterations=1000)
    assert "$" not in stored and check_password("s3cret", stored) and not check_password("wrong", stored)
    monkeypatch.setenv("ZEUS_UI_USER", "zeus")
    monkeypatch.setenv("ZEUS_UI_PASSWORD_HASH", stored)
    client = TestClient(create_app(engine, roots=[], login=True))
    assert client.get("/api/health").status_code == 200
    assert client.get("/static/zeus_lab.css").status_code == 200
    # a browser is sent to the sign-in page and back to where it was going
    r = client.get("/models?x=1", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login?next=/models%3Fx%3D1"
    assert "Sign in" in client.get("/login").text
    bad = client.post("/login", data={"username": "zeus", "password": "wrong", "next": "/models"}, follow_redirects=False)
    assert bad.status_code == 401 and "Wrong user name or password" in bad.text
    ok = client.post("/login", data={"username": "zeus", "password": "s3cret", "next": "//evil.example"},
                     follow_redirects=False)
    assert ok.status_code == 303 and ok.headers["location"] == "/"          # no redirect off the site
    assert client.get("/").status_code == 200 and "Sign out" in client.get("/").text
    client.post("/logout")
    assert client.get("/", follow_redirects=False).status_code == 303
    # scripts: basic auth on the API, 401 without it
    assert client.get("/api/runs").status_code == 401
    assert client.get("/api/runs", auth=("zeus", "wrong")).status_code == 401
    assert client.get("/api/runs", auth=("zeus", "s3cret")).status_code == 200
    # a forged or expired cookie does not count
    from zeus_lab.auth import COOKIE, make_session
    client.cookies.set(COOKIE, make_session("zeus", stored, now=0))
    assert client.get("/api/runs").status_code == 401
    client.cookies.set(COOKIE, make_session("zeus", hash_password("other", iterations=1000)))
    assert client.get("/api/runs").status_code == 401
    monkeypatch.delenv("ZEUS_UI_PASSWORD_HASH")
    assert TestClient(create_app(engine, roots=[], login=True)).get("/api/runs").status_code == 200
