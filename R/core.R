# core.R -- CORE client (https://core.ac.uk), shared by all steps
#
# CORE aggregates open-access papers from repositories and journals and returns
# their extracted full text directly, so no PDF has to be downloaded or parsed.
# Used by R/fulltext.R as the first source of full texts.
#
# Key:    read from .core_key in the project folder (never printed). Without a key
#         CORE allows only 10 requests per window and returns truncated texts, so
#         CORE is skipped. A free key: https://core.ac.uk/services/api
# Usage:  source("R/semantic_scholar_lit_review.R"); source("R/core.R")

CORE_BASE <- "https://api.core.ac.uk/v3"
CORE_KEY  <- if (file.exists(".core_key")) read_key_file(".core_key") else ""
if (startsWith(CORE_KEY, "EXAMPLE-")) CORE_KEY <- ""
core_available <- function() nzchar(CORE_KEY)

# One search request, at most ~2/sec; when rate-limited, waits as long as CORE says
# (or 5, 10, 20, 40 s), then retries.
core_search <- function(q, limit = 40, tries = 5) {
  for (i in seq_len(tries)) {
    .rate_gate("core")
    r <- tryCatch(GET(paste0(CORE_BASE, "/search/works/"), query = list(q = q, limit = limit),
                      add_headers(Authorization = paste("Bearer", CORE_KEY)), timeout(120)),
                  error = function(e) NULL)
    if (is.null(r)) { Sys.sleep(5); next }
    s <- status_code(r)
    if (s == 200) return(fromJSON(content(r, "text", encoding = "UTF-8"), simplifyVector = FALSE)$results)
    if (s %in% c(429, 500, 502, 503, 504)) {
      until <- suppressWarnings(as.POSIXct(headers(r)[["x-ratelimit-retry-after"]], format = "%Y-%m-%dT%H:%M:%S", tz = "UTC"))
      wait <- if (length(until) && !is.na(until)) as.numeric(difftime(until, Sys.time(), units = "secs")) + 1 else 5 * 2^(i - 1)
      Sys.sleep(min(max(wait, 2), 60)); next
    }
    msg <- substr(content(r, "text", encoding = "UTF-8"), 1, 200)
    stop(sprintf("CORE HTTP %d: %s", s, gsub(CORE_KEY, "[key]", msg, fixed = TRUE)))
  }
  stop("CORE: gave up after repeated rate limiting")
}

# Full texts by DOI (10 DOIs per request): a named list DOI -> text, keeping the
# longest text where CORE holds several copies. Texts under `min_chars` are dropped
# (abstract-only records).
core_fulltexts <- function(dois, min_chars = 5000) {
  if (!core_available()) return(list())
  dois <- unique(tolower(na.omit(dois))); dois <- dois[!grepl('"', dois)]
  out <- list(); asked <- character(); fails <- 0L
  for (chunk in split(dois, ceiling(seq_along(dois) / 10))) {
    # Three requests failing in a row: CORE is down, the rest is left for a later run (each failure waits minutes otherwise).
    if (fails >= 3) { message("  CORE is not answering: the remaining papers are asked in a later run"); break }
    res <- tryCatch(core_search(paste(sprintf('doi:"%s"', chunk), collapse = " OR "), limit = 40),
                    error = function(e) { message("  CORE request failed: ", conditionMessage(e)); NULL })
    if (is.null(res)) { fails <- fails + 1L; next }
    fails <- 0L; asked <- c(asked, chunk)
    for (x in res) {
      d <- tolower(x$doi %||% ""); txt <- x$fullText %||% ""
      if (d %in% chunk && nchar(txt) >= min_chars && nchar(txt) > nchar(out[[d]] %||% "")) out[[d]] <- txt
    }
  }
  attr(out, "asked") <- asked          # the DOIs CORE answered for (with or without a text)
  out
}
