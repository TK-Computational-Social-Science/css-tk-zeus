"""Toy end-to-end run of the ported literature-review workflow (steps 1-7): no network, mock model.

Like Levente's tests/test_offline.R section 2 and tests/test_predictor_link.R: Semantic Scholar, full texts
and the generating prompts are stand-ins; everything else is the real code.
"""
import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

from zeus.litreview import fulltext as FT, llm, s2, workflow

INPUTS = Path(__file__).resolve().parent / "fixtures" / "litreview"


@pytest.fixture
def toy(tmp_path, monkeypatch):
    for k, v in dict(LLM_MOCK="1", OFFLINE="1", LLM_PARALLEL="1", EXPL_LIMIT="15", STEP_TRIES="1").items():
        monkeypatch.setenv(k, v)
    work = tmp_path / "work"
    (work / "inputs").mkdir(parents=True)
    for f in ("outcome.json", "mechanism.json"):
        shutil.copy(INPUTS / f, work / "inputs" / f)
    stub_literature(monkeypatch)
    return work, tmp_path / "out"


def stub_literature(monkeypatch):
    """Semantic Scholar, full texts and the generating prompts as stand-ins (the toy literature)."""
    concept = "affective political polarization"
    rows = []
    for i in range(1, 41):
        rows.append(dict(paperId=f"P{i}", title=f"{concept} and cause {i}", year=2015, venue="Journal", citations=100 - i,
                         authors="A. Author; B. Author", doi=f"10.1/{i}",
                         abstract=f"A study of {concept}. An experiment shows that leaders' warmth reduces {concept} " + " ".join(f"word{chr(97+i%26)}{c}x" for c in "abcdefghijklmnopqrstuvwxyz"),
                         pdf=None, fields="Psychology", url=None))
    for i in range(1, 21):
        rows.append(dict(paperId=f"V{i}", title=f"Elite civility and trust {i}", year=2018, venue="Journal", citations=50 - i,
                         authors="C. Author", doi=f"10.2/{i}", abstract=f"An experiment: party leaders' cross-party warmth raises political trust among voters. " + " ".join(f"v{i}{c}word" for c in "abcdefghijklmnopqrstuvwxyz"),
                         pdf=None, fields="Political Science", url=None))
    toy = s2.typed(pd.DataFrame(rows))
    W = s2.typed(pd.DataFrame([dict(paperId=f"W{i}", title=f"Elite civility and political trust, study {i}", year=2019, venue="J", citations=10+i,
              authors="D. Author", doi=f"10.3/{i}", abstract=f"Panel {i}: elite civility shapes political trust among {i*7} voters in country {i}. " + " ".join(f"w{i}{c}{c}q" for c in "abcdefghijklmnopqrst"),
              pdf=None, fields="Political Science", url=None) for i in range(1, 8)]))
    def sb(query, **kw):
        if "political trust" in query:
            return W.copy()
        if "polariz" in query.lower() or "polaris" in query.lower():
            return toy.head(40).copy()
        return toy.tail(20).copy()
    monkeypatch.setattr(s2, 'search_bulk', sb)
    monkeypatch.setattr(s2, 'search_relevant', lambda q, **kw: toy.head(10).copy())
    monkeypatch.setattr(s2, 'search_count', lambda q: 300)
    monkeypatch.setattr(s2, 'search_titles', lambda q, n=6: dict(total=300, titles=["Leaders and voters"]))
    monkeypatch.setattr(s2, 'search_snippets', lambda q, limit=20: pd.DataFrame(dict(corpusId=["1"], title=[""], section=[""], snippet=["A passage on leaders."], score=[1.0], query=[q])))
    monkeypatch.setattr(s2, 'get_papers', lambda ids, fields=None, raw=False: [dict(paperId="P1", corpusId=1)] if raw else toy.head(1).copy())
    monkeypatch.setattr(s2, 'recommend', lambda *a, **k: toy.iloc[25:30].copy())
    monkeypatch.setattr(s2, 'snowball', lambda *a, **k: toy.iloc[20:25].copy())
    def fw(*a, **k):
        d = toy.head(5).copy(); d["cited_by_n"] = [5,4,3,2,1]; d.attrs["n_lists"] = 4; d.attrs["n_lists_by_source"] = {}; return d
    monkeypatch.setattr(s2, 'foundational_works', fw)
    monkeypatch.setattr(s2, 'save_bibtex', lambda d, f: open(f, "w").write("\n".join(map(str, d["paperId"])) if "paperId" in d else ""))
    orig = llm.llm_json
    def fake(prompt, schema, system=None, effort="high"):
        p = schema.get("properties", {})
        if "predictor_definition" in p:
            return dict(predictor="elite civility", predictor_definition="Visible civility between leaders of opposing parties.",
                        predictor_terms=["elite civility", "cross-party warmth"], predictor_markers=["civilit*", "warmth"],
                        mechanism_terms=["vicarious contact", "extended contact"], mechanism_context=["group*"], opposite_terms=["elite incivility"],
                        domain_words=["voter*", "part*"], free_text_fields=["Political Science"])
        if "adjacent_outcome_terms" in p:
            return dict(adjacent_outcome_terms=["political trust", "social distance"], snippet_queries=["leaders warmth polarization", "elite civility trust"])
        if set(p) == {"terms"}:
            return dict(terms=["elite civility", "cross-party warmth"])
        if set(p) == {"off_topic"}:
            return dict(off_topic=[])
        return orig(prompt, schema, system, effort)
    monkeypatch.setattr(llm, 'llm_json', fake)
    def ftget(d, pdf=True):
        FT.FT_DIR.mkdir(parents=True, exist_ok=True)
        paths = []
        for pid in d["paperId"]:
            f = FT.ft_file(pid, ".txt"); f.write_text("# source: toy\n" + "\n".join(["Body of " + pid + " " + "x" * 80] * 600)); paths.append(str(f))
        return pd.DataFrame(dict(paperId=list(d["paperId"]), ft_source="toy", ft_path=paths))
    monkeypatch.setattr(FT, 'get', ftget)


def run(work, out, *args):
    return workflow.main([*args, "--work", str(work), "--output", str(out)])


def calls(out):
    f = out / "calls.jsonl"
    return len(f.read_text().splitlines()) if f.exists() else 0


def test_all_seven_steps(toy):
    work, out = toy
    assert run(work, out, "1", "2", "3") == 0
    rep = (out / "outcome" / "report.md").read_text()
    import re
    assert len(re.findall(r"(?m)^## (2[01]|1[0-9]|[1-9])\. ", rep)) == 21
    for f in ("topic_papers.csv", "concept_focus.json", "explanation_clusters.csv", "result.json"):
        assert (out / "outcome" / f).exists(), f
    assert run(work, out, "4", "5", "6", "7") == 0
    r2 = json.loads((out / "predictor" / "result.json").read_text())
    assert r2["effects"]["n_testing"] >= 1
    r3 = json.loads((out / "link" / "result.json").read_text())
    assert r3["n_relevant"] > 0 and r3["n_coded_in_step3"] > 0
    assert "## Causal and experimental studies" in (out / "link" / "report.md").read_text()
    status = json.loads((out / "run_status.json").read_text())
    assert status["ok"] and set(status["steps"]) == {"PREDICTOR TOPIC", "PREDICTOR CONCEPT", "EFFECTS", "LINK"}

    # a rerun asks the model nothing new
    n = calls(out)
    assert run(work, out, "7") == 0
    assert calls(out) == n

    # middle tier: the relevant studies are read again in full text
    assert run(work, out, "7", "--tier", "middle") == 0
    r3m = json.loads((out / "link" / "result.json").read_text())
    assert r3m["n_full_text"] > 0 and "†" in (out / "link" / "report.md").read_text()


def test_unknown_step_is_refused():
    with pytest.raises(SystemExit):
        workflow.parse_steps(["8"])
    assert workflow.parse_steps(["link", "Outcome-Topic"]) == ["1", "7"]


def test_zeus_run_with_the_python_literature_backend(tmp_path, monkeypatch):
    """zeus-run's literature handoff on the Python port: the concept review (steps 1-3), then per idea the
    mechanism review (steps 4-7), published under Zeus's stage names; the MemoryWiki review follows each."""
    from zeus.unified import run_unified
    for k, v in dict(OFFLINE="1", LLM_PARALLEL="1", EXPL_LIMIT="15", STEP_TRIES="1").items():
        monkeypatch.setenv(k, v)
    from zeus.litreview import memory as M
    for k in M.GENA_KEYS:
        monkeypatch.delenv(k, raising=False)
    stub_literature(monkeypatch)
    run = run_unified(root=tmp_path, literature_backend="python-mock", n_ideas=1, iteration_rounds=0, top_k=1, pair_bootstrap=0,
                      through="review", literature_memory_map=str(tmp_path / "maps" / "toy"))
    m = json.loads(run.path("manifest.json").read_text())
    assert m["stages"]["concept"] == "complete" and m["stages"]["review"] == "complete"
    evidence = run.read("evidence")
    assert len(evidence) == 2 and set(evidence["scope"]) == {"study", "idea"}
    concept_dir = run.dir / evidence.loc[evidence["scope"] == "study", "directory"].iloc[0]
    idea_dir = run.dir / evidence.loc[evidence["scope"] == "idea", "directory"].iloc[0]
    assert "Explanations" in (concept_dir / "step1_concept" / "report.md").read_text() or (concept_dir / "step1_concept" / "report.md").exists()
    assert (idea_dir / "step3_link" / "coded_studies.parquet").exists() and (idea_dir / "step2_predictor" / "result.json").exists()
    rec = json.loads((idea_dir / "manifest.json").read_text())
    assert rec["workflow_revision"].startswith("zeus.litreview") and rec["memory"]["map"]["path"].endswith("toy")
    assert run.path("literature_llm_requests.jsonl").exists()               # every model call of the workflow is logged
    from zeus import memory_map as MM
    assert len(MM.load_memory_map(tmp_path / "maps" / "toy")["evidence"]) > 0
    assert not list(run.dir.rglob("*.csv"))                                  # typed Parquet only
