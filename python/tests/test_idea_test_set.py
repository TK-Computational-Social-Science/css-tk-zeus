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
