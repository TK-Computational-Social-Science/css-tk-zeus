import json
import subprocess
import sys

import pytest

import zeus
from zeus import llm

from .conftest import ROOT
from .test_idea_prompts import PROMPTS, calls


def candidates(*mechanisms):
    return json.dumps({"candidates": [dict(candidate_id=i, title=text, mechanism=text, intuition="Because",
                                           typicality_prob=0.05)
                                      for i, text in enumerate(mechanisms, 1)]})


def duplicate(candidate, match):
    return json.dumps({"duplicates": [{"candidate_id": candidate, "duplicate_of": match,
                                       "reason": "Same causal pathway"}]})


def test_novelty_screens_across_models_and_only_refills_missing_slots(tmp_path, models_path, monkeypatch, capsys):
    run = zeus.start_run("affective_polarization", root=tmp_path, models=models_path, workers=1)
    model_replies = iter([
        (3, candidates("Fewer classroom interruptions", "More time with classmates", "Respect for rules")),
        (3, candidates("fewer classroom interruptions!", "Lessons go uninterrupted", "Adults show trust")),
        (2, candidates("Relief from peer pressure", "Fear of lost privacy")),
    ])
    judges = iter([duplicate("p5", "p1"), '{"duplicates": []}'])
    original = llm.mock_answer

    def mock(stage, key, hint):
        if stage == "ideas:propose_mechanisms":
            target, reply = next(model_replies)
            assert hint["n"] == target
            return reply
        if stage == "idea_novelty":
            return next(judges)
        return original(stage, key, hint)

    monkeypatch.setattr(llm, "mock_answer", mock)
    opts = dict(n=3, idea_prompts=PROMPTS, idea_novelty_attempts=3)
    ideas = zeus.generate_ideas(run, ["mock-a", "mock-b"], **opts)
    assert len(ideas) == ideas["idea_id"].nunique() == 6
    assert ideas["round"].eq(0).all()
    assert ideas.groupby("model").size().to_dict() == {"mock-a": 3, "mock-b": 3}
    assert set(ideas["mechanism"]) == {"Fewer classroom interruptions", "More time with classmates", "Respect for rules",
                                       "Adults show trust", "Relief from peer pressure", "Fear of lost privacy"}
    log = calls(run)
    judges = [c for c in log if c["stage"] == "idea_novelty"]
    assert len(judges) == 2
    assert '"p4":' not in judges[0]["messages"][1]["content"]  # exact repeat did not reach the judge
    b_design = next(c for c in log if c["stage"] == "ideas:design_experiments" and c["model"] == "mock-b")
    design_prompt = b_design["messages"][1]["content"]
    assert "Adults show trust" in design_prompt and "Lessons go uninterrupted" not in design_prompt
    retries = [c for c in log if c["stage"] == "ideas:propose_mechanisms" and c["replicate"] > 0]
    assert len(retries) == 1 and retries[0]["model"] == "mock-b"
    retry_prompt = retries[0]["messages"][1]["content"]
    assert "Propose 2" in retry_prompt and "Respect for rules" in retry_prompt
    assert "Exact repeat:" in retry_prompt and "Same causal pathway" in retry_prompt
    output = capsys.readouterr().out
    assert "attempt 1/3, requesting 6 proposal(s)" in output
    assert "6 screened, 4 passed, 2 duplicates skipped (1 exact, 1 near)" in output
    assert "attempt 2/3, requesting 2 proposal(s)" in output
    assert "2 screened, 2 passed, 0 duplicates skipped" in output
    assert "6/6 ideas kept after 2" in output
    resumed = zeus.open_run(run.dir, models=models_path, workers=1)
    assert zeus.generate_ideas(resumed, ["mock-a", "mock-b"], **opts).equals(ideas)
    assert resumed.new_calls == 0


@pytest.mark.parametrize("failure", ["invalid reply", "request error", "unreachable"])
def test_novelty_falls_back_to_exact_matches(tmp_path, models_path, monkeypatch, capsys, failure):
    run = zeus.start_run("affective_polarization", root=tmp_path, models=models_path, workers=1)
    original = llm.mock_answer

    def mock(stage, key, hint):
        if stage == "ideas:propose_mechanisms":
            return candidates("Fewer classroom interruptions", "fewer classroom interruptions!",
                              "Teachers spend less time enforcing rules")
        if stage == "idea_novelty":
            if failure == "request error":
                raise RuntimeError("novelty model timed out")
            return duplicate("p3", "p99")
        return original(stage, key, hint)

    def check_reachable(run, jobs):
        if failure == "unreachable" and any(job["stage"] == "idea_novelty" for job in jobs):
            raise ConnectionError("novelty model unreachable")

    monkeypatch.setattr(llm, "mock_answer", mock)
    monkeypatch.setattr(llm, "_check_reachable", check_reachable)
    with pytest.warns(UserWarning) as warnings:
        ideas = zeus.generate_ideas(run, "mock-a", n=3, idea_prompts=PROMPTS, idea_novelty_attempts=1)
    assert any("novelty model check" in str(w.message) for w in warnings)
    assert any("shortfall" in str(w.message) for w in warnings)
    assert list(ideas["mechanism"]) == ["Fewer classroom interruptions", "Teachers spend less time enforcing rules"]
    assert [c["replicate"] for c in calls(run) if c["stage"] == "ideas:design_experiments"] == [0]
    output = capsys.readouterr().out
    assert "3 screened, 2 passed, 1 duplicates skipped (1 exact, 0 near); model check skipped" in output
    assert "2/3 ideas kept after 1" in output


def test_resume_preserves_selection_when_novelty_model_recovers(tmp_path, models_path, monkeypatch):
    run = zeus.start_run("affective_polarization", root=tmp_path, models=models_path, workers=1)
    original = llm.mock_answer
    recovered = False
    judge_calls = 0

    def mock(stage, key, hint):
        nonlocal judge_calls
        if stage == "ideas:propose_mechanisms":
            return candidates("Fewer classroom interruptions", "Lessons go uninterrupted")
        if stage == "idea_novelty":
            judge_calls += 1
            if not recovered:
                raise RuntimeError("novelty model timed out")
            return duplicate("p2", "p1")
        return original(stage, key, hint)

    monkeypatch.setattr(llm, "mock_answer", mock)
    opts = dict(n=2, idea_prompts=PROMPTS, idea_novelty_attempts=2)
    with pytest.warns(UserWarning, match="unusable idea novelty model check"):
        initial = zeus.generate_ideas(run, "mock-a", **opts)
    assert len(initial) == 2
    zeus.review_ideas(run, ["mock-b"], replicates=1)
    reviewed = run.path("idea_reviews.csv").read_bytes()
    recovered = True

    resumed = zeus.open_run(run.dir, models=models_path, workers=1)
    assert zeus.generate_ideas(resumed, "mock-a", **opts).equals(initial)
    assert resumed.new_calls == 0 and judge_calls == 1
    assert run.path("idea_reviews.csv").read_bytes() == reviewed
    with pytest.raises(ValueError, match="settings differ"):
        zeus.generate_ideas(resumed, "mock-a", **dict(opts, n=3))
    assert resumed.new_calls == 0

    # Simulate interruption between committing the selection and writing the CSV.
    run.path("ideas.csv").unlink()
    assert zeus.generate_ideas(resumed, "mock-a", **opts).equals(initial)
    assert resumed.read("ideas.csv").equals(initial)
    assert resumed.new_calls == 0


def test_only_completed_designs_fill_their_batch_slots(tmp_path, models_path, monkeypatch):
    run = zeus.start_run("affective_polarization", root=tmp_path, models=models_path, workers=1)
    proposals = iter(["Plan around narrower deadlines", "Feel less alone", "Get more time with peers"])
    original = llm.mock_answer
    designs = 0

    def mock(stage, key, hint):
        nonlocal designs
        if stage == "ideas:propose_mechanisms":
            return candidates(next(proposals))
        if stage == "ideas:design_experiments":
            designs += 1
            if designs == 2:
                return '{"ideas": []}'
        return original(stage, key, hint)

    monkeypatch.setattr(llm, "mock_answer", mock)
    with pytest.warns(UserWarning, match="kept 0/1 ideas"):
        ideas = zeus.generate_ideas(run, "mock-a", n=1, batches=2, idea_prompts=PROMPTS, idea_novelty_attempts=2)
    assert dict(zip(ideas["idea_id"], ideas["mechanism"])) == {
        "mock-a_r0_1": "Plan around narrower deadlines", "mock-a_r0_2": "Get more time with peers",
    }
    assert [c["replicate"] for c in calls(run) if c["stage"] == "ideas:propose_mechanisms"] == [0, 1, 3]


def test_model_check_reports_missed_paraphrases(tmp_path):
    result = subprocess.run([sys.executable, str(ROOT / "tools" / "check_idea_novelty.py"), "mock-a"],
                            cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert result.returncode == 1, result.stdout + result.stderr
    assert result.stdout.count("FAIL: expected skip, got keep") == 2
    assert "4/6 cases matched" in result.stdout


def test_post_review_duplicate_is_not_saved_or_reviewed(tmp_path, models_path, monkeypatch, capsys):
    run = zeus.start_run("affective_polarization", root=tmp_path, models=models_path)
    original = llm.mock_answer

    def mock(stage, key, hint):
        if stage == "ideas:propose_mechanisms":
            return candidates("Fewer classroom interruptions")
        if stage == "idea_iteration":
            response = json.loads(original(stage, key, hint))
            response["mechanism"] = "Lessons go uninterrupted"
            return json.dumps(response)
        if stage == "idea_novelty":
            return duplicate("p1", "k1")
        return original(stage, key, hint)

    monkeypatch.setattr(llm, "mock_answer", mock)
    zeus.generate_ideas(run, "mock-a", n=1, idea_prompts=PROMPTS)
    zeus.review_ideas(run, ["mock-b"], replicates=1)
    with pytest.warns(UserWarning, match="0 accepted new idea"):
        new = zeus.iterate_ideas(run, "mock-a", ["mock-b"], max_attempts=2, check_novelty=True)
    assert new.empty
    assert len(run.read("ideas.csv")) == 1
    assert len(run.read("idea_reviews.csv")) == 1
    assert "1 screened, 0 passed, 1 duplicates skipped (0 exact, 1 near)" in capsys.readouterr().out
    latest = [c for c in calls(run) if c["stage"] == "idea_iteration"][-1]
    assert "Avoid these earlier rejected proposals" in latest["messages"][1]["content"]
