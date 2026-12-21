# run_workflow.R -- run the literature-review workflow, step by step.
#
#   Rscript run_workflow.R                    run all seven steps
#   Rscript run_workflow.R 1 2 3              steps 1 to 3
#   Rscript run_workflow.R 7 --tier middle    one step (the steps before it must have run)
#   Rscript run_workflow.R outcome-topic outcome-concept explanations predictor-topic predictor-concept effects link
#   Rscript run_workflow.R memory             rebuild the run's memory (memory/wiki/) from the saved results
#
# The steps:
#   1 OUTCOME TOPIC      the literature on the concept, broadly: key works, theory, qualitative work, levels
#   2 OUTCOME CONCEPT    the concept at the level of the individual person: scope, definition, measurement
#   3 EXPLANATIONS       what explains the concept (studies coded by the language model)
#   4 PREDICTOR TOPIC    the literature on the predictor in your mechanism, broadly
#   5 PREDICTOR CONCEPT  the predictor at the level of the individual person: scope, variants
#   6 EFFECTS            what the predictor affects (studies coded by the language model)
#   7 LINK               has anyone tested the predictor's effect on the concept?
# Each side goes the same way: explore the topic, pin down the concept, code the studies. A later step of a side
# uses the saved work of the earlier ones: asked for alone, it repeats them from what they saved.
# Steps 1-3 write to output/outcome/, steps 4-6 to output/predictor/, step 7 to output/link/.
#
# A run needs nobody watching: a step that fails is started again (STEP_TRIES, default 3) and continues where it
# stopped; run_status.json in the output folder lists the steps, their starts and minutes, and the last error.
#
# Tiers (how much is read; the searches are the same in every tier):
#   fast    steps 1 and 4 read at most 120 papers each; steps 3 and 6 code at most 600 studies each, step 7 at
#             most 180; abstracts only (default)
#   middle  steps 1 and 4: at most 360; steps 3 and 6: at most 2,400 each, step 7: at most 600; + full texts the
#             databases return directly (CORE, Europe PMC) and Semantic Scholar full-text passages
#   slow    steps 1 and 4: at most 720; all studies; + open-access PDFs; studies are coded again from their full text
# When a limit is reached, the most important studies are coded: found by a name and by OpenAlex's tags, close in
# meaning to the definition, much cited for their age (importance() in R/studies.R). LIT_TAGS=0 turns the tags off.
# A tier is a choice of how much to spend and how long to wait: choose one. Runs in different tiers are
# independent of each other: each has its own output folder (LIT_OUTPUT) and takes nothing from another tier's
# run. A folder that holds a run in another tier is refused, and so is LIT_SHARE from another tier.
#
# You write only the files in inputs/. Everything else is generated:
#   (templates and the rule that everything must run the same way: inputs/templates/README.md)
#   inputs/outcome.json     concept, definition, survey item (scored options; higher score = more of the concept)
#   inputs/mechanism.json   the mechanism, in plain words
#   (step 7 needs no input: it links the outputs of the steps before it)
#
# Each folder holds:
#   generated.json  what the language model generated from your inputs (readable, editable;
#                   reused until the inputs change -- delete it to regenerate)
#   concept_focus.json  the scope steps 2 and 5 set for the coding (editable in the same way)
#   result.json     inputs + generated content; the next step reads this
#   report.md, all_papers.csv, key_papers.bib
#
# Credentials (never printed):
#   .key            Semantic Scholar API key
#   .env            language model: link= and key= of an OpenAI-compatible endpoint
#                   (optional model=); or .anthropic_key for Claude

`%||%` <- function(a, b) if (is.null(a)) b else a
# Seven steps in three scripts: each side (outcome, predictor) runs in one script, which is told which of its steps
# are wanted (LIT_FOCUS for steps 2 and 5, LIT_CODED for steps 3 and 6) and takes the others from their saved work.
STEP_NAMES <- c("1" = "OUTCOME TOPIC", "2" = "OUTCOME CONCEPT", "3" = "EXPLANATIONS",
                "4" = "PREDICTOR TOPIC", "5" = "PREDICTOR CONCEPT", "6" = "EFFECTS", "7" = "LINK")
SCRIPTS <- c("1" = "R/step1_outcome_topic.R", "2" = "R/step1_outcome_topic.R", "3" = "R/step1_outcome_topic.R",        # sources R/step2_outcome_concept.R, R/step3_explanations.R
             "4" = "R/step4_predictor_topic.R", "5" = "R/step4_predictor_topic.R", "6" = "R/step4_predictor_topic.R",  # sources R/step5_predictor_concept.R, R/step6_effects.R
             "7" = "R/step7_link.R")

# Work from the folder this file is in
args_all <- commandArgs(trailingOnly = FALSE)
this <- sub("^--file=", "", args_all[grepl("^--file=", args_all)])
if (length(this)) setwd(dirname(normalizePath(this)))

run <- commandArgs(trailingOnly = TRUE)
# Rscript run_workflow.R memory [--summaries]: build the run's memory (R/memory.R) from what the steps saved in
# LIT_OUTPUT, without running a step. No model request unless --summaries is given.
if (length(run) && run[1] == "memory") {
  suppressMessages({ library(dplyr); library(purrr); library(tibble); library(jsonlite) })
  source("R/memory.R")
  root <- Sys.getenv("LIT_OUTPUT", "output")
  if (!file.exists(file.path(root, "outcome", "result.json"))) stop("No saved results in '", root, "': run the steps first (LIT_OUTPUT=<output folder>).", call. = FALSE)
  if ("--summaries" %in% run) source("R/llm.R")
  Sys.setenv(LIT_MEMORY = "1")
  memory_build(root, summaries = "--summaries" %in% run)
  message("Open ", file.path(root, "memory", "wiki", "index.md"))
  quit(save = "no")
}
tier <- "fast"
i <- which(run == "--tier" | startsWith(run, "--tier="))
if (length(i)) {
  tier <- if (run[i[1]] == "--tier") run[i[1] + 1] else sub("^--tier=", "", run[i[1]])
  run <- run[-c(i[1], if (run[i[1]] == "--tier") i[1] + 1)]
}
if (!tier %in% c("fast", "middle", "slow"))
  stop("Unknown tier '", tier, "': use fast, middle or slow", call. = FALSE)
Sys.setenv(LIT_TIER = tier)
message("Tier: ", tier)
# Steps can be given by number or by name.
alias <- setNames(names(STEP_NAMES), gsub(" ", "-", tolower(STEP_NAMES)))
key <- gsub("[ _]", "-", tolower(run))
run <- ifelse(key %in% names(alias), alias[key], run)
if (!length(run)) run <- names(STEP_NAMES)
unknown <- setdiff(run, names(STEP_NAMES))
if (length(unknown)) stop("Unknown step(s): ", paste(unknown, collapse = ", "), ". Use 1 to 7 or: ",
                          paste(names(alias), collapse = ", "), ".", call. = FALSE)
run <- sort(unique(run))
# One start of a script per side: LIT_FOCUS and LIT_CODED say which of its later steps are wanted.
jobs <- unname(split(run, SCRIPTS[run]))
jobs <- jobs[order(vapply(jobs, `[`, "", 1))]

# A run has to get through without anyone watching. Every step saves its work as it goes, so a step that
# fails (a search service or the model server down for a while) is simply started again, up to STEP_TRIES
# times with a pause; it then continues where it stopped. run_status.json says what happened, also when the
# run ends early: which steps finished, in how many starts and minutes, and the last error.
STEP_TRIES <- suppressWarnings(as.integer(Sys.getenv("STEP_TRIES", "3"))); if (is.na(STEP_TRIES) || STEP_TRIES < 1) STEP_TRIES <- 3L
STEP_PAUSE <- as.numeric(Sys.getenv("STEP_PAUSE", "120"))      # seconds before a step is started again
out_root <- Sys.getenv("LIT_OUTPUT", "output")
dir.create(out_root, recursive = TRUE, showWarnings = FALSE)
# Output folders of earlier versions (three-step and five-step names) are renamed once.
FOLDERS <- c(outcome = "outcome", predictor = "predictor", link = "link")
OLD_FOLDERS <- list(outcome = c("steps12_concept", "step1_concept"), predictor = c("steps34_predictor", "step2_predictor"), link = c("step5_link", "step3_link"))
for (new in names(OLD_FOLDERS)) for (old in OLD_FOLDERS[[new]]) if (dir.exists(file.path(out_root, old)) && !dir.exists(file.path(out_root, new))) {
  file.rename(file.path(out_root, old), file.path(out_root, new))
  message("Renamed ", file.path(out_root, old), " to ", new)
}
# One folder, one tier. The tier a folder was run in: from run_status.json, else from the steps' results.
folder_tier <- function(dir) {
  get <- function(f, ...) tryCatch({ if (!file.exists(file.path(dir, f))) return(NULL); x <- jsonlite::read_json(file.path(dir, f)); for (k in c(...)) x <- x[[k]]; if (is.character(x) && length(x) == 1) x },
                                   error = function(e) NULL)
  get("run_status.json", "tier") %||% get(file.path("outcome", "result.json"), "explanations", "tier") %||%
    get(file.path("predictor", "result.json"), "effects", "tier") %||% get(file.path("link", "result.json"), "tier")
}
had <- folder_tier(out_root)
if (!is.null(had) && had %in% c("fast", "middle", "slow") && had != tier)
  stop("The folder '", out_root, "' holds a run in the ", had, " tier. Runs in different tiers are independent: give this ", tier,
       " run its own folder (LIT_OUTPUT=<new folder>), or move or delete '", out_root, "' first.", call. = FALSE)
# LIT_SHARE=<another output folder of the same tier>: start from that run's search names, search terms, saved
# searches and the scope steps 2 and 5 set (say, a small trial before the full run). Only what this folder does
# not have yet is copied; readings and codings are never copied. Nothing is taken from a run in another tier.
share <- Sys.getenv("LIT_SHARE")
if (nzchar(share) && dir.exists(share)) {
  theirs <- folder_tier(share)
  if (!is.null(theirs) && theirs %in% c("fast", "middle", "slow") && theirs != tier)
    stop("LIT_SHARE: '", share, "' holds a run in the ", theirs, " tier; this run is in the ", tier,
         " tier. Runs in different tiers take nothing from each other: leave LIT_SHARE out.", call. = FALSE)
}
if (nzchar(share) && dir.exists(share)) for (d in FOLDERS) {
  from <- file.path(share, c(d, OLD_FOLDERS[[d]])); from <- from[dir.exists(from)][1]; to <- file.path(out_root, d)
  if (is.na(from) || file.exists(file.path(to, "generated.json"))) next
  dir.create(to, recursive = TRUE, showWarnings = FALSE)
  for (f in c("generated.json", "direction_check.json", "concept_focus.json", "search_meta.json", "searches.csv", "tags.json"))
    if (file.exists(file.path(from, f))) file.copy(file.path(from, f), file.path(to, f))
  if (dir.exists(file.path(from, "search_cache"))) file.copy(file.path(from, "search_cache"), to, recursive = TRUE)
  message("Search names, terms, saved searches and scope of ", d, " taken from ", from)
}
status <- list(tier = tier, steps_asked = I(run), started = format(Sys.time(), "%Y-%m-%d %H:%M"), finished = NA, ok = FALSE, steps = list())
# A start that asks for some of the steps (step 7 again, say) keeps what an earlier start in this folder recorded for the others
# (run_started: when that start began); before 0.6.3 the file then showed only the steps of the last start.
status$steps <- tryCatch({
  old <- jsonlite::read_json(file.path(out_root, "run_status.json"))
  keep <- Filter(function(s) is.list(s) && !is.null(s$step) && !(s$step %in% run), old$steps)
  lapply(keep, function(s) { s[vapply(s, is.null, TRUE)] <- list(NA); if (is.null(s$run_started)) s$run_started <- old$started; s })
}, error = function(e) list(), warning = function(w) list())
save_status <- function() { if (length(status$steps)) status$steps <- status$steps[order(vapply(status$steps, function(s) as.character(s$step), ""))]
  writeLines(jsonlite::toJSON(status, pretty = TRUE, auto_unbox = TRUE, na = "null"), file.path(out_root, "run_status.json")) }
for (job in jobs) {
  script <- SCRIPTS[[job[1]]]; label <- paste(job, STEP_NAMES[job], collapse = " + ")
  Sys.setenv(LIT_CODED = if (any(job %in% c("3", "6"))) "1" else "0", LIT_FOCUS = if (any(job %in% c("2", "3", "5", "6"))) "1" else "0")
  t0 <- Sys.time(); err <- NULL; last <- ""
  for (try in seq_len(STEP_TRIES)) {
    t1 <- Sys.time()
    message("\n==================== STEP ", label, ": ", script, if (try > 1) paste0(" (start ", try, ")"), " ====================")
    err <- tryCatch({ source(script, local = new.env()); NULL }, error = function(e) conditionMessage(e))
    if (is.null(err)) break
    Sys.unsetenv("REFRESH_SEARCHES")          # asked for once: a restart keeps the searches the stopped start has already made
    message("\nStep ", label, " stopped: ", err)
    # The same error again within a minute will not go away by waiting (a wrong input, a missing key or file).
    if (identical(err, last) && difftime(Sys.time(), t1, units = "secs") < 60) { message("The same error at once: not starting again."); break }
    last <- err
    if (try < STEP_TRIES) { message("Starting it again in ", STEP_PAUSE, " s; finished work is reused."); Sys.sleep(STEP_PAUSE) }
  }
  # Steps that ran in one script share its starts; each step's own minutes are in the script's result.json (last start only:
  # work saved by an earlier start is not counted again). minutes_script is the whole script, restarts and pauses included.
  own <- tryCatch(jsonlite::read_json(file.path(out_root, c("1" = "outcome", "2" = "outcome", "3" = "outcome", "4" = "predictor", "5" = "predictor", "6" = "predictor", "7" = "link")[[job[1]]], "result.json"))$minutes,
                  error = function(e) NULL)
  total <- round(as.numeric(difftime(Sys.time(), t0, units = "mins")), 1)
  for (s in job) status$steps[[STEP_NAMES[[s]]]] <- list(step = s, ok = is.null(err), starts = try,
    minutes = if (is.null(err) && !is.null(own[[s]])) own[[s]] else if (length(job) == 1) total else NA, minutes_script = total, ran_with = setdiff(job, s), error = err %||% NA)
  # What each model endpoint did so far in this run (answers, failures, speed, set aside or not): see R/llm.R.
  # (The steps source R/llm.R into the global environment.)
  if (exists("llm_endpoint_summary") && exists("LLM_ENDPOINTS") && length(LLM_ENDPOINTS) > 1)
    status$models <- tryCatch(as.list(llm_endpoint_summary()), error = function(e) NULL)
  save_status()
  if (!is.null(err)) {
    status$finished <- format(Sys.time(), "%Y-%m-%d %H:%M"); save_status()
    message("\nThe workflow stopped at step ", label, " after ", try, " starts. See ", file.path(out_root, "run_status.json"),
            ". Run the same command again to continue.")
    quit(status = 1, save = "no")
  }
}
# What a reader should know before trusting the reports, gathered from the steps' results.
status$notes <- tryCatch({
  rd <- function(d) { f <- file.path(out_root, d, "result.json"); if (file.exists(f)) jsonlite::read_json(f) }
  s1 <- rd("outcome"); s2 <- rd("predictor"); s3 <- rd("link"); n <- character()
  num <- function(x) if (is.null(x) || !length(x) || is.na(suppressWarnings(as.numeric(x)))) 0 else as.numeric(x)
  if (!any(c("1", "2", "3") %in% run)) s1 <- NULL; if (!any(c("4", "5", "6") %in% run)) s2 <- NULL; if (!"7" %in% run) s3 <- NULL
  if (isTRUE(s1$direction_check$item_reversed)) n <- c(n, "The survey item ran against the concept; its scores were turned round for this run (aligned_input.json in the outcome folder).")
  e <- s1$explanations
  if (!is.null(e) && num(e$n_explanatory) < 10) n <- c(n, sprintf("Thin: only %d of %d coded studies explain the concept.", num(e$n_explanatory), num(e$n_coded)))
  f <- s2$effects
  if (!is.null(f)) {
    if (num(f$n_testing) < 10) n <- c(n, sprintf("Thin: only %d of %d coded studies test effects of the predictor.", num(f$n_testing), num(f$n_coded)))
    if (num(f$n_findings) > 0 && num(f$n_variant) + num(f$n_opposite) > 0.8 * num(f$n_findings))
      n <- c(n, sprintf("Of step 6's %d findings %s on the predictor as defined; the rest are on its opposite (%d) or a variant (%d).",
                        num(f$n_findings), { k <- num(f$n_findings) - num(f$n_variant) - num(f$n_opposite); if (k == 0) "none is" else if (k == 1) "only 1 is" else sprintf("only %d are", k) },
                        num(f$n_opposite), num(f$n_variant)))
  }
  if (!is.null(s3) && num(s3$n_relevant) < 10) n <- c(n, sprintf("Thin: step 7 found only %d relevant stud%s.", num(s3$n_relevant), if (num(s3$n_relevant) == 1) "y" else "ies"))
  as.list(n)
}, error = function(e) list())
status$finished <- format(Sys.time(), "%Y-%m-%d %H:%M"); status$ok <- TRUE; save_status()
for (x in status$notes) message("NOTE: ", x)
message("\nWorkflow finished. Outputs are in ", out_root, "/ (times per step: run_status.json).")
