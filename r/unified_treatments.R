# The unified runner owns model calls. This subprocess runs the R treatment stage on private CSVs.
args <- commandArgs(trailingOnly = TRUE)
source_dir <- args[1]
work_dir <- args[2]
for (name in c("config.R", "parsing.R", "run.R", "steps.R")) {
  source(file.path(source_dir, "R", name))
}

input <- file("stdin", open = "r", encoding = "UTF-8")
chat_many <- function(run, jobs, raise_if_all_failed = TRUE) {
  request <- list(jobs = jobs, raise_if_all_failed = raise_if_all_failed)
  cat(jsonlite::toJSON(request, auto_unbox = TRUE, null = "null"), "\n", sep = "")
  flush(stdout())
  reply <- readLines(input, n = 1, warn = FALSE)
  if (!length(reply)) stop("unified runner closed the model call bridge")
  jsonlite::fromJSON(reply, simplifyVector = FALSE)
}

settings <- jsonlite::fromJSON(file.path(work_dir, "input.json"), simplifyVector = FALSE)
run <- list(dir = work_dir, study = load_study(settings$study), prompts_dir = settings$prompts_dir,
            literature_review = settings$literature_review)
arms <- generate_treatments(run, settings$model, ideas = unlist(settings$ideas),
                            n_per_idea = settings$n_per_idea, placebo = settings$placebo)
if (any(arms$arm_type == "treatment")) {
  review_treatments(run, unlist(settings$reviewers), replicates = settings$replicates)
  select_design(run, placebo = settings$placebo)
}
close(input)
