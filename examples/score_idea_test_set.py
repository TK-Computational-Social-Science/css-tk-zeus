"""Put the test set of ideas (examples/idea_test_set) to reviewers: do their scores follow the intended quality?

    python examples/score_idea_test_set.py                                 # offline: mock reviewers, made-up scores
    python examples/score_idea_test_set.py --reviewers tk-gemma tk-qwen    # real reviewers (names from models.yaml)
    python examples/score_idea_test_set.py --reviewers gpt-oss-120b --replicates 3
    python examples/score_idea_test_set.py --reviewers tk-gemma tk-qwen --long   # the same ideas written out at length

Starts a run from the study.yaml that lies next to the ideas, writes the ideas of the set into the run as
ideas.csv and runs step 2 (review_ideas) on them. Prints the reviewers' mean score per idea and the rank correlation
between that score and the intended quality (1 = horrible ... 10 = brilliant). The run folder is kept, with every
review in idea_reviews.csv and the comparison in test_set_scores.csv.
"""
import argparse
import sys
import time
from pathlib import Path

import pandas as pd

import zeus

HERE = Path(__file__).resolve().parent


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--study", default="affective_polarization", help="the folder in examples/idea_test_set")
    ap.add_argument("--set", nargs="*", help="which sets, if there are several (a set is named after the model that wrote it); default: all")
    ap.add_argument("--reviewers", nargs="+", default=["mock-b", "mock-c"])
    ap.add_argument("--replicates", type=int, default=2)
    ap.add_argument("--long", action="store_true", help="the ideas written out at length (<set>/long/ideas.csv) instead of the set itself")
    ap.add_argument("--root", default="runs")
    ap.add_argument("--run-id", help="continue an earlier run of this script (its folder name under --root): "
                                     "the reviews it has are reused, the calls that failed are sent again")
    ap.add_argument("--models", default=str(HERE.parent / "models.yaml"))
    a = ap.parse_args(argv)
    base = HERE / "idea_test_set" / a.study
    set_of = (lambda p: p.parent.parent.name) if a.long else (lambda p: p.parent.name)     # a set is named after its folder
    sets = [p for p in sorted(base.glob("*/long/ideas.csv" if a.long else "*/ideas.csv")) if not a.set or set_of(p) in a.set]
    if not sets:
        print(f"no set of ideas in {base}", file=sys.stderr)
        return 2
    run = zeus.start_run(base / "study.yaml", root=a.root, run_id=a.run_id or f"idea_test_set_{'long_' if a.long else ''}{time.strftime('%Y%m%d-%H%M%S')}",
                         models=a.models, max_calls=20000)
    ideas, known = [], []
    for p in sets:
        for _, r in pd.read_csv(p).iterrows():
            iid = f"{set_of(p)}_{r['idea_id']}"
            ideas.append({"idea_id": iid, "round": 0, "model": set_of(p), "title": r["title"], "intuition": r["intuition"],
                          "mechanism": r["mechanism"], "description": r["description"],
                          "predicted_direction": r["predicted_direction"], "call_id": r["call_id"]})
            known.append({"idea_id": iid, "written_by": set_of(p), "intended_quality": r["intended_quality"], "title": r["title"]})
    run.add("ideas.csv", pd.DataFrame(ideas), ["idea_id"])
    zeus.review_ideas(run, reviewers=a.reviewers, replicates=a.replicates)
    rev = run.read("idea_reviews.csv")
    per = rev.pivot_table(index="idea_id", columns="reviewer", values="score", aggfunc="mean").reset_index()
    mean = rev.groupby("idea_id").agg(reviewers=("score", "mean"), reviews=("score", "size")).reset_index()
    t = pd.DataFrame(known).merge(mean, on="idea_id").merge(per, on="idea_id")
    t.to_csv(Path(run.dir) / "test_set_scores.csv", index=False)
    pd.set_option("display.width", 220)
    print(t.drop(columns=["idea_id"]).round(2).to_string(index=False))
    for name, d in [(set_of(s), t[t["written_by"] == set_of(s)]) for s in sets] + ([("all sets", t)] if len(sets) > 1 else []):
        rho = {c: round(float(d["intended_quality"].corr(d[c], method="spearman")), 2) for c in ["reviewers"] + list(a.reviewers) if c in d}
        print(f"{name}: rank correlation of intended quality and score: {rho}")
    print("run folder:", run.dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
