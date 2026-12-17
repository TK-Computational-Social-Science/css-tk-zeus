"""Two-stage pairwise BT (idea_scoring/pairwise_bt): offline, with simulated judges.

Covers the changes made after the 2026-12-17 preliminary run: Attila's point lists are used as they are (stray
severity labels removed), his keep/reject can join the stage-1 rule (--screen-reject), validity is not a default
element, and the novelty_no_papers ablation is fitted next to overall_no_notes.
"""
import importlib.util
import json
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location(
    "bt_two_stage", HERE.parent / "src" / "zeus" / "idea_scoring" / "pairwise_bt" / "bt_two_stage.py")
bt = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bt)


def test_point_lists_and_decisions(tmp_path):
    bt.make_sim_run(tmp_path, 12, seed=1)
    run = tmp_path / "attila" / "ideas_review_sim"
    notes, info = bt.load_notes(run)
    assert info["formats"] == {"point lists": 12}
    assert all(not p.lower().startswith("minor") for n in notes.values() for p in n["weaknesses"])
    dec, name = bt.load_decisions(run)
    assert name == "reviews_raw.jsonl" and set(dec) == set(notes) and {"reject"} <= {d for v in dec.values() for d in v}


def test_old_paragraph_format_is_split(tmp_path):
    raw = tmp_path / "reviews_raw.jsonl"
    raw.write_text(json.dumps(dict(idea_id="T01", model_key="m", repeat_idx=0, schema_valid=True, parsed_review=dict(
        strengths="Clear mechanism; low demand.", weaknesses="FATAL FLAW (Method): a pure demand artifact. Minor notes: "
        "no effect size given here."))) + "\n", encoding="utf-8")
    notes, info = bt.load_notes(raw)
    assert "paragraphs" in next(iter(info["formats"]))
    assert notes["T01"]["weaknesses"] == ["A pure demand artifact.", "No effect size given here."]


def test_sim_end_to_end(tmp_path):
    bt.main(["sim", "--out", str(tmp_path), "--boot", "40"])
    s1 = pd.read_csv(tmp_path / "idea_bt" / "stage1" / "survivors.csv")
    assert {"bt_drop", "reviewer", "keep"} <= set(s1.columns)
    assert "reviewer" in json.loads((tmp_path / "idea_bt" / "stage1" / "rule.json").read_text())["rule"]
    tasks = set(pd.read_csv(tmp_path / "idea_bt" / "stage2" / "scores_long.csv")["task"])
    assert tasks == {"overall", "soundness", "novelty", "overall_no_notes", "novelty_no_papers"}
    assert "novelty with vs without the papers" in (tmp_path / "idea_bt" / "stage2" / "summary.md").read_text(encoding="utf-8")
