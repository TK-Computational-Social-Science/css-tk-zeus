# step1_explanations.R -- STEP 1, part 2: what explains the concept?
#
# Sourced by step1_concept.R (uses its variables: pool, concept, definition,
# names_all, phrase_q, OUT). Covers studies where the concept is the outcome, or a
# link in a causal chain that starts with a predictor; not what the concept predicts.
#   1. Finds studies that try to explain the concept and has the language model
#      code every one of them from its abstract: the concept's role, and each
#      predictor tested, with its evidence type (causal / correlational) and result.
#   2. Groups the predictors into clusters of related explanations (language model).
#   3. Judges the evidence per cluster from the coded results: confident, mixed or
#      mostly null (rules below, not the model).
#   4. Reads the closing sections of the open-access full texts (and full-text
#      passages for the rest) for the future research the authors suggest.
#   5. The language model writes a discussion of the explanations and groups the
#      future directions into themes.
# Output (in output/step1_concept/):
#   explanations_coded.json    the model's coding of each study (cached per paper)
#   predictor_clusters.json    the clusters and which predictor goes where (editable)
#   future_directions.json     directions and limitations per study (cached per paper)
#   explanations_synthesis.json, directions_themes.json   the model's write-ups
#   explanation_findings.csv   one row per study x predictor
#   explanation_clusters.csv   one row per cluster with the evidence counts and verdict
# Full texts are cached in output/fulltext/.

source("R/fulltext.R")

EXPL_VERSION <- 2          # bump when the coding schema or instructions change
expl_batch   <- 8          # studies per coding request
same_json <- function(a, b) identical(as.character(toJSON(a, auto_unbox = TRUE)),
                                      as.character(toJSON(b, auto_unbox = TRUE)))
enum <- function(...) list(type = "string", enum = list(...))
str_f <- function(desc) list(type = "string", description = desc)
# The model's JSON arrives as data frames; turn rows into plain lists (nested ones too).
df_rows <- function(df) if (!is.data.frame(df) || !nrow(df)) list() else
  lapply(seq_len(nrow(df)), function(i) lapply(df, function(col) if (is.list(col)) col[[i]] else col[i]))

# ---- E1. Studies that try to explain the concept
message("\n[E1/6] Searching for studies that explain the concept")
expl_q <- paste(phrase_q, "+ (determinant* | predictor* | predict* | cause* | driver* | antecedent* |",
                "explain* | effect* | impact* | influenc* | increas* | reduc* | decreas* | experiment* |",
                "intervention* | correlat* | associat* | shape* | fuel* | mitigat*)")
expl_found <- search_bulk(expl_q, max_results = 5000) %>% mutate(found_by = "explanations")
name_rx <- paste(names_all, collapse = "|")
expl_cands <- bind_rows(pool, filter(expl_found, !paperId %in% pool$paperId)) %>%
  filter(!is.na(abstract), nchar(abstract) > 200,
         grepl(name_rx, paste(title, abstract), ignore.case = TRUE)) %>%
  distinct(paperId, .keep_all = TRUE) %>%
  select(paperId, title, year, venue, citations, authors, doi, abstract, pdf, found_by)
# For testing: EXPL_LIMIT=n codes only the n most cited.
expl_limit <- suppressWarnings(as.integer(Sys.getenv("EXPL_LIMIT", "0")))
if (!is.na(expl_limit) && expl_limit > 0) expl_cands <- head(arrange(expl_cands, desc(citations)), expl_limit)
message(sprintf("  %d studies mention the concept and have an abstract; all are coded", nrow(expl_cands)))

# ---- E2. Coding: the concept's role and every predictor tested (cached per paper)
message("\n[E2/6] Coding the studies with the language model (", LLM_MODEL, ", ", LLM_PARALLEL, " requests at a time)")
expl_schema <- obj_schema(list(papers = list(type = "array", items = obj_schema(list(
  paperId = list(type = "string"),
  role_note = str_f("In a few words: what role the concept plays in this study"),
  role = enum("outcome", "mediator", "predictor_only", "descriptive_or_measurement", "not_empirical", "not_about_concept"),
  explanations = list(type = "array", items = obj_schema(list(
    predictor_as_studied = str_f("What the study tested as the explanation, as it defines or manipulates it"),
    finding = str_f("One sentence on its effect on or association with the concept; only what the text supports"),
    predictor = str_f("A short general label for the explanation, 2-6 words, lowercase, e.g. 'exposure to partisan media'"),
    evidence = list(type = "string", enum = list("causal: randomized", "causal: quasi-experimental",
                    "correlational: longitudinal", "correlational: cross-sectional", "review of other studies", "unclear"),
                    description = "'review of other studies' when the finding summarizes earlier research (reviews, meta-analyses)"),
    result = list(type = "string", enum = list("increases", "decreases", "null", "mixed/conditional", "not reported"),
                  description = "Direction for the CONCEPT: increases = more of the concept")))),
  design = list(type = "string", enum = list("survey experiment", "lab experiment", "field experiment", "natural experiment",
                "quasi-experiment", "panel/longitudinal", "cross-sectional observational",
                "text/content analysis", "qualitative", "review/meta-analysis", "simulation/model", "unclear"),
                description = paste("The study's own design. Reviews and meta-analyses: review/meta-analysis. Observational",
                                    "survey data: cross-sectional or panel/longitudinal. natural experiment only when the study",
                                    "exploits an event that assigns exposure as if at random.")),
  context = str_f("Only the country, population, sample size and period, e.g. 'US adults, n = 1,200, 2020'; empty if not stated"))))))
expl_instructions <- paste0(
  "The concept: ", concept, " (also called: ", paste(setdiff(names_all, concept), collapse = ", "), ").\n",
  "Definition: ", definition, "\n\n",
  "For each study, set role: 'outcome' if the study explains the concept (the concept is the outcome or ",
  "dependent variable, including interventions meant to change it); 'mediator' if the concept is a link in a ",
  "causal chain that starts with a predictor (X affects the concept, which affects something else); ",
  "'predictor_only' if the concept only predicts other things; otherwise one of the remaining labels.\n",
  "For 'outcome' and 'mediator' studies, list in explanations EVERY predictor, cause or intervention whose ",
  "effect on or association with the concept the study reports, one entry each. Never list effects OF the ",
  "concept on other things. For other roles, explanations is empty.\n",
  "Write predictor_as_studied and finding first, then choose the labels so that they agree with what you wrote. ",
  "evidence is 'causal' only when the design identifies a causal effect (random assignment, or a natural or ",
  "quasi-experiment such as a discontinuity, difference-in-differences or instrument); panel or other ",
  "observational data are 'correlational'. result is the direction for the concept: 'increases' means more ",
  "of the concept; 'null' only if the text reports no effect or association.")

coded_path <- file.path(OUT, "explanations_coded.json")
expl_basis <- list(version = EXPL_VERSION, instructions = expl_instructions)
coded <- list()
if (file.exists(coded_path)) {
  old <- read_json(coded_path, simplifyVector = FALSE)
  if (same_json(old$based_on, expl_basis)) coded <- old$coded
  else message("  The concept or the coding instructions changed; coding again")
}
save_expl <- function() write_json(
  list(note = "The language model's coding of each study (role of the concept; each predictor tested). Reused per paper until 'based_on' changes.",
       model = LLM_MODEL, based_on = expl_basis, coded = coded),
  coded_path, pretty = TRUE, auto_unbox = TRUE)

code_expl_batch <- function(chunk) {
  items <- paste(sprintf("paperId: %s\nTitle: %s (%s). %s\nAbstract: %s", chunk$paperId, chunk$title,
                         ifelse(is.na(chunk$year), "n.d.", chunk$year), ifelse(is.na(chunk$venue), "", chunk$venue),
                         chunk$abstract), collapse = "\n\n---\n\n")
  res <- llm_json(
    system = "You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess.",
    prompt = paste0(expl_instructions, "\n\nReturn one entry per study, with its paperId exactly as given.\n\n", items),
    schema = expl_schema, effort = "medium")
  pp <- map(df_rows(res$papers), function(p) { p$explanations <- df_rows(p$explanations); p })
  keep(pp, ~ .x$paperId %in% chunk$paperId)
}
# Code in rounds of parallel requests, saving after each round; studies the model
# leaves out get one more try.
for (pass in 1:2) {
  todo <- filter(expl_cands, !paperId %in% names(coded))
  if (!nrow(todo)) break
  message(sprintf("  %s: %d already coded, %d to code", if (pass == 1) "Coding" else "Retrying skipped studies",
                  sum(expl_cands$paperId %in% names(coded)), nrow(todo)))
  chunks <- split(todo, ceiling(seq_len(nrow(todo)) / expl_batch))
  rounds <- split(chunks, ceiling(seq_along(chunks) / (2 * LLM_PARALLEL)))
  for (r in rounds) {
    res <- unlist(llm_map(r, code_expl_batch), recursive = FALSE)
    for (p in res) coded[[p$paperId]] <- p
    save_expl()
    message(sprintf("  coded %d / %d", sum(expl_cands$paperId %in% names(coded)), nrow(expl_cands)))
  }
}
save_expl()

papers_coded <- map_dfr(coded[names(coded) %in% expl_cands$paperId], ~ tibble(
  paperId = .x$paperId, role = .x$role, role_note = .x$role_note, design = .x$design, context = .x$context))
expl_papers <- expl_cands %>% inner_join(papers_coded, by = "paperId") %>%
  filter(role %in% c("outcome", "mediator"))
findings <- map_dfr(coded[expl_papers$paperId], function(p) map_dfr(p$explanations, ~ tibble(
  paperId = p$paperId, predictor = tolower(trimws(.x$predictor)), predictor_as_studied = .x$predictor_as_studied,
  finding = .x$finding, evidence = .x$evidence, result = .x$result)))
if (!nrow(findings)) findings <- tibble(paperId = character(), predictor = character(), predictor_as_studied = character(),
                                        finding = character(), evidence = character(), result = character())
message(sprintf("  %d studies explain the concept (%d as mediator); %d findings on %d distinct predictors",
                nrow(expl_papers), sum(expl_papers$role == "mediator"), nrow(findings), n_distinct(findings$predictor)))

# ---- E3. Clusters of related predictors
message("\n[E3/6] Grouping the predictors into clusters")
labels <- sort(unique(findings$predictor))
cl_path <- file.path(OUT, "predictor_clusters.json")
cl_basis <- list(version = EXPL_VERSION, concept = concept, labels = labels)
cl <- NULL
if (file.exists(cl_path)) {
  old <- read_json(cl_path, simplifyVector = TRUE)
  if (same_json(old$based_on, cl_basis)) { cl <- old$generated; message("  Using ", cl_path, " (delete it to regroup)") }
}
if (is.null(cl) && length(labels)) {
  def <- llm_json(
    system = "You are an expert in the social and behavioral sciences organizing a literature review.",
    prompt = paste0(
      "Studies have tried to explain ", concept, ". Below are the short labels of every predictor they tested ",
      "(one per line). Group them into 12-30 clusters of related explanations. Each cluster is one kind of ",
      "explanation, named as a variable whose 'more' has a clear meaning (e.g. 'exposure to partisan media', ",
      "'cross-party contact'), so a study's result can be read as more of the cluster raising or lowering ",
      "the concept. Keep clusters narrow enough that their predictors would be expected to work the same way. ",
      "Give each a one-sentence description.\n\n", paste(labels, collapse = "\n")),
    schema = obj_schema(list(clusters = list(type = "array", items = obj_schema(list(
      name = str_f("Cluster name, lowercase"), description = str_f("One sentence")))))))
  cl_names <- unique(def$clusters$name)
  assign_batch <- function(lb) llm_json(
    system = "You are an expert in the social and behavioral sciences organizing a literature review.",
    prompt = paste0(
      "Assign each predictor label to the cluster it belongs to. polarity is 'same' if more of the label means ",
      "more of the cluster, 'reversed' if more of the label means less of the cluster (e.g. 'lack of contact' ",
      "in the cluster 'cross-party contact'). Use 'other' only if no cluster fits.\n\nClusters:\n",
      paste(sprintf("- %s: %s", def$clusters$name, def$clusters$description), collapse = "\n"),
      "\n\nLabels:\n", paste(lb, collapse = "\n")),
    schema = obj_schema(list(assignments = list(type = "array", items = obj_schema(list(
      label = list(type = "string"), cluster = do.call(enum, as.list(c(cl_names, "other"))),
      polarity = enum("same", "reversed")))))))$assignments
  asg <- bind_rows(llm_map(split(labels, ceiling(seq_along(labels) / 120)), assign_batch))
  asg <- asg %>% filter(label %in% labels) %>% distinct(label, .keep_all = TRUE)
  missing <- setdiff(labels, asg$label)
  if (length(missing)) asg <- bind_rows(asg, tibble(label = missing, cluster = "other", polarity = "same"))
  cl <- list(clusters = def$clusters, assignments = asg)
  write_json(list(note = "Clusters of predictors and each label's cluster and polarity, made by a language model. You may edit 'generated'; it is reused until 'based_on' changes.",
                  model = LLM_MODEL, generated_at = format(Sys.time(), "%Y-%m-%d %H:%M"),
                  based_on = cl_basis, generated = cl), cl_path, pretty = TRUE, auto_unbox = TRUE)
}
asg <- if (is.null(cl)) tibble(label = character(), cluster = character(), polarity = character()) else as_tibble(cl$assignments)
cl_desc <- if (is.null(cl)) tibble(name = character(), description = character()) else as_tibble(cl$clusters)

flip <- c(increases = "decreases", decreases = "increases")
findings <- findings %>% left_join(asg, by = c(predictor = "label")) %>%
  mutate(cluster = coalesce(cluster, "other"),
         # Results read as the effect of MORE of the cluster on the concept.
         cluster_result = ifelse(polarity %in% "reversed" & result %in% names(flip), flip[result], result),
         causal = startsWith(evidence, "causal"))


# ---- E4. Evidence per cluster. One result per study and cluster (a study with
#      different results within a cluster counts as mixed). Verdicts, from
#      studies with a reported result:
#        too few studies: fewer than 3;
#        mostly null:     at least half of them find no effect;
#        confident:       at least 70% find the same direction and at most 10% the opposite;
#        mixed:           anything else.
message("\n[E4/6] Judging the evidence per cluster")
# Findings that summarize earlier research (reviews) are shown but not counted.
study_level <- findings %>% filter(cluster_result != "not reported", evidence != "review of other studies") %>%
  group_by(cluster, paperId, causal) %>%
  summarise(res = if (n_distinct(cluster_result) == 1) first(cluster_result) else "mixed/conditional", .groups = "drop")
verdict <- function(inc, dec, nul, mix) {
  n <- inc + dec + nul + mix
  case_when(n < 3 ~ "too few studies",
            nul / n >= 0.5 ~ "mostly null",
            inc / n >= 0.7 & dec / n <= 0.1 ~ "confident: increases",
            dec / n >= 0.7 & inc / n <= 0.1 ~ "confident: decreases",
            TRUE ~ "mixed")
}
tally <- function(d) d %>% group_by(cluster) %>% summarise(
  studies = n_distinct(paperId), inc = sum(res == "increases"), dec = sum(res == "decreases"),
  nul = sum(res == "null"), mix = sum(res == "mixed/conditional"), .groups = "drop")
cl_all <- tally(study_level)
cl_causal <- tally(filter(study_level, causal)) %>% rename_with(~ paste0("c_", .x), -cluster)
cl_corr <- tally(filter(study_level, !causal)) %>% rename_with(~ paste0("r_", .x), -cluster)
clusters <- cl_all %>% left_join(cl_causal, by = "cluster") %>% left_join(cl_corr, by = "cluster") %>%
  mutate(across(where(is.numeric), ~ coalesce(.x, 0L)),
         verdict = verdict(inc, dec, nul, mix),
         verdict_causal = verdict(c_inc, c_dec, c_nul, c_mix)) %>%
  left_join(rename(cl_desc, cluster = name), by = "cluster") %>%
  arrange(cluster == "other", desc(studies))
save_csv(clusters, file.path(OUT, "explanation_clusters.csv"))

# Keys for the explanatory studies: E1, E2, ... by citations.
expl_papers <- expl_papers %>% arrange(desc(citations)) %>% mutate(key = paste0("E", row_number()))
findings <- findings %>% left_join(select(expl_papers, paperId, key, title, year, authors, venue, citations, doi), by = "paperId")
save_csv(findings, file.path(OUT, "explanation_findings.csv"))

# ---- E5. Future directions suggested by the authors, from full texts
message("\n[E5/6] Future directions: reading full texts")
ft <- ft_get(select(expl_papers, paperId, doi, pdf))
expl_papers <- left_join(expl_papers, ft, by = "paperId")
fd_path <- file.path(OUT, "future_directions.json")
fd_basis <- list(version = EXPL_VERSION)
fd <- list()
if (file.exists(fd_path)) {
  old <- read_json(fd_path, simplifyVector = FALSE)
  if (same_json(old$based_on, fd_basis)) fd <- old$papers
}
save_fd <- function() write_json(list(
  note = "Future research directions and limitations stated by the authors, extracted by a language model from full texts or full-text passages. Reused per paper.",
  model = LLM_MODEL, based_on = fd_basis, papers = fd), fd_path, pretty = TRUE, auto_unbox = TRUE)
fd_schema <- obj_schema(list(papers = list(type = "array", items = obj_schema(list(
  paperId = list(type = "string"),
  future_directions = str_array("Each direction for future research the authors suggest, one sentence each, in your words; empty if none"),
  limitations = str_array("Each limitation of their own study the authors acknowledge, one sentence each; empty if none"))))))
fd_prompt <- paste(
  "Below is text from a study on", concept, ". List only what the AUTHORS themselves suggest as directions",
  "for future research, and the limitations of their own study they acknowledge. Do not add your own ideas.",
  "Return one entry per study with its paperId exactly as given.")
read_full <- function(row) {
  res <- llm_json(system = "You extract information from scientific papers accurately and only from the text given.",
                  prompt = paste0(fd_prompt, "\n\npaperId: ", row$paperId, "\nTitle: ", row$title, "\n\n",
                                  ft_closing(row$ft_path)),
                  schema = fd_schema, effort = "low")
  map(keep(df_rows(res$papers), ~ .x$paperId == row$paperId), ~ c(.x, source = paste("full text:", row$ft_source)))
}
todo <- filter(expl_papers, !is.na(ft_path), !paperId %in% names(fd))
message(sprintf("  reading %d full texts (%d done before)", nrow(todo), sum(names(fd) %in% expl_papers$paperId)))
for (r in split(seq_len(nrow(todo)), ceiling(seq_len(nrow(todo)) / (2 * LLM_PARALLEL)))) {
  res <- unlist(llm_map(map(r, ~ todo[.x, ]), read_full), recursive = FALSE)
  for (p in res) fd[[p$paperId]] <- p
  save_fd()
  message(sprintf("  read %d / %d", sum(todo$paperId %in% names(fd)), nrow(todo)))
}

# Without a full text: full-text passages from Semantic Scholar's snippet search.
message("  full-text passages for papers without a full text")
no_ft <- filter(expl_papers, is.na(ft_path), !paperId %in% names(fd), !startsWith(paperId, "OpenAlex:"))
snip_q <- c("directions for future research should examine", "limitations of this study and future studies")
snips <- map_dfr(split(no_ft$paperId, ceiling(seq_along(no_ft$paperId) / 25)), function(ids)
  map_dfr(snip_q, function(q) {
    Sys.sleep(3)
    res <- tryCatch(s2_request(paste0(S2_GRAPH, "/snippet/search"),
                               list(query = q, paperIds = paste(ids, collapse = ","), limit = 100)),
                    error = function(e) { message("  skipped a passage search: ", conditionMessage(e)); NULL })
    if (is.null(res) || !length(res$data)) return(tibble())
    map_dfr(res$data, ~ tibble(corpusId = as.character(.x$paper$corpusId %||% NA), text = .x$snippet$text %||% NA))
  }))
if (nrow(snips)) {
  cm <- get_papers(paste0("CorpusId:", unique(snips$corpusId)), fields = "corpusId", raw = TRUE)
  cm <- tibble(paperId = map_chr(cm, ~ .x$paperId %||% NA), corpusId = map_chr(cm, ~ as.character(.x$corpusId %||% NA)))
  snips <- snips %>% inner_join(cm, by = "corpusId") %>% filter(paperId %in% no_ft$paperId) %>%
    distinct(paperId, text) %>% group_by(paperId) %>% summarise(text = paste(head(text, 4), collapse = " … "), .groups = "drop")
  sn_rows <- inner_join(no_ft, snips, by = "paperId")
  read_snips <- function(chunk) {
    items <- paste(sprintf("paperId: %s\nTitle: %s\nPassages: %s", chunk$paperId, chunk$title, chunk$text), collapse = "\n\n---\n\n")
    res <- llm_json(system = "You extract information from scientific papers accurately and only from the text given.",
                    prompt = paste0(fd_prompt, "\n\n", items), schema = fd_schema, effort = "low")
    map(keep(df_rows(res$papers), ~ .x$paperId %in% chunk$paperId), ~ c(.x, source = "full-text passages"))
  }
  res <- unlist(llm_map(split(sn_rows, ceiling(seq_len(nrow(sn_rows)) / 10)), read_snips), recursive = FALSE)
  for (p in res) fd[[p$paperId]] <- p
  save_fd()
}
directions <- map_dfr(fd[names(fd) %in% expl_papers$paperId], function(p) bind_rows(
  tibble(paperId = p$paperId, kind = "future direction", text = unlist(p$future_directions) %||% character(), source = p$source),
  tibble(paperId = p$paperId, kind = "limitation", text = unlist(p$limitations) %||% character(), source = p$source)))
if (!nrow(directions)) directions <- tibble(paperId = character(), kind = character(), text = character(), source = character())
directions <- left_join(directions, select(expl_papers, paperId, key), by = "paperId")
fd_sources <- map_chr(expl_papers$paperId, ~ if (is.null(fd[[.x]])) "none" else fd[[.x]]$source)
message(sprintf("  directions from %d full texts and %d passage sets; %d studies with neither",
                sum(startsWith(fd_sources, "full text")), sum(fd_sources == "full-text passages"), sum(fd_sources == "none")))

# ---- E6. The language model's discussion and the themes of the future directions
message("\n[E6/6] Writing the discussion and grouping future directions")
cite_short <- function(d) sprintf("%s (%s)", sub(";.*", " et al.", d$authors), ifelse(is.na(d$year), "n.d.", d$year))
cluster_lines <- paste(sprintf(
  "CLUSTER: %s (%s). %d studies. All: %d increase, %d decrease, %d null, %d mixed -> %s. Causal only: %d increase, %d decrease, %d null, %d mixed -> %s.",
  clusters$cluster, coalesce(clusters$description, ""), clusters$studies, clusters$inc, clusters$dec, clusters$nul,
  clusters$mix, clusters$verdict, clusters$c_inc, clusters$c_dec, clusters$c_nul, clusters$c_mix, clusters$verdict_causal),
  collapse = "\n")
# Up to 12 findings per cluster for the model: causal ones first, then the most cited.
example_lines <- findings %>% filter(cluster_result != "not reported") %>%
  arrange(cluster, desc(causal), desc(citations)) %>% group_by(cluster) %>% slice_head(n = 12) %>% ungroup() %>%
  with(paste(sprintf("[%s] (%s; %s) %s: %s -> %s", key, cluster, evidence, predictor_as_studied, finding, cluster_result),
             collapse = "\n"))
syn_e <- generate_cached(
  file.path(OUT, "explanations_synthesis.json"),
  based_on = list(version = EXPL_VERSION, clusters = cluster_lines, examples = example_lines),
  system = "You are a senior social scientist writing the literature section of a research proposal. Be precise, critical and concise.",
  effort = "high",
  prompt = paste0(
    "What explains ", concept, "? Definition: ", definition, "\n\n",
    "Clusters of explanations with the coded evidence (verdicts are computed by rule: confident = at least 70% ",
    "of studies find the same direction and at most 10% the opposite; mostly null = at least half find no effect):\n",
    cluster_lines, "\n\nExample findings (keys in brackets):\n", example_lines, "\n\n",
    "Write a discussion in Markdown, citing studies only by their keys, e.g. [E12]. Use only what is listed; ",
    "do not add studies from memory. Sections (### headings):\n",
    "1. Overview: the main families of explanation and how much each has been studied.\n",
    "2. Causal evidence: which explanations have experimental or quasi-experimental support, and for which ",
    "the evidence is only correlational.\n",
    "3. Confident findings.\n4. Mixed findings: what the disagreement seems to depend on (designs, contexts, ",
    "measures), where the findings suggest it.\n5. Mostly null findings.\n",
    "6. Gaps: explanations that are rarely tested, tested only correlationally, or only in few contexts."),
  schema = obj_schema(list(discussion_markdown = list(type = "string"))))

fd_lines <- directions %>% filter(kind == "future direction") %>%
  with(paste(sprintf("[%s] %s", key, substr(text, 1, 220)), collapse = "\n"))
themes <- if (nchar(fd_lines)) generate_cached(
  file.path(OUT, "directions_themes.json"),
  based_on = list(version = EXPL_VERSION, directions = fd_lines),
  system = "You are a senior social scientist summarizing a research agenda.",
  effort = "high",
  prompt = paste0(
    "Below are the directions for future research suggested by the authors of studies on ", concept,
    " (study keys in brackets). Group them into 8-15 themes. For each theme: a short name, two or three ",
    "sentences summarizing what the authors call for, and the keys of the studies that suggest it ",
    "(every key that fits). Use only what is listed.\n\n", fd_lines),
  schema = obj_schema(list(themes = list(type = "array", items = obj_schema(list(
    theme = list(type = "string"), summary = list(type = "string"), keys = str_array("Study keys, e.g. E12"))))))) else NULL

# ---- Report sections and result, used by step1_concept.R
arrow <- function(i, d, n, m) sprintf("%d ↑ · %d ↓ · %d null · %d mixed", i, d, n, m)
cl_table <- if (nrow(clusters)) c(
  "| Cluster | Studies | Causal evidence | Verdict (causal) | Correlational evidence | Verdict (all) |",
  "|---|---|---|---|---|---|",
  sprintf("| **%s** | %d | %s | %s | %s | %s |", clusters$cluster, clusters$studies,
          arrow(clusters$c_inc, clusters$c_dec, clusters$c_nul, clusters$c_mix), clusters$verdict_causal,
          arrow(clusters$r_inc, clusters$r_dec, clusters$r_nul, clusters$r_mix), clusters$verdict)) else "_No explanatory studies found._"
highlight <- function(rx) {
  d <- filter(clusters, grepl(rx, verdict), cluster != "other")
  if (!nrow(d)) return("_None._")
  sprintf("- **%s** (%s): %d studies; %s%s.", d$cluster, d$verdict, d$studies,
          arrow(d$inc, d$dec, d$nul, d$mix),
          ifelse(d$c_inc + d$c_dec + d$c_nul + d$c_mix > 0,
                 sprintf("; causal: %s", arrow(d$c_inc, d$c_dec, d$c_nul, d$c_mix)), "; no causal evidence"))
}
md_cell <- function(x) gsub("\\|", "/", ifelse(is.na(x) | x == "", "–", x))
evidence_tables <- function(causal_only) {
  d <- findings %>% filter(causal == causal_only, cluster_result != "not reported") %>%
    arrange(match(cluster, clusters$cluster), desc(citations))
  if (!nrow(d)) return("_None._")
  unlist(map(unique(d$cluster), function(cn) {
    x <- filter(d, cluster == cn)
    shown <- head(x, if (causal_only) 40 else 15)
    c(sprintf("#### %s _(%d findings%s)_", cn, nrow(x),
              if (nrow(shown) < nrow(x)) sprintf("; %d most cited shown, all in explanation_findings.csv", nrow(shown)) else ""), "",
      "| Key | Study | Predictor as studied | Evidence | Result | Finding |", "|---|---|---|---|---|---|",
      sprintf("| %s | %s | %s | %s | %s | %s |", shown$key, md_cell(cite_short(shown)), md_cell(shown$predictor_as_studied),
              shown$evidence, shown$cluster_result, md_cell(shown$finding)), "")
  }))
}
theme_md <- if (is.null(themes) || !length(themes$themes)) "_No future directions found._" else {
  t <- as_tibble(themes$themes)
  unlist(map(seq_len(nrow(t)), function(i) c(
    sprintf("### %s _(%d studies)_", t$theme[i], length(t$keys[[i]])), t$summary[i], "",
    paste0("Suggested by: ", paste(sprintf("[%s]", t$keys[[i]]), collapse = " ")), "")))
}
e_refs <- expl_papers %>% filter(key %in% c(findings$key, directions$key))
e_refs <- paste0("[", e_refs$key, "] ", sub("^[0-9]+\\. ", "", cite_md(e_refs)))

report_expl <- c(
  "# Part 2 — What explains the concept?", "",
  sprintf(paste0("_%d studies that mention the concept were coded from their abstracts by a language model (%s); ",
                 "%d explain it (%d with the concept as a mediator), with %d findings on %d distinct predictors in %d clusters. ",
                 "Only studies where the concept is the outcome or a link in a causal chain are included, not what it predicts. ",
                 "Each result is read as the effect of more of the cluster on the concept (↑ = more %s)._"),
          nrow(expl_cands), LLM_MODEL, nrow(expl_papers), sum(expl_papers$role == "mediator"), nrow(findings),
          n_distinct(findings$predictor), sum(clusters$cluster != "other"), concept), "",
  "## 10. Clusters of explanations", "",
  "_Verdicts per cluster, from one result per study: **confident** = at least 70% of studies find the same direction and at most 10% the opposite; **mostly null** = at least half find no effect; **mixed** = anything else; fewer than 3 studies = too few. Rules, not the model, set the verdicts; read the findings before relying on them._", "",
  cl_table, "",
  "## 11. Confident, mixed and mostly null explanations", "",
  "### Confident", highlight("^confident"), "",
  "### Mixed", highlight("^mixed"), "",
  "### Mostly null", highlight("^mostly null"), "",
  "## 12. Discussion",
  "_Written by a language model from the coded findings. Check claims against the studies before using them._", "",
  syn_e$discussion_markdown, "",
  "## 13. Causal explanations (randomized and quasi-experimental)", "", evidence_tables(TRUE),
  "## 14. Correlational explanations", "", evidence_tables(FALSE),
  "## 15. Future directions suggested by the authors",
  sprintf(paste0("_From the closing sections of %d open-access full texts and full-text passages of %d more papers, ",
                 "extracted by a language model; %d explanatory studies had neither. Limitations the authors ",
                 "acknowledge are in future_directions.json._"),
          sum(startsWith(fd_sources, "full text")), sum(fd_sources == "full-text passages"), sum(fd_sources == "none")), "",
  theme_md,
  "## 16. References for Part 2", "", e_refs, "")

expl_result <- list(
  n_coded = nrow(expl_cands), n_explanatory = nrow(expl_papers),
  n_findings = nrow(findings), n_full_texts = sum(startsWith(fd_sources, "full text")),
  clusters = select(clusters, cluster, description, studies, verdict, verdict_causal),
  files = list(findings = "explanation_findings.csv", clusters = "explanation_clusters.csv",
               coded = "explanations_coded.json", future_directions = "future_directions.json"))
