"""Step 2.6: the pages, on the module fixtures imported into a fresh store."""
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
def site(tmp_path, engine):
    root = tmp_path / "runs"
    for name in ("zeus_run", "run_zeus"):
        shutil.copytree(FIXTURES / name, root / name)
    importer.import_tree(engine, root)
    return TestClient(create_app(engine, roots=[root])), root, engine


def test_every_page_renders(site):
    client, root, _ = site
    assert "zeus_run" in client.get("/").text and "run_zeus" in client.get("/").text
    run = client.get("/runs/zeus_run")
    assert run.status_code == 200 and "Timeline" in run.text and "unified_pipeline" in run.text
    assert 'class="gantt"' in run.text
    calls = client.get("/runs/zeus_run/calls", params={"stage": "review"})
    assert calls.status_code == 200 and "evidence_review" in calls.text
    files = client.get("/runs/zeus_run/files")
    assert files.status_code == 200 and "ideas.parquet" in files.text
    assert "mock-a_r0_1" in client.get("/runs/zeus_run/files/ideas.parquet").text
    assert "&#34;run_id&#34;" in client.get("/runs/zeus_run/files/manifest.json").text
    assert client.get("/runs/run_zeus").status_code == 200
    assert client.get("/static/zeus_lab.css").status_code == 200


def test_a_call_id_in_a_table_leads_to_the_call_page_with_its_prompt(site):
    client, root, _ = site
    call_id = pd.read_parquet(root / "zeus_run" / "ideas.parquet")["call_id"].dropna().iloc[0]
    page = client.get("/find-call", params={"call_id": call_id})        # follows the redirect
    assert page.status_code == 200 and call_id in page.text
    assert "Prompt" in page.text and "ideas.parquet" in page.text       # cited by the ideas table
    assert client.get("/find-call", params={"call_id": "nope"}).status_code == 404


def test_a_missing_run_gets_an_html_page_and_the_api_keeps_json(site):
    client, _, _ = site
    page = client.get("/runs/nope")
    assert page.status_code == 404 and "Not found" in page.text
    assert client.get("/api/runs/nope").json() == {"detail": "no run 'nope'"}


def test_a_broken_module_shows_a_failed_contract_check_on_the_run_page(site, tmp_path):
    """MVP criterion 3 (05, 9): a wrong column shows as a failed contract check on the run page, with the file."""
    client, root, engine = site
    folder = root / "zeus_run"
    ideas = pd.read_parquet(folder / "ideas.parquet").drop(columns=["title"])
    ideas.to_parquet(folder / "ideas.parquet", index=False)
    importer.import_run(engine, folder)
    run = client.get("/runs/zeus_run").text
    assert "failed" in run and "ideas.parquet: required column &#39;title&#39; is missing" in run
    files = client.get("/runs/zeus_run/files").text
    assert "unified_pipeline 1.0 failed" in files


def test_run_page_shows_the_forensic_audit(tmp_path, engine):
    root = tmp_path / "runs"
    for name in ("zeus_run", "run_zeus"):
        shutil.copytree(FIXTURES / name, root / name)
    manifest_path = root / "zeus_run" / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    manifest["audit"] = {
        "status": "complete", "checks": 16, "flagged": 1, "toolkit_version": "1.102.0",
        "generated_at": "2026-12-19T14:39:06+00:00", "findings_file": "audit/forensic.jsonl",
        "verdicts": {"impossible": 1, "suspicious": 0, "indeterminate": 2, "consistent": 13},
        "credit": "The Metascience Observatory (2026). Forensic Metascience AI Toolkit (version 1.102.0)",
        "top": [{"id": "grim:mock-a/control", "label": "mean of arm mock-a/control", "verdict": "impossible",
                 "explanation": "2.91 is not k/8"}]}
    manifest_path.write_text(json.dumps(manifest))
    (root / "zeus_run" / "audit").mkdir()
    (root / "zeus_run" / "audit" / "forensic.jsonl").write_text('{"id": "grim:mock-a/control"}\n')
    importer.import_tree(engine, root)
    client = TestClient(create_app(engine, roots=[root]))
    page = client.get("/runs/zeus_run").text
    assert "Forensic audit" in page and "mean of arm mock-a/control" in page and "badge fail" in page
    assert "/files/audit/forensic.jsonl" in page and "Forensic Metascience AI Toolkit (version 1.102.0)" in page
    assert client.get("/runs/zeus_run/files/audit/forensic.jsonl").status_code == 200
    assert "Not audited" in client.get("/runs/run_zeus").text
