"""The folders of the literature workflow inside <map>/workflow/, named as the workflow names them (branch levente/lit-review-v2, version 0.3.1, five steps):
steps 1-2 in steps12_concept, steps 3-4 in steps34_predictor, step 5 in step5_link. A folder under the name of the three-step version is renamed once,
as the workflow's run_workflow.R does, so that both read and write the same folder."""
from pathlib import Path

STEPS12, STEPS34, STEP5 = "steps12_concept", "steps34_predictor", "step5_link"
OLD = {"step1_concept": STEPS12, "step2_predictor": STEPS34, "step3_link": STEP5}


def folder(map_dir, name=STEPS12):
    """<map>/workflow/<name>, after renaming the folder of the old name if only that one is there."""
    w = Path(map_dir) / "workflow"; new = w / name
    for old, now in OLD.items():
        if now == name and (w / old).is_dir() and not new.exists():
            (w / old).rename(new)
    return new
