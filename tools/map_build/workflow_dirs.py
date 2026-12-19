"""The folders of the literature workflow inside <map>/workflow/, named as the workflow names them (version 0.3.5, seven steps; the
Python port is zeus.litreview): steps 1-3 in outcome, steps 4-6 in predictor, step 7 in link. A folder under the name of the five-step
(steps12_concept, steps34_predictor, step5_link) or three-step version is renamed once, as the workflow's runner does, so that both read
and write the same folder. STEPS12, STEPS34 and STEP5 keep their old names for the scripts that use them."""
from pathlib import Path

OUTCOME, PREDICTOR, LINK = "outcome", "predictor", "link"
STEPS12, STEPS34, STEP5 = OUTCOME, PREDICTOR, LINK
OLD = {"steps12_concept": OUTCOME, "step1_concept": OUTCOME, "steps34_predictor": PREDICTOR, "step2_predictor": PREDICTOR,
       "step5_link": LINK, "step3_link": LINK}


def folder(map_dir, name=OUTCOME):
    """<map>/workflow/<name>, after renaming the folder of an old name if only that one is there."""
    w = Path(map_dir) / "workflow"; new = w / name
    for old, now in OLD.items():
        if now == name and (w / old).is_dir() and not new.exists():
            (w / old).rename(new)
    return new
