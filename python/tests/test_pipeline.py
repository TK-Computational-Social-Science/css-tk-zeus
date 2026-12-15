import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

import zeus
from zeus.llm import BudgetExceeded, cache_key

from .conftest import ROOT

# Shared with r/tests/testthat/test-zeus.R: R and Python must compute the same key.
KEY_UTF8 = "119c3e274e70b8cbe60e8a3088e81a193c8f5776216ca09aa197dcba9959cf5f"


def small_run(tmp_path, study_path, population_path, models_path, design="within"):
    run = zeus.start_run(study_path, root=tmp_path, run_id="t", models=models_path)
    zeus.generate_ideas(run, ["mock-a", "mock-b"], n=4)
    zeus.review_ideas(run, ["mock-b", "mock-c"], replicates=3)
    zeus.iterate_ideas(run, "mock-a", ["mock-b", "mock-c"], replicates=3, max_attempts=2)
    zeus.generate_treatments(run, "mock-a", top_k=2, n_per_idea=3)
    zeus.review_treatments(run, ["mock-b", "mock-c"], replicates=3)
    zeus.select_design(run)
    zeus.sample_personas(run, zeus.load_population(population_path), n=40, seed=1)
    zeus.simulate_responses(run, ["mock-c"], design=design)
    zeus.analyze(run)
    zeus.plot_results(run)
    return run


def test_cache_key_is_language_neutral():
    msgs = [{"role": "system", "content": "Árvíztűrő tükörfúrógép"},
            {"role": "user", "content": "Question?\n1. a"}]
    assert cache_key("openai", "gpt-x", 1.0, None, 2, msgs) == KEY_UTF8


def test_full_pipeline_mock(tmp_path, study_path, population_path, models_path):
    run = small_run(tmp_path, study_path, population_path, models_path)
    for f in ["ideas.csv", "idea_reviews.csv", "idea_ranking.csv", "treatments.csv",
              "treatment_reviews.csv", "treatment_ranking.csv", "design.csv", "personas.csv",
              "responses.csv", "analysis.csv", "arm_summary.csv", "calls.jsonl"]:
        assert run.path(f).exists(), f
    assert len(list(run.path("plots").glob("*.png"))) == 3
    ideas = run.read("ideas.csv")
    assert (ideas["round"] > 0).any()                      # iteration added ideas
    d = run.read("design.csv")
    assert {"best", "control"} <= set(d["role"])
    r = run.read("responses.csv")
    assert len(r) == 40 * len(d)
    an = run.read("analysis.csv")
    assert len(an) == len(d) - 1 and (an["test"] == "paired t-test").all()
    # Bayes factors next to the t-tests; mock answers are random, so the effects are noise
    assert {"room_to_move", "h1_scale", "bf", "bf_conclusion", "rr_low", "rr_high", "bf_idea"} <= set(an.columns)
    assert (an["h1_scale"] == an["room_to_move"] / 2).all() and an["bf"].notna().all()
    assert set(an["bf_conclusion"]) <= {"H1", "H0", "insensitive"}
    assert an.loc[an["role"] == "best", "bf_idea"].notna().all()   # the idea's own max_effect
    # ideas carry a prediction in answer-scale points; reviewers rate testability
    assert ideas[["predicted_effect", "max_effect"]].notna().all().all()
    assert "testability" in run.read("idea_reviews.csv").columns


def test_idea_text_shows_the_prediction_only_if_there_is_one():
    from zeus.steps import idea_text
    old = pd.Series({"title": "T", "mechanism": "M", "description": "D", "predicted_direction": "increase"})
    assert "Predicted effect" not in idea_text(old)
    new = pd.Series({**old.to_dict(), "predicted_effect": 0.3, "max_effect": 1.0,
                     "effect_reasoning": "room to move"})
    assert idea_text(new).endswith("Predicted effect: 0.3 answer-scale points toward the goal (at most 1)\nWhy: room to move")


def test_room_check_reuses_its_calls_in_the_sample(tmp_path, study_path, population_path, models_path):
    run = zeus.start_run(study_path, root=tmp_path, run_id="t", models=models_path)
    zeus.generate_ideas(run, ["mock-a"], n=3)
    zeus.review_ideas(run, ["mock-b"], replicates=2)
    zeus.generate_treatments(run, "mock-a", top_k=2, n_per_idea=2)
    zeus.review_treatments(run, ["mock-b"], replicates=2)
    zeus.select_design(run)
    zeus.sample_personas(run, zeus.load_population(population_path), n=30, seed=1)
    rc = zeus.check_room(run, ["mock-c"], n=10)
    assert len(rc) == len(run.read("design.csv")) - 1 and (rc["n_pilot"] == 10).all()
    assert rc["room_to_move"].between(0, 3).all() and run.path("room_check.csv").exists()
    before = run.new_calls
    zeus.simulate_responses(run, ["mock-c"])
    assert run.new_calls - before == 30 * len(run.read("design.csv")) - 10   # control of 10 personas reused


def test_arms_differ_only_by_stimulus(tmp_path, study_path, population_path, models_path):
    run = small_run(tmp_path, study_path, population_path, models_path)
    calls = [json.loads(x) for x in run.path("calls.jsonl").read_text().splitlines()]
    resp = [c for c in calls if c["stage"] == "respondent"]
    d = run.read("design.csv").fillna("")
    frames = set()
    for c in resp:
        user = c["messages"][1]["content"]
        for t in d["text"]:
            if t and t in user:
                user = user.replace(f"Please read the following text carefully.\n\n{t}\n\n", "")
        frames.add(user)
    assert len(frames) == 1                                 # identical question + options everywhere


def test_resume_reuses_logged_calls(tmp_path, study_path, population_path, models_path):
    small_run(tmp_path, study_path, population_path, models_path)
    run = zeus.open_run(tmp_path / "t", models=models_path)
    zeus.generate_ideas(run, ["mock-a", "mock-b"], n=4)
    zeus.simulate_responses(run, ["mock-c"])
    assert run.new_calls == 0


def test_budget(tmp_path, study_path, models_path):
    run = zeus.start_run(study_path, root=tmp_path, run_id="b", models=models_path, max_calls=3)
    zeus.generate_ideas(run, ["mock-a"], n=3)
    with pytest.raises(BudgetExceeded):
        zeus.review_ideas(run, ["mock-b"], replicates=5)


def test_between_design_and_goal_sign(tmp_path, study_path, population_path, models_path):
    run = small_run(tmp_path, study_path, population_path, models_path, design="between")
    an = run.read("analysis.csv")
    assert (an["test"] == "Welch t-test").all()
    # phoneless_schools: reverse coded + goal increase -> effect = -(arm - control)
    assert (an["effect_toward_goal"] == -an["diff"]).all()


def test_prompts_in_sync():
    assert subprocess.run([sys.executable, str(ROOT / "tools" / "sync_prompts.py"), "--check"]).returncode == 0


def _r_available() -> bool:
    try:
        return subprocess.run(["Rscript", "-e", "library(zeus)"], capture_output=True).returncode == 0
    except FileNotFoundError:
        return False


@pytest.mark.skipif(not _r_available(), reason="R or the zeus R package is not installed")
def test_r_and_python_share_runs(tmp_path, study_path, population_path, models_path):
    """R runs the pipeline; Python continues it without a single new call and gets the same statistics."""
    script = f"""
    suppressMessages(library(zeus))
    run <- start_run("{study_path}", root = "{tmp_path}", run_id = "r", models = "{models_path}", workers = 1)
    suppressMessages(suppressWarnings({{
      generate_ideas(run, c("mock-a", "mock-b"), n = 4)
      review_ideas(run, c("mock-b", "mock-c"), replicates = 3)
      iterate_ideas(run, "mock-a", c("mock-b", "mock-c"), replicates = 3, max_attempts = 2)
      generate_treatments(run, "mock-a", top_k = 2, n_per_idea = 3)
      review_treatments(run, c("mock-b", "mock-c"), replicates = 3)
      select_design(run)
      sample_personas(run, load_population("{population_path}"), n = 40)
      simulate_responses(run, "mock-c")
      analyze(run)
    }}))
    """
    subprocess.run(["Rscript", "-e", script], check=True, capture_output=True)
    d = tmp_path / "r"
    r_an = pd.read_csv(d / "analysis.csv")
    run = zeus.open_run(d, models=models_path)
    ideas = run.read("ideas.csv")
    zeus.generate_ideas(run, ["mock-a", "mock-b"], n=4)
    zeus.review_ideas(run, ["mock-b", "mock-c"], replicates=3, ideas=list(ideas["idea_id"]))
    zeus.simulate_responses(run, ["mock-c"])
    assert run.new_calls == 0                               # identical prompts, persona texts, keys
    py_an = zeus.analyze(run)
    cols = ["diff", "ci_low", "ci_high", "t", "df", "p", "p_holm", "cohens_d",
            "room_to_move", "h1_scale", "log10_bf", "rr_low", "bf_idea"]
    assert (r_an[cols] - py_an[cols]).abs().max().max() < 1e-9
    assert np.allclose(r_an["rr_high"].astype(float), py_an["rr_high"].astype(float), rtol=0, atol=1e-9)
    assert list(r_an["bf_conclusion"]) == list(py_an["bf_conclusion"])


def test_identical_personas_answer_independently(tmp_path, study_path, models_path):
    """Personas with the same attributes must not share one cached answer (pseudo-replication)."""
    run = zeus.start_run(study_path, root=tmp_path, run_id="dup", models=models_path)
    run.write("design.csv", pd.DataFrame({"arm_id": ["t1", "control"], "role": ["best", "control"],
                                          "idea_id": ["i1", None], "text": ["Some treatment text.", ""]}))
    pop = pd.DataFrame({"id": [f"S{i}" for i in range(30)], "gender": "female", "age": 40,
                        "party": "Democrat", "weight": 1.0})
    zeus.sample_personas(run, pop, n=30, seed=1)
    zeus.simulate_responses(run, ["mock-c"])
    r = run.read("responses.csv")
    assert run.new_calls == 60                              # 30 personas x 2 arms, no sharing
    assert (r.groupby("arm_id")["call_id"].nunique() == 30).all()
    assert r.groupby("arm_id")["code"].nunique().min() > 1  # mock answers vary across personas
