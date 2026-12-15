# A literature review from a memory map (a separate component: no step of Zeus calls it).
#   Rscript examples/literature_review.R          # no model: the evidence digest
#   Rscript examples/literature_review.R --tk     # tk-gemma writes the prose (VPN + key in .env)
# Writes the three reviews to runs/literature_review_example/.
library(zeus)

args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", grep("^--file=", args, value = TRUE)[1])))
maps <- file.path(dirname(here), "memory_maps")
out <- file.path(dirname(here), "runs", "literature_review_example")
study <- file.path(here, "literature_review", "study.yaml")
model <- if ("--tk" %in% args) "tk-gemma" else NULL
idea <- list(title = "Seeing the other side's real views",
             mechanism = paste("People overestimate how extreme the other party's voters are; an accurate picture",
                               "lowers the sense of threat and with it the dislike."),
             design = paste("The treatment group reads the true distribution of opinions among the other party's",
                            "voters on three issues; the control group reads a text of the same length about the weather."))

print(list_memory_maps(maps)[, c("name", "domain", "papers", "built")], row.names = FALSE)
calls <- list(
  dependent_variable = list(study = study),                       # the full review, before ideas are drafted
  idea = list(study = study, idea = idea),                        # one idea: its predictor, its effect, where it stands
  question = list(question = "Does anger make partisans more hostile to the other party?"),
  not_covered = list(study = file.path(here, "phoneless_schools", "study.yaml"))   # a topic this map does not cover
)
for (name in names(calls)) {
  rev <- do.call(literature_review, c(calls[[name]], list(memory_map = maps, model = model,
                 models = file.path(dirname(here), "models.yaml"), out_dir = file.path(out, name))))
  cat(sprintf("%s: %s, %s review, map %s, coverage %s (%s), %d papers cited, %d words -> %s\n", name, rev$status,
              rev$kind, rev$map, format(rev$coverage), rev$covered, length(rev$cited),
              length(strsplit(rev$text, "\\s+")[[1]]), rev$files$review))
}
