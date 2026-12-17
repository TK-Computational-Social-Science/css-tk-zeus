# The standalone workflow can run without the Zeus environment settings.
zeus_note_request <- function(kind, payload, hard_stop = FALSE) {
  path <- Sys.getenv(paste0("ZEUS_", toupper(kind), "_LOG"))
  limit <- as.integer(Sys.getenv(paste0("ZEUS_", toupper(kind), "_LIMIT"), "2147483647"))
  if (!nzchar(path)) return(invisible(NULL))
  count <- if (file.exists(path)) length(readLines(path, warn = FALSE)) else 0L
  if (count >= limit) {
    if (hard_stop) {
      # v2 recovers from transport errors, so stop its subprocess before an
      # attempt can be caught and treated as an ordinary request failure.
      message("ZEUS_BUDGET_EXCEEDED: ", kind)
      quit(save = "no", status = 75L, runLast = FALSE)
    }
    stop(paste0("ZEUS_BUDGET_EXCEEDED: ", kind), call. = FALSE)
  }
  id <- paste0(kind, "-", count + 1L)
  zeus_log(path, c(list(request_id = id, scope = Sys.getenv("ZEUS_LITERATURE_SCOPE")), payload))
  id
}

zeus_log <- function(path, payload) {
  cat(jsonlite::toJSON(payload, auto_unbox = TRUE, null = "null"), "\n",
      sep = "", file = path, append = TRUE)
}

zeus_note_answer <- function(id, status, response) {
  path <- Sys.getenv("ZEUS_LLM_ANSWER_LOG")
  if (nzchar(path) && !is.null(id))
    zeus_log(path, list(request_id = id, status = status, response = response))
}

zeus_fixture <- function() Sys.getenv("ZEUS_LITERATURE_MOCK") == "1"
zeus_fixture_papers <- function() {
  if (Sys.getenv("ZEUS_LITERATURE_MOCK_EMPTY") == "1") return(list())
  lapply(seq_len(2), function(i) {
    id <- sprintf("%040d", i)
    title <- paste("Mock survey experiment on social contact and affective polarization", i)
    abstract <- paste(title, "uses random assignment. We find that social contact reduces affective polarization.")
    if (zeus_v2()) abstract <- paste(abstract,
      "Participants saw either a short statement about cooperation or a statement unrelated to politics.",
      "We measured reported feelings towards voters for the other party after the intervention.")
    list(paperId = id, title = title, year = 2020L, citationCount = 100L - i,
         venue = "Fixture journal", authors = list(list(name = "Fixture, Author")),
         abstract = abstract,
         s2FieldsOfStudy = list(list(category = "Political Science")),
         references = list(list(paperId = sprintf("%040d", 1L))),
         citationStyles = list(bibtex = sprintf("@article{fixture%d, title={%s}, year={%d}}", i, title, 2020L + i)))
  })
}

zeus_fixture_search <- function(url, query, body) {
  papers <- zeus_fixture_papers()
  if (endsWith(url, "/snippet/search")) return(list(data = list()))
  if (endsWith(url, "/recommendations/v1/papers")) return(list(recommendedPapers = papers))
  if (endsWith(url, "/paper/batch"))
    return(Filter(function(p) p$paperId %in% unlist(body$ids), papers))
  if (grepl("/paper/search", url, fixed = TRUE)) return(list(data = papers, total = length(papers)))
  stop("No fixture for Semantic Scholar request: ", url)
}

zeus_fixture_llm <- function(prompt, schema) {
  fields <- names(schema$properties)
  if ("synonyms" %in% fields) return(list(synonyms = c("affective polarization", "partisan dislike")))
  if ("predictor" %in% fields) return(list(
    predictor = "social contact", predictor_definition = "Social contact across partisan groups.",
    predictor_terms = c("social contact", "partisan contact"), predictor_markers = c("contact", "partisan"),
    mechanism_terms = c("social contact", "contact theory"), mechanism_context = c("survey", "partisan"),
    opposite_terms = c("social isolation"), domain_words = c("survey", "partisan"),
    free_text_fields = c("Political Science")
  ))
  if ("adjacent_outcome_terms" %in% fields) return(list(
    adjacent_outcome_terms = c("affective polarization", "partisan trust"),
    snippet_queries = character(), design_terms = c("experiment", "random")))
  if ("papers" %in% fields) {
    lines <- grep("^paperId: ", strsplit(prompt, "\n", fixed = TRUE)[[1]], value = TRUE)
    ids <- sub("^paperId: ", "", lines)
    return(list(papers = data.frame(
      paperId = ids, predictor_as_studied = "Social contact", outcome_as_studied = "Affective polarization",
      key_finding = "Contact reduces affective polarization.", context = "Fixture survey",
      note = "Synthetic evidence", relevance = "direct", predictor_match = "close",
      outcome_match = "close", design = "survey experiment", causal_identification = "randomized",
      direction = "reduces outcome"
    )))
  }
  if ("discussion_markdown" %in% fields) return(list(
    discussion_markdown = if (grepl("[S1]", prompt, fixed = TRUE)) "Synthetic evidence from [S1]." else "No studies were found."))
  stop("No fixture for the requested model response schema")
}


zeus_v2 <- function() identical(Sys.getenv("ZEUS_LITERATURE_V2"), "1")
zeus_v2_request <- function(kind, payload) zeus_note_request(kind, payload, hard_stop = TRUE)

zeus_save_bibtex <- function(df, file) {
  ids <- unique(na.omit(df$paperId))
  s2_ids <- ids[!startsWith(ids, "OpenAlex:")]
  records <- unlist(map(split(s2_ids, ceiling(seq_along(s2_ids) / 500)), function(chunk)
    s2_request(paste0(S2_GRAPH, "/paper/batch"), list(fields = "paperId,citationStyles,externalIds"),
               body = list(ids = as.list(chunk)))), recursive = FALSE)
  records <- compact(records %||% list())
  by_id <- setNames(records, map_chr(records, ~ .x$paperId %||% ""))
  sources <- lapply(ids, function(id) {
    paper <- by_id[[id]]
    doi <- if ("doi" %in% names(df)) df$doi[match(id, df$paperId)] else NULL
    local_key <- if ("key" %in% names(df)) df$key[match(id, df$paperId)] else NULL
    list(paper_id = id, doi = paper$externalIds$DOI %||% doi, local_key = local_key,
         bibtex = paper$citationStyles$bibtex)
  })
  writeLines(vapply(Filter(function(src) !is.null(src$bibtex), sources),
                    function(src) src$bibtex, character(1)), file)
  write_json(sources, file.path(dirname(file), "citation_sources.json"), auto_unbox = TRUE, null = "null")
  invisible(file)
}
