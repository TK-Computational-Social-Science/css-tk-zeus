"""The MemoryWiki literature review (zeus.litreview.memory): HyDE, supporting/opposing queries, expansion,
the memory map and the hand-over to Gena's wiki and dream scripts. Mock model, stand-in searches."""
import json

import pandas as pd
import pytest

from zeus import memory_map as MM
from zeus.litreview import llm, memory as M, s2

INPUTS = dict(concept="affective polarization", definition="Dislike of supporters of other parties.", desired_direction="decrease",
              survey_item=dict(question="I dislike them.", response_options=[dict(label="No", score=1), dict(label="Yes", score=2)]))


def paper(i, title, abstract, cites=10):
    return dict(paperId=f"P{i}", title=title, year=2020, venue="J", citations=cites, authors="A. Author; B. Author", doi=f"10.1/{i}",
                abstract=abstract + " " + " ".join(f"w{i}{c}" for c in "abcdefghij"), pdf=None, fields="Political Science", url=None)


LIT = s2.typed(pd.DataFrame([
    paper(1, "Elite civility reduces affective polarization", "A survey experiment: warm leaders reduce affective polarization among voters."),
    paper(2, "Contact and affective polarization", "Cross-party contact lowers affective polarization in a panel of citizens."),
    paper(3, "Cooking with butter", "A recipe study of butter in pastry."),
    paper(4, "No effect of elite cues on polarization", "A preregistered replication finds no effect of elite civility on affective polarization."),
    paper(5, "Meta-analysis of depolarization", "A meta-analysis shows depolarization interventions reduce affective polarization modestly."),
]))


@pytest.fixture
def stubs(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_MOCK", "1")
    monkeypatch.setenv("OFFLINE", "1")
    monkeypatch.setenv("LLM_PARALLEL", "1")
    for k in M.GENA_KEYS:
        monkeypatch.delenv(k, raising=False)
    llm.setup(tmp_path, log_file=tmp_path / "calls.jsonl")
    asked = []

    def relevant(q, max_results=100, **kw):
        asked.append(q)
        if "against" in q or "null" in q:
            return LIT[LIT["paperId"] == "P4"].copy()
        if "replication" in q or "meta" in q:
            return LIT[LIT["paperId"] == "P5"].copy()
        return LIT[LIT["paperId"].isin(["P1", "P2", "P3"])].copy()
    monkeypatch.setattr(s2, "search_relevant", relevant)
    monkeypatch.setattr(s2, "search_bulk", lambda q, **kw: LIT[LIT["paperId"].isin(["P1", "P2"])].copy())
    orig = llm.llm_json

    def fake(prompt, schema, system=None, effort="high"):
        p = schema.get("properties", {})
        if "abstracts" in p:
            return dict(abstracts=["Leaders' warmth toward the other party reduces affective polarization among voters in a survey experiment.",
                                   "Contact between partisans lowers affective polarization over time."],
                        phrases=["affective polarization", "elite civility"])
        if "supporting" in p:
            return dict(claims=["Elite civility reduces affective polarization."], supporting=["replication elite civility polarization", "meta analysis depolarization"],
                        opposing=["evidence against elite cues polarization", "null effect elite civility"])
        return orig(prompt, schema, system, effort)
    monkeypatch.setattr(llm, "llm_json", fake)
    return asked


def test_hyde_ranks_by_closeness_to_the_hypothetical_abstracts(tmp_path, stubs):
    h = M.hyde("Do warm elites reduce affective polarization?", ["affective polarization"], tmp_path / "m")
    assert h["abstracts"] and "affective polarization" in h["phrases"]
    assert list(h["initial"]["paperId"])[-1] == "P3"                 # the off-topic paper comes last
    assert (tmp_path / "m" / "initial_papers.csv").exists()
    n = len(stubs)
    M.hyde("Do warm elites reduce affective polarization?", ["affective polarization"], tmp_path / "m")
    assert len(stubs) == n                                           # searches are reused


def test_the_whole_chain_creates_a_map_and_hands_the_wiki_to_gena(tmp_path, stubs):
    r = M.lit_review("Do warm elites reduce affective polarization?", ["affective polarization"], tmp_path / "m", INPUTS,
                     map_dir=tmp_path / "maps" / "toy", dream_after=True)
    st = r["stages"]
    assert st["queries"] == dict(n_supporting=2, n_opposing=2)
    assert st["expand"]["supporting"] == 1 and st["expand"]["opposing"] == 1     # P5 and P4 come from the queries
    doc = MM.load_memory_map(tmp_path / "maps" / "toy")                 # a map zeus.memory_map accepts
    roles = {r["title"]: r["role"] for r in doc["evidence"]}
    assert roles["No effect of elite cues on polarization"] == "contradict"
    assert st["map"]["created"] and st["wiki"]["status"] == "skipped" and st["dream"]["status"] == "skipped"
    todo = json.loads((tmp_path / "m" / "wiki_todo.json").read_text())
    assert [t["command"].split()[1] for t in todo] == ["dream.py", "wiki.py", "dream.py"]   # a new map: dream, then build; then the dream asked for
    work = tmp_path / "maps" / ".toy_work"
    assert (work / "wiki.py").read_text() == (M.MAP_BUILD / "wiki.py").read_text() and (work / "study.yaml").exists() and json.loads((work / "concept.json").read_text())["concept"] == INPUTS["concept"]


def test_a_second_review_expands_the_map_and_takes_the_new_papers_in(tmp_path, stubs, monkeypatch):
    mp = tmp_path / "maps" / "toy"
    M.lit_review("Do warm elites reduce affective polarization?", ["affective polarization"], tmp_path / "a", INPUTS, map_dir=mp, wiki=False)
    n = len(MM.load_memory_map(mp)["evidence"])
    (mp / "wiki").mkdir()
    (mp / "wiki" / "index.md").write_text("# Index\n")
    more = s2.typed(pd.DataFrame([paper(9, "Warm leaders in Germany and affective polarization", "A field experiment in Germany: warm leaders reduce affective polarization.")]))
    monkeypatch.setattr(s2, "search_bulk", lambda q, **kw: pd.concat([LIT[LIT["paperId"].isin(["P1"])], more], ignore_index=True))
    ran = []
    r = M.lit_review("Do warm leaders reduce affective polarization in Europe?", ["affective polarization", "europe"], tmp_path / "b", INPUTS,
                     map_dir=mp, run=lambda cmd, cwd, log: ran.append(cmd) or dict(status="ok"))
    assert r["stages"]["map"]["created"] is False and len(MM.load_memory_map(mp)["evidence"]) > n
    assert ran and ran[0][1:3] == ["wiki.py", str(mp.resolve())] and ran[0][3] == "take_in"
    taken = json.loads((tmp_path / "b" / "wiki_papers.json").read_text())
    assert any("Germany" in p["title"] for p in taken) and not any(p["title"].startswith("Elite civility reduces") for p in taken)


def test_gena_scripts_find_the_concept_in_the_work_folder(tmp_path):
    import subprocess, sys
    w = M.gena_workdir(tmp_path / "maps" / "toy", INPUTS)
    out = subprocess.run([sys.executable, "-c", "import derive_structure as DS, wiki, dream; print(DS.CONCEPT)"], cwd=w, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr[-800:]
    assert out.stdout.strip() == INPUTS["concept"]
