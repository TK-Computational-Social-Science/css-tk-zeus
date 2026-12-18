"""Step 2.3: the trace store and the importer, on the module fixtures of step 1.10 (fixtures/)."""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import func, select

from zeus_lab import cli, importer, store
from zeus_lab import schema as s

REPO = Path(__file__).resolve().parents[2]
FIXTURES = REPO / "fixtures"


@pytest.fixture
def engine(tmp_path):
    """A fresh store: SQLite in a temporary folder, or the Postgres database named in ZEUS_LAB_TEST_DB
    (CI job platform), emptied first."""
    url = os.environ.get("ZEUS_LAB_TEST_DB")
    if not url:
        return store.connect(f"sqlite:///{tmp_path / 'lab.db'}")
    engine = store.connect(url, create=False)
    s.metadata.drop_all(engine)
    s.metadata.create_all(engine)
    return engine


def count(engine, table, *where) -> int:
    with engine.connect() as conn:
        return conn.execute(select(func.count()).select_from(table).where(*where)).scalar_one()


def rows(engine, query) -> list[dict]:
    with engine.connect() as conn:
        return [dict(r._mapping) for r in conn.execute(query)]


def test_a_zeus_run_folder_becomes_a_run_with_stages_calls_and_artifacts(engine):
    folder = FIXTURES / "zeus_run"
    summary = importer.import_run(engine, folder)
    manifest = json.loads((folder / "manifest.json").read_text())
    lines = sum(1 for line in (folder / "calls.jsonl").read_text().splitlines() if line.strip())

    assert summary["layout"] == "zeus_run" and summary["status"] == "complete"
    assert summary["calls"] == lines == manifest["model_calls"]
    run = rows(engine, select(s.run))[0]
    assert run["study_id"] == manifest["study_id"] and run["fingerprint"] == manifest["fingerprint"]
    assert run["mode"] == "mock" and run["source"] == "import"
    stages = rows(engine, select(s.stage_run).order_by(s.stage_run.c.position))
    assert [st["stage"] for st in stages] == list(manifest["stages"])
    assert {st["status"] for st in stages} == {"complete"}
    release = rows(engine, select(s.release))[0]
    assert release["manifest_json"] == manifest["source_revisions"] and run["release_id"] == release["id"]
    # every call hangs under the stage it belongs to, and keeps a pointer to its prompt and answer
    calls = store.run_calls(engine, summary["key"])
    assert len(calls) == lines and all(c["stage"] for c in calls)
    assert {c["stage"] for c in calls} >= {"ideas", "review", "treatments", "reports", "responses"}
    first = importer.read_pointer(folder, calls[0]["request_path"])
    assert first["call_id"] == calls[0]["call_id"] and first["messages"]
    # files: every file of the folder, with its hash and, for tables, its row count
    ideas = rows(engine, select(s.artifact).where(s.artifact.c.path == "ideas.parquet"))[0]
    assert ideas["rows"] == len(pd.read_parquet(folder / "ideas.parquet")) and ideas["stage"] == "ideas"
    assert len(ideas["sha256"]) == 64
    visible = [p for p in folder.rglob("*")
               if p.is_file() and not any(part.startswith(".") for part in p.relative_to(folder).parts)]
    assert count(engine, s.artifact) == len(visible)          # hidden files and work folders are left out


def test_a_number_in_a_result_table_leads_to_the_call_behind_it(engine):
    """04, 3.6: call_id links a trace row to the call_id cited in the tables."""
    importer.import_run(engine, FIXTURES / "zeus_run")
    cited = set(pd.read_parquet(FIXTURES / "zeus_run" / "ideas.parquet")["call_id"].dropna())
    assert cited
    for call_id in cited:
        found = store.find_call(engine, call_id)
        assert found and found[0]["name"].startswith("ideas")


def test_importing_again_replaces_the_rows_instead_of_adding_to_them(engine):
    first = importer.import_run(engine, FIXTURES / "zeus_run")
    again = importer.import_run(engine, FIXTURES / "zeus_run")
    assert first["key"] == again["key"]
    assert count(engine, s.run) == 1 and count(engine, s.release) == 1
    assert count(engine, s.llm_call) == first["calls"]
    assert count(engine, s.artifact) == first["artifacts"]
    assert count(engine, s.contract_check) == len(first["contracts"])


def test_a_run_zeus_folder_without_a_manifest_gets_its_stages_from_calls_and_files(engine):
    summary = importer.import_run(engine, FIXTURES / "run_zeus")
    assert summary["layout"] == "run_zeus" and summary["status"] == "unknown"
    stages = rows(engine, select(s.stage_run).order_by(s.stage_run.c.position))
    assert [st["stage"] for st in stages][:3] == ["setup", "concept", "ideas"]
    assert {st["status"] for st in stages} == {"found"}
    assert rows(engine, select(s.run))[0]["study_id"] == "affective_polarization"


def test_the_fixtures_pass_the_contracts_that_fixtures_yaml_checks_on_them(engine):
    summaries = importer.import_tree(engine, FIXTURES)
    layouts = {x["layout"]: x for x in summaries}
    assert set(layouts) >= {"zeus_run", "run_zeus"}
    assert layouts["zeus_run"]["contracts"] == {"setup": True, "unified_pipeline": True}
    assert len(layouts["run_zeus"]["contracts"]) >= 8 and all(layouts["run_zeus"]["contracts"].values())
    assert count(engine, s.artifact, s.artifact.c.contract_ok.is_(False)) == 0


def test_a_broken_module_shows_as_a_failed_contract_check_on_its_file(engine, tmp_path):
    """MVP criterion 3 (05, 9), on the store's side: a wrong column fails the check, and the file is named."""
    folder = tmp_path / "broken"
    shutil.copytree(FIXTURES / "zeus_run", folder)
    ideas = pd.read_parquet(folder / "ideas.parquet").drop(columns=["title"])
    ideas.to_parquet(folder / "ideas.parquet", index=False)
    summary = importer.import_run(engine, folder)
    assert summary["contracts"]["unified_pipeline"] is False
    check = rows(engine, select(s.contract_check).where(s.contract_check.c.contract == "unified_pipeline"))[0]
    assert any(p.startswith("ideas.parquet") and "title" in p for p in check["problems_json"])
    bad = rows(engine, select(s.artifact.c.path).where(s.artifact.c.contract_ok.is_(False)))
    assert [r["path"] for r in bad] == ["ideas.parquet"]


def test_a_failed_zeus_run_keeps_its_error(engine, tmp_path):
    folder = tmp_path / "failed"
    shutil.copytree(FIXTURES / "zeus_run", folder)
    manifest = json.loads((folder / "manifest.json").read_text())
    manifest["stages"] = {"setup": "complete", "concept": "complete", "ideas": "failed"}
    manifest["last_error"] = "the generator returned no usable ideas"
    (folder / "manifest.json").write_text(json.dumps(manifest))
    summary = importer.import_run(engine, folder, contracts=False)
    assert summary["status"] == "failed"
    run = rows(engine, select(s.run))[0]
    assert run["error"] == manifest["last_error"]


def test_the_literature_log_and_a_standalone_review_are_imported_as_calls(engine, tmp_path):
    folder = tmp_path / "lit"
    shutil.copytree(FIXTURES / "zeus_run", folder)
    (folder / "literature_llm_requests.jsonl").write_text("\n".join(json.dumps(r) for r in [
        {"request_id": "r1", "time": "2026-12-18T02:00:00+00:00", "model": "glm-5.3", "step": "step1"},
        {"request_id": "r2", "time": "2026-12-18T02:00:05+00:00", "model": "glm-5.3", "step": "step1"},
    ]) + "\n")
    (folder / "literature_llm_answers.jsonl").write_text(json.dumps(
        {"request_id": "r1", "latency_s": 4.5, "status": "ok", "usage": {"prompt_tokens": 900}}) + "\n")
    review_dir = folder / "ideas_review" / "run1"
    review_dir.mkdir(parents=True)
    known = json.loads((folder / "calls.jsonl").read_text().splitlines()[0])["call_id"]
    (review_dir / "reviews_raw.jsonl").write_text("\n".join(json.dumps(r) for r in [
        {"idea_id": "i1", "model_key": "glm", "model_name": "glm-5.3", "call_id": known,
         "timestamp_utc": "2026-12-18T02:01:00+00:00", "latency_sec": 2, "schema_valid": True},
        {"idea_id": "i2", "model_key": "glm", "model_name": "glm-5.3", "call_id": "standalone01",
         "timestamp_utc": "2026-12-18T02:02:00+00:00", "latency_sec": 3, "schema_valid": False,
         "error": "invalid JSON"},
    ]) + "\n")
    summary = importer.import_run(engine, folder, contracts=False)
    assert summary["calls_by_source"] == {"calls": 42, "literature": 2, "reviews": 1}
    lit = rows(engine, select(s.llm_call).where(s.llm_call.c.call_id == "r1"))[0]
    assert lit["latency_ms"] == 4500 and lit["prompt_tokens"] == 900
    assert lit["response_path"] == "literature_llm_answers.jsonl:1"
    unanswered = rows(engine, select(s.span).join(s.llm_call, s.llm_call.c.span_id == s.span.c.id)
                      .where(s.llm_call.c.call_id == "r2"))[0]
    assert unanswered["status"] == "no answer"
    review = rows(engine, select(s.span).join(s.llm_call, s.llm_call.c.span_id == s.span.c.id)
                  .where(s.llm_call.c.call_id == "standalone01"))[0]
    assert review["status"] == "error" and review["attrs_json"]["error"] == "invalid JSON"
    assert rows(engine, select(s.stage_run.c.stage).where(s.stage_run.c.id == review["stage_run_id"]))[0]["stage"] == "review"


def test_a_pointer_cannot_leave_the_run_folder(tmp_path):
    (tmp_path / "run").mkdir()
    (tmp_path / "secret.jsonl").write_text('{"key": "value"}\n')
    assert importer.read_pointer(tmp_path / "run", "../secret.jsonl:1") is None


def test_the_command_line_imports_lists_and_finds_a_call(tmp_path, capsys):
    db = f"sqlite:///{tmp_path / 'cli.db'}"
    assert cli.main(["--db", db, "import", str(FIXTURES / "zeus_run")]) == 0
    assert cli.main(["--db", db, "runs"]) == 0
    out = capsys.readouterr().out
    assert "zeus_run" in out and "complete" in out
    call_id = json.loads((FIXTURES / "zeus_run" / "calls.jsonl").read_text().splitlines()[0])["call_id"]
    assert cli.main(["--db", db, "call", call_id]) == 0
    assert '"messages"' in capsys.readouterr().out
    (tmp_path / "empty").mkdir()
    assert cli.main(["--db", db, "import", str(tmp_path / "empty")]) == 1
    assert cli.main(["--db", db, "import", str(tmp_path / "missing")]) == 1
