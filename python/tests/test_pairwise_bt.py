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


def test_prompt_v2_ties_and_compare_first():
    """--prompt v2 (added after the verification run, not yet run on real judges): concrete overall question,
    compare first, ties allowed and scored as half a win."""
    study = dict(goal="decrease", dv_name="X", survey_question="Q?")
    v1 = bt.make_messages(study, "overall", "idea one", "idea two")[1]["content"]
    v2 = bt.make_messages(study, "overall", "idea one", "idea two", prompt="v2")[1]["content"]
    assert '"tie"' not in v1 and "MORE LIKELY to produce a real change" not in v1
    assert '"tie"' in v2 and "MORE LIKELY to produce a real change" in v2
    assert v2.index('"comparison"') < v2.index('"winner"')
    nov = bt.make_messages(study, "novelty", "a", "b", prompt="v2")[1]["content"]
    assert "Judge ONLY novelty" in nov and '"tie"' in nov
    rec = dict(status="ok", output='{"comparison": "A is clearer.", "winner": "tie"}')
    assert bt.parse_verdict(rec, json.loads) == ("tie", "A is clearer.")
    J = bt.finish(pd.DataFrame(dict(first=["x", "y"], second=["y", "x"], picked=["tie", "A"])))
    assert list(J.y) == [0.5, 1.0] and J.winner.isna().iloc[0]


def test_sim_v2_with_tag(tmp_path):
    bt.main(["sim", "--out", str(tmp_path), "--boot", "40", "--prompt", "v2", "--tag", "v2"])
    jt = pd.read_csv(tmp_path / "idea_bt" / "stage2_v2" / "judges.csv")
    assert (jt.ties > 0).any() and jt.order_consistency.notna().all()
    assert "Prompt v2" in (tmp_path / "idea_bt" / "stage2_v2" / "summary.md").read_text(encoding="utf-8")
    assert not (tmp_path / "idea_bt" / "stage2").exists()
