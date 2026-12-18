"""Step 1.8: Levente's literature workflow v2, pinned and run through the zeus.literature adapter.

These tests need no R: a stand-in `Rscript` on PATH plays the workflow v2 (its arguments, its key
files, its output folders). The real workflow runs only where R is installed (test_unified.py).
"""
import json
import os
import stat
import subprocess
import sys

import pandas as pd
import pytest

import zeus
from zeus import literature as lit

from .conftest import ROOT

# A stand-in for Rscript: records what it was given, then writes what workflow v2 writes.
FAKE_RSCRIPT = r'''#!{python}
import json, os, sys
from pathlib import Path
script, *args = sys.argv[1:]
work = Path(script).parent
tier = args[args.index("--tier") + 1]
steps = [a for a in args[:args.index("--tier")]]
seen = {{name: (work / name).read_text().strip() for name in
        (".key", ".env", ".openalex_key", ".core_key", ".zeus_llm_key") if (work / name).exists()}}
with open(os.environ["FAKE_R_LOG"], "a") as f:
    f.write(json.dumps({{"steps": steps, "tier": tier, "files": seen,
                        "env": {{k: os.environ.get(k) for k in ("LLM_MOCK", "LLM_LINK", "LLM_KEY_FILE", "LLM_MODEL")}},
                        "step1_restored": (work / "output/step1_concept/explanation_findings.csv").exists()}}) + "\n")
for step in steps:
    name = {{"1": "step1_concept", "2": "step2_predictor", "3": "step3_link"}}[step]
    out = work / "output" / name
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text(f"# Step {{step}}\n\nSmith et al. (2020) found it.\n")
    (out / "key_papers.bib").write_text(
        "@Article{{Smith2020Warm,\n title = {{Warmth}},\n doi = {{10.1/abc}},\n year = {{2020}}\n}}\n\n"
        "@Book{{Jones2019Hate,\n title = {{Hate}}\n}}\n")
    papers = "paperId,title,year,citations\n" + "\n".join(f'"p{{step}}{{i}}","Paper {{i}}",2020,{{i}}' for i in range(3)) + "\n"
    if step == "3":
        (out / "candidates.csv").write_text(papers)
        (out / "coded_studies.csv").write_text("paperId,title,relevance_used\n\"p30\",\"Paper 0\",direct\n")
        files = {{"report": "report.md", "studies": "coded_studies.csv", "candidates": "candidates.csv",
                 "bibtex": "key_papers.bib"}}
        result = {{"step": 3, "tier": tier, "n_candidates": 3, "n_coded": 3, "n_relevant": 1, "files": files}}
    else:
        (out / "all_papers.csv").write_text(papers)
        result = {{"step": int(step), "n_papers": 3,
                  "files": {{"report": "report.md", "papers": "all_papers.csv", "bibtex": "key_papers.bib"}}}}
    if step == "1":
        (out / "explanation_findings.csv").write_text("paperId,predictor,result\n\"p10\",contact,NA\n")
        (out / "codings").mkdir(exist_ok=True)
        (out / "codings" / "batch1.json").write_text("[]")
        (out / "fulltext").mkdir(exist_ok=True)
        (out / "fulltext" / "p10.pdf").write_bytes(b"%PDF")
    (out / "result.json").write_text(json.dumps(result))
'''


@pytest.fixture
def workflow(tmp_path, monkeypatch):
    """A workflow v2 folder with its own .key, and Rscript replaced by the stand-in."""
    root = tmp_path / "workflow"
    (root / "R").mkdir(parents=True)
    (root / "run_workflow.R").write_text('# Rscript run_workflow.R 1 --tier middle\nrun <- "--tier"\n')
    (root / "R" / "step1_concept.R").write_text("# step 1\n")
    (root / ".key").write_text("s2-key-of-the-workflow\n")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fake = bin_dir / "Rscript"
    fake.write_text(FAKE_RSCRIPT.format(python=sys.executable))
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "r_calls.jsonl"
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv(lit.WORKFLOW_ENV, str(root))
    monkeypatch.setenv("FAKE_R_LOG", str(log))
    for name in ("S2_API_KEY", "OPENALEX_API_KEY", "CORE_API_KEY", "ZEUS_LITERATURE_BASE_URL",
                 "ZEUS_LITERATURE_API_KEY", "ZEUS_LITERATURE_MODEL"):
        monkeypatch.delenv(name, raising=False)
    return root, lambda: [json.loads(x) for x in log.read_text().splitlines()]


def _literature(tmp_path, study_path, models_path, **more):
    run = zeus.start_run(study_path, root=tmp_path / "runs", models=models_path)
    return run, lit.Literature(run, backend="r-mock", max_search_requests=10, max_code=5, fingerprint="f", **more)


def test_the_v2_workflow_runs_with_its_keys_and_tier_and_is_published(workflow, tmp_path, study_path, models_path,
                                                                     monkeypatch):
    root, calls = workflow
    monkeypatch.setenv("OPENALEX_API_KEY", "oa-key")
    monkeypatch.setenv("S2_API_KEY", "s2-key-of-zeus")              # the workflow's own .key wins
    monkeypatch.setenv("ZEUS_LITERATURE_BASE_URL", "https://llm.example/v1/chat/completions")
    monkeypatch.setenv("ZEUS_LITERATURE_API_KEY", "llm-key")
    monkeypatch.setenv("ZEUS_LITERATURE_MODEL", "glm-5.3")
    assert lit.workflow_interface(root) == "v2"
    run, literature = _literature(tmp_path, study_path, models_path, tier="middle")
    concept = literature.review()
    (call,) = calls()
    assert call["steps"] == ["1"] and call["tier"] == "middle"
    assert call["files"] == {".key": "s2-key-of-the-workflow", ".openalex_key": "oa-key", ".zeus_llm_key": "llm-key"}
    assert call["env"] == {"LLM_MOCK": "1", "LLM_LINK": "https://llm.example/v1", "LLM_KEY_FILE": ".zeus_llm_key",
                           "LLM_MODEL": "glm-5.3"}
    step1 = concept.directory / "step1_concept"
    assert concept.record["status"] == "complete" and concept.record["tier"] == "middle"
    assert concept.record["workflow_revision"] is None                 # the stand-in folder is no git checkout
    assert (step1 / "all_papers.parquet").exists() and "Smith et al. (2020)" in concept.summary(1)
    bib = json.loads((step1 / "bibliography.json").read_text())
    assert len(bib) == 2 and all(k.startswith("zeus_") for k in bib) and "Warmth" in (step1 / "key_papers.bib").read_text()
    cites = pd.read_parquet(step1 / "citations.parquet")
    assert sorted(cites["paper_id"]) == ["bib:Jones2019Hate", "bib:Smith2020Warm"]
    assert set(cites["status"]) == {"resolved"} and "10.1/abc" in set(cites["doi"])
    kept = step1 / lit.KEPT
    assert (kept / "explanation_findings.csv.parquet").exists() and (kept / "codings" / "batch1.json").exists()
    assert not list(run.dir.rglob("*.csv")) and not list(run.dir.rglob("*.pdf"))    # typed tables only, no full texts
    for name in lit.SECRET_FILES + (lit.LLM_KEY_FILE,):                # no key is left anywhere in the run
        assert not list(run.dir.rglob(name)), name
    assert not any("key" in p.read_text(errors="ignore") and "s2-key" in p.read_text(errors="ignore")
                   for p in run.dir.rglob("*") if p.is_file())

    idea = {"idea_id": "I1", "mechanism": "Warm leaders signal that the other side is acceptable.", "revision": 1}
    evidence = literature.review(concept=concept, idea=idea)
    second = calls()[1]
    assert second["steps"] == ["2", "3"] and second["step1_restored"]      # step 3 reads step 1's own files
    assert evidence.record["status"] == "complete" and evidence.record["papers"] == 3
    assert (evidence.directory / "step3_link" / "coded_studies.parquet").exists()
    assert literature.review(concept=concept, idea=idea).record == evidence.record and len(calls()) == 2   # reused


def test_without_the_workflow_folder_the_message_says_how_to_get_it(monkeypatch, tmp_path):
    monkeypatch.delenv(lit.WORKFLOW_ENV, raising=False)
    monkeypatch.setattr(lit, "PINNED_DIR", tmp_path / "nothing")
    with pytest.raises(ValueError, match="fetch_literature_workflow.py"):
        lit.workflow_dir()


def test_a_failed_run_leaves_no_keys(workflow, tmp_path, study_path, models_path, monkeypatch):
    root, _ = workflow
    (root.parent / "bin" / "Rscript").write_text("#!/bin/sh\necho 'Semantic Scholar refused' >&2\nexit 3\n")
    monkeypatch.setenv("ZEUS_LITERATURE_BASE_URL", "https://llm.example/v1")
    monkeypatch.setenv("ZEUS_LITERATURE_API_KEY", "llm-key")
    run, literature = _literature(tmp_path, study_path, models_path)
    with pytest.raises(RuntimeError, match="Semantic Scholar refused"):
        literature.review()
    for name in lit.SECRET_FILES + (lit.LLM_KEY_FILE,):
        assert not list(run.dir.rglob(name)), name


def test_the_tier_is_checked(tmp_path, study_path, models_path):
    with pytest.raises(ValueError, match="literature_tier"):
        _literature(tmp_path, study_path, models_path, tier="slowest")
    from zeus.unified import _settings
    with pytest.raises(ValueError, match="literature_tier"):
        _settings({"literature_tier": "slowest"}, tmp_path)


def test_the_pin_names_a_commit_and_its_files():
    m = json.loads((ROOT / "tools" / "literature_workflow.json").read_text())
    assert m["source"]["branch"] == "levente/lit-review-v2" and len(m["source"]["commit"]) == 40
    assert m["target"] == "modules/literature_workflow"
    paths = {f["path"]: f for f in m["files"]}
    assert {"run_workflow.R", "R/step1_concept.R", "R/step2_predictor.R", "R/step3_link.R"} <= set(paths)
    assert all(len(f["sha256"]) == 64 and f["bytes"] > 0 and f["group"] in {"code", "inputs", "docs", "tests"}
               for f in m["files"])
    assert not any(p.startswith("examples/example_runs") or p in lit.SECRET_FILES for p in paths)
    ignored = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", "modules/literature_workflow/run_workflow.R"])
    assert ignored.returncode == 0                                     # the fetched copy never enters git


def test_the_fetched_folder_matches_the_pin():
    m = json.loads((ROOT / "tools" / "literature_workflow.json").read_text())
    if not (ROOT / m["target"] / "run_workflow.R").exists():
        pytest.skip("not fetched: python tools/fetch_literature_workflow.py")
    # only the groups that were fetched: CI fetches "code" alone (python-tests), a full fetch has all four
    fetched = sorted({f["group"] for f in m["files"] if (ROOT / m["target"] / f["path"]).exists()})
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "fetch_literature_workflow.py"), "--check", *fetched],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert lit.workflow_interface(ROOT / m["target"]) == "v2"
