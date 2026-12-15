"""The test set of ideas of known quality (examples/idea_test_set) and the study file that lies next to it."""
import runpy

import pandas as pd
import yaml

from zeus.config import load_study

from .conftest import ROOT

BASE = ROOT / "examples" / "idea_test_set"


def test_every_set_is_whole_and_has_its_study_file():
    sets = sorted(BASE.glob("*/*/ideas.csv"))
    assert sets and all(p.parent.name == "glm-5.3" for p in sets)          # one set per model, whichever address served it
    for path in sets:
        t = pd.read_csv(path)
        assert sorted(t["intended_quality"]) == sorted(list(range(1, 11)) * (len(t) // 10)) and t["idea_id"].is_unique, path
        assert set(t["model"]) == {path.parent.name}, path
        for col in ["title", "intuition", "mechanism", "description", "predicted_direction", "flaw", "call_id"]:
            assert t[col].notna().all() and t[col].astype(str).str.strip().str.len().gt(0).all(), (path, col)
    example = yaml.safe_load((ROOT / "examples" / "phoneless_schools" / "study.yaml").read_text(encoding="utf-8"))
    for folder in sorted({p.parent.parent for p in sets}):
        study_file = folder / "study.yaml"
        assert study_file.read_bytes() == (ROOT / "examples" / folder.name / "study.yaml").read_bytes(), "the copy is out of date"
        raw = yaml.safe_load(study_file.read_text(encoding="utf-8"))
        assert list(raw) == list(example), "the same fields in the same order as the Zeus example"
        assert set(raw["persona"]) == set(example["persona"]) and raw["persona"]["questions"]
        text = raw["concept_definition"]          # three paragraphs, its sources cited in the text, no reference list
        assert text.count("\n") == 2 and 150 <= len(text.split()) <= 400 and "https://" not in text and "References" not in text
        study = load_study(study_file)
        assert study["study_id"] == folder.name and study["goal"] in ("increase", "decrease") and len(study["response_options"]) >= 2


def test_the_set_can_be_put_to_reviewers(tmp_path, capsys):
    main = runpy.run_path(str(ROOT / "examples" / "score_idea_test_set.py"))["main"]
    assert main(["--root", str(tmp_path), "--replicates", "1"]) == 0          # mock reviewers: offline
    out = capsys.readouterr().out
    assert "rank correlation of intended quality and score" in out
    run = next(tmp_path.iterdir())
    scores = pd.read_csv(run / "test_set_scores.csv")
    assert len(scores) == 20 and scores["reviewers"].notna().all() and len(pd.read_csv(run / "idea_reviews.csv")) == 40


def test_the_long_form_is_the_same_set_written_out():
    """Beside a set, in long/, the same ideas written out at length with the papers of the memory map they name."""
    longs = sorted(BASE.glob("*/*/long/ideas.csv"))
    assert longs
    for path in longs:
        long, short = pd.read_csv(path).fillna(""), pd.read_csv(path.parent.parent / "ideas.csv")
        assert list(long.columns) == list(short.columns) + ["map_entries", "made_up_numbers", "literature"], path
        both = long.merge(short, on="idea_id", suffixes=("", "_short"))
        assert len(both) == len(long) and long["idea_id"].is_unique
        for same in ["intended_quality", "title", "predicted_direction", "flaw"]:       # the same idea, not a new one
            assert (both[same] == both[same + "_short"]).all(), (path, same)
        words = lambda t, s="": t[[f + s for f in ("intuition", "mechanism", "description")]].astype(str).apply(
            lambda c: c.str.split().str.len()).sum(axis=1)
        assert (words(both) >= 4 * words(both, "_short")).all(), path
        shown = set(pd.read_csv(path.parent / "evidence_shown.csv")["ref"])
        for _, r in long.iterrows():                    # every idea names papers that were shown, and only those
            named = r["map_entries"].split()
            assert named and set(named) <= shown and not r["made_up_numbers"], (path, r["idea_id"])
            assert len([x for x in r["literature"].split("\n") if x.strip()]) == len(named), (path, r["idea_id"])
        calls = {__import__("json").loads(line)["call_id"] for line in (path.parent / "calls.jsonl").open(encoding="utf-8")}
        assert set(long["call_id"]) <= calls, path
    assert (BASE / longs[0].parent.parent.parent.name / "ideas_long.md").is_file()


def test_the_long_form_can_be_put_to_reviewers(tmp_path, capsys):
    main = runpy.run_path(str(ROOT / "examples" / "score_idea_test_set.py"))["main"]
    assert main(["--root", str(tmp_path), "--replicates", "1", "--long"]) == 0
    run = next(tmp_path.iterdir())
    assert "_long_" in run.name and len(pd.read_csv(run / "test_set_scores.csv")) == 20
    ideas = pd.read_csv(run / "ideas.csv")
    assert ideas["description"].str.split().str.len().min() > 150           # the long text is what the reviewers read
