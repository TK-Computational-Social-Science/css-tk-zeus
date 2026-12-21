# check_setup.R -- check that the credentials work, without printing any of them.
#
#   Rscript check_setup.R
#
# Checks:
#   1. .key  -- the Semantic Scholar API key is accepted
#   2. .env  -- the language-model endpoint answers, offers the chosen model, and
#               returns JSON-schema output (or, without .env, a Claude key in .anthropic_key)
#   3. .openalex_key -- optional: OpenAlex accepts the key (reference lists, full-text locations)
#   4. .core_key     -- optional: CORE accepts the key (full texts)

suppressPackageStartupMessages({ library(httr); library(jsonlite) })
args_all <- commandArgs(trailingOnly = FALSE)
this <- sub("^--file=", "", args_all[grepl("^--file=", args_all)])
if (length(this)) setwd(dirname(normalizePath(this)))
ok <- TRUE
`%||%` <- function(a, b) if (is.null(a)) b else a
say <- function(pass, msg) { cat(if (pass) "  OK    " else "  FAIL  ", msg, "\n", sep = ""); if (!pass) ok <<- FALSE }

cat("1. Semantic Scholar (.key)\n")
if (!file.exists(".key")) {
  say(FALSE, ".key not found: copy .key.example to .key and replace the example line with your Semantic Scholar API key")
} else {
  l <- trimws(readLines(".key", warn = FALSE))
  k <- c(l[nzchar(l) & !startsWith(l, "#")], "")[1]          # first non-comment line
  if (!nzchar(k) || startsWith(k, "EXAMPLE-")) {
    say(FALSE, ".key is empty or still holds the example key: replace it with your Semantic Scholar API key")
  } else {
    s <- 429
    for (i in 1:5) {
      r <- GET("https://api.semanticscholar.org/graph/v1/paper/DOI:10.48550/arXiv.1706.03762",
               add_headers(`x-api-key` = k), query = list(fields = "title"), timeout(30))
      s <- status_code(r)
      if (s != 429) break
      Sys.sleep(2^i)
    }
    say(s == 200, switch(as.character(s), "200" = "key accepted",
                         "403" = "key rejected (HTTP 403): invalid or revoked",
                         "429" = "still rate limited after retries; try again in a minute",
                         sprintf("unexpected HTTP %d", s)))
  }
}

cat("2. Language model\n")
llm_loaded <- if (file.exists(".env") || file.exists(".anthropic_key"))
  tryCatch({ source("R/llm.R"); TRUE }, error = function(e) { say(FALSE, conditionMessage(e)); FALSE }) else FALSE
if (file.exists(".env") && llm_loaded) {
  base <- sub("/+$", "", sub("/chat/completions/?$", "", .ENV$link))
  if (LLM_ENDPOINTS[[1]]$link != .ENV$link)
    say(TRUE, sprintf("requests go to %s first (\"order\" in llm_endpoints.json)", LLM_MODEL))
  LLM_MODEL <- .ENV$model %||% DEFAULT_OPENAI_MODEL      # below, the .env endpoint is checked
  say(TRUE, sprintf(".env found; model: %s", LLM_MODEL))
  r <- GET(paste0(base, "/models"), add_headers(Authorization = paste("Bearer", .ENV$key)), timeout(60))
  if (status_code(r) == 200) {
    m <- fromJSON(content(r, "text", encoding = "UTF-8"))
    ids <- if (!is.null(m$data$id)) m$data$id else character()
    say(length(ids) == 0 || LLM_MODEL %in% ids,
        if (length(ids) == 0) "endpoint answers (it did not list its models)"
        else if (LLM_MODEL %in% ids) sprintf("endpoint answers and offers %s", LLM_MODEL)
        else sprintf("endpoint answers but does not offer %s; it offers: %s", LLM_MODEL, paste(ids, collapse = ", ")))
  } else {
    say(FALSE, sprintf("model list failed (HTTP %d); check link= and key= in .env", status_code(r)))
  }
  res <- tryCatch(llm_json("Reply with the word ok.", obj_schema(list(answer = list(type = "string")))),
                  error = function(e) e)
  say(!inherits(res, "error"), if (inherits(res, "error")) paste("JSON-schema request failed:", conditionMessage(res))
                               else "JSON-schema output works")
  if (length(LLM_ENDPOINTS) > 1) {
    cat(sprintf("  %d endpoints, used in this order (llm_endpoints.json); one tiny request to each:\n", length(LLM_ENDPOINTS)))
    for (e in LLM_ENDPOINTS) unlink(.ep_file(e))
    alive <- llm_health_check()
    say(any(alive[-1]), sprintf("%d of %d fallback endpoints answer", sum(alive[-1]), length(alive) - 1))
  }
} else if (file.exists(".anthropic_key") && llm_loaded) {
  res <- tryCatch(llm_json("Reply with the word ok.", obj_schema(list(answer = list(type = "string")))),
                  error = function(e) e)
  say(!inherits(res, "error"), if (inherits(res, "error")) paste("Claude request failed:", conditionMessage(res))
                               else sprintf("Claude (%s) answers with JSON-schema output", CLAUDE_MODEL))
} else if (!file.exists(".env") && !file.exists(".anthropic_key")) {
  say(FALSE, "no .env (or .anthropic_key): copy .env.example to .env and fill in your key")
}

# Optional keys: a missing one is a note, not a failure.
read_opt_key <- function(path) {
  if (!file.exists(path)) return("")
  l <- trimws(readLines(path, warn = FALSE)); c(l[nzchar(l) & !startsWith(l, "#")], "")[1]
}
note <- function(msg) cat("  NOTE  ", msg, "\n", sep = "")

cat("3. OpenAlex (.openalex_key, optional)\n")
k <- read_opt_key(".openalex_key")
if (!nzchar(k) || startsWith(k, "EXAMPLE-")) {
  note("no key: OpenAlex runs on a small shared free budget. A free key: https://openalex.org/settings/api (see .openalex_key.example)")
} else {
  r <- GET("https://api.openalex.org/works", add_headers(Authorization = paste("Bearer", k)),
           query = list(search = "polarization", `per-page` = 1, select = "id"), timeout(60))
  m <- if (status_code(r) == 200) fromJSON(content(r, "text", encoding = "UTF-8"))$meta else NULL
  say(status_code(r) == 200 && is.null(m$notice),
      if (status_code(r) != 200) sprintf("request failed (HTTP %d): check the key in .openalex_key", status_code(r))
      else if (!is.null(m$notice)) "OpenAlex did not recognise the key (it answered as for anonymous use)"
      else "key accepted")
  # Tagging made-up titles (R/tags.R) costs $0.01 a call; a new topic needs about 30. One call is tried here.
  if (status_code(r) == 200) {
    t <- tryCatch(GET("https://api.openalex.org/text", add_headers(Authorization = paste("Bearer", k)),
                      query = list(title = "Why citizens come to dislike supporters of other parties: a survey experiment"), timeout(60)),
                  error = function(e) NULL)
    tag_ok <- !is.null(t) && status_code(t) == 200 && length(fromJSON(content(t, "text", encoding = "UTF-8"))$keywords)
    cat(if (tag_ok) "  OK    text tagging works (tags for the searches, since 0.4.0)\n"
        else "  NOTE  text tagging did not answer: runs go on with the name searches alone\n")
    b <- tryCatch(fromJSON(content(GET("https://api.openalex.org/rate-limit", add_headers(Authorization = paste("Bearer", k)), timeout(60)),
                                   "text", encoding = "UTF-8"))$rate_limit, error = function(e) NULL)
    if (!is.null(b$daily_remaining_usd))
      note(sprintf("today's budget: $%.2f of $%.2f left, enough for about %d tagging calls (a new topic needs about 30; repeats are free). It resets in %.0f hours.",
                   b$daily_remaining_usd, b$daily_budget_usd, floor(b$daily_remaining_usd / 0.01), b$resets_in_seconds / 3600))
  }
}

cat("4. CORE (.core_key, optional)\n")
k <- read_opt_key(".core_key")
if (!nzchar(k) || startsWith(k, "EXAMPLE-")) {
  note("no key: full texts come only from open-access PDFs and Europe PMC. A free key: https://core.ac.uk/services/api (see .core_key.example)")
} else {
  r <- GET("https://api.core.ac.uk/v3/search/works/", add_headers(Authorization = paste("Bearer", k)),
           query = list(q = "polarization", limit = 1), timeout(60))
  say(status_code(r) == 200, switch(as.character(status_code(r)), "200" = sprintf("key accepted (limit: %s requests per window)",
                                    headers(r)[["x-ratelimit-limit"]] %||% "?"),
                                    "401" = "key rejected (HTTP 401): check .core_key",
                                    sprintf("request failed (HTTP %d)", status_code(r))))
}

cat(if (ok) "\nAll set: run  Rscript run_workflow.R\n" else "\nFix the items marked FAIL, then run this check again.\n")
