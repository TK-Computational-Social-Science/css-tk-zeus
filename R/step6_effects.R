# step6_effects.R -- STEP 6: what does the predictor affect? (sourced by step4_predictor_topic.R)
#
# Sourced by step4_predictor_topic.R (uses its variables: pool, gen, predictor, OUT, TIER, outcome).
# Covers the studies on the predictor or its opposite that step 4 found; the papers found only through
# the mechanism stay in step 4. Works like step 3, with the same code (R/coding.R):
#   1. The language model codes each study: every effect of the predictor (or its opposite) it tests,
#      on which outcome, with evidence type and result.
#   2. Sorts the outcomes with a codebook (R/codebook.R).
#   3. Judges the evidence per outcome by rule. Results count as the effect of MORE of the predictor:
#      a result for its opposite is turned round, and so is one for a reversed outcome (distrust under
#      trust); when both hold, it stands as reported.
#   4. Reads the future research the authors suggest, and writes a discussion.
# Output (in output/predictor/):
#   effects_coded.json, effects_coded_fulltext.json   the codings (cached per paper); step 7 reuses them
#   outcome_clusters.json    the outcomes and which measured outcome goes where (editable)
#   outcome_clusters.csv     one row per outcome with the evidence counts and verdict
#   effect_findings.csv      one row per study x effect
#   future_directions.json, effects_synthesis.json, directions_themes.json

EFFECTS_VERSION <- 5       # bump when the coding schema or instructions change
STEP2_FIELDS <- list(items = "effects", label = "outcome", texts = c("outcome_as_studied", "predictor_as_studied", "finding"), extra = "tested",
  roles = "tests_effects", no_role = "not_about_predictor", word = "effect", bears = "tests effects of the predictor")

# ---- P1. Studies on the predictor or its opposite: their title or abstract must mention either
message("\n[P1/6] Selecting studies of the predictor and its opposite")
eff_path <- file.path(OUT, "effects_coded.json")
old_ids <- if (file.exists(eff_path)) names(read_json(eff_path, simplifyVector = FALSE)$coded) else character()
# Exact phrases can miss a predictor the literature has no fixed name for (2026-12-18: 0 studies in a middle run). So the
# studies the search on the predictor's definition found are added, the closest first, up to BY_MEANING; the model's
# role 'not_about_predictor' screens them.
# Since 0.4.0 the studies OpenAlex's tags and meaning search found for the predictor in individual persons join this
# group, closeness is by meaning (embeddings) when available, and the group may be larger in the slower tiers.
BY_MEANING <- c(fast = 72, middle = 150, slow = 300)[[TIER]]
named <- pool$group != "mechanism" & (pool$has_predictor_term | pool$has_opposite_term | (pool$n_markers >= 2 & pool$strong_domain))
meant <- pool$group != "mechanism" & !named & (grepl("definition", pool$found_by, fixed = TRUE) | coalesce(pool$tag_narrow, FALSE))
pool_txt <- paste(pool$title, coalesce(pool$abstract, ""))
close_to <- rep(NA_real_, nrow(pool))
close_to[named | meant] <- sim_to(paste(predictor_definition, focus$individual_definition %||% ""), pool_txt[named | meant])
meant[meant][rank(-close_to[meant], ties.method = "first") > BY_MEANING] <- FALSE
n_meant <- sum(meant)
eff_score <- setNames(importance(both = named & coalesce(pool$by_tags, FALSE), closeness = close_to, citations = pool$citations, year = pool$year), pool$paperId)
sel <- pool[named | meant, ] %>%
  select_studies(TIER, old_ids, rank = setNames(pool$relevance, pool$paperId), score = eff_score)
eff_cands <- sel$studies
eff_cands$found_by[eff_cands$paperId %in% pool$paperId[meant]] <- "meaning"     # found without a phrase: marked ‡ in the tables
n_meant <- sum(eff_cands$paperId %in% pool$paperId[meant])                       # of those selected (after the abstract filter and merging)
message(sprintf("  %d studies mention either or were found by the predictor's definition (%d of the candidates) and have an abstract (%d repeated records merged; %d without an abstract left out)",
                sel$n_mention, n_meant, sel$n_merged, sel$n_no_abstract))
message(sprintf("  coding %d of them: %s", nrow(eff_cands), sel$shares_txt))

# ---- P2. Coding
message("\n[P2/6] Coding the studies with the language model (", LLM_MODEL, ", ", LLM_PARALLEL, " requests at a time)")
if (nrow(eff_cands)) llm_health_check()
eff_schema <- obj_schema(list(papers = list(type = "array", items = obj_schema(list(
  paperId = list(type = "string"),
  role = enum("tests_effects", "outcome_only", "descriptive_or_measurement", "not_empirical", "not_about_predictor"),
  effects = list(type = "array", items = obj_schema(list(
    predictor_as_studied = str_f("What the study varied or measured as the predictor or its opposite, as it defines it; at most 15 words"),
    # 'variant' since version 2: with only two values the model filed every neighbouring treatment under 'opposite'
    # (2026-12-18: 127 of 131 findings), and those were then turned round.
    tested = list(type = "string", enum = list("predictor", "opposite", "variant"),
                  description = paste("predictor: what the definition describes. opposite: its reverse or absence, so that MORE of predictor_as_studied",
                                      "means LESS of the predictor. variant: something of the same kind that the definition does not describe")),
    outcome_as_studied = str_f("What was affected, as the study measures it; at most 15 words"),
    finding = str_f("The effect of predictor_as_studied on outcome_as_studied, at most 25 words; only what the text supports"),
    outcome = str_f("A short general label for what was affected, 1-5 words, lowercase, naming the variable (e.g. 'support for X', 'frequency of Y')"),
    evidence = EVIDENCE_FIELD,
    result = list(type = "string", enum = RESULTS,
                  description = "What MORE of predictor_as_studied does to the outcome as labelled: increases = more of it")))),
  design = DESIGN_FIELD,
  context = CONTEXT_FIELD,
  future_directions = DIRECTIONS_FIELD)))))
eff_spec <- list(
  version = EFFECTS_VERSION,
  instructions = paste0(
    "The predictor: ", predictor, ".\nDefinition: ", predictor_definition, "\n",
    focus_lines(focus, "predictor"),
    if (!is.null(focus)) "A study of one of the neighbours listed is a study of a variant: tested = 'variant'.\n",
    "Phrases that were searched to find studies of its opposite (they also find other things, so they say nothing about a single study): ",
    paste(gen$opposite_terms, collapse = ", "), ".\n\n",
    "For each study, set role: 'tests_effects' if it reports an effect or association of the predictor, a close variant of it, ",
    "or its opposite or absence, on anything else. A close variant is the same kind of thing in a broader or neighbouring form; ",
    "a study of something else, however similar its topic, is 'not_about_predictor'; 'outcome_only' if the predictor is only explained by other things; ",
    "'not_about_predictor' if neither the predictor nor its opposite, in the sense of the definition, is studied; ",
    "otherwise one of the remaining labels.\n",
    "For 'tests_effects' studies, list in effects EVERY outcome the study reports for the predictor or its opposite, one entry each. ",
    "Never list effects of other predictors, or what affects the predictor. For other roles, effects is empty.\n",
    "Write predictor_as_studied, outcome_as_studied and finding first, then choose the labels so that they agree with what you wrote. ",
    "Be brief: short phrases, no repetition of the abstract. ",
    "evidence is 'causal' only when the design identifies a causal effect (random assignment, or a natural or ",
    "quasi-experiment such as a discontinuity, difference-in-differences or instrument); panel or other ",
    "observational data are 'correlational'. result is what more of predictor_as_studied does to the outcome, as the study ",
    "reports it: do not turn it round when tested is 'opposite'. Set tested to 'opposite' only when the study varies or measures the ",
    "reverse or the absence of the predictor itself; when it studies a close variant, set 'variant', never 'opposite'. Decide this from what the study did, not from the phrase that found it: another form, framing or example of the same kind of thing is a variant, however different it looks. 'null' only if the text reports no effect or association."),
  label_rule = paste("\noutcome must name what was affected, so that it makes sense on its own ('support for a policy',",
                     "not 'scores', 'attitudes', 'effect' or 'outcome'). When the text says an effect was tested but",
                     "not what was found, result is 'not reported', not 'null'."),
  schema = eff_schema, fields = STEP2_FIELDS, batch = 5,
  path = eff_path, path_ft = file.path(OUT, "effects_coded_fulltext.json"), parts_dir = file.path(OUT, "coding_parts"),
  note = paste("The language model's coding of each study on the predictor or its opposite (each effect tested), with the model that made it.",
               "Reused per paper until 'based_on' changes. 'problems': checks the first answer failed (asked again once)."),
  note_ft = "Like effects_coded.json, but coded from the full text (slow tier). Used instead of the abstract's coding.")
res <- code_abstracts(eff_spec, eff_cands, TIER)
coded <- res$coded; eff_cands <- res$studies; eff_selected <- res$n_selected; n_sel_coded <- nrow(eff_cands)
# A dream's reading list (R/dream.R): papers of the pool not selected above, closest to how the coded studies (and step 3's
# studies of the predictor) word it, coded with the same instructions; the coder's own role decides whether they count.
topup <- NULL
extra <- if (dream_acts()) dream_safely(dream_reading_list(ROOT, pool[pool$group != "mechanism" & !pool$paperId %in% eff_cands$paperId, ],
  coded[intersect(names(coded), eff_cands$paperId)], dream_phrases(ROOT), TIER, sim_to), "reading list")
# Not a record that the selection merged into a study already coded (it would be the closest of all and count twice).
if (!is.null(extra) && nrow(extra)) {
  cols <- c("paperId", "title", "abstract", "citations", "doi", "venue")
  both <- bind_rows(mutate(eff_cands[cols], across(everything(), as.character)), mutate(extra[cols], across(everything(), as.character)))
  extra <- extra[extra$paperId %in% dedupe_studies(both, keep_ids = eff_cands$paperId)$paperId, ]
}
if (!is.null(extra) && nrow(extra)) {
  message(sprintf("\n  Dream: coding %d more studies closest to how the coded studies word the predictor", nrow(extra)))
  extra <- extra %>% mutate(type = study_type(title, abstract), found_by = "dream")
  res2 <- code_abstracts(eff_spec, extra, TIER)
  coded <- res2$coded
  roles <- map_chr(res2$studies$paperId, ~ coded[[.x]]$role %||% "")
  topup <- list(added = nrow(res2$studies), testing = sum(roles == "tests_effects"), not_about = sum(roles == "not_about_predictor"),
                other = sum(!roles %in% c("tests_effects", "not_about_predictor")))
  eff_cands <- bind_rows(eff_cands, res2$studies)
  message(sprintf("  of them %d test effects of the predictor", topup$testing))
}
if (TIER != "fast") message("\n[P2b/6] Full texts")
res <- code_fulltexts(eff_spec, eff_cands, coded, TIER)
coded <- res$coded; eff_ft <- res$ft; eff_n_ft <- res$n_ft

eff_papers <- relevant_studies(eff_spec, eff_cands, coded)
effects <- map_dfr(unname(coded[eff_papers$paperId]), function(p) map_dfr(p$effects, ~ tibble(
  paperId = p$paperId, outcome = tolower(trimws(.x$outcome)), outcome_as_studied = .x$outcome_as_studied,
  predictor_as_studied = .x$predictor_as_studied, tested = .x$tested,
  finding = .x$finding, evidence = .x$evidence, result = .x$result)))
if (!nrow(effects)) effects <- tibble(paperId = character(), outcome = character(), outcome_as_studied = character(), predictor_as_studied = character(),
                                      tested = character(), finding = character(), evidence = character(), result = character())
message(sprintf("  %d studies test effects of the predictor or its opposite; %d findings on %d distinct outcomes",
                nrow(eff_papers), nrow(effects), n_distinct(effects$outcome)))

# ---- P3. The outcomes, sorted with a codebook
message("\n[P3/6] Sorting the outcomes")
labels <- effects %>% group_by(label = outcome) %>% summarise(as_studied = first(outcome_as_studied), studies = list(unique(paperId)), .groups = "drop") %>%
  mutate(text = paste0(label, ": ", substr(coalesce(as_studied, ""), 1, 120)))
out_cl <- sort_labels(labels, table(effects$outcome), file.path(OUT, "outcome_clusters.json"), file.path(OUT, "cluster_parts"),
  basis = list(version = EFFECTS_VERSION, codebook_version = CODEBOOK_VERSION, predictor = predictor, definition = predictor_definition, labels = labels$text),
  predictor, predictor_definition, predictor,
  note = paste("The codebook (clusters) and each measured outcome's place in it (assignments), by a language model. You may edit 'generated'",
               "(names, descriptions, each outcome's cluster and polarity); it is reused until 'based_on' changes."), frame = OUTCOMES)
out_asg <- sorted_assignments(out_cl); out_desc <- sorted_clusters(out_cl)
effects <- effects %>% left_join(out_asg, by = c(outcome = "label")) %>%
  mutate(cluster = coalesce(cluster, NO_FIT),
         # Read as the effect of MORE of the predictor on MORE of the cluster.
         cluster_result = flip_result(result, xor(tested %in% "opposite", polarity %in% "reversed")),
         result_shown = case_when(
           result == cluster_result ~ result,
           tested %in% "opposite" ~ sprintf("%s (opposite of the predictor tested, so counted as: %s)", result, cluster_result),
           TRUE ~ sprintf("%s (opposite of the outcome, so counted as: %s)", result, cluster_result)),
         result_shown = ifelse(tested %in% "variant", paste(result_shown, "[variant of the predictor]"), result_shown),
         causal = startsWith(evidence, "causal"))

# ---- P4. Evidence per outcome (the rules are in R/coding.R)
message("\n[P4/6] Judging the evidence per outcome")
ev <- judge_evidence(effects, out_desc)
out_clusters <- ev$clusters
save_csv(out_clusters, file.path(OUT, "outcome_clusters.csv"))
eff_papers <- eff_papers %>% arrange(desc(citations)) %>% mutate(key = paste0("P", row_number()))      # keys: P1, P2, ... by citations
effects <- effects %>% left_join(eff_papers[intersect(c("paperId", "key", "title", "year", "authors", "venue", "citations", "doi", "found_by"), names(eff_papers))], by = "paperId")
save_csv(effects, file.path(OUT, "effect_findings.csv"))

# ---- P5. Future directions suggested by the authors
message("\n[P5/6] Future directions (", TIER, " tier)")
eff_papers <- left_join(eff_papers, eff_ft, by = "paperId")
res <- read_directions(eff_papers, coded, TIER, file.path(OUT, "future_directions.json"), list(version = EFFECTS_VERSION, predictor = predictor), predictor)
eff_dirs <- res$directions; eff_src <- res$sources
themes <- write_themes(eff_dirs, file.path(OUT, "directions_themes.json"), EFFECTS_VERSION, predictor)

# A dream over the effects (R/dream.R): what might separate opposite findings, and which effects are the same variable as an
# explanation in steps 1-3 (asked twice, blind; step 7 builds indirect paths from these).
if (dream_on()) { message("\n  Dream: opposite findings, and effects that are explanations of the outcome")
  dream_safely(dream_step6(ROOT, effects, coded, predictor, dirname(STEP1), OUT, TIER, topup), "effects") }
mod_lines <- dream_moderator_lines(ROOT, "step6")
# ---- P6. The language model's discussion. A failed one leaves a note in the report; a rerun retries it.
message("\n[P6/6] Writing the discussion")
out_lines <- cluster_lines(out_clusters, "OUTCOME")
ex_lines <- example_lines(mutate(effects, what = paste(predictor_as_studied, "->", outcome_as_studied)))
syn <- if (!nrow(effects)) list(discussion_markdown = "_No study with a coded effect was found, so there is nothing to discuss._") else tryCatch(generate_cached(
  file.path(OUT, "effects_synthesis.json"),
  based_on = c(list(version = EFFECTS_VERSION, outcomes = out_lines, examples = ex_lines), if (length(mod_lines)) list(moderators = mod_lines)),
  system = "You are a senior social scientist writing the literature section of a research proposal. Be precise, critical and concise.",
  effort = "high",
  prompt = paste0(
    "What does ", predictor, " affect? Definition: ", predictor_definition, "\n\n",
    "Outcomes, by family, with the coded evidence. Counts read as the effect of MORE of the predictor: results for its opposite were turned ",
    "round. 'ungrouped' outcomes have nothing in common: do not treat them as one outcome. Verdicts are computed by rule: confident = at least 70% ",
    "of studies find the same direction and at most 10% the opposite; mostly null = at least half find no effect.\n",
    out_lines, "\n\nExample findings (keys in brackets):\n", ex_lines, "\n\n",
    if (length(mod_lines)) paste0(paste(mod_lines, collapse = "\n"), "\nUse these in section 4 where they apply.\n\n"),
    "Write a discussion in Markdown, citing studies only by their keys, e.g. [P12]. Use only what is listed; ",
    "do not add studies from memory. Studies that explain ", outcome, " are reviewed elsewhere and left out here: do not call that outcome a gap. ",
    "Sections (### headings):\n",
    "1. Overview: which outcomes have been studied, and how much.\n",
    "2. Causal evidence: which effects have experimental or quasi-experimental support, and for which the evidence is only correlational.\n",
    "3. Confident findings.\n4. Mixed and null findings: what the disagreement seems to depend on, where the findings suggest it.\n",
    "5. The predictor and its opposite: whether the evidence comes from the predictor itself or from its opposite, and whether the two mirror each other.\n",
    "6. Gaps: outcomes that are rarely tested, tested only correlationally, or only in few contexts."),
  schema = obj_schema(list(discussion_markdown = list(type = "string")))),
  error = function(e) list(discussion_markdown = paste0(
    "_The discussion could not be written (", conditionMessage(e), "). Run step 6 again to retry; everything else is reused._")))

# ---- Report sections and result, used by step4_predictor_topic.R
q <- out_cl$quality
out_none <- out_asg$label[out_asg$cluster == NO_FIT]
eff_tables <- function(causal_only) findings_md(effects, out_clusters, causal_only,
  c("Predictor as studied" = "predictor_as_studied", "Outcome as studied" = "outcome_as_studied"), "effect_findings.csv")
report_effects <- c(
  "# Step 6 EFFECTS — What does the predictor affect?", "",
  sprintf("_Tier: **%s** (%s). Run with --tier fast, middle or slow; see run_workflow.R._", TIER,
          c(fast = "abstracts only", middle = "abstracts + full texts and passages available in the databases for the future directions",
            slow = "abstracts + studies coded again from database full texts and open-access PDFs")[[TIER]]), "",
  sprintf(paste0("_%d of the %d studies that mention the predictor or its opposite, or that were found without a phrase by a search on its definition or by OpenAlex's tags and meaning search (%d of them, the closest to the definition, marked ‡; the model says which are about the predictor), were coded by a language model from their abstracts%s; ",
                 "%d test effects of either, with %d findings (%d on the opposite, %d on a variant of the predictor, marked in the tables) on %d distinct outcomes, sorted into %d. ",
                 "Studies naming %s are left to steps 3 and 7._"),
          n_sel_coded, sel$n_mention, n_meant, if (eff_n_ft) sprintf(" (%d of them from the full text)", eff_n_ft) else "",
          nrow(eff_papers), nrow(effects), sum(effects$tested == "opposite"), sum(effects$tested == "variant"), n_distinct(effects$outcome), sum(out_clusters$cluster != NO_FIT), outcome), "",
  sprintf("_Selection: %s%s. %s%d repeated records were merged; %d studies without an abstract could not be coded._", sel$shares_txt,
          if (n_sel_coded < eff_selected) sprintf("; the %d-study selection was cut to %d by the time budget or skipped answers", eff_selected, n_sel_coded) else "",
          if (eff_selected < sel$n_mention) "Within each type the most important come first: found by a phrase and also by OpenAlex's tags, close to the definition, cited often per year. The shares are fixed, so the mix of designs below says nothing about the field. " else "",
          sel$n_merged, sel$n_no_abstract), "",
  if (!is.null(topup)) c(sprintf("_Reading list (a dream, `memory/dreams/step6.json`): %d more studies of the pool, the closest to how the coded studies word the predictor, were coded with the same instructions; %d of them test effects. They are marked `dream` under found_by in the files._",
                                 topup$added, topup$testing), ""),
  if (nrow(eff_cands)) c(sprintf("_Coded by: %s. %d codings failed the consistency checks and were redone or corrected._", models_txt(coded[eff_cands$paperId]),
                                 sum(map_lgl(coded[eff_cands$paperId], ~ length(.x$problems) > 0))), ""),
  "## 16. Outcomes", "",
  paste0(sprintf("_Outcomes sorted by %s: families in capitals, specific outcomes below them. See outcome_clusters.json (editable)._", out_cl$method %||% "a language model"),
         if (!is.null(q)) sprintf(" _%d of %d measured outcomes fit none and are left out of the verdicts. A second sorting of a sample, from the definitions alone, agreed for %.0f%%%s._",
                                  q$ungrouped, q$predictors, 100 * q$first_agreement,
                                  if (q$redefined > 0) sprintf("; %d unclear outcomes were then redefined or dissolved, after which it agreed for %.0f%%", q$redefined, 100 * q$agreement) else "") else "",
         if (!is.null(q$direction_checked) && q$direction_checked > 0) sprintf(" _The wording of %d measured outcomes was checked against their outcome in a request of its own: %d are worded the other way round and are counted reversed._",
                                  q$direction_checked, q$reversed) else ""), "",
  "_Verdicts per outcome, from one result per study: **confident** = at least 70% of studies find the same direction and at most 10% the opposite; **mostly null** = at least half find no effect; **mixed** = anything else; fewer than 3 studies = too few. Rules, not the model, set the verdicts; read the findings before relying on them._", "",
  sprintf("_↑ = more of the predictor (%s) goes with more of the outcome; ↓ = with less. Studies of its opposite are turned round: if the opposite of the predictor lowers an outcome, that counts as ↑ for that outcome._", predictor), "",
  clusters_md(out_clusters, ev$family_n, "Outcome", "_No studies of effects found._"), "",
  "### Codebook", "", codebook_md(out_clusters, out_desc), "",
  if (length(out_none)) c("### Outcomes that fit none", "", paste0(paste(out_none, collapse = "; "), "."), ""),
  "## 17. Confident, mixed and mostly null effects", "",
  "### Confident", highlight_md(out_clusters, "^confident"), "",
  "### Mixed", highlight_md(out_clusters, "^mixed"), "",
  "### Mostly null", highlight_md(out_clusters, "^mostly null"), "",
  "## 18. Discussion",
  "_Written by a language model from the coded findings. Check claims against the studies before using them._", "",
  syn$discussion_markdown, "",
  "## 19. Causal evidence (randomized and quasi-experimental)", "", eff_tables(TRUE), "",
  "## 20. Correlational evidence", "", eff_tables(FALSE), "",
  "## 21. Future directions suggested by the authors",
  sprintf(paste0("_%s tier. Directions extracted by a language model from %d full texts, full-text passages of %d papers ",
                 "and %d abstracts; %d studies had none. Limitations the authors acknowledge are in future_directions.json._"), tools::toTitleCase(TIER),
          sum(startsWith(eff_src, "full text")), sum(eff_src == "full-text passages"), sum(eff_src == "abstract"), sum(eff_src == "none")), "",
  themes_md(themes), "",
  "## 22. References for step 6", "", refs_md(filter(eff_papers, key %in% c(effects$key, eff_dirs$key))), "")

eff_result <- list(
  tier = TIER, n_coded = nrow(eff_cands), n_testing = nrow(eff_papers), n_findings = nrow(effects), n_opposite = sum(effects$tested == "opposite"), n_variant = sum(effects$tested == "variant"),
  n_full_texts = sum(startsWith(eff_src, "full text")), n_coded_fulltext = eff_n_ft,
  clusters = select(out_clusters, family, cluster, description, studies, verdict, verdict_causal),
  files = list(findings = "effect_findings.csv", clusters = "outcome_clusters.csv", coded = "effects_coded.json",
               coded_fulltext = if (eff_n_ft) "effects_coded_fulltext.json",
               future_directions = if (file.exists(file.path(OUT, "future_directions.json"))) "future_directions.json") %>% compact())
