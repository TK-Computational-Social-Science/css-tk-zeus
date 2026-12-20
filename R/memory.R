# R/memory.R -- the run's memory: records, a wiki of linked pages, and a lint, built from what the steps saved.
#
# After the idea of an "LLM wiki" (knowledge compiled once and kept current, instead of found again for every
# question), made strict for unattended runs: the RECORDS are the memory and are built by code from the steps'
# own files; the PAGES are rendered from the records by code; the language model writes only short summaries of a
# concept's findings, whose citations the code checks (and, since 0.6, proposals in R/dream.R, which count only
# after a check). Nothing here changes a search, a coding or a coding prompt.
#
# One run, one memory: <output folder>/memory/. Runs in different tiers are independent and never share it.
#   memory/records/   papers.csv, readings.csv, claims.csv, links.csv, lint.csv, concepts.json
#   memory/wiki/      index.md, log.md, overview.md, concepts/*.md, papers/*.md, contradictions.md,
#                     questions.md, reading_list.md   (Obsidian reads the folder as a vault)
#   memory/notes/     never touched by the build: answers a person or an agent files there are kept
#   memory/SCHEMA.md  how the memory is laid out and how to query it
# memory_build() rewrites records and pages in full, so it can run after any step and on any saved run
# (Rscript run_workflow.R memory). LIT_MEMORY=0 turns it off; a failure only warns.
#
# Usage: dplyr, purrr, jsonlite and tibble loaded; R/llm.R sourced only for the summaries.

`%||%` <- function(a, b) if (is.null(a)) b else a
MEMORY_VERSION <- 1
memory_on <- function() !identical(Sys.getenv("LIT_MEMORY"), "0")
SUMMARY_CAP <- c(fast = 10, middle = 30, slow = Inf)    # concepts summarized by the model, most studied first

.mj   <- function(path) if (file.exists(path)) tryCatch(read_json(path, simplifyVector = FALSE), error = function(e) NULL)
.mcsv <- function(path) if (file.exists(path)) tryCatch(read.csv(path, colClasses = "character", na.strings = c("", "NA"), check.names = FALSE),
                                                        error = function(e) NULL)
.s    <- function(x) if (is.null(x) || !length(x) || all(is.na(unlist(x)))) NA_character_ else paste(unlist(x), collapse = "; ")
.md5  <- function(x) { f <- tempfile(); writeLines(enc2utf8(x), f, useBytes = TRUE); on.exit(unlink(f)); unname(tools::md5sum(f)) }
.cell <- function(x) { x <- gsub("[|\r\n]+", " ", as.character(x)); ifelse(is.na(x) | x == "", "–", x) }
.n    <- function(x) suppressWarnings(as.integer(x))

mem_slug <- function(x, max = 60) {
  s <- tolower(iconv(enc2utf8(as.character(x)), "UTF-8", "ASCII//TRANSLIT", sub = ""))
  s[is.na(s)] <- ""
  s <- gsub("^-+|-+$", "", gsub("[^a-z0-9]+", "-", s))
  sub("-+$", "", substr(s, 1, max))
}
PAGE_STOP <- c("with", "from", "that", "this", "their", "about", "into", "does", "what", "when", "among", "between", "through", "under", "over", "than")
mem_paper_pages <- function(authors, year, title, id) {
  au <- vapply(strsplit(trimws(sub(";.*", "", ifelse(is.na(authors), "", authors))), "\\s+"), function(w) if (length(w)) tail(w, 1) else "", "")
  words <- vapply(strsplit(tolower(ifelse(is.na(title), "", title)), "[^a-z0-9]+"),
                  function(w) paste(head(setdiff(w[nchar(w) > 3], PAGE_STOP), 4), collapse = " "), "")
  n <- mem_slug(paste(au, ifelse(is.na(year), "nd", year), words), 70)
  n[n == ""] <- "paper"
  dup <- duplicated(n) | duplicated(n, fromLast = TRUE)
  n[dup] <- paste0(n[dup], "-", tolower(substr(gsub("[^A-Za-z0-9]", "", id[dup]), 1, 6)))
  n
}
# Report keys cited in brackets, also grouped: [E6], [E6, E72], [S1; S10].
KEY_GROUP_RX <- "\\[[A-Z]+[0-9]+(\\s*[,;]\\s*[A-Z]+[0-9]+)*\\]"
keys_cited <- function(txt) { g <- unlist(regmatches(txt, gregexpr(KEY_GROUP_RX, txt))); unique(unlist(regmatches(g, gregexpr("[A-Z]+[0-9]+", g)))) }
wlink <- function(page, label = page) ifelse(is.na(page), .cell(label), sprintf("[[%s|%s]]", page, gsub("[][|]", " ", label)))

# ---- Reading what the steps saved ---------------------------------------------------------------------------
mem_load <- function(root) {
  p <- function(...) file.path(root, ...)
  d <- list(root = root, r1 = .mj(p("outcome", "result.json")), r2 = .mj(p("predictor", "result.json")),
            r7 = .mj(p("link", "result.json")), status = .mj(p("run_status.json")))
  d$tier <- d$status$tier %||% d$r1$explanations$tier %||% d$r2$effects$tier %||% d$r7$tier %||% Sys.getenv("LIT_TIER", "fast")
  d$has3 <- !is.null(d$r1$explanations); d$has6 <- !is.null(d$r2$effects); d$has7 <- file.exists(p("link", "coded_studies.csv"))   # step 7 builds before its result.json
  d$topic1 <- .mj(p("outcome", "topic_coded.json"))$coded;  d$map1 <- .mj(p("outcome", "topic_map.json"))$generated
  d$focus1 <- .mj(p("outcome", "concept_focus.json"))$generated
  d$topic4 <- .mj(p("predictor", "topic_coded.json"))$coded; d$map4 <- .mj(p("predictor", "topic_map.json"))$generated
  d$focus4 <- .mj(p("predictor", "concept_focus.json"))$generated
  if (d$has3) {
    d$coded3 <- .mj(p("outcome", "explanations_coded.json"))$coded; d$coded3ft <- .mj(p("outcome", "explanations_coded_fulltext.json"))$coded
    d$book3 <- .mj(p("outcome", "predictor_clusters.json"))$generated$clusters
    d$find3 <- .mcsv(p("outcome", "explanation_findings.csv")); d$clus3 <- .mcsv(p("outcome", "explanation_clusters.csv"))
    d$fd3 <- .mj(p("outcome", "future_directions.json"))$papers; d$themes3 <- .mj(p("outcome", "directions_themes.json"))$generated$themes
    d$syn3 <- .mj(p("outcome", "explanations_synthesis.json"))$generated$discussion_markdown
  }
  if (d$has6) {
    d$coded6 <- .mj(p("predictor", "effects_coded.json"))$coded; d$coded6ft <- .mj(p("predictor", "effects_coded_fulltext.json"))$coded
    d$book6 <- .mj(p("predictor", "outcome_clusters.json"))$generated$clusters
    d$find6 <- .mcsv(p("predictor", "effect_findings.csv")); d$clus6 <- .mcsv(p("predictor", "outcome_clusters.csv"))
    d$fd6 <- .mj(p("predictor", "future_directions.json"))$papers; d$themes6 <- .mj(p("predictor", "directions_themes.json"))$generated$themes
    d$syn6 <- .mj(p("predictor", "effects_synthesis.json"))$generated$discussion_markdown
  }
  if (d$has7) {
    d$coded7 <- .mj(p("link", "coded_papers.json"))$coded; d$coded7ft <- .mj(p("link", "coded_papers_fulltext.json"))$coded
    d$comp7 <- .mj(p("link", "compared_papers.json"))$papers; d$comp7ft <- .mj(p("link", "compared_papers_fulltext.json"))$papers
    d$stud7 <- .mcsv(p("link", "coded_studies.csv"))
    d$syn7 <- .mj(p("link", "synthesis.json"))$generated$discussion_markdown
  }
  d$tp1 <- .mcsv(p("outcome", "topic_papers.csv")); d$tp4 <- .mcsv(p("predictor", "topic_papers.csv"))
  d$meta <- list(d$find3, d$find6, d$stud7, d$tp1, d$tp4, .mcsv(p("outcome", "all_papers.csv")),
                 .mcsv(p("outcome", "search_cache", "explanations.csv")), .mcsv(p("predictor", "all_papers.csv")),
                 if (d$has7) .mcsv(p("link", "candidates.csv")))
  d
}

READ_FIELDS <- c("paperId", "role", "relevance", "design", "context", "about", "approach", "level", "understanding", "claim",
                 "tradition", "predictor_match", "outcome_match", "direction", "causal_identification", "model")
mem_readings_of <- function(x, step, basis, items = NULL) {
  x <- unname(x); if (!length(x)) return(NULL)
  t <- as_tibble(setNames(lapply(READ_FIELDS, function(f) vapply(x, function(p) .s(p[[f]]), "")), READ_FIELDS))
  t$step <- step; t$basis <- basis
  t$results <- if (is.null(items)) NA_character_ else
    vapply(x, function(p) paste(sort(unique(unlist(lapply(p[[items]], function(e) e$result)))), collapse = ", "), "")
  t[!is.na(t$paperId), ]
}

# ---- Records -----------------------------------------------------------------------------------------------
FLIP_DIR <- c(increases = "decreases", decreases = "increases")
DIR7 <- c("increases outcome" = "increases", "reduces outcome" = "decreases", "null" = "null", "mixed/conditional" = "mixed/conditional")
mem_records <- function(d) {
  ox <- d$r1$inputs$concept %||% "outcome"; px <- d$r2$generated$predictor %||% "predictor"
  # Concepts: the outcome, the predictor, each explanation (step 3) and each group of effects (step 6).
  concepts <- list(list(id = "outcome", kind = "outcome", name = ox, definition = d$r1$inputs$definition,
                        names = d$r1$names_all, survey_item = d$r1$inputs$survey_item$question, desired_direction = d$r1$inputs$desired_direction,
                        scope = d$focus1, understandings = d$map1$understandings, traditions = d$map1$traditions))
  if (!is.null(d$r2)) concepts <- c(concepts, list(list(id = "predictor", kind = "predictor", name = px,
                        definition = d$r2$generated$predictor_definition, names = d$r2$generated$predictor_terms,
                        opposite = d$r2$generated$opposite_terms, mechanism = d$r2$inputs$mechanism, scope = d$focus4,
                        understandings = d$map4$understandings, traditions = d$map4$traditions)))
  groups <- function(book, clus, kind) {
    if (is.null(clus) || !nrow(clus)) return(list())
    clus <- clus[!is.na(clus$cluster) & clus$cluster != "ungrouped", ]
    bk <- setNames(book %||% list(), vapply(book %||% list(), function(b) b$name %||% "", ""))
    lapply(seq_len(nrow(clus)), function(i) { r <- clus[i, ]; b <- bk[[r$cluster]] %||% list()
      list(id = paste0(kind, ":", r$cluster), kind = kind, name = r$cluster, family = r$family %||% b$family,
           definition = r$description %||% b$description, excludes = b$excludes, agreement = b$agreement,
           studies = .n(r$studies), verdict = r$verdict, verdict_causal = r$verdict_causal) })
  }
  concepts <- c(concepts, groups(d$book3, d$clus3, "explanation"), groups(d$book6, d$clus6, "effect"))
  ctab <- tibble(id = vapply(concepts, `[[`, "", "id"), kind = vapply(concepts, `[[`, "", "kind"), name = vapply(concepts, `[[`, "", "name"),
                 family = vapply(concepts, function(c) .s(c$family), ""), definition = vapply(concepts, function(c) .s(c$definition), ""),
                 studies = vapply(concepts, function(c) .n(c$studies %||% NA), 0L),
                 verdict = vapply(concepts, function(c) .s(c$verdict), ""), verdict_causal = vapply(concepts, function(c) .s(c$verdict_causal), ""))
  ctab$page <- paste0(ctab$kind, "-", mem_slug(ctab$name))
  ctab$page[duplicated(ctab$page)] <- paste0(ctab$page[duplicated(ctab$page)], "-", seq_len(sum(duplicated(ctab$page))))
  for (i in seq_along(concepts)) concepts[[i]]$page <- ctab$page[i]

  # Claims: one row per finding, read as stated in each step's tables (full-text codings already used there).
  ft3 <- names(d$coded3ft %||% list()); ft6 <- names(d$coded6ft %||% list())
  e <- d$find3; f <- d$find6; s <- d$stud7
  g <- function(df, n) if (!is.null(df[[n]])) df[[n]] else rep(NA_character_, nrow(df))   # a column an older or toy table lacks
  claims <- bind_rows(
    if (!is.null(e) && nrow(e)) tibble(step = "3", paperId = g(e, "paperId"), key = g(e, "key"), from_id = paste0("explanation:", g(e, "cluster")), to_id = "outcome",
      label = g(e, "predictor"), as_studied = g(e, "predictor_as_studied"), outcome_as_studied = NA_character_, finding = g(e, "finding"), evidence = g(e, "evidence"),
      result = g(e, "result"), counted = g(e, "cluster_result"), causal = g(e, "causal") %in% "TRUE", tested = NA_character_, relevance = NA_character_,
      read_from = ifelse(g(e, "paperId") %in% ft3, "full text", "abstract")),
    if (!is.null(f) && nrow(f)) tibble(step = "6", paperId = g(f, "paperId"), key = g(f, "key"), from_id = "predictor", to_id = paste0("effect:", g(f, "cluster")),
      label = g(f, "outcome"), as_studied = g(f, "predictor_as_studied"), outcome_as_studied = g(f, "outcome_as_studied"), finding = g(f, "finding"), evidence = g(f, "evidence"),
      result = g(f, "result"), counted = g(f, "cluster_result"), causal = g(f, "causal") %in% "TRUE", tested = g(f, "tested"), relevance = NA_character_,
      read_from = ifelse(g(f, "paperId") %in% ft6, "full text", "abstract")),
    if (!is.null(s) && nrow(s)) tibble(step = "7", paperId = g(s, "paperId"), key = g(s, "key"), from_id = "predictor", to_id = "outcome",
      label = g(s, "relevance_used"), as_studied = g(s, "predictor_as_studied"), outcome_as_studied = g(s, "outcome_as_studied"), finding = g(s, "key_finding"),
      evidence = g(s, "causal_identification"),
      result = g(s, "direction"), counted = { x <- unname(coalesce(DIR7[g(s, "direction")], "not reported")); ifelse(g(s, "relevance_used") == "direct_opposite" & x %in% names(FLIP_DIR), FLIP_DIR[x], x) },
      causal = g(s, "causal") %in% "TRUE", tested = ifelse(g(s, "relevance_used") == "direct_opposite", "opposite", NA_character_), relevance = g(s, "relevance_used"),
      read_from = g(s, "read_from")))
  if (!nrow(claims)) claims <- tibble(step = character(), paperId = character(), key = character(), from_id = character(), to_id = character(),
    label = character(), as_studied = character(), outcome_as_studied = character(), finding = character(), evidence = character(), result = character(),
    counted = character(), causal = logical(), tested = character(), relevance = character(), read_from = character())

  # Links: one row per pair of concepts with their evidence (verdicts are the steps' own, by rule).
  lk <- function(clus, step, from, to) if (is.null(clus) || !nrow(clus)) NULL else {
    clus <- clus[!g(clus, "cluster") %in% "ungrouped", ]
    rel <- if (step == "3") "explains" else "affects"
    tibble(step = step, from_id = from(g(clus, "cluster")), to_id = to(g(clus, "cluster")), relation = rel,
           studies = .n(g(clus, "studies")), inc = .n(g(clus, "inc")), dec = .n(g(clus, "dec")), nul = .n(g(clus, "nul")), mix = .n(g(clus, "mix")),
           causal_studies = .n(g(clus, "c_studies")), verdict = g(clus, "verdict"), verdict_causal = g(clus, "verdict_causal")) }
  direct <- filter(claims, step == "7", relevance %in% c("direct", "direct_opposite"))
  links <- bind_rows(lk(d$clus3, "3", function(x) paste0("explanation:", x), function(x) "outcome"),
                     lk(d$clus6, "6", function(x) "predictor", function(x) paste0("effect:", x)),
                     if (nrow(direct)) tibble(step = "7", from_id = "predictor", to_id = "outcome", relation = "direct test",
                       studies = n_distinct(direct$paperId), inc = n_distinct(direct$paperId[direct$counted == "increases"]),
                       dec = n_distinct(direct$paperId[direct$counted == "decreases"]), nul = n_distinct(direct$paperId[direct$counted == "null"]),
                       mix = n_distinct(direct$paperId[direct$counted == "mixed/conditional"]), causal_studies = n_distinct(direct$paperId[direct$causal]),
                       verdict = NA_character_, verdict_causal = NA_character_))

  if (!nrow(links)) links <- tibble(step = character(), from_id = character(), to_id = character(), relation = character(), studies = integer(), inc = integer(),
                                    dec = integer(), nul = integer(), mix = integer(), causal_studies = integer(), verdict = character(), verdict_causal = character())
  # Readings: every step's reading of every paper, abstract and full text apart.
  readings <- bind_rows(mem_readings_of(d$topic1, "1", "abstract"), mem_readings_of(d$coded3, "3", "abstract", "explanations"),
                        mem_readings_of(d$coded3ft, "3", "full text", "explanations"), mem_readings_of(d$topic4, "4", "abstract"),
                        mem_readings_of(d$coded6, "6", "abstract", "effects"), mem_readings_of(d$coded6ft, "6", "full text", "effects"),
                        mem_readings_of(d$coded7, "7", "abstract"), mem_readings_of(d$coded7ft, "7", "full text"),
                        mem_readings_of(d$comp7, "7", "abstract (compared)"), mem_readings_of(d$comp7ft, "7", "full text (compared)"))
  if (!nrow(readings)) readings <- mem_readings_of(list(list(paperId = "x")), "0", "")[0, ]

  # Papers: every paper some step read or drew a finding from, with its keys in the reports.
  ids <- unique(c(readings$paperId, claims$paperId))
  cols <- c("paperId", "title", "year", "authors", "venue", "citations", "doi", "found_by")
  meta <- bind_rows(lapply(Filter(Negate(is.null), d$meta), function(x) x[intersect(cols, names(x))])) %>%
    filter(paperId %in% ids) %>% distinct(paperId, .keep_all = TRUE)
  papers <- tibble(paperId = ids) %>% left_join(meta, by = "paperId")
  for (cc in setdiff(cols, names(papers))) papers[[cc]] <- NA_character_
  key_of <- function(x, step) { k <- distinct(filter(claims, step == !!step), paperId, key); k$key[match(papers$paperId, k$paperId)] }
  tkey <- function(tp) if (is.null(tp) || !"key" %in% names(tp)) NA_character_ else tp$key[match(papers$paperId, tp$paperId)]
  papers <- papers %>% mutate(key_E = key_of(claims, "3"), key_P = key_of(claims, "6"), key_S = key_of(claims, "7"),
                              key_T1 = tkey(d$tp1), key_T4 = tkey(d$tp4))
  on1 <- readings$paperId[readings$step %in% c("1", "4") & readings$about %in% "the subject"]
  papers$on_subject <- papers$paperId %in% c(claims$paperId, on1)
  papers$page <- NA_character_
  papers$page[papers$on_subject] <- mem_paper_pages(papers$authors[papers$on_subject], papers$year[papers$on_subject],
                                                    papers$title[papers$on_subject], papers$paperId[papers$on_subject])
  list(concepts = concepts, ctab = ctab, claims = claims, links = links, readings = readings, papers = papers,
       outcome = ox, predictor = px)
}

# ---- Lint: rules only ----------------------------------------------------------------------------------------
# 1 opposite findings on one link; 2 thin links and confident verdicts without a causal study; 3 abstract and full
# text disagree; 4 steps type a paper's design differently; 5 many findings fit no explanation or group of effects;
# 6 direct tests read only as abstracts.
LINT_RULES <- c(opposite = "Opposite findings", thin = "Thin evidence", no_causal = "Confident without a causal study",
                ft_disagrees = "Abstract and full text disagree", design = "Design read differently", ungrouped = "Findings without a place",
                abstract_only = "Direct test read only as an abstract")
mem_lint <- function(claims, links, readings, ctab = NULL, max_ungrouped = 0.2) {
  out <- list(); add <- function(rule, subject, papers, detail, concept = NA_character_) out[[length(out) + 1]] <<- tibble(rule = rule, concept = concept, subject = subject, papers = papers, detail = detail)
  nm <- function(id) if (is.null(ctab)) id else coalesce(ctab$name[match(id, ctab$id)], sub("^[a-z]+:", "", id))
  pids <- function(f, t, dir = NULL) { x <- claims[claims$from_id == f & claims$to_id == t & (is.null(dir) | claims$counted %in% dir), ]
    paste(unique(x$paperId), collapse = ";") }
  if (!is.null(links) && nrow(links)) for (i in seq_len(nrow(links))) { l <- links[i, ]
    what <- paste0(nm(l$from_id), " → ", nm(l$to_id), if (l$relation == "direct test") " (direct tests)" else "")
    cid <- if (l$step == "3") l$from_id else if (l$step == "6") l$to_id else "predictor"
    if (isTRUE(l$inc >= 2 & l$dec >= 2 & min(l$inc, l$dec) >= 0.2 * (l$inc + l$dec))) add("opposite", what, pids(l$from_id, l$to_id, c("increases", "decreases")),
                                             sprintf("%d studies find an increase, %d a decrease", l$inc, l$dec), cid)
    if (isTRUE(l$studies <= 2)) add("thin", what, pids(l$from_id, l$to_id), sprintf("rests on %d paper%s", l$studies, if (l$studies == 1) "" else "s"), cid)
    if (isTRUE(grepl("^confident", l$verdict) & l$causal_studies == 0)) add("no_causal", what, pids(l$from_id, l$to_id),
                                             paste0(l$verdict, ", from correlational studies only"), cid) }
  if (!is.null(readings) && nrow(readings)) {
    r <- readings %>% filter(step %in% c("3", "6", "7"), basis %in% c("abstract", "full text"))
    # A full text that only adds a direction the abstract did not report is no disagreement: flagged are a changed role
    # or relevance, and directions that leave none of the abstract's increases or decreases standing.
    dirs <- function(x) intersect(strsplit(coalesce(x, ""), ", ")[[1]], c("increases", "decreases"))
    both <- r %>% group_by(step, paperId) %>% filter(n_distinct(basis) == 2) %>%
      mutate(what = if (isTRUE(step[1] == "7")) relevance else role) %>%
      summarise(ra = first(what[basis == "abstract"]), rf = first(what[basis == "full text"]),
                da = first(results[basis == "abstract"]), df = first(results[basis == "full text"]), .groups = "drop")
    flip <- vapply(seq_len(nrow(both)), function(i) { a <- dirs(both$da[i]); f <- dirs(both$df[i]); length(a) > 0 && length(f) > 0 && !length(intersect(a, f)) }, TRUE)
    both <- both[coalesce(both$ra != both$rf, FALSE) | flip, ]
    for (i in seq_len(nrow(both))) add("ft_disagrees", paste("step", both$step[i]), both$paperId[i],
      sprintf("step %s, abstract: %s%s; full text: %s%s", both$step[i], both$ra[i], if (!is.na(both$da[i]) && nzchar(both$da[i])) paste0(" (", both$da[i], ")") else "",
              both$rf[i], if (!is.na(both$df[i]) && nzchar(both$df[i])) paste0(" (", both$df[i], ")") else ""))
    # Designs: only an experiment in one step and an observational study in another matters for the evidence.
    kind <- function(x) ifelse(grepl("experiment", x), "experiment", ifelse(grepl("observational|longitudinal|content", x), "observational", NA))
    used <- r %>% group_by(step, paperId) %>% arrange(desc(basis == "full text"), .by_group = TRUE) %>% slice(1) %>% ungroup() %>%
      mutate(k = kind(design)) %>% filter(!is.na(k))
    diff <- used %>% group_by(paperId) %>% filter(n_distinct(k) > 1) %>%
      summarise(detail = paste(sprintf("step %s: %s", step, design), collapse = "; "), .groups = "drop")
    for (i in seq_len(nrow(diff))) add("design", "design", diff$paperId[i], diff$detail[i])
  }
  if (nrow(claims)) for (st in c("3", "6")) { x <- claims[claims$step == st, ]
    ung <- grepl(":ungrouped$", if (st == "3") x$from_id else x$to_id)
    if (nrow(x) && mean(ung) > max_ungrouped) add("ungrouped", paste("step", st), paste(unique(x$paperId[ung]), collapse = ";"),
      sprintf("%.0f%% of the findings (%d of %d) fit no %s", 100 * mean(ung), sum(ung), nrow(x), if (st == "3") "explanation" else "group of effects")) }
  ao <- claims %>% filter(step == "7", relevance %in% c("direct", "direct_opposite"), read_from %in% "abstract")
  for (i in seq_len(nrow(ao))) add("abstract_only", "direct test", ao$paperId[i], "read only as an abstract; its full text would settle the coding")
  if (!length(out)) return(tibble(rule = character(), concept = character(), subject = character(), papers = character(), detail = character()))
  distinct(bind_rows(out))
}

# ---- Summaries: the only model requests of the memory --------------------------------------------------------
mem_summaries <- function(m, mem, tier, make = TRUE) {
  f <- file.path(mem, "summaries.json"); old <- .mj(f) %||% list()
  cand <- m$ctab %>% filter(kind %in% c("explanation", "effect"))
  n_pap <- vapply(cand$id, function(id) n_distinct(m$claims$paperId[m$claims$from_id == id | m$claims$to_id == id]), 0L)
  cand <- cand[n_pap >= 3, ] %>% mutate(n = n_pap[n_pap >= 3]) %>% arrange(desc(n))
  cand <- head(cand, SUMMARY_CAP[[if (tier %in% names(SUMMARY_CAP)) tier else "fast"]])
  items <- lapply(seq_len(nrow(cand)), function(i) {
    c1 <- cand[i, ]; cl <- m$claims[m$claims$from_id == c1$id | m$claims$to_id == c1$id, ]
    cl <- head(cl[order(!cl$causal), ], 40)
    lines <- sprintf("[%s] %s: %s (%s; counted as: %s%s)", cl$key, .cell(cl$as_studied), .cell(cl$finding), cl$evidence, cl$counted,
                     ifelse(cl$tested %in% c("opposite", "variant"), paste0("; ", cl$tested, " of the predictor"), ""))
    about <- if (c1$kind == "explanation") sprintf("'%s' as an explanation of %s", c1$name, m$outcome) else
      sprintf("the effect of %s on '%s'", m$predictor, c1$name)
    list(id = c1$id, keys = unique(cl$key), basis = .md5(c(MEMORY_VERSION, about, c1$definition, lines)), about = about, definition = c1$definition, lines = lines,
         rule = sprintf("%d studies: %d increase, %d decrease, %d null, %d mixed; %d with a causal design.", n_distinct(cl$paperId),
                        sum(cl$counted == "increases"), sum(cl$counted == "decreases"), sum(cl$counted == "null"), sum(cl$counted == "mixed/conditional"),
                        n_distinct(cl$paperId[cl$causal]))) })
  keep <- Filter(function(it) identical(old[[it$id]]$basis, it$basis), items)
  todo <- Filter(function(it) !identical(old[[it$id]]$basis, it$basis), items)
  new <- list()
  if (make && length(todo) && exists("llm_map") && exists("llm_json")) {
    ask <- function(it) {
      cited_ok <- function(txt) { k <- keys_cited(txt)
        length(k) > 0 && all(k %in% it$keys) && length(strsplit(txt, "\\s+")[[1]]) <= 220 }
      prompt <- paste0("Summarize in at most 150 words what these coded findings say about ", it$about, ".\nDefinition: ", it$definition,
        "\n\nFindings (key in brackets; 'counted as' is the direction read for MORE of it):\n", paste(it$lines, collapse = "\n"),
        "\n\nCite studies only by the keys given, e.g. [", it$keys[1], "]. Use only these findings; do not add studies from memory. ",
        "Say where results disagree and which rest on causal designs. The studies were selected in fixed shares of designs, ",
        "so say nothing about how common a design is in the field.")
      sch <- list(type = "object", properties = list(summary = list(type = "string")), required = list("summary"), additionalProperties = FALSE)
      for (try in 1:2) {
        res <- tryCatch(llm_json(prompt, sch, system = "You are a careful social scientist keeping the notes of a literature review.", effort = "low"),
                        error = function(e) NULL)
        txt <- trimws(.s(res$summary))
        if (!is.na(txt) && cited_ok(txt)) return(list(id = it$id, basis = it$basis, text = txt, by = attr(res, "model") %||% "model"))
        prompt <- paste0(prompt, "\n\nYour last answer cited keys not in the list or was too long. Cite only: ", paste(it$keys, collapse = ", "), ".")
      }
      list(id = it$id, basis = it$basis, text = it$rule, by = "rule (the model's summary did not pass the citation check)")
    }
    res <- if (exists("llm_map")) llm_map(todo, ask) else lapply(todo, ask)
    new <- Filter(function(x) is.list(x) && !is.null(x$id), unname(res))
    names(new) <- vapply(new, `[[`, "", "id")
  }
  out <- c(old[vapply(keep, `[[`, "", "id")], new)
  if (length(out) || file.exists(f)) write_json(out, f, auto_unbox = TRUE, pretty = TRUE)
  out
}

# ---- Pages --------------------------------------------------------------------------------------------------
.fm <- function(x) c("---", paste0(names(x), ": ", vapply(x, function(v) as.character(toJSON(if (length(v) > 1) v else unlist(v) %||% "", auto_unbox = TRUE)), "")), "---", "")
.bul <- function(x) if (length(unlist(x))) paste0("- ", unlist(x)) else "_None._"
.sec <- function(md, n = 1) { if (is.null(md) || is.na(md)) return(NULL); l <- strsplit(md, "\n")[[1]]; h <- grep("^### ", l)
  if (!length(h)) return(head(l, 12)); end <- if (length(h) > n) h[n + 1] - 1 else length(l); l[h[n]:end] }

mem_pages <- function(m, d, lint, sums, wiki, mem) {
  unlink(wiki, recursive = TRUE); dir.create(file.path(wiki, "concepts"), recursive = TRUE); dir.create(file.path(wiki, "papers"))
  P <- m$papers; C <- m$ctab; cl <- m$claims
  ppage <- function(id) P$page[match(id, P$paperId)]
  cpage <- function(id) C$page[match(id, C$id)]
  cite <- function(id) { i <- match(id, P$paperId); a <- sub(";.*", "", P$authors[i]); a <- ifelse(grepl(";", P$authors[i]), paste(a, "et al."), a)
    sprintf("%s (%s)", ifelse(is.na(a), "?", a), ifelse(is.na(P$year[i]), "n.d.", P$year[i])) }
  plink <- function(id) wlink(ppage(id), cite(id))
  keylink <- function(txt) { if (!length(txt)) return(txt); mm <- gregexpr(KEY_GROUP_RX, txt)
    regmatches(txt, mm) <- lapply(regmatches(txt, mm), function(gs) vapply(gs, function(g) {
      ks <- regmatches(g, gregexpr("[A-Z]+[0-9]+", g))[[1]]; pg <- ppage(cl$paperId[match(ks, cl$key)])
      paste0("(", paste(ifelse(is.na(pg), ks, paste0("[[", pg, "|", ks, "]]")), collapse = ", "), ")") }, ""))
    txt }
  lint_lines <- function(rows) if (!nrow(rows)) character() else c("## Flags", "", sprintf("- **%s:** %s", LINT_RULES[rows$rule], rows$detail), "")
  lint_ids <- strsplit(lint$papers, ";")
  ev_table <- function(x) if (!nrow(x)) "_No findings._" else c("| Key | Study | As studied | Finding | Evidence | Counted as |", "|---|---|---|---|---|---|",
    sprintf("| %s | %s | %s | %s | %s | %s%s |", .cell(x$key), plink(x$paperId), .cell(x$as_studied), .cell(x$finding), .cell(x$evidence), .cell(x$counted),
            ifelse(x$tested %in% c("opposite", "variant"), paste0(" (", x$tested, ")"), "")))

  # Concept pages
  for (cc in m$concepts) {
    id <- cc$id; row <- C[C$id == id, ]
    x <- cl[cl$from_id == id | cl$to_id == id, ]
    if (id %in% c("outcome", "predictor")) x <- x[x$step == "7", ]
    lk <- m$links[m$links$from_id == id | m$links$to_id == id, ]
    own_lint <- lint[lint$concept %in% id, ]
    body <- switch(cc$kind,
      outcome = c(sprintf("_The outcome of this review (steps 1-3)._"), "", "**Definition:** ", .s(cc$definition), "",
        if (!is.null(cc$scope)) c("**For individual persons (step 2):** ", .s(cc$scope$individual_definition), "", "**Includes:**", .bul(cc$scope$includes), "",
                                  "**Excludes:**", .bul(cc$scope$excludes), "", "**Variants:**", .bul(cc$scope$variants), ""),
        "**Names searched:** ", paste(unlist(cc$names), collapse = "; "), "", "**Survey item:** ", .s(cc$survey_item), "",
        "## How the field understands it (step 1)", "", .bul(cc$understandings), "", "**Traditions:**", .bul(cc$traditions), "",
        "## Explanations (step 3)", "", { e <- C[C$kind == "explanation", ] %>% arrange(desc(studies))
          if (nrow(e)) sprintf("- %s — %s studies; %s; causal: %s", wlink(e$page, e$name), e$studies, .cell(e$verdict), .cell(e$verdict_causal)) else "_None yet._" }, ""),
      predictor = c("_The predictor of the researcher's mechanism (steps 4-6)._", "", "**Definition:** ", .s(cc$definition), "",
        "**Mechanism:** ", .s(cc$mechanism), "",
        if (!is.null(cc$scope)) c("**For individual persons (step 5):** ", .s(cc$scope$individual_definition), "", "**Includes:**", .bul(cc$scope$includes), "",
                                  "**Excludes:**", .bul(cc$scope$excludes), "", "**Variants (never counted as the predictor):**", .bul(cc$scope$variants), ""),
        "**Phrases searched:** ", paste(unlist(cc$names), collapse = "; "), "", "**Opposite:** ", paste(unlist(cc$opposite), collapse = "; "), "",
        "## How the field understands it (step 4)", "", .bul(cc$understandings), "",
        "## What it affects (step 6)", "", { e <- C[C$kind == "effect", ] %>% arrange(desc(studies))
          if (nrow(e)) sprintf("- %s — %s studies; %s; causal: %s", wlink(e$page, e$name), e$studies, .cell(e$verdict), .cell(e$verdict_causal)) else "_None yet._" }, "",
        sprintf("## Direct tests on %s (step 7)", wlink(C$page[C$id == "outcome"], m$outcome)), ""),
      c(sprintf("_%s, family: %s._", if (cc$kind == "explanation") paste("Explanation of", wlink(cpage("outcome"), m$outcome)) else paste("Effect of", wlink(cpage("predictor"), m$predictor)), .cell(cc$family)), "",
        "**Definition:** ", .s(cc$definition), "", if (!is.null(cc$excludes)) c("**Excludes:** ", .s(cc$excludes), ""),
        if (nrow(lk)) c(sprintf("**Evidence:** %s studies: %s ↑ · %s ↓ · %s null · %s mixed; %s causal. Verdict: %s; from causal studies: %s.",
                                lk$studies[1], lk$inc[1], lk$dec[1], lk$nul[1], lk$mix[1], lk$causal_studies[1], .cell(lk$verdict[1]), .cell(lk$verdict_causal[1])), ""),
        if (!is.null(sums[[id]])) c("## Summary", "", keylink(sums[[id]]$text), "", sprintf("_Written by %s from the findings below; check it against them._", sums[[id]]$by), ""),
        { fam <- C[C$kind == cc$kind & C$family == .s(cc$family) & C$id != id, ]; if (nrow(fam)) c("**Same family:** ", paste(wlink(fam$page, fam$name), collapse = " · "), "") }))
    writeLines(c(.fm(list(kind = cc$kind, name = cc$name, family = .s(cc$family), studies = row$studies, verdict = row$verdict, verdict_causal = row$verdict_causal)),
                 paste("#", cc$name), "", body, "## Findings", "", ev_table(x), "", lint_lines(own_lint)),
               file.path(wiki, "concepts", paste0(cc$page, ".md")))
  }

  # Paper pages: every paper with a reading on the subject
  R <- m$readings; fd <- c(d$fd3 %||% list(), d$fd6 %||% list())
  for (i in which(!is.na(P$page))) {
    p <- P[i, ]; r <- R[R$paperId == p$paperId, ]; x <- cl[cl$paperId == p$paperId, ]
    rd <- function(st, f) { y <- r[r$step == st, ]; if (!nrow(y)) return(NULL)
      unlist(lapply(seq_len(nrow(y)), function(j) c(sprintf("_Read from the %s%s._", y$basis[j], if (!is.na(y$model[j])) paste0(" by ", y$model[j]) else ""), f(y[j, ]), ""))) }
    fx <- function(st) { y <- x[x$step == st, ]; if (!nrow(y)) return(NULL)
      other <- if (st == "3") y$from_id else y$to_id
      c(sprintf("- %s: %s — %s _(%s; counted as %s%s)_", wlink(cpage(other), sub("^[a-z]+:", "", other)), .cell(y$as_studied), .cell(y$finding), .cell(y$evidence), y$counted,
                ifelse(y$tested %in% c("opposite", "variant"), paste0("; ", y$tested, " of the predictor"), "")), "") }
    dirs <- fd[[p$paperId]]
    own <- lint[vapply(lint_ids, function(v) p$paperId %in% v, TRUE), ]
    writeLines(c(.fm(list(kind = "paper", title = .s(p$title), year = .s(p$year), authors = .s(p$authors), doi = .s(p$doi), paperId = p$paperId,
                          found_by = .s(p$found_by), keys = unlist(na.omit(c(p$key_T1, p$key_E, p$key_T4, p$key_P, p$key_S))))),
      paste0("# ", .cell(p$title), " (", .cell(p$year), ")"), "", paste0(.cell(p$authors), ". ", .cell(p$venue), if (!is.na(p$doi)) paste0(". https://doi.org/", p$doi)), "",
      sprintf("Found by: %s. Keys in the reports: %s.", .cell(p$found_by),
              .cell(paste(na.omit(c(if (!is.na(p$key_T1)) paste("step 1", p$key_T1), p$key_E, if (!is.na(p$key_T4)) paste("step 4", p$key_T4), p$key_P, p$key_S)), collapse = ", "))), "",
      if (any(r$step == "1")) c("## Step 1: reading of the field", "", rd("1", function(y) sprintf("%s; %s; %s. %s %s", .cell(y$about), .cell(y$approach), .cell(y$level), .cell(y$understanding), if (!is.na(y$claim)) paste("Claim:", y$claim) else ""))),
      if (any(r$step == "3")) c("## Step 3: coded as explaining the outcome", "", rd("3", function(y) sprintf("Role: %s. Design: %s. Context: %s.", .cell(y$role), .cell(y$design), .cell(y$context))), fx("3")),
      if (any(r$step == "4")) c("## Step 4: reading of the predictor's field", "", rd("4", function(y) sprintf("%s; %s; %s. %s", .cell(y$about), .cell(y$approach), .cell(y$level), .cell(y$understanding)))),
      if (any(r$step == "6")) c("## Step 6: coded for effects of the predictor", "", rd("6", function(y) sprintf("Role: %s. Design: %s. Context: %s.", .cell(y$role), .cell(y$design), .cell(y$context))), fx("6")),
      if (any(x$step == "7")) { y <- x[x$step == "7", ][1, ]; c("## Step 7: compared with the researcher's question", "",
        sprintf("Relevance: **%s**. Predictor as studied: %s. Outcome as studied: %s. Direction: %s; identification: %s. Read from the %s.", y$relevance, .cell(y$as_studied), .cell(y$outcome_as_studied), .cell(y$result), .cell(y$evidence), y$read_from), "",
        .cell(y$finding), "") },
      if (length(dirs$future_directions)) c("## Future directions the authors state", "", .bul(dirs$future_directions), ""),
      if (length(dirs$limitations)) c("## Limitations the authors state", "", .bul(dirs$limitations), ""),
      lint_lines(own)), file.path(wiki, "papers", paste0(p$page, ".md")))
  }

  # Lint pages
  who <- function(ids) { v <- unique(unlist(strsplit(ids, ";"))); v <- v[!is.na(v) & v != ""]; if (!length(v)) "" else paste(plink(head(v, 12)), collapse = ", ") }
  lpage <- function(rules, title, intro) {
    x <- lint[lint$rule %in% rules, ]
    c(.fm(list(kind = "lint", rules = rules, flags = nrow(x))), paste("#", title), "", intro, "",
      if (!nrow(x)) "_Nothing flagged._" else unlist(lapply(rules, function(r) { y <- x[x$rule == r, ]; if (!nrow(y)) return(NULL)
        c(paste("##", LINT_RULES[[r]]), "", sprintf("- **%s:** %s. %s", .cell(y$subject), y$detail, vapply(y$papers, who, "")), "") })))
  }
  writeLines(lpage(c("opposite", "ft_disagrees", "design"), "Contradictions",
                   "_Found by rules over the records: where findings, or two readings of one paper, disagree._"), file.path(wiki, "contradictions.md"))
  themes <- c(d$themes3 %||% list(), d$themes6 %||% list())
  writeLines(c(lpage(c("thin", "no_causal", "ungrouped"), "Open questions",
                     "_Where the evidence is thin, only correlational, or has no place in the explanations. The authors' own future directions follow._"),
               "## Future directions the authors state, by theme", "",
               if (length(themes)) unlist(lapply(themes, function(t) c(paste0("- **", .s(t$theme), ":** ", .s(t$summary))))) else "_None found._"),
             file.path(wiki, "questions.md"))
  writeLines(lpage("abstract_only", "Reading list", "_Papers whose full text would settle a coding that matters most._"), file.path(wiki, "reading_list.md"))

  # Dreams (R/dream.R): every proposal with its fate; accepted moderators and indirect paths join the lint pages; traditions get pages.
  dreams <- lapply(setNames(nm = c("step1", "step3", "step4", "step6", "step7")), function(pt) .mj(file.path(mem, "dreams", paste0(pt, ".json"))))
  dreams <- Filter(Negate(is.null), dreams)
  trad_pages <- character()
  if (length(dreams)) {
    dir.create(file.path(wiki, "traditions"), showWarnings = FALSE)
    acc <- function(pt, type) Filter(function(p) identical(p$type, type) && identical(p$fate, "accepted"), dreams[[pt]]$proposals %||% list())
    for (t in acc("step1", "traditions")) { pg <- paste0("tradition-", mem_slug(t$name)); trad_pages[t$name] <- pg
      ids <- unlist(t$papers); ids <- ids[ids %in% P$paperId[!is.na(P$page)]]
      writeLines(c(.fm(list(kind = "tradition", name = t$name, papers = as.integer(t$n_papers))), paste("#", t$name), "",
                   sprintf("_A research tradition in the literature on %s, grouped by a language model from the readers' labels and kept where a second, blind sorting agreed (dream after step 1)._",
                           wlink(cpage("outcome"), m$outcome)), "", .s(t$description), "", "**Labels:** ", paste(unlist(t$check$labels_agreed), collapse = "; "), "",
                   sprintf("## Papers (%d read, %d with a page)", as.integer(t$n_papers), length(ids)), "", if (length(ids)) paste0("- ", plink(ids)) else "_None with a page._"),
                 file.path(wiki, "traditions", paste0(pg, ".md")))
    }
    mods <- unlist(lapply(c("step3", "step6", "step7"), function(pt) vapply(acc(pt, "moderator"), function(x) paste0("- ", keylink(.s(x$line)), " _(", sub("step", "after step ", pt), ")_"), "")))
    if (length(mods)) cat(c("", "## Moderators that split opposite findings (dreams)", "",
      "_A question about the studies, proposed by a language model and answered for each study without its result; kept when the yes and no sides point different ways._", "", mods, ""),
      file = file.path(wiki, "contradictions.md"), sep = "\n", append = TRUE)
    paths <- acc("step7", "indirect_path")
    if (length(paths)) cat(c("", "## Indirect paths (dreams)", "",
      vapply(paths, function(x) sprintf("- %s → %s (step 6: %s) and %s → %s (step 3: %s): implied %s.", wlink(cpage("predictor"), m$predictor),
        wlink(cpage(paste0("effect:", x$mediator)), x$mediator), x$predictor_to_mediator$direction, wlink(cpage(paste0("explanation:", x$explanation)), x$explanation),
        wlink(cpage("outcome"), m$outcome), x$mediator_to_outcome$direction, x$implied), ""), ""), file = file.path(wiki, "questions.md"), sep = "\n", append = TRUE)
    lines <- unlist(lapply(names(dreams), function(pt) { ps <- dreams[[pt]]$proposals %||% list(); if (!length(ps)) return(NULL)
      c(paste("##", sub("step", "After step ", pt)), "", vapply(ps, function(x) sprintf("- **%s** %s: %s%s", .s(x$fate), DREAM_TYPE_NAMES[[.s(x$type)]] %||% .s(x$type),
        .cell(.s(x$name %||% x$concept %||% x$mediator %||% x$proposal$path)),
        if (!is.null(x$proposal$question)) paste0(" — \"", .s(x$proposal$question), "\"") else if (!is.null(x$relation)) paste0(" — ", .s(x$relation), if (!is.null(x$explanation)) paste0(" of ", x$explanation)) else ""), ""), "") }))
    tp <- dreams$step6$topup
    writeLines(c(.fm(list(kind = "dreams", proposals = sum(vapply(dreams, function(d) length(d$proposals %||% list()), 0L)))), "# Dreams", "",
      "_Proposals a language model made from this run's memory. Each counts only when a check by code accepts it: a blind second request agrees, or a question answered without the results splits opposite findings. Details in `memory/dreams/`._", "",
      if (!is.null(tp)) c(sprintf("**Reading list after step 6:** %s studies coded, %s of them test effects of the predictor.", .s(tp$added), .s(tp$testing)), ""),
      if (length(trad_pages)) c("**Traditions:** ", paste(wlink(trad_pages, names(trad_pages)), collapse = " · "), ""), lines), file.path(wiki, "dreams.md"))
  }

  # Overview and index
  n_on <- sum(!is.na(P$page))
  st <- c(`1` = !is.null(d$r1), `3` = d$has3, `4` = !is.null(d$r2), `6` = d$has6, `7` = d$has7)
  writeLines(c(.fm(list(kind = "overview", tier = d$tier, built = format(Sys.time(), "%Y-%m-%d %H:%M"))),
    paste("# Overview:", m$predictor, "→", m$outcome), "",
    sprintf("_Tier **%s**. Steps with saved results: %s. %d papers have a page (%d read in all), %d findings, %d flags._", d$tier,
            paste(names(st)[st], collapse = ", "), n_on, nrow(P), nrow(cl), nrow(lint)), "",
    sprintf("- Outcome: %s", wlink(cpage("outcome"), m$outcome)), if (!is.null(d$r2)) sprintf("- Predictor: %s", wlink(cpage("predictor"), m$predictor)),
    "- [[contradictions]] · [[questions]] · [[reading_list]] · [[index]]", "",
    "Reports: `outcome/report.md`, `predictor/report.md`, `link/report.md` in the output folder.", "",
    if (d$has3) c("## What explains the outcome (from step 3's discussion)", "", keylink(.sec(d$syn3)), ""),
    if (d$has6) c("## What the predictor affects (from step 6's discussion)", "", keylink(.sec(d$syn6)), ""),
    if (d$has7) c("## Has the relationship been tested? (from step 7's discussion)", "", keylink(.sec(d$syn7)), ""),
    "_The studies were selected in fixed shares of designs: never read the mix of designs as a fact about the field._"),
    file.path(wiki, "overview.md"))
  notes <- list.files(file.path(mem, "notes"), "\\.md$")
  grp <- function(kind) { e <- C[C$kind == kind, ] %>% arrange(coalesce(family, ""), desc(studies)); if (!nrow(e)) return("_None._")
    unlist(lapply(split(e, coalesce(e$family, "")), function(f) c(if (f$family[1] != "") paste0("**", f$family[1], "**"), sprintf("- %s — %s studies; %s", wlink(f$page, f$name), .cell(f$studies), .cell(f$verdict)), ""))) }
  pl <- P[!is.na(P$page), ] %>% arrange(desc(.n(citations)))
  what <- function(id) { y <- R[R$paperId == id, ]; s <- cl$step[cl$paperId == id]
    paste(c(if (any(y$step == "1" & y$about %in% "the subject")) "field of the outcome", if ("3" %in% s) "explains the outcome",
            if (any(y$step == "4" & y$about %in% "the subject")) "field of the predictor", if ("6" %in% s) "effects of the predictor",
            if ("7" %in% s) paste("step 7:", cl$relevance[cl$paperId == id & cl$step == "7"][1])), collapse = "; ") }
  writeLines(c(.fm(list(kind = "index", pages = nrow(C) + nrow(pl) + 5)), "# Index", "",
    "_Catalogue of the memory. Pages are rebuilt from the records after every step; put your own notes in `memory/notes/`._", "",
    "## Start", "", "- [[overview]]", paste0("- [[contradictions]] · [[questions]] · [[reading_list]] · [[log]]", if (length(dreams)) " · [[dreams]]" else ""), "",
    if (length(trad_pages)) c("## Research traditions (dream after step 1)", "", paste0("- ", wlink(trad_pages, names(trad_pages))), ""),
    "## Concepts", "", sprintf("- %s (outcome)", wlink(cpage("outcome"), m$outcome)), if (!is.null(d$r2)) sprintf("- %s (predictor)", wlink(cpage("predictor"), m$predictor)), "",
    "### Explanations of the outcome (step 3)", "", grp("explanation"), "", "### Effects of the predictor (step 6)", "", grp("effect"), "",
    if (length(notes)) c("## Notes", "", sprintf("- `notes/%s`", notes), ""),
    sprintf("## Papers (%d, most cited first)", nrow(pl)), "",
    if (nrow(pl)) sprintf("- %s: %s — %s", wlink(pl$page, cite(pl$paperId)), .cell(pl$title), vapply(pl$paperId, what, "")) else "_None._"),
    file.path(wiki, "index.md"))
}

DREAM_TYPE_NAMES <- c(traditions = "tradition", moderator = "moderator", same_as_predictor = "explanation matched to the predictor",
                      same_variable = "effect matched to an explanation", indirect_path = "indirect path")
MEMORY_SCHEMA <- c("# The memory of this run", "",
  "Built by `R/memory.R` from the files the steps save; rebuilt in full after each step and by `Rscript run_workflow.R memory`",
  "(with `LIT_OUTPUT=<this output folder>`). It belongs to this run only: runs in other tiers have their own.", "",
  "## Layout", "",
  "- `records/` (the memory itself, made by code):",
  "  - `papers.csv`: every paper a step read or drew a finding from; keys in the reports (T step 1/4, E step 3, P step 6, S step 7); `page` if it has one.",
  "  - `readings.csv`: each step's reading of each paper; `basis` abstract or full text (both are kept).",
  "  - `claims.csv`: each finding: `from_id` → `to_id` (concept ids), `counted` = the direction for MORE of `from_id`, as the reports count it.",
  "  - `links.csv`: each pair of concepts with its counts and the steps' rule-based verdicts.",
  "  - `concepts.json`: the outcome, the predictor, each explanation (step 3) and each group of effects (step 6).",
  "  - `lint.csv`: flags found by rules (opposite findings, thin evidence, disagreeing readings, and so on).",
  "- `wiki/` (rendered from the records; do not edit, it is overwritten): `index.md` first, then concept and paper pages. Open the folder in Obsidian.",
  "- `summaries.json`: short summaries of the most studied concepts by a language model; every citation is checked against the concept's findings.",
  "- `dreams/`: proposals a language model made from the memory and how the code checked them (since 0.6).",
  "- `notes/`: yours. Never touched by the build, listed in the index.", "",
  "## Querying", "",
  "Read `wiki/index.md`, then the pages it links. For counts, use the CSVs in `records/`. Pages cite papers by",
  "report keys; claims carry `paperId`. File answers worth keeping in `notes/` as Markdown with `[[page]]` links.", "",
  "## Caveats", "",
  "Everything here rests on the language model's codings in the steps. The studies were selected in fixed shares",
  "of designs, so the mix of designs is not a fact about the field.")

# ---- The build ----------------------------------------------------------------------------------------------
memory_build <- function(root = Sys.getenv("LIT_OUTPUT", "output"), summaries = FALSE, quiet = FALSE) {
  if (!memory_on()) return(invisible(NULL))
  t0 <- Sys.time()
  d <- mem_load(root)
  if (is.null(d$r1)) return(invisible(NULL))
  mem <- file.path(root, "memory"); rec <- file.path(mem, "records"); wiki <- file.path(mem, "wiki")
  dir.create(rec, recursive = TRUE, showWarnings = FALSE); dir.create(file.path(mem, "notes"), showWarnings = FALSE)
  m <- mem_records(d)
  lint <- mem_lint(m$claims, m$links, m$readings, m$ctab)
  m$lint <- lint
  for (x in c("papers", "readings", "claims", "links")) write.csv(m[[x]], file.path(rec, paste0(x, ".csv")), row.names = FALSE)
  write.csv(lint, file.path(rec, "lint.csv"), row.names = FALSE)
  write_json(list(note = "Concepts of this run, from the steps' saved results.", version = MEMORY_VERSION, concepts = m$concepts),
             file.path(rec, "concepts.json"), auto_unbox = TRUE, pretty = TRUE, null = "null", na = "null")
  sums <- mem_summaries(m, mem, d$tier, make = summaries)
  mem_pages(m, d, lint, sums, wiki, mem)
  writeLines(MEMORY_SCHEMA, file.path(mem, "SCHEMA.md"))
  steps <- c(`1-2` = !is.null(d$r1), `3` = d$has3, `4-5` = !is.null(d$r2), `6` = d$has6, `7` = d$has7)
  entry <- sprintf("## [%s] build | steps %s | %s tier | %d papers, %d with a page, %d findings, %d flags, %d summaries",
                   format(Sys.time(), "%Y-%m-%d %H:%M"), paste(names(steps)[steps], collapse = ", "), d$tier, nrow(m$papers),
                   sum(!is.na(m$papers$page)), nrow(m$claims), nrow(lint), length(sums))
  logf <- file.path(mem, "log.md")
  old <- if (file.exists(logf)) readLines(logf, warn = FALSE) else c("# Log", "", "_One line per build of the memory, newest last._", "")
  writeLines(c(old, entry), logf); file.copy(logf, file.path(wiki, "log.md"), overwrite = TRUE)
  if (!quiet) message(sprintf("  Memory: %d papers (%d pages), %d findings, %d concepts, %d flags in %s (%.0f s)", nrow(m$papers),
                              sum(!is.na(m$papers$page)), nrow(m$claims), nrow(m$ctab), nrow(lint), mem, as.numeric(difftime(Sys.time(), t0, units = "secs"))))
  invisible(m)
}
# For the step scripts: build, never stop the step.
memory_update <- function(root, summaries = TRUE) if (memory_on()) tryCatch(memory_build(root, summaries = summaries),
  error = function(e) { message("  The memory could not be built (", conditionMessage(e), "); the step's results are unaffected."); NULL })

# The closing line of each report.
memory_pointer <- function() if (memory_on()) c("", "_This run's memory, with a page for every concept and every paper read on the subject: `memory/wiki/index.md` in the output folder (rebuilt after each step; Obsidian opens the folder as a vault; see `memory/SCHEMA.md`)._") else character()
# Report lines for the open questions (step 7's report).
memory_report_lines <- function(m) {
  if (is.null(m) || is.null(m$lint)) return(c("_The memory was not built (LIT_MEMORY=0 or an error)._"))
  n <- table(factor(m$lint$rule, names(LINT_RULES)))
  c("_Found by rules over the run's memory (`memory/wiki/`, open `index.md`; details in `contradictions.md`, `questions.md`, `reading_list.md`)._", "",
    "| Flag | Count |", "|---|---|", sprintf("| %s | %d |", LINT_RULES, as.integer(n)))
}
