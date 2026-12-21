# step7_link.R -- STEP 7: studies of the relationship between the predictor (step 6)
# and the outcome concept (step 3).
#   a) Has anyone tested this relationship, or adjacent ones? With attention to
#      differences in how the predictor and the outcome are conceptualized.
#   b) Causal-inference and experimental studies of the relationship, in detail.
#   c) A discussion of similarities and differences in conceptualization,
#      approach and design.
# Step 3 has already collected every study naming the concept and coded the ones that
# explain it. Step 7 does not search for or code those again: it picks the ones closest to
# the predictor and only compares them with your conceptualization. Its own searches cover
# what step 3 cannot: adjacent outcomes and passages inside full texts.
#
# Tiers (--tier, see run_workflow.R):
#   fast    at most 150 candidates (100 from step 3), from abstracts and passages
#   middle  at most 500 (350 from step 3); the relevant ones are then read again in shortened full
#           texts the databases return directly (CORE, Europe PMC), several per request
#   slow    all candidates; + open-access PDFs, longer texts, one study per request
# The full-text round compares step 3's studies again and codes only this step's own again: step 3's
# codings stay step 3's. Run step 3 in the same tier first, so that it has coded enough of its studies.
#
# Input:   output/outcome/result.json, output/predictor/result.json
#          (no new input needed)
# Output:  output/link/
#            generated.json     search terms the language model derived from steps 3 and 6 (editable)
#            coded_papers.json  the language model's coding of each candidate study (cached per paper)
#            compared_papers.json   the model's comparison of the studies steps 3 and 6 have coded
#            compared_papers_fulltext.json, coded_papers_fulltext.json   middle and slow: the same
#                               from the full text; used instead of the abstract's in those tiers
#            synthesis.json     the language model's discussion of the coded studies
#            result.json        summary for the next step
#            searches.csv       this step's own search results (cached; see search_meta.json)
#            report.md, coded_studies.csv, candidates.csv, key_papers.bib
# Run from the project folder:  Rscript R/step7_link.R   (or via run_workflow.R)

source("R/semantic_scholar_lit_review.R")
source("R/llm.R")
used_before <- if (file.exists(.LLM_USED_FILE)) length(readLines(.LLM_USED_FILE, warn = FALSE)) else 0L     # requests of earlier steps of this run
source("R/studies.R")
source("R/clustering.R")          # embed_texts(): closeness of meaning, if configured
source("R/cache.R")               # same_json()
source("R/openalex.R")
source("R/tags.R")
source("R/fulltext.R")
source("R/memory.R")
source("R/dream.R")

ROOT  <- Sys.getenv("LIT_OUTPUT", "output")          # LIT_OUTPUT: e.g. a test folder
STEP1 <- file.path(ROOT, "outcome", "result.json")
STEP2 <- file.path(ROOT, "predictor", "result.json")
OUT   <- file.path(ROOT, "link")
dir.create(OUT, recursive = TRUE, showWarnings = FALSE)
for (f in c(STEP1, STEP2)) if (!file.exists(f)) stop("Run the earlier steps first: ", f, " not found", call. = FALSE)
TIER <- Sys.getenv("LIT_TIER", "fast")   # fast / middle / slow: see run_workflow.R
# (a fifth more since 0.4.0, to make room for candidates found by OpenAlex's tags and meaning search)
max_code  <- c(fast = 180, middle = 600, slow = Inf)[[TIER]]   # most candidates sent to the language model
max_step1 <- c(fast = 120, middle = 420, slow = Inf)[[TIER]]   # of those, from step 3's collection (closest to the predictor)
max_uncoded <- 100   # of those, at most this many that step 3 has not coded: coding them is step 3's job
ft_chars  <- c(fast = 0, middle = 8000, slow = 40000)[[TIER]]  # full text read per study
batch_n  <- 5        # studies per request

s1 <- read_json(STEP1, simplifyVector = TRUE)
s2 <- read_json(STEP2, simplifyVector = TRUE)
g2 <- s2$generated
if (is.null(s1$explanations) || is.null(s2$effects))
  stop("Step 7 needs steps 3 and 6: run `Rscript run_workflow.R ", paste(c(if (is.null(s1$explanations)) 2, if (is.null(s2$effects)) 4), collapse = " "), "` first.", call. = FALSE)
outcome      <- s1$inputs$concept
outcome_def  <- s1$inputs$definition
item         <- s1$inputs$survey_item
item_txt     <- sprintf("%s (%s)", item$question,
                        paste(sprintf("%s = %s", item$response_options$label, item$response_options$score), collapse = "; "))
outcome_names <- s1$names_all
mechanism    <- s2$inputs$mechanism
to_rx  <- function(w) paste0("\\b(", paste(gsub("\\*", "\\\\w*", w), collapse = "|"), ")\\b")

# The researcher's own conceptualization: the yardstick for every comparison.
yardstick <- paste0(
  "OUTCOME: ", outcome, " (also called: ", paste(setdiff(outcome_names, outcome), collapse = ", "), ")\n",
  "  Definition: ", outcome_def, "\n",
  "  Measured with the survey item: ", item_txt, "\n",
  "PREDICTOR: ", g2$predictor, "\n",
  "  Definition: ", g2$predictor_definition, "\n",
  "MECHANISM linking them: ", mechanism)

# ---- 0. Generated: terms for adjacent outcomes and full-text queries
message("\n[0/6] Generating link search terms")
gen <- generate_cached(
  file.path(OUT, "generated.json"),
  based_on = list(outcome_names = outcome_names, outcome_definition = outcome_def,
                  survey_item = item$question, predictor = g2$predictor,
                  predictor_definition = g2$predictor_definition, mechanism = mechanism),
  system = "You are an expert research librarian and methodologist in the social and behavioral sciences.",
  prompt = paste0(
    "A researcher wants every study that tested whether the predictor below affects the outcome ",
    "below, and studies of adjacent relationships.\n\n", yardstick, "\n\n",
    "Fields:\n",
    "- adjacent_outcome_terms: 10-16 exact search phrases (2-4 words, lowercase) for outcomes ",
    "that are close to the outcome but conceptualized differently (e.g. other components, ",
    "measures or neighbouring constructs of it). Do not repeat the outcome's own names.\n",
    "- snippet_queries: 8-12 natural-language queries (6-14 words) to search the FULL TEXT of ",
    "papers for passages that test or discuss the effect of the predictor (or its opposite, or ",
    "the mechanism) on the outcome. Vary the wording: different names for the predictor and the ",
    "outcome, and different designs (experiment, panel, natural experiment)."),
  schema = obj_schema(list(
    adjacent_outcome_terms = str_array("Exact search phrases for adjacent outcomes"),
    snippet_queries        = str_array("Natural-language full-text queries"))))

# ---- 1. This step's own searches: the predictor (or its opposite) with adjacent outcomes,
#         and full-text passages. Reused from searches.csv while the terms are unchanged
#         (delete search_meta.json to search again).
pred_side <- unique(c(g2$predictor_terms, g2$opposite_terms))
# OpenAlex tags for the relationship itself (R/tags.R): made-up titles of studies that test whether the predictor
# changes the outcome. Works closest in meaning to these titles, works carrying their keywords, and works that
# carry a keyword of the predictor's side AND one of the outcome's side (from steps 1 and 4) become candidates.
message("\nOpenAlex tags for the relationship")
tg_rel <- tag_frame(OUT, "relation", paste0("Predictor: ", g2$predictor, "\nDefinition: ", g2$predictor_definition,
                                           "\nOutcome: ", outcome_names[1], "\nDefinition: ", outcome_def, "\nThe researcher's reasoning: ", mechanism), TAG_FRAMES$relation)
side_keywords <- function(dir) { f <- file.path(dir, "tags.json"); if (!file.exists(f)) return(character())
  unique(unlist(map(read_json(f, simplifyVector = TRUE)$frames, ~ tag_keywords(.x)$id))) }
kw_out <- side_keywords(dirname(STEP1)); kw_pred <- side_keywords(dirname(STEP2))
kw_both <- intersect(kw_out, kw_pred); kw_out <- setdiff(kw_out, kw_both); kw_pred <- setdiff(kw_pred, kw_both)
search_basis <- list(search_version = 3, predictor_terms = pred_side,
                     adjacent = gen$adjacent_outcome_terms, snippet_queries = gen$snippet_queries,
                     tags = list(relation = tag_keywords(tg_rel)$id, outcome = kw_out, predictor = kw_pred))
meta_path <- file.path(OUT, "search_meta.json")
own_path  <- file.path(OUT, "searches.csv")
if (file.exists(meta_path) && file.exists(own_path) &&
    same_json(read_json(meta_path, simplifyVector = TRUE)$based_on, search_basis)) {
  message("\n[1/6] Reusing the searches in ", own_path, " (delete ", meta_path, " to search again)")
  own <- as_tibble(read.csv(own_path))
} else {
  message("\n[1/6] Searching: predictor with adjacent outcomes; full-text passages")
  adj <- search_bulk(paste(phrase_query(pred_side), "+", phrase_query(gen$adjacent_outcome_terms)),
                     max_results = 500) %>% mutate(src = "adj_outcome")
  # The snippet endpoint is rate-limited more strictly: space the requests and
  # skip a query that still fails rather than stopping the step.
  n_skipped <- 0L
  snips <- map_dfr(gen$snippet_queries, function(q) {
    Sys.sleep(3)
    tryCatch(search_snippets(q, limit = 20), error = function(e) {
      n_skipped <<- n_skipped + 1L; message("  skipped snippet query (", conditionMessage(e), "): ", q); NULL })
  })
  snip_papers <- tibble(); snip_by_paper <- tibble(paperId = character(), snippets = character())
  if (nrow(snips)) snips <- filter(snips, !is.na(corpusId))
  if (nrow(snips)) {
    cids <- paste0("CorpusId:", unique(snips$corpusId))
    snip_papers <- get_papers(cids) %>% mutate(src = "fulltext")
    ids <- get_papers(cids, fields = "corpusId", raw = TRUE)
    cmap <- tibble(paperId = map_chr(ids, ~ .x$paperId %||% NA), corpusId = map_chr(ids, ~ as.character(.x$corpusId %||% NA)))
    # The best 2 passages per paper, shown to the language model and in the report
    snip_by_paper <- inner_join(snips, cmap, by = "corpusId") %>% filter(!is.na(paperId)) %>%
      arrange(desc(score)) %>% group_by(paperId) %>%
      summarise(snippets = paste(head(unique(snippet), 2), collapse = " … "), .groups = "drop")
  }
  message("  OpenAlex: works by the relationship's tags and meaning, and by a keyword of each side")
  as_src <- function(d) if (!nrow(d)) tibble() else d %>% mutate(src = found_by) %>% select(-any_of(c("found_by", "oa_id", "oa_type", "language", "tagged")))
  rel <- as_src(tag_papers(tg_rel, max_tags = 300))
  pair <- if (length(kw_out) && length(kw_pred)) as_src(tag_papers(list(keywords = tibble(id = kw_pred, name = kw_pred, n_titles = 1L)), max_tags = 400,
                                                                   and_keywords = kw_out, meaning = FALSE)) else tibble()
  if (nrow(pair)) pair$src <- "tag_pair"
  own <- merge_found(adj, snip_papers, rel, pair) %>% left_join(snip_by_paper, by = "paperId")
  if (!"snippets" %in% names(own)) own$snippets <- NA_character_
  save_csv(own, own_path)
  # Kept for later runs only when complete: a skipped passage query or OpenAlex failing half-way would otherwise be reused for good.
  complete <- n_skipped == 0L && (identical(Sys.getenv("OFFLINE"), "1") || identical(Sys.getenv("LIT_TAGS"), "0") || oa_available())
  if (complete) write_json(list(note = "The searches that produced searches.csv; reused until 'based_on' changes.",
                                based_on = search_basis), meta_path, pretty = TRUE, auto_unbox = TRUE) else {
    unlink(meta_path); message("  (a search did not get through: these results are used now, and the next run searches again)") }
}

# ---- 2. Candidates: step 3's studies closest to the predictor, plus this step's own finds
message("\n[2/6] Selecting candidates")
as_chr <- function(d) mutate(d, across(everything(), as.character))
d1 <- dirname(STEP1)
step1_all <- as_chr(read.csv(file.path(d1, s1$files$papers)))
expl_csv <- file.path(d1, "search_cache", "explanations.csv")       # found for step 3
if (file.exists(expl_csv)) step1_all <- bind_rows(step1_all, as_chr(read.csv(expl_csv)))
step1_all <- step1_all %>% distinct(paperId, .keep_all = TRUE) %>%
  filter(!is.na(abstract), has_name(paste(title, abstract), outcome_names))
# Step 3's codings, and the keys (E1, E2, ...) its report uses for these studies.
coded1 <- read_json(file.path(d1, s1$explanations$files$coded), simplifyVector = FALSE)$coded
# After a slow run, step 3's report rests on its full-text codings where a study has one.
if (!is.null(s1$explanations$files$coded_fulltext)) {
  ft1 <- read_json(file.path(d1, s1$explanations$files$coded_fulltext), simplifyVector = FALSE)$coded
  coded1[names(ft1)] <- ft1
}
# Step 6's codings of studies on the predictor or its opposite, in the same form. They never name the
# outcome, so no study is in both. Those that test no effect are not coded here either.
coded2 <- list()
if (!is.null(s2$effects$files$coded)) {
  d2 <- dirname(STEP2)
  coded2 <- read_json(file.path(d2, s2$effects$files$coded), simplifyVector = FALSE)$coded
  if (!is.null(s2$effects$files$coded_fulltext)) {
    ft2 <- read_json(file.path(d2, s2$effects$files$coded_fulltext), simplifyVector = FALSE)$coded
    coded2[names(ft2)] <- ft2
  }
  coded2 <- lapply(coded2[setdiff(names(coded2), names(coded1))], function(p) {
    p$explanations <- lapply(p$effects, function(e) list(predictor_as_studied = e$predictor_as_studied,
      finding = paste0("[on ", e$outcome_as_studied, "] ", e$finding), evidence = e$evidence, result = e$result))
    p })
}
no_effect2 <- names(keep(coded2, ~ !.x$role %in% "tests_effects"))
coded_before <- c(coded1, coded2)
tier1 <- s1$explanations$tier %||% "not recorded"
tier_note <- if (TIER != "fast" && !isTRUE(match(tier1, c("fast", "middle", "slow")) >= match(TIER, c("fast", "middle", "slow"))))
  sprintf("Step 3 was last run in a lower tier (%s) than this step (%s), so it has coded fewer studies of the outcome. Run steps 1 and 3 with --tier %s, then this step again, for full coverage.", tier1, TIER, TIER)
if (length(tier_note)) message("  NOTE: ", tier_note)
keys1  <- as_chr(read.csv(file.path(d1, s1$explanations$files$findings))) %>% distinct(paperId, key)
role1  <- function(ids) map_chr(ids, ~ coded1[[.x]]$role %||% "")
# Coded in step 3 as not explaining the concept, or as not about it: cannot test predictor -> concept, and is not coded again
# here (in a slow run of 0.6.0, 440 studies step 3 had read as not about the concept were coded a second time). Such a study
# is looked at again only when this step's own search for the predictor found it (step 3 can miss a test of the predictor
# in a paper whose main subject is something else).
step1_all <- filter(step1_all, !role1(paperId) %in% c("predictor_only", "descriptive_or_measurement", "not_empirical", "not_about_concept"))
about <- paste(g2$predictor, g2$predictor_definition, mechanism)
docs  <- substr(paste(step1_all$title, step1_all$abstract), 1, 2000)
emb   <- embed_texts(c(about, docs))
step1_all$closeness <- if (is.null(emb)) text_similarity(about, docs) else {
  emb <- emb / sqrt(rowSums(emb^2)); as.vector(emb[-1, , drop = FALSE] %*% emb[1, ]) }
# Studies of the outcome that the relationship's tags or titles also found come first: two independent signs.
own_rel <- own$paperId[grepl("tags|meaning|tag_pair", own$found_by)]
# Then step 3's studies of explanations that a dream in step 4 matched to the predictor (R/dream.R).
dream_ids <- dream_step3_ids(ROOT)
from1 <- step1_all %>% arrange(desc(paperId %in% own_rel), desc(paperId %in% dream_ids), desc(closeness))
uncoded <- !from1$paperId %in% names(coded1)
from1 <- from1[!uncoded | cumsum(uncoded) <= max_uncoded, ]
from1 <- head(from1, max_step1) %>% mutate(found_by = "step1")

own <- as_chr(own)
pool <- bind_rows(from1, filter(own, !paperId %in% from1$paperId)) %>%
  mutate(found_by = ifelse(paperId %in% from1$paperId & paperId %in% own$paperId,
                           paste0("step1+", own$found_by[match(paperId, own$paperId)]), found_by),
         snippets = own$snippets[match(paperId, own$paperId)],
         abstract = gsub("\\s+", " ", trimws(abstract)),
         across(any_of(c("year", "citations", "closeness")), as.numeric))
# Found by step 6 to test no effect of the predictor: only of use here if a passage says otherwise.
pool <- filter(pool, !(paperId %in% no_effect2 & is.na(snippets)))
pool <- dedupe_studies(pool, keep_ids = names(coded_before))
txt <- paste(pool$title, coalesce(pool$abstract, ""), coalesce(pool$snippets, ""))
hit <- function(w) grepl(to_rx(w), txt, ignore.case = TRUE, perl = TRUE)
pool <- pool %>% mutate(
  from_step1  = startsWith(found_by, "step1"),
  m_outcome   = has_name(txt, outcome_names),
  m_adjacent  = hit(gen$adjacent_outcome_terms),
  m_predictor = hit(c(g2$predictor_terms, g2$predictor_markers)),
  m_opposite  = hit(g2$opposite_terms),
  m_mechanism = hit(g2$mechanism_terms),
  by_relation = grepl("tags|meaning|tag_pair", found_by),          # found by OpenAlex for the relationship itself
  by_meaning  = grepl("meaning", found_by, fixed = TRUE),
  prescore    = 3 * m_outcome + m_adjacent + 2 * m_predictor + m_opposite + m_mechanism +
                2 * (!is.na(snippets)) + 2 * by_relation + log1p(coalesce(citations, 0)) / 5) %>%     # (the brackets matter: ! binds weaker than +)
  # Found by the relationship's tags alone, a work is a candidate only if its text names the subjects like any other
  # (since 0.4.1: in 0.4.0 one in five such works was relevant, and none a direct test). Tags still raise the rank.
  filter(from_step1 | !is.na(snippets) | by_meaning |
         (m_outcome | m_adjacent) & (m_predictor | m_opposite | m_mechanism)) %>%
  filter(!not_a_study(title)) %>%                                  # datasets, registrations (by title)
  arrange(desc(from_step1), desc(prescore))
save_csv(pool, file.path(OUT, "candidates.csv"))
cands <- head(pool, max_code)
# For testing: EXPL_LIMIT=n uses only n, half of them from step 3, those already coded first.
expl_limit <- suppressWarnings(as.integer(Sys.getenv("EXPL_LIMIT", "0")))
if (!is.na(expl_limit) && expl_limit > 0) cands <- cands %>% arrange(!paperId %in% names(coded_before)) %>%
  group_by(from_step1) %>% slice_head(n = ceiling(expl_limit / 2)) %>% ungroup() %>% arrange(desc(from_step1))
use1  <- cands$paperId[map_lgl(cands$paperId, ~ (coded_before[[.x]]$role %||% "") %in% c("outcome", "mediator", "tests_effects") &&
                                                  length(coded_before[[.x]]$explanations) > 0)]
use2  <- intersect(use1, names(coded2))          # of those, coded in step 6
message(sprintf("  %d candidates (%d from step 3); using %d: %d already coded in step 3, %d in step 6, %d to code here",
                nrow(pool), sum(pool$from_step1), nrow(cands), length(use1) - length(use2), length(use2), nrow(cands) - length(use1)))

# ---- 3a. Studies steps 3 and 6 have coded: only compare them with the researcher's
#          conceptualization. Predictor, finding, direction, design and context are theirs.
message("\n[3/6] Comparing studies coded in steps 3 and 6; coding the others")
relevance_enum <- list("direct", "direct_opposite", "adjacent_outcome", "adjacent_predictor", "mechanism_only", "not_relevant")
relevance_desc <- paste(
  "direct: tests the effect of the predictor (as conceptualized here, or a close variant) on the outcome;",
  "direct_opposite: tests the effect of the predictor's opposite or absence on the outcome;",
  "adjacent_outcome: the predictor (or its opposite) on a neighbouring outcome;",
  "adjacent_predictor: a neighbouring predictor on the outcome;",
  "mechanism_only: tests the mechanism's pathway with the outcome but not via this predictor;",
  "not_relevant: none of these.")
rows <- function(df) if (!is.data.frame(df) || !nrow(df)) list() else
  lapply(seq_len(nrow(df)), function(i) lapply(df, function(col) col[[i]]))
link_schema <- obj_schema(list(papers = list(type = "array", items = obj_schema(list(
  paperId = list(type = "string"),
  outcome_as_studied = list(type = "string", description = "How the study measures the outcome; empty if not stated"),
  finding_no = list(type = "integer", description = "Number of the listed finding closest to the researcher's predictor; 0 if none is related"),
  note = list(type = "string", description = "Main difference from the researcher's conceptualization, one sentence"),
  predictor_match = list(type = "string", enum = list("same", "close", "different", "none")),
  outcome_match = list(type = "string", enum = list("same", "close", "different", "none")),
  relevance = list(type = "string", enum = relevance_enum, description = relevance_desc))))))
findings1 <- function(id) map_chr(coded_before[[id]]$explanations, ~ sprintf("%s: %s [%s; %s]", .x$predictor_as_studied, .x$finding, .x$evidence, .x$result))
link_path <- file.path(OUT, "compared_papers.json")
links <- list()
if (file.exists(link_path)) {
  old <- read_json(link_path, simplifyVector = FALSE)
  if (identical(old$based_on, yardstick))
    links <- keep(old$papers, ~ .x$paperId %in% use1 && identical(unlist(.x$findings), findings1(.x$paperId)))   # step 3's coding unchanged
}
# With a column `text` (full-text round) the study's text is shown too.
text_of <- function(chunk) if ("text" %in% names(chunk)) paste0("\nFull text (shortened):\n", chunk$text) else rep("", nrow(chunk))
# Studies of step 3 and of step 6 are asked about in separate requests: step 3's findings are all on the
# outcome, step 6's are on other outcomes, so there the outcome decides which finding is closest too.
by_step <- function(d, size) split(d, interaction(d$paperId %in% use2, ave(seq_len(nrow(d)), d$paperId %in% use2, FUN = function(i) ceiling(seq_along(i) / size)), drop = TRUE, lex.order = TRUE))
compare_batch <- function(chunk) {
  from2 <- chunk$paperId[1] %in% use2
  items <- map_chr(seq_len(nrow(chunk)), function(i) { f <- findings1(chunk$paperId[i]); paste0(
    "paperId: ", chunk$paperId[i], "\nTitle: ", chunk$title[i], "\nAbstract: ", chunk$abstract[i], text_of(chunk)[i],
    if (from2) "\nFindings on the effects of its predictor:\n" else "\nFindings on the outcome:\n", paste(sprintf("%d. %s", seq_along(f), f), collapse = "\n")) })
  res <- llm_json(
    system = "You are a careful methodologist comparing studies for a systematic review. Use only what the text supports.",
    prompt = paste0("The researcher's conceptualization:\n", yardstick,
      "\n\nThe studies below are already coded. For each, pick the listed finding closest to the researcher's ", if (from2) "question (both its predictor and its outcome) and " else "predictor and ",
      "compare its predictor and outcome with the researcher's. Write note first, then choose labels that agree with it. ",
      "Return one entry per study, with its paperId exactly as given.\n\n", paste(items, collapse = "\n\n---\n\n")),
    schema = link_schema, effort = "medium")
  keep(rows(res$papers), ~ .x$paperId %in% chunk$paperId && as.integer(.x$finding_no) %in% 0:length(findings1(.x$paperId)))
}
per <- batch_n
for (pass in 1:CODE_PASSES) {
  todo <- filter(cands, paperId %in% use1, !paperId %in% names(links))
  if (!nrow(todo)) break
  message(sprintf("  comparing %d studies", nrow(todo)))
  chunks <- by_step(todo, per)
  for (r in split(chunks, ceiling(seq_along(chunks) / (2 * LLM_PARALLEL)))) {
    for (p in unlist(unname(llm_map(r, compare_batch)), recursive = FALSE)) links[[p$paperId]] <- c(p, list(findings = as.list(findings1(p$paperId))))
    write_json(list(note = "Comparison of studies coded in steps 3 and 6 with 'based_on'. Reused while that and their coding are unchanged.",
                    based_on = yardstick, papers = links), link_path, pretty = TRUE, auto_unbox = TRUE)
  }
  got <- sum(todo$paperId %in% names(links))
  if (got == 0 && per == 1) break
  per <- smaller_batch(per, got, nrow(todo))
}
no_links <- tibble(paperId = character(), relevance = character(), predictor_match = character(), outcome_match = character(), coded_in = character())
link_rows <- function(links) if (!length(links)) no_links else map_dfr(links, function(l) {
  p <- coded_before[[l$paperId]]; n <- as.integer(l$finding_no)
  e <- if (n > 0) p$explanations[[n]]
  tibble(paperId = l$paperId, predictor_as_studied = e$predictor_as_studied %||% "", outcome_as_studied = l$outcome_as_studied %||% "",
         key_finding = e$finding %||% "", context = p$context %||% "", note = l$note %||% "",
         relevance = if (n > 0) l$relevance else "not_relevant",
         predictor_match = l$predictor_match, outcome_match = l$outcome_match, design = p$design,
         causal_identification = c("causal: randomized" = "randomized", "causal: quasi-experimental" = "quasi-experimental",
           "correlational: longitudinal" = "observational", "correlational: cross-sectional" = "observational")[e$evidence %||% "-"] %>%
           unname() %>% coalesce("none/unclear"),
         direction = c(increases = "increases outcome", decreases = "reduces outcome", null = "null",
           "mixed/conditional" = "mixed/conditional")[e$result %||% "-"] %>% unname() %>% coalesce("not reported"),
         coded_in = if (l$paperId %in% names(coded2)) "step 6" else "step 3")
})

# ---- 3b. The other candidates are coded here (cached per paper)
# Field order matters: the model writes the descriptive fields first and only then
# sets the labels, so the labels follow from what it wrote. Bump CODING_VERSION
# whenever the schema or instructions change, so cached codings are redone.
CODING_VERSION <- 2
code_schema <- obj_schema(list(papers = list(type = "array", items = obj_schema(list(
  paperId = list(type = "string"),
  predictor_as_studied = list(type = "string", description = "How the study conceptualizes/operationalizes its predictor or treatment; empty if none"),
  outcome_as_studied = list(type = "string", description = "How the study conceptualizes/measures its outcome; empty if none"),
  key_finding = list(type = "string", description = "One sentence; only what the text supports"),
  context = list(type = "string", description = "Country, population, sample, period, if stated"),
  note = list(type = "string", description = "Main difference from the researcher's conceptualization, or caveats"),
  relevance = list(type = "string", enum = relevance_enum, description = relevance_desc),
  predictor_match = list(type = "string", enum = list("same", "close", "different", "none"),
    description = "How predictor_as_studied compares with the researcher's predictor; none only if the study has no such predictor"),
  outcome_match = list(type = "string", enum = list("same", "close", "different", "none"),
    description = "How outcome_as_studied compares with the researcher's outcome; none only if the study has no such outcome"),
  design = list(type = "string", enum = list(
    "survey experiment", "lab experiment", "field experiment", "natural experiment",
    "quasi-experiment", "panel/longitudinal", "cross-sectional observational",
    "text/content analysis", "qualitative", "review/meta-analysis", "theory", "unclear")),
  causal_identification = list(type = "string", enum = list(
    "randomized", "quasi-experimental", "observational with controls", "descriptive", "none/unclear"),
    description = "randomized for any study that randomly assigns a treatment (including survey, lab and field experiments)"),
  direction = list(type = "string", enum = list(
    "reduces outcome", "increases outcome", "null", "mixed/conditional", "not reported", "not applicable"),
    description = "The direction of the effect stated in key_finding; null only if the text reports no effect"))))))

coding_instructions <- paste(
  "For each study, first write predictor_as_studied, outcome_as_studied, key_finding, context and note,",
  "then choose every label so that it agrees with what you wrote: direction must match key_finding,",
  "the match labels must match predictor_as_studied and outcome_as_studied as compared with the",
  "researcher's conceptualization, and an experiment that randomly assigns a treatment is 'randomized'.")

coded_path <- file.path(OUT, "coded_papers.json")
coding_basis <- list(coding_version = CODING_VERSION, yardstick = yardstick)
# Reuse earlier codings made against the same conceptualization. If only the coding
# instructions changed (older CODING_VERSION), keep them and later re-code just the
# studies whose labels fail the consistency checks.
coded <- tibble(paperId = character())
recheck_old <- FALSE
if (file.exists(coded_path)) {
  old <- read_json(coded_path, simplifyVector = TRUE)
  old_yard <- if (is.list(old$based_on)) old$based_on$yardstick else old$based_on
  old_ver  <- if (is.list(old$based_on)) old$based_on$coding_version else 1
  if (identical(old_yard, yardstick)) {
    coded <- as_tibble(old$coded)
    recheck_old <- !identical(as.numeric(old_ver), as.numeric(CODING_VERSION))
    if (recheck_old) message("  Coding instructions changed: keeping earlier codings, re-coding those that fail the checks")
  } else message("  Conceptualizations changed since the last coding; recoding")
}

# Consistency checks: flag labels that disagree with the model's own text.
effect_words <- "\\b(reduc|decreas|lower|increas|rais|improv|weaken|strengthen|diminish|boost|mitigat)\\w*"
null_words   <- "\\bno (significant |detectable )?(effect|evidence|difference)|did not|does not|fail|null|unaffected"
experimental <- c("survey experiment", "lab experiment", "field experiment")
coding_flags <- function(d) pmap_chr(list(d$direction, d$key_finding, d$design, d$causal_identification,
                                          d$relevance, d$predictor_match, d$outcome_match),
  function(dir, kf, des, ci, rel, pm, om) {
    f <- character()
    if (is.null(kf) || is.na(kf)) kf <- ""
    if (dir %in% c("null", "not reported") && grepl(effect_words, kf, ignore.case = TRUE) &&
        !grepl(null_words, kf, ignore.case = TRUE)) f <- c(f, "direction says no effect but the finding describes one")
    if (dir %in% c("reduces outcome", "increases outcome") && grepl(null_words, kf, ignore.case = TRUE) &&
        !grepl(effect_words, kf, ignore.case = TRUE)) f <- c(f, "direction says an effect but the finding says none")
    if (des %in% experimental && !ci %in% "randomized") f <- c(f, "experiment not labelled randomized")
    if (rel %in% c("direct", "direct_opposite") && (pm %in% "none" || om %in% "none"))
      f <- c(f, "direct test but a match label is 'none'")
    paste(f, collapse = "; ")
  })

code_batch <- function(chunk) {
  items <- paste(paste0(sprintf(
    "paperId: %s\nTitle: %s (%s). %s\nAbstract: %s%s",
    chunk$paperId, chunk$title, ifelse(is.na(chunk$year), "n.d.", chunk$year),
    ifelse(is.na(chunk$venue), "", chunk$venue), ifelse(is.na(chunk$abstract), "(no abstract)", chunk$abstract),
    ifelse(is.na(chunk$snippets), "", paste0("\nFull-text passages: ", chunk$snippets))), text_of(chunk)), collapse = "\n\n---\n\n")
  res <- llm_json(
    system = "You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess.",
    prompt = paste0("The researcher's conceptualization:\n", yardstick,
                    "\n\nCode each study below against it. Return one entry per study, with its paperId exactly as given. ",
                    coding_instructions, "\n\n", items),
    schema = code_schema, effort = "medium")
  as_tibble(res$papers) %>% filter(paperId %in% chunk$paperId)
}
save_coded <- function() write_json(
  list(note = "The language model's coding of each candidate study against 'based_on'. Reused per paper until 'based_on' changes.",
       model = LLM_MODEL, based_on = coding_basis, coded = coded),
  coded_path, pretty = TRUE, auto_unbox = TRUE)

# Earlier codings that fail the checks are dropped here, so the loop below re-codes them.
if (recheck_old && nrow(coded)) {
  # Only relevant studies: a wrong label on a study coded not_relevant never reaches the report.
  bad <- coded$paperId[coding_flags(coded) != "" & coded$relevance != "not_relevant" &
                       coded$paperId %in% setdiff(cands$paperId, use1)]
  message(sprintf("  %d earlier codings fail the checks and will be re-coded", length(bad)))
  coded <- filter(coded, !paperId %in% bad)
}

# Code in batches; studies the model leaves out of its answer are asked again, in smaller requests when few came back.
# The fast tier stops starting new requests after FAST_BUDGET_MIN minutes (default 30, as in steps 3 and 6) and
# reports on the studies coded by then; they come in order of closeness, so the closest are coded first. A later
# run continues with the rest.
to_code <- filter(cands, !paperId %in% use1)
deadline <- if (TIER == "fast") Sys.time() + 60 * as.numeric(Sys.getenv("FAST_BUDGET_MIN", "30")) else Inf
out_of_time <- FALSE
per <- batch_n
for (pass in 1:CODE_PASSES) {
  todo <- to_code %>% filter(!paperId %in% coded$paperId)
  if (!nrow(todo) || out_of_time) break
  message(sprintf("  %s: %d already coded, %d to code", if (pass == 1) "Coding" else "Retrying skipped studies",
                  sum(to_code$paperId %in% coded$paperId), nrow(todo)))
  chunks <- split(todo, ceiling(seq_len(nrow(todo)) / per))
  for (r in split(chunks, ceiling(seq_along(chunks) / (2 * LLM_PARALLEL)))) {
    if (Sys.time() > deadline) {
      out_of_time <- TRUE
      message(sprintf("  time budget of the fast tier used up: %d of %d studies coded; run again to code the rest", sum(to_code$paperId %in% coded$paperId), nrow(to_code)))
      break
    }
    coded <- bind_rows(coded, bind_rows(unname(llm_map(r, code_batch)))) %>% distinct(paperId, .keep_all = TRUE)
    save_coded()
    message(sprintf("  coded %d / %d", sum(to_code$paperId %in% coded$paperId), nrow(to_code)))
  }
  got <- nrow(todo) - sum(!to_code$paperId %in% coded$paperId)
  if (got == 0 && per == 1) break
  per <- smaller_batch(per, got, nrow(todo))
}
save_coded()     # records the current coding version even when nothing needed coding

# ---- 3c. Full texts (middle and slow). Studies relevant by their abstract are read again: those
#          step 3 has coded are only compared again (its findings stay), this step's own are coded
#          again. Saved apart from the abstract round, with the characters read per study, so every
#          tier can be run after any other: slow redoes middle's shorter readings, middle keeps slow's.
from_code <- coded %>% filter(paperId %in% to_code$paperId)
read_full <- character()
if (TIER != "fast") {
  message("\n[3c/6] Reading the relevant studies in full text")
  relevant <- c(link_rows(links) %>% filter(relevance != "not_relevant") %>% pull(paperId),
                if (nrow(from_code)) from_code$paperId[from_code$relevance != "not_relevant"])
  ft <- filter(cands, paperId %in% relevant)
  ft <- if (nrow(ft)) inner_join(ft, ft_get(select(ft, paperId, doi, pdf), pdf = TIER == "slow"), by = "paperId") %>% filter(!is.na(ft_path)) else
    mutate(ft, ft_path = character())
  ft$text <- map_chr(ft$ft_path, ft_body, max_chars = ft_chars)
  ft$chars <- ifelse(nchar(ft$text) < ft_chars, 40000, ft_chars)         # a text shorter than the limit was read whole
  ft <- filter(ft, nchar(text) > 0)
  full_path <- file.path(OUT, "compared_papers_fulltext.json")
  links_ft <- list()
  if (file.exists(full_path)) {
    old <- read_json(full_path, simplifyVector = FALSE)
    if (identical(old$based_on, yardstick))
      links_ft <- keep(old$papers, ~ .x$paperId %in% use1 && identical(unlist(.x$findings), findings1(.x$paperId)))
  }
  code_full_path <- file.path(OUT, "coded_papers_fulltext.json")
  coded_ft <- tibble(paperId = character(), chars = numeric())
  if (file.exists(code_full_path)) {
    old <- read_json(code_full_path, simplifyVector = TRUE)
    if (same_json(old$based_on, coding_basis) && is.data.frame(old$coded)) coded_ft <- as_tibble(old$coded)
  }
  in_rounds <- function(todo, f, save) {
    chunks <- split(todo, if (TIER == "slow") seq_len(nrow(todo)) else group_by_size(nchar(todo$text), 40000))
    for (r in split(chunks, ceiling(seq_along(chunks) / (2 * LLM_PARALLEL)))) save(unname(llm_map(r, f)))
  }
  for (pass in 1:2) {                                   # studies the model leaves out get one more try
    have <- c(map_dbl(links_ft, ~ as.numeric(.x$chars)), setNames(as.numeric(coded_ft$chars), coded_ft$paperId))
    todo <- filter(ft, coalesce(unname(have[paperId]), 0) < chars)
    if (!nrow(todo)) break
    message(sprintf("  %d studies to read (%d already read)", nrow(todo), nrow(ft) - nrow(todo)))
    chars_of <- setNames(todo$chars, todo$paperId)
    again <- filter(todo, paperId %in% use1)
    for (x in split(again, again$paperId %in% use2)) if (nrow(x)) in_rounds(x, compare_batch, function(res) {
      for (p in unlist(res, recursive = FALSE)) links_ft[[p$paperId]] <<- c(p, list(findings = as.list(findings1(p$paperId)), chars = chars_of[[p$paperId]]))
      write_json(list(note = "Like compared_papers.json, but compared with the full text at hand (middle and slow tier). 'chars': most characters read.",
                      based_on = yardstick, papers = links_ft), full_path, pretty = TRUE, auto_unbox = TRUE)
    })
    own_again <- filter(todo, !paperId %in% use1)
    if (nrow(own_again)) in_rounds(own_again, code_batch, function(res) {
      new <- bind_rows(res)
      if (!nrow(new)) return()
      new <- new %>% distinct(paperId, .keep_all = TRUE) %>% mutate(chars = unname(chars_of[paperId]))
      coded_ft <<- bind_rows(new, filter(coded_ft, !paperId %in% new$paperId))
      write_json(list(note = "Like coded_papers.json, but coded from the full text (middle and slow tier). 'chars': most characters read.",
                      model = LLM_MODEL, based_on = coding_basis, coded = coded_ft), code_full_path, pretty = TRUE, auto_unbox = TRUE)
    })
  }
  read_full <- intersect(ft$paperId, c(names(links_ft), coded_ft$paperId))
  links[intersect(read_full, names(links_ft))] <- links_ft[intersect(read_full, names(links_ft))]
  redone <- coded_ft %>% filter(paperId %in% read_full, paperId %in% from_code$paperId) %>% select(-chars)
  from_code <- bind_rows(filter(from_code, !paperId %in% redone$paperId), redone)
  message(sprintf("  %d of %d relevant studies read in full text", length(read_full), length(relevant)))
}
from_link <- link_rows(links)
from_code <- mutate(from_code, coded_in = "step 7")
if (nrow(from_code)) from_code$flags <- coding_flags(from_code)
if (nrow(from_link)) from_link$flags <- ifelse(from_link$relevance %in% c("direct", "direct_opposite") &
  (from_link$predictor_match == "none" | from_link$outcome_match == "none"), "direct test but a match label is 'none'", "")
coded <- bind_rows(from_link, from_code) %>% mutate(read_from = ifelse(paperId %in% read_full, "full text", "abstract"))
for (cc in setdiff(c("predictor_as_studied", "outcome_as_studied", "key_finding", "context", "note", "relevance", "predictor_match", "outcome_match", "design",
                     "causal_identification", "direction", "coded_in", "flags"), names(coded))) coded[[cc]] <- rep(NA_character_, nrow(coded))   # nothing compared or coded
n_coded <- nrow(coded)
if (n_coded < nrow(cands)) message(sprintf("  %d studies could not be coded and are left out", nrow(cands) - n_coded))

studies <- cands %>% select(paperId, title, year, venue, citations, authors, doi, pdf, found_by, snippets) %>%
  inner_join(coded, by = "paperId") %>% filter(relevance != "not_relevant")
rel_order <- c("direct", "direct_opposite", "adjacent_outcome", "adjacent_predictor", "mechanism_only")
causal_designs <- c("randomized", "quasi-experimental")
studies <- studies %>%
  mutate(relevance = factor(relevance, rel_order),
         causal = causal_identification %in% causal_designs,
         match_score = (predictor_match == "same") * 2 + (predictor_match == "close") +
                       (outcome_match == "same") * 2 + (outcome_match == "close")) %>%
  arrange(relevance, desc(causal), desc(match_score), desc(citations)) %>%
  mutate(key = paste0("S", row_number()), step1_key = keys1$key[match(paperId, keys1$paperId)],
         # Tables and counts use the relevance implied by the match labels: a "direct"
         # test whose predictor (or outcome) is unlike the researcher's is adjacent.
         # Keys and the discussion keep the model's own labels (and its CODING CHECK notes).
         relevance_used = factor(case_when(
           relevance %in% c("direct", "direct_opposite") & predictor_match == "none" ~ "adjacent_predictor",
           relevance %in% c("direct", "direct_opposite") & outcome_match == "none"   ~ "adjacent_outcome",
           TRUE ~ as.character(relevance)), rel_order))
save_csv(studies, file.path(OUT, "coded_studies.csv"))

# ---- 4. The language model's discussion. First a dream over the run's memory (R/dream.R): indirect paths through a variable
#      that is both an effect of the predictor (step 6) and an explanation of the outcome (step 3), and what might separate
#      opposite direct tests. Accepted ones are given to the discussion.
if (dream_on()) { message("\n  Dream: indirect paths and opposite direct tests"); dream_safely(dream_step7(ROOT, studies, g2$predictor, outcome, TIER), "indirect paths") }
memory_lines <- c(dream_path_lines(ROOT, for_model = TRUE), dream_moderator_lines(ROOT, "step7"))
message("\n[4/6] Writing the discussion with the language model")
cite_short <- function(d) sprintf("%s (%s)", sub(";.*", " et al.", d$authors), ifelse(is.na(d$year), "n.d.", d$year))
# At most 200 studies go into the discussion: closest relationship first, causal designs first.
# A request that fails (a fallback model may not take a prompt this long) is tried again with
# half as many studies; if none gets through, the report says so and a rerun tries again.
study_lines_of <- function(n) {
  d <- head(studies, n)
  if (nrow(d)) paste(sprintf(
    "[%s] %s. \"%s\". Relevance: %s. Predictor as studied: %s (match: %s). Outcome as studied: %s (match: %s). Design: %s; identification: %s. Direction: %s. Finding: %s. Context: %s. Note: %s%s",
    d$key, cite_short(d), d$title, d$relevance, d$predictor_as_studied,
    d$predictor_match, d$outcome_as_studied, d$outcome_match, d$design,
    d$causal_identification, d$direction, d$key_finding, d$context, d$note,
    ifelse(d$flags == "", "", paste0(". CODING CHECK: ", d$flags))),
    collapse = "\n") else "(no relevant studies were found)"
}
discuss <- function(n) {
  study_lines <- study_lines_of(n)
  generate_cached(
  file.path(OUT, "synthesis.json"), based_on = c(list(yardstick = yardstick, studies = study_lines), if (length(memory_lines)) list(memory = memory_lines)),
  system = "You are a senior methodologist writing the literature section of a research proposal. Be precise, critical and concise.",
  effort = "high",
  prompt = paste0(
    "The researcher's conceptualization:\n", yardstick, "\n\n",
    "Studies found and coded from titles, abstracts and full-text passages (keys in brackets):\n",
    study_lines, "\n\n",
    if (length(memory_lines)) paste0("From the review's other parts, checked by rule:\n", paste(memory_lines, collapse = "\n"),
                                     "\nUse these in sections 5 and 6 where they apply; cite only the keys of the studies above.\n\n"),
    "Write the discussion in Markdown, citing studies only by their keys, e.g. [S3]. Use only ",
    "the studies listed; do not add others from memory. Where the coding leaves something ",
    "unclear, say so. Where a CODING CHECK flags a label that disagrees with the finding, ",
    "rely on the finding text. Sections (### headings):\n",
    "1. Has this relationship been tested? Say plainly whether any study tests the predictor as ",
    "conceptualized here on the outcome as conceptualized here, and which come closest.\n",
    "2. Adjacent relationships: what has been tested with a different predictor, a different ",
    "outcome, or via the mechanism, and what that suggests.\n",
    "3. Differences in conceptualization: how studies conceptualize and operationalize the predictor ",
    "and the outcome compared with the researcher's (e.g. what counts as the predictor; which ",
    "component of the outcome and which measure), and why it matters for interpreting results.\n",
    "4. Causal and experimental evidence: each randomized or quasi-experimental study in turn: ",
    "treatment, outcome measure, sample, identification, finding, and how close it is to the ",
    "researcher's question.\n",
    "5. Similarities and differences in approach and design across the studies, and the overall ",
    "direction and consistency of findings.\n",
    "6. Gaps: what has not been tested, and what a study of the researcher's exact question would add."),
  schema = obj_schema(list(discussion_markdown = list(type = "string"))))
}
max_discussed <- 200
# A discussion saved from fewer studies (a model that could not take them all) is tried first, so a rerun asks nothing again.
saved_lines <- if (file.exists(file.path(OUT, "synthesis.json"))) tryCatch(read_json(file.path(OUT, "synthesis.json"), simplifyVector = TRUE)$based_on$studies, error = function(e) NULL)
if (!is.null(saved_lines)) for (k in c(100, 50)) if (nrow(studies) > k && identical(as.character(saved_lines), study_lines_of(k))) max_discussed <- k
syn <- NULL
repeat {
  syn <- tryCatch(discuss(max_discussed), error = function(e) { message("  the discussion could not be written: ", substr(conditionMessage(e), 1, 200)); NULL })
  if (!is.null(syn) || max_discussed <= 50 || nrow(studies) <= max_discussed / 2) break
  max_discussed <- max_discussed / 2
  message(sprintf("  trying again with the %d closest studies", max_discussed))
}
discussion_ok <- !is.null(syn)
if (!discussion_ok) syn <- list(discussion_markdown = "_The discussion could not be written (the language model did not answer). Run this step again to retry; everything else is reused._")

# ---- 5. Report. The run's memory is built first (R/memory.R): its rule-based flags are listed in the report.
message("\n[5/6] Writing report")
mem <- memory_update(ROOT)
lab <- c(direct = "Direct tests (predictor → outcome)", direct_opposite = "Opposite of the predictor → outcome",
         adjacent_outcome = "Predictor → adjacent outcome", adjacent_predictor = "Adjacent predictor → outcome",
         mechanism_only = "Mechanism → outcome (not via this predictor)")
md_cell <- function(x) gsub("\\|", "/", ifelse(is.na(x) | x == "", "–", x))
study_table <- function(d) {
  if (!nrow(d)) return("_None found._")
  c("| Key | Study | Predictor as studied (match) | Outcome as studied (match) | Design / identification | Finding |",
    "|---|---|---|---|---|---|",
    sprintf("| %s | %s, *%s* | %s (%s) | %s (%s) | %s / %s | %s: %s |",
            paste0(d$key, ifelse(d$read_from == "full text", " †", "")), cite_short(d), md_cell(d$title), md_cell(d$predictor_as_studied), d$predictor_match,
            md_cell(d$outcome_as_studied), d$outcome_match, d$design, d$causal_identification,
            d$direction, md_cell(d$key_finding)))
}
counts <- studies %>% count(relevance_used, causal) %>%
  tidyr::pivot_wider(names_from = causal, values_from = n, values_fill = 0)
count_md <- c("| Relationship | Randomized / quasi-experimental | Other designs |", "|---|---|---|",
              sprintf("| %s | %d | %d |", lab[as.character(counts$relevance_used)],
                      if ("TRUE" %in% names(counts)) counts$`TRUE` else 0L,
                      if ("FALSE" %in% names(counts)) counts$`FALSE` else 0L))
causal_d <- studies %>% filter(causal)
refs <- studies %>% mutate(ref = cite_md(studies)) %>% pull(ref)
refs <- paste0("[", studies$key, "] ", sub("^[0-9]+\\. ", "", refs),
               ifelse(is.na(studies$step1_key), "", paste0(" (step 3: ", studies$step1_key, ")")))

# The models that answered, over every start of this step in this folder (models_used.json): a rerun that
# only repeats the discussion would otherwise name one request as if it had coded everything.
models_path <- file.path(OUT, "models_used.json")
models_n <- if (file.exists(models_path)) unlist(read_json(models_path)$requests) else integer()
if (file.exists(.LLM_USED_FILE)) for (m in { u <- readLines(.LLM_USED_FILE, warn = FALSE); if (used_before > 0) tail(u, -used_before) else u }) models_n[[m]] <- (if (m %in% names(models_n)) models_n[[m]] else 0L) + 1L
if (length(models_n)) write_json(list(note = "Requests answered per model, over all starts of step 7 in this folder.", requests = as.list(models_n)), models_path, pretty = TRUE, auto_unbox = TRUE)
models_txt7 <- if (length(models_n)) paste(sprintf("%s (%d requests)", names(models_n), as.integer(models_n))[order(-models_n)], collapse = ", ") else llm_models_used()

report <- c(
  paste("# Step 7 LINK — Predictor → outcome:", g2$predictor, "→", outcome), "",
  sprintf("_Generated %s. %d candidate papers; the top %d were compared with your conceptualization (%d using step 3's coding, %d using step 6's, %d coded here) by a language model (%s); %d are relevant._",
          Sys.Date(), nrow(pool), n_coded, sum(from_link$coded_in == "step 3"), sum(from_link$coded_in == "step 6"), nrow(from_code), models_txt7, nrow(studies)), "",
  sprintf("_Tier: **%s** (%s). Run with --tier fast, middle or slow; see run_workflow.R._", TIER,
          c(fast = "at most 180 candidates, abstracts and full-text passages",
            middle = "at most 600 candidates; relevant ones also read in shortened full texts available in the databases",
            slow = "all candidates; relevant ones also read in full text, including open-access PDFs")[[TIER]]), "",
  if (!is.null(tg_rel)) c(
    "**OpenAlex tags for the relationship** _(tags.json: a language model wrote titles of studies that could test this relationship; OpenAlex gave them its keywords and topics)_:", "",
    tag_lines(tg_rel, "Predictor → outcome"),
    sprintf("- %d candidates were found this way (by the relationship's keywords, by closeness in meaning to the titles, or by carrying a keyword of each side); %d of them were compared, %d are relevant.",
            sum(pool$by_relation), sum(cands$by_relation), sum(studies$paperId %in% pool$paperId[pool$by_relation])), ""),
  if (TIER != "fast") c(sprintf("_%d of the relevant studies were read in full text (marked † in the tables); the others only as abstract and passages. For studies coded in steps 3 and 6 the finding shown is theirs._",
                                sum(studies$read_from == "full text")), ""),
  if (length(tier_note)) c(paste0("**Note:** ", tier_note), ""),
  "**Outcome:** ", outcome_def, "", "**Measured with:** ", item_txt, "",
  "**Predictor:** ", g2$predictor_definition, "", "**Mechanism:** ", mechanism, "",
  "## Overview", "", count_md, "",
  "## Discussion",
  "_Written by a language model from the coded studies below. Check claims against the studies before using them._",
  if (nrow(studies) > max_discussed) sprintf("_It covers the %d studies closest to your question; %d more are only in the tables below._", max_discussed, nrow(studies) - max_discussed), "",
  syn$discussion_markdown, "",
  "## Causal and experimental studies", "", study_table(causal_d), "",
  unlist(map(names(lab), function(r) c(paste("##", lab[[r]]), "",
                                       study_table(filter(studies, relevance_used == r)), ""))),
  "## Coding checks",
  "_Relevant studies whose labels disagree with the model's own finding or design text. A 'direct test' with a match label of 'none' is listed under the adjacent relationship in the tables above; read these studies before relying on them._", "",
  if (any(studies$flags != "")) with(filter(studies, flags != ""),
    sprintf("- **[%s]** %s: %s", key, cite_short(data.frame(authors, year)), flags)) else "_No disagreements found._", "",
  "## Full-text passages",
  "_Passages from paper bodies found by full-text search, for the relevant studies that have them._", "",
  if (any(!is.na(studies$snippets))) with(filter(studies, !is.na(snippets)),
    sprintf("- **[%s]** %s: “%s”", key, cite_short(data.frame(authors, year)), snippets)) else "_None._", "",
  if (length(dream_paths(ROOT))) c("## Indirect paths (from the run's memory)", "", dream_path_lines(ROOT), ""),
  if (memory_on()) c(tryCatch(memory_leads_lines(mem, 12), error = function(e) character()), "## Open questions from the memory", "", memory_report_lines(mem), dream_report_lines(ROOT, "step7"), ""),
  "## References", "", refs, "",
  "---",
  "_How this was made: studies of the outcome come from step 3 (the ones closest to the predictor), with",
  "step 3's and step 6's codings where they exist. This step searched only for the predictor with adjacent outcomes and for",
  "full-text passages. The comparisons are by a language model from titles, abstracts and passages, and from",
  "full texts for the studies marked †.",
  "Codings and the discussion can be wrong: verify against the papers._", memory_pointer())
writeLines(report, file.path(OUT, "report.md"))
save_bibtex(studies, file.path(OUT, "key_papers.bib"))

# ---- 6. Result for the next steps
message("\n[6/6] Saving result")
write_json(list(step = "7", created = format(Sys.time(), "%Y-%m-%d %H:%M"), tier = TIER, tier_step1 = tier1,
                n_full_text = sum(studies$read_from == "full text"),
                step1 = STEP1, step2 = STEP2, generated = gen,
                n_candidates = nrow(pool), n_coded = n_coded, n_coded_in_step3 = sum(from_link$coded_in == "step 3"), n_coded_in_step6 = sum(from_link$coded_in == "step 6"), n_relevant = nrow(studies), n_discussed = if (discussion_ok) min(nrow(studies), max_discussed) else 0L,
                n_flagged = sum(studies$flags != ""),
                n_by_relevance = as.list(table(studies$relevance_used)), n_causal = nrow(causal_d),
                files = list(report = "report.md", studies = "coded_studies.csv",
                             candidates = "candidates.csv", bibtex = "key_papers.bib")),
           file.path(OUT, "result.json"), pretty = TRUE, auto_unbox = TRUE)
message(sprintf("\nStep 7 done. %d relevant %s (%d causal). Report: %s",
                nrow(studies), if (nrow(studies) == 1) "study" else "studies", nrow(causal_d), file.path(OUT, "report.md")))
