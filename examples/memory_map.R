# The memory map as a store that modules read from and write to (no step of Zeus calls it).
#   Rscript examples/memory_map.R
# Works on a copy of the small example map in runs/memory_map_example/, so nothing in the
# repository changes.
library(zeus)

args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", grep("^--file=", args, value = TRUE)[1])))
out <- file.path(dirname(here), "runs", "memory_map_example")
unlink(out, recursive = TRUE)
dir.create(out, recursive = TRUE)
file.copy(file.path(here, "literature_review", "map_excerpt"), out, recursive = TRUE)
map <- file.path(out, "map_excerpt")

# 1. Which map covers a study, and what does it hold on an idea?
str(which_map(map, study = file.path(here, "affective_polarization", "study.yaml"))[c("map", "coverage", "covered")])
idea <- "Show voters the true distribution of opinions among the other party's supporters."
print(find_evidence(map, idea = idea, max_rows = 3)[, c("ref", "score", "short")], row.names = FALSE)

# 2. A module adds a paper it found (a paper already in the map is skipped).
str(add_evidence(map, list(
  list(title = "A new experiment on correcting misperceptions", doi = "10.0000/example.1",
       finding = "Accurate information about the other side lowered animosity.",
       design = "survey experiment", year = 2026, role = "threat", claims = "C3"),
  list(title = "(Mis)estimating Affective Polarization", finding = "Already in the map.")), source = "my_module"))

# 3. Modules remember what they did, and later runs ask before repeating it.
remember(map, "idea", idea, source = "idea_review", study_id = "affective_polarization", grade = 2, refs = "E184")
remember(map, "idea", "Have voters read a text about cephalopods.", source = "idea_review",
         study_id = "affective_polarization", grade = 0)
remember(map, "result", "Correcting misperceptions of the other side: no effect on warmth.", source = "analysis",
         study_id = "affective_polarization", effect = -0.02)
print(recall(map, "correcting misperceptions of the other party")[, c("id", "kind", "score", "text")], row.names = FALSE)
print(recall(map, kind = "idea", grade = 0)[, c("id", "text")], row.names = FALSE)   # the bad ideas so far
