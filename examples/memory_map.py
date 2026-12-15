"""The memory map as a store that modules read from and write to (no step of Zeus calls it).

    python examples/memory_map.py

Works on a copy of the small example map in runs/memory_map_example/, so nothing in the
repository changes.
"""
import shutil
from pathlib import Path

from zeus.memory_map import add_evidence, find_evidence, recall, remember, which_map

HERE = Path(__file__).resolve().parent
MAP = HERE.parent / "runs" / "memory_map_example" / "map_excerpt"
shutil.rmtree(MAP.parent, ignore_errors=True)
shutil.copytree(HERE / "literature_review" / "map_excerpt", MAP)

# 1. Which map covers a study, and what does it hold on an idea?
print(which_map(MAP, study=HERE / "affective_polarization" / "study.yaml"))
idea = "Show voters the true distribution of opinions among the other party's supporters."
print(find_evidence(MAP, idea=idea, max_rows=3)[["ref", "score", "short", "finding"]].to_string(index=False), "\n")

# 2. A module adds a paper it found (a paper already in the map is skipped).
print(add_evidence(MAP, [{"title": "A new experiment on correcting misperceptions", "doi": "10.0000/example.1",
                          "finding": "Accurate information about the other side lowered animosity.",
                          "design": "survey experiment", "year": 2026, "role": "threat", "claims": ["C3"]},
                         {"title": "(Mis)estimating Affective Polarization", "finding": "Already in the map."}],
                   source="my_module"), "\n")

# 3. Modules remember what they did, and later runs ask before repeating it.
remember(MAP, "idea", idea, source="idea_review", study_id="affective_polarization", grade=2, refs=["E184"])
remember(MAP, "idea", "Have voters read a text about cephalopods.", source="idea_review",
         study_id="affective_polarization", grade=0)
remember(MAP, "result", "Correcting misperceptions of the other side: no effect on warmth.", source="analysis",
         study_id="affective_polarization", effect=-0.02)
print(recall(MAP, "correcting misperceptions of the other party")[["id", "kind", "score", "text"]].to_string(index=False))
print(recall(MAP, kind="idea", grade=0)[["id", "text", "fields"]].to_string(index=False))   # the bad ideas so far
