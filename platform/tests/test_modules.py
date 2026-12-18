"""Module tests: one stage rerun on a copy of a finished run, from the Modules page."""
from __future__ import annotations

import json

from fastapi.testclient import TestClient

from zeus_lab import jobs
from zeus_lab.api import create_app
from zeus_lab.modules import ModuleError, module_spec, sources
from zeus_lab.worker import Worker


def test_the_fixture_is_offered_as_inputs_for_every_module(engine):
    found = {s["ref"]: s for s in sources(engine)}
    assert "fixture:zeus_run" in found
    assert found["fixture:zeus_run"]["complete"][-1] == "analysis"


def test_a_treatment_module_test_runs_from_the_page(engine, tmp_path):
    client = TestClient(create_app(engine, roots=[tmp_path / "runs"]))
    page = client.get("/modules")
    assert page.status_code == 200 and "Treatment writing" in page.text and "mock-b" in page.text
    response = client.post("/modules", data={"stage": "treatments", "source": "fixture:zeus_run",
                                             "treatments.generators": "mock-b", "budget": "20"},
                           follow_redirects=False)
    assert response.status_code == 303
    job_id = response.headers["location"].rsplit("/", 1)[1]
    assert "Waiting for a worker" in client.get(f"/modules/{job_id}").text
    done = Worker(engine, tmp_path / "runs", heartbeat=0.5).run_once()
    assert done["status"] == "done", done["error"]
    folder = tmp_path / "runs" / f"module-treatments-{job_id}"
    manifest = json.loads((folder / "manifest.json").read_text())
    assert manifest["stages"]["treatments"] == "complete" and "reports" not in manifest["stages"]
    calls = [json.loads(line) for line in (folder / "calls.jsonl").read_text().splitlines()]
    new = calls[manifest["fork"]["source_calls"]:]
    assert {c["model"] for c in new if c["stage"] in {"treatments", "placebo"}} == {"mock-b"}
    result = client.get(f"/modules/{job_id}").text
    assert "Model calls of this module" in result and "mock-b" in result
    assert "treatments.parquet" in result and "Contract checks" in result
    run = client.get(f"/api/runs/{done['run_key']}").json()
    assert all(c["ok"] for c in run["contract_checks"]), [c for c in run["contract_checks"] if not c["ok"]]
    assert "Module test" in client.get(f"/runs/{done['run_key']}").text
    assert "treatments" in client.get("/modules").text            # listed under recent tests


def test_a_module_needs_a_source_that_reached_it(engine, tmp_path):
    try:
        module_spec(engine, "concept", "fixture:zeus_run", {}, 10)
    except ModuleError as exc:
        assert "choose a module" in str(exc)
    else:
        raise AssertionError("concept is not a module")
    client = TestClient(create_app(engine, roots=[]))
    page = client.post("/modules", data={"stage": "ideas", "source": "fixture:../etc", "budget": "5"})
    assert page.status_code == 200 and "Not started" in page.text
    page = client.post("/modules", data={"stage": "ideas", "source": "fixture:zeus_run", "budget": "0"})
    assert "between 1 and 5000" in page.text
    assert jobs.list_jobs(engine) == []
