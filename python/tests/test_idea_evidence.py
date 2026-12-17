"""The memory map in the idea steps: run_zeus(memory_map=...) shows the generator the papers closest to the study."""
import json

import pandas as pd
import pytest

import zeus
from zeus import idea_evidence as ie
from zeus import steps
from zeus.steps import _base, _messages

from .conftest import ROOT

MAPS = ROOT / "memory_maps"
_with_evidence = getattr(steps, "_with_evidence", None)
needs_the_option = pytest.mark.skipif(_with_evidence is None, reason="run_zeus(memory_map=) is on the branch Gena_branch")
STUDY = ROOT / "examples" / "affective_polarization" / "study.yaml"
# The repository's map is data, not in git: `python tools/fetch_memory_map_data.py evidence`.
needs_map = pytest.mark.skipif(not (ROOT / "memory_maps" / "polarization_affect" / "evidence.json").is_file(),
                               reason="memory map missing: run python tools/fetch_memory_map_data.py evidence")


@needs_map
def test_the_papers_closest_to_a_study_become_a_block_for_the_prompt():
    table = ie.evidence_table(MAPS, zeus.load_study(STUDY), max_rows=12)
    assert list(table.columns) == ie.SHOWN and len(table) == 12 and set(table["map"]) == {"polarization_affect"}
    assert table["cite"].str.contains("https://doi.org/").mean() > 0.8          # the references carry their links
    lines = ie.evidence_block(table).split("\n")
    assert len(lines) == 12 and all(line.startswith(f"[{ref}] ") and " Finding: " in line for line, ref in zip(lines, table["ref"]))
    assert max(len(line) for line in lines) < 900                             # a line per paper, not its abstract
    phones = ie.evidence_table(MAPS, zeus.load_study(ROOT / "examples" / "phoneless_schools" / "study.yaml"))
    assert len(phones) == 0 and list(phones.columns) == ie.SHOWN              # no map covers it: nothing is shown


@needs_the_option
def test_without_evidence_the_idea_prompt_is_what_it_was(tmp_path, models_path):
    run = zeus.start_run(STUDY, root=tmp_path, run_id="p", models=models_path)
    for prompt, more in (("idea_generation", dict(n=3)), ("idea_iteration", dict(accepted_ideas="a", rejected_ideas="r"))):
        plain = _messages(run, prompt, **more, **_base(run))
        assert _with_evidence(plain, None) is plain and _with_evidence(plain, "  ") is plain
        shown = _with_evidence(plain, "[E1] Someone (2020), survey experiment. Finding: x.")
        before, after = plain[-1]["content"], shown[-1]["content"]
        at = before.rfind("Reply with only this JSON")
        assert at > 0 and shown[0] == plain[0] and after.startswith(before[:at]) and after.endswith(before[at:])
        added = after[at:len(after) - len(before[at:])]
        assert "[E1] Someone (2020)" in added and "Use only numbers from the list above" in added


@needs_map
def test_the_papers_an_idea_names_are_recorded_and_a_made_up_number_is_marked(tmp_path, models_path):
    run = zeus.start_run(STUDY, root=tmp_path, run_id="l", models=models_path)
    block = ie.evidence_for_run(run, MAPS, 5)
    shown = run.read("idea_evidence_shown.csv")
    a, b = shown["ref"][0], shown["ref"][1]
    assert len(shown) == 5 and block.startswith(f"[{a}] ")
    idea = {"round": 0, "model": "m", "title": "t", "description": "d", "predicted_direction": "decrease", "call_id": "c"}
    run.write("ideas.csv", pd.DataFrame([
        dict(idea, idea_id="i1", intuition=f"as in [{a}]", mechanism=f"[{a}] found it, [{b}] did not, and [E99999] says so"),
        dict(idea, idea_id="i2", intuition="no paper", mechanism="named")]))
    with pytest.warns(UserWarning, match="E99999"):
        linked = ie.link_idea_evidence(run)
    assert list(linked["idea_id"]) == ["i1"] * 3 and list(linked["ref"]) == [a, b, "E99999"]
    assert list(linked["known"]) == [True, True, False] and linked["cite"][0] == shown["cite"][0] and linked["cite"][2] == ""
    assert list(run.read("idea_evidence.csv").columns) == ie.LINKED
    run2 = zeus.start_run(ROOT / "examples" / "phoneless_schools" / "study.yaml", root=tmp_path, run_id="n", models=models_path)
    with pytest.warns(UserWarning, match="no memory map"):
        assert ie.evidence_for_run(run2, MAPS) is None and not run2.path("idea_evidence_shown.csv").exists()


@needs_the_option
def test_a_run_with_a_memory_map_shows_the_papers_to_the_idea_steps_only(tmp_path, population_path, models_path):
    run = zeus.run_zeus(STUDY, population_path, ["mock-a"], ["mock-b", "mock-c"], ["mock-c"], root=tmp_path, n_ideas=3,
                        review_replicates=2, iterate_attempts=1, top_k=2, n_per_idea=2, n_personas=20, models=models_path,
                        memory_map=MAPS, evidence_rows=8)
    shown = run.read("idea_evidence_shown.csv")
    assert len(shown) == 8 and run.path("idea_evidence.csv").exists() and run.path("analysis.csv").exists()
    calls = [json.loads(line) for line in run.path("calls.jsonl").read_text(encoding="utf-8").splitlines()]
    idea_calls = [c for c in calls if c["stage"] in ("ideas", "idea_iteration")]
    assert {c["stage"] for c in idea_calls} == {"ideas", "idea_iteration"}
    assert all(f"[{shown['ref'][0]}] " in c["messages"][-1]["content"] for c in idea_calls)
    assert not any("What earlier studies found" in json.dumps(c["messages"]) for c in calls if c not in idea_calls)


def test_several_numbers_in_one_bracket_are_all_read():
    text = "as in [E12], unlike the short-lived effects [E86; E277] and [ E3 ,E12 ]; not E5, [12] or [see E7]"
    assert ie.named_refs(text) == ["E12", "E86", "E277", "E3"]
    assert ie.named_refs("") == [] and ie.named_refs(None) == []
