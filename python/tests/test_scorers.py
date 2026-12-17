"""The idea grader and the citation predictor: separate modules that call our served scorers."""
import importlib.util
import json
import shutil
import socket
import threading

import pandas as pd
import pytest

from zeus import citation_predictor as cp
from zeus import idea_grader as ig
from zeus import served_scorer as ss

from .conftest import ROOT

EXCERPT = ROOT / "examples" / "literature_review" / "map_excerpt"
STUDY = ROOT / "examples" / "affective_polarization" / "study.yaml"
IDEAS = [
    {"idea_id": "A", "title": "What the other side really thinks",
     "intuition": "Partisans believe that supporters of the other party are far more extreme than they are.",
     "mechanism": "An accurate picture of the other side lowers the threat people feel, and with it their animosity.",
     "design": "A survey experiment: respondents see the real distribution of the other party's views, the "
               "control group sees nothing; the outcome is a feeling thermometer towards the other party."},
    {"idea_id": "B", "title": "A friendly conversation", "mechanism": "Contact with one member changes the image "
     "of the whole group.", "description": "Respondents read a warm exchange between two opposing partisans."},
]
PAPER = "Affective polarization and its remedies. " + "We field a survey experiment on partisan animosity. " * 60


def _service_module():
    spec = importlib.util.spec_from_file_location("scorer_service", ROOT / "tools" / "scorer_service.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _start(monkeypatch, key=""):
    m = _service_module()
    seen = []

    def counted(score):
        def f(text):
            seen.append(text)
            return score(text)
        return f

    def refuses(text):
        raise ValueError("the text is longer than the model can read")

    scorers = {name: counted(m.mock_scorer(classes)) for name, classes in m.MOCK_CLASSES.items()}
    scorers.update(broken=lambda text: {"p": [0.9, 0.9], "classes": ["a", "b"]}, refuses=refuses)
    server = m.serve(scorers, port=0, key=key)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("ZEUS_SCORER_URL", f"http://127.0.0.1:{server.server_address[1]}/v1")
    monkeypatch.delenv("ZEUS_SCORER_KEY", raising=False)
    return server, seen


@pytest.fixture
def service(monkeypatch):
    server, seen = _start(monkeypatch)
    yield seen
    server.shutdown()
    server.server_close()


def test_an_idea_is_put_in_the_format_the_grader_was_trained_on():
    text, complete = ig.idea_text(IDEAS[0])
    assert complete and text.split("\n")[0].startswith("Intuition: Partisans believe")
    assert [line.split(":")[0] for line in text.split("\n")] == ["Intuition", "Mechanism", "Design"]
    text, complete = ig.idea_text(IDEAS[1])                                # no intuition; description is the design
    assert not complete and text.startswith("Mechanism: Contact") and "\nDesign: Respondents read" in text
    assert ig.idea_text("Intuition: a\nMechanism: b\nDesign: c") == ("Intuition: a\nMechanism: b\nDesign: c", True)
    assert ig.idea_text("Just a sentence.") == ("Just a sentence.", False)
    with pytest.raises(ValueError):
        ig.grade_ideas([{"title": "nothing else"}], model="mock")
    with pytest.raises(ValueError):
        ig.grade_ideas([], model="mock")


def test_ideas_are_graded_through_the_service_and_logged_the_zeus_way(service, tmp_path):
    t = ig.grade_ideas(IDEAS, model="tk-idea-grader", out_dir=tmp_path, env_file=tmp_path / "no.env")
    assert list(t.columns) == ig.COLUMNS and list(t["idea_id"]) == ["A", "B"] and list(t["status"]) == ["ok", "ok"]
    assert list(t["complete"]) == [True, False] and set(t["label"]) <= set(ig.CLASSES)
    for r in t.to_dict("records"):
        p = [r["p_bad"], r["p_ok"], r["p_great"]]
        assert abs(sum(p) - 1) < 0.01 and r["grade"] == p.index(max(p)) and r["label"] == ig.CLASSES[r["grade"]]
        assert r["expected_grade"] == round(p[1] + 2 * p[2], 4) and r["scorer"] == "mock" and r["error"] is None
    assert sorted(service) == sorted(ig.idea_text(i)[0] for i in IDEAS)     # what the service was sent (in any order)
    calls = [json.loads(x) for x in (tmp_path / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(calls) == 2 and {c["stage"] for c in calls} == {"idea_grade"} and calls[0]["model"] == "tk-idea-grader"
    assert list(pd.read_csv(tmp_path / "idea_grades.csv")["label"]) == list(t["label"])
    again = ig.grade_ideas(pd.DataFrame(IDEAS), model="tk-idea-grader", out_dir=tmp_path, env_file=tmp_path / "no.env")
    assert len(service) == 2 and list(again["expected_grade"]) == list(t["expected_grade"])   # from the log
    pd.DataFrame(IDEAS).to_csv(tmp_path / "ideas.csv", index=False)           # a table of ideas on disk
    from_file = ig.grade_ideas(tmp_path / "ideas.csv", model="tk-idea-grader", out_dir=tmp_path, env_file=tmp_path / "no.env")
    assert len(service) == 2 and list(from_file["label"]) == list(t["label"]) and list(from_file["complete"]) == [True, False]


def test_a_grade_is_never_guessed(service, monkeypatch, tmp_path):
    env = tmp_path / "no.env"
    wrong = ig.grade_ideas(IDEAS, model="tk-paper-scorer", env_file=env)        # not a bad / ok / great scorer
    assert list(wrong["status"]) == ["failed"] * 2 and wrong["grade"].isna().all() and "31 classes" in wrong["error"][0]
    for name, message in (("scorer:broken", "sum to 1.800"), ("scorer:refuses", "longer than the model can read"),
                          ("scorer:nobody", "not served here")):
        got = ss.score_texts(name, ["a text"], "idea_grade", ig.CLASSES, env_file=env)[0]
        assert got["p"] is None and message in got["error"], got
    with pytest.raises(KeyError):
        ig.grade_ideas(IDEAS, model="no-such-name", env_file=env)
    with socket.socket() as s:                                                 # a port where nothing listens
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    monkeypatch.setenv("ZEUS_SCORER_URL", f"http://127.0.0.1:{port}/v1")
    down = ig.grade_ideas(IDEAS, model="tk-idea-grader", env_file=env)
    assert list(down["status"]) == ["failed"] * 2 and "cannot reach provider 'scorer'" in down["error"][0]
    monkeypatch.delenv("ZEUS_SCORER_URL")
    unset = ig.grade_ideas(IDEAS, model="tk-idea-grader", env_file=env)
    assert list(unset["status"]) == ["failed"] * 2 and "ZEUS_SCORER_URL" in unset["error"][0]
    for bad in ("not json", '{"p": [0.5]}', '{"p": [0.5, 0.5], "classes": ["a"]}', '{"p": [0.5, -0.5, 1.0]}', "[1]"):
        with pytest.raises(ValueError):
            ss.parse_scores(bad)


def test_the_service_asks_for_its_key_when_it_has_one(monkeypatch, tmp_path):
    server, seen = _start(monkeypatch, key="the-key")
    try:
        no_key = ig.grade_ideas(IDEAS[:1], model="tk-idea-grader", env_file=tmp_path / "no.env")
        assert no_key["status"][0] == "failed" and "HTTP 401" in no_key["error"][0] and not seen
        monkeypatch.setenv("ZEUS_SCORER_KEY", "the-key")
        assert ig.grade_ideas(IDEAS[:1], model="tk-idea-grader", env_file=tmp_path / "no.env")["status"][0] == "ok"
    finally:
        server.shutdown()
        server.server_close()


def test_graded_ideas_are_remembered_in_the_map_and_found_again(tmp_path):
    memory_map = pytest.importorskip("zeus.memory_map", reason="the memory map is on the branch Gena_memory_maps")
    load_memory_map, recall = memory_map.load_memory_map, memory_map.recall
    a_map = tmp_path / "maps" / "map_excerpt"
    shutil.copytree(EXCERPT, a_map)
    refs = {e["ref"] for e in load_memory_map(a_map)["evidence"]}
    first = ig.grade_ideas(IDEAS, model="mock", memory_map=a_map.parent, study=STUDY, remember=True)
    assert list(first["earlier"]) == ["", ""]                               # nothing was remembered before
    assert all(r and set(r.split()) <= refs for r in first["closest"])     # papers of the map, by their ids
    notes = recall(a_map, kind="idea")
    assert list(notes["id"]) == ["N2", "N1"] and set(notes["source"]) == {"idea_grader"}
    f = notes["fields"][1]
    assert (f["idea_id"], f["study_id"], f["label"], f["grade"]) == ("A", "affective_polarization",
                                                                    first["label"][0], first["grade"][0])
    assert f["refs"] == first["closest"][0].split() and notes["text"][1] == ig.idea_text(IDEAS[0])[0]
    assert len(recall(a_map, kind="idea", label=first["label"][0])) >= 1    # e.g. every idea graded bad
    alike = dict(IDEAS[0], idea_id="A2", design="The same correction, shown as a short video.")
    second = ig.grade_ideas([alike], model="mock", memory_map=a_map, study=STUDY)
    assert second["earlier"][0].split()[0] == "N1" and len(recall(a_map)) == 2    # found; nothing written this time
    with pytest.raises(ValueError):
        ig.grade_ideas(IDEAS, model="mock", remember=True)                 # nowhere to remember


def test_citations_are_predicted_for_papers(service, tmp_path):
    (tmp_path / "paper.md").write_text(PAPER, encoding="utf-8")
    t = cp.predict_citations([tmp_path / "paper.md", {"id": "draft 2", "text": PAPER + " A second study follows."}],
                             model="tk-paper-scorer", out_dir=tmp_path / "out", env_file=tmp_path / "no.env")
    assert list(t.columns) == cp.COLUMNS and list(t["paper_id"]) == ["paper", "draft 2"]
    assert list(t["status"]) == ["ok", "ok"] and sorted(service) == [PAPER, PAPER + " A second study follows."]
    for r in t.to_dict("records"):
        classes, p = json.loads(r["classes"]), json.loads(r["p"])
        assert classes == cp.MOCK_CLASSES and r["predicted"] == classes[p.index(max(p))] and r["p_predicted"] == max(p)
        assert 0 <= r["expected"] <= 30 and abs(r["p_cited"] - (1 - p[0])) < 1e-3 and r["words"] > 400
    assert len(pd.read_csv(tmp_path / "out" / "citation_predictions.csv")) == 2
    assert (tmp_path / "out" / "calls.jsonl").exists()
    assert cp.predict_citations(str(tmp_path / "paper.md"), model="mock")["paper_id"][0] == "paper"
    assert cp.predict_citations("A text given directly.", model="mock")["paper_id"][0] == "P1"
    assert (cp._number("30+"), cp._number("3"), cp._number("many")) == (30.0, 3.0, None)
    with pytest.raises(FileNotFoundError):
        cp.predict_citations(tmp_path / "missing.md", model="mock")
    with pytest.raises(ValueError):
        cp.predict_citations([{"id": "empty", "text": " "}], model="mock")
    failed = cp.predict_citations("A text.", model="scorer:refuses", env_file=tmp_path / "no.env")
    assert failed["status"][0] == "failed" and pd.isna(failed["predicted"][0]) and "longer than" in failed["error"][0]


def test_command_lines(tmp_path, capsys):
    pd.DataFrame(IDEAS).to_csv(tmp_path / "ideas.csv", index=False)
    (tmp_path / "paper.md").write_text(PAPER, encoding="utf-8")
    assert ig.main([str(tmp_path / "ideas.csv"), "--model", "mock", "--out", str(tmp_path / "g")]) == 0
    assert "expected_grade" in capsys.readouterr().out and (tmp_path / "g" / "idea_grades.csv").exists()
    assert cp.main([str(tmp_path / "paper.md"), "--model", "mock"]) == 0
    assert "p_cited" in capsys.readouterr().out


# --- inside a run: the idea grader at steps 1 and 2b, the citation predictor on the paper --------------------------

def _whole_run(tmp_path, name, study_path, population_path, models_path, **more):
    import zeus
    return zeus.run_zeus(study_path, population_path, ["mock-a", "mock-b"], ["mock-b", "mock-c"], ["mock-c"],
                         root=tmp_path, run_dir=None, n_ideas=3, review_replicates=2, iterate_attempts=2, top_k=2,
                         n_per_idea=2, n_personas=20, models=models_path, **more)


def test_a_run_grades_its_ideas_and_the_grades_count_in_their_order(service, tmp_path, study_path, population_path,
                                                                    models_path):
    from zeus.steps import rank_reviews
    seen = service
    plain = _whole_run(tmp_path / "plain", "plain", study_path, population_path, models_path)
    assert not plain.path("idea_grades.csv").exists() and not seen          # not asked for: nothing changes
    assert "rank_reviewers" not in plain.read("idea_ranking.csv").columns
    run = _whole_run(tmp_path / "graded", "graded", study_path, population_path, models_path,
                     idea_grader="tk-idea-grader")
    ideas, grades, ranking = run.read("ideas.csv"), run.read("idea_grades.csv"), run.read("idea_ranking.csv")
    assert (ideas["round"] > 0).any() and list(grades["idea_id"]) == list(ideas["idea_id"])   # steps 1 and 2b, once each
    assert len(seen) == len(ideas) and set(grades["status"]) == {"ok"} and set(grades["grade"]) <= {0, 1, 2}
    assert all("Mechanism: " in t and "\nDesign: A survey experiment." in t                 # the mock's descriptions
               and "The control group reads nothing." in t and run.study["survey_question"].strip() in t for t in seen)
    calls = [json.loads(line) for line in run.path("calls.jsonl").read_text().splitlines()]
    graded = {c["call_id"] for c in calls if c["stage"] == "idea_grade"}
    assert set(grades["call_id"]) == graded and len(graded) == len(ideas)   # every grade points at its logged call
    theirs = rank_reviews(run.read("idea_reviews.csv"), "idea_id").set_index("idea_id")       # what the reviewers decided
    mine = ranking.set_index("idea_id")
    assert list(ranking["rank"]) == list(range(1, len(ranking) + 1)) and set(mine.index) == set(theirs.index)
    assert (mine["status"] == theirs["status"].reindex(mine.index)).all()   # who is accepted stays with the reviewers
    assert (mine["rank_reviewers"] == theirs["rank"].reindex(mine.index)).all()
    assert list(ranking["status"]) == sorted(ranking["status"])             # accepted before rejected
    assert (mine["expected_grade"] == grades.set_index("idea_id")["expected_grade"].reindex(mine.index)).all()
    chosen = run.read("treatments.csv")["idea_id"].dropna().unique()
    assert set(chosen) == set(ranking["idea_id"].head(2))                   # the treatments follow the new order
    before = len(seen)
    assert len(ig.grade_run_ideas(run)) == len(ideas) and len(seen) == before      # nothing left to grade


def test_the_labelled_description_of_an_idea_gives_its_intuition_and_design(service, tmp_path, study_path,
                                                                           models_path):
    """The idea prompts ask for "Intuition: ... Plan: ... Ideal outcome: ..." in description; the grader
    reads the intuition as its own part and the plan as the design."""
    import zeus
    assert ig.split_description("Intuition: people copy peers. Plan: show what peers do. Ideal outcome: more "
                                "support.") == ("people copy peers.", "show what peers do.")
    assert ig.split_description("Just a plain description.") == ("", "Just a plain description.")
    assert ig.split_description(None) == ("", "")
    run = zeus.start_run(study_path, root=tmp_path, models=models_path)
    run.write("ideas.csv", pd.DataFrame([
        {"idea_id": "x", "title": "Peers", "mechanism": "Social norms.", "predicted_direction": "increase",
         "description": "Intuition: people copy peers. Plan: show what peers do. Ideal outcome: more support."},
        {"idea_id": "y", "title": "Plain", "mechanism": "Attention.", "predicted_direction": "increase",
         "description": "A short neutral text."}]))
    grades = ig.grade_run_ideas(run)
    assert list(grades["complete"]) == [True, False] and set(grades["status"]) == {"ok"}
    first = next(t for t in service if "Social norms." in t)
    assert first.startswith("Intuition: people copy peers.\nMechanism: Social norms.\nDesign: A survey experiment.")
    assert "show what peers do" in first and "Ideal outcome" not in first and "Intuition: people" not in first[12:]


def test_no_step_calls_the_citation_predictor():
    """The citation predictor waits for a step that writes a paper: nothing in the pipeline uses it yet."""
    for f in sorted((ROOT / "python" / "src" / "zeus").glob("*.py")):
        if f.stem not in ("citation_predictor", "served_scorer"):
            assert "citation_predictor" not in f.read_text(encoding="utf-8"), f.name


def test_the_order_is_shared_between_the_reviewers_and_the_grader(tmp_path, study_path, models_path, capsys):
    import zeus
    run = zeus.start_run(study_path, root=tmp_path, models=models_path)
    ranking = pd.DataFrame({"idea_id": list("abcde"), "n_reviews": 4, "n_accept": [4, 3, 3, 1, 0],
                            "mean_score": [30.0, 25, 20, 9, 5], "ethics_flags": 0, "rank": [1, 2, 3, 4, 5],
                            "status": ["accepted"] * 3 + ["rejected"] * 2})
    grades = pd.DataFrame({"idea_id": list("abcde"), "status": "ok", "grade": [0, 2, 1, 0, 2],
                           "expected_grade": [0.2, 1.5, 0.9, 0.1, 1.9]})
    run.write("idea_ranking.csv", ranking)
    run.write("idea_grades.csv", grades)
    # accepted: reviewers a b c, grader b c a -> means a 2, b 1.5, c 2.5. rejected: d and e tie -> the reviewers' order
    for _ in range(2):                                                      # a second call changes nothing
        r = ig.rank_with_grades(run)
        assert list(r["idea_id"]) == list("bacde") and list(r["rank"]) == [1, 2, 3, 4, 5]
        assert list(r["rank_reviewers"]) == [2, 1, 3, 4, 5] and list(r["grade"]) == [2, 0, 1, 0, 2]
        assert list(run.read("idea_ranking.csv")["idea_id"]) == list("bacde")
    assert list(ig.rank_with_grades(run, weight=0)["idea_id"]) == list("abcde")       # the reviewers alone
    assert list(ig.rank_with_grades(run, weight=1)["idea_id"]) == list("bcaed")       # the grader alone, within accepted / rejected
    with pytest.raises(ValueError):
        ig.rank_with_grades(run, weight=2)
    run.write("idea_ranking.csv", ranking)
    run.write("idea_grades.csv", grades.assign(status=["ok"] * 4 + ["failed"]))        # one idea has no grade
    r = ig.rank_with_grades(run)
    assert list(r["idea_id"]) == list("abcde") and "rank_reviewers" not in r.columns
    assert "the order stays the reviewers'" in capsys.readouterr().out


def test_a_run_goes_on_when_the_scorer_cannot_be_reached(monkeypatch, tmp_path, study_path, population_path, models_path):
    with socket.socket() as s:                                                 # a port where nothing listens
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    monkeypatch.setenv("ZEUS_SCORER_URL", f"http://127.0.0.1:{port}/v1")
    run = _whole_run(tmp_path, "unreachable", study_path, population_path, models_path, idea_grader="tk-idea-grader")
    grades = run.read("idea_grades.csv")
    assert set(grades["status"]) == {"failed"} and grades["grade"].isna().all() and grades["error"].notna().all()
    assert run.path("analysis.csv").exists() and len(grades) == len(run.read("ideas.csv"))
    assert "rank_reviewers" not in run.read("idea_ranking.csv").columns     # no grades: the order stays the reviewers'


def test_the_paper_of_a_run_gets_its_prediction(service, tmp_path, study_path, models_path):
    import zeus
    seen = service
    run = zeus.start_run(study_path, root=tmp_path, models=models_path)
    with pytest.raises(RuntimeError, match="no paper"):
        cp.predict_run_citations(run)
    run.path("report.md").write_text(PAPER, encoding="utf-8")
    t = cp.predict_run_citations(run)
    assert list(t["paper_id"]) == ["report.md"] and t["status"][0] == "ok" and [x.strip() for x in seen] == [PAPER.strip()]
    calls = [json.loads(line) for line in run.path("calls.jsonl").read_text().splitlines()]
    assert [c["call_id"] for c in calls if c["stage"] == "citation_prediction"] == list(t["call_id"])
    run.path("report.md").write_text(PAPER + " A second draft.", encoding="utf-8")
    t = cp.predict_run_citations(run, "report.md")
    assert len(t) == 1 and len(seen) == 2                                   # a new draft replaces the row


# --- the test set of ideas of known quality ----------------------------------------------------------------------

_TEST_SETS = sorted((ROOT / "tests" / "idea_test_set").glob("*/*/ideas.csv"))


def test_there_is_a_test_set_of_ideas():
    assert _TEST_SETS, "no test set of ideas"


@pytest.mark.parametrize("path", _TEST_SETS, ids=[p.parent.name for p in _TEST_SETS])
def test_the_idea_test_set_is_whole_and_is_put_to_the_grader_as_inside_a_run(path):
    """tests/idea_test_set/<study>/<set>/ideas.csv: ideas from horrible (1) to brilliant (10), as many of each quality, every field filled,
    none of them saying how good it is; and the design the grader is given for them is the study's own."""
    from zeus.config import load_study
    t = pd.read_csv(path)
    written = t["call_id"].astype(str).str.fullmatch("[0-9a-f]{16}")         # rows a model wrote; ideas_review
    gen = t[written]                                                           # appended hand-made smoke-test rows
    assert len(gen) >= 10 and sorted(gen["intended_quality"]) == sorted(list(range(1, 11)) * (len(gen) // 10)), path
    for col in ["idea_id", "title", "intuition", "mechanism", "description", "predicted_direction", "flaw", "call_id"]:
        assert t[col].notna().all() and t[col].astype(str).str.strip().str.len().gt(0).all(), (path, col)
    assert t["idea_id"].is_unique and set(t["predicted_direction"]) <= {"increase", "decrease"}, path
    if (path.parent / "calls.jsonl").exists():                             # fetched: tools/fetch_idea_scoring_data.py
        calls = [json.loads(line) for line in (path.parent / "calls.jsonl").read_text().splitlines()]
        assert set(gen["call_id"]) <= {c["call_id"] for c in calls}, path    # the call that wrote them is kept
    study = load_study(ROOT / "examples" / path.parent.parent.name / "study.yaml")
    text, complete = ig.idea_text({"intuition": t["intuition"][0], "mechanism": t["mechanism"][0],
                                   "design": ig.run_design(study, t["description"][0])})
    assert complete and "The control group reads nothing." in text and study["survey_question"].strip() in text
