# Literature review from a memory map: a separate component that no step of the pipeline calls.
#
# A memory map is a folder with evidence.json: one checked row per published paper (its finding,
# mechanism, design, data, measures, effect, the limitation it states, how it stands to the map's
# claims, and a quote found in its text). literature_review() answers with a review in which every
# statement cites its rows as [E12]. What you give it decides the kind of review:
#
#   literature_review(study = "study.yaml")                # the dependent variable: its full
#                                                          # review, to read before ideas are drafted
#   literature_review(study = "study.yaml", idea = idea)   # one idea, in short: its predictor, how it moves
#                                                          # the dependent variable, the experiments so far
#   literature_review("Does contact reduce animosity?")    # a question: the entries closest to it
#
# Without a model the answer is the evidence digest: the papers' own findings, grouped. With
# model = "tk-qwen" (any Zeus model name) the model writes prose from those rows only; the ids and
# numbers it uses are checked against the map, and the reference list is added from the map, never
# by the model.
#
# On purpose this is not a step: steps.R and pipeline.R do not call it, and it reads and writes no
# file of a run (a test keeps it that way). The Python package has the same function with the same
# arguments and the same answer (python/src/zeus/literature.py); keep the two in step.

LIT_ROLES <- c(support = "supports", threat = "already tests", contradict = "goes against",
               background = "is context for")
# how much each field of a row counts when rows are matched to the topic
LIT_FIELDS <- c(title = 2, finding = 2, mechanism = 1, measures = 1, effect = 1, limitation_or_gap = 1,
                data = 1, design = 1, quote = 1)
LIT_K1 <- 1.2; LIT_B <- 0.75                 # BM25
LIT_COVERED <- 0.7; LIT_PARTLY <- 0.4        # coverage at or above: "covered", "partly"; below: "not covered"
LIT_GOAL_WORDS <- c(decrease = "decrease reduce lower weaken mitigate",
                    increase = "increase raise boost strengthen improve")
LIT_ROW_COLUMNS <- c("part", "ref", "score", "cited", "role", "claims", "design", "year", "short", "title",
                     "venue", "doi", "finding", "effect", "limitation_or_gap", "cite")
LIT_STOPWORDS <- strsplit(paste(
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
lit_txt <- function(x) {
  x <- unlist(x)
  x <- x[!is.na(x)]
  if (!length(x)) return("")
  paste(as.character(x), collapse = " ")
}

lit_trim <- function(x) trimws(lit_txt(x))

# A crude stem: plural, -ing, -ed, -ly and a final e are cut, then the first six letters are kept.
lit_stem <- function(w) {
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
lit_tokens <- function(text) {
  x <- chartr("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz", lit_txt(text))
  w <- regmatches(x, gregexpr("[a-z]+", x, useBytes = TRUE))[[1]]
  w <- w[nchar(w) > 1 & !(w %in% LIT_STOPWORDS)]
  if (!length(w)) return(character())
  lit_stem(w)
}

# --- the map -------------------------------------------------------------------------------------

#' What is wrong with a memory map; an empty character vector means it can be used.
check_memory_map <- function(doc) {
  if (!is.list(doc) || !is.list(doc[["evidence"]]) || !length(doc[["evidence"]])) return("no 'evidence' list")
  claims <- names(doc[["claims"]])
  bad <- character(); seen <- character()
  for (i in seq_along(doc[["evidence"]])) {
    r <- doc[["evidence"]][[i]]
    ref <- if (is.list(r)) lit_txt(r[["ref"]]) else ""
    where <- if (nzchar(ref)) ref else paste("row", i)
    if (!grepl("^E[0-9]+$", ref)) { bad <- c(bad, paste0(where, ": ref must look like E12")); next }
    if (ref %in% seen) bad <- c(bad, paste0(where, ": ref used twice"))
    seen <- c(seen, ref)
    if (!nzchar(lit_trim(r[["finding"]]))) bad <- c(bad, paste0(where, ": no finding"))
    if (!nzchar(lit_trim(r[["title"]]))) bad <- c(bad, paste0(where, ": no title"))
    if (!(lit_txt(r[["role"]]) %in% names(LIT_ROLES)))
      bad <- c(bad, paste0(where, ": role must be one of ", paste(names(LIT_ROLES), collapse = ", ")))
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
  bad <- check_memory_map(doc)
  if (length(bad)) {
    more <- if (length(bad) > 5) sprintf(" (and %d more)", length(bad) - 5) else ""
    stop(f, " is not a usable memory map: ", paste(utils::head(bad, 5), collapse = "; "), more)
  }
  doc[["name"]] <- basename(dirname(normalizePath(f)))
  doc
}

# The map at this path, or the maps in this folder of maps (by name).
lit_map_paths <- function(path) {
  if ((file.exists(path) && !dir.exists(path)) || file.exists(file.path(path, "evidence.json"))) return(path)
  if (!dir.exists(path)) return(character())
  d <- list.dirs(path, full.names = FALSE, recursive = FALSE)
  d <- sort(d[file.exists(file.path(path, d, "evidence.json"))], method = "radix")
  file.path(path, d)
}

#' The memory maps in a folder: name, domain, number of papers, when built.
list_memory_maps <- function(path = "memory_maps") {
  rows <- lapply(lit_map_paths(path), function(p) {
    doc <- load_memory_map(p)
    data.frame(name = doc[["name"]], domain = lit_txt(doc[["domain"]]), papers = length(doc[["evidence"]]),
               built = lit_txt(doc[["built"]]), path = p, stringsAsFactors = FALSE)
  })
  if (!length(rows)) return(data.frame(name = character(), domain = character(), papers = integer(),
                                       built = character(), path = character(), stringsAsFactors = FALSE))
  do.call(rbind, rows)
}

# --- matching rows to a topic ----------------------------------------------------------------------

lit_index <- function(rows) {
  tf <- lapply(rows, function(r) {
    toks <- character(); w <- numeric()
    for (f in names(LIT_FIELDS)) {
      t <- lit_tokens(r[[f]])
      toks <- c(toks, t); w <- c(w, rep(LIT_FIELDS[[f]], length(t)))
    }
    if (!length(toks)) return(numeric())
    vapply(split(w, toks), sum, 0)
  })
  df <- c(table(unlist(lapply(tf, names))))
  dl <- vapply(tf, sum, 0)
  list(tf = tf, df = df, dl = dl, avgdl = if (length(dl)) sum(dl) / length(dl) else 0, n = length(rows))
}

lit_df <- function(ix, t) {
  d <- ix$df[t]
  d[is.na(d)] <- 0
  unname(d)
}

lit_idf <- function(n, df) log(1 + (n - df + 0.5) / (df + 0.5))

# BM25 score of every row for weighted query terms (terms taken in sorted order, as in Python).
lit_scores <- function(ix, terms) {
  ts <- sort(names(terms), method = "radix")
  if (!length(ts)) return(rep(0, ix$n))
  w <- unname(terms[ts]); idf <- lit_idf(ix$n, lit_df(ix, ts))
  vapply(seq_len(ix$n), function(i) {
    f <- unname(ix$tf[[i]][ts])
    hit <- !is.na(f)
    if (!any(hit)) return(0)
    f <- f[hit]
    part <- w[hit] * idf[hit] * f * (LIT_K1 + 1) / (f + LIT_K1 * (1 - LIT_B + LIT_B * ix$dl[i] / ix$avgdl))
    round(Reduce(`+`, part, 0), 6)        # added one by one, as Python does, so both give the same number
  }, 0)
}

# Share of the topic's words, weighted by how telling they are, that the map knows. A word counts
# as known when it occurs in at least 3 rows (2 in maps under 150 rows, 1 under 50). NULL if there
# are no topic words.
lit_coverage <- function(ix, terms) {
  ts <- sort(names(terms), method = "radix")
  if (!length(ts)) return(NULL)
  min_df <- if (ix$n < 50) 1 else if (ix$n < 150) 2 else 3
  df <- lit_df(ix, ts)
  w <- unname(terms[ts]) * lit_idf(ix$n, df)
  total <- Reduce(`+`, w, 0)
  known <- Reduce(`+`, w[df >= min_df], 0)
  if (total > 0) round(known / total, 4) else NULL
}

lit_usable_rows <- function(doc, min_relevance) {
  Filter(function(r) (if (is.null(r[["relevance"]])) 3 else r[["relevance"]]) >= min_relevance, doc[["evidence"]])
}

lit_add_terms <- function(terms, text, weight) {
  for (t in unique(lit_tokens(text))) if (is.na(terms[t]) || terms[[t]] < weight) terms[[t]] <- weight
  terms
}

lit_read_study <- function(study) {
  if (is.null(study)) return(list())
  s <- if (is.list(study)) study else yaml::read_yaml(study)
  if (!nzchar(lit_trim(s[["dv_name"]]))) stop("the study needs a dv_name")
  s
}

# An idea as text: a string as it is, or the fields of a row of ideas.csv (or of any list).
lit_idea_text <- function(idea) {
  if (is.null(idea)) return("")
  if (is.list(idea)) {
    parts <- character()
    for (k in c("title", "intuition", "mechanism", "description", "design")) {
      v <- lit_trim(idea[[k]])
      if (nzchar(v)) parts <- c(parts, paste0(toupper(substr(k, 1, 1)), substr(k, 2, nchar(k)), ": ", v))
    }
    return(paste(parts, collapse = "\n"))
  }
  trimws(paste(as.character(idea), collapse = "\n"))
}

# The topic as shown to the reader, and the weighted words used to match rows and to judge coverage.
lit_topic <- function(question, study, idea) {
  s <- lit_read_study(study)
  q <- lit_trim(question)
  idea_txt <- lit_idea_text(idea)
  if (!nzchar(q) && !length(s) && !nzchar(idea_txt)) stop("give a question, a study or an idea")
  dv <- lit_trim(s[["dv_name"]])
  goal <- tolower(lit_trim(s[["goal"]]))
  has_goal <- goal %in% names(LIT_GOAL_WORDS)
  definition <- lit_trim(s[["concept_definition"]])
  item <- lit_trim(s[["survey_question"]])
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
  topic_terms <- lit_add_terms(topic_terms, q, 1.0)
  topic_terms <- lit_add_terms(topic_terms, dv, 1.0)
  topic_terms <- lit_add_terms(topic_terms, definition, 0.5)
  terms <- topic_terms                         # used to match rows: the topic plus what sharpens it
  terms <- lit_add_terms(terms, asked, 1.0)
  terms <- lit_add_terms(terms, idea_txt, 1.0)
  terms <- lit_add_terms(terms, if (has_goal) LIT_GOAL_WORDS[[goal]] else "", 0.5)
  terms <- lit_add_terms(terms, item, 0.5)
  name <- if (nzchar(idea_txt)) substr(sub("^Title:\\s*", "", strsplit(idea_txt, "\n", fixed = TRUE)[[1]][1]), 1, 120) else ""
  title <- if (nzchar(name)) name else if (nzchar(q)) q else dv
  list(title = title, lines = lines, idea = idea_txt, question = q, dv = dv, asked = asked, terms = terms,
       topic_terms = topic_terms)
}

lit_num <- function(x) {
  v <- suppressWarnings(as.numeric(if (is.null(x)) NA else x[[1]]))
  if (is.na(v)) 0 else v
}

# The rows closest to the topic, best first: a list of rows and their scores.
lit_pick <- function(rows, scores, max_rows) {
  idx <- which(scores > 0)
  idx <- utils::head(idx[order(-scores[idx], idx)], max_rows)
  list(rows = rows[idx], scores = scores[idx])
}

#' The rows of one map closest to a question, a study or an idea, best first, with their score.
find_evidence <- function(memory_map, question = NULL, study = NULL, idea = NULL, max_rows = 40, min_relevance = 2) {
  doc <- if (is.list(memory_map)) memory_map else load_memory_map(memory_map)
  topic <- lit_topic(question, study, idea)
  rows <- lit_usable_rows(doc, min_relevance)
  picked <- lit_pick(rows, lit_scores(lit_index(rows), topic$terms), max_rows)
  lit_rows_table(list(list(key = "evidence", picked = picked)), character())
}

# Which entries go into which part of the review. A question or an idea has one part: the entries
# closest to it. The full review of a dependent variable has a part on the treatments that were
# tested, and one part per claim of the map with that claim's most relevant and most cited entries.
lit_parts <- function(doc, rows, scores, topic, kind, max_rows, rows_per_claim) {
  closest <- lit_pick(rows, scores, max_rows)
  if (kind != "depvar")
    return(list(list(key = kind, heading = NULL, theme = NULL, group = "design", picked = closest,
                     prompt = if (kind == "idea") "literature_idea" else "literature_question")))
  parts <- list(list(key = "tested", heading = "Treatments and interventions that were tested", theme = topic$asked,
                     group = "design", picked = closest, prompt = "literature_depvar"))
  rel <- vapply(rows, function(r) lit_num(r[["relevance"]]), 0)
  cit <- vapply(rows, function(r) lit_num(r[["citations"]]), 0)
  for (c in names(doc[["claims"]])) {
    mine <- which(vapply(rows, function(r) c %in% unlist(r[["claims"]]), TRUE))
    if (!length(mine)) next
    mine <- utils::head(mine[order(-rel[mine], -cit[mine], mine)], rows_per_claim)
    title <- lit_trim(doc[["claim_titles"]][[c]])
    parts[[length(parts) + 1]] <- list(key = c, heading = if (nzchar(title)) title else paste("Claim", c),
                                       theme = lit_txt(doc[["claims"]][[c]]), group = "role",
                                       picked = list(rows = rows[mine], scores = scores[mine]), prompt = "literature_depvar")
  }
  parts
}

lit_rows_table <- function(parts, cited) {
  out <- list()
  for (part in parts) {
    for (i in seq_along(part$picked$rows)) {
      r <- part$picked$rows[[i]]
      row <- lapply(stats::setNames(LIT_ROW_COLUMNS, LIT_ROW_COLUMNS), function(k) lit_txt(r[[k]]))
      row$part <- part$key
      row$score <- part$picked$scores[i]
      row$cited <- paste(part$key, r[["ref"]]) %in% cited
      row$year <- if (is.null(r[["year"]])) NA_integer_ else as.integer(r[["year"]])
      row$claims <- paste(unlist(r[["claims"]]), collapse = " ")
      out[[length(out) + 1]] <- as.data.frame(row, stringsAsFactors = FALSE)
    }
  }
  if (!length(out)) {
    empty <- as.data.frame(stats::setNames(replicate(length(LIT_ROW_COLUMNS), character(), simplify = FALSE),
                                           LIT_ROW_COLUMNS), stringsAsFactors = FALSE)
    return(empty)
  }
  do.call(rbind, out)
}

# --- texts -----------------------------------------------------------------------------------------

lit_dot <- function(s) {
  s <- trimws(s)
  if (grepl("[.!?]$", s)) s else paste0(s, ".")
}

lit_who <- function(r) {
  short <- lit_trim(r[["short"]])
  if (nzchar(short)) short else paste0(substr(lit_txt(r[["title"]]), 1, 60), " (", lit_txt(r[["year"]]), ")")
}

lit_ref_num <- function(ref) as.integer(substring(ref, 2))

lit_design <- function(r) {
  d <- lit_trim(r[["design"]])
  if (nzchar(d)) d else "design not given"
}

lit_claims_of <- function(r) paste(unlist(r[["claims"]]), collapse = ", ")

# How an entry stands to the map's claims, in a few words.
lit_stands <- function(r) {
  if (r[["role"]] == "background") return("context")
  cl <- lit_claims_of(r)
  paste(LIT_ROLES[[r[["role"]]]], if (nzchar(cl)) cl else "the map's claims")
}

lit_cap <- function(s) paste0(toupper(substr(s, 1, 1)), substr(s, 2, nchar(s)))

lit_claims_block <- function(doc, rows) {
  lines <- character()
  for (c in names(doc[["claims"]])) {
    n <- sum(vapply(rows, function(r) c %in% unlist(r[["claims"]]), TRUE))
    if (n) lines <- c(lines, sprintf("- %s (%d %s): %s", c, n, if (n == 1) "entry" else "entries",
                                     lit_txt(doc[["claims"]][[c]])))
  }
  lines
}

# The entries as the model reads them.
lit_evidence_block <- function(rows) {
  labels <- c(design = "Design", data = "Data", finding = "Finding", mechanism = "Mechanism", measures = "Measures",
              effect = "Effect", limitation_or_gap = "Limitation or open question")
  out <- vapply(rows, function(r) {
    venue <- lit_trim(r[["venue"]])
    lines <- paste0("[", r[["ref"]], "] ", lit_who(r), ". ", lit_dot(lit_txt(r[["title"]])),
                    if (nzchar(venue)) paste0(" ", lit_dot(venue)) else "")
    for (k in names(labels)) {
      v <- lit_trim(r[[k]])
      if (nzchar(v)) lines <- c(lines, paste0("  ", labels[[k]], ": ", v))
    }
    cl <- lit_claims_of(r)
    lines <- c(lines, paste0("  Role: ", LIT_ROLES[[r[["role"]]]], " ",
                             if (nzchar(cl)) paste0("claim ", cl, ".") else "the map's claims."))
    paste(lines, collapse = "\n")
  }, "")
  paste(out, collapse = "\n\n")
}

lit_references <- function(by_ref, refs) {
  refs <- unique(refs)
  refs <- refs[order(lit_ref_num(refs))]
  vapply(refs, function(ref) {
    r <- by_ref[[ref]]
    cite <- gsub("([.?!])\\s+\\.", "\\1", lit_trim(r[["cite"]]), perl = TRUE)   # no venue leaves ". ." in a reference
    if (!nzchar(cite)) {
      doi <- lit_trim(r[["doi"]])
      cite <- paste0(lit_who(r), " ", lit_dot(lit_txt(r[["title"]])), if (nzchar(doi)) paste0(" https://doi.org/", doi) else "")
    }
    paste0("[", ref, "] ", cite)
  }, "", USE.NAMES = FALSE)
}

lit_map_label <- function(doc) {
  built <- substr(lit_txt(doc[["domain_built"]] %||% doc[["built"]]), 1, 10)
  domain <- lit_txt(doc[["domain"]])
  paste0("the memory map \"", if (nzchar(domain)) domain else doc[["name"]], "\" (", length(doc[["evidence"]]),
         " papers", if (nzchar(built)) paste0(", built ", built) else "", ")")
}

# One part without a model: the papers' own findings, grouped by design or by role.
lit_part_digest <- function(doc, part, level) {
  rows <- part$picked$rows
  L <- character()
  if (part$group == "role") {
    labels <- c(support = "Supports the claim", threat = "Already tests the claim",
                contradict = "Goes against the claim", background = "Context")
    for (role in names(labels)) {
      rs <- Filter(function(r) r[["role"]] == role, rows)
      if (!length(rs)) next
      L <- c(L, sprintf("%s %s (%d)", level, labels[[role]], length(rs)), "")
      L <- c(L, vapply(rs, function(r) paste0("- ", lit_dot(lit_txt(r[["finding"]])), " *", lit_design(r), ".* [",
                                               r[["ref"]], "] ", lit_who(r)), ""), "")
    }
    return(L)
  }
  known <- vapply(doc[["designs"]] %||% list(), lit_txt, "")
  found <- unique(vapply(rows, lit_design, ""))
  for (d in c(known[known %in% found], sort(setdiff(found, known), method = "radix"))) {
    rs <- Filter(function(r) lit_design(r) == d, rows)
    L <- c(L, sprintf("%s %s (%d)", level, lit_cap(d), length(rs)), "")
    L <- c(L, vapply(rs, function(r) paste0("- ", lit_dot(lit_txt(r[["finding"]])), " [", r[["ref"]], "] ",
                                             lit_who(r), "; ", lit_stands(r), "."), ""), "")
  }
  L
}

# Limitations and open questions the papers themselves state.
lit_gaps <- function(parts, limit = 15) {
  seen <- character(); L <- character()
  for (part in parts) for (r in part$picked$rows) {
    gap <- lit_trim(r[["limitation_or_gap"]])
    if (nzchar(gap) && !(r[["ref"]] %in% seen) && length(L) < limit) {
      seen <- c(seen, r[["ref"]])
      L <- c(L, paste0("- ", lit_dot(gap), " [", r[["ref"]], "] ", lit_who(r)))
    }
  }
  L
}

lit_headline <- function(topic)
  paste0(if (nzchar(topic$idea)) "Literature review of an idea: " else "Literature review: ", topic$title)

lit_not_covered <- function(doc, topic, coverage) {
  L <- c(paste0("# ", lit_headline(topic)), "", topic$lines, "")
  L <- c(L, paste0(lit_cap(lit_map_label(doc)), " does not cover this topic: its papers know only ",
                   round(100 * coverage), "% of the topic's words, weighted by how telling each word is. No review was ",
                   "written, because it would stretch papers about something else."), "")
  claims <- doc[["claims"]]
  if (length(claims))
    L <- c(L, "The map covers:", "", paste0("- ", names(claims), ": ", vapply(claims, lit_txt, "")), "")
  paste0(paste(L, collapse = "\n"))
}

# --- checking what a model wrote ---------------------------------------------------------------------

LIT_CITE_GROUP <- "[\\[(]\\s*E\\d+(?:\\s*(?:,|;|and|&)\\s*E\\d+)*\\s*[\\])]"
LIT_CLEAN_GROUP <- "\\[E\\d+(?:, E\\d+)*\\]"
LIT_NUMBER <- "(?<![A-Za-z\\d.,])\\d[\\d,]*(?:\\.\\d+)?"

lit_find <- function(pattern, x) regmatches(x, gregexpr(pattern, x, perl = TRUE))[[1]]

lit_norm_number <- function(x) {
  x <- gsub(",", "", x, fixed = TRUE)
  dot <- grepl(".", x, fixed = TRUE)
  x[dot] <- sub("\\.$", "", sub("0+$", "", x[dot]))
  x <- sub("^0+", "", x)
  x[!nzchar(x)] <- "0"
  x
}

lit_row_numbers <- function(r) {
  text <- paste(vapply(c("title", "year", "finding", "mechanism", "data", "measures", "effect", "limitation_or_gap",
                         "quote"), function(k) lit_txt(r[[k]]), ""), collapse = " ")
  unique(lit_norm_number(lit_find(LIT_NUMBER, text)))
}

# Check a model-written text against the entries it was given. Ids that are not among the entries
# are taken out of the text, and a reference list the model wrote is cut (the list comes from the
# map). Returns the cleaned text, the ids cited, and what was found: unknown ids, paragraphs
# without an id, numbers the cited entries do not contain.
lit_check_review <- function(text, rows, headings = TRUE) {
  by <- stats::setNames(rows, vapply(rows, function(r) r[["ref"]], ""))
  text <- trimws(gsub("(?is)<think>.*?</think>", "", lit_txt(text), perl = TRUE))
  text <- trimws(gsub("^```[a-z]*\n|\n```$", "", text, perl = TRUE))
  cut <- regexpr("(?im)^#+\\s*(references|reference list|bibliography)\\b.*$", text, perl = TRUE)
  dropped <- cut[1] > 0
  if (dropped) text <- sub("\\s+$", "", substr(text, 1, cut[1] - 1), perl = TRUE)
  text <- if (headings) sub("\\A#\\s[^\n]*\n+", "", text, perl = TRUE)        # the title is ours
          else gsub("(?m)^#+\\s[^\n]*\n*", "", text, perl = TRUE)             # this part was to have no headings
  unknown <- character(); cited <- character()
  m <- gregexpr(LIT_CITE_GROUP, text, perl = TRUE)
  groups <- regmatches(text, m)[[1]]
  if (length(groups)) {
    fixed <- character(length(groups))
    for (i in seq_along(groups)) {
      keep <- character()
      for (ref in lit_find("E\\d+", groups[i])) {
        if (ref %in% names(by)) {
          if (!(ref %in% keep)) keep <- c(keep, ref)
          if (!(ref %in% cited)) cited <- c(cited, ref)
        } else if (!(ref %in% unknown)) unknown <- c(unknown, ref)
      }
      fixed[i] <- if (length(keep)) paste0("[", paste(keep, collapse = ", "), "]") else ""
    }
    regmatches(text, m) <- list(fixed)
  }
  text <- gsub("[ \t]+([.,;:])", "\\1", text, perl = TRUE)                    # a group that was removed leaves a gap
  text <- trimws(gsub("[ \t]+\n", "\n", text, perl = TRUE))
  uncited <- character(); numbers <- character()
  for (line in strsplit(text, "\n", fixed = TRUE)[[1]]) {
    body <- trimws(line)
    if (!nzchar(body) || startsWith(body, "#")) next
    refs <- unlist(lapply(lit_find(LIT_CLEAN_GROUP, body), function(g) lit_find("E\\d+", g)))
    if (!length(refs)) {
      if (length(strsplit(body, "\\s+")[[1]]) >= 12) uncited <- c(uncited, substr(body, 1, 100))
      next
    }
    known <- unique(unlist(lapply(refs, function(ref) lit_row_numbers(by[[ref]]))))
    for (v in lit_norm_number(lit_find(LIT_NUMBER, gsub(LIT_CLEAN_GROUP, " ", body, perl = TRUE)))) {
      small <- !grepl(".", v, fixed = TRUE) && nchar(v) <= 2 && as.integer(v) < 13   # counts such as "3 countries"
      if (!small && !(v %in% known) && !(v %in% numbers)) numbers <- c(numbers, v)
    }
  }
  list(text = text, cited = cited, unknown_citations = unknown, uncited_paragraphs = uncited,
       unsupported_numbers = numbers, dropped_reference_list = dropped)
}

# --- the model ---------------------------------------------------------------------------------------

lit_messages <- function(doc, topic, part, prompts_dir, max_words) {
  p <- read_prompt(part$prompt, prompts_dir)
  rows <- part$picked$rows
  claims <- lit_claims_block(doc, rows)
  domain <- lit_txt(doc[["domain"]])
  values <- list(topic = if (length(topic$lines)) paste(topic$lines, collapse = "\n") else topic$title,
                 idea = topic$idea, theme = part$theme %||% "", n_rows = length(rows),
                 map_name = if (nzchar(domain)) domain else doc[["name"]], n_total = length(doc[["evidence"]]),
                 claims = if (length(claims)) paste(claims, collapse = "\n") else "(none)",
                 evidence = lit_evidence_block(rows), max_words = max_words)
  list(list(role = "system", content = fill(p$system, values)), list(role = "user", content = fill(p$user, values)))
}

# The model calls of one review, made and logged the way every Zeus call is (calls.jsonl in
# out_dir, so the same request is answered from the log). Returns list(answer, error) per call; a
# failed call is not an error here.
lit_ask <- function(model, jobs, out_dir, models, temperature, max_tokens) {
  cfg <- if (is.list(models)) models else load_models(models)
  resolve_model(cfg, model)                    # an unknown model name is the caller's mistake: stop
  d <- out_dir %||% tempfile("zeus_literature_")
  dir.create(d, recursive = TRUE, showWarnings = FALSE)
  if (is.null(out_dir)) on.exit(unlink(d, recursive = TRUE))
  log <- new_run(d, list(study_id = "literature_review"), cfg, NULL, NULL, 4)
  recs <- tryCatch(
    chat_many(log, lapply(jobs, function(m) list(model = model, messages = m, stage = "literature_review",
                                                 temperature = temperature, max_tokens = max_tokens)),
              raise_if_all_failed = FALSE),
    error = function(e) conditionMessage(e))
  if (is.character(recs)) return(lapply(jobs, function(j) list(answer = NULL, error = recs)))
  lapply(recs, function(r) {
    if (identical(r$status, "ok")) list(answer = r$output, error = NULL)
    else list(answer = NULL, error = if (nzchar(lit_txt(r$error))) lit_txt(r$error) else "the call failed")
  })
}

# --- the component -----------------------------------------------------------------------------------

#' Answer with a literature review from a memory map.
#'
#' @param question what the review is about, in a sentence or two
#' @param memory_map a map (a folder with evidence.json) or a folder of maps: the one that covers
#'   the topic best is used
#' @param study a study file or list: its dependent variable, definition and goal become the topic.
#'   With a study alone the answer is the full review of that variable: the treatments tested on
#'   it, then one part per claim of the map
#' @param idea a research idea (text, or a row of ideas.csv): the review covers its predictor, the
#'   predictor (concepts, definitions), how it moves the dependent variable, and the experiments so far
#' @param model a model name as everywhere in Zeus; NULL gives the evidence digest, with no model
#' @param writer instead of a model: a function that takes the messages of one call and returns the text
#' @param max_rows entries closest to the topic that are used
#' @param rows_per_claim entries per claim in the full review of a dependent variable
#' @param max_words length asked of the model (each part of a full review gets a third of it)
#' @param out_dir where to write literature_review.md, literature_rows.csv, literature_review.json
#'   and, with a model, calls.jsonl
#' @return a list: status ("ok", "digest", "digest_fallback" or "not_covered"), kind ("depvar",
#'   "idea" or "question"), text, rows (the entries used, with their part, score and whether
#'   cited), cited, references, coverage, covered, map, model, checks, files
literature_review <- function(question = NULL, memory_map = "memory_maps", study = NULL, idea = NULL, model = NULL,
                              writer = NULL, max_rows = 40, rows_per_claim = 15, max_words = 900, out_dir = NULL,
                              models = NULL, prompts_dir = NULL, temperature = 0.2, max_tokens = NULL,
                              min_coverage = LIT_PARTLY, min_relevance = 2, env_file = ".env") {
  load_dotenv(env_file)
  topic <- lit_topic(question, study, idea)
  paths <- lit_map_paths(memory_map)
  if (!length(paths)) stop("no memory map at ", memory_map, " (a map is a folder with evidence.json)")
  best <- NULL; compared <- list()
  for (p in paths) {                           # several maps: the one that knows the topic's words best
    doc <- load_memory_map(p)
    rows <- lit_usable_rows(doc, min_relevance)
    ix <- lit_index(rows)
    cov <- lit_coverage(ix, topic$topic_terms)
    rank <- cov %||% lit_coverage(ix, topic$terms)
    compared[[doc[["name"]]]] <- rank
    if (is.null(best) || (rank %||% 0) > (best$rank %||% 0)) best <- list(doc = doc, rows = rows, ix = ix, cov = cov, rank = rank)
  }
  doc <- best$doc; rows <- best$rows; ix <- best$ix; coverage <- best$cov
  covered <- if (is.null(coverage)) NULL else if (coverage >= LIT_COVERED) "covered" else if (coverage >= LIT_PARTLY) "partly" else "not covered"
  kind <- if (nzchar(topic$idea)) "idea" else if (nzchar(topic$dv) && !nzchar(topic$question)) "depvar" else "question"
  notes <- character()
  if (kind == "depvar" && !identical(covered, "covered")) {
    kind <- "question"                         # not this dependent variable's own map: no walk through its claims
    notes <- c(notes, "This map was not built for this dependent variable, so only the entries closest to it are reviewed.")
  }
  if (identical(covered, "partly"))
    notes <- c(notes, sprintf("Caution: the map covers this topic only partly (coverage %.2f); expect gaps.", coverage))
  if (is.null(coverage)) notes <- c(notes, "Coverage was not judged: give a question or a study to have it judged.")
  parts <- lit_parts(doc, rows, lit_scores(ix, topic$terms), topic, kind, max_rows, rows_per_claim)
  by_ref <- list()
  for (part in parts) for (r in part$picked$rows) by_ref[[r[["ref"]]]] <- r
  checks <- list(rows_given = sum(vapply(parts, function(p) length(p$picked$rows), 0L)),
                 maps_compared = if (length(paths) > 1) compared else NULL, model_error = NULL,
                 parts_fallback = character(), unknown_citations = character(), uncited_paragraphs = character(),
                 unsupported_numbers = character(), dropped_reference_list = FALSE)
  title <- c(paste0("# ", lit_headline(topic)), "", topic$lines, "")
  if (kind == "idea") title <- c(title, "Idea under review:", "", paste0("> ", strsplit(topic$idea, "\n", fixed = TRUE)[[1]]), "")
  cited <- character()                         # "part ref"
  used_model <- NULL
  if (!length(parts[[1]]$picked$rows) || (!is.null(coverage) && coverage < min_coverage)) {
    status <- "not_covered"
    text <- lit_not_covered(doc, topic, coverage %||% 0)
  } else {
    status <- "digest"; written <- list()
    if (!is.null(model) || !is.null(writer)) {
      used_model <- model %||% "the writer function"
      words <- if (kind == "question") max_words else max(150, max_words %/% 3)   # an idea review is short
      jobs <- lapply(parts, function(part) lit_messages(doc, topic, part, prompts_dir, words))
      answers <- if (!is.null(writer)) lapply(jobs, function(m) list(answer = writer(m), error = NULL))
                 else lit_ask(model, jobs, out_dir, models, temperature, max_tokens)
      for (i in seq_along(parts)) {
        part <- parts[[i]]; a <- answers[[i]]
        found <- if (!is.null(a$answer) && nzchar(lit_txt(a$answer)))
          lit_check_review(a$answer, part$picked$rows, headings = is.null(part$heading)) else NULL
        need <- min(if (is.null(part$heading)) 3 else 2, length(part$picked$rows))
        if (!is.null(found) && length(found$cited) >= need) {
          written[[part$key]] <- found
          cited <- union(cited, paste(part$key, found$cited))
          for (k in c("unknown_citations", "uncited_paragraphs", "unsupported_numbers"))
            checks[[k]] <- union(checks[[k]], found[[k]])
          checks$dropped_reference_list <- checks$dropped_reference_list || found$dropped_reference_list
        } else {
          checks$parts_fallback <- c(checks$parts_fallback, part$key)
          if (is.null(checks$model_error))
            checks$model_error <- a$error %||% sprintf("an answer of %s cited fewer than %d entries of the map, so it was not used", used_model, need)
        }
      }
      if (length(written)) status <- "ok"
      else {
        status <- "digest_fallback"
        notes <- c(sprintf("The model review could not be used (%s); this is the evidence digest instead.", checks$model_error), notes)
      }
    }
    L <- title
    note_lines <- if (length(notes)) c(paste0("*", notes, "*"), "") else character()
    if (status == "ok") L <- c(L, note_lines)
    else L <- c(L, sprintf("*Evidence digest: %d entries of %s, in the papers' own findings. No model wrote this text.*",
                           checks$rows_given, lit_map_label(doc)), "", note_lines)
    for (part in parts) {
      if (!is.null(part$heading)) {
        L <- c(L, paste0("## ", part$heading), "")
        if (part$group == "role") L <- c(L, sprintf("*Claim of the map (%s): %s*", part$key, part$theme), "")
      }
      if (!is.null(written[[part$key]])) L <- c(L, written[[part$key]]$text, "")
      else {
        if (status == "ok") L <- c(L, "*No usable model text for this part; the papers' own findings follow.*", "")
        L <- c(L, lit_part_digest(doc, part, if (is.null(part$heading)) "##" else "###"))
        cited <- union(cited, paste(part$key, vapply(part$picked$rows, function(r) r[["ref"]], "")))
      }
    }
    if (status != "ok" || kind == "depvar") {
      gaps <- lit_gaps(parts)
      if (length(gaps)) L <- c(L, "## Open questions the papers state", "", gaps, "")
    }
    if (kind != "depvar" && status != "ok") {
      claims <- lit_claims_block(doc, parts[[1]]$picked$rows)
      if (length(claims)) L <- c(L, "## Claims of the map these entries bear on", "", claims, "")
    }
    cited_refs <- unique(sub("^\\S+ ", "", cited))
    L <- c(L, "## References", "", paste0("- ", lit_references(by_ref, cited_refs)), "")
    if (status == "ok") {
      tail <- sprintf("Written by %s from %d entries of %s; %d are cited, and every id was checked against the map.",
                      used_model, checks$rows_given, lit_map_label(doc), length(cited_refs))
      if (length(checks$unknown_citations))
        tail <- c(tail, sprintf("Removed %d id(s) that are not among the entries: %s.", length(checks$unknown_citations),
                                paste(checks$unknown_citations, collapse = ", ")))
      if (length(checks$unsupported_numbers))
        tail <- c(tail, paste0("Numbers not found in the cited entries (check them): ",
                               paste(checks$unsupported_numbers, collapse = ", "), "."))
      if (length(checks$uncited_paragraphs))
        tail <- c(tail, sprintf("%d paragraph(s) cite no entry.", length(checks$uncited_paragraphs)))
      L <- c(L, "---", paste0("*", paste(tail, collapse = " "), "*"), "")
    }
    text <- paste(L, collapse = "\n")
  }
  refs <- unique(sub("^\\S+ ", "", cited))
  refs <- refs[order(lit_ref_num(refs))]
  table <- lit_rows_table(parts, cited)
  out <- list(status = status, kind = kind,
              topic = if (length(topic$lines)) paste(topic$lines, collapse = "\n") else topic$title,
              map = doc[["name"]], domain = lit_txt(doc[["domain"]]), coverage = coverage, covered = covered,
              model = if (status == "ok") used_model else NULL, text = text, rows = table, cited = refs,
              references = lit_references(by_ref, refs), checks = checks, files = list())
  if (!is.null(out_dir)) {
    dir.create(out_dir, recursive = TRUE, showWarnings = FALSE)
    f <- file.path(out_dir, c(review = "literature_review.md", rows = "literature_rows.csv", meta = "literature_review.json"))
    con <- file(f[1], open = "wb")
    writeLines(enc2utf8(text), con, sep = "", useBytes = TRUE)
    close(con)
    utils::write.csv(table, f[2], row.names = FALSE, na = "", fileEncoding = "UTF-8")
    meta <- out[c("status", "kind", "topic", "map", "domain", "coverage", "covered", "model")]
    meta$cited <- as.list(refs)
    meta$checks <- checks
    for (k in c("parts_fallback", "unknown_citations", "uncited_paragraphs", "unsupported_numbers"))
      meta$checks[[k]] <- as.list(checks[[k]])
    con <- file(f[3], open = "wb")
    writeLines(enc2utf8(jsonlite::toJSON(meta, auto_unbox = TRUE, null = "null", na = "null", pretty = TRUE, digits = NA)),
               con, useBytes = TRUE)
    close(con)
    out$files <- list(review = f[[1]], rows = f[[2]], meta = f[[3]])
  }
  out
}
