# semantic_scholar_lit_review.R -- Semantic Scholar client and review helpers (shared by all steps)
#
# Usage:  source("R/semantic_scholar_lit_review.R") from the project folder
# Needs:  httr, jsonlite, dplyr, purrr, tibble, tidyr
# Key:    read from .key in the project folder; it is never printed.

suppressPackageStartupMessages({
  library(httr); library(jsonlite); library(dplyr); library(purrr); library(tibble)
})

# ---------------------------------------------------------------- core client
if (!file.exists(".key"))
  stop("Semantic Scholar API key not found: put it in a file named .key in the project folder ",
       "(plain text, only the key), and run from the project folder.", call. = FALSE)
# The key is the first line that is not empty and not a # comment.
read_key_file <- function(path) {
  l <- trimws(readLines(path, warn = FALSE))
  l <- l[nzchar(l) & !startsWith(l, "#")]
  if (length(l)) l[1] else ""
}
S2_KEY   <- read_key_file(".key")
if (!nzchar(S2_KEY)) stop("The .key file is empty.", call. = FALSE)
if (startsWith(S2_KEY, "EXAMPLE-"))
  stop(".key still holds the example placeholder: replace it with your Semantic Scholar API key.", call. = FALSE)
S2_GRAPH <- "https://api.semanticscholar.org/graph/v1"
S2_REC   <- "https://api.semanticscholar.org/recommendations/v1"
S2_FIELDS <- "paperId,title,abstract,year,venue,citationCount,authors,externalIds,url,openAccessPdf,s2FieldsOfStudy"

# At most one call every `interval` seconds to service `name` (default 0.5 s, i.e. at most
# 2 calls per second), counted across all parallel processes of a run: they share a time
# stamp file, and a lock directory (created atomically) lets one process at a time through.
.rate_gate <- function(name, interval = 0.5) {
  lock  <- file.path(tempdir(), paste0("rate_", name, ".lock"))
  stamp <- file.path(tempdir(), paste0("rate_", name, ".last"))
  # A lock older than 30 s was left by a process that was killed while holding it: take it over instead of waiting for ever.
  repeat { if (dir.create(lock, showWarnings = FALSE)) break
    age <- as.numeric(difftime(Sys.time(), file.info(lock)$mtime, units = "secs")); if (isTRUE(age > 30)) unlink(lock, recursive = TRUE)
    Sys.sleep(0.05) }
  on.exit(unlink(lock, recursive = TRUE))
  last <- suppressWarnings(as.numeric(tryCatch(readLines(stamp, warn = FALSE)[1], error = function(e) NA)))
  if (!is.na(last)) { w <- interval - (as.numeric(Sys.time()) - last); if (w > 0) Sys.sleep(w) }
  writeLines(format(as.numeric(Sys.time()), digits = 15), stamp)
}
`%||%` <- function(a, b) if (is.null(a)) b else a

# One request, rate-limited to ~1/sec (the default for keys), retrying on 429/5xx and failed
# connections: after the server's Retry-After, or 2, 4, 8, 16, 32, 64, 120, 120 s (about 6 minutes in
# all, so that a busy spell does not end a long run). Optional requests give up sooner: tries = 6.
s2_request <- function(url, query = list(), body = NULL, tries = 9) {
  if (identical(Sys.getenv("OFFLINE"), "1")) stop("OFFLINE=1: no network requests", call. = FALSE)
  for (i in seq_len(tries)) {
    .rate_gate("semanticscholar", 1.05)       # about 1 per second, the limit for keys
    hdr <- add_headers(`x-api-key` = S2_KEY)
    r <- tryCatch(if (is.null(body)) GET(url, hdr, query = query, timeout(60))
                  else POST(url, hdr, query = query, body = body, encode = "json", timeout(60)), error = function(e) NULL)
    s <- if (is.null(r)) 503 else status_code(r)          # no connection: wait and try again, like a busy server
    if (s == 200) return(fromJSON(content(r, "text", encoding = "UTF-8"), simplifyVector = FALSE))
    if (s %in% c(429, 500, 502, 503, 504)) {
      if (i == tries) break
      ra <- if (!is.null(r)) suppressWarnings(as.numeric(headers(r)[["retry-after"]]))
      w <- if (length(ra) && !is.na(ra)) min(ra, 300) else min(2^i, 120)     # never longer than 5 minutes, whatever the server names
      if (w > 20) message(sprintf("  (Semantic Scholar is busy; waiting %.0f s)", w))
      Sys.sleep(w); next
    }
    if (s == 404) return(NULL)
    stop(sprintf("Semantic Scholar HTTP %d: %s", s, substr(content(r, "text", encoding = "UTF-8"), 1, 200)))
  }
  stop("Semantic Scholar is busy or unreachable: gave up after ", tries, " tries. Run the same command again later; finished work is reused.", call. = FALSE)
}

# Turn a list of paper JSON objects into a tidy tibble.
papers_to_df <- function(papers) {
  `%||%` <- function(a, b) if (is.null(a)) b else a
  papers <- compact(papers)
  if (!length(papers)) return(tibble())
  map_dfr(papers, function(p) tibble(
    paperId   = p$paperId %||% NA_character_,
    title     = p$title %||% NA_character_,
    year      = as.integer(p$year %||% NA),
    venue     = p$venue %||% NA_character_,
    citations = as.integer(p$citationCount %||% NA),
    authors   = paste(map_chr(p$authors %||% list(), ~ .x$name %||% ""), collapse = "; "),
    doi       = p$externalIds$DOI %||% NA_character_,
    abstract  = p$abstract %||% NA_character_,
    pdf       = p$openAccessPdf$url %||% NA_character_,
    fields    = paste(unique(map_chr(p$s2FieldsOfStudy %||% list(), ~ .x$category %||% "")), collapse = "; "),
    url       = p$url %||% NA_character_
  ))
}

# ---------------------------------------------------------------- searching

# Bulk search: best for systematic reviews. Up to thousands of results,
# boolean syntax:  +must  -exclude  a | b  "exact phrase"  word*  (grouping)
# year: "2015-", "2010-2020";  fields: e.g. "Political Science,Sociology"
search_bulk <- function(query, year = NULL, fields = NULL, min_citations = NULL,
                        sort = "citationCount:desc", max_results = 1000) {
  q <- compact(list(query = query, fields = S2_FIELDS, year = year,
                    fieldsOfStudy = fields, minCitationCount = min_citations, sort = sort))
  out <- list(); token <- NULL
  repeat {
    res <- s2_request(paste0(S2_GRAPH, "/paper/search/bulk"), c(q, token = token))
    out <- c(out, res$data)
    message(sprintf("  %d / %s papers", length(out), res$total))
    token <- res$token
    if (is.null(token) || length(out) >= max_results) break
  }
  head(papers_to_df(out), max_results)
}

# How many papers a bulk query matches (one request, nothing downloaded but ids).
search_count <- function(query) as.integer(s2_request(paste0(S2_GRAPH, "/paper/search/bulk"), list(query = query, fields = "paperId"))$total %||% 0)

# The same with the titles of its most-cited papers: what does this query really find?
search_titles <- function(query, n = 6) {
  r <- s2_request(paste0(S2_GRAPH, "/paper/search/bulk"), list(query = query, fields = "title", sort = "citationCount:desc"))
  list(total = as.integer(r$total %||% 0), titles = as.character(unlist(map(head(r$data, n), ~ .x$title))))
}

# Relevance-ranked search (max 1000 results). Better for "what's closest to X?"
search_relevant <- function(query, year = NULL, max_results = 100) {
  out <- list()
  for (off in seq(0, max_results - 1, by = 100)) {
    res <- s2_request(paste0(S2_GRAPH, "/paper/search"),
                      compact(list(query = query, fields = S2_FIELDS, year = year,
                                   offset = off, limit = min(100, max_results - off))))
    out <- c(out, res$data)
    if (is.null(res[["next"]])) break
  }
  papers_to_df(out)
}

# Look up one paper by S2 id, "DOI:10.xxx", "ARXIV:1706.03762", or title.
get_paper <- function(id) {
  if (!grepl("^(DOI|ARXIV|PMID|CorpusId|ACL|MAG|URL):|^[0-9a-f]{40}$", id)) {
    res <- s2_request(paste0(S2_GRAPH, "/paper/search/match"), list(query = id, fields = S2_FIELDS))
    return(papers_to_df(res$data))
  }
  papers_to_df(list(s2_request(paste0(S2_GRAPH, "/paper/", id), list(fields = S2_FIELDS))))
}

# ---------------------------------------------------------------- snowballing

# direction = "citations" (forward: who cites it) or "references" (backward)
snowball <- function(id, direction = c("citations", "references"), max_results = 1000) {
  direction <- match.arg(direction)
  key <- if (direction == "citations") "citingPaper" else "citedPaper"
  out <- list(); off <- 0
  repeat {
    res <- s2_request(paste0(S2_GRAPH, "/paper/", id, "/", direction),
                      list(fields = S2_FIELDS, offset = off,
                           limit = min(1000, max_results - length(out))))
    out <- c(out, map(res$data, key))
    if (is.null(res[["next"]]) || length(out) >= max_results) break
    off <- res[["next"]]
  }
  papers_to_df(head(out, max_results))
}

# Details for many papers at once (500 ids per request). `fields` can be changed,
# e.g. "references.paperId" to get reference lists.
get_papers <- function(ids, fields = S2_FIELDS, raw = FALSE) {
  ids <- unique(na.omit(ids))
  ids <- ids[!startsWith(ids, "OpenAlex:")]       # OpenAlex-only works have no Semantic Scholar record
  if (!length(ids)) return(if (raw) list() else tibble())
  res <- unlist(map(split(ids, ceiling(seq_along(ids) / 500)), function(chunk)
    s2_request(paste0(S2_GRAPH, "/paper/batch"), list(fields = fields),
               body = list(ids = as.list(chunk)))), recursive = FALSE)
  if (raw) res else papers_to_df(res)
}

# Full-text snippet search: passages from paper bodies matching a natural-language
# query. Returns one row per snippet with the paper's corpus id, title and text.
search_snippets <- function(query, limit = 20) {
  res <- s2_request(paste0(S2_GRAPH, "/snippet/search"), list(query = query, limit = limit), tries = 6)
  if (is.null(res) || !length(res$data)) return(tibble(corpusId = character(), snippet = character()))
  map_dfr(res$data, ~ tibble(corpusId = as.character(.x$paper$corpusId %||% NA),
                             title = .x$paper$title %||% NA_character_,
                             section = .x$snippet$section %||% NA_character_,
                             snippet = gsub("\\s+", " ", .x$snippet$text %||% ""),
                             score = .x$score %||% NA_real_, query = query))
}

# Papers similar to a set of seeds (S2's recommender). Ids must be S2 paperIds.
recommend <- function(positive_ids, negative_ids = character(), limit = 100) {
  res <- s2_request(paste0(S2_REC, "/papers"),
                    query = list(fields = S2_FIELDS, limit = limit),
                    body  = list(positivePaperIds = as.list(positive_ids),
                                 negativePaperIds = as.list(negative_ids)))
  papers_to_df(res$recommendedPapers)
}

# ---------------------------------------------------------------- similarity

# Simple TF-IDF cosine similarity between a text and each abstract (base R).
text_similarity <- function(text, docs) {
  tok <- function(x) {
    w <- strsplit(tolower(gsub("[^A-Za-z ]", " ", x)), "\\s+")[[1]]
    w[nchar(w) > 2 & !w %in% c("the","and","for","with","that","this","are","from",
                                "was","were","our","which","their","these","using","has","have","been")]
  }
  all <- c(text, ifelse(is.na(docs), "", docs))
  toks <- map(all, tok)
  vocab <- unique(unlist(toks))
  if (!length(vocab)) return(rep(0, length(docs)))
  m <- matrix(unlist(lapply(toks, function(t) tabulate(match(t, vocab), length(vocab)))), nrow = length(toks), byrow = TRUE)   # (also right with a one-word vocabulary)
  idf <- log(nrow(m) / pmax(1, colSums(m > 0)))
  m <- m * rep(idf, each = nrow(m))
  nrm <- sqrt(rowSums(m^2)); nrm[nrm == 0] <- 1
  as.vector((m[-1, , drop = FALSE] %*% m[1, ]) / (nrm[-1] * nrm[1]))
}

# ---------------------------------------------------------------- review helpers

# Search for any of several phrases: '("a b" | "c d")'
phrase_query <- function(terms) paste0("(", paste0('"', terms, '"', collapse = " | "), ")")

STOP_WORDS <- c("a","an","the","is","are","was","were","be","been","of","to","in","on","for","and",
  "or","that","this","these","those","who","whom","which","one","ones","i","me","my","we","our","you",
  "they","their","it","its","as","by","with","towards","toward","at","from","believe","think","feel",
  "people","development","so","very","really","much","more","most","some","any","all","about","into",
  "than","s","could","would","can","may","might","thing","things","eg","e","g","example","like",
  "each","other","such","also","there","here","what","how","when","where","not","no","do","does","between","among")

# Reduce text to up to n keywords, dropping stop words, `drop`, and (by default)
# proper names (capitalized words not at the start of a sentence).
keywords <- function(x, drop = character(), n = 8, drop_names = TRUE) {
  if (drop_names) x <- gsub("(?<![.!?]\\s)(?<!^)\\b[A-Z][a-z]+\\b", " ", x, perl = TRUE)
  w <- strsplit(tolower(gsub("[^A-Za-z' -]", " ", x)), "[[:space:]]+")[[1]]
  head(unique(w[nchar(w) > 1 & !w %in% c(STOP_WORDS, tolower(drop))]), n)
}

# Relevance search returns little for long queries: drop words from the end
# until it returns at least `min_hits` (keeping the best attempt).
search_keywords <- function(words, label, year = NULL, max_results = 100, min_hits = 10) {
  best <- tibble(); best_q <- ""
  while (length(words) >= 2) {
    q <- paste(words, collapse = " ")
    res <- search_relevant(q, year = year, max_results = max_results)
    if (nrow(res) > nrow(best)) { best <- res; best_q <- q }
    if (nrow(res) >= min_hits) break
    words <- head(words, -1)
  }
  message(sprintf("  %s: '%s' -> %d", label, best_q, nrow(best)))
  if (nrow(best)) mutate(best, src = label) else best
}

# Merge result sets, one row per paper, recording which searches found it.
merge_found <- function(...) {
  all <- bind_rows(...)
  if (!nrow(all) || !"paperId" %in% names(all)) return(tibble(paperId = character(), found_by = character(), title = character(), abstract = character(),
    year = integer(), venue = character(), citations = integer(), authors = character(), doi = character(), pdf = character()))   # every search came back empty
  all %>% filter(!is.na(paperId)) %>% group_by(paperId) %>%
    summarise(found_by = paste(sort(unique(src)), collapse = "+"), across(-src, first), .groups = "drop")
}

# Papers most often cited by the given seed papers. Many publishers withhold
# reference lists from Semantic Scholar; when `seed_dois` are given and R/openalex.R
# is loaded, OpenAlex's lists are used where it has them (they are usually more
# complete) and Semantic Scholar's for the rest. Cited works are mapped to Semantic
# Scholar records by DOI, or by title for works without one; the rest are kept as
# OpenAlex records. Attributes: n_lists (lists used) and n_lists_by_source.
foundational_works <- function(seed_ids, top = 100, seed_dois = NULL) {
  rl <- compact(get_papers(seed_ids, fields = "references.paperId", raw = TRUE))
  rl <- set_names(map(rl, ~ unique(na.omit(map_chr(.x$references, ~ .x$paperId %||% NA)))),
                  map_chr(rl, ~ .x$paperId %||% NA))
  rl <- keep(rl, ~ length(.x) > 0)
  oa_rl <- list()
  if (!is.null(seed_dois) && exists("oa_reference_lists")) {
    doi_of <- set_names(tolower(seed_dois), seed_ids)
    doi_of <- doi_of[!is.na(doi_of) & nzchar(doi_of)]
    oa_rl <- oa_try(oa_reference_lists(doi_of), list())
    # Use OpenAlex's list for a seed when it has one, Semantic Scholar's otherwise.
    covered <- names(doi_of)[doi_of %in% names(oa_rl)]
    rl <- rl[!names(rl) %in% covered]
  }
  n <- length(rl) + length(oa_rl)
  message(sprintf("  %d of %d reference lists available (%d from OpenAlex, %d from Semantic Scholar)",
                  n, length(seed_ids), length(oa_rl), length(rl)))
  th <- max(2, ceiling(n / 10))     # cited by at least 10% of the lists
  counts <- tibble(paperId = as.character(unlist(rl))) %>% count(paperId, name = "n")
  extra <- tibble()
  if (length(oa_rl)) {
    oa_counts <- tibble(oa_id = unlist(oa_rl)) %>% count(oa_id, name = "n") %>%
      filter(n >= 2) %>% arrange(desc(n)) %>% head(5 * top)
    mapped <- oa_try(oa_to_s2(oa_counts$oa_id, keep_unmatched = TRUE), tibble())
    if (nrow(mapped)) {
      mapped <- inner_join(mapped, oa_counts, by = "oa_id")
      # Works OpenAlex has without a DOI (often books and chapters): try a title match
      # in Semantic Scholar for the ones frequent enough to be listed.
      for (i in which(startsWith(mapped$paperId, "OpenAlex:") & mapped$n >= th)) {
        want <- gsub("[^a-z]", "", tolower(mapped$title[i]))
        if (is.na(want) || nchar(want) < 10) next                   # no title, or one in another script: no match by letters
        m <- tryCatch(get_paper(mapped$title[i]), error = function(e) tibble())
        if (nrow(m) && !is.na(m$paperId[1]) && isTRUE(gsub("[^a-z]", "", tolower(m$title[1])) == want))
          mapped[i, intersect(names(m), names(mapped))] <- m[1, intersect(names(m), names(mapped))]
      }
      counts <- bind_rows(counts, select(mapped, paperId, n))
      extra <- select(mapped, -n, -oa_id) %>% distinct(paperId, .keep_all = TRUE)
    }
  }
  f <- counts %>% group_by(paperId) %>% summarise(cited_by_n = sum(n), .groups = "drop") %>%
    filter(cited_by_n >= th) %>% arrange(desc(cited_by_n)) %>% head(top)
  if (nrow(f)) {
    have <- if (nrow(extra)) extra else tibble(paperId = character())
    details <- bind_rows(filter(have, paperId %in% f$paperId),
                         get_papers(setdiff(f$paperId, have$paperId)))
    f <- inner_join(f, distinct(details, paperId, .keep_all = TRUE), by = "paperId") %>%
      arrange(desc(cited_by_n), desc(citations))
  } else f <- tibble(paperId = character(), cited_by_n = integer())
  attr(f, "n_lists") <- n
  attr(f, "n_lists_by_source") <- c(openalex = length(oa_rl), semantic_scholar = length(rl))
  f
}

# Numbered markdown reference list. `extra` adds a line under each entry.
cite_md <- function(d, extra = NULL) {
  if (!nrow(d)) return("_None found._")
  e <- sprintf("%d. %s (%s). **%s**. _%s_. %s citations%s%s",
    seq_len(nrow(d)), sub(";.*", " et al.", d$authors), ifelse(is.na(d$year), "n.d.", d$year),
    d$title, ifelse(is.na(d$venue) | d$venue == "", "-", d$venue),
    format(d$citations, big.mark = ","),
    ifelse(is.na(d$doi), "", paste0(". https://doi.org/", d$doi)),
    ifelse(is.na(d$pdf) | d$pdf == "", "", paste0(" [PDF](", d$pdf, ")")))
  if (!is.null(extra)) {
    extra <- gsub("\\s*\\bNA$", "", extra)        # e.g. "[survey] NA" when no finding sentence
    e <- paste0(e, ifelse(is.na(extra) | extra == "", "", paste0("\n   ", extra)))
  }
  e
}

# Text bar chart of papers per year.
year_bars <- function(years) {
  y <- table(years[!is.na(years)])
  if (!length(y)) return("(none)")
  paste(sprintf("%s: %s %d", names(y), strrep("#", ceiling(50 * y / max(y))), y), collapse = "\n")
}

# ---------------------------------------------------------------- export

save_csv <- function(df, file) { write.csv(df, file, row.names = FALSE); invisible(file) }

# BibTeX straight from Semantic Scholar (batch endpoint, 500 ids per call).
save_bibtex <- function(df, file) {
  if (identical(Sys.getenv("OFFLINE"), "1")) { writeLines("% offline test run: no BibTeX", file); return(invisible(file)) }
  ids <- unique(na.omit(df$paperId))
  ids <- ids[!startsWith(ids, "OpenAlex:")]       # BibTeX comes from Semantic Scholar
  # A BibTeX file is an extra: if the service is down or busy, the run goes on without it.
  bibs <- tryCatch(unlist(map(split(ids, ceiling(seq_along(ids) / 500)), function(chunk) {
    res <- s2_request(paste0(S2_GRAPH, "/paper/batch"), list(fields = "citationStyles"),
                      body = list(ids = as.list(chunk)), tries = 6)
    map_chr(compact(res), ~ .x$citationStyles$bibtex %||% NA_character_)
  })), error = function(e) { message("  ", basename(file), " could not be updated (Semantic Scholar is busy or down); a rerun tries again"); NULL })
  if (!is.null(bibs) || !length(ids)) writeLines(as.character(na.omit(bibs)), file)
  invisible(file)
}

# ---------------------------------------------------------------- examples
if (FALSE) {
  # 1. Systematic search with boolean syntax, most-cited first
  lit <- search_bulk('"affective polarization" + (measurement | scale)',
                     year = "2010-", fields = "Political Science,Psychology", max_results = 500)
  save_csv(lit, "polarization.csv")
  save_bibtex(head(lit, 50), "polarization.bib")

  # 2. Snowball from a key paper
  seed <- get_paper("DOI:10.1093/poq/nfs038")          # Iyengar et al. 2012
  fwd  <- snowball(seed$paperId, "citations")           # who cites it
  back <- snowball(seed$paperId, "references")          # what it cites

  # 3. "More like these" (similar papers to a hand-picked set)
  more <- recommend(c(seed$paperId))

  # 4. Full-text passages matching a question
  snips <- search_snippets("elite cooperation reduces affective polarization")
}
