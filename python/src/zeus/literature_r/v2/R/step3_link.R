# step3_link.R -- STEP 3: studies of the relationship between the predictor (step 2)
# and the outcome concept (step 1).
#   a) Has anyone tested this relationship, or adjacent ones? With attention to
#      differences in how the predictor and the outcome are conceptualized.
#   b) Causal-inference and experimental studies of the relationship, in detail.
#   c) A discussion of similarities and differences in conceptualization,
#      approach and design.
#
# Input:   output/step1_concept/result.json, output/step2_predictor/result.json
#          (no new input needed)
# Output:  output/step3_link/
#            generated.json     search terms the language model derived from steps 1-2 (editable)
#            coded_papers.json  the language model's coding of each candidate study (cached per paper)
#            synthesis.json     the language model's discussion of the coded studies
#            result.json        summary for the next step
#            report.md, coded_studies.csv, candidates.csv, key_papers.bib
# Run from the project folder:  Rscript R/step3_link.R   (or via run_workflow.R)

source("R/semantic_scholar_lit_review.R")
source("R/llm.R")

STEP1 <- "output/step1_concept/result.json"
STEP2 <- "output/step2_predictor/result.json"
OUT   <- "output/step3_link"
dir.create(OUT, recursive = TRUE, showWarnings = FALSE)
for (f in c(STEP1, STEP2)) if (!file.exists(f)) stop("Run the earlier steps first: ", f, " not found", call. = FALSE)
max_code <- as.integer(Sys.getenv("ZEUS_LITERATURE_MAX_CODE", "150"))      # most candidates sent to the language model for coding
batch_n  <- 15       # candidates per coding request

s1 <- read_json(STEP1, simplifyVector = TRUE)
s2 <- read_json(STEP2, simplifyVector = TRUE)
g2 <- s2$generated
outcome      <- s1$inputs$concept
outcome_def  <- s1$inputs$definition
item         <- s1$inputs$survey_item
item_txt     <- sprintf("%s (%s)", item$question,
                        paste(sprintf("%s = %s", item$response_options$label, item$response_options$score), collapse = "; "))
outcome_names <- s1$names_all
mechanism    <- s2$inputs$mechanism
to_rx  <- function(w) paste0("\\b(", paste(gsub("\\*", "\\\\w*", w), collapse = "|"), ")\\b")
any_of <- function(w) paste0("(", paste(w, collapse = " | "), ")")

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
    "outcome, and different designs (experiment, panel, natural experiment).\n",
    "- design_terms: 10-16 single words or short phrases (lowercase, * allowed) that identify ",
    "causal-inference or experimental designs in an abstract."),
  schema = obj_schema(list(
    adjacent_outcome_terms = str_array("Exact search phrases for adjacent outcomes"),
    snippet_queries        = str_array("Natural-language full-text queries"),
    design_terms           = str_array("Words identifying causal or experimental designs"))))

# ---- 1-2. Searches and pre-filter, reused from candidates.csv when nothing upstream
#           changed (delete search_meta.json to search again)
same_json <- function(a, b) identical(as.character(toJSON(a, auto_unbox = TRUE)),
                                      as.character(toJSON(b, auto_unbox = TRUE)))
search_basis <- list(search_version = 1, generated = gen,
                     step1_created = s1$created, step2_created = s2$created)
meta_path <- file.path(OUT, "search_meta.json")
cand_path <- file.path(OUT, "candidates.csv")
reuse_search <- file.exists(meta_path) && file.exists(cand_path) &&
  same_json(read_json(meta_path, simplifyVector = TRUE)$based_on, search_basis)
skipped_snippets <- 0L
if (reuse_search) {
  message("\n[1-2/6] Reusing the candidates in ", cand_path, " (delete ", meta_path, " to search again)")
  pool <- as_tibble(read.csv(cand_path, colClasses = c(paperId = "character")))
  skipped_snippets <- read_json(meta_path)$skipped_snippets %||% 0L
} else {
pred_side <- unique(c(g2$predictor_terms, g2$opposite_terms))
out_q  <- phrase_query(outcome_names)
adj_q  <- phrase_query(gen$adjacent_outcome_terms)
des_q  <- any_of(ifelse(grepl("\\s", gen$design_terms), paste0('"', gen$design_terms, '"'), gen$design_terms))

message("\n[1/6] Searching for studies that combine predictor and outcome")
runs <- list(
  direct     = paste(phrase_query(g2$predictor_terms), "+", out_q),
  opposite   = paste(phrase_query(g2$opposite_terms), "+", out_q),
  mechanism  = paste(phrase_query(g2$mechanism_terms), "+", out_q),
  adj_outcome = paste(phrase_query(pred_side), "+", adj_q),
  causal     = paste(phrase_query(unique(c(pred_side, g2$mechanism_terms))), "+", out_q, "+", des_q))
found <- imap(runs, function(q, nm) { message("  ", nm); search_bulk(q, max_results = 500) %>% mutate(src = nm) })
message("  relevance-ranked: predictor + outcome")
found$relevance <- search_keywords(c(keywords(g2$predictor, n = 4), keywords(outcome, n = 3)), "relevance")

message("  full-text snippets")
# The snippet endpoint is rate-limited more strictly: space the requests and
# skip a query that still fails rather than stopping the step.
snips <- map_dfr(gen$snippet_queries, function(q) {
  if (!.zeus_unified || !zeus_fixture()) Sys.sleep(3)
  tryCatch(search_snippets(q, limit = 20), error = function(e) {
    if (grepl("ZEUS_BUDGET_EXCEEDED", conditionMessage(e), fixed = TRUE)) stop(e)
    skipped_snippets <<- skipped_snippets + 1L
    message("  skipped snippet query (", conditionMessage(e), "): ", q); NULL })
})
if (!nrow(snips)) snips <- tibble(corpusId = character(), snippet = character(), score = numeric())
snips <- filter(snips, !is.na(corpusId))
snip_papers <- if (nrow(snips)) get_papers(paste0("CorpusId:", unique(snips$corpusId))) else tibble()
if (nrow(snip_papers)) {
  ids <- get_papers(paste0("CorpusId:", unique(snips$corpusId)), fields = "corpusId", raw = TRUE)
  cmap <- tibble(paperId = map_chr(ids, ~ .x$paperId %||% NA), corpusId = map_chr(ids, ~ as.character(.x$corpusId %||% NA)))
  snips <- left_join(snips, cmap, by = "corpusId")
  snip_papers <- mutate(snip_papers, src = "fulltext")
}

message("  papers found in both step 1 and step 2")
p1 <- read.csv(file.path("output/step1_concept", s1$files$papers), colClasses = c(paperId = "character"))
p2 <- read.csv(file.path("output/step2_predictor", s2$files$papers), colClasses = c(paperId = "character"))
both_ids <- intersect(p1$paperId, p2$paperId)
overlap <- if (length(both_ids)) get_papers(both_ids) %>% mutate(src = "steps1and2") else tibble()

pool <- merge_found(bind_rows(found), snip_papers, overlap) %>%
  mutate(abstract = gsub("\\s+", " ", trimws(abstract)))

# Full-text passages per paper (best 2), shown to the language model and in the report
snip_by_paper <- tibble(paperId = character(), snippets = character())
if (nrow(snips) && "paperId" %in% names(snips))
  snip_by_paper <- snips %>% filter(!is.na(paperId)) %>% arrange(desc(score)) %>% group_by(paperId) %>%
    summarise(snippets = paste(head(unique(snippet), 2), collapse = " … "), .groups = "drop")
pool <- left_join(pool, snip_by_paper, by = "paperId")

# ---- 2. Pre-filter and rank candidates before coding
message("\n[2/6] Pre-filtering ", nrow(pool), " candidates")
txt <- paste(pool$title, ifelse(is.na(pool$abstract), "", pool$abstract), ifelse(is.na(pool$snippets), "", pool$snippets))
hit <- function(w) grepl(to_rx(w), txt, ignore.case = TRUE, perl = TRUE)
pool <- pool %>% mutate(
  m_outcome   = hit(outcome_names),
  m_adjacent  = hit(gen$adjacent_outcome_terms),
  m_predictor = hit(c(g2$predictor_terms, g2$predictor_markers)),
  m_opposite  = hit(g2$opposite_terms),
  m_mechanism = hit(g2$mechanism_terms),
  m_design    = hit(gen$design_terms),
  n_sources   = lengths(strsplit(found_by, "+", fixed = TRUE)),
  prescore    = 3 * m_outcome + m_adjacent + 2 * m_predictor + m_opposite + m_mechanism +
                m_design + n_sources + 2 * !is.na(snippets) + log1p(pmax(citations, 0, na.rm = TRUE)) / 5) %>%
  filter((m_outcome | m_adjacent) & (m_predictor | m_opposite | m_mechanism) | !is.na(snippets)) %>%
  arrange(desc(prescore))
save_csv(pool, cand_path)
write_json(list(note = "The searches that produced candidates.csv; reused until 'based_on' changes.",
                based_on = search_basis, skipped_snippets = skipped_snippets), meta_path, pretty = TRUE, auto_unbox = TRUE)
}
cands <- head(pool, max_code)
message(sprintf("  %d candidates pass; coding the top %d", nrow(pool), nrow(cands)))

# ---- 3. The language model codes each candidate (cached per paper)
message("\n[3/6] Coding candidate studies with the language model")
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
  relevance = list(type = "string", enum = list(
    "direct", "direct_opposite", "adjacent_outcome", "adjacent_predictor", "mechanism_only", "not_relevant"),
    description = paste(
      "direct: tests the effect of the predictor (as conceptualized here, or a close variant) on the outcome;",
      "direct_opposite: tests the effect of the predictor's opposite or absence on the outcome;",
      "adjacent_outcome: the predictor (or its opposite) on a neighbouring outcome;",
      "adjacent_predictor: a neighbouring predictor on the outcome;",
      "mechanism_only: tests the mechanism's pathway with the outcome but not via this predictor;",
      "not_relevant: none of these.")),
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
empty_coded <- as_tibble(lapply(code_schema$properties$papers$items$properties, function(x) character()))
coded <- empty_coded
recheck_old <- FALSE
if (file.exists(coded_path)) {
  old <- read_json(coded_path, simplifyVector = TRUE)
  old_yard <- if (is.list(old$based_on)) old$based_on$yardstick else old$based_on
  old_ver  <- if (is.list(old$based_on)) old$based_on$coding_version else 1
  if (identical(old_yard, yardstick)) {
    if (length(old$coded)) coded <- as_tibble(old$coded)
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
  items <- paste(sprintf(
    "paperId: %s\nTitle: %s (%s). %s\nAbstract: %s%s",
    chunk$paperId, chunk$title, ifelse(is.na(chunk$year), "n.d.", chunk$year),
    ifelse(is.na(chunk$venue), "", chunk$venue), ifelse(is.na(chunk$abstract), "(no abstract)", chunk$abstract),
    ifelse(is.na(chunk$snippets), "", paste0("\nFull-text passages: ", chunk$snippets))), collapse = "\n\n---\n\n")
  res <- llm_json(
    system = "You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess.",
    prompt = paste0("The researcher's conceptualization:\n", yardstick,
                    "\n\nCode each study below against it. Return one entry per study, with its paperId exactly as given. ",
                    coding_instructions, "\n\n", items),
    schema = code_schema, effort = "medium")
  if (!length(res$papers)) return(empty_coded)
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
                       coded$paperId %in% cands$paperId]
  message(sprintf("  %d earlier codings fail the checks and will be re-coded", length(bad)))
  coded <- filter(coded, !paperId %in% bad)
}

# Code in batches; studies the model leaves out of its answer get one more try.
for (pass in 1:2) {
  todo <- cands %>% filter(!paperId %in% coded$paperId)
  if (!nrow(todo)) break
  message(sprintf("  %s: %d already coded, %d to code", if (pass == 1) "Coding" else "Retrying skipped studies",
                  sum(cands$paperId %in% coded$paperId), nrow(todo)))
  for (chunk in split(todo, ceiling(seq_len(nrow(todo)) / batch_n))) {
    coded <- bind_rows(coded, code_batch(chunk)) %>% distinct(paperId, .keep_all = TRUE)
    save_coded()
    message(sprintf("  coded %d / %d", sum(cands$paperId %in% coded$paperId), nrow(cands)))
  }
}
save_coded()     # records the current coding version even when nothing needed coding
n_coded <- sum(cands$paperId %in% coded$paperId)
if (n_coded < nrow(cands)) message(sprintf("  %d studies could not be coded and are left out", nrow(cands) - n_coded))
coded <- mutate(coded, flags = coding_flags(coded))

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
  mutate(key = paste0("S", row_number()),
         # Tables and counts use the relevance implied by the match labels: a "direct"
         # test whose predictor (or outcome) is unlike the researcher's is adjacent.
         # Keys and the discussion keep the model's own labels (and its CODING CHECK notes).
         relevance_used = factor(case_when(
           relevance %in% c("direct", "direct_opposite") & predictor_match == "none" ~ "adjacent_predictor",
           relevance %in% c("direct", "direct_opposite") & outcome_match == "none"   ~ "adjacent_outcome",
           TRUE ~ as.character(relevance)), rel_order))
save_csv(studies, file.path(OUT, "coded_studies.csv"))

# ---- 4. The language model's discussion
message("\n[4/6] Writing the discussion with the language model")
cite_short <- function(d) sprintf("%s (%s)", sub(";.*", " et al.", d$authors), ifelse(is.na(d$year), "n.d.", d$year))
study_lines <- if (nrow(studies)) paste(sprintf(
  "[%s] %s. \"%s\". Relevance: %s. Predictor as studied: %s (match: %s). Outcome as studied: %s (match: %s). Design: %s; identification: %s. Direction: %s. Finding: %s. Context: %s. Note: %s%s",
  studies$key, cite_short(studies), studies$title, studies$relevance, studies$predictor_as_studied,
  studies$predictor_match, studies$outcome_as_studied, studies$outcome_match, studies$design,
  studies$causal_identification, studies$direction, studies$key_finding, studies$context, studies$note,
  ifelse(studies$flags == "", "", paste0(". CODING CHECK: ", studies$flags))),
  collapse = "\n") else "(no relevant studies were found)"
syn <- generate_cached(
  file.path(OUT, "synthesis.json"), based_on = list(yardstick = yardstick, studies = study_lines),
  system = "You are a senior methodologist writing the literature section of a research proposal. Be precise, critical and concise.",
  effort = "high",
  prompt = paste0(
    "The researcher's conceptualization:\n", yardstick, "\n\n",
    "Studies found and coded from titles, abstracts and full-text passages (keys in brackets):\n",
    study_lines, "\n\n",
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

# ---- 5. Report
message("\n[5/6] Writing report")
lab <- c(direct = "Direct tests (predictor → outcome)", direct_opposite = "Opposite of the predictor → outcome",
         adjacent_outcome = "Predictor → adjacent outcome", adjacent_predictor = "Adjacent predictor → outcome",
         mechanism_only = "Mechanism → outcome (not via this predictor)")
md_cell <- function(x) gsub("\\|", "/", ifelse(is.na(x) | x == "", "–", x))
study_table <- function(d) {
  if (!nrow(d)) return("_None found._")
  c("| Key | Study | Predictor as studied (match) | Outcome as studied (match) | Design / identification | Finding |",
    "|---|---|---|---|---|---|",
    sprintf("| %s | %s, *%s* | %s (%s) | %s (%s) | %s / %s | %s: %s |",
            d$key, cite_short(d), md_cell(d$title), md_cell(d$predictor_as_studied), d$predictor_match,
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
refs <- paste0("[", studies$key, "] ", sub("^[0-9]+\\. ", "", refs))

report <- c(
  paste("# Step 3 — Predictor → outcome:", g2$predictor, "→", outcome), "",
  sprintf("_Generated %s. %d candidate papers found; %d of the top %d coded by a language model (%s); %d relevant._",
          Sys.Date(), nrow(pool), n_coded, nrow(cands), LLM_MODEL, nrow(studies)), "",
  "**Outcome:** ", outcome_def, "", "**Measured with:** ", item_txt, "",
  "**Predictor:** ", g2$predictor_definition, "", "**Mechanism:** ", mechanism, "",
  "## Overview", "", count_md, "",
  "## Discussion",
  "_Written by a language model from the coded studies below. Check claims against the studies before using them._", "",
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
  "## References", "", refs, "",
  "---",
  "_How this was made: Semantic Scholar searches combining the predictor, its opposite and the",
  "mechanism (step 2) with the outcome and adjacent outcomes (step 1), restricted versions for",
  "causal designs, full-text snippet search, and papers found in both earlier steps. Candidates were",
  "pre-filtered by keywords and the top ones coded by a language model from titles, abstracts and passages,",
  "not full texts. Codings and the discussion can be wrong: verify against the papers._")
writeLines(report, file.path(OUT, "report.md"))
save_bibtex(studies, file.path(OUT, "key_papers.bib"))

# ---- 6. Result for the next steps
message("\n[6/6] Saving result")
write_json(list(step = 3, created = format(Sys.time(), "%Y-%m-%d %H:%M"),
                step1 = STEP1, step2 = STEP2, generated = gen,
                n_candidates = nrow(pool), n_coded = n_coded, n_relevant = nrow(studies),
                skipped_snippets = skipped_snippets,
                n_flagged = sum(studies$flags != ""),
                n_by_relevance = as.list(table(studies$relevance_used)), n_causal = nrow(causal_d),
                files = list(report = "report.md", studies = "coded_studies.csv",
                             candidates = "candidates.csv", bibtex = "key_papers.bib")),
           file.path(OUT, "result.json"), pretty = TRUE, auto_unbox = TRUE)
message(sprintf("\nStep 3 done. %d relevant studies (%d causal). Report: %s",
                nrow(studies), nrow(causal_d), file.path(OUT, "report.md")))
