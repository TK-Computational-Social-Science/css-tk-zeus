"""Step 2.4: the job table, the worker, and launching a run from the browser."""
from __future__ import annotations

import datetime as dt
import shutil
import sys
import threading
import time
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient
from sqlalchemy import update

from zeus_lab import jobs, store
from zeus_lab import schema as s
from zeus_lab.api import create_app
from zeus_lab.worker import Worker, pipeline_config

REPO = Path(__file__).resolve().parents[2]


def command(*code_lines: str) -> dict:
    return {"kind": "command", "argv": [sys.executable, "-c", "\n".join(code_lines)]}


def test_higher_queues_go_first_and_a_job_is_claimed_once(engine):
    low = jobs.submit(engine, command("pass"), queue="sandbox")
    high = jobs.submit(engine, command("pass"), queue="pipeline")
    first = jobs.claim(engine, "w1")
    second = jobs.claim(engine, "w2")
    assert (first["id"], second["id"]) == (high["id"], low["id"])
    assert first["status"] == "running" and first["lease_owner"] == "w1" and first["attempts"] == 1
    assert jobs.claim(engine, "w3") is None
    assert jobs.claim(engine, "w3", queues=["background"]) is None


def test_a_job_whose_worker_died_is_queued_again_then_dead(engine):
    job = jobs.submit(engine, command("pass"), max_attempts=2)
    expire = update(s.job).where(s.job.c.id == job["id"]).values(lease_until=jobs.now() - dt.timedelta(seconds=1))
    for attempt in (1, 2):
        claimed = jobs.claim(engine, f"w{attempt}")
        assert claimed["id"] == job["id"] and claimed["attempts"] == attempt
        with engine.begin() as conn:
            conn.execute(expire)
    jobs.recover(engine)
    dead = jobs.get(engine, job["id"])
    assert dead["status"] == "dead" and "lease expired" in dead["error"]
    assert jobs.retry(engine, job["id"])["status"] == "queued"


def test_cancel_a_queued_job(engine):
    job = jobs.submit(engine, command("pass"))
    assert jobs.cancel(engine, job["id"])["status"] == "cancelled"
    assert jobs.claim(engine, "w") is None


def test_the_worker_runs_a_command_and_keeps_its_log(engine, tmp_path):
    ok = jobs.submit(engine, command("print('hello from the job')"))
    bad = jobs.submit(engine, command("import sys", "print('about to fail')", "sys.exit(3)"))
    worker = Worker(engine, tmp_path / "runs", heartbeat=0.2)
    done = worker.run_once()
    assert done["id"] == ok["id"] and done["status"] == "done" and done["exit_code"] == 0
    assert "hello from the job" in Path(done["log_path"]).read_text()
    failed = worker.run_once()
    assert failed["id"] == bad["id"] and failed["status"] == "failed" and failed["exit_code"] == 3
    assert "about to fail" in failed["error"]
    assert worker.run_once() is None


def test_a_running_job_is_stopped_when_cancelled(engine, tmp_path):
    job = jobs.submit(engine, command("import time", "time.sleep(60)"))
    worker = Worker(engine, tmp_path / "runs", heartbeat=0.2)
    result = {}
    thread = threading.Thread(target=lambda: result.update(worker.run_once()))
    started = time.monotonic()
    thread.start()
    while jobs.get(engine, job["id"])["status"] != "running":
        time.sleep(0.05)
    jobs.cancel(engine, job["id"])
    thread.join(timeout=20)
    assert not thread.is_alive() and time.monotonic() - started < 15
    assert result["status"] == "cancelled"


def test_a_memory_limit_stops_a_job_that_exceeds_it(engine, tmp_path):
    if sys.platform != "linux":
        pytest.skip("resource limits are applied on Linux")
    jobs.submit(engine, command("x = bytearray(600 * 1024 * 1024)"))
    done = Worker(engine, tmp_path / "runs", heartbeat=0.2, memory_mb=300).run_once()
    assert done["status"] == "failed" and "MemoryError" in done["error"]


def test_pipeline_settings_are_made_absolute_and_written_under_the_runs_folder(tmp_path):
    spec = {"kind": "pipeline", "config": {"mode": "mock", "population": "population_synthetic_us.csv",
                                           "root": "../elsewhere"}, "base_dir": str(REPO / "examples")}
    config = pipeline_config(spec, tmp_path, "job1")
    assert config["population"] == str((REPO / "examples" / "population_synthetic_us.csv").resolve())
    assert config["root"] == str(tmp_path) and config["run_id"] == "lab-job1"
    # a study file (examples/zeus_live.yaml) is read from the base folder too; a topic name stays a name
    live = pipeline_config({"kind": "pipeline", "config": {"study": "affective_polarization/study.yaml"},
                            "base_dir": str(REPO / "examples")}, tmp_path, "job2")
    assert live["study"] == str((REPO / "examples" / "affective_polarization" / "study.yaml").resolve())
    assert pipeline_config({"kind": "pipeline", "config": {"study": "school_funding"}}, tmp_path, "j3")["study"] == "school_funding"


def test_the_path_settings_match_zeus_run():
    unified = pytest.importorskip("zeus.unified")
    from zeus_lab.worker import PATH_SETTINGS
    from zeus_lab.api import STAGES
    assert tuple(PATH_SETTINGS) == tuple(unified.PATHS)
    assert tuple(STAGES) == tuple(unified.STAGES)


@pytest.mark.skipif(shutil.which("zeus-run") is None, reason="needs the zeus package (pip install -e python)")
def test_a_mock_run_launched_from_the_browser_runs_to_the_analysis(engine, tmp_path):
    """MVP criterion 1 (05, 9), on one machine: launched from the Launch page, run by a worker, finished,
    and visible as a run with every stage complete."""
    client = TestClient(create_app(engine, roots=[tmp_path / "runs"]))
    config = yaml.safe_load((REPO / "examples" / "zeus_mock.yaml").read_text())
    config.update(n_ideas=1, iteration_rounds=0, top_k=1, n_personas=8, room_pilot=4, max_calls=300)
    response = client.post("/launch", data={"config": yaml.safe_dump(config), "through": "", "queue": "pipeline"},
                           follow_redirects=False)
    assert response.status_code == 303
    job_id = response.headers["location"].rsplit("/", 1)[1]
    assert client.get(f"/jobs/{job_id}").status_code == 200
    done = Worker(engine, tmp_path / "runs", heartbeat=0.5).run_once()
    assert done["id"] == job_id and done["status"] == "done", done["error"]
    run = client.get(f"/api/runs/{done['run_key']}").json()
    assert run["run"]["source"] == "platform" and run["run"]["status"] == "complete"
    assert [st["stage"] for st in run["stages"]][-1] == "analysis"
    assert all(c["ok"] for c in run["contract_checks"])
    assert "analysis: complete" in client.get(f"/api/jobs/{job_id}/log").text
    assert client.get(f"/runs/{done['run_key']}").status_code == 200


def test_the_launch_form_reports_a_bad_config(engine):
    client = TestClient(create_app(engine, roots=[]))
    page = client.post("/launch", data={"config": "mode: party"})
    assert page.status_code == 200 and "mode must be mock or live" in page.text
    assert jobs.list_jobs(engine) == []
    api = client.post("/api/runs", json={"config": {"mode": "mock"}, "through": "reports"})
    assert api.status_code == 200 and api.json()["status"] == "queued"
    assert client.post(f"/api/jobs/{api.json()['id']}/cancel").json()["status"] == "cancelled"
    assert client.get("/jobs").status_code == 200


def test_store_lists_jobs_newest_first(engine):
    a = jobs.submit(engine, command("pass"))
    time.sleep(0.01)
    b = jobs.submit(engine, command("pass"))
    assert [j["id"] for j in jobs.list_jobs(engine)] == [b["id"], a["id"]]
    assert store.list_runs(engine) == []
