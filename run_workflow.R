# run_workflow.R -- run the literature-review workflow, step by step.
#
#   Rscript run_workflow.R                    run all five steps
#   Rscript run_workflow.R 1 2                steps 1 and 2
#   Rscript run_workflow.R 5 --tier middle    one step (the steps before it must have run)
#   Rscript run_workflow.R concept explanations predictor effects link     steps by name
#
# The steps:
#   1 CONCEPT       the literature on the concept: key works, definitions, measurement
#   2 EXPLANATIONS  what explains the concept (studies coded by the language model)
#   3 PREDICTOR     the literature on the predictor in your mechanism
#   4 EFFECTS       what the predictor affects (studies coded by the language model)
#   5 LINK          has anyone tested the predictor's effect on the concept?
# Steps 2 and 4 use the searches of the step before them: asked for alone, they repeat it from its saved work.
# Steps 1-2 write to output/steps12_concept/, steps 3-4 to output/steps34_predictor/, step 5 to output/step5_link/
# (folder names from the time there were three steps).
#
# A run needs nobody watching: a step that fails is started again (STEP_TRIES, default 3) and continues where it
# stopped; run_status.json in the output folder lists the steps, their starts and minutes, and the last error.
#
# Tiers (how much is read; steps 1 and 3 are the same in every tier):
#   fast    steps 2 and 4: at most 500 studies each, step 5: at most 150; abstracts only (default)
#   middle  steps 2 and 4: at most 2,000 each, step 5: at most 500; + full texts the databases return directly
#             (CORE, Europe PMC) and Semantic Scholar full-text passages, several papers per request
#   slow    all studies; + open-access PDFs; studies are coded again from their full text
# Use the same tier for all steps: step 5 relies on the codings of steps 2 and 4.
# The tiers share their caches: a slower tier run later reuses what a faster one did.
#
# You write only the files in inputs/. Everything else is generated:
#   (templates and the rule that everything must run the same way: inputs/templates/README.md)
#   inputs/step1_concept.json     concept, definition, survey item (scored options; higher score = more of the concept)
#   inputs/step3_mechanism.json   the mechanism, in plain words
#   (step 5 needs no input: it links the outputs of the steps before it)
#
# Each folder holds:
#   generated.json  what the language model generated from your inputs (readable, editable;
#                   reused until the inputs change -- delete it to regenerate)
#   result.json     inputs + generated content; the next step reads this
#   report.md, all_papers.csv, key_papers.bib
#
# Credentials (never printed):
#   .key            Semantic Scholar API key
#   .env            language model: link= and key= of an OpenAI-compatible endpoint
#                   (optional model=); or .anthropic_key for Claude

`%||%` <- function(a, b) if (is.null(a)) b else a
# Five steps in three scripts. Steps 2 and 4 are coded by the language model and run inside the script of the
# step before them, whose saved searches they need: asking for step 2 alone repeats step 1 from its saved work first.
STEP_NAMES <- c("1" = "CONCEPT", "2" = "EXPLANATIONS", "3" = "PREDICTOR", "4" = "EFFECTS", "5" = "LINK")
SCRIPTS <- c("1" = "R/step1_concept.R",      # 1 CONCEPT: the literature on the concept; 2 EXPLANATIONS: what explains it
             "2" = "R/step1_concept.R",      #   (R/step2_explanations.R, sourced by it)
             "3" = "R/step3_predictor.R",    # 3 PREDICTOR: the literature on the predictor; 4 EFFECTS: what it affects
             "4" = "R/step3_predictor.R",    #   (R/step4_effects.R, sourced by it)
             "5" = "R/step5_link.R")         # 5 LINK: studies of predictor -> concept (no new input)

# Work from the folder this file is in
args_all <- commandArgs(trailingOnly = FALSE)
this <- sub("^--file=", "", args_all[grepl("^--file=", args_all)])
if (length(this)) setwd(dirname(normalizePath(this)))

run <- commandArgs(trailingOnly = TRUE)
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
alias <- setNames(names(STEP_NAMES), tolower(STEP_NAMES)); alias <- c(alias, outcome = "1", mechanism = "3")
run <- ifelse(tolower(run) %in% names(alias), alias[tolower(run)], run)
if (!length(run)) run <- names(STEP_NAMES)
unknown <- setdiff(run, names(STEP_NAMES))
if (length(unknown)) stop("Unknown step(s): ", paste(unknown, collapse = ", "), ". Use 1 to 5 or: ",
                          paste(tolower(STEP_NAMES), collapse = ", "), ".", call. = FALSE)
run <- sort(unique(run))
# One start of a script per pair of steps: LIT_CODED says whether its model-coded step (2 or 4) is wanted.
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
# Outputs made before version 0.3.1 used the folder names of the three-step workflow: they are renamed once.
FOLDERS <- c(step1_concept = "steps12_concept", step2_predictor = "steps34_predictor", step3_link = "step5_link")
for (old in names(FOLDERS)) if (dir.exists(file.path(out_root, old)) && !dir.exists(file.path(out_root, FOLDERS[[old]]))) {
  file.rename(file.path(out_root, old), file.path(out_root, FOLDERS[[old]]))
  message("Renamed ", file.path(out_root, old), " to ", FOLDERS[[old]], " (five-step names)")
}
# LIT_SHARE=<another output folder>: start from that run's search names, search terms and saved searches, so that
# two runs (say, two tiers kept in separate folders) differ only in what they read and code. Only what this folder
# does not have yet is copied; codings are never copied.
share <- Sys.getenv("LIT_SHARE")
if (nzchar(share) && dir.exists(share)) for (d in FOLDERS) {
  from <- file.path(share, d); to <- file.path(out_root, d)
  if (!dir.exists(from) || file.exists(file.path(to, "generated.json"))) next
  dir.create(to, recursive = TRUE, showWarnings = FALSE)
  for (f in c("generated.json", "direction_check.json", "search_meta.json", "searches.csv"))
    if (file.exists(file.path(from, f))) file.copy(file.path(from, f), file.path(to, f))
  if (dir.exists(file.path(from, "search_cache"))) file.copy(file.path(from, "search_cache"), to, recursive = TRUE)
  message("Search names, terms and saved searches of ", d, " taken from ", from)
}
status <- list(tier = tier, steps_asked = I(run), started = format(Sys.time(), "%Y-%m-%d %H:%M"), finished = NA, ok = FALSE, steps = list())
save_status <- function() writeLines(jsonlite::toJSON(status, pretty = TRUE, auto_unbox = TRUE, na = "null"),
                                     file.path(out_root, "run_status.json"))
for (job in jobs) {
  script <- SCRIPTS[[job[1]]]; label <- paste(job, STEP_NAMES[job], collapse = " + ")
  Sys.setenv(LIT_CODED = if (any(job %in% c("2", "4"))) "1" else "0")
  t0 <- Sys.time(); err <- NULL; last <- ""
  for (try in seq_len(STEP_TRIES)) {
    t1 <- Sys.time()
    message("\n==================== STEP ", label, ": ", script, if (try > 1) paste0(" (start ", try, ")"), " ====================")
    err <- tryCatch({ source(script, local = new.env()); NULL }, error = function(e) conditionMessage(e))
    if (is.null(err)) break
    message("\nStep ", label, " stopped: ", err)
    # The same error again within a minute will not go away by waiting (a wrong input, a missing key or file).
    if (identical(err, last) && difftime(Sys.time(), t1, units = "secs") < 60) { message("The same error at once: not starting again."); break }
    last <- err
    if (try < STEP_TRIES) { message("Starting it again in ", STEP_PAUSE, " s; finished work is reused."); Sys.sleep(STEP_PAUSE) }
  }
  for (s in job) status$steps[[STEP_NAMES[[s]]]] <- list(step = s, ok = is.null(err), starts = try,
    minutes = round(as.numeric(difftime(Sys.time(), t0, units = "mins")), 1), ran_with = setdiff(job, s), error = err %||% NA)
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
  s1 <- rd("steps12_concept"); s2 <- rd("steps34_predictor"); s3 <- rd("step5_link"); n <- character()
  num <- function(x) if (is.null(x) || !length(x) || is.na(suppressWarnings(as.numeric(x)))) 0 else as.numeric(x)
  if (!any(c("1", "2") %in% run)) s1 <- NULL; if (!any(c("3", "4") %in% run)) s2 <- NULL; if (!"5" %in% run) s3 <- NULL
  if (isTRUE(s1$direction_check$item_reversed)) n <- c(n, "The survey item ran against the concept; its scores and the desired direction were turned round for this run (step 1's aligned_input.json).")
  e <- s1$explanations
  if (!is.null(e) && num(e$n_explanatory) < 10) n <- c(n, sprintf("Thin: only %d of %d coded studies explain the concept.", num(e$n_explanatory), num(e$n_coded)))
  f <- s2$effects
  if (!is.null(f)) {
    if (num(f$n_testing) < 10) n <- c(n, sprintf("Thin: only %d of %d coded studies test effects of the predictor.", num(f$n_testing), num(f$n_coded)))
    if (num(f$n_findings) > 0 && num(f$n_variant) + num(f$n_opposite) > 0.8 * num(f$n_findings))
      n <- c(n, sprintf("Of step 4's %d findings only %d are on the predictor as defined; the rest are on its opposite (%d) or a variant (%d).",
                        num(f$n_findings), num(f$n_findings) - num(f$n_variant) - num(f$n_opposite), num(f$n_opposite), num(f$n_variant)))
  }
  if (!is.null(s3) && num(s3$n_relevant) < 10) n <- c(n, sprintf("Thin: step 5 found only %d relevant studies.", num(s3$n_relevant)))
  as.list(n)
}, error = function(e) list())
status$finished <- format(Sys.time(), "%Y-%m-%d %H:%M"); status$ok <- TRUE; save_status()
for (x in status$notes) message("NOTE: ", x)
message("\nWorkflow finished. Outputs are in ", out_root, "/ (times per step: run_status.json).")
