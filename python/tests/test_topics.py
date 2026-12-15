"""Starting a run from a topic name, and the literature summary in the idea prompt."""
import json

import pytest
import yaml

import zeus
from zeus.config import NO_LITERATURE, TOPICS

from .conftest import ROOT


@pytest.mark.parametrize("topic", TOPICS)
def test_topic_study_files_are_complete(topic):
    path = ROOT / "examples" / topic / "study.yaml"
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    # Written out in full: every key that load_study fills in is already in the file.
    assert raw == zeus.load_study(path)
    assert raw["study_id"] == topic


@pytest.mark.parametrize("topic", TOPICS)
def test_start_run_from_topic_name(tmp_path, models_path, topic):
    run = zeus.start_run(topic, root=tmp_path, run_id="t", models=models_path)
    assert run.study["study_id"] == topic


def test_unknown_topic_lists_the_topics(tmp_path, models_path):
    with pytest.raises(ValueError, match="phoneless_schools"):
        zeus.start_run("polarisation", root=tmp_path, models=models_path)


def _idea_prompt(run):
    calls = [json.loads(l) for l in (run.dir / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    return next(c for c in calls if c["stage"] == "ideas")["messages"][1]["content"]


def test_literature_summary_goes_into_the_idea_prompt(tmp_path, models_path):
    lit = tmp_path / "lit.md"
    lit.write_text("Contact with outgroup members reduces dislike (Allport 1954).", encoding="utf-8")
    run = zeus.start_run("affective_polarization", root=tmp_path, run_id="t", models=models_path,
                         literature=lit)
    zeus.generate_ideas(run, ["mock-a"], n=3)
    prompt = _idea_prompt(run)
    assert "Contact with outgroup members" in prompt
    assert 'decrease "Affective polarization"' in prompt
    assert "Come up with 3 creative" in prompt
    assert "{{" not in prompt


def test_missing_literature_gives_a_placeholder(tmp_path, models_path):
    run = zeus.start_run("phoneless_schools", root=tmp_path, run_id="t", models=models_path)
    with pytest.warns(UserWarning, match="literature_review.md"):
        zeus.generate_ideas(run, ["mock-a"], n=2)
    assert NO_LITERATURE in _idea_prompt(run)
    assert len(run.read("ideas.csv")) == 2
