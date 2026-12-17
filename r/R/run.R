# A run = one study = one folder. Every step reads and writes plain CSV files in it.

new_run <- function(dir, study, models, prompts_dir, max_calls, workers) {
  run <- new.env()
  run$dir <- normalizePath(dir, mustWork = TRUE)
  run$study <- study
  run$models <- models
  run$prompts_dir <- prompts_dir
  run$max_calls <- max_calls
  run$workers <- workers
  run$new_calls <- 0
  run$cache <- new.env(hash = TRUE)
  log <- file.path(run$dir, "calls.jsonl")
  if (file.exists(log)) {
    for (line in readLines(log, encoding = "UTF-8", warn = FALSE)) {
      rec <- tryCatch(jsonlite::fromJSON(line, simplifyVector = FALSE), error = function(e) NULL)
      if (!is.null(rec) && identical(rec$status, "ok")) assign(rec$cache_key, rec, envir = run$cache)
    }
  }
  class(run) <- "zeus_run"
  run
}

#' @export
print.zeus_run <- function(x, ...) cat("<zeus run>", x$dir, "| study:", x$study$study_id, "\n")

#' Create a new run folder from a topic name (see TOPICS), a study file or a list.
#' literature: a literature summary file for the idea-generation prompt. Default: the
#' literature_review.md next to the study file, if there is one. It is copied into the run folder.
start_run <- function(study, root = "runs", run_id = NULL, models = NULL, prompts_dir = NULL,
                      max_calls = NULL, workers = 8, env_file = ".env", literature = NULL) {
  load_dotenv(env_file)
  lit <- literature %||% find_literature(study)
  s <- load_study(resolve_study(study))
  run_id <- run_id %||% paste0(s$study_id, "_", format(Sys.time(), "%Y%m%d-%H%M%S"))
  d <- file.path(root, run_id)
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  with_utf8_ctype(yaml::write_yaml(s, file.path(d, "study.yaml")))
  if (!is.null(lit)) file.copy(lit, file.path(d, LITERATURE_FILE), overwrite = TRUE)
  m <- if (is.list(models)) models else load_models(models)
  new_run(d, s, m, prompts_dir, max_calls, workers)
}

#' Continue an existing run (also one started from Python). Logged calls are reused for free.
open_run <- function(dir, models = NULL, prompts_dir = NULL, max_calls = NULL, workers = 8,
                     env_file = ".env") {
  load_dotenv(env_file)
  s <- load_study(file.path(dir, "study.yaml"))
  m <- if (is.list(models)) models else load_models(models)
  new_run(dir, s, m, prompts_dir, max_calls, workers)
}

run_path <- function(run, name) file.path(run$dir, name)

#' A table of the run as a data.frame; empty if that step has not run yet.
read_table <- function(run, name) {
  p <- run_path(run, name)
  if (!file.exists(p) || file.size(p) == 0) return(data.frame())
  head <- names(utils::read.csv(p, nrows = 1, check.names = FALSE, encoding = "UTF-8"))
  cc <- stats::setNames(rep(NA_character_, length(head)), head)
  cc[intersect(head, c("call_id", "persona_id", "arm_id", "idea_id", "text", "raw"))] <- "character"
  utils::read.csv(p, stringsAsFactors = FALSE, na.strings = "", encoding = "UTF-8",
                  colClasses = cc, check.names = FALSE)
}

write_table <- function(run, name, df) {
  with_utf8_ctype(utils::write.csv(df, run_path(run, name), row.names = FALSE, na = "", fileEncoding = "UTF-8"))
  invisible(df)
}

bind_rows_fill <- function(a, b) {
  if (!nrow(a)) return(b)
  if (!nrow(b)) return(a)
  for (c in setdiff(names(b), names(a))) a[[c]] <- NA
  for (c in setdiff(names(a), names(b))) b[[c]] <- NA
  rbind(a, b[names(a)])
}

add_rows <- function(run, name, new, key) {
  both <- bind_rows_fill(read_table(run, name), new)
  k <- do.call(paste, c(both[key], sep = "\r"))
  both <- both[!duplicated(k, fromLast = TRUE), , drop = FALSE]
  # keep first-appearance order of keys, latest values
  write_table(run, name, both)
}
