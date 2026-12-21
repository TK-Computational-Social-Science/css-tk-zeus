# coding.R -- have the language model code studies, and judge what they find (steps 1-6).
#
# Step 3 codes what explains the concept, step 6 what the predictor affects. Both give a `spec` of
# their coding to these functions. Everything is passed as an argument: source() puts the
# functions in the global environment, where a step's own variables are not visible.
#
#   select_studies()   which studies to code: one record per study, fixed shares of each type
#   code_abstracts()   codes them from their abstracts, checks the codings, saves each as it arrives
#   code_fulltexts()   middle and slow: gets full texts; slow: codes the studies again from them
#   sort_labels()      sorts the labels with a codebook (R/codebook.R), saved and editable
#   judge_evidence()   counts and verdict per cluster, by rule
#   read_directions(), write_themes()   future research the authors suggest
#   *_lines(), *_md()  text for the model's discussion and for the report
#
# spec: a list with
#   version, instructions, label_rule, schema   the request; a changed version or instructions codes anew
#   fields     names of the parts of a coding (see STEP1_FIELDS in R/studies.R)
#   path, path_ft, parts_dir, note, note_ft     where codings are saved
#   batch      studies per request
# Usage: source R/llm.R, R/studies.R, R/cache.R, R/openalex.R, R/fulltext.R, R/codebook.R first.

enum <- function(...) list(type = "string", enum = list(...))
str_f <- function(desc) list(type = "string", description = desc)
# The model's JSON arrives as data frames; turn rows into plain lists (nested ones too).
df_rows <- function(df) if (!is.data.frame(df) || !nrow(df)) list() else
  lapply(seq_len(nrow(df)), function(i) lapply(df, function(col) if (is.list(col)) col[[i]] else col[i]))

# Parts of the schema both steps use
EVIDENCE_FIELD <- list(type = "string", enum = list("causal: randomized", "causal: quasi-experimental",
  "correlational: longitudinal", "correlational: cross-sectional", "review of other studies", "unclear"),
  description = "'review of other studies' when the finding summarizes earlier research (reviews, meta-analyses)")
RESULTS <- list("increases", "decreases", "null", "mixed/conditional", "not reported")
DESIGN_FIELD <- list(type = "string", enum = list("survey experiment", "lab experiment", "field experiment", "natural experiment",
  "quasi-experiment", "panel/longitudinal", "cross-sectional observational",
  "text/content analysis", "qualitative", "review/meta-analysis", "simulation/model", "unclear"),
  description = paste("The study's own design. Reviews and meta-analyses: review/meta-analysis. Observational",
                      "survey data: cross-sectional or panel/longitudinal. natural experiment only when the study",
                      "exploits an event that assigns exposure as if at random."))
CONTEXT_FIELD <- str_f("Only the country, population, sample size and period, e.g. 'US adults, n = 1,200, 2020'; empty if not stated")
DIRECTIONS_FIELD <- str_array("Directions for future research that the abstract itself states, at most 20 words each; usually empty")

# ---- Which studies to code. Fast and middle code at most MAX_CODE studies, in fixed shares so that
# no kind of evidence crowds out the others: reviews, experiments and quasi-experiments, and all other
# (mostly observational) studies, each the most cited first. Slow codes all of them.
# Version 0.4.0 raised the limits by a fifth (from 500 and 2,000) to make room for studies that OpenAlex's
# tags and meaning search find without any of the names (`extra`). Those may take up to EXTRA_SHARE of a
# tier's limit (the added room), and in the slow tier up to a fifth of the number of named studies; named
# studies use whatever room the extra ones leave. When not all can be coded, the most important come first
# within each share (importance() in R/studies.R), no longer simply the most cited.
FAST_MAX_CODE <- 600; MIDDLE_MAX_CODE <- 2400; EXTRA_SHARE <- 1/6
CODE_SHARES <- c(review = 1/7, experiment = 3/7, other = 3/7)
# d: studies about the subject. keep_ids: studies already coded. rank: a number per study, for EXPL_LIMIT. Returns studies (to code) and counts.
# extra: studies found by tags or meaning that use none of the names. score: importance per paperId (default: citations).
select_studies <- function(d, tier, keep_ids = character(), rank = setNames(d$citations, d$paperId), extra = NULL, score = NULL) {
  n_no_abstract <- sum(is.na(d$abstract) | nchar(d$abstract) <= 200)
  d <- filter(d, !is.na(abstract), nchar(abstract) > 200)
  d <- d[!not_a_study(d$title, d[["oa_type"]]), ]          # datasets, registrations: no results to code
  n_records <- nrow(d)
  # One record per study: preprints, corrections and repeated records would count twice.
  d <- dedupe_studies(d, keep_ids = keep_ids) %>%
    select(paperId, title, year, venue, citations, authors, doi, abstract, pdf, found_by, n_versions)
  n_mention <- nrow(d)
  d$type <- as.character(study_type(d$title, d$abstract))          # character also when no study names the subject (bind_rows with the extra ones)
  n_by_type <- table(factor(d$type, names(CODE_SHARES)))
  cap <- c(fast = FAST_MAX_CODE, middle = MIDDLE_MAX_CODE, slow = Inf)[[tier]]
  sc <- function(x) if (is.null(score)) x$citations else coalesce(unname(score[x$paperId]), 0)
  # Studies found without a name: the most important, as many as the added room allows.
  n_extra_found <- 0L; ex <- d[0, ]
  if (!is.null(extra) && nrow(extra)) {
    ex <- extra %>% filter(!is.na(abstract), nchar(abstract) > 200, !paperId %in% d$paperId)
    ex <- ex[!not_a_study(ex$title, ex[["oa_type"]]), ]
    if (nrow(ex)) ex <- dedupe_studies(ex, keep_ids = keep_ids) %>% select(paperId, title, year, venue, citations, authors, doi, abstract, pdf, found_by, n_versions)
    n_extra_found <- nrow(ex)
    # Slow has no cap: a fifth of the named studies, but never less room than the middle tier gives (few papers may use a name).
    room <- if (is.finite(cap)) round(cap * EXTRA_SHARE) else max(ceiling(n_mention / 5), round(MIDDLE_MAX_CODE * EXTRA_SHARE))
    ex <- head(ex[order(-sc(ex)), ], room)
    ex$type <- as.character(study_type(ex$title, ex$abstract))
    ex$found_by <- ifelse(ex$found_by %in% c("tags", "meaning"), ex$found_by, "tags")     # the mark for tables and files
  }
  d <- pick_by_shares(d, d$type, cap - nrow(ex), CODE_SHARES, score = sc(d))
  if (nrow(ex)) d <- bind_rows(d, ex)
  # For testing: EXPL_LIMIT=n codes only the first n by `rank` (default: the most cited).
  limit <- suppressWarnings(as.integer(Sys.getenv("EXPL_LIMIT", "0")))
  if (!is.na(limit) && limit > 0) {       # a sixth of the test's studies from the extra ones, when there are any
    is_ex <- d$paperId %in% ex$paperId; k <- min(sum(is_ex), round(limit * EXTRA_SHARE))
    d <- bind_rows(head(arrange(d[!is_ex, ], desc(rank[paperId])), limit - k), head(d[is_ex, ], k))
  }
  sel_by_type <- table(factor(d$type[!d$paperId %in% ex$paperId], names(CODE_SHARES)))
  list(studies = d, n_no_abstract = n_no_abstract, n_merged = n_records - n_mention, n_mention = n_mention,
       n_extra_found = n_extra_found, n_extra = sum(d$paperId %in% ex$paperId),
       shares_txt = paste(sprintf("%d of %d %s", as.integer(sel_by_type), as.integer(n_by_type),
                                  c("reviews", "experiments", "other studies")), collapse = ", "))
}

# ---- Coding
# The values the schema permits, for the checks in R/studies.R
allowed_values <- function(spec) with(spec$schema$properties$papers$items$properties, list(
  role = unlist(role$enum), design = unlist(design$enum))) %>%
  c(lapply(spec$schema$properties$papers$items$properties[[spec$fields$items]]$items$properties[c("evidence", "result", spec$fields$extra)],
           function(f) unlist(f$enum)))
coding_basis <- function(spec) list(version = spec$version, instructions = spec$instructions)
read_coded <- function(path, basis) {
  if (!file.exists(path)) return(list())
  old <- read_json(path, simplifyVector = FALSE)
  if (same_json(old$based_on, basis)) return(old$coded)
  message("  The concept or the coding instructions changed; coding again")
  list()
}
study_item <- function(chunk) sprintf("paperId: %s\nTitle: %s (%s). %s\nAbstract: %s", chunk$paperId, chunk$title,
  ifelse(is.na(chunk$year), "n.d.", chunk$year), ifelse(is.na(chunk$venue), "", chunk$venue), chunk$abstract)
ask_coding <- function(spec, items, ids) {
  res <- llm_json(
    system = "You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess.",
    prompt = paste0(spec$instructions, spec$label_rule, "\n\nReturn one entry per study, with its paperId exactly as given.\n\n",
                    paste(items, collapse = "\n\n---\n\n")),
    schema = spec$schema, effort = "medium")
  pp <- map(df_rows(res$papers), function(p) { p[[spec$fields$items]] <- df_rows(p[[spec$fields$items]]); p$model <- attr(res, "model"); p })
  keep(pp, ~ .x$paperId %in% ids)
}
# Second look at a coding that failed the checks: told what was wrong, once. What still
# fails is taken out (clean_coding), so no unusable label reaches the clusters.
recheck <- function(spec, p, item) {
  allowed <- allowed_values(spec)
  pr <- coding_problems(p, allowed, spec$fields)
  if (!length(pr)) return(p)
  again <- tryCatch(ask_coding(spec, paste0(item, "\n\nAn earlier coding of this study had these problems; avoid them:\n- ",
                                            paste(pr, collapse = "\n- ")), p$paperId), error = function(e) list())
  if (length(again) && length(coding_problems(again[[1]], allowed, spec$fields)) <= length(pr)) p <- again[[1]]
  p <- clean_coding(p, allowed, spec$fields)
  p$problems <- as.list(pr)
  p
}

# Codes the studies in parallel requests. Each request writes its result to parts_dir as soon
# as it returns, so a slow request never holds up the others and an interrupted run
# loses nothing; the parts are merged into spec$path. Studies the model leaves out are asked again,
# up to CODE_PASSES rounds, in smaller requests when a round returned few of them (smaller_batch() in R/llm.R). The fast tier stops starting new requests after FAST_BUDGET_MIN minutes and reports on what
# was coded by then. Returns coded (all codings, by paperId), studies (those coded) and n_selected.
FAST_BUDGET_MIN <- as.numeric(Sys.getenv("FAST_BUDGET_MIN", "30"))
code_abstracts <- function(spec, studies, tier) {
  basis <- coding_basis(spec); allowed <- allowed_values(spec)
  coded <- read_coded(spec$path, basis)
  save_all <- function() write_json(list(note = spec$note, based_on = basis, coded = coded), spec$path, pretty = TRUE, auto_unbox = TRUE)
  dir.create(spec$parts_dir, showWarnings = FALSE)
  merge_parts <- function() {
    for (f in list.files(spec$parts_dir, "\\.json$", full.names = TRUE)) {
      x <- tryCatch(read_json(f, simplifyVector = FALSE), error = function(e) NULL)
      if (!is.null(x) && same_json(x$based_on, basis)) for (p in x$papers) coded[[p$paperId]] <<- p
      unlink(f)
    }
    save_all()
  }
  save_part <- function(papers, id) write_json(list(based_on = basis, papers = papers),
    file.path(spec$parts_dir, paste0(gsub("[^A-Za-z0-9]", "", id), ".json")), auto_unbox = TRUE)
  merge_parts()          # parts left by an interrupted run
  t_code <- Sys.time()
  deadline <- if (tier == "fast") t_code + FAST_BUDGET_MIN * 60 else Inf
  mins <- function() as.numeric(Sys.time() - t_code, units = "mins")
  per <- spec$batch
  for (pass in 1:CODE_PASSES) {
    todo <- filter(studies, !paperId %in% names(coded))
    if (!nrow(todo) || Sys.time() > deadline) break
    # Mixed order, so that a run cut short by the time budget still covers every type.
    todo <- todo %>% group_by(type) %>% mutate(pos = row_number() / n()) %>% ungroup() %>% arrange(pos)
    message(sprintf("  %s: %d already coded, %d to code", if (pass == 1) "Coding" else "Retrying skipped studies",
                    sum(studies$paperId %in% names(coded)), nrow(todo)))
    llm_map(split(todo, ceiling(seq_len(nrow(todo)) / per)), function(ch) {
      if (Sys.time() > deadline) return(NULL)
      res <- ask_coding(spec, study_item(ch), ch$paperId)
      save_part(res, ch$paperId[1])
      message(sprintf("  coded %d more (%.1f min)", length(res), mins()))
      TRUE
    })
    merge_parts()
    message(sprintf("  coded %d / %d (%.1f min so far)", sum(studies$paperId %in% names(coded)), nrow(studies), mins()))
    got <- nrow(todo) - sum(!studies$paperId %in% names(coded))
    if (got == 0 && per == 1) break
    per <- smaller_batch(per, got, nrow(todo))
  }
  # Check every selected coding, including those from earlier runs, and ask again for the ones that fail.
  flagged <- keep(intersect(studies$paperId, names(coded)), ~ is.null(coded[[.x]]$problems) && length(coding_problems(coded[[.x]], allowed, spec$fields)) > 0)
  if (length(flagged)) {
    message(sprintf("  %d codings fail the checks; asking again for those", length(flagged)))
    llm_map(flagged, function(id) { save_part(list(recheck(spec, coded[[id]], study_item(filter(studies, paperId == id)))), id); TRUE })
    merge_parts()
  }
  for (id in intersect(studies$paperId, names(coded))) coded[[id]] <- clean_coding(coded[[id]], allowed, spec$fields)
  save_all()
  n_selected <- nrow(studies)
  if (any(!studies$paperId %in% names(coded))) {
    message(sprintf("  reporting on the %d of %d selected studies coded%s", sum(studies$paperId %in% names(coded)), n_selected,
                    if (tier == "fast") " within the time budget" else " (the model left out the rest)"))
    studies <- filter(studies, paperId %in% names(coded))
  }
  list(coded = coded, studies = studies, n_selected = n_selected)
}

# Full texts of the studies that bear on the question. Middle: what the databases return directly
# (CORE, Europe PMC); slow: + open-access PDFs. In the slow tier these studies are coded again from
# it, one study per request: abstracts often leave out null results and secondary findings. The
# full-text coding then replaces the abstract's. Returns coded, ft (see ft_get) and n_ft.
NO_FT <- tibble(paperId = character(), ft_source = character(), ft_path = character())
code_fulltexts <- function(spec, studies, coded, tier) {
  ids <- keep(studies$paperId, ~ coded[[.x]]$role %in% spec$fields$roles)
  if (tier == "fast") return(list(coded = coded, ft = NO_FT, n_ft = 0L))
  ft <- if (length(ids)) ft_get(studies %>% filter(paperId %in% ids) %>% select(paperId, doi, pdf), pdf = tier == "slow") else NO_FT
  if (tier != "slow") return(list(coded = coded, ft = ft, n_ft = 0L))
  basis <- c(coding_basis(spec), list(source = "full text", max_chars = 40000))
  ft_coded <- read_coded(spec$path_ft, basis)
  save_ft <- function() write_json(list(note = spec$note_ft, based_on = basis, coded = ft_coded), spec$path_ft, pretty = TRUE, auto_unbox = TRUE)
  todo <- inner_join(studies, filter(ft, !is.na(ft_path), !paperId %in% names(ft_coded)), by = "paperId")
  message(sprintf("  coding %d studies from their full text", nrow(todo)))
  for (r in split(seq_len(nrow(todo)), ceiling(seq_len(nrow(todo)) / (2 * LLM_PARALLEL)))) {
    res <- llm_map(r, function(i) {
      item <- paste0(study_item(todo[i, ]), "\nFull text (shortened):\n", ft_body(todo$ft_path[i], basis$max_chars))
      p <- ask_coding(spec, item, todo$paperId[i])
      if (length(p)) recheck(spec, p[[1]], item)
    })
    for (p in compact(res)) ft_coded[[p$paperId]] <- p
    save_ft()
    message(sprintf("  coded %d / %d from the full text", sum(todo$paperId %in% names(ft_coded)), nrow(todo)))
  }
  ft_coded <- lapply(ft_coded, clean_coding, allowed_values(spec), spec$fields)      # also those from earlier runs; step 7 reads this file
  if (length(ft_coded)) save_ft()
  for (id in intersect(studies$paperId, names(ft_coded))) {
    fdirs <- coded[[id]]$future_directions
    coded[[id]] <- ft_coded[[id]]
    coded[[id]]$future_directions <- fdirs
  }
  list(coded = coded, ft = ft, n_ft = sum(studies$paperId %in% names(ft_coded)))
}

# Which model made the codings. Earlier versions did not record it per study.
models_txt <- function(codings) {
  m <- sort(table(map_chr(codings, ~ .x$model %||% "glm-5.3, GLM Flash or MiniMax (not recorded)")), decreasing = TRUE)
  paste(sprintf("%s: %d", names(m), as.integer(m)), collapse = "; ")
}
# The studies that bear on the question, with role, design and context.
relevant_studies <- function(spec, studies, coded) {
  x <- map_dfr(unname(coded[names(coded) %in% studies$paperId]), ~ tibble(
    paperId = .x$paperId, role = .x$role, design = .x$design, context = .x$context))
  if (!nrow(x)) x <- tibble(paperId = character(), role = character(), design = character(), context = character())
  studies %>% inner_join(x, by = "paperId") %>% filter(role %in% spec$fields$roles)
}

# ---- Sorting. labels: label, text, studies (as build_clusters() wants them). freq: how often each
# label occurs. `basis`: the saved result is reused while it is unchanged. Every answer is
# saved in `parts`, so a rerun continues. If no codebook can be made, the labels are grouped by
# similarity alone and named by their most frequent one, and the next run tries again.
sort_labels <- function(labels, freq, path, parts, basis, concept, definition, concept_names, note, frame = CAUSES) {
  if (file.exists(path)) {
    old <- read_json(path, simplifyVector = TRUE)
    if (same_json(old$based_on, basis) && isTRUE(old$complete)) { message("  Using ", path, " (delete it to regroup)"); return(old$generated) }
  }
  if (!nrow(labels)) return(NULL)
  dir.create(parts, showWarnings = FALSE)
  # Two attempts: the codebook is the longest request of a step, and a busy or slow fallback model can time out on
  # it (2026-12-18, a fast run without a codebook). Finished parts are kept, so the second attempt only asks again
  # for what failed.
  cl <- NULL
  for (attempt in 1:2) {
    cl <- tryCatch(build_clusters(labels, concept, definition, concept_names, llm_json, parts, llm_map, frame = frame), error = function(e) {
      message("  no codebook (", conditionMessage(e), ")", if (attempt == 1) "; trying once more in a minute" else "; grouping by similarity only"); NULL })
    if (!is.null(cl) || identical(Sys.getenv("LLM_MOCK"), "1") || identical(Sys.getenv("OFFLINE"), "1")) break
    if (attempt == 1) Sys.sleep(60)
  }
  if (is.null(cl)) {
    complete <- FALSE
    grp <- cluster_texts(labels$text)
    nm <- vapply(split(labels$label, grp$cluster), function(lb) names(sort(freq[lb], decreasing = TRUE))[1], "")
    cl <- list(method = paste(grp$method, "only (the codebook could not be made)"), quality = NULL,
               clusters = tibble(family = paste0("similar ", frame$items, ", not reviewed"), name = unname(nm), description = "Grouped by similarity only"),
               assignments = tibble(label = labels$label, cluster = unname(nm[as.character(grp$cluster)]), polarity = "same"))
  } else {
    complete <- cl$quality$unanswered == 0
    message(sprintf("  %d %s in %d families; %d of %d %s fit none; second sorting agreed for %.0f%%, finally %.0f%%", cl$quality$explanations,
                    frame$cats, cl$quality$families, cl$quality$ungrouped, nrow(labels), frame$items, 100 * cl$quality$first_agreement, 100 * cl$quality$agreement))
  }
  write_json(list(note = note, complete = complete, models = llm_models_used(), generated_at = format(Sys.time(), "%Y-%m-%d %H:%M"),
                  based_on = basis, generated = cl), path, pretty = TRUE, auto_unbox = TRUE)
  cl
}
sorted_assignments <- function(cl) if (is.null(cl) || !is.data.frame(cl$assignments)) tibble(label = character(), cluster = character(), polarity = character()) else
  as_tibble(cl$assignments) %>% select(any_of(c("label", "cluster", "polarity")))
sorted_clusters <- function(cl) if (is.null(cl) || !is.data.frame(cl$clusters) || !"name" %in% names(cl$clusters))
  tibble(family = character(), name = character(), description = character()) else
  as_tibble(cl$clusters) %>% select(any_of(c("family", "name", "description", "agreement"))) %>% distinct(name, .keep_all = TRUE)

FLIP <- c(increases = "decreases", decreases = "increases")
flip_result <- function(result, when) ifelse(when & result %in% names(FLIP), FLIP[result], result)

# ---- Evidence per cluster. One result per study and cluster (a study with
#      different results within a cluster counts as mixed). Verdicts, from
#      studies with a reported result:
#        too few studies: fewer than 3;
#        mostly null:     at least half of them find no effect;
#        confident:       at least 70% find the same direction and at most 10% the opposite;
#        mixed:           anything else.
verdict <- function(inc, dec, nul, mix) {
  n <- inc + dec + nul + mix
  case_when(n < 3 ~ "too few studies",
            nul / n >= 0.5 ~ "mostly null",
            inc / n >= 0.7 & dec / n <= 0.1 ~ "confident: increases",
            dec / n >= 0.7 & inc / n <= 0.1 ~ "confident: decreases",
            TRUE ~ "mixed")
}
# findings: paperId, cluster, cluster_result, evidence, causal. Returns clusters (one row each, with
# counts for all, causal (c_) and correlational (r_) studies) and family_n (distinct studies).
judge_evidence <- function(findings, cl_desc) {
  # Findings that summarize earlier research (reviews) are shown but not counted.
  counted <- findings %>% filter(cluster_result != "not reported", evidence != "review of other studies")
  per_study <- function(d) d %>% group_by(cluster, paperId) %>%
    summarise(res = if (n_distinct(cluster_result) == 1) first(cluster_result) else "mixed/conditional", .groups = "drop")
  tally <- function(d) d %>% group_by(cluster) %>% summarise(
    studies = n_distinct(paperId), inc = sum(res == "increases"), dec = sum(res == "decreases"),
    nul = sum(res == "null"), mix = sum(res == "mixed/conditional"), .groups = "drop")
  cl_all <- tally(per_study(counted))
  cl_causal <- tally(per_study(filter(counted, causal))) %>% rename_with(~ paste0("c_", .x), -cluster)
  cl_corr <- tally(per_study(filter(counted, !causal))) %>% rename_with(~ paste0("r_", .x), -cluster)
  clusters <- cl_all %>% left_join(cl_causal, by = "cluster") %>% left_join(cl_corr, by = "cluster") %>%
    mutate(across(where(is.numeric), ~ coalesce(.x, 0L)),
           # Ungrouped labels have nothing in common, so they get no verdict.
           verdict = ifelse(cluster == NO_FIT, "no verdict", verdict(inc, dec, nul, mix)),
           verdict_causal = ifelse(cluster == NO_FIT, "no verdict", verdict(c_inc, c_dec, c_nul, c_mix))) %>%
    left_join(rename(cl_desc, cluster = name), by = "cluster") %>%
    mutate(family = coalesce(family, NO_FIT)) %>%
    group_by(family) %>% mutate(family_size = sum(studies)) %>% ungroup() %>%
    arrange(cluster == NO_FIT, desc(family_size), family, desc(studies)) %>% select(-family_size)
  # Distinct studies per family (a study can be in several clusters of one family).
  family_n <- counted %>% left_join(select(clusters, cluster, family), by = "cluster") %>%
    group_by(family) %>% summarise(studies = n_distinct(paperId), .groups = "drop")
  list(clusters = clusters, family_n = family_n)
}

# ---- Future directions suggested by the authors. What is read depends on the tier:
#   fast:   abstracts only (directions an abstract states are captured during coding)
#   middle: + full texts the databases return directly (CORE, Europe PMC) and Semantic
#           Scholar full-text passages, read several papers per request
#   slow:   + open-access PDFs, downloaded and read paper by paper
# papers: the relevant studies with key, ft_source and ft_path. Returns directions (paperId, kind, text,
# source, key) and sources (per study: what was read, or "none").
read_directions <- function(papers, coded, tier, path, basis, about) {
  abstract_fd <- map_dfr(unname(coded[papers$paperId]), ~ tibble(
    paperId = .x$paperId, text = as.character(unlist(.x$future_directions) %||% character())))
  if (!nrow(abstract_fd)) abstract_fd <- tibble(paperId = character(), text = character())
  fd <- list()
  if (file.exists(path)) {
    old <- read_json(path, simplifyVector = FALSE)
    if (same_json(old$based_on, basis)) fd <- old$papers
  }
  save_fd <- function() write_json(list(
    note = "Future research directions and limitations stated by the authors, extracted by a language model from full texts or full-text passages. Reused per paper.",
    based_on = basis, papers = fd), path, pretty = TRUE, auto_unbox = TRUE)
  fd_schema <- obj_schema(list(papers = list(type = "array", items = obj_schema(list(
    paperId = list(type = "string"),
    future_directions = str_array("Each direction for future research the authors suggest, one sentence each, in your words; empty if none"),
    limitations = str_array("Each limitation of their own study the authors acknowledge, one sentence each; empty if none"))))))
  fd_prompt <- paste(
    "Below is text from studies on", about, ". For each study, list only what its AUTHORS suggest as",
    "directions for future research, and the limitations of their own study they acknowledge. Do not add",
    "your own ideas. Return one entry per study with its paperId exactly as given.")
  read_texts <- function(chunk, source_of) {
    items <- paste(sprintf("paperId: %s\nTitle: %s\n%s", chunk$paperId, chunk$title, chunk$text), collapse = "\n\n=====\n\n")
    res <- llm_json(system = "You extract information from scientific papers accurately and only from the text given.",
                    prompt = paste0(fd_prompt, "\n\n", items), schema = fd_schema, effort = "low")
    map(keep(df_rows(res$papers), ~ .x$paperId %in% chunk$paperId),
        ~ c(.x, source = source_of[[.x$paperId]], tier = tier, model = attr(res, "model")))
  }
  read_in_rounds <- function(rows, groups) {
    chunks <- split(rows, groups)
    src <- setNames(as.list(rows$source), rows$paperId)
    for (r in split(chunks, ceiling(seq_along(chunks) / (2 * LLM_PARALLEL)))) {
      res <- unlist(llm_map(r, function(ch) read_texts(ch, src)), recursive = FALSE)
      for (p in res) fd[[p$paperId]] <<- p
      save_fd()
      message(sprintf("  read %d / %d", sum(rows$paperId %in% names(fd)), nrow(rows)))
    }
  }
  if (tier != "fast" && nrow(papers)) {
    # Full texts not yet read, read only from passages, or (slow tier) read before only in the
    # middle tier's shorter extracts.
    todo <- papers %>% filter(!is.na(ft_path), !map_lgl(paperId, ~ startsWith(fd[[.x]]$source %||% "", "full text") &&
                                                          (tier != "slow" || identical(fd[[.x]]$tier, "slow"))))
    if (nrow(todo)) {
      per_paper <- if (tier == "slow") 14000 else 6000
      todo$text <- map_chr(todo$ft_path, ft_closing, max_chars = per_paper)
      todo$source <- paste("full text:", todo$ft_source)
      message(sprintf("  reading %d full texts (%s)", nrow(todo),
                      if (tier == "slow") "one paper per request" else "several papers per request"))
      read_in_rounds(todo, if (tier == "slow") seq_len(nrow(todo)) else group_by_size(nchar(todo$text), 40000))
    }
    # No full text: full-text passages from Semantic Scholar's snippet search, 25 papers per search.
    no_ft <- filter(papers, is.na(ft_path), !paperId %in% names(fd), !startsWith(paperId, "OpenAlex:"))
    message(sprintf("  full-text passages for %d papers without a full text", nrow(no_ft)))
    snip_q <- c("directions for future research should examine", "limitations of this study and future studies")
    snips <- map_dfr(split(no_ft$paperId, ceiling(seq_along(no_ft$paperId) / 25)), function(ids)
      map_dfr(snip_q, function(q) {
        Sys.sleep(3)
        res <- tryCatch(s2_request(paste0(S2_GRAPH, "/snippet/search"),
                                   list(query = q, paperIds = paste(ids, collapse = ","), limit = 100), tries = 6),
                        error = function(e) { message("  skipped a passage search: ", conditionMessage(e)); NULL })
        if (is.null(res) || !length(res$data)) return(tibble())
        map_dfr(res$data, ~ tibble(corpusId = as.character(.x$paper$corpusId %||% NA), text = .x$snippet$text %||% NA))
      }))
    if (nrow(snips)) {
      cm <- get_papers(paste0("CorpusId:", unique(snips$corpusId)), fields = "corpusId", raw = TRUE)
      cm <- tibble(paperId = map_chr(cm, ~ .x$paperId %||% NA), corpusId = map_chr(cm, ~ as.character(.x$corpusId %||% NA)))
      snips <- snips %>% inner_join(cm, by = "corpusId") %>% filter(paperId %in% no_ft$paperId) %>%
        distinct(paperId, text) %>% group_by(paperId) %>%
        summarise(text = paste("Passages:", paste(head(text, 4), collapse = " … ")), .groups = "drop")
      sn_rows <- inner_join(select(no_ft, paperId, title), snips, by = "paperId") %>% mutate(source = "full-text passages")
      read_in_rounds(sn_rows, group_by_size(nchar(sn_rows$text), 40000))
    }
  }
  # Directions per study: from the best text read; otherwise what the abstract states.
  directions <- bind_rows(
    map_dfr(unname(fd[names(fd) %in% papers$paperId]), function(p) bind_rows(
      tibble(paperId = p$paperId, kind = "future direction", text = as.character(unlist(p$future_directions) %||% character()), source = p$source),
      tibble(paperId = p$paperId, kind = "limitation", text = as.character(unlist(p$limitations) %||% character()), source = p$source))),
    # (a study whose passages were read and gave no direction keeps what its abstract states)
    abstract_fd %>% filter(!paperId %in% names(fd)[vapply(fd, function(p) length(unlist(p$future_directions)) > 0, TRUE)]) %>% mutate(kind = "future direction", source = "abstract"))
  if (!nrow(directions)) directions <- tibble(paperId = character(), kind = character(), text = character(), source = character())
  directions <- left_join(directions, select(papers, paperId, key), by = "paperId")
  sources <- map_chr(papers$paperId, ~ if (!is.null(fd[[.x]])) fd[[.x]]$source
                     else if (.x %in% abstract_fd$paperId) "abstract" else "none")
  message(sprintf("  directions from %d full texts, %d passage sets and %d abstracts; %d studies with none",
                  sum(startsWith(sources, "full text")), sum(sources == "full-text passages"),
                  sum(sources == "abstract"), sum(sources == "none")))
  list(directions = directions, sources = sources)
}

# The model groups the directions into themes; NULL if there are none; list(failed = TRUE) if the request failed. Keys the
# model gives that are not among the studies' keys are dropped.
write_themes <- function(directions, path, version, about) {
  fd <- directions %>% filter(kind == "future direction")
  fd_lines <- with(fd, paste(sprintf("[%s] %s", key, substr(text, 1, 220)), collapse = "\n"))
  if (!nchar(fd_lines)) return(NULL)
  th <- tryCatch(generate_cached(
    path,
    based_on = list(version = version, directions = fd_lines),
    system = "You are a senior social scientist summarizing a research agenda.",
    effort = "high",
    prompt = paste0(
      "Below are the directions for future research suggested by the authors of studies on ", about,
      " (study keys in brackets). Group them into 8-15 themes. For each theme: a short name, two or three ",
      "sentences summarizing what the authors call for, and the keys of the studies that suggest it ",
      "(every key that fits). Use only what is listed.\n\n", fd_lines),
    schema = obj_schema(list(themes = list(type = "array", items = obj_schema(list(
      theme = list(type = "string"), summary = list(type = "string"), keys = str_array("Study keys, e.g. E12"))))))),
    error = function(e) { message("  future-direction themes could not be written: ", conditionMessage(e)); NULL })
  if (is.null(th)) return(list(failed = TRUE, n = nrow(fd)))
  if (is.data.frame(th$themes) && "keys" %in% names(th$themes)) th$themes$keys <- lapply(th$themes$keys, function(k) intersect(unique(gsub("[][ ]", "", as.character(k))), fd$key))
  th
}

# ---- Text for the discussion: one line per cluster, and up to 12 findings per cluster (causal
# ones first, then the most cited). findings$what: what was studied, as shown to the model.
cite_short <- function(d) sprintf("%s (%s)", sub(";.*", " et al.", d$authors), ifelse(is.na(d$year), "n.d.", d$year))
cluster_lines <- function(clusters, word) if (!nrow(clusters)) "(none)" else paste(sprintf(
  "%s: %s [family: %s] (%s). %d studies. All: %d increase, %d decrease, %d null, %d mixed -> %s. Causal only: %d increase, %d decrease, %d null, %d mixed -> %s.",
  word, clusters$cluster, clusters$family, coalesce(clusters$description, ""), clusters$studies, clusters$inc, clusters$dec, clusters$nul,
  clusters$mix, clusters$verdict, clusters$c_inc, clusters$c_dec, clusters$c_nul, clusters$c_mix, clusters$verdict_causal),
  collapse = "\n")
example_lines <- function(findings) findings %>% filter(cluster_result != "not reported") %>%
  arrange(cluster, desc(causal), desc(citations)) %>% group_by(cluster) %>% slice_head(n = 12) %>% ungroup() %>%
  with(paste(sprintf("[%s] (%s; %s) %s: %s -> %s", key, cluster, evidence, what, finding, result_shown), collapse = "\n"))

# ---- Report parts
arrow_md <- function(i, d, n, m) sprintf("%d ↑ · %d ↓ · %d null · %d mixed", i, d, n, m)
md_cell <- function(x) gsub("\\|", "/", ifelse(is.na(x) | x == "", "–", x))
clusters_md <- function(clusters, family_n, word, none) if (!nrow(clusters)) none else c(
  sprintf("| %s | Studies | Causal evidence | Verdict (causal) | Correlational evidence | Verdict (all) |", word),
  "|---|---|---|---|---|---|",
  unlist(map(unique(clusters$family), function(fam) {
    d <- filter(clusters, family == fam)
    c(sprintf("| **%s** | **%d** | | | | |", toupper(fam), family_n$studies[match(fam, family_n$family)]),
      if (fam != NO_FIT) sprintf("| %s | %d | %s | %s | %s | %s |", d$cluster, d$studies,
        arrow_md(d$c_inc, d$c_dec, d$c_nul, d$c_mix), d$verdict_causal, arrow_md(d$r_inc, d$r_dec, d$r_nul, d$r_mix), d$verdict))
  })))
codebook_md <- function(clusters, cl_desc) if (!nrow(cl_desc)) "_None._" else
  unlist(map(setdiff(unique(clusters$family), NO_FIT), function(fam) {
    d <- filter(cl_desc, family == fam, name %in% clusters$cluster)
    c(sprintf("- **%s**", fam), sprintf("  - _%s:_ %s", d$name, d$description)) }))
highlight_md <- function(clusters, rx) {
  d <- filter(clusters, grepl(rx, verdict), cluster != NO_FIT)
  if (!nrow(d)) return("_None._")
  sprintf("- **%s** _(%s)_ (%s): %d studies; %s%s.", d$cluster, d$family, d$verdict, d$studies,
          arrow_md(d$inc, d$dec, d$nul, d$mix),
          ifelse(d$c_inc + d$c_dec + d$c_nul + d$c_mix > 0,
                 sprintf("; causal: %s", arrow_md(d$c_inc, d$c_dec, d$c_nul, d$c_mix)), "; no causal evidence"))
}
# cols: the columns that say what was studied, named by their heading.
findings_md <- function(findings, clusters, causal_only, cols, file) {
  d <- findings %>% filter(causal == causal_only, cluster_result != "not reported") %>%
    arrange(match(cluster, clusters$cluster), desc(citations))
  if (!nrow(d)) return("_None._")
  unlist(map(unique(d$cluster), function(cn) {
    x <- filter(d, cluster == cn)
    shown <- head(x, if (causal_only) 40 else 15)
    c(sprintf("#### %s _(%d findings%s)_", cn, nrow(x),
              if (nrow(shown) < nrow(x)) sprintf("; %d most cited shown, all in %s", nrow(shown), file) else ""), "",
      sprintf("| Key | Study | %s | Evidence | Result | Finding |", paste(names(cols), collapse = " | ")),
      paste0("|", strrep("---|", 5 + length(cols))),
      sprintf("| %s%s | %s | %s | %s | %s | %s |", shown$key, if ("without_name" %in% names(shown)) ifelse(shown$without_name %in% TRUE, " ‡", "") else if ("found_by" %in% names(shown)) ifelse(shown$found_by %in% c("tags", "meaning"), " ‡", "") else "", md_cell(cite_short(shown)),
              do.call(paste, c(lapply(unname(cols), function(v) md_cell(shown[[v]])), sep = " | ")),
              shown$evidence, shown$result_shown, md_cell(shown$finding)), "")
  }))
}
themes_md <- function(themes) if (isTRUE(themes$failed)) sprintf("_The %d future directions could not be grouped into themes (the language model did not answer). Run the step again to retry; they are in the files._", themes$n) else
  if (is.null(themes) || !length(themes$themes)) "_No future directions found._" else {
  t <- as_tibble(themes$themes)
  unlist(map(seq_len(nrow(t)), function(i) c(
    sprintf("### %s _(%d studies)_", t$theme[i], length(t$keys[[i]])), t$summary[i], "",
    paste0("Suggested by: ", paste(sprintf("[%s]", t$keys[[i]]), collapse = " ")), "")))
}
refs_md <- function(papers) if (!nrow(papers)) "_None._" else paste0("[", papers$key, "] ", sub("^[0-9]+\\. ", "", cite_md(papers)))
