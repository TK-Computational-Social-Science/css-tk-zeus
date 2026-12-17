# step1_explanations.R -- STEP 1, part 2: what explains the concept?
#
# Sourced by step1_concept.R (uses its variables: pool, concept, definition,
# names_all, phrase_q, OUT). Covers studies where the concept is the outcome, or a
# link in a causal chain that starts with a predictor; not what the concept predicts.
#   1. Finds studies that try to explain the concept and has the language model
#      code them from their abstracts: the concept's role, and each predictor tested, with
#      its evidence type (causal / correlational) and result. Codings that fail the checks
#      in R/studies.R are asked again once. The slow tier codes again from the full text.
#   2. Groups the predictors into clusters of related explanations (language model).
#   3. Judges the evidence per cluster from the coded results: confident, mixed or
#      mostly null (rules below, not the model).
#   4. Reads the closing sections of the open-access full texts (and full-text
#      passages for the rest) for the future research the authors suggest.
#   5. The language model writes a discussion of the explanations and groups the
#      future directions into themes.
# Output (in output/step1_concept/):
#   explanations_coded.json    the model's coding of each study (cached per paper)
#   explanations_coded_fulltext.json   slow tier: the same coding made from the full text
#   predictor_clusters.json    the clusters and which predictor goes where (editable)
#   future_directions.json     directions and limitations per study (cached per paper)
#   explanations_synthesis.json, directions_themes.json   the model's write-ups
#   explanation_findings.csv   one row per study x predictor
#   explanation_clusters.csv   one row per cluster with the evidence counts and verdict
# Full texts are cached in output/fulltext/.

source("R/fulltext.R")

EXPL_VERSION <- 4          # bump when the coding schema or instructions change
expl_batch   <- 5          # studies per coding request (small: each finishes quickly even when the server is busy)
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
expl_found <- cached("explanations", search_bulk(expl_q, max_results = 5000) %>% mutate(found_by = "explanations"))
coded_path <- file.path(OUT, "explanations_coded.json")
old_ids <- if (file.exists(coded_path)) names(read_json(coded_path, simplifyVector = FALSE)$coded) else character()
expl_cands <- bind_rows(pool, filter(expl_found, !paperId %in% pool$paperId)) %>%
  distinct(paperId, .keep_all = TRUE) %>%
  filter(has_name(paste(title, coalesce(abstract, "")), names_all))
n_no_abstract <- sum(is.na(expl_cands$abstract) | nchar(expl_cands$abstract) <= 200)
expl_cands <- filter(expl_cands, !is.na(abstract), nchar(abstract) > 200)
n_records <- nrow(expl_cands)
# One record per study: preprints, corrections and repeated records would count twice.
expl_cands <- dedupe_studies(expl_cands, keep_ids = old_ids) %>%
  select(paperId, title, year, venue, citations, authors, doi, abstract, pdf, found_by, n_versions)
n_mention <- nrow(expl_cands)
message(sprintf("  %d studies name the concept and have an abstract (%d repeated records merged; %d without an abstract left out)",
                n_mention, n_records - n_mention, n_no_abstract))
# Fast and middle code at most MAX_CODE studies, in fixed shares so that no kind of evidence
# crowds out the others: reviews, experiments and quasi-experiments, and all other (mostly
# observational) studies, each the most cited first. Slow codes all of them.
FAST_MAX_CODE <- 350; MIDDLE_MAX_CODE <- 1500
MAX_CODE <- c(fast = FAST_MAX_CODE, middle = MIDDLE_MAX_CODE, slow = Inf)[[TIER]]
CODE_SHARES <- c(review = 1/7, experiment = 3/7, other = 3/7)
expl_cands$type <- study_type(expl_cands$title, expl_cands$abstract)
n_by_type <- table(factor(expl_cands$type, names(CODE_SHARES)))
expl_cands <- pick_by_shares(expl_cands, expl_cands$type, MAX_CODE, CODE_SHARES)
# For testing: EXPL_LIMIT=n codes only the n most cited.
expl_limit <- suppressWarnings(as.integer(Sys.getenv("EXPL_LIMIT", "0")))
if (!is.na(expl_limit) && expl_limit > 0) expl_cands <- head(arrange(expl_cands, desc(citations)), expl_limit)
sel_by_type <- table(factor(expl_cands$type, names(CODE_SHARES)))
shares_txt <- paste(sprintf("%d of %d %s", as.integer(sel_by_type), as.integer(n_by_type),
                            c("reviews", "experiments", "other studies")), collapse = ", ")
message(sprintf("  coding %d of them: %s", nrow(expl_cands), shares_txt))

# ---- E2. Coding: the concept's role and every predictor tested (cached per paper)
message("\n[E2/6] Coding the studies with the language model (", LLM_MODEL, ", ", LLM_PARALLEL, " requests at a time)")
llm_health_check()
expl_schema <- obj_schema(list(papers = list(type = "array", items = obj_schema(list(
  paperId = list(type = "string"),
  role = enum("outcome", "mediator", "predictor_only", "descriptive_or_measurement", "not_empirical", "not_about_concept"),
  explanations = list(type = "array", items = obj_schema(list(
    predictor_as_studied = str_f("What the study tested as the explanation, as it defines or manipulates it; at most 15 words"),
    finding = str_f("Its effect on or association with the concept, at most 25 words; only what the text supports"),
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
  context = str_f("Only the country, population, sample size and period, e.g. 'US adults, n = 1,200, 2020'; empty if not stated"),
  future_directions = str_array("Directions for future research that the abstract itself states, at most 20 words each; usually empty"))))))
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
  "Be brief: short phrases, no repetition of the abstract. ",
  "evidence is 'causal' only when the design identifies a causal effect (random assignment, or a natural or ",
  "quasi-experiment such as a discontinuity, difference-in-differences or instrument); panel or other ",
  "observational data are 'correlational'. result is the direction for the concept: 'increases' means more ",
  "of the concept; 'null' only if the text reports no effect or association.")

allowed <- with(expl_schema$properties$papers$items$properties, list(
  role = unlist(role$enum), design = unlist(design$enum),
  evidence = unlist(explanations$items$properties$evidence$enum),
  result = unlist(explanations$items$properties$result$enum)))
# Reading old results: earlier versions of this file did not record the model of each study.
read_coded <- function(path, basis) {
  if (!file.exists(path)) return(list())
  old <- read_json(path, simplifyVector = FALSE)
  if (same_json(old$based_on, basis)) return(old$coded)
  message("  The concept or the coding instructions changed; coding again")
  list()
}
expl_basis <- list(version = EXPL_VERSION, instructions = expl_instructions)
coded <- read_coded(coded_path, expl_basis)
save_expl <- function() write_json(
  list(note = paste("The language model's coding of each study (role of the concept; each predictor tested), with the model that made it.",
                    "Reused per paper until 'based_on' changes. 'problems': checks the first answer failed (asked again once)."),
       based_on = expl_basis, coded = coded),
  coded_path, pretty = TRUE, auto_unbox = TRUE)

study_item <- function(chunk) sprintf("paperId: %s\nTitle: %s (%s). %s\nAbstract: %s", chunk$paperId, chunk$title,
  ifelse(is.na(chunk$year), "n.d.", chunk$year), ifelse(is.na(chunk$venue), "", chunk$venue), chunk$abstract)
label_rule <- paste("\npredictor must name what was studied, so that it makes sense on its own ('time spent on social media',",
                    "not 'time', 'intervention', 'causal' or 'correlational'). When the text says an effect was tested but",
                    "not what was found, result is 'not reported', not 'null'.")
ask_coding <- function(items, ids) {
  res <- llm_json(
    system = "You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess.",
    prompt = paste0(expl_instructions, label_rule, "\n\nReturn one entry per study, with its paperId exactly as given.\n\n",
                    paste(items, collapse = "\n\n---\n\n")),
    schema = expl_schema, effort = "medium")
  pp <- map(df_rows(res$papers), function(p) { p$explanations <- df_rows(p$explanations); p$model <- attr(res, "model"); p })
  keep(pp, ~ .x$paperId %in% ids)
}
# Second look at a coding that failed the checks: told what was wrong, once. What still
# fails is taken out (clean_coding), so no unusable label reaches the clusters.
recheck <- function(p, item) {
  pr <- coding_problems(p, allowed)
  if (!length(pr)) return(p)
  again <- tryCatch(ask_coding(paste0(item, "\n\nAn earlier coding of this study had these problems; avoid them:\n- ",
                                      paste(pr, collapse = "\n- ")), p$paperId), error = function(e) list())
  if (length(again) && length(coding_problems(again[[1]], allowed)) <= length(pr)) p <- again[[1]]
  p <- clean_coding(p, allowed)
  p$problems <- as.list(pr)
  p
}
# Code in parallel requests. Each request writes its result to coding_parts/ as soon
# as it returns, so a slow request never holds up the others and an interrupted run
# loses nothing; the parts are merged into explanations_coded.json. Studies the model
# leaves out get one more try. The fast tier stops starting new requests after
# FAST_BUDGET_MIN minutes and reports on what was coded by then.
FAST_BUDGET_MIN <- as.numeric(Sys.getenv("FAST_BUDGET_MIN", "30"))
parts_dir <- file.path(OUT, "coding_parts")
dir.create(parts_dir, showWarnings = FALSE)
merge_parts <- function() {
  for (f in list.files(parts_dir, "\\.json$", full.names = TRUE)) {
    x <- tryCatch(read_json(f, simplifyVector = FALSE), error = function(e) NULL)
    if (!is.null(x) && same_json(x$based_on, expl_basis)) for (p in x$papers) coded[[p$paperId]] <<- p
    unlink(f)
  }
  save_expl()
}
save_part <- function(papers, id) write_json(list(based_on = expl_basis, papers = papers),
  file.path(parts_dir, paste0(gsub("[^A-Za-z0-9]", "", id), ".json")), auto_unbox = TRUE)
merge_parts()          # parts left by an interrupted run
t_code <- Sys.time()
deadline <- if (TIER == "fast") t_code + FAST_BUDGET_MIN * 60 else Inf
mins <- function() as.numeric(Sys.time() - t_code, units = "mins")
for (pass in 1:2) {
  todo <- filter(expl_cands, !paperId %in% names(coded))
  if (!nrow(todo) || Sys.time() > deadline) break
  # Mixed order, so that a run cut short by the time budget still covers every type.
  todo <- todo %>% group_by(type) %>% mutate(pos = row_number() / n()) %>% ungroup() %>% arrange(pos)
  message(sprintf("  %s: %d already coded, %d to code", if (pass == 1) "Coding" else "Retrying skipped studies",
                  sum(expl_cands$paperId %in% names(coded)), nrow(todo)))
  llm_map(split(todo, ceiling(seq_len(nrow(todo)) / expl_batch)), function(ch) {
    if (Sys.time() > deadline) return(NULL)
    res <- ask_coding(study_item(ch), ch$paperId)
    save_part(res, ch$paperId[1])
    message(sprintf("  coded %d more (%.1f min)", length(res), mins()))
    TRUE
  })
  merge_parts()
  message(sprintf("  coded %d / %d (%.1f min so far)", sum(expl_cands$paperId %in% names(coded)), nrow(expl_cands), mins()))
}
# Check every selected coding, including those from earlier runs, and ask again for the ones that fail.
flagged <- keep(intersect(expl_cands$paperId, names(coded)), ~ is.null(coded[[.x]]$problems) && length(coding_problems(coded[[.x]], allowed)) > 0)
if (length(flagged)) {
  message(sprintf("  %d codings fail the checks; asking again for those", length(flagged)))
  llm_map(flagged, function(id) { save_part(list(recheck(coded[[id]], study_item(filter(expl_cands, paperId == id)))), id); TRUE })
  merge_parts()
}
for (id in intersect(expl_cands$paperId, names(coded))) coded[[id]] <- clean_coding(coded[[id]], allowed)
save_expl()
n_selected <- nrow(expl_cands)
if (any(!expl_cands$paperId %in% names(coded))) {
  message(sprintf("  reporting on the %d of %d selected studies coded%s", sum(expl_cands$paperId %in% names(coded)), n_selected,
                  if (TIER == "fast") " within the time budget" else " (the model left out the rest)"))
  expl_cands <- filter(expl_cands, paperId %in% names(coded))
}
model_of <- function(p) p$model %||% "glm-5.3, GLM Flash or MiniMax (not recorded)"

# ---- E2b. Full texts. Middle: what the databases return directly (CORE, Europe PMC);
#      slow: + open-access PDFs. In the slow tier the explanatory studies with a full text
#      are coded again from it, one study per request: abstracts often leave out null results
#      and secondary predictors. The full-text coding then replaces the abstract's.
explains <- function(ids) keep(ids, ~ coded[[.x]]$role %in% c("outcome", "mediator"))
ft <- tibble(paperId = character(), ft_source = character(), ft_path = character())
if (TIER != "fast") {
  message("\n[E2b/6] Full texts")
  ft <- ft_get(expl_cands %>% filter(paperId %in% explains(expl_cands$paperId)) %>% select(paperId, doi, pdf), pdf = TIER == "slow")
}
ft_coded <- list()
if (TIER == "slow") {
  ft_code_path <- file.path(OUT, "explanations_coded_fulltext.json")
  ft_basis <- c(expl_basis, list(source = "full text", max_chars = 40000))
  ft_coded <- read_coded(ft_code_path, ft_basis)
  save_ft <- function() write_json(list(note = "Like explanations_coded.json, but coded from the full text (slow tier). Used instead of the abstract's coding.",
                                        based_on = ft_basis, coded = ft_coded), ft_code_path, pretty = TRUE, auto_unbox = TRUE)
  todo <- inner_join(expl_cands, filter(ft, !is.na(ft_path), !paperId %in% names(ft_coded)), by = "paperId")
  message(sprintf("  coding %d studies from their full text", nrow(todo)))
  for (r in split(seq_len(nrow(todo)), ceiling(seq_len(nrow(todo)) / (2 * LLM_PARALLEL)))) {
    res <- llm_map(r, function(i) {
      item <- paste0(study_item(todo[i, ]), "\nFull text (shortened):\n", ft_body(todo$ft_path[i], ft_basis$max_chars))
      p <- ask_coding(item, todo$paperId[i])
      if (length(p)) recheck(p[[1]], item)
    })
    for (p in compact(res)) ft_coded[[p$paperId]] <- p
    save_ft()
    message(sprintf("  coded %d / %d from the full text", sum(todo$paperId %in% names(ft_coded)), nrow(todo)))
  }
  for (id in intersect(expl_cands$paperId, names(ft_coded))) {
    fdirs <- coded[[id]]$future_directions
    coded[[id]] <- ft_coded[[id]]
    coded[[id]]$future_directions <- fdirs
  }
}
n_ft_coded <- sum(expl_cands$paperId %in% names(ft_coded))
models_coding <- sort(table(map_chr(coded[expl_cands$paperId], model_of)), decreasing = TRUE)
models_coding <- paste(sprintf("%s: %d", names(models_coding), as.integer(models_coding)), collapse = "; ")

papers_coded <- map_dfr(coded[names(coded) %in% expl_cands$paperId], ~ tibble(
  paperId = .x$paperId, role = .x$role, design = .x$design, context = .x$context))
if (!nrow(papers_coded)) papers_coded <- tibble(
  paperId = character(), role = character(), design = character(), context = character())
expl_papers <- expl_cands %>% inner_join(papers_coded, by = "paperId") %>%
  filter(role %in% c("outcome", "mediator"))
findings <- map_dfr(coded[expl_papers$paperId], function(p) map_dfr(p$explanations, ~ tibble(
  paperId = p$paperId, predictor = tolower(trimws(.x$predictor)), predictor_as_studied = .x$predictor_as_studied,
  finding = .x$finding, evidence = .x$evidence, result = .x$result)))
if (!nrow(findings)) findings <- tibble(paperId = character(), predictor = character(), predictor_as_studied = character(),
                                        finding = character(), evidence = character(), result = character())
message(sprintf("  %d studies explain the concept (%d as mediator); %d findings on %d distinct predictors",
                nrow(expl_papers), sum(expl_papers$role == "mediator"), nrow(findings), n_distinct(findings$predictor)))

# ---- E3. Clusters of related predictors. The predictors are grouped by text similarity
#      (embeddings if configured, else TF-IDF; R/clustering.R), which takes seconds. Then
#      each cluster is named by the language model in one small request, which also marks
#      predictors that point the opposite way ('lack of contact' in 'cross-party contact').
#      Each name is saved as soon as it arrives (cluster_parts/), so a rerun continues; if
#      a request fails, the cluster gets a plain name from its most frequent predictor.
message("\n[E3/6] Grouping the predictors into clusters")
CLUSTER_VERSION <- 2
labels <- sort(unique(findings$predictor))
cl_path <- file.path(OUT, "predictor_clusters.json")
cl_basis <- list(version = EXPL_VERSION, cluster_version = CLUSTER_VERSION, concept = concept, labels = labels)
cl <- NULL
if (file.exists(cl_path)) {
  old <- read_json(cl_path, simplifyVector = TRUE)
  if (same_json(old$based_on, cl_basis) && !isTRUE(old$names_missing > 0)) { cl <- old$generated; message("  Using ", cl_path, " (delete it to regroup)") }
}
if (is.null(cl) && length(labels)) {
  grp <- cluster_texts(labels)
  freq <- table(findings$predictor)
  members <- split(labels, grp$cluster)
  message(sprintf("  %d predictors in %d groups by %s; naming them", length(labels), length(members), grp$method))
  parts <- file.path(OUT, "cluster_parts"); dir.create(parts, showWarnings = FALSE)
  part_file <- function(lb) {
    tf <- tempfile(); writeLines(c(concept, sort(lb)), tf)
    file.path(parts, paste0(unname(tools::md5sum(tf)), ".json"))
  }
  name_cluster <- function(lb) {
    f <- part_file(lb)
    if (file.exists(f)) return(read_json(f, simplifyVector = TRUE))
    lb_sorted <- lb[order(-as.integer(freq[lb]))]
    res <- llm_json(
      system = "You are an expert in the social and behavioral sciences organizing a literature review.",
      prompt = paste0(
        "Studies have tried to explain ", concept, ". The predictors below were grouped together because ",
        "their labels are similar (most frequent first). Name the group as one kind of explanation, phrased as a ",
        "variable whose 'more' has a clear meaning (e.g. 'exposure to partisan media', 'cross-party contact'), in ",
        "plain lowercase words (no underscores), at most 6 words. Name what the predictors share; never a catch-all ",
        "such as 'drivers of ", concept, "' or 'other factors'. Give a one-sentence description. List the ",
        "predictors (copied exactly) for which MORE means LESS of the named variable (e.g. 'lack of contact' ",
        "under 'cross-party contact'); usually none.\n\nPredictors:\n", paste(lb_sorted, collapse = "\n")),
      schema = obj_schema(list(name = str_f("Group name, plain lowercase words"), description = str_f("One sentence"),
                               reversed = str_array("Predictors, copied exactly, for which more means less of the group"))),
      effort = "low")
    out <- list(name = gsub("_", " ", tolower(trimws(as.character(res$name)[1]))),
                description = as.character(res$description)[1],
                reversed = intersect(as.character(unlist(res$reversed)), lb))
    if (!nzchar(out$name %||% "")) stop("empty name")
    if (grepl("^(drivers?|causes?|predictors?|determinants?|explanations?|factors?|other|various|mixed|misc)\\b", out$name))
      out$name <- paste0("mixed group: ", lb_sorted[1])      # says so, and keeps unrelated groups from merging
    write_json(out, f, auto_unbox = TRUE)
    out
  }
  named <- llm_map(unname(members), name_cluster)
  names_missing <- sum(map_lgl(named, is.null))          # > 0: the next run asks for these names again
  # Fallback for any group whose naming failed: its most frequent predictor, and predictors
  # starting with words like 'lack of' or 'less' marked as reversed.
  for (i in seq_along(members)) if (is.null(named[[i]])) {
    lb <- members[[i]]
    named[[i]] <- list(name = names(sort(freq[lb], decreasing = TRUE))[1],
                       description = paste("Predictors such as:", paste(head(lb, 4), collapse = "; ")),
                       reversed = lb[grepl("^(lack|absence|less|lower|low|reduced|decreas|fewer|no) ", lb)])
    message("  group ", i, " named by its most frequent predictor (naming request failed)")
  }
  # Groups given the same name are one cluster.
  nm <- vapply(named, function(x) x$name, "")
  asg <- bind_rows(lapply(seq_along(members), function(i) tibble(
    label = members[[i]], cluster = nm[i],
    polarity = ifelse(members[[i]] %in% unlist(named[[i]]$reversed), "reversed", "same"))))
  cl <- list(method = grp$method,
             clusters = tibble(name = nm, description = vapply(named, function(x) x$description %||% "", "")) %>%
               distinct(name, .keep_all = TRUE),
             assignments = asg)
  write_json(list(note = paste("Predictors grouped by", grp$method, "and each group named by a language model.",
                               "You may edit 'generated' (names, descriptions, each predictor's cluster and polarity); it is reused until 'based_on' changes."),
                  names_missing = names_missing, models = llm_models_used(), generated_at = format(Sys.time(), "%Y-%m-%d %H:%M"),
                  based_on = cl_basis, generated = cl), cl_path, pretty = TRUE, auto_unbox = TRUE)
}
asg <- if (is.null(cl) || !is.data.frame(cl$assignments)) tibble(label = character(), cluster = character(), polarity = character()) else
  as_tibble(cl$assignments) %>% select(any_of(c("label", "cluster", "polarity")))
cl_desc <- if (is.null(cl) || !is.data.frame(cl$clusters) || !"name" %in% names(cl$clusters))
  tibble(name = character(), description = character()) else as_tibble(cl$clusters)

flip <- c(increases = "decreases", decreases = "increases")
findings <- findings %>% left_join(asg, by = c(predictor = "label")) %>%
  mutate(cluster = coalesce(cluster, "other"),
         # Results read as the effect of MORE of the cluster on the concept.
         cluster_result = ifelse(polarity %in% "reversed" & result %in% names(flip), flip[result], result),
         # For tables: the result as reported, and how it counts when the predictor is reversed.
         result_shown = ifelse(result == cluster_result, result, sprintf("%s (opposite of the cluster, so counted as: %s)", result, cluster_result)),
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
counted <- findings %>% filter(cluster_result != "not reported", evidence != "review of other studies")
per_study <- function(d) d %>% group_by(cluster, paperId) %>%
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
cl_all <- tally(per_study(counted))
cl_causal <- tally(per_study(filter(counted, causal))) %>% rename_with(~ paste0("c_", .x), -cluster)
cl_corr <- tally(per_study(filter(counted, !causal))) %>% rename_with(~ paste0("r_", .x), -cluster)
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

# ---- E5. Future directions suggested by the authors. What is read depends on the tier:
#   fast:   abstracts only (directions an abstract states are captured during coding)
#   middle: + full texts the databases return directly (CORE, Europe PMC) and Semantic
#           Scholar full-text passages, read several papers per request
#   slow:   + open-access PDFs, downloaded and read paper by paper
message("\n[E5/6] Future directions (", TIER, " tier)")
abstract_fd <- map_dfr(coded[expl_papers$paperId], ~ tibble(
  paperId = .x$paperId, text = unlist(.x$future_directions) %||% character()))
if (!nrow(abstract_fd)) abstract_fd <- tibble(paperId = character(), text = character())
fd_path <- file.path(OUT, "future_directions.json")
fd_basis <- list(version = EXPL_VERSION)
fd <- list()
if (file.exists(fd_path)) {
  old <- read_json(fd_path, simplifyVector = FALSE)
  if (same_json(old$based_on, fd_basis)) fd <- old$papers
}
save_fd <- function() write_json(list(
  note = "Future research directions and limitations stated by the authors, extracted by a language model from full texts or full-text passages. Reused per paper.",
  based_on = fd_basis, papers = fd), fd_path, pretty = TRUE, auto_unbox = TRUE)
fd_schema <- obj_schema(list(papers = list(type = "array", items = obj_schema(list(
  paperId = list(type = "string"),
  future_directions = str_array("Each direction for future research the authors suggest, one sentence each, in your words; empty if none"),
  limitations = str_array("Each limitation of their own study the authors acknowledge, one sentence each; empty if none"))))))
fd_prompt <- paste(
  "Below is text from studies on", concept, ". For each study, list only what its AUTHORS suggest as",
  "directions for future research, and the limitations of their own study they acknowledge. Do not add",
  "your own ideas. Return one entry per study with its paperId exactly as given.")
read_texts <- function(chunk, source_of) {
  items <- paste(sprintf("paperId: %s\nTitle: %s\n%s", chunk$paperId, chunk$title, chunk$text), collapse = "\n\n=====\n\n")
  res <- llm_json(system = "You extract information from scientific papers accurately and only from the text given.",
                  prompt = paste0(fd_prompt, "\n\n", items), schema = fd_schema, effort = "low")
  map(keep(df_rows(res$papers), ~ .x$paperId %in% chunk$paperId),
      ~ c(.x, source = source_of[[.x$paperId]], tier = TIER, model = attr(res, "model")))
}
# Groups of papers whose texts together stay under `max_chars` (at least one paper each).
group_by_size <- function(n_chars, max_chars) {
  g <- integer(length(n_chars)); cur <- 1; tot <- 0
  for (i in seq_along(n_chars)) {
    if (tot > 0 && tot + n_chars[i] > max_chars) { cur <- cur + 1; tot <- 0 }
    g[i] <- cur; tot <- tot + n_chars[i]
  }
  g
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

expl_papers <- left_join(expl_papers, ft, by = "paperId")
if (TIER != "fast") {
  # Full texts not yet read, read only from passages, or (slow tier) read before only in the
  # middle tier's shorter extracts.
  todo <- expl_papers %>% filter(!is.na(ft_path), !map_lgl(paperId, ~ startsWith(fd[[.x]]$source %||% "", "full text") &&
                                                             (TIER != "slow" || identical(fd[[.x]]$tier, "slow"))))
  if (nrow(todo)) {
    per_paper <- if (TIER == "slow") 14000 else 6000
    todo$text <- map_chr(todo$ft_path, ft_closing, max_chars = per_paper)
    todo$source <- paste("full text:", todo$ft_source)
    message(sprintf("  reading %d full texts (%s)", nrow(todo),
                    if (TIER == "slow") "one paper per request" else "several papers per request"))
    read_in_rounds(todo, if (TIER == "slow") seq_len(nrow(todo)) else group_by_size(nchar(todo$text), 40000))
  }
  # No full text: full-text passages from Semantic Scholar's snippet search, 25 papers per search.
  no_ft <- filter(expl_papers, is.na(ft_path), !paperId %in% names(fd), !startsWith(paperId, "OpenAlex:"))
  message(sprintf("  full-text passages for %d papers without a full text", nrow(no_ft)))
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
      distinct(paperId, text) %>% group_by(paperId) %>%
      summarise(text = paste("Passages:", paste(head(text, 4), collapse = " … ")), .groups = "drop")
    sn_rows <- inner_join(select(no_ft, paperId, title), snips, by = "paperId") %>% mutate(source = "full-text passages")
    read_in_rounds(sn_rows, group_by_size(nchar(sn_rows$text), 40000))
  }
}
# Directions per study: from the best text read; otherwise what the abstract states.
directions <- bind_rows(
  map_dfr(fd[names(fd) %in% expl_papers$paperId], function(p) bind_rows(
    tibble(paperId = p$paperId, kind = "future direction", text = unlist(p$future_directions) %||% character(), source = p$source),
    tibble(paperId = p$paperId, kind = "limitation", text = unlist(p$limitations) %||% character(), source = p$source))),
  abstract_fd %>% filter(!paperId %in% names(fd)) %>% mutate(kind = "future direction", source = "abstract"))
if (!nrow(directions)) directions <- tibble(paperId = character(), kind = character(), text = character(), source = character())
directions <- left_join(directions, select(expl_papers, paperId, key), by = "paperId")
fd_sources <- map_chr(expl_papers$paperId, ~ if (!is.null(fd[[.x]])) fd[[.x]]$source
                      else if (.x %in% abstract_fd$paperId) "abstract" else "none")
message(sprintf("  directions from %d full texts, %d passage sets and %d abstracts; %d studies with none",
                sum(startsWith(fd_sources, "full text")), sum(fd_sources == "full-text passages"),
                sum(fd_sources == "abstract"), sum(fd_sources == "none")))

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
  with(paste(sprintf("[%s] (%s; %s) %s: %s -> %s", key, cluster, evidence, predictor_as_studied, finding, result_shown),
             collapse = "\n"))
# A failed write-up leaves a note in the report instead of stopping the step; a rerun
# retries it (everything else is reused).
syn_e <- if (!nrow(findings)) list(discussion_markdown = "_No coded findings to discuss._") else
  tryCatch(generate_cached(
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
    "The studies were selected in fixed shares (reviews, experiments, others), so do not draw conclusions ",
    "about how common experiments or any design are in the field.\n",
    "1. Overview: the main families of explanation and how much each has been studied.\n",
    "2. Causal evidence: which explanations have experimental or quasi-experimental support, and for which ",
    "the evidence is only correlational.\n",
    "3. Confident findings.\n4. Mixed findings: what the disagreement seems to depend on (designs, contexts, ",
    "measures), where the findings suggest it.\n5. Mostly null findings.\n",
    "6. Gaps: explanations that are rarely tested, tested only correlationally, or only in few contexts."),
  schema = obj_schema(list(discussion_markdown = list(type = "string")))),
  error = function(e) list(discussion_markdown = paste0(
    "_The discussion could not be written (", conditionMessage(e), "). Run step 1 again to retry; ",
    "everything else is reused._")))

fd_lines <- directions %>% filter(kind == "future direction") %>%
  with(paste(sprintf("[%s] %s", key, substr(text, 1, 220)), collapse = "\n"))
themes <- if (nchar(fd_lines)) tryCatch(generate_cached(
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
    theme = list(type = "string"), summary = list(type = "string"), keys = str_array("Study keys, e.g. E12"))))))),
  error = function(e) { message("  future-direction themes could not be written: ", conditionMessage(e)); NULL }) else NULL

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
              shown$evidence, shown$result_shown, md_cell(shown$finding)), "")
  }))
}
theme_md <- if (is.null(themes) || !length(themes$themes)) "_No future directions found._" else {
  t <- as_tibble(themes$themes)
  unlist(map(seq_len(nrow(t)), function(i) c(
    sprintf("### %s _(%d studies)_", t$theme[i], length(t$keys[[i]])), t$summary[i], "",
    paste0("Suggested by: ", paste(sprintf("[%s]", t$keys[[i]]), collapse = " ")), "")))
}
explanation_refs <- expl_papers %>% filter(key %in% c(findings$key, directions$key))
e_refs <- if (nrow(explanation_refs)) {
  paste0("[", explanation_refs$key, "] ", sub("^[0-9]+\\. ", "", cite_md(explanation_refs)))
} else "_None found._"

report_expl <- c(
  "# Part 2 — What explains the concept?", "",
  sprintf("_Tier: **%s** (%s). Run with --tier fast, middle or slow; see run_workflow.R._", TIER,
          c(fast = "abstracts only", middle = "abstracts + full texts and passages available in the databases",
            slow = "abstracts + database full texts + open-access PDFs read paper by paper")[[TIER]]), "",
  sprintf(paste0("_%d of the %d studies that name the concept were coded by a language model from their abstracts%s; ",
                 "%d explain it (%d with the concept as a mediator), with %d findings on %d distinct predictors in %d clusters. ",
                 "Only studies where the concept is the outcome or a link in a causal chain are included, not what it predicts._"),
          nrow(expl_cands), n_mention, if (n_ft_coded) sprintf(" (%d of them from the full text)", n_ft_coded) else "",
          nrow(expl_papers), sum(expl_papers$role == "mediator"), nrow(findings),
          n_distinct(findings$predictor), sum(clusters$cluster != "other")), "",
  sprintf(paste0("_Selection: %s%s. %s%d repeated records (preprints, corrections) were merged; %d studies without an abstract ",
                 "could not be coded._"), shares_txt,
          if (nrow(expl_cands) < n_selected) sprintf("; the %d-study selection was cut to %d by the time budget or skipped answers", n_selected, nrow(expl_cands)) else "",
          if (n_selected < n_mention) "Within each type the most cited come first. The shares are fixed, so the mix of designs below says nothing about the field. " else "",
          n_records - n_mention, n_no_abstract), "",
  sprintf("_Coded by: %s. %d codings failed the consistency checks and were redone or corrected._", models_coding,
          sum(map_lgl(coded[expl_cands$paperId], ~ length(.x$problems) > 0))), "",
  "## 10. Clusters of explanations", "",
  sprintf("_Predictors grouped by %s and each group named by a language model; see predictor_clusters.json (editable)._",
          cl$method %||% "a language model"), "",
  "_Verdicts per cluster, from one result per study: **confident** = at least 70% of studies find the same direction and at most 10% the opposite; **mostly null** = at least half find no effect; **mixed** = anything else; fewer than 3 studies = too few. Rules, not the model, set the verdicts; read the findings before relying on them._", "",
  sprintf("_↑ = more of the cluster goes with more %s; ↓ = with less._", concept), "",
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
  sprintf(paste0("_%s tier. Directions extracted by a language model from %d full texts, full-text passages of %d papers ",
                 "and %d abstracts; %d explanatory studies had none. Limitations the authors acknowledge are in ",
                 "future_directions.json._"), tools::toTitleCase(TIER),
          sum(startsWith(fd_sources, "full text")), sum(fd_sources == "full-text passages"),
          sum(fd_sources == "abstract"), sum(fd_sources == "none")), "",
  theme_md,
  "## 16. References for Part 2", "", e_refs, "")

expl_result <- list(
  n_coded = nrow(expl_cands), n_selected = n_selected, n_candidates = n_mention,
  n_explanatory = nrow(expl_papers),
  n_findings = nrow(findings), n_full_texts = sum(startsWith(fd_sources, "full text")),
  clusters = select(clusters, cluster, description, studies, verdict, verdict_causal),
  files = list(findings = "explanation_findings.csv", clusters = "explanation_clusters.csv",
               coded = "explanations_coded.json", future_directions = "future_directions.json"))
