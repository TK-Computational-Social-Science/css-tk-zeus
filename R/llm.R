# llm.R -- generate structured (JSON) content with a language model.
#
# Provider, first match wins (credentials are never printed):
#   1. an OpenAI-compatible endpoint in .env in the project folder:
#        link=<base URL, e.g. https://host/v1>
#        key=<API key>
#        model=<model name>        (optional; default below)
#   2. Anthropic's Claude: .anthropic_key file, ANTHROPIC_API_KEY, or `ant auth login`
#
# Generated content is cached in readable JSON files next to each step's output.
# It is reused as long as the inputs it was made from are unchanged, so you can
# also edit those files by hand and your edits are kept.

suppressPackageStartupMessages({ library(httr); library(jsonlite) })
`%||%` <- function(a, b) if (is.null(a)) b else a

DEFAULT_OPENAI_MODEL <- "glm-5.3"
CLAUDE_MODEL <- "claude-opus-5-5"

.read_env <- function(path = ".env") {
  if (!file.exists(path)) return(list())
  l <- readLines(path, warn = FALSE)
  l <- l[grepl("=", l) & !grepl("^\\s*#", l)]
  as.list(setNames(trimws(gsub("[\"']", "", sub("^[^=]*=", "", l))), trimws(sub("=.*", "", l))))
}
.ENV <- .read_env()
# Another OpenAI-compatible endpoint for one run, without editing .env:
#   LLM_LINK=http://host:port/v1 LLM_KEY_FILE=.other_key LLM_MODEL=model-name Rscript run_workflow.R ...
if (nzchar(Sys.getenv("LLM_LINK"))) {
  kf <- Sys.getenv("LLM_KEY_FILE")
  kl <- if (nzchar(kf) && file.exists(kf)) trimws(readLines(kf, warn = FALSE)) else character()
  .ENV$link <- Sys.getenv("LLM_LINK")
  .ENV$key  <- c(kl[nzchar(kl) & !startsWith(kl, "#")], "")[1]
  .ENV$model <- if (nzchar(Sys.getenv("LLM_MODEL"))) Sys.getenv("LLM_MODEL") else .ENV$model
}
USE_OPENAI <- nzchar(.ENV$link %||% "") && nzchar(.ENV$key %||% "")
if (USE_OPENAI && startsWith(.ENV$key, "EXAMPLE-"))
  stop(".env still holds the example key: replace key= with your own API key.", call. = FALSE)
LLM_MODEL  <- if (USE_OPENAI) (.ENV$model %||% DEFAULT_OPENAI_MODEL) else CLAUDE_MODEL

# ---- Endpoints: the primary one (.env, or LLM_LINK for one run) and, optionally,
# fallbacks listed in llm_endpoints.json (see llm_endpoints.example.json; key files are
# named there, never keys). A request that fails on one endpoint moves to the next, so
# a run finishes on whichever endpoint works. LLM_FALLBACKS=0 turns fallbacks off.
.read_keyfile <- function(f) {
  if (is.null(f) || !nzchar(f) || !file.exists(f)) return("")
  l <- trimws(readLines(f, warn = FALSE)); c(l[nzchar(l) & !startsWith(l, "#")], "")[1]
}
LLM_ENDPOINTS <- list()
LLM_EMBED <- NULL                     # embedding endpoint (for clustering), if configured
if (USE_OPENAI) LLM_ENDPOINTS[[1]] <- list(link = .ENV$link, key = .ENV$key, model = LLM_MODEL,
                                           json_mode = Sys.getenv("LLM_JSON_MODE", .ENV$json_mode %||% "schema"))
if (file.exists("llm_endpoints.json")) {
  .cfg <- tryCatch(fromJSON("llm_endpoints.json", simplifyVector = FALSE), error = function(e) {
    message("Note: llm_endpoints.json could not be read: ", conditionMessage(e)); list() })
  if (USE_OPENAI && Sys.getenv("LLM_FALLBACKS", "1") != "0")
    for (e in .cfg$fallbacks %||% list()) {
      k <- .read_keyfile(e$key_file)
      dup <- any(vapply(LLM_ENDPOINTS, function(x) identical(x$link, e$link) && identical(x$model, e$model), TRUE))
      if (nzchar(k) && !startsWith(k, "EXAMPLE-") && !dup && !is.null(e$link) && !is.null(e$model))
        LLM_ENDPOINTS[[length(LLM_ENDPOINTS) + 1]] <- list(link = e$link, key = k, model = e$model,
                                                           json_mode = e$json_mode %||% "schema")
    }
  # "order": model names, first to last, to use another order than .env first. Models not
  # named come after; ignored when LLM_LINK picks an endpoint for one run.
  if (length(.cfg$order) && length(LLM_ENDPOINTS) > 1 && !nzchar(Sys.getenv("LLM_LINK"))) {
    pos <- match(vapply(LLM_ENDPOINTS, function(x) x$model, ""), unlist(.cfg$order))
    LLM_ENDPOINTS <- LLM_ENDPOINTS[order(pos, na.last = TRUE)]
    LLM_MODEL <- LLM_ENDPOINTS[[1]]$model
  }
  if (!is.null(.cfg$embeddings)) {
    k <- .read_keyfile(.cfg$embeddings$key_file)
    if (nzchar(k)) LLM_EMBED <- list(link = .cfg$embeddings$link, key = k, model = .cfg$embeddings$model)
  }
}

# ---- OpenAI-compatible chat completions with a JSON schema
if (!exists(".rate_gate")) {
  # At most one call every `interval` seconds to service `name` (default 0.5 s, i.e. at most
  # 2 calls per second), counted across all parallel processes of a run: they share a time
  # stamp file, and a lock directory (created atomically) lets one process at a time through.
  .rate_gate <- function(name, interval = 0.5) {
    lock  <- file.path(tempdir(), paste0("rate_", name, ".lock"))
    stamp <- file.path(tempdir(), paste0("rate_", name, ".last"))
    repeat { if (dir.create(lock, showWarnings = FALSE)) break; Sys.sleep(0.05) }
    on.exit(unlink(lock, recursive = TRUE))
    last <- suppressWarnings(as.numeric(tryCatch(readLines(stamp, warn = FALSE)[1], error = function(e) NA)))
    if (!is.na(last)) { w <- interval - (as.numeric(Sys.time()) - last); if (w > 0) Sys.sleep(w) }
    writeLines(format(as.numeric(Sys.time()), digits = 15), stamp)
  }
}

# One chat-completions request. With stream = TRUE, reads the server-sent events as they
# arrive and joins the answer's text; returns status, content, finish_reason and, for an
# error, the response text.
.post_chat <- function(url, json, stream, key = .ENV$key) {
  .rate_gate(paste0("llm_", gsub("[^A-Za-z0-9]", "", sub("^https?://([^/]+).*", "\\1", url))))   # at most 2 per second per server
  h <- curl::new_handle(url = url)
  curl::handle_setopt(h, post = TRUE, postfields = as.character(json), connecttimeout = 30,
                      timeout = as.numeric(Sys.getenv("LLM_TIMEOUT", "900")),
                      low_speed_limit = 1, low_speed_time = as.numeric(Sys.getenv("LLM_STALL", "180")))
  curl::handle_setheaders(h, Authorization = paste("Bearer", key), `Content-Type` = "application/json")
  if (!stream) {
    res <- curl::curl_fetch_memory(url, handle = h)
    txt <- rawToChar(res$content); Encoding(txt) <- "UTF-8"
    if (res$status_code != 200) return(list(status = res$status_code, error_text = txt))
    ch <- fromJSON(txt, simplifyVector = FALSE)$choices[[1]]
    return(list(status = 200, content = ch$message$content %||% "", finish_reason = ch$finish_reason))
  }
  all <- raw(0); pending <- raw(0); parts <- character(); finish <- NULL
  handle_line <- function(l) {
    l <- trimws(l)
    if (!startsWith(l, "data:")) return()
    d <- trimws(substring(l, 6))
    if (d == "[DONE]" || !nzchar(d)) return()
    j <- tryCatch(fromJSON(d, simplifyVector = FALSE), error = function(e) NULL)
    if (is.null(j) || !length(j$choices)) return()
    ch <- j$choices[[1]]
    if (!is.null(ch$delta$content)) parts <<- c(parts, ch$delta$content)
    if (!is.null(ch$finish_reason)) finish <<- ch$finish_reason
  }
  # curl's multi interface: data arrives in a callback as it streams in (unlike a curl
  # connection, it does not fail when a busy server is slow to send its first bytes).
  res <- NULL; failed <- NULL; pool <- curl::new_pool()
  curl::multi_add(h, pool = pool,
    data = function(x, ...) {
      all <<- c(all, x); pending <<- c(pending, x)
      nl <- which(pending == as.raw(10))
      if (length(nl)) {
        chunk <- rawToChar(pending[seq_len(max(nl))]); Encoding(chunk) <- "UTF-8"
        pending <<- pending[-seq_len(max(nl))]
        for (l in strsplit(chunk, "\n", fixed = TRUE)[[1]]) handle_line(l)
      }
    },
    done = function(r) res <<- r, fail = function(msg) failed <<- msg)
  curl::multi_run(pool = pool)
  if (!is.null(failed)) stop(failed, call. = FALSE)
  ra <- sub("(?is).*\\nretry-after:\\s*([0-9]+).*", "\\1", rawToChar(res$headers), perl = TRUE)
  ra <- suppressWarnings(as.numeric(ra))
  if (length(pending)) { t <- rawToChar(pending); Encoding(t) <- "UTF-8"; handle_line(t) }
  txt <- rawToChar(all); Encoding(txt) <- "UTF-8"
  if (res$status_code != 200) return(list(status = res$status_code, error_text = txt, retry_after = ra))
  # A server that ignored stream = TRUE answers with one ordinary JSON response.
  if (!length(parts) && startsWith(trimws(txt), "{")) {
    ch <- fromJSON(txt, simplifyVector = FALSE)$choices[[1]]
    return(list(status = 200, content = ch$message$content %||% "", finish_reason = ch$finish_reason))
  }
  list(status = 200, content = paste(parts, collapse = ""), finish_reason = finish)
}

.openai_json_ep <- function(ep, prompt, schema, system = NULL, tries = 3, effort = NULL) {
  base <- sub("/+$", "", sub("/chat/completions/?$", "", ep$link))
  msgs <- c(if (!is.null(system)) list(list(role = "system", content = system)),
            list(list(role = "user", content = prompt)))
  # LLM_JSON_MODE=prompt: for models whose server-side schema enforcement is broken
  # (e.g. Gemma on vLLM returns empty arrays): describe the schema in the prompt instead
  # and take the JSON object out of the answer.
  prompt_mode <- identical(ep$json_mode, "prompt")
  if (prompt_mode) msgs[[length(msgs)]]$content <- paste0(prompt,
    "\n\nAnswer with only a JSON object that matches this JSON schema, with every required field, no other text:\n",
    toJSON(schema, auto_unbox = TRUE))
  body <- list(model = ep$model, messages = msgs, temperature = 0)
  if (!prompt_mode) body$response_format <- list(type = "json_schema",
                                                 json_schema = list(name = "output", strict = TRUE, schema = schema))
  # How long the model thinks. Without this, reasoning models think at full length about
  # simple sorting too (2026-12-17: over 9 minutes instead of 39 s for 60 predictors).
  # A server that refuses the setting is asked again without it.
  # So every request uses LLM_EFFORT (default low; medium or high think longer). The `effort`
  # each caller asks for applies only with LLM_EFFORT=auto, except "always_high" (the codebook).
  lv <- Sys.getenv("LLM_EFFORT", "low")
  always <- startsWith(effort %||% "", "always_")
  body$reasoning_effort <- if (always) sub("^always_", "", effort) else if (lv == "auto") effort else lv
  # Considerate use of shared model servers, and as few timeouts as possible:
  # - Streaming (default; LLM_STREAM=0 turns it off): the answer, including the model's
  #   reasoning, arrives as it is generated, so the connection never sits silent (proxies
  #   cut silent connections), and when a run is stopped the connection closes and the
  #   server stops generating (it would otherwise finish every abandoned request).
  # - A request is given up only when it STALLS: no data for LLM_STALL seconds (default
  #   180, enough for a request to wait in a busy server's queue). A working request may
  #   take up to LLM_TIMEOUT seconds in total (default 900); one that needs longer is not
  #   repeated on the same model but goes to the next one.
  # - When the server is overloaded (HTTP 429/5xx, or a stall), every request of this run
  #   pauses (a shared cool-down, see .llm_cooldown()) for the server's Retry-After, or
  #   10 s, then 20 s, before trying again. At most 2 retries per request.
  # - An answer that is not valid JSON is the model's fault, not the server's: it is
  #   asked again at once, once.
  stream <- Sys.getenv("LLM_STREAM", "1") != "0"
  if (stream) body$stream <- TRUE
  json_retry_used <- FALSE
  attempt <- 0
  while (attempt < tries) {
    attempt <- attempt + 1
    .llm_cooldown(server = base)                      # wait if another request saw this server overloaded
    r <- tryCatch(.post_chat(paste0(base, "/chat/completions"), toJSON(body, auto_unbox = TRUE, null = "null"), stream, ep$key),
                  error = function(e) list(status = NA, error_text = conditionMessage(e)))
    if (is.na(r$status) && grepl("Operation timed out after", r$error_text, fixed = TRUE))
      stop("too slow: no complete answer within the time limit", call. = FALSE)
    # A used-up plan or balance is not a busy server: waiting seconds does not help. The endpoint is
    # set aside for QUOTA_PAUSE_MIN minutes (see .llm_quota()) and the request goes to the next one.
    if (length(LLM_ENDPOINTS) > 1 && !is.na(r$status) && r$status %in% c(402, 403, 429) &&
        grepl("usage limit|quota|credit|balance|billing|insufficient", r$error_text %||% "", ignore.case = TRUE)) {
      .llm_quota(ep, set = TRUE)
      stop("usage limit of the plan reached", call. = FALSE)
    }
    overloaded <- is.na(r$status) || r$status %in% c(429, 500, 502, 503, 504)
    if (overloaded) {
      if (attempt == tries) break
      wait <- suppressWarnings(as.numeric(r$retry_after %||% NA))
      if (is.na(wait)) wait <- c(10, 20)[attempt]
      message(sprintf("  (server busy or request stalled: %s; all requests pause %.0f s, then retry)",
                      substr(if (is.na(r$status)) r$error_text else paste("HTTP", r$status), 1, 60), wait))
      .llm_cooldown(wait, server = base)
      next
    }
    if (r$status %in% c(400, 422) && !is.null(body$reasoning_effort) && grepl("reasoning|effort|thinking", r$error_text, ignore.case = TRUE)) {
      message(sprintf("  (%s does not accept the effort setting; asking without it)", ep$model))
      body$reasoning_effort <- NULL; attempt <- attempt - 1
      next
    }
    if (r$status != 200) stop(sprintf("LLM endpoint HTTP %d: %s", r$status, substr(r$error_text, 1, 300)), call. = FALSE)
    if (identical(r$finish_reason, "length")) stop("The model's answer was cut off (length limit).", call. = FALSE)
    txt <- r$content
    if (prompt_mode) txt <- sub("^[^{]*", "", sub("[^}]*$", "", txt))      # drop ```json fences and chatter
    out <- tryCatch(fromJSON(txt, simplifyVector = TRUE), error = function(e) NULL)
    if (!is.null(out)) out <- fix_field_names(out, schema)
    lacks <- if (!is.null(out)) setdiff(unlist(schema$required), names(out))
    if (!is.null(out) && !length(lacks)) return(out)
    why <- if (is.null(out)) "was not valid JSON" else paste("lacked", paste(lacks, collapse = ", "))
    if (json_retry_used) stop("The model's answer ", why, " (asked twice).", call. = FALSE)
    json_retry_used <- TRUE; attempt <- attempt - 1
    message("  (answer ", why, "; asking again)")
  }
  stop(sprintf("%s did not answer after %d attempts (busy or unreachable).", ep$model, tries), call. = FALSE)
}

# All configured endpoints in turn, the ones that passed the health check first. With
# fallbacks, each endpoint gets 2 attempts before the next one is tried.
.openai_json <- function(prompt, schema, system = NULL, effort = NULL) {
  eps <- .llm_order()
  for (i in seq_along(eps)) {
    if (i < length(eps) && .llm_quota(eps[[i]])) next          # plan used up a moment ago: straight to the next endpoint
    out <- tryCatch(.openai_json_ep(eps[[i]], prompt, schema, system, tries = if (length(eps) > 1) 2 else 3, effort = effort),
                    error = function(e) {
                      if (i < length(eps)) message(sprintf("  (%s failed: %s; trying %s)", eps[[i]]$model,
                                                           substr(conditionMessage(e), 1, 70), eps[[i + 1]]$model))
                      structure(list(), error = conditionMessage(e))
                    })
    if (is.null(attr(out, "error"))) { .llm_log_model(eps[[i]]$model); attr(out, "model") <- eps[[i]]$model; return(out) }
    last_error <- attr(out, "error")
  }
  stop("No model endpoint gave a usable answer: ", last_error, call. = FALSE)
}

# An endpoint that says its plan or balance is used up is set aside for QUOTA_PAUSE_MIN minutes, then
# tried again (plans refill). Shared by parallel requests through a file, like the cool-down.
QUOTA_PAUSE_MIN <- 10
.llm_quota <- function(ep, set = FALSE) {
  f <- file.path(tempdir(), paste0("llm_quota_", gsub("[^A-Za-z0-9]", "", paste(ep$link, ep$model))))
  if (set) {
    if (!file.exists(f) || as.numeric(readLines(f, warn = FALSE)[1]) < as.numeric(Sys.time()))
      message(sprintf("  (%s: the usage limit of its plan is reached; not asking it for %d minutes)", ep$model, QUOTA_PAUSE_MIN))
    writeLines(as.character(as.numeric(Sys.time()) + QUOTA_PAUSE_MIN * 60), f)
    return(invisible(TRUE))
  }
  until <- suppressWarnings(as.numeric(tryCatch(readLines(f, warn = FALSE)[1], error = function(e) NA)))
  !is.na(until) && until > as.numeric(Sys.time())
}

# Health check: one tiny request to each endpoint (at most about 30 s each). Endpoints
# that answer are used first, in their configured order; the others stay as a last resort.
LLM_HEALTH <- NULL
llm_health_check <- function() {
  if (!USE_OPENAI || identical(Sys.getenv("LLM_MOCK"), "1") || !is.null(LLM_HEALTH)) return(invisible(LLM_HEALTH))
  old <- Sys.getenv(c("LLM_STALL", "LLM_TIMEOUT"))
  Sys.setenv(LLM_STALL = "30", LLM_TIMEOUT = "60")
  ok <- vapply(LLM_ENDPOINTS, function(ep) {
    t0 <- Sys.time()
    r <- tryCatch({ .openai_json_ep(ep, "Reply with the word ok.", obj_schema(list(a = list(type = "string"))), tries = 1); TRUE },
                  error = function(e) FALSE)
    message(sprintf("  model %s: %s", ep$model, if (r) sprintf("answers (%.0f s)", as.numeric(Sys.time() - t0, units = "secs")) else "no answer; kept as a last resort"))
    r
  }, TRUE)
  Sys.setenv(LLM_STALL = old[["LLM_STALL"]], LLM_TIMEOUT = old[["LLM_TIMEOUT"]])
  if (!nzchar(old[["LLM_STALL"]])) Sys.unsetenv("LLM_STALL")
  if (!nzchar(old[["LLM_TIMEOUT"]])) Sys.unsetenv("LLM_TIMEOUT")
  LLM_HEALTH <<- ok
  invisible(ok)
}
.llm_order <- function() if (is.null(LLM_HEALTH)) LLM_ENDPOINTS else c(LLM_ENDPOINTS[LLM_HEALTH], LLM_ENDPOINTS[!LLM_HEALTH])

# Which models answered (shared by parallel processes through a file), for the reports.
.LLM_USED_FILE <- file.path(tempdir(), "llm_models_used")
.llm_log_model <- function(model) cat(model, "\n", file = .LLM_USED_FILE, append = TRUE, sep = "")
llm_models_used <- function() {
  if (!file.exists(.LLM_USED_FILE)) return(LLM_MODEL)
  t <- sort(table(readLines(.LLM_USED_FILE, warn = FALSE)), decreasing = TRUE)
  paste(sprintf("%s (%d requests)", names(t), as.integer(t)), collapse = ", ")
}

# Shared cool-down for all requests of a run to one server (parallel requests run in
# forked processes, so they share it through a file). With `seconds`, start or extend a pause; without,
# wait until any pause has passed.
.llm_cooldown <- function(seconds = NULL, server = "") {
  .LLM_COOLDOWN_FILE <- file.path(tempdir(), paste0("llm_cooldown_", gsub("[^A-Za-z0-9]", "", server)))
  if (!is.null(seconds)) {
    until <- as.numeric(Sys.time()) + seconds
    old <- suppressWarnings(as.numeric(tryCatch(readLines(.LLM_COOLDOWN_FILE, warn = FALSE)[1], error = function(e) NA)))
    if (is.na(old) || until > old) writeLines(as.character(until), .LLM_COOLDOWN_FILE)
  }
  repeat {
    until <- suppressWarnings(as.numeric(tryCatch(readLines(.LLM_COOLDOWN_FILE, warn = FALSE)[1], error = function(e) NA)))
    left <- if (is.na(until)) 0 else until - as.numeric(Sys.time())
    if (left <= 0) break
    Sys.sleep(min(left, 5))
  }
}


# ---- Anthropic Messages API (raw HTTP; R has no official Anthropic SDK)
.claude_auth <- function() {
  if (file.exists(".anthropic_key")) {
    l <- trimws(readLines(".anthropic_key", warn = FALSE))
    k <- c(l[nzchar(l) & !startsWith(l, "#")], "")[1]          # first non-comment line
    if (startsWith(k, "EXAMPLE-"))
      stop(".anthropic_key still holds the example key: replace it with your own.", call. = FALSE)
    if (nzchar(k)) return(add_headers(`x-api-key` = k))
  }
  k <- Sys.getenv("ANTHROPIC_API_KEY")
  if (nzchar(k)) return(add_headers(`x-api-key` = k))
  ant <- Sys.which("ant")
  if (nzchar(ant)) {
    tok <- suppressWarnings(tryCatch(
      system2(ant, c("auth", "print-credentials", "--access-token"), stdout = TRUE, stderr = FALSE),
      error = function(e) character()))
    tok <- trimws(paste(tok, collapse = ""))
    if (nzchar(tok) && !grepl("\\s", tok)) return(add_headers(Authorization = paste("Bearer", tok)))
  }
  stop("No language model configured. Put link= and key= (OpenAI-compatible) in .env, ",
       "or an Anthropic API key in .anthropic_key.", call. = FALSE)
}
.claude_json <- function(prompt, schema, system = NULL, effort = "high") {
  body <- list(
    model = CLAUDE_MODEL, max_tokens = 16000,
    output_config = list(effort = sub("^always_", "", effort), format = list(type = "json_schema", schema = schema)),
    fallbacks = "default",
    messages = list(list(role = "user", content = prompt)))
  if (!is.null(system)) body$system <- system
  r <- POST("https://api.anthropic.com/v1/messages", .claude_auth(),
            add_headers(`anthropic-version` = "2026-10-21",
                        `anthropic-beta` = "server-side-fallback-2026-07-01"),
            body = toJSON(body, auto_unbox = TRUE, null = "null"), content_type_json(), timeout(600))
  res <- fromJSON(content(r, "text", encoding = "UTF-8"), simplifyVector = FALSE)
  if (status_code(r) != 200)
    stop(sprintf("Claude API HTTP %d: %s", status_code(r), res$error$message %||% ""), call. = FALSE)
  if (identical(res$stop_reason, "refusal")) stop("Claude declined this request.", call. = FALSE)
  if (identical(res$stop_reason, "max_tokens")) stop("Claude's answer was cut off (max_tokens).", call. = FALSE)
  txt <- paste(unlist(lapply(res$content, function(b) if (identical(b$type, "text")) b$text)), collapse = "")
  structure(fromJSON(txt, simplifyVector = TRUE), model = CLAUDE_MODEL)
}

# One request; returns the parsed JSON object that matches `schema`, with the model that
# answered (with fallbacks, not always the first one) as attribute "model".
llm_json <- function(prompt, schema, system = NULL, effort = "high") {
  if (identical(Sys.getenv("LLM_MOCK"), "1")) return(structure(.mock_json(prompt, schema), model = "mock"))
  if (USE_OPENAI) .openai_json(prompt, schema, system, effort) else .claude_json(prompt, schema, system, effort)
}

# Return cached generated content if it was made from the same `based_on`,
# otherwise ask the model and write the cache file.
generate_cached <- function(path, based_on, prompt, schema, system = NULL, effort = "high") {
  same <- function(a, b) identical(as.character(toJSON(a, auto_unbox = TRUE)),
                                   as.character(toJSON(b, auto_unbox = TRUE)))
  if (file.exists(path)) {
    old <- read_json(path, simplifyVector = TRUE)
    if (same(old$based_on, based_on)) {
      message("  Using generated content in ", path, " (delete it to regenerate)")
      return(old$generated)
    }
    message("  Inputs changed since ", path, " was generated; regenerating")
  }
  message("  Asking the language model (", LLM_MODEL, ") to generate ", basename(path))
  gen <- llm_json(prompt, schema, system, effort = effort)
  write_json(list(note = "Generated by a language model from 'based_on'. You may edit 'generated' by hand; it is reused until 'based_on' changes.",
                  model = attr(gen, "model") %||% LLM_MODEL, generated_at = format(Sys.time(), "%Y-%m-%d %H:%M"),
                  based_on = based_on, generated = gen),
             path, pretty = TRUE, auto_unbox = TRUE)
  gen
}

# Without schema support on the server (json_mode=prompt) a model sometimes misspells a field
# ("predictordefinition" for predictor_definition). A missing field is taken from one whose name differs
# only in case, spaces or punctuation, at every level of the answer.
fix_field_names <- function(x, schema) {
  if (identical(schema$type, "array")) {
    if (is.data.frame(x)) return(fix_field_names(x, schema$items))
    if (is.list(x) && identical(schema$items$type, "object")) return(lapply(x, fix_field_names, schema$items))
    return(x)
  }
  if (!identical(schema$type, "object") || !is.list(x) || is.null(names(x))) return(x)
  plain <- function(n) gsub("[^a-z0-9]", "", tolower(n))
  want <- names(schema$properties)
  for (w in setdiff(want, names(x))) {
    i <- which(plain(names(x)) == plain(w) & !names(x) %in% want)
    if (length(i) == 1) names(x)[i] <- w
  }
  for (w in intersect(want, names(x))) if (is.list(x[[w]])) {
    v <- schema$properties[[w]]
    # In a data frame, a field holding an array of objects is a list with one data frame per row.
    new <- if (is.data.frame(x) && !is.data.frame(x[[w]]) && identical(v$type, "array")) lapply(x[[w]], fix_field_names, v) else fix_field_names(x[[w]], v)
    if (length(new)) x[[w]] <- new
  }
  x
}

# JSON schema helpers for structured output
str_array <- function(desc) list(type = "array", items = list(type = "string"), description = desc)
obj_schema <- function(props) list(type = "object", properties = props,
                                   required = as.list(names(props)), additionalProperties = FALSE)

# Several requests at once: f is applied to each item in parallel (forked processes).
# A failed item returns NULL
# with a message, so one bad request does not stop the others.
# How many at a time: LLM_PARALLEL environment variable, else `parallel=` in .env, else 3.
# Shared research servers serve many users: 3 at a time is considerate and, with the
# server's total output speed as the real limit, rarely slower in total than more.
# (On GenAI4Science on 2026-12-16, 24 and then 12 long requests at once all timed out;
# raise this only for a provider with capacity reserved for you.)
LLM_PARALLEL <- max(1L, suppressWarnings(as.integer(
  if (nzchar(Sys.getenv("LLM_PARALLEL"))) Sys.getenv("LLM_PARALLEL") else (.ENV$parallel %||% 3))), na.rm = TRUE)
llm_map <- function(items, f) {
  if (!length(items)) return(list())
  res <- parallel::mclapply(items, function(x) tryCatch(f(x), error = function(e) {
    message("  request failed: ", conditionMessage(e)); NULL }),
    mc.cores = min(LLM_PARALLEL, length(items)), mc.preschedule = FALSE)
  map(res, ~ if (inherits(.x, "try-error")) NULL else .x)
}


# ---- Mock answers for offline tests (LLM_MOCK=1): an object of the schema's shape,
# filled with placeholder values; ids named "paperId: ..." in the prompt are echoed so
# that per-study answers match the studies asked about. No request is sent.
.mock_json <- function(prompt, schema) {
  ids <- regmatches(prompt, gregexpr("(?<=paperId: )\\S+", prompt, perl = TRUE))[[1]]
  counter <- 0
  fill <- function(sc, key = "") {
    if (!is.null(sc$enum)) return(sc$enum[[1]])
    switch(sc$type %||% "string",
      object = { o <- lapply(names(sc$properties), function(n) fill(sc$properties[[n]], n)); names(o) <- names(sc$properties); o },
      array = {
        n <- if (!is.null(sc$items$properties$paperId) && length(ids)) length(ids) else 2
        lapply(seq_len(n), function(i) { counter <<- i; fill(sc$items) })
      },
      integer = 1L, number = 1, boolean = TRUE,
      if (key == "paperId" && length(ids)) ids[min(counter, length(ids))] else paste("mock", key, counter))
  }
  fromJSON(toJSON(fill(schema), auto_unbox = TRUE), simplifyVector = TRUE)
}
