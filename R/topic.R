# topic.R -- shared code of the two exploring steps (1 OUTCOME TOPIC, 4 PREDICTOR TOPIC) and the two
# narrowing steps (2 OUTCOME CONCEPT, 5 PREDICTOR CONCEPT).
#
# Exploring: the language model reads a sample of the papers found, weighted toward reviews, theoretical
# and qualitative work (which the coded steps 3 and 6 leave out as not empirical), and says for each: its
# approach, the level it works at, and how it understands the subject. From these it writes a map of the field.
# Narrowing: from the user's own wording and that map, the model states the subject as a property of
# individual persons: what counts, what does not, and which neighbouring forms are variants. The user's
# definition stays in charge; the narrowed scope is added to the coding instructions of steps 3 and 6
# and the report says where it departs from the input.
#
# Functions take everything as arguments (source() puts them in the global environment).
# Needs R/llm.R, R/studies.R, R/coding.R (enum, str_f, df_rows) and R/semantic_scholar_lit_review.R (cite_md).

TOPIC_VERSION <- 1         # bump when the reading prompt or schema changes
FOCUS_VERSION <- 2         # bump when the narrowing prompt or schema changes
TOPIC_MAX   <- c(fast = 120, middle = 360, slow = 720)       # papers read per exploring step (a fifth more since 0.4.0, for papers found by tags)
TOPIC_SHARES <- c(review = 1/4, theory = 1/4, qualitative = 1/4, other = 1/4)
TOPIC_BATCH <- 8           # papers per request
TOPIC_MAP_LINES <- 300     # most papers shown to the model when it writes the map
# Words that find theoretical, qualitative and review work: steps 1 and 4 add them to the subject's phrases in one more search.
TOPIC_WORDS <- paste("(theor* | concept* | framework* | qualitative | interview* | ethnograph* | discourse* | narrative* |",
                     "critique | critical | meaning* | histor* | review)")
APPROACHES <- c("theoretical", "qualitative", "quantitative", "mixed methods", "review", "other")
LEVELS <- c("individual", "interpersonal or group", "organization or institution", "society or system", "several levels", "unclear")

# Kind of paper, by words in title and abstract; only used to pick the sample (the model then says what each is).
topic_type <- function(title, abstract) {
  txt <- paste(title, coalesce(abstract, ""))
  case_when(
    study_type(title, coalesce(abstract, "")) == "review" ~ "review",
    grepl("interview|ethnograph|qualitative|case stud|focus group|discourse analy|narrative analy|grounded theory|fieldwork|oral histor|thematic analy", txt, ignore.case = TRUE) ~ "qualitative",
    grepl("\\btheor(y|ies|etical|i[sz]e|i[sz]ing)\\b|conceptual|framework|\\bessay\\b|critique|philosoph|typolog|normative|ontolog|rethinking|toward a", txt, ignore.case = TRUE) &
      !grepl("experiment|randomi[sz]|survey data|regression|panel data|respondents", txt, ignore.case = TRUE) ~ "theory",
    TRUE ~ "other")
}

# The sample to read: papers with an abstract, one record per study, in fixed shares by kind, most cited first.
topic_sample <- function(papers, tier) {
  d <- filter(papers, !is.na(abstract), nchar(abstract) > 200)
  if (!nrow(d)) return(mutate(d, type = character()))
  d <- dedupe_studies(d) %>% select(any_of(c("paperId", "title", "year", "venue", "citations", "authors", "doi", "abstract", "pdf")))
  d$type <- topic_type(d$title, d$abstract)
  d <- pick_by_shares(d, d$type, TOPIC_MAX[[tier]], TOPIC_SHARES)
  limit <- suppressWarnings(as.integer(Sys.getenv("EXPL_LIMIT", "0")))        # for small tests, as in the coded steps
  if (!is.na(limit) && limit > 0) d <- d %>% group_by(type) %>% mutate(pos = row_number()) %>% ungroup() %>% arrange(pos, desc(citations)) %>% head(limit) %>% select(-pos)
  d
}

topic_schema <- function() obj_schema(list(papers = list(type = "array", items = obj_schema(list(
  paperId = list(type = "string"),
  about = enum("the subject", "a neighbouring subject", "something else"),
  approach = do.call(enum, as.list(APPROACHES)),
  level = do.call(enum, as.list(LEVELS)),
  understanding = str_f("How the paper defines or understands the subject, in at most 25 words; empty if it does not say"),
  tradition = str_f("The theory or research tradition it works in, 1-5 words; empty if none is named"),
  claim = str_f("Its main claim or insight about the subject, at most 25 words; only what the text supports"))))))

# Reads the sample. subject: list(name, definition, kind = "concept" or "predictor"). Results are kept per paper in
# topic_coded.json (parts in topic_parts/ while running), so an interrupted run loses nothing.
# Returns a tibble: paperId, about, approach, level, understanding, tradition, claim.
read_topic <- function(sample, subject, out, tier) {
  path <- file.path(out, "topic_coded.json"); parts <- file.path(out, "topic_parts")
  basis <- list(version = TOPIC_VERSION, name = subject$name, definition = subject$definition)
  coded <- list()
  if (file.exists(path)) { old <- read_json(path, simplifyVector = FALSE); if (same_json(old$based_on, basis)) coded <- old$coded }
  dir.create(parts, showWarnings = FALSE)
  merge_parts <- function() {
    for (f in list.files(parts, "\\.json$", full.names = TRUE)) {
      x <- tryCatch(read_json(f, simplifyVector = FALSE), error = function(e) NULL)
      if (!is.null(x) && same_json(x$based_on, basis)) for (p in x$papers) coded[[p$paperId]] <<- p
      unlink(f)
    }
    write_json(list(note = "The language model's reading of each sampled paper: approach, level, and how it understands the subject. Reused per paper until 'based_on' changes.",
                    based_on = basis, coded = coded), path, pretty = TRUE, auto_unbox = TRUE)
  }
  merge_parts()
  schema <- topic_schema()
  instructions <- paste0(
    "A literature review is mapping how research understands a subject, across all approaches: theoretical, qualitative and quantitative.\n\n",
    "The subject: ", subject$name, "\nWorking definition: ", subject$definition, "\n\n",
    "For each paper below say: about (is it about the subject, a neighbouring subject, or something else); approach (theoretical = argues or ",
    "builds theory without own data; qualitative = interviews, observation, cases, texts read interpretively; quantitative = counts, surveys, ",
    "experiments, statistics; review = summarizes other work); level (where the paper locates the subject: in individual persons, in relations ",
    "between persons or within groups, in organizations or institutions, in whole societies or systems); and in a few words how it understands ",
    "the subject, the tradition it works in and its main claim. Be brief and write only what the text supports.")
  deadline <- if (tier == "fast") Sys.time() + FAST_BUDGET_MIN * 60 else Inf
  per <- TOPIC_BATCH
  for (pass in 1:CODE_PASSES) {
    todo <- filter(sample, !paperId %in% names(coded))
    if (!nrow(todo) || Sys.time() > deadline) break
    message(sprintf("  %s: %d already read, %d to read", if (pass == 1) "Reading" else "Retrying skipped papers", sum(sample$paperId %in% names(coded)), nrow(todo)))
    llm_map(split(todo, ceiling(seq_len(nrow(todo)) / per)), function(ch) {
      if (Sys.time() > deadline) return(NULL)
      res <- llm_json(system = "You are a careful scholar mapping a research field. Describe only what the text supports; do not guess.",
        prompt = paste0(instructions, "\n\nReturn one entry per paper, with its paperId exactly as given.\n\n", paste(study_item(ch), collapse = "\n\n---\n\n")),
        schema = schema, effort = "low")
      pp <- keep(df_rows(res$papers), ~ isTRUE(.x$paperId %in% ch$paperId))
      write_json(list(based_on = basis, papers = pp), file.path(parts, paste0(gsub("[^A-Za-z0-9]", "", ch$paperId[1]), ".json")), auto_unbox = TRUE)
      TRUE
    })
    merge_parts()
    got <- nrow(todo) - sum(!sample$paperId %in% names(coded))
    if (got == 0 && per == 1) break
    per <- smaller_batch(per, got, nrow(todo))
  }
  one <- function(x, allowed = NULL) { x <- paste(as.character(unlist(x)), collapse = " "); x <- gsub("\\s+", " ", trimws(x)); if (!is.null(allowed) && !x %in% allowed) x <- allowed[length(allowed)]; x }
  ids <- as.character(intersect(sample$paperId, names(coded)))       # as.character: intersect() with no names gives NULL
  tibble(paperId = ids,
         about = map_chr(coded[ids], ~ one(.x$about, c("the subject", "a neighbouring subject", "something else"))),
         approach = map_chr(coded[ids], ~ one(.x$approach, APPROACHES)),
         level = map_chr(coded[ids], ~ one(.x$level, LEVELS)),
         understanding = map_chr(coded[ids], ~ one(.x$understanding)),
         tradition = map_chr(coded[ids], ~ one(.x$tradition)),
         claim = map_chr(coded[ids], ~ one(.x$claim)))
}

# The map of the field, written by the model from the readings. Returns list(markdown, understandings, traditions, ok).
# A failed request leaves a note (ok = FALSE); a rerun tries again.
write_topic_map <- function(read, sample, subject, out) {
  d <- inner_join(read, select(sample, paperId, title, year, authors, citations), by = "paperId") %>% filter(about != "something else")
  if (!nrow(d)) return(list(markdown = "_No paper on the subject could be read, so there is no map._", understandings = character(), traditions = character(), ok = TRUE, n = 0L))
  d <- d %>% arrange(desc(approach %in% c("theoretical", "qualitative", "review")), desc(citations)) %>% head(TOPIC_MAP_LINES) %>% mutate(key = paste0("T", row_number()))
  lines <- sprintf("[%s] %s (%s) | %s | %s | understands it as: %s | tradition: %s | claim: %s", d$key, substr(d$title, 1, 100), ifelse(is.na(d$year), "n.d.", d$year),
                   d$approach, d$level, ifelse(nzchar(d$understanding), d$understanding, "-"), ifelse(nzchar(d$tradition), d$tradition, "-"), ifelse(nzchar(d$claim), d$claim, "-"))
  res <- tryCatch(generate_cached(file.path(out, "topic_map.json"),
    based_on = list(version = TOPIC_VERSION, name = subject$name, definition = subject$definition, papers = lines),
    system = "You are a senior social scientist who knows theoretical, qualitative and quantitative research equally well. Be precise and concise.",
    effort = "high",
    prompt = paste0("Map how research understands this subject.\n\nThe subject: ", subject$name, "\nWorking definition: ", subject$definition, "\n\n",
      "Papers read (key | approach | level | how it understands the subject | tradition | claim):\n", paste(lines, collapse = "\n"), "\n\n",
      "The papers were sampled in fixed shares (reviews, theoretical, qualitative, other), so say nothing about how common an approach is.\n",
      "Write map_markdown in Markdown, citing papers only by their keys, e.g. [T12], using only what is listed. Sections (### headings):\n",
      "1. How the subject is understood: the main ways of defining it, and where they disagree.\n",
      "2. Theoretical traditions: which theories frame it and what each says it is and does.\n",
      "3. What qualitative work adds: meanings, processes and contexts that numbers miss.\n",
      "4. Levels: where the subject is located (individual persons, relations and groups, institutions, societies) and what changes with the level.\n",
      "5. Neighbouring subjects that are easily confused with it.\n",
      "Then list in understandings the distinct ways of defining the subject (one sentence each, 3-8), and in traditions the theories or traditions (short names, 3-10)."),
    schema = obj_schema(list(map_markdown = list(type = "string"), understandings = str_array("Distinct ways of defining the subject, one sentence each"),
                             traditions = str_array("Theories or research traditions, short names")))),
    error = function(e) { message("  the map could not be written (", conditionMessage(e), "); a rerun tries again"); NULL })
  if (is.null(res)) return(list(markdown = "_The map could not be written; run the step again to retry (the readings are kept)._", understandings = character(), traditions = character(), ok = FALSE, n = nrow(d), keys = d))
  list(markdown = paste(as.character(unlist(res$map_markdown)), collapse = "\n"), understandings = as.character(unlist(res$understandings)),
       traditions = as.character(unlist(res$traditions)), ok = TRUE, n = nrow(d), keys = d)
}

# Report lines for an exploring step: the map, the tallies, and the theoretical and qualitative papers read.
# first: number of the first section. Returns list(lines, next_section).
topic_report <- function(read, sample, map, tier, first = 1) {
  d <- inner_join(read, select(sample, any_of(c("paperId", "title", "year", "authors", "venue", "citations", "doi", "pdf"))), by = "paperId")
  if (!"pdf" %in% names(d)) d$pdf <- rep(NA_character_, nrow(d))
  keys <- if (!is.null(map$keys)) setNames(map$keys$key, map$keys$paperId) else character()
  on <- filter(d, about != "something else")
  tab <- if (nrow(on)) {
    t <- table(factor(on$approach, APPROACHES), factor(on$level, LEVELS))
    c(paste("| Approach |", paste(LEVELS, collapse = " | "), "|"), paste0("|---|", paste(rep("---", length(LEVELS)), collapse = "|"), "|"),
      map_chr(APPROACHES[rowSums(t) > 0], ~ paste("|", .x, "|", paste(t[.x, ], collapse = " | "), "|")))
  } else "_No paper on the subject was read._"
  listing <- function(x) if (!nrow(x)) "_None in the sample._" else {
    x <- x %>% arrange(desc(citations)) %>% head(15)
    cite_md(x, paste0(ifelse(x$paperId %in% names(keys), paste0("[", keys[x$paperId], "] "), ""), "_", x$level, ifelse(nzchar(x$tradition), paste0("; ", x$tradition), ""), "._ ", x$claim))
  }
  lines <- c(
    sprintf("## %d. Map of the field", first),
    sprintf(paste0("_Written by a language model from its reading of %d sampled papers (abstracts; %s tier: at most %d), chosen in fixed shares: a quarter each of reviews, theoretical, ",
                   "qualitative and other papers, the most cited first. %d were on the subject or a neighbouring one. Check claims against the papers; keys [T..] are listed in topic_papers.csv._"),
            nrow(d), tier, TOPIC_MAX[[tier]], nrow(on)), "",
    map$markdown, "",
    sprintf("## %d. Approaches and levels in the sample", first + 1),
    "_Papers read, by approach and by where they locate the subject. The sample is chosen in fixed shares, so the numbers say what was read, not what the field looks like._", "",
    tab, "",
    sprintf("## %d. Theoretical and conceptual work", first + 2), "", listing(filter(on, approach == "theoretical")), "",
    sprintf("## %d. Qualitative work", first + 3), "", listing(filter(on, approach == "qualitative")), "")
  list(lines = lines, next_section = first + 4)
}
save_topic_papers <- function(read, sample, map, out) {
  d <- inner_join(read, select(sample, paperId, type, title, year, authors, venue, citations, doi), by = "paperId")
  d$key <- if (!is.null(map$keys)) map$keys$key[match(d$paperId, map$keys$paperId)] else NA_character_
  save_csv(relocate(d, key, title, year, approach, level, about), file.path(out, "topic_papers.csv"))
}

# One call for an exploring step: sample, read, map, save. Returns list(sample, read, map, summary).
explore_topic <- function(papers, subject, out, tier) {
  sample <- topic_sample(papers, tier)
  message(sprintf("  reading %d papers: %s", nrow(sample), paste(sprintf("%d %s", as.integer(table(factor(sample$type, names(TOPIC_SHARES)))), names(TOPIC_SHARES)), collapse = ", ")))
  read <- if (nrow(sample)) read_topic(sample, subject, out, tier) else tibble(paperId = character(), about = character(), approach = character(), level = character(),
                                                                                understanding = character(), tradition = character(), claim = character())
  map <- write_topic_map(read, sample, subject, out)
  save_topic_papers(read, sample, map, out)
  on <- filter(read, about != "something else")
  list(sample = sample, read = read, map = map,
       summary = list(tier = tier, n_read = nrow(read), n_on_subject = nrow(on), n_theoretical = sum(on$approach == "theoretical"), n_qualitative = sum(on$approach == "qualitative"),
                      n_individual_level = sum(on$level == "individual"), map_written = isTRUE(map$ok),
                      files = list(read = "topic_coded.json", map = "topic_map.json", papers = "topic_papers.csv")))
}

# ---- Narrowing (steps 2 and 5): the subject as a property of individual persons.
# subject: list(name, definition, kind, extra = further lines for the prompt, terms = search phrases to sort (may be NULL)).
# Kept in concept_focus.json until the inputs change (the map is shown to the model but is not part of 'based_on', so
# a richer map from a slower tier does not change the scope and with it every coding). A scope that exists is kept
# whether or not the map could be written this time: a failed map request once changed 'with_map', made the scope
# again and with it erased every coding. A failed request stops the step: steps 3 and 6 need the scope.
narrow_subject <- function(subject, map, out) {
  kind <- subject$kind
  props <- list(
    individual_definition = str_f(paste0("The ", kind, " as something that is true of, done by or done to an individual person, in 2-3 sentences that keep the meaning of the working definition")),
    includes = str_array("What counts, 3-6 short concrete entries"),
    excludes = str_array("What does not count, 3-6 short entries: the same word at another level (groups, organizations, institutions, societies) or in another sense"),
    # Version 2: asked only for "neighbouring forms", the model listed the concept's own forms (implicit, affective prejudice) as variants.
    variants = str_array(paste0("Neighbouring ", if (kind == "concept") "concepts" else "forms", " that the working definition does NOT cover, 3-8 entries, each as 'name: how it differs'. ",
                                "Never a form, component, facet or measure of the ", kind, " itself: those belong in includes")),
    departs_from_input = str_f("In one or two sentences, where individual_definition is narrower or different from the working definition; 'It does not.' if nowhere"))
  if (length(subject$terms)) props$core_terms <- str_array("The search phrases from the list that name exactly this, not a broader or neighbouring form; exactly as listed")
  basis <- list(version = FOCUS_VERSION, kind = kind, name = subject$name, definition = subject$definition, extra = subject$extra, terms = subject$terms)
  old <- if (file.exists(file.path(out, "concept_focus.json"))) tryCatch(read_json(file.path(out, "concept_focus.json"), simplifyVector = TRUE)$based_on, error = function(e) NULL)
  with_map <- if (!is.null(old$with_map) && same_json(old[names(old) != "with_map"], basis)) isTRUE(old$with_map) else isTRUE(map$ok) && map$n > 0
  focus <- generate_cached(file.path(out, "concept_focus.json"),
    based_on = c(basis, list(with_map = with_map)),
    system = "You are a careful social science methodologist. Be precise and concrete.", effort = "medium",
    prompt = paste0("A literature review will code quantitative studies of a ", kind, ". Before that, the ", kind, " has to be pinned down at the level of the individual person, ",
      "so that coders know which studies are about it.\n\nThe ", kind, ": ", subject$name, "\nWorking definition (the researcher's; it stays in charge): ", subject$definition, "\n",
      if (length(subject$extra)) paste0(paste(subject$extra, collapse = "\n"), "\n"),
      "\nHow the literature understands the subject (from a reading of theoretical, qualitative and quantitative papers):\n",
      if (isTRUE(map$ok) && map$n > 0) paste0(map$markdown, "\n\nWays of defining it found there:\n", paste("-", map$understandings, collapse = "\n")) else "(no map available)", "\n\n",
      "State the ", kind, " as a property of individual persons: something a person holds, feels, does, experiences or is exposed to, that can be more or less. Do not widen or ",
      "replace the working definition: sharpen it. Then say what counts, what does not (the same word used for groups, institutions or societies; other senses), and which ",
      "neighbours are variants: the same kind of thing, but outside what the working definition describes. A study of a variant is not a study of the ", kind,
      ". So do not list as a variant anything the working definition covers: its own forms, components, facets and ways of measuring it count, and belong in includes.",
      if (length(subject$terms)) paste0("\n\nSearch phrases in use: ", paste(subject$terms, collapse = "; "), ".") else ""),
    schema = obj_schema(props))
  txt <- function(x) gsub("\\s+", " ", trimws(paste(as.character(unlist(x)), collapse = " ")))
  arr <- function(x) { x <- gsub("\\s+", " ", trimws(as.character(unlist(x)))); x[nzchar(x)] }
  list(individual_definition = txt(focus$individual_definition), includes = arr(focus$includes), excludes = arr(focus$excludes), variants = arr(focus$variants),
       departs_from_input = txt(focus$departs_from_input), core_terms = intersect(tolower(arr(focus$core_terms)), tolower(subject$terms %||% character())))
}
# The scope as lines for the coding instructions of steps 3 and 6. NULL focus (not made): no lines.
focus_lines <- function(focus, kind) if (is.null(focus)) "" else paste0(
  "Scope: the ", kind, " is studied here as a property of individual persons. ", focus$individual_definition, "\n",
  if (length(focus$includes)) paste0("Counts as the ", kind, ": ", paste(focus$includes, collapse = "; "), ".\n") else "",
  if (length(focus$excludes)) paste0("Does not count: ", paste(focus$excludes, collapse = "; "), ".\n") else "",
  if (length(focus$variants)) paste0("Neighbours that are not the ", kind, " itself (variants): ", paste(focus$variants, collapse = "; "), ".\n") else "")
# Report lines for a narrowing step.
focus_report <- function(focus, kind, section, input_definition) if (is.null(focus)) "_Not run yet._" else c(
  sprintf("## %d. The %s as used in this review", section, kind),
  sprintf("_Stated by a language model from your definition and the map of the field (concept_focus.json, editable). Your definition stays in charge; this scope is added to the coding instructions of the next step, which looks at studies of individuals._"), "",
  "**Your definition:** ", input_definition, "",
  paste0("**At the level of the individual person:** "), focus$individual_definition, "",
  "**Where this departs from your definition:** ", focus$departs_from_input, "",
  "**Counts:**", paste("-", focus$includes), "",
  "**Does not count:**", paste("-", focus$excludes), "",
  "**Variants** _(neighbours of the same kind that your definition does not cover)_**:**", paste("-", focus$variants), "",
  if (length(focus$core_terms)) c("**Search phrases that name exactly this:** ", paste(focus$core_terms, collapse = "; "), ""))
