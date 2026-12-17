# Model calls: one function for every OpenAI-compatible API, logged and cached in calls.jsonl.
# The same request (model, messages, temperature, replicate) is answered from the log instead of
# being paid for again, also across R and Python (both compute the same cache key).

DEFAULT_TIMEOUT <- 600   # seconds; Bifrost itself cuts a request off at 600 s

# Settings of a short name from models.yaml, or of an ad-hoc name "provider:model id"
# (e.g. "bifrost:vllm/Qwen3.8-27B"), which needs no models.yaml entry.
# Always [[ ]], never $: R's $ matches partial names (base_url would find base_url_env).
resolve_model <- function(models_cfg, model) {
  providers <- models_cfg[["providers"]]
  m <- models_cfg[["models"]][[model]]
  if (is.null(m)) {
    prov <- sub(":.*$", "", model)
    if (grepl(":", model, fixed = TRUE) && !is.null(providers[[prov]])) {
      m <- utils::modifyList(list(provider = prov, model = sub("^[^:]*:", "", model)),
                             providers[[prov]][["model_defaults"]] %||% list())
    } else {
      stop("unknown model '", model, "': add it to models.yaml, or write it as ",
           "'<provider>:<model id>' (providers: ", paste(names(providers), collapse = ", "), ")")
    }
  }
  p <- providers[[m[["provider"]]]]
  if (is.null(p)) stop("model '", model, "' uses unknown provider '", m[["provider"]], "'")
  list(m = m, p = p)
}

model_config <- function(run, model) resolve_model(run$models, model)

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

chat_many <- function(run, jobs, workers = NULL, raise_if_all_failed = TRUE) {
  prepared <- lapply(jobs, function(j) prepare_job(run, j))
  keys <- vapply(prepared, `[[`, "", "cache_key")
  todo <- which(!vapply(keys, exists, logical(1), envir = run$cache, inherits = FALSE))
  todo <- todo[!duplicated(keys[todo])]
  if (!is.null(run$max_calls) && run$new_calls + length(todo) > run$max_calls)
    stop(sprintf("this step needs %d new calls; budget left %d (max_calls=%d)", length(todo),
                 run$max_calls - run$new_calls, run$max_calls))
  check_reachable(prepared[todo])
  failed <- new.env()
  workers <- workers %||% run$workers
  # per-model limit on parallel requests (max_concurrency in models.yaml)
  caps <- unlist(lapply(prepared[todo], function(p) p$m[["max_concurrency"]] %||% p$p[["max_concurrency"]]))
  if (length(caps)) workers <- max(1L, min(workers, as.integer(caps)))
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
  out <- lapply(keys, function(k) {
    if (exists(k, envir = run$cache, inherits = FALSE)) get(k, envir = run$cache)
    else if (exists(k, envir = failed, inherits = FALSE)) get(k, envir = failed)
    else list(status = "error", output = NULL, call_id = substr(k, 1, 16), error = "not run")
  })
  if (raise_if_all_failed && length(out) && all(vapply(out, function(r) !identical(r$status, "ok"), TRUE))) {
    errs <- sort(unique(vapply(out, function(r) as.character(r$error %||% "unknown"), "")))
    stop(sprintf("all %d model call(s) of this step failed. First error: %s%s", length(out), errs[1],
                 if (length(errs) > 1) sprintf(" (and %d other kind(s); see calls.jsonl)", length(errs) - 1) else ""),
         call. = FALSE)
  }
  out
}

# One quick connection test per provider before a batch: a wrong URL or a missing VPN stops the
# step at once instead of after minutes of retries. Any HTTP answer counts as reachable.
check_reachable <- function(todo) {
  seen <- character()
  for (p in todo) {
    if (isTRUE(p$p[["mock"]]) || p$provider %in% seen) next
    seen <- c(seen, p$provider)
    base <- provider_base_url(p$p, p$provider)
    r <- tryCatch(httr::GET(paste0(base, "/models"), httr::add_headers(.headers = provider_headers(p$p)),
                            httr::timeout(15)), error = function(e) e)
    if (inherits(r, "error"))
      stop(sprintf("cannot reach provider '%s' at %s (%s). On the TK network or VPN? Right URL in .env?",
                   p$provider, base, substr(conditionMessage(r), 1, 80)), call. = FALSE)
  }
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

provider_base_url <- function(pc, provider) {
  base <- pc[["base_url"]] %||% Sys.getenv(pc[["base_url_env"]] %||% "")
  if (!nzchar(base)) stop("no base URL for provider '", provider, "' (set ", pc[["base_url_env"]], " in .env)")
  sub("/+$", "", base)
}

provider_headers <- function(pc) {
  headers <- c("Content-Type" = "application/json", unlist(pc[["headers"]]))
  if (!is.null(pc[["api_key_env"]])) {
    key <- Sys.getenv(pc[["api_key_env"]])
    if (nzchar(key)) {
      headers[[pc[["auth_header"]] %||% "Authorization"]] <- paste0(pc[["auth_prefix"]] %||% "Bearer ", key)
    } else if (!isTRUE(pc[["api_key_optional"]])) {
      stop(pc[["api_key_env"]], " is not set (put it in .env)")
    }
  }
  headers
}

http_call <- function(p) {
  pc <- p$p
  base <- provider_base_url(pc, p$provider)
  headers <- provider_headers(pc)
  timeout <- as.numeric(p$m[["timeout"]] %||% pc[["timeout"]] %||% DEFAULT_TIMEOUT)
  body <- list(model = p$model_id, messages = p$messages)
  if (!is.null(p$temperature)) body$temperature <- p$temperature
  if (!is.null(p$max_tokens)) body$max_tokens <- p$max_tokens
  body <- utils::modifyList(body, p$m[["extra_body"]] %||% list())
  json <- jsonlite::toJSON(body, auto_unbox = TRUE, null = "null", digits = NA)
  url <- paste0(base, "/chat/completions")
  for (attempt in 0:4) {
    r <- tryCatch(httr::POST(url, body = json, encode = "raw", httr::add_headers(.headers = headers),
                             httr::timeout(timeout)), error = function(e) e)
    if (inherits(r, "error")) {
      msg <- conditionMessage(r)
      # a timeout is not resent: the server may still be working on it
      if (grepl("Timeout was reached|timed out", msg, ignore.case = TRUE))
        stop(sprintf("no answer within %.0f s (raise 'timeout' in models.yaml)", timeout))
      if (attempt == 4) stop(msg)
      Sys.sleep(2^attempt); next
    }
    code <- httr::status_code(r)
    if (code %in% c(429, 500, 502, 503, 504) && attempt < 4) {
      wait <- suppressWarnings(as.numeric(httr::headers(r)[["retry-after"]]))
      Sys.sleep(if (length(wait) && !is.na(wait)) wait else 2^(attempt + 1)); next
    }
    txt <- httr::content(r, as = "text", encoding = "UTF-8")
    if (code >= 400) {
      hint <- if (code == 401) sprintf(" (check %s in .env)", pc[["api_key_env"]])
              else if (code %in% c(400, 404) && grepl("model", tolower(txt))) " (wrong model name? list the served names with list_models())"
              else ""
      stop("HTTP ", code, ": ", substr(txt, 1, 300), hint)
    }
    data <- jsonlite::fromJSON(txt, simplifyVector = FALSE)
    choice <- data$choices[[1]]
    msg <- choice$message
    content <- msg$content
    if (identical(choice$finish_reason, "length"))
      stop(sprintf("answer cut off at max_tokens=%s (finish_reason=length); raise max_tokens for this model in models.yaml (reasoning models: 32768)",
                   format(p$max_tokens %||% "default")))
    if (is.null(content) || !nzchar(trimws(content)))
      stop("empty answer", if (!is.null(msg[["reasoning_content"]] %||% msg[["reasoning"]])) " (the model only reasoned: raise max_tokens)" else "")
    return(list(output = content, usage = data$usage %||% list()))
  }
}

#' The model ids a provider serves right now (GET /v1/models). Use one as "provider:<id>".
list_models <- function(provider = "bifrost", models = NULL) {
  load_dotenv()
  cfg <- if (is.list(models)) models else load_models(models)
  pc <- cfg[["providers"]][[provider]]
  if (is.null(pc)) stop("unknown provider '", provider, "'")
  if (isTRUE(pc[["mock"]])) {
    ms <- Filter(function(m) identical(m[["provider"]], provider), cfg[["models"]])
    return(sort(vapply(ms, function(m) as.character(m[["model"]]), "", USE.NAMES = FALSE)))
  }
  r <- httr::GET(paste0(provider_base_url(pc, provider), "/models"),
                 httr::add_headers(.headers = provider_headers(pc)), httr::timeout(30))
  txt <- httr::content(r, as = "text", encoding = "UTF-8")
  if (httr::status_code(r) >= 400) stop(provider, ": GET /models returned HTTP ", httr::status_code(r), ": ", substr(txt, 1, 200))
  data <- jsonlite::fromJSON(txt, simplifyVector = FALSE)$data
  sort(vapply(data, function(m) as.character(m$id), ""))
}

#' Before a long run: is each model (short name or "provider:id") served right now?
#' Prints one line per model, returns a data.frame. Sends no chat request (costs nothing).
check_models <- function(names, models = NULL) {
  load_dotenv()
  cfg <- if (inherits(models, "zeus_run")) models$models else if (is.list(models)) models else load_models(models)
  served <- list()
  rows <- lapply(names, function(n) {
    rm <- tryCatch(resolve_model(cfg, n), error = function(e) e)
    if (inherits(rm, "error")) return(data.frame(model = n, model_id = NA, ok = FALSE, note = conditionMessage(rm)))
    prov <- rm$m[["provider"]]; id <- as.character(rm$m[["model"]])
    if (is.null(served[[prov]]))
      served[[prov]] <<- tryCatch(list_models(prov, cfg), error = function(e) e)
    s <- served[[prov]]
    if (inherits(s, "error")) return(data.frame(model = n, model_id = id, ok = FALSE, note = substr(conditionMessage(s), 1, 200)))
    if (id %in% s) return(data.frame(model = n, model_id = id, ok = TRUE, note = "served"))
    near <- head(s[agrepl(tolower(id), tolower(s), max.distance = 0.3)], 3)
    data.frame(model = n, model_id = id, ok = FALSE,
               note = paste0("NOT served", if (length(near)) paste0("; similar: ", paste(near, collapse = ", ")) else ""))
  })
  out <- do.call(rbind, rows)
  for (i in seq_len(nrow(out)))
    cat(sprintf("%s %-28s %-50s %s\n", if (out$ok[i]) "ok " else "NO ", out$model[i], out$model_id[i], out$note[i]))
  invisible(out)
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
      ideas = {
        n <- hint$n %||% 10
        audit <- list(unexplored_gaps_and_speculation = paste("Possible mock gap", 1:3),
                      initial_titles_and_typicality = as.list(paste("Mock idea", seq_len(n), "(0.05)")),
                      overlap_and_cliche_revisions = list())
        ideas <- lapply(seq_len(n), function(i) {
          candidate <- idea(i)
          candidate$typicality_prob <- 0.05
          candidate$description <- paste(c("Intuition:", "Plan:", "Ideal outcome:"),
                                         replicate(3, txt(8, 15)), collapse = " ")
          candidate
        })
        j(list(ideation_audit = audit, ideas = ideas))
      },
      idea_iteration = j(idea(1)),
      treatment_ethics = j(list(ethics_concern = FALSE)),
      treatment_pairwise_review = j(list(winner_mechanism = "TIE", winner_purity = "TIE",
                                        winner = "TIE", reason = "Mock comparison.")),
      idea_review = , treatment_review = {
        overall <- sample(2:9, 1)
        fields <- if (stage == "idea_review") c("originality", "quality", "promise", "soundness", "contribution")
                  else c("alignment", "external_validity", "internal_validity", "originality", "contribution", "soundness")
        r <- list(summary = txt(10, 20), strengths = txt(5, 10), weaknesses = txt(5, 10),
                  overall = overall, confidence = sample(2:5, 1), ethics_concern = stats::runif(1) < 0.03,
                  ethics_notes = "", decision = if (overall >= 5) "accept" else "reject")
        for (f in fields) r[[f]] <- sample(1:4, 1)
        if (stage == "treatment_review") {     # the pairwise answer of prompts/treatment_review.txt
          r$winner_mechanism <- sample(c("A", "B", "tie"), 1)
          r$winner_purity <- sample(c("A", "B", "tie"), 1)
          r$winner <- if (r$winner_purity != "tie") r$winner_purity else r$winner_mechanism   # purity first
          r$reason <- txt(10, 20)
        }
        paste0("Here is my review:\n```json\n", j(r), "\n```")
      },
      treatments = j(list(treatments = lapply(seq_len(hint$n %||% 3), function(i) list(text = txt(w[1], w[2]))))),
      placebo = j(list(text = txt(w[1], w[2]))),
      respondent = as.character(sample(seq_len(hint$n_options %||% 4), 1)),
      "mock")
  })
}
