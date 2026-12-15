"""Grade ideas and predict a paper's citations with our own trained scorers (separate modules;
no step of Zeus calls them).

    python examples/scorers.py                     # offline: made-up numbers
    python examples/scorers.py tk-idea-grader      # the served idea grader (ZEUS_SCORER_URL in .env)

Works on a copy of the small example map in runs/scorers_example/, so nothing in the repository
changes.
"""
import shutil
import sys
from pathlib import Path

from zeus.citation_predictor import predict_citations
from zeus.idea_grader import grade_ideas
from zeus.memory_map import recall

HERE = Path(__file__).resolve().parent
MAP = HERE.parent / "runs" / "scorers_example" / "map_excerpt"
STUDY = HERE / "affective_polarization" / "study.yaml"
grader = sys.argv[1] if len(sys.argv) > 1 else "mock"
shutil.rmtree(MAP.parent, ignore_errors=True)
shutil.copytree(HERE / "literature_review" / "map_excerpt", MAP)

ideas = [
    {"idea_id": "A", "title": "What the other side really thinks",
     "intuition": "Partisans believe that supporters of the other party are far more extreme than they are.",
     "mechanism": "An accurate picture of the other side lowers the threat people feel, and with it their animosity.",
     "design": "A survey experiment: respondents see the real distribution of the other party's views; the control "
               "group sees nothing; the outcome is a feeling thermometer towards the other party's supporters."},
    {"idea_id": "B", "title": "Reading about octopuses",
     "intuition": "Curiosity about an unrelated topic puts people in a more open frame of mind.",
     "mechanism": "Analytic attention to a neutral text spills over into less hostile judgements of opponents.",
     "design": "A survey experiment: respondents read a short biology text or nothing, then rate the other party."},
]

# 1. Grade the ideas. With a map, each idea also gets the closest papers and the earlier ideas alike,
#    and remember=True writes the graded ideas into the map.
grades = grade_ideas(ideas, model=grader, memory_map=MAP, study=STUDY, remember=True)
print(grades[["idea_id", "status", "label", "expected_grade", "closest", "earlier", "error"]].to_string(index=False), "\n")

# 2. A later run asks the map what was already tried, e.g. every idea that was graded bad.
bad = recall(MAP, kind="idea", label="bad")
print(f"{len(bad)} idea(s) graded bad so far:", list(bad["fields"].map(lambda f: f["title"])), "\n")
again = grade_ideas([dict(ideas[0], idea_id="A2")], model=grader, memory_map=MAP, study=STUDY)
print("the same idea again finds the earlier note:", again["earlier"][0], "\n")

# 3. The citation predictor reads a whole paper (here a stand-in text; the mock makes up the numbers).
paper = "Correcting misperceptions of the other party. " + "We report a preregistered survey experiment. " * 80
print(predict_citations({"id": "draft", "text": paper}, model="mock")
      [["paper_id", "status", "predicted", "p_predicted", "expected", "p_cited", "words"]].to_string(index=False))
