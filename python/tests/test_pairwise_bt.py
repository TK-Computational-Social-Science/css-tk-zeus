"""Yujin's pairwise Bradley-Terry check and review reliability (zeus.idea_scoring.pairwise).

Most tests write a small file in the layout of the idea team's test set (20 ideas from two
writing models, intended quality 1-10); one reads the real set in tests/idea_test_set/. All use
simulated judges, so no model is called.
"""
import subprocess
import sys

import numpy as np
import pandas as pd
from scipy import stats as st

import zeus
from zeus.idea_scoring.pairwise import bt_ideas_md as bt
from zeus.idea_scoring.pairwise import review_reliability as rr

from .conftest import ROOT


def write_test_set(path):
    """Two writing models x intended quality 1-10, in the layout of the idea team's ideas.md."""
    lines = ["# Test ideas", ""]
    for gen in ["writer-a", "writer-b"]:
        titles = {q: f"Option {gen[-1].upper()}{q}" for q in range(1, 11)}
        lines += [f"## Written by `{gen}`", "", "| intended quality | idea | grade |", "|---|---|---|"]
        lines += [f"| {q} | {titles[q]} | ok, 1.0 |" for q in range(1, 11)]
        lines += ["", "Rank correlation of intended quality and expected grade: 0.5.", ""]
        for q in range(1, 11):
            lines += [f"### {q}. {titles[q]}", "",
                      f"- **Intuition:** Respondents read text number {q}.",
                      f"- **Mechanism:** Reading it changes how warm they feel, step {q}.",
                      f"- **Description:** A short passage, version {q}.",
                      "- **Predicted direction:** decrease",
                      "- **Flaw or strength:** known only to the writer",
                      "- **Idea grader:** ok, 1.0", ""]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def test_logistic_bt_equals_hunter_mm():
    bt.self_test()


def test_simulated_judges_recover_the_answer_key(tmp_path):
    items = bt.prepare_items(write_test_set(tmp_path / "ideas.md"))
    assert len(items) == 20 and not items["judge_text"].str.contains("writer-").any()
    J, truth = bt.simulate_judgments(items)
    assert len(J) == 190 * 2 * len(bt.JUDGES)            # full round robin, both orders
    text = bt.analyze(J, items, tmp_path / "res", truth=truth, sim=True)
    assert "SIMULATED" in text
    scores = pd.read_csv(tmp_path / "res" / "bt_scores.csv")
    assert st.spearmanr(scores["s"], scores["intended_quality"])[0] > 0.9


def test_the_real_test_set_parses_and_is_recovered(tmp_path):
    items = bt.prepare_items(ROOT / bt.IDEAS_CANDIDATES[0])      # the default the CLI looks for
    assert len(items) == 20 and set(items["intended_quality"]) == set(range(1, 11))
    J, truth = bt.simulate_judgments(items)
    bt.analyze(J, items, tmp_path / "res", truth=truth, sim=True)
    scores = pd.read_csv(tmp_path / "res" / "bt_scores.csv")
    assert st.spearmanr(scores["s"], scores["intended_quality"])[0] > 0.9


def test_cli_runs_as_module_and_as_file(tmp_path):
    ideas = write_test_set(tmp_path / "ideas.md")
    for cmd in (["-m", "zeus.idea_scoring.pairwise.bt_ideas_md"], [bt.__file__]):
        r = subprocess.run([sys.executable, *cmd, str(tmp_path), "--show-prompt", "--ideas", str(ideas)],
                           capture_output=True, text=True, cwd=tmp_path)
        assert r.returncode == 0, r.stderr
        assert "=== user ===" in r.stdout and "Idea B:" in r.stdout


def test_krippendorff_alpha_matches_the_published_example():
    # Krippendorff (2011), "Computing Krippendorff's alpha-reliability": 4 observers, 12 units,
    # missing values; interval alpha = 0.849
    n = np.nan
    obs = [[1, 2, 3, 3, 2, 1, 4, 1, 2, n, n, n], [1, 2, 3, 3, 2, 2, 4, 1, 2, 5, n, 3],
           [n, 3, 3, 3, 2, 3, 4, 2, 2, 5, 1, n], [1, 2, 3, 3, 2, 4, 4, 1, 2, 5, 1, n]]
    units = [np.array(u, float) for u in zip(*obs)]
    assert round(rr.krippendorff_interval(units), 3) == 0.849


def test_reliability_reads_a_zeus_review_table(tmp_path, study_path, models_path):
    run = zeus.start_run(study_path, root=tmp_path, run_id="t", models=models_path)
    zeus.generate_ideas(run, ["mock-a", "mock-b"], n=4)
    zeus.review_ideas(run, ["mock-b", "mock-c"], replicates=3)
    p = run.dir / "idea_reviews.csv"
    r = subprocess.run([sys.executable, rr.__file__, str(p)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    res = pd.read_csv(tmp_path / "t" / "idea_reviews_reliability.csv")
    assert len(res) > 0 and {"score", "krippendorff_alpha_reviewers", "verdict"} <= set(res.columns)
    assert (tmp_path / "t" / "idea_reviews_reliability.md").exists()
