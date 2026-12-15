"""A literature review from a memory map (a separate component: no step of Zeus calls it).

    python examples/literature_review.py            # no model: the evidence digest
    python examples/literature_review.py --tk       # tk-gemma writes the prose (VPN + key in .env)

Writes the reviews to runs/literature_review_example/.
"""
import sys
from pathlib import Path

from zeus.literature import list_memory_maps, literature_review

HERE = Path(__file__).resolve().parent
MAPS = HERE.parent / "memory_maps"
OUT = HERE.parent / "runs" / "literature_review_example"
STUDIES = ["affective_polarization", "prejudice_immigrants", "school_funding"]   # examples/<name>/study.yaml
MODEL = "tk-gemma" if "--tk" in sys.argv else None
IDEA = {"title": "Seeing the other side's real views",
        "mechanism": "People overestimate how extreme the other party's voters are; an accurate picture lowers "
                     "the sense of threat and with it the dislike.",
        "design": "The treatment group reads the true distribution of opinions among the other party's voters "
                  "on three issues; the control group reads a text of the same length about the weather."}

print(list_memory_maps(MAPS)[["name", "domain", "papers", "built"]].to_string(index=False), "\n")
# the full review of each study's dependent variable, to read before ideas are drafted
calls = {name: dict(study=HERE / name / "study.yaml") for name in STUDIES}
calls.update({
    "idea": dict(study=HERE / "affective_polarization" / "study.yaml", idea=IDEA),   # one idea: its predictor, its effect
    "question": dict(question="Does anger make partisans more hostile to the other party?"),
    "not_covered": dict(study=HERE / "phoneless_schools" / "study.yaml"),            # a topic no map covers
})
for name, args in calls.items():
    rev = literature_review(memory_map=MAPS, model=MODEL, models=str(HERE.parent / "models.yaml"),
                            out_dir=OUT / name, **args)
    print(f"{name}: {rev['status']}, {rev['kind']} review, map {rev['map']}, coverage {rev['coverage']} "
          f"({rev['covered']}), {len(rev['cited'])} papers cited, {len(rev['text'].split())} words "
          f"-> {rev['files']['review']}")
