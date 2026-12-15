# A literature review from a memory map (a separate component: no step of Zeus calls it).
#   Rscript examples/literature_review.R          # no model: the evidence digest
#   Rscript examples/literature_review.R --tk     # tk-gemma writes the prose (VPN + key in .env)
# Writes the reviews to runs/literature_review_example/.
library(zeus)

args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", grep("^--file=", args, value = TRUE)[1])))
maps <- file.path(dirname(here), "memory_maps")
out <- file.path(dirname(here), "runs", "literature_review_example")
studies <- c("affective_polarization", "prejudice_immigrants", "school_funding")   # examples/<name>/study.yaml
model <- if ("--tk" %in% args) "tk-gemma" else NULL
idea <- list(title = "Seeing the other side's real views",
             mechanism = paste("People overestimate how extreme the other party's voters are; an accurate picture",
                               "lowers the sense of threat and with it the dislike."),
             design = paste("The treatment group reads the true distribution of opinions among the other party's",
                            "voters on three issues; the control group reads a text of the same length about the weather."))

print(list_memory_maps(maps)[, c("name", "domain", "papers", "built")], row.names = FALSE)
# the full review of each study's dependent variable, to read before ideas are drafted
calls <- lapply(stats::setNames(studies, studies), function(name) list(study = file.path(here, name, "study.yaml")))
calls <- c(calls, list(
  idea = list(study = file.path(here, "affective_polarization", "study.yaml"), idea = idea),   # one idea: its predictor, its effect
  question = list(question = "Does anger make partisans more hostile to the other party?"),
  not_covered = list(study = file.path(here, "phoneless_schools", "study.yaml"))                # a topic no map covers
))
for (name in names(calls)) {
  rev <- do.call(literature_review, c(calls[[name]], list(memory_map = maps, model = model,
                 models = file.path(dirname(here), "models.yaml"), out_dir = file.path(out, name))))
  cat(sprintf("%s: %s, %s review, map %s, coverage %s (%s), %d papers cited, %d words -> %s\n", name, rev$status,
              rev$kind, rev$map, format(rev$coverage), rev$covered, length(rev$cited),
              length(strsplit(rev$text, "\\s+")[[1]]), rev$files$review))
}
