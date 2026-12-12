# Reading the study file, the model list, .env files and prompt files.

pkg_file <- function(...) system.file(..., package = "zeus", mustWork = TRUE)

as_bool <- function(x) {
  if (is.logical(x)) return(!is.na(x) & x)
  tolower(trimws(as.character(x))) %in% c("yes", "true", "1", "y")
}

`%||%` <- function(a, b) if (is.null(a) || length(a) == 0) b else a

#' Read and check a study file (YAML) or list. Returns a list with defaults filled in.
load_study <- function(study) {
  s <- if (is.list(study)) study else yaml::read_yaml(study)
  need <- c("study_id", "dv_name", "survey_question", "response_options", "concept_definition", "goal")
  missing <- need[vapply(need, function(k) is.null(s[[k]]) || identical(s[[k]], ""), logical(1))]
  if (length(missing)) stop("study file is missing: ", paste(missing, collapse = ", "))
  s$goal <- tolower(s$goal)
  if (!s$goal %in% c("increase", "decrease")) stop("goal must be 'increase' or 'decrease'")
  s$response_options <- as.character(unlist(s$response_options))
  if (length(s$response_options) < 2) stop("response_options needs at least two options")
  s$reverse_coded <- as_bool(s$reverse_coded %||% FALSE)
  tw <- unlist(s$treatment_words %||% c(80, 120))
  s$treatment_words <- as.integer(tw[1:2])
  p <- s$persona %||% list()
  s$persona <- utils::modifyList(list(id_column = "id", weight_column = "weight", format = "list",
                                      columns = NULL, questions = list()), p)
  s
}

goal_sign <- function(study) {
  higher_is_more <- !study$reverse_coded
  if (higher_is_more == (study$goal == "increase")) 1 else -1
}

load_models <- function(path = NULL) {
  for (p in c(path, "models.yaml", pkg_file("models.yaml"))) {
    if (!is.null(p) && file.exists(p)) return(yaml::read_yaml(p))
  }
  stop("no models.yaml found")
}

load_dotenv <- function(path = ".env") {
  if (!file.exists(path)) return(invisible())
  for (line in readLines(path, warn = FALSE)) {
    line <- trimws(line)
    if (line == "" || startsWith(line, "#") || !grepl("=", line, fixed = TRUE)) next
    k <- trimws(sub("=.*$", "", line))
    v <- gsub("^['\"]|['\"]$", "", trimws(sub("^[^=]*=", "", line)))
    if (nzchar(v) && !nzchar(Sys.getenv(k))) do.call(Sys.setenv, stats::setNames(list(v), k))
  }
  invisible()
}

read_prompt <- function(name, prompts_dir = NULL) {
  d <- prompts_dir %||% pkg_file("prompts")
  txt <- paste(readLines(file.path(d, paste0(name, ".txt")), encoding = "UTF-8", warn = FALSE), collapse = "\n")
  parts <- regmatches(txt, regexec("^=== SYSTEM ===\n(.*?)\n=== USER ===\n(.*)$", txt))[[1]]
  if (length(parts) != 3) stop(name, ".txt must have a '=== SYSTEM ===' and a '=== USER ===' part")
  strip <- function(x) sub("\n+$", "", sub("^\n+", "", x))
  list(system = strip(parts[2]), user = strip(parts[3]))
}

fill <- function(template, values) {
  keys <- unique(regmatches(template, gregexpr("\\{\\{(\\w+)\\}\\}", template))[[1]])
  for (k in keys) {
    name <- gsub("[{}]", "", k)
    if (is.null(values[[name]])) stop("prompt needs ", k, " but it was not given")
    template <- gsub(k, as.character(values[[name]]), template, fixed = TRUE)
  }
  template
}

study_block <- function(s) {
  opts <- paste(sprintf("%d = %s", seq_along(s$response_options), s$response_options), collapse = "; ")
  paste0("You are studying ", s$dv_name, ".\n",
         "Definition: ", s$concept_definition, "\n",
         "Outcome question: ", s$survey_question, "\n",
         "Response options: ", opts)
}
