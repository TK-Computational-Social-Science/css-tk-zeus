import json
from shutil import copyfile

import pytest

import zeus
from zeus import llm
from zeus.config import PACKAGE_DIR


PROMPTS = ["propose_mechanisms", "design_experiments"]


def calls(run):
    return [json.loads(line) for line in run.path("calls.jsonl").read_text().splitlines()]


def test_idea_prompt_handoff_and_resume(tmp_path, study_path, models_path):
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    for name in (*PROMPTS, "idea_review"):
        copyfile(PACKAGE_DIR / "prompts" / f"{name}.txt", prompts / f"{name}.txt")
    (prompts / "check_feasibility.txt").write_text(
        '=== SYSTEM ===\nCheck the candidates.\n=== USER ===\n{{result_propose_mechanisms}}\n', encoding="utf-8"
    )
    design = prompts / "design_experiments.txt"
    design.write_text(design.read_text() + "\nFeasibility check: {{result_check_feasibility}}\n", encoding="utf-8")
    sequence = [PROMPTS[0], "check_feasibility", PROMPTS[1]]
    run = zeus.start_run(study_path, root=tmp_path, models=models_path, prompts_dir=prompts)
    models = ["mock-a", "mock-b"]
    ideas = zeus.generate_ideas(run, models, n=2, batches=2, idea_prompts=sequence)
    assert len(ideas) == ideas["idea_id"].nunique() == 8
    logged = {(c["model"], c["replicate"], c["stage"]): c for c in calls(run)}
    assert len(logged) == 12
    for model in models:
        for batch in range(2):
            proposed, checked, designed = (logged[model, batch, f"ideas:{name}"] for name in sequence)
            assert proposed["output"] in checked["messages"][1]["content"]
            assert proposed["output"] in designed["messages"][1]["content"]
            assert checked["output"] in designed["messages"][1]["content"]
            saved = ideas[ideas["call_id"] == designed["call_id"]]
            assert set(saved["mechanism"]) == {c["mechanism"] for c in json.loads(proposed["output"])["candidates"]}
    ranking = zeus.review_ideas(run, ["mock-c"], replicates=1)
    assert set(ranking["idea_id"]) == set(ideas["idea_id"])
    resumed = zeus.open_run(run.dir, models=models_path, prompts_dir=prompts)
    assert zeus.generate_ideas(resumed, models, n=2, batches=2, idea_prompts=sequence).equals(ideas)
    assert resumed.new_calls == 0


def test_invalid_step_only_stops_its_own_batch(tmp_path, study_path, models_path, monkeypatch):
    original = llm.mock_answer

    def malformed_proposal(stage, key, hint):
        output = original(stage, key, hint)
        if stage == "ideas:propose_mechanisms" and key == invalid_key:
            return '{"candidates": 1}'
        if stage == "ideas:design_experiments":
            obj = json.loads(output)
            obj["ideas"][0]["candidate_id"] = 99
            return json.dumps(obj)
        return output

    run = zeus.start_run(study_path, root=tmp_path, models=models_path)
    zeus.generate_ideas(run, "mock-a", n=2, idea_prompts=PROMPTS)
    invalid_key = next(c["cache_key"] for c in calls(run) if c["stage"] == "ideas:propose_mechanisms")
    run = zeus.start_run(study_path, root=tmp_path, run_id="partial", models=models_path)
    monkeypatch.setattr(llm, "mock_answer", malformed_proposal)
    with pytest.warns(UserWarning) as warnings:
        ideas = zeus.generate_ideas(run, ["mock-a", "mock-b"], n=2, idea_prompts=PROMPTS)
    assert any("kept 0/2 mechanism proposals" in str(w.message) for w in warnings)
    assert any("kept 1/2 ideas" in str(w.message) for w in warnings)
    assert list(ideas["idea_id"]) == ["mock-b_r0_2"]
    assert not any(c["model"] == "mock-a" and c["stage"] == "ideas:design_experiments" for c in calls(run))


def test_prompt_sequence_cannot_replace_existing_ideas(tmp_path, study_path, models_path):
    run = zeus.start_run(study_path, root=tmp_path, models=models_path)
    original = zeus.generate_ideas(run, "mock-a", n=2)
    with pytest.raises(ValueError, match="replace existing ideas"):
        zeus.generate_ideas(run, "mock-a", n=2, idea_prompts=PROMPTS)
    assert run.read("ideas.csv").equals(original)


def test_forward_prompt_reference_fails_before_calls(tmp_path, study_path, models_path):
    run = zeus.start_run(study_path, root=tmp_path, models=models_path)
    with pytest.raises(KeyError, match="result_propose_mechanisms"):
        zeus.generate_ideas(run, "mock-a", n=2, idea_prompts=PROMPTS[::-1])
    assert run.new_calls == 0
