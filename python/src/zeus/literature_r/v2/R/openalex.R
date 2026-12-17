# openalex.R -- OpenAlex client (shared by all steps)
#
# OpenAlex supplements Semantic Scholar where Semantic Scholar is thin: reference
# lists (many publishers withhold them from Semantic Scholar), papers citing a
# given paper, and books, chapters and non-English work. Records are mapped back
# to Semantic Scholar by DOI wherever possible, so the steps keep one table format.
#
# Usage:  source("R/semantic_scholar_lit_review.R"); source("R/openalex.R")
# Key:    read from .openalex_key in the project folder (optional; never printed).
#         Without a key, requests share a small free daily budget with everyone on
#         the same IP address. A free key (https://openalex.org/settings/api) gives
#         its own budget of $1 a day; a list request costs $0.001.
# Every OpenAlex call is optional: if OpenAlex fails or the budget runs out, the
# functions return nothing, OA_STATUS records why, and the steps carry on with
# Semantic Scholar alone.

OA_BASE <- "https://api.openalex.org"
OA_KEY <- if (.zeus_unified) Sys.getenv("OPENALEX_API_KEY") else ""
if (!nzchar(OA_KEY) && file.exists(".openalex_key")) OA_KEY <- read_key_file(".openalex_key")
if (startsWith(OA_KEY, "EXAMPLE-")) {
  message("Note: .openalex_key still holds the example placeholder; using OpenAlex without a key.")
  OA_KEY <- ""
}
if (!nzchar(OA_KEY))
  message("Note: no OpenAlex key (.openalex_key); using the small shared free budget.")

OA_STATUS <- new.env()
OA_STATUS$n_requests <- 0; OA_STATUS$cost <- 0; OA_STATUS$problem <- NULL; OA_STATUS$t <- 0

oa_available <- function() is.null(OA_STATUS$problem)

# One GET request, at most 2 per second, retrying on 429/5xx (after 2, 4, 8, 16, 20 s). Stops on other errors (for
# example a spent budget or a refused key); callers use oa_try() to carry on.
oa_request <- function(path, query = list(), tries = 6) {
  if (.zeus_unified && zeus_fixture()) {
    zeus_v2_request("search", list(service = "openalex", path = path, query = query))
    return(list(results = list(), meta = list()))
  }
  if (identical(Sys.getenv("OFFLINE"), "1")) stop("OFFLINE=1: no network requests", call. = FALSE)
  if (!oa_available()) stop("OpenAlex unavailable: ", OA_STATUS$problem)
  hdr <- if (nzchar(OA_KEY)) add_headers(Authorization = paste("Bearer", OA_KEY)) else add_headers()
  for (i in seq_len(tries)) {
    .rate_gate("openalex", details = list(path = path, query = query))
    r <- GET(paste0(OA_BASE, path), hdr, query = query, timeout(60))
    s <- status_code(r)
    if (s == 200) {
      d <- fromJSON(content(r, "text", encoding = "UTF-8"), simplifyVector = FALSE)
      OA_STATUS$n_requests <- OA_STATUS$n_requests + 1
      OA_STATUS$cost <- OA_STATUS$cost + (d$meta$cost_usd %||% 0)
      return(d)
    }
    if (s %in% c(429, 500, 502, 503, 504)) { Sys.sleep(min(2^i, 20)); next }
    msg <- substr(content(r, "text", encoding = "UTF-8"), 1, 200)
    if (nzchar(OA_KEY)) msg <- gsub(OA_KEY, "[key]", msg, fixed = TRUE)
    stop(sprintf("OpenAlex HTTP %d: %s", s, msg))
  }
  stop("OpenAlex: gave up after repeated rate limiting")
}

# Run an OpenAlex step; on failure, record the problem once, warn and return `default`.
oa_try <- function(expr, default = NULL) tryCatch(expr, error = function(e) {
  if (is.null(OA_STATUS$problem)) {
    OA_STATUS$problem <- conditionMessage(e)
    message("  OpenAlex unavailable, continuing with Semantic Scholar only: ", conditionMessage(e))
  }
  default
})

# One line for reports.
oa_note <- function() if (oa_available())
  sprintf("OpenAlex: %d requests, about $%.3f of the daily budget.", OA_STATUS$n_requests, OA_STATUS$cost) else
  paste("OpenAlex was unavailable in this run, so these results use Semantic Scholar only:", OA_STATUS$problem)

oa_norm_doi <- function(x) tolower(sub("^https?://(dx\\.)?doi\\.org/", "", x))
oa_short_id <- function(x) sub("^https?://openalex\\.org/", "", x)

# All pages of a /works query (cursor paging, 200 per page), up to `max` works.
oa_works <- function(filter, select, max = 1000, sort = NULL) {
  out <- list(); cursor <- "*"
  while (!is.null(cursor) && length(out) < max) {
    d <- oa_request("/works", compact(list(filter = filter, select = select, sort = sort,
                                           `per-page` = 200, cursor = cursor)))
    out <- c(out, d$results)
    cursor <- if (length(d$results)) d$meta$next_cursor else NULL
  }
  head(out, max)
}

# Works for a set of DOIs or OpenAlex IDs, 50 per request.
oa_lookup <- function(ids, select, key = c("doi", "openalex")) {
  key <- match.arg(key)
  ids <- unique(na.omit(ids)); ids <- ids[nzchar(ids)]
  if (key == "doi") ids <- oa_norm_doi(ids) else ids <- oa_short_id(ids)
  # DOIs with | or , would break the OR filter; they are rare, so skip them.
  ids <- ids[!grepl("[|,]", ids)]
  unlist(map(split(ids, ceiling(seq_along(ids) / 50)), function(chunk)
    oa_request("/works", list(filter = paste0(key, ":", paste(chunk, collapse = "|")),
                              select = select, `per-page` = 50))$results), recursive = FALSE)
}

# Reference lists by DOI: a named list (DOI -> OpenAlex IDs of the works it cites).
oa_reference_lists <- function(dois) {
  w <- oa_lookup(dois, "doi,referenced_works")
  rl <- set_names(map(w, ~ oa_short_id(unlist(.x$referenced_works))), map_chr(w, ~ oa_norm_doi(.x$doi %||% "")))
  # OpenAlex can also return other versions of a work (e.g. a preprint) under another
  # DOI: keep only the DOIs asked for, one list each (the longest).
  rl <- keep(rl, ~ length(.x) > 0)
  rl <- rl[names(rl) %in% oa_norm_doi(dois)]
  rl[order(-lengths(rl))][!duplicated(names(rl)[order(-lengths(rl))])]
}

# Abstracts come as an inverted index (word -> positions); rebuild the text.
oa_abstract <- function(inv) {
  if (is.null(inv) || !length(inv)) return(NA_character_)
  pos <- unlist(map2(names(inv), inv, ~ set_names(unlist(.y), rep(.x, length(.y)))))
  paste(names(sort(pos)), collapse = " ")
}

OA_SELECT <- "id,doi,display_name,publication_year,cited_by_count,authorships,primary_location,type,language,abstract_inverted_index"

# OpenAlex works as a table in the same format as papers_to_df(). paperId is the
# OpenAlex ID prefixed "OpenAlex:" (these are works without a Semantic Scholar match).
oa_to_df <- function(w) {
  if (!length(w)) return(mutate(papers_to_df(list()), oa_type = character(), language = character()))
  map_dfr(w, function(x) tibble(
    paperId   = paste0("OpenAlex:", oa_short_id(x$id)),
    title     = x$display_name %||% NA_character_,
    year      = as.integer(x$publication_year %||% NA),
    venue     = x$primary_location$source$display_name %||% NA_character_,
    citations = as.integer(x$cited_by_count %||% NA),
    authors   = paste(map_chr(x$authorships %||% list(), ~ .x$author$display_name %||% ""), collapse = "; "),
    doi       = if (is.null(x$doi)) NA_character_ else oa_norm_doi(x$doi),
    abstract  = oa_abstract(x$abstract_inverted_index),
    pdf       = NA_character_, fields = NA_character_,
    url       = x$id %||% NA_character_,
    oa_type   = x$type %||% NA_character_, language = x$language %||% NA_character_))
}

# Map OpenAlex IDs to Semantic Scholar records by DOI. Returns Semantic Scholar rows
# (papers_to_df format) with an `oa_id` column; works without a DOI or without a
# Semantic Scholar record are returned as OpenAlex rows if `keep_unmatched`.
oa_to_s2 <- function(oa_ids, keep_unmatched = FALSE) {
  w <- oa_lookup(oa_ids, if (keep_unmatched) OA_SELECT else "id,doi", key = "openalex")
  if (!length(w)) return(tibble())
  map_ids <- tibble(oa_id = map_chr(w, ~ oa_short_id(.x$id)),
                    doi = map_chr(w, ~ if (is.null(.x$doi)) NA_character_ else oa_norm_doi(.x$doi)))
  dois <- na.omit(map_ids$doi)
  s2 <- if (length(dois)) get_papers(paste0("DOI:", dois)) else tibble()
  s2 <- if (nrow(s2)) mutate(s2, doi_key = tolower(doi)) %>% filter(!is.na(doi_key)) %>%
    inner_join(map_ids, by = c(doi_key = "doi")) %>% select(-doi_key) %>% distinct(paperId, .keep_all = TRUE)
    else tibble()
  if (keep_unmatched) {
    left <- setdiff(map_ids$oa_id, s2$oa_id %||% character())
    w_left <- keep(w, ~ oa_short_id(.x$id) %in% left)
    s2 <- bind_rows(s2, oa_to_df(w_left) %>% mutate(oa_id = sub("^OpenAlex:", "", paperId)))
  }
  s2
}

# OpenAlex IDs for a set of DOIs (named by DOI).
oa_ids_for_dois <- function(dois) {
  w <- oa_lookup(dois, "id,doi")
  set_names(map_chr(w, ~ oa_short_id(.x$id)), map_chr(w, ~ oa_norm_doi(.x$doi %||% "")))
}

# Works citing any of the given OpenAlex IDs (forward citations), most cited first.
oa_cited_by <- function(oa_ids, max = 1000) {
  oa_ids <- unique(oa_short_id(oa_ids))
  ids <- unlist(map(split(oa_ids, ceiling(seq_along(oa_ids) / 50)), function(chunk)
    map_chr(oa_works(paste0("cites:", paste(chunk, collapse = "|")), "id", max = max,
                     sort = "cited_by_count:desc"), ~ oa_short_id(.x$id))))
  unique(ids)
}
