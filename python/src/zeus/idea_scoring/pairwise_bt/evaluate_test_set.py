"""Compare a two-stage BT run with the test set's answer key (intended_quality). TEST SET ONLY.

bt_two_stage.py never reads the answer key. This separate script does, after a run, to check the method:

    python evaluate_test_set.py WORK_DIR --ideas-csv tests/idea_test_set/affective_polarization/tk-glm/ideas.csv \
        [--attila ATTILA_RUN_FOLDER] [--tag TAG]

Prints, as markdown:
  1. Stage 1: Spearman(BT score, intended quality) over all ideas; which ideas were dropped.
  2. Stage 2: Spearman with intended quality per task, over the survivors and over the "good" ideas
     (intended quality >= 5). With 9-10 ideas a Spearman has a standard error of roughly 0.3.
  3. Position bias: per task, how often a judge gave the same winner in both orders, split by how far apart the
     two ideas are in intended quality; and how often the judges agree with each other when each was consistent.
     (Added on 2026-12-17 after the verification run showed that judges fall back on the position for close pairs.)
  4. With --attila: the reviewer's keep/reject against the key (reject if intended quality <= 4).
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from scipy.stats import spearmanr

GOOD = 5            # intended quality >= GOOD: a "good" idea (the key runs 0 = smoke test, 1-10)
FAR, CLOSE = 3, 1   # position-bias table: pairs at least FAR apart vs at most CLOSE apart in intended quality


def rho(a, b) -> float:
    return float(spearmanr(a, b)[0])


def consistency_table(J: pd.DataFrame, key: pd.Series) -> list[str]:
    J = J[J.picked.notna()]
    L = [f"| task | same winner, pairs >= {FAR} apart | same winner, pairs <= {CLOSE} apart | ties | "
         "judges agree (both consistent) |", "|---|---|---|---|---|"]
    for t, g in J.groupby("task"):
        per = g.groupby(["judge", "pair"]).picked.agg(lambda p: "+".join(sorted(p)) if len(p) == 2 else None).dropna()
        same = per.isin(["A+B", "tie+tie"])
        gap = per.index.get_level_values("pair").map(lambda p: abs(key[p.split("|")[0]] - key[p.split("|")[1]]))
        gap = pd.Series(gap, index=per.index)
        # the judge's answer for a pair it answered the same way in both orders: the winner, or "tie"
        ans = g.assign(w=g.winner.fillna("tie")).groupby(["judge", "pair"]).w.first()
        win = ans[same[same].index].unstack(0)
        agree = (win.nunique(axis=1) == 1)[win.notna().all(axis=1)].mean() if win.shape[1] >= 2 else float("nan")
        ties = (g.picked == "tie").mean()
        L.append(f"| {t} | {same[gap >= FAR].mean():.0%} (n={int((gap >= FAR).sum())}) | "
                 f"{same[gap <= CLOSE].mean():.0%} (n={int((gap <= CLOSE).sum())}) | {ties:.0%} | {agree:.0%} |")
    return L + ["", "n = judge x pair. Ties count as consistent only if both orders say tie."]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("work_dir", type=Path)
    ap.add_argument("--ideas-csv", type=Path, required=True)
    ap.add_argument("--attila", type=Path, help="Attila's run folder (reviews_raw.jsonl)")
    ap.add_argument("--tag", help="as given to bt_two_stage.py (reads idea_bt/stage1_TAG, stage2_TAG)")
    a = ap.parse_args(argv)
    key = pd.read_csv(a.ideas_csv, dtype={"idea_id": str}).set_index("idea_id")["intended_quality"].astype(float)
    base = a.work_dir / "idea_bt"
    d1 = base / f"stage1_{a.tag}" if a.tag and (base / f"stage1_{a.tag}").exists() else base / "stage1"
    d2 = base / f"stage2_{a.tag}" if a.tag else base / "stage2"

    L = []
    if (d1 / "scores.csv").exists():
        s1 = pd.read_csv(d1 / "scores.csv", dtype={"idea_id": str}).set_index("idea_id")
        L += [f"## Stage 1 ({d1.name})", "", f"Spearman(BT score, intended quality), {len(s1)} ideas: {rho(s1.s, key[s1.index]):+.2f}",
              "", "Dropped: " + ", ".join(f"{i} ({key[i]:.0f})" for i in s1.index[~s1.keep.astype(bool)]) + "  (intended quality)", ""]
    else:
        s1 = None
    if (d2 / "scores_long.csv").exists():
        long = pd.read_csv(d2 / "scores_long.csv", dtype={"idea_id": str})
        surv = sorted(set(long.idea_id))
        good = [i for i in surv if key[i] >= GOOD]
        L += [f"## Stage 2 ({d2.name}): Spearman with intended quality", "",
              f"| method | {len(surv)} survivors | {len(good)} good (intended >= {GOOD}) |", "|---|---|---|"]
        for t, g in long.groupby("task"):
            g = g.set_index("idea_id")
            L.append(f"| BT {t} | {rho(g.s[surv], key[surv]):+.2f} | {rho(g.s[good], key[good]):+.2f} |")
        if s1 is not None:
            L.append(f"| Stage-1 BT | {rho(s1.s[surv], key[surv]):+.2f} | {rho(s1.s[good], key[good]):+.2f} |")
        fin = pd.read_csv(d2 / "final_ranking.csv", dtype={"idea_id": str})
        L += ["", "Final ranking (intended quality): " + ", ".join(f"{r.idea_id} ({key[r.idea_id]:.0f})" for r in fin.itertuples()), ""]
        L += [f"## Position bias ({d2.name})", ""] + consistency_table(pd.read_csv(d2 / "judgments.csv"), key) + [""]
    if a.attila:
        recs = {}
        for line in (a.attila / "reviews_raw.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("schema_valid"):
                recs[r["idea_id"]] = r
        dec = {i: (r.get("parsed_review") or {}).get("decision") for i, r in recs.items()}
        wrong = [f"{i} ({dec[i]}, intended {key[i]:.0f})" for i in key.index if i in dec and (dec[i] == "reject") != (key[i] <= 4)]
        L += ["## Reviewer keep/reject", "", f"{len(dec) - len(wrong)}/{len(dec)} match the key (reject if intended <= 4). "
              f"Wrong: {', '.join(wrong) or '-'}"]
    print("\n".join(L))


if __name__ == "__main__":
    main()
