# Memory map: a store of checked literature that any module can read from and write to.
#
# A memory map is a folder (memory_maps/<name>/):
#
#   evidence.json   the built map: a header (domain, claims, designs) and one checked row per paper
#   added.jsonl     rows that modules added later, one per line (same fields as a row)
#   notes.jsonl     what modules remember about their own work (ideas, results, reviews), one per line
#
# Reading:
#   list_memory_maps("memory_maps")                        # the maps in a folder
#   which_map("memory_maps", study = "study.yaml")         # the map that covers a topic, and how well
#   find_evidence(map, question = "...")                   # the rows closest to a question, study or idea
#   recall(map, "correcting misperceptions", kind = "idea")   # the notes closest to a text
# Writing (appends one line per record; evidence.json is never rewritten):
#   add_evidence(map, rows, source = "my_module")          # papers; a paper already in the map is skipped
#   remember(map, "idea", text, source = "idea_review", grade = 0)   # a note of any kind
#
# No step of the pipeline calls these functions (a test keeps it that way). The literature component
# (literature.R) reads maps through them. The Python package has the same functions with the same
# answers (python/src/zeus/memory_map.py); keep the two in step.

MM_ROLES <- c(support = "supports", threat = "already tests", contradict = "goes against",
               background = "is context for")
# how much each field of a row counts when rows are matched to the topic
MM_FIELDS <- c(title = 2, finding = 2, mechanism = 1, measures = 1, effect = 1, limitation_or_gap = 1,
                data = 1, design = 1, quote = 1)
MM_K1 <- 1.2; MM_B <- 0.75                 # BM25
MM_COVERED <- 0.7; MM_PARTLY <- 0.4        # coverage at or above: "covered", "partly"; below: "not covered"
MM_GOAL_WORDS <- c(decrease = "decrease reduce lower weaken mitigate",
                    increase = "increase raise boost strengthen improve")
MM_ROW_COLUMNS <- c("part", "ref", "score", "cited", "role", "claims", "design", "year", "short", "title",
                     "venue", "doi", "finding", "effect", "limitation_or_gap", "cite")
MM_STOPWORDS <- strsplit(paste(
  "a about above after again against all also am among an and any are as at be because been before",
  "being below between both but by can could did do does doing down during each either et few for",
  "from further had has have having he her here hers him his how however i if in into is it its",
  "itself just less may me might more most must my no nor not now of off often on once one only or",
  "other our out over own per same shall she should so some such than that the their theirs them then",
  "there therefore these they this those through thus to too toward towards two under until up upon",
  "us very via was we were what when where whether which while who whom whose why will with within",
  "without would you your yours",
  "al article articles author authors finding findings find finds found paper papers result results",
  "show shows showed shown study studies suggest suggests suggested examine examines examined",
  "investigate investigates investigated using use used uses based new well many much likely effect",
  "effects"), " ", fixed = TRUE)[[1]]

# --- words ---------------------------------------------------------------------------------------

# Any field of a row or a study as text; nothing and NA are empty.
mm_txt <- function(x) {
  x <- unlist(x)
  x <- x[!is.na(x)]
  if (!length(x)) return("")
  paste(as.character(x), collapse = " ")
}

mm_trim <- function(x) trimws(mm_txt(x))

# A crude stem: plural, -ing, -ed, -ly and a final e are cut, then the first six letters are kept.
mm_stem <- function(w) {
  n <- nchar(w)
  ies <- n > 4 & endsWith(w, "ies")
  es <- !ies & n > 4 & (endsWith(w, "sses") | endsWith(w, "xes") | endsWith(w, "zes") |
                         endsWith(w, "ches") | endsWith(w, "shes"))
  s <- !ies & !es & n > 4 & endsWith(w, "s") & !endsWith(w, "ss") & !endsWith(w, "us") & !endsWith(w, "is")
  w <- ifelse(ies, paste0(substr(w, 1, n - 3), "y"), ifelse(es, substr(w, 1, n - 2), ifelse(s, substr(w, 1, n - 1), w)))
  n <- nchar(w)
  ing <- n > 5 & endsWith(w, "ing")
  ed <- !ing & n > 4 & endsWith(w, "ed")
  ly <- !ing & !ed & n > 5 & endsWith(w, "ly")
  w <- ifelse(ing, substr(w, 1, n - 3), ifelse(ed | ly, substr(w, 1, n - 2), w))
  n <- nchar(w)
  w <- ifelse(n > 4 & endsWith(w, "e"), substr(w, 1, n - 1), w)
  substr(w, 1, 6)
}

# The stems of a text's words (ASCII letters only), without stopwords. Same in Python.
mm_tokens <- function(text) {
  x <- chartr("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz", mm_txt(text))
  w <- regmatches(x, gregexpr("[a-z]+", x, useBytes = TRUE))[[1]]
  w <- w[nchar(w) > 1 & !(w %in% MM_STOPWORDS)]
  if (!length(w)) return(character())
  mm_stem(w)
}

# --- the map -------------------------------------------------------------------------------------

#' What is wrong with a memory map; an empty character vector means it can be used.
check_memory_map <- function(doc) {
  if (!is.list(doc) || !is.list(doc[["evidence"]]) || !length(doc[["evidence"]])) return("no 'evidence' list")
  claims <- names(doc[["claims"]])
  bad <- character(); seen <- character()
  for (i in seq_along(doc[["evidence"]])) {
    r <- doc[["evidence"]][[i]]
    ref <- if (is.list(r)) mm_txt(r[["ref"]]) else ""
    where <- if (nzchar(ref)) ref else paste("row", i)
    if (!grepl("^E[0-9]+$", ref)) { bad <- c(bad, paste0(where, ": ref must look like E12")); next }
    if (ref %in% seen) bad <- c(bad, paste0(where, ": ref used twice"))
    seen <- c(seen, ref)
    if (!nzchar(mm_trim(r[["finding"]]))) bad <- c(bad, paste0(where, ": no finding"))
    if (!nzchar(mm_trim(r[["title"]]))) bad <- c(bad, paste0(where, ": no title"))
    if (!(mm_txt(r[["role"]]) %in% names(MM_ROLES)))
      bad <- c(bad, paste0(where, ": role must be one of ", paste(names(MM_ROLES), collapse = ", ")))
    unknown <- setdiff(unlist(r[["claims"]]), claims)
    if (length(unknown)) bad <- c(bad, paste0(where, ": claims not in the map: ", paste(unknown, collapse = ", ")))
  }
  bad
}

#' Read a memory map: a folder with evidence.json, or that file. Stops if it cannot be used.
load_memory_map <- function(path) {
  f <- if (dir.exists(path)) file.path(path, "evidence.json") else path
  if (!file.exists(f) || dir.exists(f)) stop("no memory map at ", path, " (a map is a folder with evidence.json)")
  doc <- jsonlite::fromJSON(f, simplifyVector = FALSE)
  if (is.list(doc) && is.list(doc[["evidence"]]))                       # rows that modules added
    doc[["evidence"]] <- c(doc[["evidence"]], mm_read_lines(file.path(dirname(f), "added.jsonl")))
  bad <- check_memory_map(doc)
  if (length(bad)) {
    more <- if (length(bad) > 5) sprintf(" (and %d more)", length(bad) - 5) else ""
    stop(f, " is not a usable memory map: ", paste(utils::head(bad, 5), collapse = "; "), more)
  }
  doc[["path"]] <- dirname(normalizePath(f))
  doc[["name"]] <- basename(doc[["path"]])
  doc
}

# The map at this path, or the maps in this folder of maps (by name).
mm_map_paths <- function(path) {
  if ((file.exists(path) && !dir.exists(path)) || file.exists(file.path(path, "evidence.json"))) return(path)
  if (!dir.exists(path)) return(character())
  d <- list.dirs(path, full.names = FALSE, recursive = FALSE)
  d <- sort(d[file.exists(file.path(path, d, "evidence.json"))], method = "radix")
  file.path(path, d)
}

#' The memory maps in a folder: name, domain, number of papers, when built.
list_memory_maps <- function(path = "memory_maps") {
  rows <- lapply(mm_map_paths(path), function(p) {
    doc <- load_memory_map(p)
    data.frame(name = doc[["name"]], domain = mm_txt(doc[["domain"]]), papers = length(doc[["evidence"]]),
               built = mm_txt(doc[["built"]]), path = p, stringsAsFactors = FALSE)
  })
  if (!length(rows)) return(data.frame(name = character(), domain = character(), papers = integer(),
                                       built = character(), path = character(), stringsAsFactors = FALSE))
  do.call(rbind, rows)
}

# --- matching rows to a topic ----------------------------------------------------------------------

mm_index <- function(rows, fields = MM_FIELDS) {
  tf <- lapply(rows, function(r) {
    toks <- character(); w <- numeric()
    for (f in names(fields)) {
      t <- mm_tokens(r[[f]])
      toks <- c(toks, t); w <- c(w, rep(fields[[f]], length(t)))
    }
    if (!length(toks)) return(numeric())
    vapply(split(w, toks), sum, 0)
  })
  df <- c(table(unlist(lapply(tf, names))))
  dl <- vapply(tf, sum, 0)
  list(tf = tf, df = df, dl = dl, avgdl = if (length(dl)) sum(dl) / length(dl) else 0, n = length(rows))
}

mm_df <- function(ix, t) {
  d <- ix$df[t]
  d[is.na(d)] <- 0
  unname(d)
}

mm_idf <- function(n, df) log(1 + (n - df + 0.5) / (df + 0.5))

# BM25 score of every row for weighted query terms (terms taken in sorted order, as in Python).
mm_scores <- function(ix, terms) {
  ts <- sort(names(terms), method = "radix")
  if (!length(ts)) return(rep(0, ix$n))
  w <- unname(terms[ts]); idf <- mm_idf(ix$n, mm_df(ix, ts))
  vapply(seq_len(ix$n), function(i) {
    f <- unname(ix$tf[[i]][ts])
    hit <- !is.na(f)
    if (!any(hit)) return(0)
    f <- f[hit]
    part <- w[hit] * idf[hit] * f * (MM_K1 + 1) / (f + MM_K1 * (1 - MM_B + MM_B * ix$dl[i] / ix$avgdl))
    round(Reduce(`+`, part, 0), 6)        # added one by one, as Python does, so both give the same number
  }, 0)
}

# Share of the topic's words, weighted by how telling they are, that the map knows. A word counts
# as known when it occurs in at least 3 rows (2 in maps under 150 rows, 1 under 50). NULL if there
# are no topic words.
mm_coverage <- function(ix, terms) {
  ts <- sort(names(terms), method = "radix")
  if (!length(ts)) return(NULL)
  min_df <- if (ix$n < 50) 1 else if (ix$n < 150) 2 else 3
  df <- mm_df(ix, ts)
  w <- unname(terms[ts]) * mm_idf(ix$n, df)
  total <- Reduce(`+`, w, 0)
  known <- Reduce(`+`, w[df >= min_df], 0)
  if (total > 0) round(known / total, 4) else NULL
}

mm_usable_rows <- function(doc, min_relevance) {
  Filter(function(r) (if (is.null(r[["relevance"]])) 3 else r[["relevance"]]) >= min_relevance, doc[["evidence"]])
}

mm_add_terms <- function(terms, text, weight) {
  for (t in unique(mm_tokens(text))) if (is.na(terms[t]) || terms[[t]] < weight) terms[[t]] <- weight
  terms
}

mm_read_study <- function(study) {
  if (is.null(study)) return(list())
  s <- if (is.list(study)) study else yaml::read_yaml(study)
  if (!nzchar(mm_trim(s[["dv_name"]]))) stop("the study needs a dv_name")
  s
}

# An idea as text: a string as it is, or the fields of a row of ideas.csv (or of any list).
mm_idea_text <- function(idea) {
  if (is.null(idea)) return("")
  if (is.list(idea)) {
    parts <- character()
    for (k in c("title", "intuition", "mechanism", "description", "design")) {
      v <- mm_trim(idea[[k]])
      if (nzchar(v)) parts <- c(parts, paste0(toupper(substr(k, 1, 1)), substr(k, 2, nchar(k)), ": ", v))
    }
    return(paste(parts, collapse = "\n"))
  }
  trimws(paste(as.character(idea), collapse = "\n"))
}

# The topic as shown to the reader, and the weighted words used to match rows and to judge coverage.
mm_topic <- function(question, study, idea) {
  s <- mm_read_study(study)
  q <- mm_trim(question)
  idea_txt <- mm_idea_text(idea)
  if (!nzchar(q) && !length(s) && !nzchar(idea_txt)) stop("give a question, a study or an idea")
  dv <- mm_trim(s[["dv_name"]])
  goal <- tolower(mm_trim(s[["goal"]]))
  has_goal <- goal %in% names(MM_GOAL_WORDS)
  definition <- mm_trim(s[["concept_definition"]])
  item <- mm_trim(s[["survey_question"]])
  asked <- q
  if (!nzchar(q) && nzchar(dv))
    asked <- paste0("Which treatments, messages or interventions ", if (has_goal) goal else "change", " ", dv,
                    ", and what did the studies that tested them find?")
  lines <- character()
  if (nzchar(asked) && (nzchar(q) || !nzchar(idea_txt)))        # an idea is its own question
    lines <- c(lines, paste0("Question: ", asked))
  if (nzchar(dv)) lines <- c(lines, paste0("Dependent variable: ", dv,
                                           if (has_goal) paste0(" (the study wants to ", goal, " it)") else ""))
  if (nzchar(definition)) lines <- c(lines, paste0("Definition: ", definition))
  if (nzchar(item)) lines <- c(lines, paste0("Survey question: ", item))
  topic_terms <- numeric()                     # judged for coverage: the topic in the caller's own words
  topic_terms <- mm_add_terms(topic_terms, q, 1.0)
  topic_terms <- mm_add_terms(topic_terms, dv, 1.0)
  topic_terms <- mm_add_terms(topic_terms, definition, 0.5)
  terms <- topic_terms                         # used to match rows: the topic plus what sharpens it
  terms <- mm_add_terms(terms, asked, 1.0)
  terms <- mm_add_terms(terms, idea_txt, 1.0)
  terms <- mm_add_terms(terms, if (has_goal) MM_GOAL_WORDS[[goal]] else "", 0.5)
  terms <- mm_add_terms(terms, item, 0.5)
  name <- if (nzchar(idea_txt)) substr(sub("^Title:\\s*", "", strsplit(idea_txt, "\n", fixed = TRUE)[[1]][1]), 1, 120) else ""
  title <- if (nzchar(name)) name else if (nzchar(q)) q else dv
  list(title = title, lines = lines, idea = idea_txt, question = q, dv = dv, asked = asked, terms = terms,
       topic_terms = topic_terms)
}

mm_num <- function(x) {
  v <- suppressWarnings(as.numeric(if (is.null(x)) NA else x[[1]]))
  if (is.na(v)) 0 else v
}

# The rows closest to the topic, best first: a list of rows and their scores.
mm_pick <- function(rows, scores, max_rows) {
  idx <- which(scores > 0)
  idx <- utils::head(idx[order(-scores[idx], idx)], max_rows)
  list(rows = rows[idx], scores = scores[idx])
}

#' The rows of one map closest to a question, a study or an idea, best first, with their score.
find_evidence <- function(memory_map, question = NULL, study = NULL, idea = NULL, max_rows = 40, min_relevance = 2) {
  doc <- if (is.list(memory_map)) memory_map else load_memory_map(memory_map)
  topic <- mm_topic(question, study, idea)
  rows <- mm_usable_rows(doc, min_relevance)
  picked <- mm_pick(rows, mm_scores(mm_index(rows), topic$terms), max_rows)
  mm_rows_table(list(list(key = "evidence", picked = picked)), character())
}

mm_rows_table <- function(parts, cited) {
  out <- list()
  for (part in parts) {
    for (i in seq_along(part$picked$rows)) {
      r <- part$picked$rows[[i]]
      row <- lapply(stats::setNames(MM_ROW_COLUMNS, MM_ROW_COLUMNS), function(k) mm_txt(r[[k]]))
      row$part <- part$key
      row$score <- part$picked$scores[i]
      row$cited <- paste(part$key, r[["ref"]]) %in% cited
      row$year <- if (is.null(r[["year"]])) NA_integer_ else as.integer(r[["year"]])
      row$claims <- paste(unlist(r[["claims"]]), collapse = " ")
      out[[length(out) + 1]] <- as.data.frame(row, stringsAsFactors = FALSE)
    }
  }
  if (!length(out)) {
    empty <- as.data.frame(stats::setNames(replicate(length(MM_ROW_COLUMNS), character(), simplify = FALSE),
                                           MM_ROW_COLUMNS), stringsAsFactors = FALSE)
    return(empty)
  }
  do.call(rbind, out)
}

mm_covered <- function(coverage) {
  if (is.null(coverage)) NULL else if (coverage >= MM_COVERED) "covered" else if (coverage >= MM_PARTLY) "partly" else "not covered"
}

# Of one map or a folder of maps, the one that knows the topic's words best, with its index.
mm_best_map <- function(memory_map, topic, min_relevance) {
  paths <- mm_map_paths(memory_map)
  if (!length(paths)) stop("no memory map at ", memory_map, " (a map is a folder with evidence.json)")
  best <- NULL; compared <- list()
  for (p in paths) {
    doc <- load_memory_map(p)
    rows <- mm_usable_rows(doc, min_relevance)
    ix <- mm_index(rows)
    cov <- mm_coverage(ix, topic$topic_terms)
    rank <- cov %||% mm_coverage(ix, topic$terms)
    compared[[doc[["name"]]]] <- rank
    if (is.null(best) || (rank %||% 0) > (best$rank %||% 0)) best <- list(doc = doc, rows = rows, ix = ix, coverage = cov, rank = rank)
  }
  best["covered"] <- list(mm_covered(best$coverage))
  best$compared <- compared
  best$n_maps <- length(paths)
  best
}

#' The map that covers a question, a study or an idea best, and how well.
#'
#' Coverage is the share of the topic's words that the map's papers use, weighted by how telling
#' each word is: "covered" from 0.7, "partly" from 0.4, else "not covered". It is judged from the
#' question or the study; with an idea alone it is NULL.
which_map <- function(memory_map = "memory_maps", question = NULL, study = NULL, idea = NULL, min_relevance = 2) {
  best <- mm_best_map(memory_map, mm_topic(question, study, idea), min_relevance)
  list(map = best$doc[["name"]], path = best$doc[["path"]], coverage = best$coverage, covered = best$covered,
       compared = best$compared)
}

# --- writing ---------------------------------------------------------------------------------------

mm_map_dir <- function(memory_map) {
  d <- if (dir.exists(memory_map)) memory_map else dirname(memory_map)
  if (!file.exists(file.path(d, "evidence.json")))
    stop("no memory map at ", memory_map, " (writing needs one map: a folder with evidence.json)")
  d
}

# One writer at a time per map: a .lock folder (making a folder either works or fails, on any system).
mm_lock <- function(d, wait = 30, stale = 120) {
  lock <- file.path(d, ".lock")
  start <- Sys.time()
  repeat {
    if (dir.create(lock, showWarnings = FALSE)) return(lock)
    age <- as.numeric(difftime(Sys.time(), file.info(lock)$mtime, units = "secs"))
    if (!is.na(age) && age > stale) {            # left behind by a writer that died
      unlink(lock, recursive = TRUE)
      next
    }
    if (as.numeric(difftime(Sys.time(), start, units = "secs")) > wait) stop(lock, " is held by another writer")
    Sys.sleep(0.1)
  }
}

mm_now <- function() format(Sys.time(), "%Y-%m-%dT%H:%M:%SZ", tz = "UTC")

mm_read_lines <- function(path) {
  if (!file.exists(path)) return(list())
  lines <- readLines(path, encoding = "UTF-8", warn = FALSE)
  out <- list()
  for (n in seq_along(lines)) {
    if (!nzchar(trimws(lines[n]))) next
    rec <- tryCatch(jsonlite::fromJSON(lines[n], simplifyVector = FALSE), error = function(e) NULL)
    if (is.null(rec)) stop(path, ", line ", n, ": not JSON")
    out[[length(out) + 1]] <- rec
  }
  out
}

mm_append <- function(path, records) {
  con <- file(path, open = "ab")
  on.exit(close(con))
  for (r in records)
    writeLines(enc2utf8(as.character(jsonlite::toJSON(r, auto_unbox = TRUE, null = "null", digits = NA))), con, useBytes = TRUE)
}

mm_lower <- function(x) chartr("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz", x)

mm_doi <- function(x) sub("^(https?://(dx\\.)?doi\\.org/|doi:)", "", mm_lower(mm_trim(x)))

mm_title_key <- function(x) {
  x <- mm_lower(mm_txt(x))
  paste(regmatches(x, gregexpr("[a-z0-9]+", x, useBytes = TRUE))[[1]], collapse = " ")
}

#' Add papers to one map. Returns list(added = refs, skipped = list of list(title, reason)).
#'
#' A row needs a title and a finding; role is "background" unless given, and claims must be claims
#' of the map. The ref (E<next number>) is given here. A paper whose DOI or title is already in
#' the map is skipped. The rows are appended to added.jsonl with who added them and when; if any
#' row is not usable, nothing is written.
#' @param memory_map one map: a folder with evidence.json
#' @param rows one row (a named list) or a list of rows
#' @param source who adds the rows
add_evidence <- function(memory_map, rows, source) {
  source <- mm_trim(source)
  if (!nzchar(source)) stop("say who adds the rows (source)")
  if (!is.null(names(rows))) rows <- list(rows)
  d <- mm_map_dir(memory_map)
  lock <- mm_lock(d)
  on.exit(unlink(lock, recursive = TRUE))
  doc <- load_memory_map(d)
  dois <- setdiff(vapply(doc[["evidence"]], function(r) mm_doi(r[["doi"]]), ""), "")
  titles <- setdiff(vapply(doc[["evidence"]], function(r) mm_title_key(r[["title"]]), ""), "")
  n <- max(vapply(doc[["evidence"]], function(r) as.integer(substring(r[["ref"]], 2)), 0L))
  new <- list(); skipped <- list(); now <- mm_now()
  for (i in seq_along(rows)) {
    r <- as.list(rows[[i]])
    doi <- mm_doi(r[["doi"]]); key <- mm_title_key(r[["title"]])
    if ((nzchar(doi) && doi %in% dois) || (nzchar(key) && key %in% titles)) {
      title <- mm_trim(r[["title"]])
      skipped[[length(skipped) + 1]] <- list(title = if (nzchar(title)) title else paste("row", i), reason = "already in the map")
      next
    }
    n <- n + 1L
    r[["ref"]] <- paste0("E", n)
    if (is.null(r[["role"]])) r[["role"]] <- "background"
    for (k in c("claims", "sections")) r[[k]] <- as.list(unlist(r[[k]]))
    r[["added"]] <- now
    r[["added_by"]] <- source
    dois <- c(dois, doi); titles <- c(titles, key)
    new[[length(new) + 1]] <- r
  }
  if (length(new)) {
    merged <- doc
    merged[["evidence"]] <- c(doc[["evidence"]], new)
    bad <- check_memory_map(merged)
    if (length(bad)) stop("rows not added: ", paste(utils::head(bad, 5), collapse = "; "))
    mm_append(file.path(d, "added.jsonl"), new)
  }
  list(added = vapply(new, function(r) r[["ref"]], ""), skipped = skipped)
}

#' Write a note into one map: something a module wants later runs to know. Returns the note.
#'
#' @param kind what it is ("idea", "result", "review", ...: lower-case letters, digits, _)
#' @param text what recall() matches on
#' @param source who wrote it
#' @param ... any other fields, kept as given (study_id = "...", grade = 0, status = "rejected");
#'   refs = c("E12") must be rows of the map
remember <- function(memory_map, kind, text, source, ...) {
  fields <- list(...)
  kind <- mm_trim(kind); text <- mm_trim(text); source <- mm_trim(source)
  if (!grepl("^[a-z][a-z0-9_]*$", kind)) stop("kind must be a short lower-case word, like idea or result")
  if (!nzchar(text) || !nzchar(source)) stop("a note needs a text and a source")
  taken <- intersect(c("id", "kind", "text", "source", "time"), names(fields))
  if (length(taken)) stop("these fields are set by remember(): ", paste(taken, collapse = ", "))
  d <- mm_map_dir(memory_map)
  lock <- mm_lock(d)
  on.exit(unlink(lock, recursive = TRUE))
  if ("refs" %in% names(fields)) {
    fields[["refs"]] <- as.list(unlist(fields[["refs"]]))
    known <- vapply(load_memory_map(d)[["evidence"]], function(r) r[["ref"]], "")
    unknown <- setdiff(unlist(fields[["refs"]]), known)
    if (length(unknown)) stop("refs not in the map: ", paste(unknown, collapse = ", "))
  }
  notes <- mm_read_lines(file.path(d, "notes.jsonl"))
  n <- max(c(0L, vapply(notes, function(x) as.integer(substring(x[["id"]], 2)), 0L))) + 1L
  note <- c(list(id = paste0("N", n), kind = kind, time = mm_now(), source = source, text = text), fields)
  mm_append(file.path(d, "notes.jsonl"), list(note))
  note
}

mm_same <- function(a, b) {
  if (is.numeric(a) && is.numeric(b) && length(a) == 1 && length(b) == 1) return(a == b)
  identical(a, b)
}

#' The notes of one map: those closest to a text (best first), or the newest first.
#'
#' @param query a text or an idea (as for find_evidence)
#' @param kind one kind or several
#' @param ... keeps only the notes with that field equal to the value (study_id = "...")
#' @return a data frame: id, kind, time, source, score, text, fields (the note's other fields)
recall <- function(memory_map, query = NULL, kind = NULL, max_rows = 20, ...) {
  where <- list(...)
  notes <- mm_read_lines(file.path(mm_map_dir(memory_map), "notes.jsonl"))
  keep <- vapply(notes, function(x) {
    (is.null(kind) || (x[["kind"]] %||% "") %in% kind) &&
      all(vapply(names(where), function(k) mm_same(x[[k]], where[[k]]), TRUE))
  }, TRUE)
  notes <- notes[keep]
  q <- mm_idea_text(query)
  if (nzchar(q)) {
    picked <- mm_pick(notes, mm_scores(mm_index(notes, c(text = 1)), mm_add_terms(numeric(), q, 1.0)), max_rows)
  } else {
    idx <- utils::head(rev(seq_along(notes)), max_rows)
    picked <- list(rows = notes[idx], scores = rep(NA_real_, length(idx)))
  }
  core <- c("id", "kind", "time", "source", "text")
  get <- function(k) vapply(picked$rows, function(x) mm_txt(x[[k]]), "")
  out <- data.frame(id = get("id"), kind = get("kind"), time = get("time"), source = get("source"),
                    score = as.numeric(picked$scores), text = get("text"), stringsAsFactors = FALSE)
  out$fields <- lapply(picked$rows, function(x) x[setdiff(names(x), core)])
  out
}
