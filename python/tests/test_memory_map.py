"""The memory map: a store of checked literature that modules read from and write to."""
import json
import re
import shutil
import threading

import pytest

from zeus import memory_map as mm

from .conftest import ROOT

EXCERPT = ROOT / "examples" / "literature_review" / "map_excerpt"
PARITY = json.loads((ROOT / "examples" / "literature_review" / "parity.json").read_text(encoding="utf-8"))["memory"]


@pytest.fixture
def a_map(tmp_path):
    shutil.copytree(EXCERPT, tmp_path / "map_excerpt")
    return tmp_path / "map_excerpt"


def test_the_store_gives_the_recorded_answers(a_map):
    e = PARITY["expect"]
    added = mm.add_evidence(a_map, PARITY["rows"], source="parity")
    assert added["added"] == e["added"] and [x["title"] for x in added["skipped"]] == e["skipped"]
    assert mm.add_evidence(a_map, PARITY["rows"], source="parity")["added"] == e["added_again"] == []
    for n in PARITY["notes"]:
        mm.remember(a_map, n["kind"], n["text"], n["source"], **n["fields"])
    found = mm.find_evidence(a_map, question=PARITY["query"], max_rows=5)
    assert list(found["ref"]) == e["found"] and list(found["score"]) == e["found_scores"]
    hits = mm.recall(a_map, PARITY["query"])
    assert list(hits["id"]) == e["recall"] and list(hits["score"]) == e["recall_scores"]
    assert list(mm.recall(a_map, kind="idea")["id"]) == e["newest_ideas"]
    assert list(mm.recall(a_map, kind="idea", grade=0)["id"]) == e["bad_ideas"]
    which = mm.which_map(a_map, question=PARITY["query"])
    assert {k: which[k] for k in ("map", "coverage", "covered")} == e["which"]
    assert len(mm.load_memory_map(a_map)["evidence"]) == e["papers_after"]


def test_added_papers_are_appended_and_the_built_map_is_not_rewritten(a_map):
    before = (a_map / "evidence.json").read_bytes()
    out = mm.add_evidence(a_map, {"title": "A new paper", "finding": "It found something.", "claims": "C1"}, source="t")
    assert out == {"added": ["E349"], "skipped": []}
    assert (a_map / "evidence.json").read_bytes() == before                    # the built file is untouched
    line = json.loads((a_map / "added.jsonl").read_text(encoding="utf-8"))
    assert line["ref"] == "E349" and line["role"] == "background" and line["claims"] == ["C1"]
    assert line["added_by"] == "t" and line["added"].endswith("Z")
    row = mm.load_memory_map(a_map)["evidence"][-1]
    assert row["title"] == "A new paper" and not (a_map / ".lock").exists()
    assert "E349" in list(mm.find_evidence(a_map, question="a new paper found something")["ref"])


def test_rows_that_cannot_be_used_are_refused_and_nothing_is_written(a_map):
    good = {"title": "Good", "finding": "Fine."}
    for bad in ({"title": "No finding"}, {"title": "Bad claim", "finding": "x", "claims": ["C99"]},
                {"title": "Bad role", "finding": "x", "role": "proves"}):
        with pytest.raises(ValueError):
            mm.add_evidence(a_map, [good, bad], source="t")
    assert not (a_map / "added.jsonl").exists() and not (a_map / ".lock").exists()
    with pytest.raises(ValueError):
        mm.add_evidence(a_map, good, source=" ")
    with pytest.raises(FileNotFoundError):
        mm.add_evidence(a_map.parent, good, source="t")                         # a folder of maps is not a map


def test_notes_are_remembered_and_recalled(a_map):
    assert len(mm.recall(a_map)) == 0
    n1 = mm.remember(a_map, "idea", "Correct misperceptions of the other side.", "idea_review", grade=2, refs="E184")
    n2 = mm.remember(a_map, "result", "No effect of the cephalopod text.", "analysis", study_id="ap")
    assert (n1["id"], n2["id"]) == ("N1", "N2") and n1["refs"] == ["E184"]
    newest = mm.recall(a_map)
    assert list(newest["id"]) == ["N2", "N1"] and newest["score"].isna().all()
    hits = mm.recall(a_map, {"title": "Correcting misperceptions"})            # an idea as the query
    assert list(hits["id"]) == ["N1"] and hits["fields"][0] == {"grade": 2, "refs": ["E184"]}
    assert list(mm.recall(a_map, kind=["result"], study_id="ap")["id"]) == ["N2"]
    assert len(mm.recall(a_map, kind="result", study_id="other")) == 0
    for kind, text, source, fields in (("Idea!", "t", "s", {}), ("idea", " ", "s", {}), ("idea", "t", "", {}),
                                       ("idea", "t", "s", {"id": "N9"}), ("idea", "t", "s", {"refs": ["E99999"]})):
        with pytest.raises(ValueError):
            mm.remember(a_map, kind, text, source, **fields)
    assert len((a_map / "notes.jsonl").read_text(encoding="utf-8").splitlines()) == 2


def test_many_writers_at_once_lose_nothing(a_map):
    def write(i):
        mm.remember(a_map, "idea", f"idea number {i}", f"module_{i % 3}")
        mm.add_evidence(a_map, {"title": f"Paper number {i}", "finding": "x"}, source=f"module_{i % 3}")
    threads = [threading.Thread(target=write, args=(i,)) for i in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    notes = mm.recall(a_map, max_rows=100)
    assert sorted(notes["id"], key=lambda x: int(x[1:])) == [f"N{i}" for i in range(1, 13)]
    refs = [r["ref"] for r in mm.load_memory_map(a_map)["evidence"]]
    assert len(refs) == len(set(refs)) == 34 + 12


def test_which_map_and_the_command_line(a_map, capsys):
    maps = a_map.parent
    assert mm.which_map(maps, question="How do carbon taxes affect household energy use?")["covered"] == "not covered"
    w = mm.which_map(ROOT / "memory_maps", study=ROOT / "examples" / "affective_polarization" / "study.yaml")
    assert (w["map"], w["covered"]) == ("polarization_affect", "covered") and w["path"].endswith("polarization_affect")
    assert w["on_topic"] >= 10 and max(w["compared"], key=w["compared"].get) == "polarization_affect"
    repo = ROOT / "memory_maps"
    for question, its_map in (("Does perspective taking reduce hostility towards refugees?", "prejudice_immigrants"),
                              ("Does anger increase hostility towards the other party?", "polarization_affect"),
                              ("How does information about current spending change support for education spending?",
                               "school_funding")):
        got = mm.which_map(repo, question=question)
        assert (got["map"], got["covered"], got["on_topic"]) == (its_map, "covered", None), question
    # a study's map must be about its dependent variable: words known here and there are not enough
    known = mm.which_map(repo / "prejudice_immigrants", study={"dv_name": "Affective polarization"})
    assert known["on_topic"] < 3 and known["covered"] == "not covered"
    few = mm.which_map(repo, study={"dv_name": "Trust in government"})
    assert 3 <= few["on_topic"] < 10 and few["covered"] == "partly" and few["coverage"] == few["on_topic"] / 10
    assert mm.which_map(repo, question="Do octopuses dream?")["coverage"] == 0
    assert mm.which_map(repo, idea="Remind partisans of a shared national identity.")["coverage"] is None
    assert mm.main(["--map", str(maps)]) == 0 and "map_excerpt" in capsys.readouterr().out
    assert mm.main(["--map", str(maps), "--find", "Does anger make partisans hostile?", "--rows", "3"]) == 0
    assert "coverage" in capsys.readouterr().out


def test_a_long_definition_is_matched_by_its_first_paragraph():
    """The study files explain their concept in three paragraphs and cite their sources in the text. The rows
    found for a study are those of the paragraph that names the concept, so the papers that define it do
    not push out the papers that tested a treatment."""
    import yaml
    for name, own in [("affective_polarization", "polarization_affect"), ("prejudice_immigrants", "prejudice_immigrants"),
                      ("school_funding", "school_funding")]:
        study = yaml.safe_load((ROOT / "examples" / name / "study.yaml").read_text(encoding="utf-8"))
        text = study["concept_definition"]
        assert text.count("\n") == 2 and 150 <= len(text.split()) <= 400, name            # three paragraphs
        assert "https://" not in text and "References" not in text, name                   # cited in the text, no list
        assert len(re.findall(r"\([^()]*\b(?:19|20)\d{2}\)", text)) >= 5, name
        first = text.split("\n")[0]
        short = dict(study, concept_definition=first)
        long_rows = mm.find_evidence(ROOT / "memory_maps" / own, study=study, max_rows=25)
        assert list(long_rows["ref"]) == list(mm.find_evidence(ROOT / "memory_maps" / own, study=short, max_rows=25)["ref"])
        assert mm.which_map(ROOT / "memory_maps", study=study)["map"] == own
    assert "iyengar" not in mm.tokens(mm._no_citations("dislike of opponents (Iyengar, Sood and Lelkes 2012; Iyengar et al. 2019)."))
