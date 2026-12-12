# Zeus helpers for R teams: write contract-conformant records and call the validator.
#
# UNTESTED: no R was available when this was written. Run `zeus validate` on the output
# before trusting it, and report problems to the infra team.
#
#   source("r/zeus.R")
#   cid <- zeus_log_call(run_dir, stage = "ideas", model_alias = "claude", model_id = "...",
#                        provider = "anthropic", messages = msgs, response_text = txt,
#                        params = list(temperature = 1))
#   zeus_append(run_dir, "ideas.jsonl", list(
#     idea_id = "idea-1", study_id = "phoneless_schools", title = "...", mechanism = "...",
#     description = "...", predicted_direction = "increase",
#     produced_by = list(kind = "llm", call_ids = I(cid), model = "claude")))
#   zeus_validate(run_dir)
#
# jsonlite notes: auto_unbox = TRUE turns length-1 vectors into scalars, so wrap anything
# that must stay a JSON array in I() (call_ids, strengths, weaknesses, claim_ids).
# NULL fields become null. Never put API keys in params.

library(jsonlite)

zeus_append <- function(run_dir, file, record) {
  line <- jsonlite::toJSON(record, auto_unbox = TRUE, null = "null", na = "null", digits = NA)
  cat(line, "\n", file = file.path(run_dir, file), sep = "", append = TRUE)
  invisible(record)
}

zeus_write <- function(run_dir, file, record) {
  writeLines(jsonlite::toJSON(record, auto_unbox = TRUE, null = "null", na = "null",
                              digits = NA, pretty = TRUE),
             file.path(run_dir, file))
  invisible(record)
}

zeus_call_id <- function() {
  paste(sample(c(0:9, letters[1:6]), 16, replace = TRUE), collapse = "")
}

zeus_now <- function() format(Sys.time(), "%Y-%m-%dT%H:%M:%OS3Z", tz = "UTC")

# messages: list(list(role = "system", content = "..."), list(role = "user", content = "..."))
zeus_log_call <- function(run_dir, stage, model_alias, model_id, provider, messages,
                          response_text = NULL, params = list(), error = NULL,
                          replicate = 0L, usage = list(), latency_s = NULL,
                          prompt_id = NULL, prompt_hash = NULL) {
  ok <- is.null(error)
  cid <- zeus_call_id()
  zeus_append(run_dir, "calls.jsonl", list(
    call_id = cid, timestamp = zeus_now(), stage = stage,
    model_alias = model_alias, model_id = model_id, provider = provider,
    params = if (length(params)) params else structure(list(), names = character(0)),
    messages = messages, response_text = response_text,
    usage = if (length(usage)) usage else structure(list(), names = character(0)),
    latency_s = latency_s, status = if (ok) "ok" else "error", error = error,
    attempts = 1L, replicate = as.integer(replicate),
    prompt_id = prompt_id, prompt_hash = prompt_hash
  ))
  cid
}

zeus_validate <- function(run_dir, strict = FALSE) {
  args <- c("validate", run_dir, if (strict) "--strict")
  status <- system2("zeus", args)
  invisible(status == 0)
}

# Read a JSONL contract file into a data frame (nested fields stay as list columns).
zeus_read <- function(run_dir, file) {
  path <- file.path(run_dir, file)
  if (!file.exists(path)) return(NULL)
  if (grepl("\\.jsonl$", file)) jsonlite::stream_in(file(path), verbose = FALSE)
  else jsonlite::fromJSON(path, simplifyVector = FALSE)
}
