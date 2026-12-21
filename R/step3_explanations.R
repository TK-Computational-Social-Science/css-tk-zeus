# step3_explanations.R -- STEP 3: what explains the concept? (sourced by step1_outcome_topic.R)
#
# Sourced by step1_outcome_topic.R (uses its variables: pool, concept, definition,
# names_all, phrase_q, OUT). Covers studies where the concept is the outcome, or a
# link in a causal chain that starts with a predictor; not what the concept predicts.
#   1. Finds studies that try to explain the concept and has the language model
#      code them from their abstracts: the concept's role, and each predictor tested, with
#      its evidence type (causal / correlational) and result. Codings that fail the checks
#      in R/studies.R are asked again once. The slow tier codes again from the full text.
#   2. Sorts the predictors into explanations with a codebook (language model; R/codebook.R).
#   3. Judges the evidence per cluster from the coded results: confident, mixed or
#      mostly null (rules below, not the model).
#   4. Reads the closing sections of the open-access full texts (and full-text
#      passages for the rest) for the future research the authors suggest.
#   5. The language model writes a discussion of the explanations and groups the
#      future directions into themes.
# Output (in output/outcome/):
#   explanations_coded.json    the model's coding of each study (cached per paper)
#   explanations_coded_fulltext.json   slow tier: the same coding made from the full text
#   predictor_clusters.json    the clusters and which predictor goes where (editable)
#   future_directions.json     directions and limitations per study (cached per paper)
#   explanations_synthesis.json, directions_themes.json   the model's write-ups
#   explanation_findings.csv   one row per study x predictor
#   explanation_clusters.csv   one row per cluster with the evidence counts and verdict
# Full texts are cached in output/fulltext/.

source("R/fulltext.R")
source("R/codebook.R")
source("R/coding.R")

EXPL_VERSION <- 6          # bump when the coding schema or instructions change
expl_batch   <- 5          # studies per coding request (small: each finishes quickly even when the server is busy)

# ---- E1. Studies that try to explain the concept
message("\n[E1/6] Searching for studies that explain the concept")
expl_q <- paste(phrase_q, "+ (determinant* | predictor* | predict* | cause* | driver* | antecedent* |",
                "explain* | effect* | impact* | influenc* | increas* | reduc* | decreas* | experiment* |",
                "intervention* | correlat* | associat* | shape* | fuel* | mitigat*)")
expl_found <- cached("explanations", search_bulk(expl_q, max_results = 5000) %>% mutate(found_by = "explanations"))
coded_path <- file.path(OUT, "explanations_coded.json")
old_ids <- if (file.exists(coded_path)) names(read_json(coded_path, simplifyVector = FALSE)$coded) else character()
expl_all <- bind_rows(pool, if (nrow(expl_found)) filter(expl_found, !paperId %in% pool$paperId)) %>%
  distinct(paperId, .keep_all = TRUE)
# Papers this step's search added get the same tag marks as step 1's pool (they count in the ranking when a cap is hit).
if (exists("tags_found") && nrow(tags_found) && any(!expl_all$paperId %in% pool$paperId)) {
  new <- !expl_all$paperId %in% pool$paperId; nar <- filter(tags_found, tag_frame == "narrow")
  expl_all$by_tags[new]    <- expl_all$paperId[new] %in% tags_found$paperId | pool_key(expl_all[new, ]) %in% pool_key(tags_found)
  expl_all$tag_narrow[new] <- expl_all$paperId[new] %in% nar$paperId | pool_key(expl_all[new, ]) %in% pool_key(nar)
}
expl_named <- has_name(paste(expl_all$title, coalesce(expl_all$abstract, "")), names_all)
# Studies OpenAlex's tags or meaning search found for the concept in individual persons, which use none of
# the names: the most important of them are coded too, as far as the tier's added room allows (R/coding.R).
expl_extra <- expl_all[!expl_named & coalesce(expl_all$tag_narrow, FALSE), ]
# Importance, for when a tier cannot code everything: found by names and by tags, closeness to the definition
# (of individual persons, when step 2 has stated it), citations per year.
expl_rank <- expl_all[expl_named | expl_all$paperId %in% expl_extra$paperId, ]
expl_score <- setNames(importance(both = coalesce(expl_rank$by_tags, FALSE),
                                  closeness = sim_to(paste(definition, focus$individual_definition %||% ""), paste(expl_rank$title, coalesce(expl_rank$abstract, ""))),
                                  citations = expl_rank$citations, year = expl_rank$year), expl_rank$paperId)
sel <- select_studies(expl_all[expl_named, ], TIER, old_ids, extra = expl_extra, score = expl_score)
expl_cands <- sel$studies; n_mention <- sel$n_mention; n_no_abstract <- sel$n_no_abstract; shares_txt <- sel$shares_txt
n_extra <- sel$n_extra; n_extra_found <- sel$n_extra_found; extra_ids <- intersect(sel$studies$paperId, expl_extra$paperId)
message(sprintf("  %d studies name the concept and have an abstract (%d repeated records merged; %d without an abstract left out)",
                n_mention, sel$n_merged, n_no_abstract))
if (n_extra_found) message(sprintf("  %d more were found by OpenAlex's tags or meaning search without any name; the %d most important are coded too", n_extra_found, n_extra))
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
    predictor = str_f("A short general label for the explanation, 2-6 words, lowercase, naming the variable (e.g. 'exposure to X', 'strength of Y')"),
    evidence = EVIDENCE_FIELD,
    result = list(type = "string", enum = RESULTS,
                  description = "Direction for the CONCEPT: increases = more of the concept")))),
  design = DESIGN_FIELD,
  context = CONTEXT_FIELD,
  future_directions = DIRECTIONS_FIELD)))))
expl_instructions <- paste0(
  "The concept: ", concept, " (also called: ", paste(setdiff(names_all, concept), collapse = ", "), ").\n",
  "Definition: ", definition, "\n",
  focus_lines(focus, "concept"),
  if (!is.null(focus)) paste0("A study is about the concept when it measures it in individual persons, also when their answers are averaged. A study in which it is ",
    "only a property of groups, organizations or societies, or which is only about one of the neighbours listed and not about the concept, is 'not_about_concept'.\n"),
  "\n",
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

label_rule <- paste("\npredictor must name what was studied, so that it makes sense on its own ('time spent on an activity',",
                    "not 'time', 'intervention', 'causal' or 'correlational'). When the text says an effect was tested but",
                    "not what was found, result is 'not reported', not 'null'.")
expl_spec <- list(
  version = EXPL_VERSION, instructions = expl_instructions, label_rule = label_rule, schema = expl_schema, fields = STEP1_FIELDS, batch = expl_batch,
  path = coded_path, path_ft = file.path(OUT, "explanations_coded_fulltext.json"), parts_dir = file.path(OUT, "coding_parts"),
  note = paste("The language model's coding of each study (role of the concept; each predictor tested), with the model that made it.",
               "Reused per paper until 'based_on' changes. 'problems': checks the first answer failed (asked again once)."),
  note_ft = "Like explanations_coded.json, but coded from the full text (slow tier). Used instead of the abstract's coding.")
res <- code_abstracts(expl_spec, expl_cands, TIER)
coded <- res$coded; expl_cands <- res$studies; n_selected <- res$n_selected

# ---- E2b. Full texts (middle and slow); the slow tier codes the explanatory studies again from them
if (TIER != "fast") message("\n[E2b/6] Full texts")
res <- code_fulltexts(expl_spec, expl_cands, coded, TIER)
coded <- res$coded; ft <- res$ft; n_ft_coded <- res$n_ft
models_coding <- models_txt(coded[expl_cands$paperId])

expl_papers <- relevant_studies(expl_spec, expl_cands, coded)
findings <- map_dfr(unname(coded[expl_papers$paperId]), function(p) map_dfr(p$explanations, ~ tibble(
  paperId = p$paperId, predictor = tolower(trimws(.x$predictor)), predictor_as_studied = .x$predictor_as_studied,
  finding = .x$finding, evidence = .x$evidence, result = .x$result)))
if (!nrow(findings)) findings <- tibble(paperId = character(), predictor = character(), predictor_as_studied = character(),
                                        finding = character(), evidence = character(), result = character())
message(sprintf("  %d studies explain the concept (%d as mediator); %d findings on %d distinct predictors",
                nrow(expl_papers), sum(expl_papers$role == "mediator"), nrow(findings), n_distinct(findings$predictor)))

# ---- E3. Explanations: the predictors sorted with a codebook the model writes for this
#      concept (R/codebook.R): families, and within them specific explanations with definitions.
#      A predictor may fit none ("ungrouped"); a second sorting checks that definitions are clear.
#      Below, a 'cluster' is one specific explanation.
message("\n[E3/6] Sorting the predictors into explanations")
labels <- findings %>% group_by(label = predictor) %>% summarise(as_studied = first(predictor_as_studied), studies = list(unique(paperId)), .groups = "drop") %>%
  mutate(text = paste0(label, ": ", substr(coalesce(as_studied, ""), 1, 120)))
cl <- sort_labels(labels, table(findings$predictor), file.path(OUT, "predictor_clusters.json"), file.path(OUT, "cluster_parts"),
  basis = list(version = EXPL_VERSION, codebook_version = CODEBOOK_VERSION, concept = concept, definition = definition, labels = labels$text),
  concept, definition, names_all,
  note = paste("The codebook (clusters) and each predictor's place in it (assignments), by a language model. You may edit 'generated'",
               "(names, descriptions, each predictor's cluster and polarity); it is reused until 'based_on' changes."))
asg <- sorted_assignments(cl); cl_desc <- sorted_clusters(cl)

findings <- findings %>% left_join(asg, by = c(predictor = "label")) %>%
  mutate(cluster = coalesce(cluster, NO_FIT),
         # Results read as the effect of MORE of the cluster on the concept.
         cluster_result = flip_result(result, polarity %in% "reversed"),
         # For tables: the result as reported, and how it counts when the predictor is reversed.
         result_shown = ifelse(result == cluster_result, result, sprintf("%s (opposite of the explanation, so counted as: %s)", result, cluster_result)),
         causal = startsWith(evidence, "causal"))


# ---- E4. Evidence per cluster (the rules are in R/coding.R)
message("\n[E4/6] Judging the evidence per cluster")
ev <- judge_evidence(findings, cl_desc)
clusters <- ev$clusters; family_n <- ev$family_n
save_csv(clusters, file.path(OUT, "explanation_clusters.csv"))

# Keys for the explanatory studies: E1, E2, ... by citations.
expl_papers <- expl_papers %>% arrange(desc(citations)) %>% mutate(key = paste0("E", row_number()))
findings <- findings %>% left_join(select(expl_papers, paperId, key, title, year, authors, venue, citations, doi, any_of("found_by")), by = "paperId")
findings$without_name <- findings$paperId %in% extra_ids          # found by tags or meaning and using none of the names: marked ‡
save_csv(findings, file.path(OUT, "explanation_findings.csv"))
# A dream over the findings (R/dream.R): for explanations with opposite findings, a question about the studies that might
# separate them, answered for each study without its result. Accepted ones go to the discussion below.
if (dream_on() && nrow(findings)) { message("\n  Dream: what might separate opposite findings"); dream_safely(dream_step3(dirname(OUT), findings, coded, concept, TIER), "moderators") }
mod_lines <- dream_moderator_lines(dirname(OUT), "step3")

# ---- E5. Future directions suggested by the authors; what is read depends on the tier (R/coding.R)
message("\n[E5/6] Future directions (", TIER, " tier)")
expl_papers <- left_join(expl_papers, ft, by = "paperId")
res <- read_directions(expl_papers, coded, TIER, file.path(OUT, "future_directions.json"), list(version = EXPL_VERSION), concept)
directions <- res$directions; fd_sources <- res$sources

# ---- E6. The language model's discussion and the themes of the future directions
message("\n[E6/6] Writing the discussion and grouping future directions")
cl_lines <- cluster_lines(clusters, "EXPLANATION")
ex_lines <- example_lines(mutate(findings, what = predictor_as_studied))
# A failed write-up leaves a note in the report instead of stopping the step; a rerun
# retries it (everything else is reused).
syn_e <- if (!nrow(findings)) list(discussion_markdown = "_No study that explains the concept was found, so there is nothing to discuss._") else tryCatch(generate_cached(
  file.path(OUT, "explanations_synthesis.json"),
  based_on = c(list(version = EXPL_VERSION, clusters = cl_lines, examples = ex_lines), if (length(mod_lines)) list(moderators = mod_lines)),
  system = "You are a senior social scientist writing the literature section of a research proposal. Be precise, critical and concise.",
  effort = "high",
  prompt = paste0(
    "What explains ", concept, "? Definition: ", definition, "\n\n",
    "Explanations, by family, with the coded evidence ('ungrouped' predictors have nothing in common: do not treat them as one explanation) (verdicts are computed by rule: confident = at least 70% ",
    "of studies find the same direction and at most 10% the opposite; mostly null = at least half find no effect):\n",
    cl_lines, "\n\nExample findings (keys in brackets):\n", ex_lines, "\n\n",
    if (length(mod_lines)) paste0(paste(mod_lines, collapse = "\n"), "\nUse these in section 4 where they apply.\n\n"),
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
    "_The discussion could not be written (", conditionMessage(e), "). Run step 3 again to retry; ",
    "everything else is reused._")))

themes <- write_themes(directions, file.path(OUT, "directions_themes.json"), EXPL_VERSION, concept)

# ---- Report sections and result, used by step1_outcome_topic.R
ungrouped <- asg$label[asg$cluster == NO_FIT]
q <- cl$quality
evidence_tables <- function(causal_only) findings_md(findings, clusters, causal_only,
  c("Predictor as studied" = "predictor_as_studied"), "explanation_findings.csv")
e_refs <- refs_md(expl_papers %>% filter(key %in% c(findings$key, directions$key)))

report_expl <- c(
  "# Step 3 EXPLANATIONS — What explains the concept?", "",
  sprintf("_Tier: **%s** (%s). Run with --tier fast, middle or slow; see run_workflow.R._", TIER,
          c(fast = "abstracts only", middle = "abstracts + full texts and passages available in the databases",
            slow = "abstracts + database full texts + open-access PDFs read paper by paper")[[TIER]]), "",
  sprintf(paste0("_%d of the %d studies that name the concept were coded by a language model from their abstracts%s; ",
                 "%d explain it (%d with the concept as a mediator), with %d findings on %d distinct predictors, sorted into %d explanations. ",
                 "Only studies where the concept is the outcome or a link in a causal chain are included, not what it predicts._"),
          sum(!expl_cands$paperId %in% extra_ids), n_mention, if (n_ft_coded) sprintf(" (%d of them from the full text)", n_ft_coded) else "",
          nrow(expl_papers), sum(expl_papers$role == "mediator"), nrow(findings),
          n_distinct(findings$predictor), sum(clusters$cluster != NO_FIT)), "",
  if (nrow(expl_all) > nrow(pool)) c(sprintf("_This step's own search for explanations added %d papers to the %d that step 1 collected. They are in `search_cache/explanations.csv`, not in `all_papers.csv`._",
                                           nrow(expl_all) - nrow(pool), nrow(pool)), ""),
  if (n_extra_found) c(sprintf(paste0("_Found without a name: OpenAlex's tags and meaning search found %d more studies with an abstract that use none of the names. The %d most important ",
                 "were coded as well (%d coded, %d of them explain the concept); they are marked ‡ in the tables and TRUE under without_name in explanation_findings.csv._"),
          n_extra_found, n_extra, sum(expl_cands$paperId %in% extra_ids), sum(expl_papers$paperId %in% extra_ids)), ""),
  sprintf(paste0("_Selection: %s%s. %s%d repeated records (preprints, corrections) were merged; %d studies without an abstract ",
                 "could not be coded._"), shares_txt,
          if (nrow(expl_cands) < n_selected) sprintf("; the %d-study selection was cut to %d by the time budget or skipped answers", n_selected, nrow(expl_cands)) else "",
          if (n_selected - n_extra < n_mention) paste("Within each type the most important come first: found by a name and also by OpenAlex's tags, close to the definition, cited often per year.",
                                                      "The shares are fixed, so the mix of designs below says nothing about the field. ") else "",
          sel$n_merged, n_no_abstract), "",
  sprintf("_Coded by: %s. %d codings failed the consistency checks and were redone or corrected._", models_coding,
          sum(map_lgl(coded[expl_cands$paperId], ~ length(.x$problems) > 0))), "",
  "## 15. Explanations", "",
  paste0(sprintf("_Predictors sorted by %s: families in capitals, specific explanations below them. See predictor_clusters.json (editable)._", cl$method %||% "a language model"),
         if (!is.null(q)) sprintf(" _%d of %d predictors fit no explanation and are left out of the verdicts. A second sorting of a sample, from the definitions alone, agreed for %.0f%%%s._",
                                  q$ungrouped, q$predictors, 100 * q$first_agreement,
                                  if (q$redefined > 0) sprintf("; %d unclear explanations were then redefined or dissolved, after which it agreed for %.0f%%", q$redefined, 100 * q$agreement) else "") else "",
         if (!is.null(q$direction_checked) && q$direction_checked > 0) sprintf(" _The wording of %d predictors was checked against their explanation in a request of its own: %d are worded the other way round (the lack or the opposite of it) and are counted reversed._",
                                  q$direction_checked, q$reversed) else ""), "",
  "_Verdicts per explanation, from one result per study: **confident** = at least 70% of studies find the same direction and at most 10% the opposite; **mostly null** = at least half find no effect; **mixed** = anything else; fewer than 3 studies = too few. Rules, not the model, set the verdicts; read the findings before relying on them._", "",
  sprintf("_↑ = more of the explanation goes with more %s; ↓ = with less._", concept), "",
  clusters_md(clusters, family_n, "Explanation", "_No explanatory studies found._"), "",
  "### Codebook", "", codebook_md(clusters, cl_desc), "",
  if (length(ungrouped)) c("### Predictors that fit no explanation", "", paste0(paste(ungrouped, collapse = "; "), "."), ""),
  "## 16. Confident, mixed and mostly null explanations", "",
  "### Confident", highlight_md(clusters, "^confident"), "",
  "### Mixed", highlight_md(clusters, "^mixed"), "",
  "### Mostly null", highlight_md(clusters, "^mostly null"), "",
  "## 17. Discussion",
  "_Written by a language model from the coded findings. Check claims against the studies before using them._", "",
  syn_e$discussion_markdown, "",
  "## 18. Causal explanations (randomized and quasi-experimental)", "", evidence_tables(TRUE),
  "## 19. Correlational explanations", "", evidence_tables(FALSE),
  "## 20. Future directions suggested by the authors",
  sprintf(paste0("_%s tier. Directions extracted by a language model from %d full texts, full-text passages of %d papers ",
                 "and %d abstracts; %d explanatory studies had none. Limitations the authors acknowledge are in ",
                 "future_directions.json._"), tools::toTitleCase(TIER),
          sum(startsWith(fd_sources, "full text")), sum(fd_sources == "full-text passages"),
          sum(fd_sources == "abstract"), sum(fd_sources == "none")), "",
  themes_md(themes),
  "## 21. References for step 3", "", e_refs, "")

expl_result <- list(
  tier = TIER, n_coded = nrow(expl_cands), n_explanatory = nrow(expl_papers),
  n_findings = nrow(findings), n_full_texts = sum(startsWith(fd_sources, "full text")),
  n_found_without_name = n_extra_found, n_coded_without_name = n_extra, n_explanatory_without_name = sum(expl_papers$paperId %in% extra_ids),
  clusters = select(clusters, family, cluster, description, studies, verdict, verdict_causal),
  files = list(findings = "explanation_findings.csv", clusters = "explanation_clusters.csv",
               coded = "explanations_coded.json",
               coded_fulltext = if (n_ft_coded) "explanations_coded_fulltext.json",     # slow tier: used instead, where a study has one
               future_directions = "future_directions.json") %>% compact())
