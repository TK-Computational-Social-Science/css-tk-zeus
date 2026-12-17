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
source("R/integration.R")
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
if (nzchar(Sys.getenv("ZEUS_LITERATURE_BASE_URL"))) {
  .ENV <- list(link = Sys.getenv("ZEUS_LITERATURE_BASE_URL"),
               key = Sys.getenv("ZEUS_LITERATURE_API_KEY"),
               model = Sys.getenv("ZEUS_LITERATURE_MODEL"))
  if (!zeus_fixture() && !nzchar(.ENV$key)) stop("Set ZEUS_LITERATURE_API_KEY.", call. = FALSE)
}
USE_OPENAI <- nzchar(.ENV$link %||% "") && nzchar(.ENV$key %||% "")
if (USE_OPENAI && startsWith(.ENV$key, "EXAMPLE-"))
  stop(".env still holds the example key: replace key= with your own API key.", call. = FALSE)
LLM_MODEL  <- if (USE_OPENAI) (.ENV$model %||% DEFAULT_OPENAI_MODEL) else CLAUDE_MODEL

# ---- OpenAI-compatible chat completions with a JSON schema
.openai_json <- function(prompt, schema, system = NULL) {
  base <- sub("/+$", "", sub("/chat/completions/?$", "", .ENV$link))
  auth_name <- Sys.getenv("ZEUS_LITERATURE_AUTH_HEADER", "Authorization")
  auth_value <- paste0(Sys.getenv("ZEUS_LITERATURE_AUTH_PREFIX", "Bearer "), .ENV$key)
  provider_headers <- fromJSON(Sys.getenv("ZEUS_LITERATURE_PROVIDER_HEADERS", "{}"))
  provider_headers[[auth_name]] <- auth_value
  msgs <- c(if (!is.null(system)) list(list(role = "system", content = system)),
            list(list(role = "user", content = prompt)))
  body <- list(model = LLM_MODEL, messages = msgs, temperature = 0,
               response_format = list(type = "json_schema",
                                      json_schema = list(name = "output", strict = TRUE, schema = schema)))
  for (attempt in 1:3) {
    request_id <- zeus_note_request("llm", list(model = LLM_MODEL, messages = msgs, schema = schema))
    r <- POST(paste0(base, "/chat/completions"), add_headers(.headers = unlist(provider_headers)),
              body = toJSON(body, auto_unbox = TRUE, null = "null"), content_type_json(), timeout(1800))
    raw <- content(r, "text", encoding = "UTF-8")
    zeus_note_answer(request_id, status_code(r), raw)
    if (status_code(r) %in% c(429, 500, 502, 503, 504)) { Sys.sleep(10 * attempt); next }
    if (status_code(r) != 200)
      stop(sprintf("LLM endpoint HTTP %d: %s", status_code(r),
                   substr(content(r, "text", encoding = "UTF-8"), 1, 300)), call. = FALSE)
    res <- fromJSON(raw, simplifyVector = FALSE)
    ch <- res$choices[[1]]
    if (identical(ch$finish_reason, "length")) stop("The model's answer was cut off (length limit).", call. = FALSE)
    txt <- ch$message$content %||% ""
    out <- tryCatch(fromJSON(txt, simplifyVector = TRUE), error = function(e) NULL)
    if (!is.null(out)) return(out)
    message("  (answer was not valid JSON; retrying)")
  }
  stop("The model did not return valid JSON after 3 attempts.", call. = FALSE)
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
    output_config = list(effort = effort, format = list(type = "json_schema", schema = schema)),
    fallbacks = "default",
    messages = list(list(role = "user", content = prompt)))
  if (!is.null(system)) body$system <- system
  request_id <- zeus_note_request("llm", list(model = LLM_MODEL, messages = messages, schema = schema))
  r <- POST("https://api.anthropic.com/v1/messages", .claude_auth(),
            add_headers(`anthropic-version` = "2026-10-21",
                        `anthropic-beta` = "server-side-fallback-2026-07-01"),
            body = toJSON(body, auto_unbox = TRUE, null = "null"), content_type_json(), timeout(600))
  raw <- content(r, "text", encoding = "UTF-8")
  zeus_note_answer(request_id, status_code(r), raw)
  res <- fromJSON(raw, simplifyVector = FALSE)
  if (status_code(r) != 200)
    stop(sprintf("Claude API HTTP %d: %s", status_code(r), res$error$message %||% ""), call. = FALSE)
  if (identical(res$stop_reason, "refusal")) stop("Claude declined this request.", call. = FALSE)
  if (identical(res$stop_reason, "max_tokens")) stop("Claude's answer was cut off (max_tokens).", call. = FALSE)
  txt <- paste(unlist(lapply(res$content, function(b) if (identical(b$type, "text")) b$text)), collapse = "")
  fromJSON(txt, simplifyVector = TRUE)
}

# One request; returns the parsed JSON object that matches `schema`.
llm_json <- function(prompt, schema, system = NULL, effort = "high") {
  if (zeus_fixture()) {
    request_id <- zeus_note_request("llm", list(model = "fixture", prompt = prompt, system = system, schema = schema))
    result <- zeus_fixture_llm(prompt, schema)
    zeus_note_answer(request_id, 200L, result)
    return(result)
  }
  if (USE_OPENAI) .openai_json(prompt, schema, system) else .claude_json(prompt, schema, system, effort)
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
                  model = LLM_MODEL, generated_at = format(Sys.time(), "%Y-%m-%d %H:%M"),
                  based_on = based_on, generated = gen),
             path, pretty = TRUE, auto_unbox = TRUE)
  gen
}

# JSON schema helpers for structured output
str_array <- function(desc) list(type = "array", items = list(type = "string"), description = desc)
obj_schema <- function(props) list(type = "object", properties = props,
                                   required = as.list(names(props)), additionalProperties = FALSE)
