"""Grade ideas and predict a paper's citations with our own trained scorers (separate modules;
no step of Zeus calls them).

    python examples/scorers.py                     # offline: made-up numbers
    python examples/scorers.py tk-idea-grader      # the served idea grader (ZEUS_SCORER_URL in .env)

Nothing in the repository changes.
"""
import sys
from pathlib import Path

from zeus.citation_predictor import predict_citations
from zeus.idea_grader import grade_ideas

HERE = Path(__file__).resolve().parent
STUDY = HERE / "affective_polarization" / "study.yaml"
grader = sys.argv[1] if len(sys.argv) > 1 else "mock"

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

# 1. Grade the ideas.
grades = grade_ideas(ideas, model=grader, study=STUDY)
print(grades[["idea_id", "status", "label", "expected_grade", "error"]].to_string(index=False), "\n")

# 2. The citation predictor reads a whole paper (here a stand-in text; the mock makes up the numbers).
paper = "Correcting misperceptions of the other party. " + "We report a preregistered survey experiment. " * 80
print(predict_citations({"id": "draft", "text": paper}, model="mock")
      [["paper_id", "status", "predicted", "p_predicted", "expected", "p_cited", "words"]].to_string(index=False))
