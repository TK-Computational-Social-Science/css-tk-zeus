# Model calls: one function for every OpenAI-compatible API, logged and cached in calls.jsonl.
# The same request (model, messages, temperature, replicate) is answered from the log instead of
# being paid for again, also across R and Python (both compute the same cache key).

model_config <- function(run, model) {
  m <- run$models$models[[model]]
  if (is.null(m)) stop("unknown model '", model, "': add it to models.yaml")
  p <- run$models$providers[[m$provider]]
  if (is.null(p)) stop("model '", model, "' uses unknown provider '", m$provider, "'")
  list(m = m, p = p)
}

num_or_default <- function(x, fmt) if (is.null(x) || is.na(x)) "default" else sprintf(fmt, x)

#' The cache key of a request (identical to the Python package's).
cache_key <- function(provider, model_id, temperature, max_tokens, replicate, messages) {
  s <- paste(c(provider, model_id,
               num_or_default(if (is.null(temperature)) NULL else as.numeric(temperature), "%.4f"),
               num_or_default(if (is.null(max_tokens)) NULL else as.integer(max_tokens), "%d"),
               as.character(as.integer(replicate))), collapse = "\n")
  s <- paste0(s, paste0(vapply(messages, function(m) paste0("\n<", m$role, ">\n", m$content), ""),
                        collapse = ""))
  digest::digest(enc2utf8(s), algo = "sha256", serialize = FALSE)
}

#' One model call. Returns the logged record (a list); check rec$status == "ok".
chat <- function(run, model, messages, stage, replicate = 0, temperature = NULL, max_tokens = NULL,
                 hint = list()) {
  chat_many(run, list(list(model = model, messages = messages, stage = stage, replicate = replicate,
                           temperature = temperature, max_tokens = max_tokens, hint = hint)))[[1]]
}

prepare_job <- function(run, j) {
  cfg <- model_config(run, j$model)
  t <- j$temperature %||% cfg$m$temperature
  mt <- j$max_tokens %||% cfg$m$max_tokens
  rep <- j$replicate %||% 0
  list(model = j$model, provider = cfg$m$provider, model_id = as.character(cfg$m$model), m = cfg$m,
       p = cfg$p, messages = j$messages, stage = j$stage, replicate = as.integer(rep),
       temperature = t, max_tokens = mt, hint = j$hint %||% list(),
       cache_key = cache_key(cfg$m$provider, as.character(cfg$m$model), t, mt, rep, j$messages))
}

chat_many <- function(run, jobs, workers = NULL) {
  prepared <- lapply(jobs, function(j) prepare_job(run, j))
  keys <- vapply(prepared, `[[`, "", "cache_key")
  todo <- which(!vapply(keys, exists, logical(1), envir = run$cache, inherits = FALSE))
  todo <- todo[!duplicated(keys[todo])]
  if (!is.null(run$max_calls) && run$new_calls + length(todo) > run$max_calls)
    stop(sprintf("this step needs %d new calls; budget left %d (max_calls=%d)", length(todo),
                 run$max_calls - run$new_calls, run$max_calls))
  failed <- new.env()
  workers <- workers %||% run$workers
  use_fork <- workers > 1 && .Platform$OS.type == "unix" && length(todo) > 1
  chunk <- if (use_fork) workers * 4 else 1
  for (start in seq_len(ceiling(length(todo) / chunk)) * chunk - chunk + 1) {
    idx <- todo[start:min(start + chunk - 1, length(todo))]
    recs <- if (use_fork) parallel::mclapply(prepared[idx], execute_job, mc.cores = workers)
            else lapply(prepared[idx], execute_job)
    for (rec in recs) {
      if (inherits(rec, "try-error")) next
      log_call(run, rec)
      if (identical(rec$status, "ok")) assign(rec$cache_key, rec, envir = run$cache)
      else assign(rec$cache_key, rec, envir = failed)
    }
  }
  lapply(keys, function(k) {
    if (exists(k, envir = run$cache, inherits = FALSE)) get(k, envir = run$cache)
    else if (exists(k, envir = failed, inherits = FALSE)) get(k, envir = failed)
    else list(status = "error", output = NULL, call_id = substr(k, 1, 16), error = "not run")
  })
}

log_call <- function(run, rec) {
  run$new_calls <- run$new_calls + 1
  line <- jsonlite::toJSON(rec, auto_unbox = TRUE, null = "null", na = "null", digits = NA)
  con <- file(run_path(run, "calls.jsonl"), open = "a", encoding = "UTF-8")
  on.exit(close(con))
  writeLines(line, con, useBytes = FALSE)
}

execute_job <- function(p) {
  t0 <- Sys.time()
  res <- tryCatch({
    if (isTRUE(p$p$mock)) list(output = mock_answer(p$stage, p$cache_key, p$hint), usage = list())
    else http_call(p)
  }, error = function(e) list(error = substr(conditionMessage(e), 1, 500)))
  ok <- is.null(res$error) && !is.null(res$output)
  list(call_id = substr(p$cache_key, 1, 16), cache_key = p$cache_key,
       time = format(Sys.time(), "%Y-%m-%dT%H:%M:%S%z", tz = "UTC"),
       stage = p$stage, model = p$model, provider = p$provider, model_id = p$model_id,
       temperature = p$temperature, max_tokens = p$max_tokens, replicate = p$replicate,
       messages = p$messages, output = res$output, status = if (ok) "ok" else "error",
       error = res$error, latency_s = round(as.numeric(difftime(Sys.time(), t0, units = "secs")), 3),
       prompt_tokens = res$usage$prompt_tokens, completion_tokens = res$usage$completion_tokens)
}

http_call <- function(p) {
  pc <- p$p
  base <- pc$base_url %||% Sys.getenv(pc$base_url_env %||% "")
  if (!nzchar(base)) stop("no base URL for provider '", p$provider, "' (set ", pc$base_url_env, ")")
  headers <- c("Content-Type" = "application/json", unlist(pc$headers))
  if (!is.null(pc$api_key_env)) {
    key <- Sys.getenv(pc$api_key_env)
    if (!nzchar(key)) stop(pc$api_key_env, " is not set (put it in .env)")
    headers[[pc$auth_header %||% "Authorization"]] <- paste0(pc$auth_prefix %||% "Bearer ", key)
  }
  body <- list(model = p$model_id, messages = p$messages)
  if (!is.null(p$temperature)) body$temperature <- p$temperature
  if (!is.null(p$max_tokens)) body$max_tokens <- p$max_tokens
  body <- utils::modifyList(body, p$m$extra_body %||% list())
  json <- jsonlite::toJSON(body, auto_unbox = TRUE, null = "null", digits = NA)
  url <- paste0(sub("/+$", "", base), "/chat/completions")
  for (attempt in 0:4) {
    r <- tryCatch(httr::POST(url, body = json, encode = "raw", httr::add_headers(.headers = headers),
                             httr::timeout(180)), error = function(e) e)
    if (inherits(r, "error")) {
      if (attempt == 4) stop(conditionMessage(r))
      Sys.sleep(2^attempt); next
    }
    code <- httr::status_code(r)
    if (code %in% c(429, 500, 502, 503, 504) && attempt < 4) {
      wait <- suppressWarnings(as.numeric(httr::headers(r)[["retry-after"]]))
      Sys.sleep(if (length(wait) && !is.na(wait)) wait else 2^(attempt + 1)); next
    }
    txt <- httr::content(r, as = "text", encoding = "UTF-8")
    if (code >= 400) stop("HTTP ", code, ": ", substr(txt, 1, 300))
    data <- jsonlite::fromJSON(txt, simplifyVector = FALSE)
    content <- data$choices[[1]]$message$content
    if (is.null(content)) stop("empty answer")
    return(list(output = content, usage = data$usage %||% list()))
  }
}

# --- offline mock: fake but well-formed answers, for trying the pipeline without keys ----------

MOCK_WORDS <- strsplit(paste(
  "people often notice how small daily choices shape the way communities learn work",
  "and spend time together many families describe routines that help children focus",
  "while teachers report calmer mornings and clearer conversations in shared spaces"), " ")[[1]]

with_seed <- function(seed, expr) {
  old <- if (exists(".Random.seed", envir = globalenv())) get(".Random.seed", envir = globalenv()) else NULL
  on.exit(if (is.null(old)) rm(".Random.seed", envir = globalenv()) else assign(".Random.seed", old, envir = globalenv()))
  set.seed(seed)
  expr
}

mock_answer <- function(stage, key, hint) {
  with_seed(strtoi(substr(key, 1, 7), 16L), {
    w <- unlist(hint$words %||% c(80, 120))
    txt <- function(lo, hi) {
      s <- paste(sample(MOCK_WORDS, sample(lo:hi, 1), replace = TRUE), collapse = " ")
      paste0(toupper(substr(s, 1, 1)), substr(s, 2, nchar(s)), ".")
    }
    idea <- function(i) list(title = sprintf("Mock idea %s-%d", substr(key, 1, 4), i),
                             mechanism = txt(8, 15), description = txt(30, 50),
                             predicted_direction = "increase")
    j <- function(x) as.character(jsonlite::toJSON(x, auto_unbox = TRUE))
    switch(stage,
      ideas = j(list(ideas = lapply(seq_len(hint$n %||% 10), idea))),
      idea_iteration = j(idea(1)),
      idea_review = , treatment_review = {
        overall <- sample(2:9, 1)
        fields <- if (stage == "idea_review") c("originality", "quality", "promise", "soundness", "contribution")
                  else c("alignment", "external_validity", "internal_validity", "originality", "contribution", "soundness")
        r <- list(summary = txt(10, 20), strengths = txt(5, 10), weaknesses = txt(5, 10),
                  overall = overall, confidence = sample(2:5, 1), ethics_concern = stats::runif(1) < 0.03,
                  ethics_notes = "", decision = if (overall >= 5) "accept" else "reject")
        for (f in fields) r[[f]] <- sample(1:4, 1)
        paste0("Here is my review:\n```json\n", j(r), "\n```")
      },
      treatments = j(list(treatments = lapply(seq_len(hint$n %||% 3), function(i) list(text = txt(w[1], w[2]))))),
      placebo = j(list(text = txt(w[1], w[2]))),
      respondent = as.character(sample(seq_len(hint$n_options %||% 4), 1)),
      "mock")
  })
}
