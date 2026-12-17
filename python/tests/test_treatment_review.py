"""Michelle's pairwise treatment review (ported from R): the cases the mock models never produce.

The cross-language test in test_pipeline.py checks that Python gives R's results on the same run folder;
this one runs without R, with a scripted reviewer: an ethics flag from one reviewer, an unreadable
answer, a lowercase "tie", and an idea with a single text.
"""
import json

import pandas as pd
import pytest

import zeus
import zeus.steps

TEXTS = {"x1": "Text one, the strong one.", "x2": "Text two, the weak one.",
         "x3": "Text three, which invents a statistic.", "y1": "Text of the only arm of idea Y."}


def _slots(user: str) -> tuple[str, str]:
    """Which arms are in the Treatment A and Treatment B slots of a pairwise prompt."""
    a_part, b_part = user.split("########## Treatment B ##########")
    a = next(k for k, v in TEXTS.items() if v in a_part.split("########## Treatment A ##########")[1])
    b = next(k for k, v in TEXTS.items() if v in b_part)
    return a, b


def _reviewer(job: dict) -> str:
    user = job["messages"][1]["content"]
    if job["stage"] == "treatment_ethics":
        flagged = TEXTS["x3"] in user and job["model"] == "r2"          # only one of the two reviewers
        return json.dumps({"ethics_concern": flagged})
    a, b = _slots(user)
    if job["model"] == "r1" and job["replicate"] == 2 and a == "x2":
        return "I cannot decide."                                       # unreadable
    if job["model"] == "r2" and job["replicate"] == 2 and a == "x1":
        return json.dumps({"winner_mechanism": "a", "winner_purity": "tie", "winner": " tie ",
                           "reason": ["both", "equal"]})
    w = "A" if a == "x1" else "B"                                       # x1 always wins otherwise
    return f"Here:\n```json\n{json.dumps({'winner_mechanism': w, 'winner_purity': w, 'winner': w, 'reason': 'x1'})}\n```"


@pytest.fixture
def run(tmp_path, study_path, models_path, monkeypatch):
    run = zeus.start_run(study_path, root=tmp_path, run_id="tr", models=models_path)
    run.write("ideas.csv", pd.DataFrame({
        "idea_id": ["X", "Y"], "title": ["Idea X", "Idea Y"], "mechanism": ["m x", "m y"],
        "description": ["d x", "d y"], "predicted_direction": ["increase", "increase"]}))
    run.write("treatments.csv", pd.DataFrame({
        "arm_id": ["x1", "x2", "x3", "y1", "placebo", "control"],
        "idea_id": ["X", "X", "X", "Y", None, None],
        "arm_type": ["treatment"] * 4 + ["placebo", "control"],
        "text": [TEXTS["x1"], TEXTS["x2"], TEXTS["x3"], TEXTS["y1"], "A placebo text.", ""]}))
    jobs_seen = []

    def fake_chat_many(run, jobs):
        jobs_seen.extend(jobs)
        return [{"status": "ok", "output": _reviewer(j), "call_id": f"c{len(jobs_seen)}-{i}"}
                for i, j in enumerate(jobs)]

    monkeypatch.setattr(zeus.steps, "chat_many", fake_chat_many)
    run.jobs_seen = jobs_seen
    return run


def test_pairwise_review_ranks_and_excludes(run):
    ranking = zeus.review_treatments(run, ["r1", "r2"], replicates=2)
    jobs = run.jobs_seen
    assert sum(j["stage"] == "treatment_ethics" for j in jobs) == 8      # 4 texts x 2 reviewers
    assert sum(j["stage"] == "treatment_review" for j in jobs) == 8      # (x1,x2), (x2,x1) x 2 reviewers x 2
    # The ethics message is R's, character for character: R and Python share these cached calls.
    assert jobs[0]["messages"] == [
        {"role": "system", "content": "You are a research ethics reviewer. Flag texts that use deception, "
                                      "fear-mongering/harm, or invent facts, statistics, studies, named people, or quotes."},
        {"role": "user", "content": f"Text:\n{TEXTS['x1']}\n\nReply with only JSON: {{\"ethics_concern\": false}}"}]

    reviews = run.read("treatment_reviews.csv").fillna("")
    assert list(reviews.columns) == ["idea_id", "arm_a", "arm_b", "reviewer", "replicate", "winner_mechanism",
                                     "winner_purity", "winner", "reason", "call_id"]
    assert len(reviews) == 8 and "x3" not in set(reviews["arm_a"]) | set(reviews["arm_b"])
    assert reviews["winner"].value_counts().to_dict() == {"A": 3, "B": 3, "TIE": 1, "UNREADABLE": 1}
    tie = reviews[reviews["winner"] == "TIE"].iloc[0]
    assert (tie["winner_mechanism"], tie["winner_purity"], tie["reason"]) == ("A", "TIE", "both equal")

    r = ranking.set_index("arm_id")
    assert list(ranking["arm_id"]) == ["x1", "x2", "x3", "y1"]
    assert r.loc["x1", ["n_matches", "wins", "mean_score", "rank", "status"]].tolist() == [7, 6.5, 0.9286, 1, "accepted"]
    assert r.loc["x2", ["n_matches", "wins", "mean_score", "rank", "status"]].tolist() == [7, 0.5, 0.0714, 2, "rejected"]
    assert r.loc["x3", ["n_matches", "mean_score", "ethics_flags", "rank", "status"]].tolist() == [0, 0.0, 1, 3, "rejected"]
    assert r.loc["y1", ["n_matches", "mean_score", "rank", "status"]].tolist() == [0, 1.0, 1, "accepted"]

    design = zeus.select_design(run)
    assert set(design["arm_id"]) == {"x1", "x2", "y1", "placebo", "control"}   # x3 is never used


def test_rerun_replaces_comparisons(run):
    zeus.review_treatments(run, ["r1", "r2"], replicates=2)
    zeus.review_treatments(run, ["r1", "r2"], replicates=2)
    assert len(run.read("treatment_reviews.csv")) == 8                   # same keys: replaced, not appended


def test_no_treatments_is_an_error(run):
    with pytest.raises(RuntimeError, match="no treatment texts"):
        zeus.review_treatments(run, ["r1"], arms=["nope"])
