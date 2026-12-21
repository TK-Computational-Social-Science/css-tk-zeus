# studies.R -- choosing and checking studies (no network, no model).
#
#   name_regex()        pattern for the concept's names, with spelling and hyphen variants
#   shorter_names()     the names with one word left out (the field's usual name is often shorter)
#   dedupe_studies()    one record per study (preprints, corrections, repeated records)
#   study_type()        review / experiment / other, from the title and abstract
#   pick_by_shares()    a fixed share of each type, the most cited first
#   coding_problems()   what is wrong with the model's coding of one study

suppressPackageStartupMessages({ library(dplyr); library(purrr) })

# "affective polarization" also matches "affective polarisation"; "out-party animosity"
# also "outparty animosity" and "out party animosity". Use with ignore.case and perl.
name_regex <- function(names) {
  x <- gsub("([][{}()+*^$|\\\\?.])", "\\\\\\1", tolower(names))
  x <- gsub("i[sz](ation|e|ed|ing)\\b", "i[sz]\\1", x, perl = TRUE)
  x <- gsub("[ -]+", "[\\\\s\\\\p{Pd}]*", x, perl = TRUE)
  paste(x, collapse = "|")
}
has_name <- function(text, names) grepl(paste0("(*UCP)(?:", name_regex(names), ")"), enc2utf8(text), ignore.case = TRUE, perl = TRUE)

# Shorter forms of the names: each name of 3 or more words with one word left out, unless it is
# already among them ("affective political polarization" -> "affective polarization", ...).
shorter_names <- function(names) {
  w <- strsplit(tolower(trimws(names)), "\\s+")
  out <- unlist(lapply(w[lengths(w) >= 3], function(x) vapply(seq_along(x), function(i) paste(x[-i], collapse = " "), "")))
  # no half phrases: a form that begins or ends with a function word ("for phone bans") is cut back to its
  # content words, and dropped when only one word is left
  edge <- "(a|an|the|of|for|to|in|on|at|by|with|and|or|toward|towards|about|against)"
  repeat { cut <- trimws(gsub(paste0("^", edge, "\\s+|\\s+", edge, "$"), "", out)); if (identical(cut, out)) break; out <- cut }
  out <- out[grepl("\\s", out)]
  setdiff(unique(as.character(out)), tolower(names))
}

CORRECTION_RX <- "^\\s*(author |publisher )?(correction|corrigendum|erratum)( to)?\\s*:?\\s*"
PREPRINT_RX   <- "osf\\.io|/rs\\.3\\.rs|arxiv|ssrn|10\\.31234|10\\.31235|10\\.31219|10\\.33774|preprint"

# One record per study. Records are the same study when their titles match (ignoring
# "Correction:" and punctuation) or their abstracts share at least 60% of their longer words.
# Kept: the published version (not a correction or preprint), then the most cited. `keep_ids`
# breaks remaining ties (e.g. studies already coded). Column n_versions: records merged.
dedupe_studies <- function(d, min_overlap = 0.6, keep_ids = character()) {
  n <- nrow(d)
  if (n < 2) return(mutate(d, n_versions = rep(1L, n)))
  title <- gsub("[^a-z0-9]", "", tolower(sub(CORRECTION_RX, "", d$title, ignore.case = TRUE)))
  title[is.na(title)] <- ""                              # a record without a title matches by its abstract only (an NA merged the whole selection into one study)
  words <- lapply(strsplit(tolower(gsub("[^A-Za-z ]", " ", coalesce(d$abstract, ""))), " +"),
                  function(w) unique(w[nchar(w) > 4]))
  vocab <- unique(unlist(words))
  # Sparse: thousands of abstracts with tens of thousands of distinct words.
  m <- Matrix::sparseMatrix(i = rep(seq_len(n), lengths(words)), j = match(unlist(words), vocab), x = 1,
                            dims = c(n, max(1, length(vocab))))
  size <- Matrix::rowSums(m); inter <- as.matrix(Matrix::tcrossprod(m))
  overlap <- inter / pmax(1, outer(size, size, "+") - inter)
  same <- (overlap >= min_overlap & outer(pmin(size, 1e9), size, pmin) >= 15) |
          (outer(title, title, "==") & nchar(title) > 10)
  # Connected groups of matching records
  grp <- seq_len(n)
  repeat {
    new <- vapply(seq_len(n), function(i) min(grp[same[i, ] | seq_len(n) == i]), 1)
    if (identical(as.numeric(new), as.numeric(grp))) break
    grp <- new
  }
  bad <- grepl(CORRECTION_RX, d$title, ignore.case = TRUE) * 2 +
         grepl(PREPRINT_RX, paste(d$doi, d$venue), ignore.case = TRUE) + is.na(d$doi)
  ord <- order(grp, bad, -coalesce(as.numeric(d$citations), 0), !d$paperId %in% keep_ids)
  keep <- ord[!duplicated(grp[ord])]
  d$n_versions <- as.integer(table(grp)[as.character(grp)])
  d[sort(keep), ]
}

# Type of study, by words in the title and abstract. Only used to choose which studies to
# code; the model then codes each study's actual design.
# Records that are not studies and report no results: datasets and replication files, registrations and
# pre-analysis plans, errata, editorials, book reviews. oa_type: OpenAlex's work type, NA when unknown.
NOT_STUDY_TYPES <- c("dataset", "study-registration", "supplementary-materials", "erratum", "editorial", "book-review",
                     "retraction", "peer-review", "paratext")
NOT_STUDY_TITLE <- paste0("^\\s*(replication (data|materials?|files?|code|package)|data for|supplementa(l|ry) (material|information|data|file)s?|",
                          "pre-?registration|pre-?analysis plan|stage 1 registered report)\\b|pre-?analysis plan\\s*$")
not_a_study <- function(title, oa_type = NULL) {
  bad <- grepl(NOT_STUDY_TITLE, coalesce(as.character(title), ""), ignore.case = TRUE, perl = TRUE)
  if (!is.null(oa_type) && length(oa_type) == length(bad)) bad <- bad | coalesce(as.character(oa_type), "") %in% NOT_STUDY_TYPES
  bad
}

study_type <- function(title, abstract) {
  txt <- paste(title, abstract)
  review <- grepl("\\breview\\b|meta-?analy|\\boverview\\b|\\bhandbook\\b|state of the (art|field)", title, ignore.case = TRUE) |
    grepl(paste0("meta-?analy|(systematic|scoping|literature|narrative|integrative|critical|comprehensive) review|",
                 "\\b(we|this (article|paper|chapter|essay)|the (article|paper|chapter)) (systematically )?reviews?\\b|",
                 "review(s|ing)? (of )?(the )?(literature|evidence|research|studies)|this review"), abstract, ignore.case = TRUE)
  exper <- grepl(paste0("experiment|randomi[sz]|discontinuity|difference-in-difference|instrumental variable|",
                        "intervention|treatment group"), txt, ignore.case = TRUE)
  ifelse(review, "review", ifelse(exper, "experiment", "other"))
}

# At most max_n rows: the shares (named by type, summing to 1) of each type, the most cited
# first. Places a type cannot fill go to the most cited studies left over.
pick_by_shares <- function(d, type, max_n, shares, score = d$citations) {
  if (nrow(d) <= max_n) return(d)
  by_cites <- order(-coalesce(as.numeric(score), 0), -coalesce(as.numeric(d$citations), 0))
  sel <- unlist(lapply(names(shares), function(t) head(by_cites[type[by_cites] == t], round(max_n * shares[[t]]))))
  sel <- head(sel, max_n)
  sel <- c(sel, head(setdiff(by_cites, sel), max_n - length(sel)))
  d[sort(sel), ]
}

# How important a study is when a tier cannot code all of them (higher = more important). Three things,
# each turned into a rank between 0 and 1 and weighted 2 : 2 : 1:
#   both       found by a name search and also by OpenAlex's tags or meaning search (two independent signs)
#   closeness  of its title and abstract to the definition (0 when unknown)
#   citations per year since publication, so that recent work is not buried under old classics
importance <- function(both, closeness, citations, year, this_year = as.integer(format(Sys.Date(), "%Y"))) {
  n <- length(citations)
  if (!n) return(numeric())
  pct <- function(x) { x <- coalesce(as.numeric(x), 0); if (n == 1 || length(unique(x)) == 1) rep(0.5, n) else (rank(x, ties.method = "average") - 1) / (n - 1) }
  per_year <- coalesce(as.numeric(citations), 0) / pmax(1, this_year - coalesce(as.numeric(year), this_year) + 1)
  round((2 * as.numeric(coalesce(as.logical(both), FALSE)) + 2 * pct(closeness) + pct(per_year)) / 5, 4)
}

# A label that names no explanation (the model sometimes writes the evidence type here).
EMPTY_LABEL_RX <- paste0("^\\W*((causal|correlational|unclear|null|mixed|none|n/?a|not (reported|stated|specified)|unknown|",
                         "(the )?(cause|causes|predictor|predictors|factor|factors|explanation|effect|variable|",
                         "intervention|interventions|treatment|treatments|outcome))\\W*)+$")
NO_RESULT_RX <- paste0("(reports?|states?|gives?) no (result|direction|finding)|no (results?|findings?|direction)s? (is |are |was |were )?",
                       "(reported|stated|given|specified)|(result|finding|direction)s? (is |are |was |were )?(not|un)[ -]?",
                       "(reported|stated|given|specified)")

label_is_empty <- function(x) is.na(x) | nchar(trimws(x)) < 3 | grepl(EMPTY_LABEL_RX, x, ignore.case = TRUE, perl = TRUE)

# What the parts of a coding are called. items: the list of findings; label: the short label that is
# sorted; texts: what must be written out, the first standing in for the label's wording; extra: further
# labels with permitted values; roles: the roles of studies that have findings; no_role: used when the
# role is unusable; word, bears: for the messages. Step 6's are in R/step6_effects.R.
STEP1_FIELDS <- list(items = "explanations", label = "predictor", texts = c("predictor_as_studied", "finding"), extra = character(),
  roles = c("outcome", "mediator"), no_role = "not_about_concept", word = "explanation", bears = "explains the concept")

# Problems in one coded study, as sentences the model can act on; character() if none.
# `allowed`: the permitted values of role, design, evidence and result.
coding_problems <- function(p, allowed, f = STEP1_FIELDS) {
  one <- function(x) if (length(x)) as.character(x)[1] else NA_character_
  out <- character()
  if (!one(p$role) %in% allowed$role) out <- c(out, "role is not one of the allowed values")
  if (!one(p$design) %in% allowed$design) out <- c(out, "design is not one of the allowed values")
  if (one(p$role) %in% f$roles && !length(p[[f$items]])) out <- c(out, sprintf("role says the study %s, but %s is empty", f$bears, f$items))
  for (e in p[[f$items]]) {
    lab <- one(e[[f$label]]); who <- sprintf("the %s '%s'", f$word, substr(one(e[[f$texts[1]]]), 1, 80))
    for (x in f$texts) if (is.na(one(e[[x]])))
      out <- c(out, sprintf("the %s with %s '%s' has no %s", f$word, f$label, lab, x))
    for (x in f$extra) if (!one(e[[x]]) %in% allowed[[x]]) out <- c(out, sprintf("in %s, %s is not one of the allowed values", who, x))
    if (label_is_empty(lab)) out <- c(out, paste0("in ", who, ", ", f$label, " is '", lab, "', which does not name what was studied"))
    if (!one(e$evidence) %in% allowed$evidence) out <- c(out, paste("in", who, "evidence is not one of the allowed values"))
    if (!one(e$result) %in% allowed$result) out <- c(out, paste("in", who, "result is not one of the allowed values"))
    if (one(e$result) %in% "null" && grepl(NO_RESULT_RX, one(e$finding), ignore.case = TRUE))
      out <- c(out, paste("in", who, "result is 'null' but your finding says no result is reported; that is 'not reported'"))
    if (startsWith(coalesce(one(e$evidence), ""), "causal") &&
        one(p$design) %in% c("cross-sectional observational", "qualitative", "text/content analysis", "review/meta-analysis"))
      out <- c(out, paste0("in ", who, ", evidence is causal but the design is ", one(p$design)))
  }
  unique(out)
}

# What still cannot be used after the second try is taken out: explanations without a
# usable label or with values outside the lists; a 'null' without a result becomes 'not reported'.
# A missing text (predictor_as_studied) is taken from a misnamed field, else from the label (a model once
# wrote it under "predictor_as_studied prevalence", which stopped step 7's comparison of that study).
clean_coding <- function(p, allowed, f = STEP1_FIELDS) {
  one <- function(x) if (length(x)) as.character(x)[1] else NA_character_
  p[[f$items]] <- unname(keep(p[[f$items]], function(e)
    !label_is_empty(one(e[[f$label]])) && one(e$evidence) %in% allowed$evidence && one(e$result) %in% allowed$result &&
      all(vapply(f$extra, function(x) one(e[[x]]) %in% allowed[[x]], TRUE))))
  p[[f$items]] <- lapply(p[[f$items]], function(e) {
    for (x in setdiff(f$texts, "finding")) if (is.na(one(e[[x]]))) {
      alt <- one(unlist(e[setdiff(grep(paste0("^", x), names(e), value = TRUE), x)]))
      e[[x]] <- if (!is.na(alt)) alt else if (x == f$texts[1]) one(e[[f$label]]) else "not stated"
    }
    if (is.na(one(e$finding))) e$finding <- "not reported"
    if (e$result == "null" && grepl(NO_RESULT_RX, one(e$finding), ignore.case = TRUE)) e$result <- "not reported"
    e
  })
  if (!one(p$role) %in% allowed$role) p$role <- f$no_role
  if (!one(p$design) %in% allowed$design) p$design <- "unclear"
  p
}
