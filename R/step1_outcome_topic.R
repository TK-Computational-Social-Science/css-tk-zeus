# step1_outcome_topic.R -- STEPS 1-3: literature review on the concept (the outcome).
#   1 OUTCOME TOPIC     this file: searches, the lists of key works, and a map of the field from a reading of
#                       theoretical, qualitative and quantitative papers (R/topic.R)
#   2 OUTCOME CONCEPT   R/step2_outcome_concept.R (sourced here): the concept at the level of the individual person
#   3 EXPLANATIONS      R/step3_explanations.R (sourced here): what explains the concept, coded by the language model
#
# Input:   inputs/outcome.json   (concept, definition, desired direction ("increase"/"decrease"), survey item
#                                 with scored options); LIT_INPUT = another file
# Output:  output/outcome/
#            generated.json  what the language model generated from the input (synonyms); editable
#            topic_coded.json, topic_map.json, topic_papers.csv   step 1's reading and map
#            concept_focus.json   step 2's scope; editable
#            result.json     inputs + generated content, read by steps 4-7
#            report.md, all_papers.csv, key_papers.bib
# Sources: Semantic Scholar (searches, abstracts, recommendations) and OpenAlex
#          (reference lists for the foundational works; an extra search that mainly
#          adds books, chapters and non-English work). OpenAlex is optional.
# Run from the project folder:  Rscript R/step1_outcome_topic.R   (or via run_workflow.R)

source("R/semantic_scholar_lit_review.R")
source("R/openalex.R")
source("R/tags.R")
source("R/llm.R")
source("R/studies.R")
source("R/clustering.R")
source("R/cache.R")
source("R/coding.R")
source("R/topic.R")
source("R/memory.R")
source("R/dream.R")

t_step <- c(start = Sys.time())      # when each step of this script ended, for run_status.json
IN  <- Sys.getenv("LIT_INPUT", if (!file.exists("inputs/outcome.json") && file.exists("inputs/step1_concept.json")) "inputs/step1_concept.json" else "inputs/outcome.json")   # LIT_INPUT: e.g. a test input; the older file name still works
OUT <- file.path(Sys.getenv("LIT_OUTPUT", "output"), "outcome")   # LIT_OUTPUT: e.g. a test folder
dir.create(OUT, recursive = TRUE, showWarnings = FALSE)
max_core <- 1000     # papers pulled from the main search (most-cited first)
TIER <- Sys.getenv("LIT_TIER", "fast")   # fast / middle / slow: see run_workflow.R

inp <- read_json(IN, simplifyVector = TRUE)
clean <- function(x) gsub("\\s+", " ", trimws(x))
concept    <- clean(inp$concept)
definition <- clean(inp$definition)
question   <- clean(inp$survey_item$question)
options    <- as_tibble(inp$survey_item$response_options)          # label, score
# A different concept than last time: move the previous concept's results aside instead of
# overwriting them (output/archive/<concept>_<time>/outcome).
prev <- if (file.exists(file.path(OUT, "result.json")))
  clean(read_json(file.path(OUT, "result.json"), simplifyVector = TRUE)$inputs$concept)
if (length(prev) && !identical(tolower(prev), tolower(concept))) {
  arch <- archive_results(OUT, prev)
  message("The concept changed: the results for '", prev, "' are now in ", arch)
}
# Whether we want to drive the concept up or down. Not used in this workflow's
# searches; validated and passed on in result.json for other workflows.
desired_direction <- tolower(inp$desired_direction %||% "")
if (!desired_direction %in% c("increase", "decrease"))
  stop(IN, ': "desired_direction" must be "increase" or "decrease"', call. = FALSE)
survey_item <- sprintf("%s (%s)", question,
                       paste(sprintf("%s = %s", options$label, options$score), collapse = "; "))

# ---- Generated: other names the literature uses for the concept
message("\n[0/6] Generating search names")
gen_path  <- file.path(OUT, "generated.json")
gen_basis <- inp[setdiff(names(inp), "desired_direction")]    # direction doesn't change the synonyms
gen_kept  <- file.exists(gen_path) && same_json(read_json(gen_path, simplifyVector = TRUE)$based_on, gen_basis)
gen <- generate_cached(
  gen_path,
  based_on = gen_basis,
  system = "You are an expert research librarian in the social and behavioral sciences.",
  prompt = paste0(
    "A researcher is reviewing the literature on a concept. Give the other names that ",
    "published research uses for this same concept, written exactly as they appear in titles ",
    "and abstracts, so they can be searched as exact phrases.\n\n",
    "Concept: ", concept, "\nDefinition: ", definition, "\nSurvey item used to measure it: ", survey_item,
    "\n\nRules: 3 to 8 names; only names for the same construct (true synonyms and the usual ",
    "shorter or longer forms), not broader, narrower or causally related concepts; 2 to 4 words ",
    "each; lowercase; do not repeat the concept's own name."),
  schema = obj_schema(list(
    synonyms = str_array("Other names for the same concept, as exact search phrases"))))

# The model sometimes leaves out the field's usual, shorter name, and the search then misses most of
# the literature (2026-12-17: "affective polarization" for "affective political polarization", 890
# of 937 papers missed). So shorter forms of the names that many papers use are put to the model
# once more. Only for newly generated names: existing ones, also edited by hand, are kept.
# The same when an earlier run could not reach the search service for this check (names_unchecked).
# ---- OpenAlex tags (R/tags.R): made-up titles on the concept, seen broadly and as a property of individual
#      persons, are tagged with OpenAlex's keywords and topics. The keywords and their alternative names are
#      candidate names for the check below; the tags and the titles find more papers further down.
message("\nOpenAlex tags for the concept")
tag_subject <- paste0("Subject: ", concept, "\nDefinition: ", definition, "\nSurvey item that measures it in individual persons: ", survey_item)
tg_broad  <- tag_frame(OUT, "broad", tag_subject, TAG_FRAMES$broad)
tg_narrow <- tag_frame(OUT, "narrow", tag_subject, TAG_FRAMES$narrow)
tag_cand_names <- unique(c(tag_names(tg_narrow), tag_names(tg_broad)))

MIN_CORE <- 50        # fewer papers using the names: ask for the names the field uses
gen_unchecked <- gen_kept && isTRUE(read_json(gen_path, simplifyVector = TRUE)$names_unchecked)
save_names <- function(gen, ...) {
  saved <- read_json(gen_path, simplifyVector = TRUE)
  saved$generated$synonyms <- gen$synonyms
  saved <- modifyList(saved, list(...))
  write_json(saved, gen_path, pretty = TRUE, auto_unbox = TRUE)
}
set_flag <- function(path, name, value) {       # a note in generated.json that survives a failed or killed run
  saved <- read_json(path, simplifyVector = TRUE); saved[[name]] <- value
  write_json(saved, path, pretty = TRUE, auto_unbox = TRUE)
}
if (!gen_kept) set_flag(gen_path, "names_unchecked", TRUE)      # cleared only when the check below got through
gen0 <- gen
if (!gen_kept || gen_unchecked) gen <- tryCatch({
  short <- shorter_names(c(concept, gen$synonyms))
  # Names OpenAlex's keywords suggest are put to the same question (version 0.4.0).
  short <- unique(c(short, setdiff(tag_cand_names, tolower(c(concept, gen$synonyms)))))
  n <- map_int(short, ~ search_count(phrase_query(.x)))
  common <- head(order(-n), if (length(tag_cand_names)) 24 else 12); common <- common[n[common] >= 50]
  if (length(common)) {
    yes <- llm_json(
      system = "You are an expert research librarian in the social and behavioral sciences.",
      prompt = paste0("Concept: ", concept, "\nDefinition: ", definition, "\n\nWhich of the terms below does published research use as a name ",
        "for this same concept? Leave out terms that are broader, narrower or about something else, however common they are.\n\n",
        paste(sprintf("- %s (%d papers)", short[common], n[common]), collapse = "\n")),
      schema = obj_schema(list(same_concept = str_array("The terms that name this same concept, exactly as listed; may be empty"))), effort = "medium")$same_concept
    add <- intersect(tolower(trimws(unlist(yes))), short[common])
    if (length(add)) {
      gen$synonyms <- c(gen$synonyms, add)
      save_names(gen, added_shorter_names = I(add))
      message("  added shorter names the field uses: ", paste(add, collapse = "; "))
    }
  }
  # Some concepts have no name of their own in the literature (2026-12-18: an attitude toward a policy, whose
  # generated names all began with "support for" and matched no paper). When the names together match few
  # papers, the model is shown the counts and asked what studies of the concept call it or its object.
  # Every name is also checked against the titles it finds: a phrase can match many papers on something else.
  librarian <- "You are an expert research librarian in the social and behavioral sciences."
  names_first <- tolower(gen$synonyms); dropped <- character(); found <- list()
  for (try in 1:4) {
    names_now <- unique(tolower(c(concept, gen$synonyms)))
    new <- setdiff(names_now, names(found))
    for (x in new) found[[x]] <- search_titles(phrase_query(x))
    new <- new[map_int(found[new], "total") > 0]
    if (length(new)) {
      ok <- llm_json(system = librarian, effort = "medium",
        prompt = paste0("A literature review searches for studies of a concept by exact phrases in titles and abstracts.\n\nConcept: ", concept,
          "\nDefinition: ", definition, "\n\nBelow are search phrases with the most-cited papers each one finds. ",
          "List in off_topic the phrases that mostly find papers on something else: another field, another sense of the words, or a much wider ",
          "subject. Judge by the titles, not by the phrase. A phrase is fine when most of its papers deal with this concept or with the thing it is about.\n\n",
          paste(map_chr(new, ~ paste0("PHRASE: ", .x, " (", found[[.x]]$total, " papers)\n", paste("  -", found[[.x]]$titles, collapse = "\n"))), collapse = "\n")),
        schema = obj_schema(list(off_topic = str_array("Phrases from the list, exactly as given; empty if all are fine"))))
      off <- setdiff(intersect(tolower(trimws(unlist(ok$off_topic))), new), tolower(concept))
      if (length(off)) {
        message("  left out, they find other topics: ", paste(off, collapse = "; "))
        dropped <- c(dropped, off); gen$synonyms <- gen$synonyms[!tolower(gen$synonyms) %in% off]
        names_now <- setdiff(names_now, off)
      }
    }
    n_now <- map_int(found[names_now], "total")
    total <- if (sum(n_now > 0) > 1) search_count(phrase_query(names_now[n_now > 0])) else sum(n_now)
    if (total >= MIN_CORE || try == 4) break
    message(sprintf("  the names match only %d papers; asking for the names the field uses", total))
    listed <- c(names_now, setdiff(names(found), names_now))
    more <- llm_json(system = librarian, effort = "medium",
      prompt = paste0("A literature review searches for studies of a concept by exact phrases in titles and abstracts.\n\nConcept: ", concept,
        "\nDefinition: ", definition, "\n\nThese phrases were tried; the usable ones together match only ", total, " papers:\n",
        paste(sprintf("- %s (%s)", listed, ifelse(listed %in% dropped, "finds papers on other topics", paste(map_int(found[listed], "total"), "papers"))), collapse = "\n"),
        "\n\nStudies of this concept seldom use such phrases. Give 6-10 shorter phrases that studies of this concept do use in titles and ",
        "abstracts: the usual names of the thing the concept is about, in their common variants and spellings (for an attitude toward ",
        "something, the names of that something). 2 words where possible, 3 at most, lowercase. Each must be specific enough that most ",
        "papers using it deal with this concept or its object, not a wider field."),
      schema = obj_schema(list(names = str_array("Exact phrases that studies of the concept use"))))$names
    more <- setdiff(unique(tolower(trimws(unlist(more)))), c("", names(found)))
    if (!length(more)) break
    gen$synonyms <- c(gen$synonyms, more)
  }
  added <- setdiff(tolower(gen$synonyms), c(names_first, dropped)); added <- added[map_int(found[added], function(f) f$total %||% 0L) > 0]
  gen$synonyms <- gen$synonyms[tolower(gen$synonyms) %in% c(added, setdiff(names_first, dropped))]
  if (length(dropped)) save_names(gen, dropped_names = I(dropped))
  if (length(added)) {
    save_names(gen, added_field_names = I(added))
    message("  added names the field uses: ", paste(added, collapse = "; "))
  }
  set_flag(gen_path, "names_unchecked", NULL)
  gen
}, error = function(e) {
  message("  the names could not be checked (", conditionMessage(e), "); the next run tries again")
  set_flag(gen_path, "names_unchecked", TRUE)
  gen0 })

# ---- Direction check: the concept and the survey item must run the same way, a higher score meaning MORE of
#      the concept (inputs/templates/README.md). Step 7 tells the model how the item is scored, and other
#      workflows read desired_direction, so an item that runs the other way turns results round (2026-12-18:
#      "support for phoneless schools" with 1 = strong support). The model is asked once; when the item is
#      reversed, the scores are turned round here and the desired direction with them. The input file is left
#      as it is; aligned_input.json holds the corrected version.
dir_chk <- generate_cached(file.path(OUT, "direction_check.json"),
  based_on = list(concept = concept, definition = definition, question = question, options = options),
  system = "You are a careful survey methodologist.", effort = "medium",
  prompt = paste0("Concept: ", concept, "\nDefinition: ", definition, "\n\nSurvey item: ", question, "\nResponse options and their scores:\n",
    paste(sprintf("- %s = %s", options$label, options$score), collapse = "\n"),
    "\n\nDoes a HIGHER score on this item mean MORE of the concept as it is named and defined, or LESS of it? Answer 'more' or 'less'; ",
    "'unclear' only if the options are not ordered along the concept at all. Give the reason in one sentence."),
  schema = obj_schema(list(higher_score_means = list(type = "string", enum = list("more", "less", "unclear")),
                           reason = list(type = "string"))))
# A failed request stops the step here (run_workflow.R starts it again): going on unchecked could turn the item
# round in a later run, after step 7 has coded with the other scoring.
dir_chk$higher_score_means <- as.character(unlist(dir_chk$higher_score_means))[1]
if (!isTRUE(dir_chk$higher_score_means %in% c("more", "less"))) dir_chk$higher_score_means <- "unclear"
dir_chk$reason <- paste(as.character(unlist(dir_chk$reason)), collapse = " ")
# Only a plain scale can be turned round: numbers, all different, evenly spaced (no "don't know = 99").
sc <- suppressWarnings(as.numeric(options$score))
plain_scale <- length(sc) >= 2 && !anyNA(sc) && !anyDuplicated(sc) && length(unique(round(diff(sort(sc)), 8))) == 1
item_reversed <- dir_chk$higher_score_means == "less" && plain_scale
aim <- sprintf("The aim is to %s %s, that is, to get %s scores.", desired_direction, concept, c(increase = "higher", decrease = "lower")[[desired_direction]])
direction_note <- switch(dir_chk$higher_score_means,
    more = "A higher score on the survey item means more of the concept (checked by a language model).",
    less = if (item_reversed) paste0("**The survey item ran against the concept** (a higher score meant less of it: ", dir_chk$reason,
      "). The scores below were turned round, so that a higher score means more of the concept. The desired direction is about the ",
      "concept as named and stays as given. The input file is unchanged; aligned_input.json holds the corrected version.") else
      "**Check the input:** a higher score on the survey item means LESS of the concept, and the scores are not a plain evenly spaced scale, so they were not turned round. Reverse the response options in the input file.",
    paste0("**Check the input:** the language model could not tell whether a higher score on the survey item means more or less of the concept (",
           dir_chk$reason %||% "no reason given", ")."))
if (item_reversed) {
  options$score <- max(sc) + min(sc) - sc
  inp$survey_item$response_options <- as.data.frame(options)
  write_json(inp, file.path(OUT, "aligned_input.json"), pretty = TRUE, auto_unbox = TRUE)
  message("  the survey item ran against the concept: scores turned round (see aligned_input.json); the desired direction, '", desired_direction, "', is about the concept as named")
} else if (!identical(dir_chk$higher_score_means, "more")) message("  ", gsub("\\*", "", direction_note))

names_all <- unique(tolower(c(concept, gen$synonyms)))
# Semantic Scholar matches phrases literally, so search British spellings too
# ("affective polarisation" is the only spelling in over a tenth of that literature).
names_search <- unique(c(names_all, gsub("iz(ation|e|ed|ing)\\b", "is\\1", names_all, perl = TRUE)))
phrase_q  <- phrase_query(names_search)

# ---- Search cache. The searches below (Semantic Scholar, OpenAlex) are saved in
#      search_cache/ as CSV files, each as soon as it is complete, and reused while the
#      concept's names and the inputs that shape the searches are unchanged; an interrupted
#      run continues with the searches still missing. When those inputs change the whole
#      folder is cleared, so results for different concepts never mix. To search again:
#      delete search_cache/, or run with REFRESH_SEARCHES=1.
SEARCH_VERSION <- 4        # bump when a search query in this step changes
cache_dir <- file.path(OUT, "search_cache")
search_basis <- list(version = SEARCH_VERSION, names = names_search, definition = definition,
                     question = question, max_core = max_core,
                     tags = list(broad = tag_keywords(tg_broad)$id, narrow = tag_keywords(tg_narrow)$id))
cached <- search_cache(cache_dir, search_basis)      # R/cache.R

# ---- 1. Core literature: papers using the concept's name(s), most cited first
message("\n[1/6] Core search: ", phrase_q)
core <- cached("core", search_bulk(phrase_q, max_results = max_core) %>% mutate(src = "core"))

# ---- 2. Measurement literature
meas_q <- paste(phrase_q, "+ (measur* | scale | survey | item* | index | questionnaire | instrument | validat*)")
message("\n[2/6] Measurement search")
meas <- cached("measurement", search_bulk(meas_q, max_results = 500) %>% mutate(src = "measurement"))

# ---- 3. Relevance searches on the definition (without the concept's name, to find
#         the same idea under other names) and on the survey question.
message("\n[3/6] Relevance search on definition and survey question")
name_words <- unlist(strsplit(names_all, "[[:space:]]+"))
rel_def  <- cached("definition", search_keywords(keywords(definition, drop = name_words), "definition"))
rel_item <- cached("item", search_keywords(keywords(question), "item"))

# No paper uses any name: the review goes on with the papers closest to the definition, and says so, so that an
# unattended run still ends with a report (and the later steps can run).
no_core <- !nrow(core)
if (no_core) {
  message("  NO PAPER USES ANY OF THE CONCEPT'S NAMES; continuing with the papers closest to the definition. ",
          "To search by name, put the names the literature uses under 'synonyms' in ", gen_path)
  core <- rel_def %>% mutate(src = "core")
  if (!nrow(core)) core <- rel_item %>% mutate(src = "core")
  if (!nrow(core)) stop("Neither the concept's names nor its definition found any paper. Check the input file and the search service.", call. = FALSE)
}
pool <- merge_found(core, meas, rel_def, rel_item)

# ---- 4. Foundational works: what the most-cited core papers themselves cite.
seeds <- core %>% arrange(desc(citations)) %>% head(100)
message("\n[4/6] Reading reference lists of the ", nrow(seeds), " most-cited core papers")
attr_file <- file.path(cache_dir, "foundational_lists.json")
foundational <- cached("foundational", {
  f <- foundational_works(seeds$paperId, seed_dois = seeds$doi)
  write_json(list(n_lists = attr(f, "n_lists"), by_source = as.list(attr(f, "n_lists_by_source"))),
             attr_file, auto_unbox = TRUE)
  f
}, complete = oa_available)
fl <- read_json(attr_file, simplifyVector = TRUE)
n_reflists <- fl$n_lists
n_by_src <- unlist(fl$by_source)
seeds <- head(seeds, 10)

# ---- 5. Recent work similar to the key papers (recommender)
message("\n[5/6] Recommendations")
recent <- cached("recommended", recommend(seeds$paperId, limit = 100) %>% mutate(found_by = "recommended"))

# ---- OpenAlex search for the concept's names: adds what Semantic Scholar lacks
#      (mostly books, chapters and non-English work). Works already in the pool,
#      by DOI or title, are dropped; the rest get their Semantic Scholar record
#      where one exists (by DOI), and stay OpenAlex records otherwise.
message("\n[5b/6] OpenAlex search for the concept's names")
# Titles compared by their letters and digits; a title with fewer than 10 of them (non-Latin script) by its whole text, so that two such titles are not taken for one paper.
norm_title <- function(x) { t <- gsub("[^a-z0-9]", "", tolower(x)); ifelse(is.na(t) | nchar(t) < 10, paste0("#", tolower(coalesce(as.character(x), ""))), t) }
oa_extra <- cached("openalex", {
  d <- oa_try({
    w <- oa_works(paste0("title_and_abstract.search:", paste0('"', names_search, '"', collapse = "|")),
                  OA_SELECT, max = 400, sort = "cited_by_count:desc")
    if (!length(w)) tibble() else oa_to_df(w) %>% filter(!(!is.na(doi) & tolower(doi) %in% tolower(na.omit(pool$doi))),
                           !norm_title(title) %in% norm_title(pool$title))
  }, tibble())
  if (nrow(d)) {
    # Prefer the Semantic Scholar record (it has an abstract more often) when there is one.
    s2all <- if (any(!is.na(d$doi))) get_papers(paste0("DOI:", na.omit(d$doi))) else tibble()
    s2all <- if (nrow(s2all)) filter(s2all, !is.na(doi)) %>% mutate(doi_l = tolower(doi))
             else tibble(doi_l = character(), paperId = character())
    # Same paper already in the pool under Semantic Scholar's record: drop it.
    d <- filter(d, is.na(doi) | !tolower(doi) %in% s2all$doi_l[s2all$paperId %in% pool$paperId])
    s2m <- filter(s2all, !paperId %in% pool$paperId)
    d <- bind_rows(
      d %>% filter(tolower(doi) %in% s2m$doi_l) %>% select(doi, oa_type, language) %>%
        mutate(doi_l = tolower(doi)) %>% select(-doi) %>% inner_join(s2m, by = "doi_l") %>% select(-doi_l),
      d %>% filter(is.na(doi) | !tolower(doi) %in% s2m$doi_l)) %>%
      distinct(paperId, .keep_all = TRUE) %>% mutate(found_by = "openalex")
  }
  d
}, complete = oa_available)
if (!nrow(oa_extra)) oa_extra <- tibble(paperId = character(), title = character(), oa_type = character(), language = character())
message(sprintf("  %d works added from OpenAlex", nrow(oa_extra)))

pool <- bind_rows(pool,
                  oa_extra,
                  foundational %>% filter(!paperId %in% pool$paperId) %>%
                    select(-cited_by_n) %>% mutate(found_by = "foundational"),
                  if (nrow(recent)) filter(recent, !paperId %in% pool$paperId)) %>%
  distinct(paperId, .keep_all = TRUE)

# ---- OpenAlex tags and meaning search: works that carry the kept keywords within the kept topics, and the
#      works closest in meaning to each made-up title. They join the pool whatever words they use; a paper
#      the name searches also found is marked (by_tags), which counts when a tier cannot code everything.
message("\n[5c/6] OpenAlex: works by tags and by meaning")
# (Saved as tags_*_v2 since 0.4.1, when works found both ways became "meaning" and got the `tagged` column.)
tags_found <- bind_rows(cached("tags_narrow_v2", tag_papers(tg_narrow), complete = oa_available) %>% mutate(tag_frame = "narrow"),
                        cached("tags_broad_v2", tag_papers(tg_broad), complete = oa_available) %>% mutate(tag_frame = "broad"))
if (!nrow(tags_found)) tags_found <- tibble(paperId = character(), title = character(), doi = character(), tag_frame = character())
same_as_pool <- function(d) d$paperId %in% pool$paperId | (!is.na(d$doi) & tolower(d$doi) %in% tolower(na.omit(pool$doi))) | norm_title(d$title) %in% norm_title(pool$title)
in_pool <- same_as_pool(tags_found)
pool_key <- function(d) ifelse(is.na(d$doi), norm_title(d$title), tolower(d$doi))
pool$by_tags    <- pool$paperId %in% tags_found$paperId | pool_key(pool) %in% pool_key(tags_found)
pool$tag_narrow <- pool$paperId %in% tags_found$paperId[tags_found$tag_frame == "narrow"] | pool_key(pool) %in% pool_key(filter(tags_found, tag_frame == "narrow"))
# Only works found by meaning join the pool. Works found by tags alone only mark the papers above (by_tags,
# for the ranking): in 0.4.0 four in five of them were not about the concept.
n_tag_only <- sum(!in_pool & tag_only(tags_found))
tags_new <- tags_found[!in_pool & !tag_only(tags_found), ] %>% distinct(paperId, .keep_all = TRUE) %>% mutate(by_tags = TRUE, tag_narrow = tag_frame == "narrow") %>%
  select(-any_of(c("tag_frame", "oa_id", "tagged")))
message(sprintf("  %d works found; %d already in the pool, %d added (found by meaning); %d found by tags alone left out",
                n_distinct(tags_found$paperId), sum(pool$by_tags), nrow(tags_new), n_tag_only))
pool <- bind_rows(pool, tags_new) %>% distinct(paperId, .keep_all = TRUE)

# ---- Scoring and tags
txt <- paste(pool$title, ifelse(is.na(pool$abstract), "", pool$abstract))
# Closeness to the definition and the survey question: by meaning if an embedding endpoint is
# configured (llm_endpoints.json), otherwise by word overlap. "Close" = the top tenth of the papers.
emb <- embed_texts(c(definition, question, substr(txt, 1, 2000)))
sim_by <- if (is.null(emb)) "word overlap" else "similarity of meaning (text embeddings)"
if (is.null(emb)) {
  pool$sim_definition <- round(text_similarity(definition, txt), 3)
  pool$sim_item       <- round(text_similarity(question, txt), 3)
} else {
  emb <- emb / sqrt(rowSums(emb^2))
  pool$sim_definition <- round(as.vector(emb[-(1:2), ] %*% emb[1, ]), 3)
  pool$sim_item       <- round(as.vector(emb[-(1:2), ] %*% emb[2, ]), 3)
}
close_item <- if (is.null(emb)) 0.1 else unname(quantile(pool$sim_item, 0.9))
close_sum  <- if (is.null(emb)) 0.1 else unname(quantile(pool$sim_definition + pool$sim_item, 0.8))
pool$names_concept  <- has_name(txt, names_all)
pool$measurement    <- grepl("measur|scale|survey item|questionnaire|psychometric|validat|instrument|indicator",
                             txt, ignore.case = TRUE)
pool$review         <- grepl("\\breview\\b|meta-analy|overview|state of the", txt, ignore.case = TRUE)
pool$cited_by_n_core <- foundational$cited_by_n[match(pool$paperId, foundational$paperId)]
pool <- pool %>% arrange(desc(citations)) %>%
  relocate(title, year, citations, found_by, by_tags, tag_narrow, sim_definition, sim_item, names_concept,
           measurement, review, cited_by_n_core, authors, venue, doi)
save_csv(pool, file.path(OUT, "all_papers.csv"))

# ---- Step 1, continued: a map of the field from a reading of the papers on the concept or close to its definition,
#      a quarter each of reviews, theoretical, qualitative and other papers (R/topic.R). Reused per paper.
message("\n[T/6] Reading the field broadly (", TIER, " tier: at most ", TOPIC_MAX[[TIER]], " papers)")
# The core search returns the most-cited papers, many of them old and without an abstract (2026-12-19: 172 of 1,352
# papers could be read). So one more search looks for theoretical, qualitative and review work that names the concept.
topic_q <- paste(phrase_q, "+", TOPIC_WORDS)
topic_found <- cached("topic", search_bulk(topic_q, max_results = 2000) %>% mutate(found_by = "topic"))
topic_cands <- bind_rows(filter(pool, names_concept | sim_definition + sim_item >= close_sum | found_by %in% c("tags", "meaning")),
                         if (nrow(topic_found)) filter(topic_found, !paperId %in% pool$paperId, has_name(paste(title, coalesce(abstract, "")), names_all))) %>%
  distinct(paperId, .keep_all = TRUE)
topic <- explore_topic(topic_cands, list(name = concept, definition = definition, kind = "concept"), OUT, TIER)
# For the memory (R/leads.R): the research traditions the readings name, grouped by the model. A grouping for the overview, no dream.
if (memory_on()) { message("\n  Grouping the research traditions the readings name")
  tryCatch(mem_traditions(dirname(OUT), topic$read), error = function(e) message("  (left out: ", conditionMessage(e), ")")) }

t_step[["1"]] <- Sys.time()
# ---- Step 2: the concept at the level of the individual person (R/step2_outcome_concept.R).
#      With LIT_FOCUS=0 (only step 1 asked for) the saved scope is used if there is one.
focus_file <- file.path(OUT, "concept_focus.json")
if (Sys.getenv("LIT_FOCUS", "1") != "0" || file.exists(focus_file)) source("R/step2_outcome_concept.R", local = TRUE) else focus <- NULL
t_step[["2"]] <- Sys.time()

# ---- Step 3: what explains the concept (its sections follow those of steps 1 and 2 in the report)
# Step 3 of the workflow. run_workflow.R sets LIT_CODED=0 when only step 1 was asked for: step 3's last report
# part and result are then reused as they were saved.
stage_file <- file.path(OUT, "explanations_stage.rds")
if (Sys.getenv("LIT_CODED", "1") != "0") {
  source("R/step3_explanations.R", local = TRUE)
  saveRDS(list(report = report_expl, result = expl_result), stage_file)
} else if (file.exists(stage_file)) {
  st <- readRDS(stage_file); report_expl <- st$report; expl_result <- st$result
  message("\nStep 3 (explanations) not asked for: its report part and result are kept from the last run")
} else {
  report_expl <- c("# Step 3 EXPLANATIONS — What explains the concept?", "", "_Not run yet: `Rscript run_workflow.R 3`._"); expl_result <- NULL
}

t_step[["3"]] <- Sys.time()
# ---- 6. Report
message("\n[6/6] Writing report")
on_topic <- pool %>% filter(names_concept)
sec <- list(
  most_cited   = on_topic %>% arrange(desc(citations)) %>% head(25),
  foundational = foundational %>% head(20),
  reviews      = on_topic %>% filter(review) %>% arrange(desc(citations)) %>% head(10),
  definition   = pool %>% filter(!is.na(abstract)) %>% arrange(desc(sim_definition)) %>% head(15),
  measurement  = pool %>% filter(measurement, names_concept | sim_item > close_item) %>%
                   arrange(desc(sim_item + sim_definition / 2), desc(citations)) %>% head(20),
  openalex     = pool %>% filter(found_by == "openalex") %>% arrange(desc(citations)) %>% head(15),
  item_close   = pool %>% filter(!is.na(abstract)) %>% arrange(desc(sim_item)) %>% head(10),
  recent       = on_topic %>% filter(year >= as.integer(format(Sys.Date(), "%Y")) - 2) %>%
                   arrange(desc(citations)) %>% head(15),
  other_names  = pool %>% filter(!names_concept, !is.na(abstract),
                                 grepl("definition|item", found_by),
                                 sim_definition + sim_item >= close_sum) %>%
                   arrange(desc(sim_definition + sim_item)) %>% head(10))
first_use <- on_topic %>% filter(!is.na(year)) %>% arrange(year) %>% head(5)

report <- c(
  paste("# Steps 1 to 3 — Literature review:", concept), "",
  sprintf("_Generated %s from Semantic Scholar and OpenAlex. %d papers collected; %d use the concept's name(s). %s_",
          Sys.Date(), nrow(pool), nrow(on_topic), oa_note()), "",
  if (no_core) c("**No paper uses any of the names searched.** The papers below are the ones closest to the definition; none of them names the concept, so read every count as 'near the concept', not 'on it'.", ""),
  "**Definition:** ", definition, "",
  "**Desired direction:** ", desired_direction, "",
  "**Survey item:** ", question, "",
  "| Response | Score |", "|---|---|", sprintf("| %s | %s |", options$label, options$score), "",
  paste0("_", direction_note, " ", aim, "_"), "",
  "**Names searched** _(concept + synonyms generated by a language model, see generated.json)_: ",
  paste(names_all, collapse = "; "), "",
  if (!is.null(tg_broad) || !is.null(tg_narrow)) c(
    "**OpenAlex tags** _(tags.json: a language model wrote titles of papers that could exist, OpenAlex gave them its keywords and topics; papers carrying these, and papers closest in meaning to the titles, were added to the name searches)_:", "",
    tag_lines(tg_broad, "The concept broadly"), tag_lines(tg_narrow, "The concept in individual persons"),
    sprintf("- Papers found this way: %d, of which %d were not found by any name search (marked `tags` or `meaning` under found_by in all_papers.csv).",
            sum(pool$by_tags), sum(pool$found_by %in% c("tags", "meaning"))), ""),
  "# Step 1 OUTCOME TOPIC — The literature on the concept, broadly", "",
  "_Every approach and level: theoretical, qualitative and quantitative work; persons, groups, institutions and societies. Step 2 then narrows to the individual person._", "",
  topic_report(topic$read, topic$sample, topic$map, TIER, first = 1)$lines,
  mem_traditions_lines(dirname(OUT)),
  "## 5. Most-cited papers on the concept", cite_md(sec$most_cited), "",
  "## 6. Foundational works",
  sprintf("_Papers most often cited by the most-cited papers on the concept (the field's classics). Based on the %d of the top 100 papers with a reference list available (%d from OpenAlex, %d from Semantic Scholar)._",
          n_reflists, n_by_src[["openalex"]], n_by_src[["semantic_scholar"]]), "",
  cite_md(sec$foundational, if (nrow(sec$foundational))
    sprintf("cited by %d of %d", sec$foundational$cited_by_n, n_reflists)), "",
  "## 7. Reviews and overviews", cite_md(sec$reviews), "",
  "## 8. Recent work (last 3 years), most cited", cite_md(sec$recent), "",
  "## 9. Found through OpenAlex only",
  "_Works using the concept's name(s) that the Semantic Scholar searches missed, most cited first. Often books, chapters and non-English work; many have no abstract, so they are not scored in sections 12-14._", "",
  if (nrow(sec$openalex)) cite_md(sec$openalex, sprintf("[%s%s]", sec$openalex$oa_type,
    ifelse(is.na(sec$openalex$language) | sec$openalex$language == "en", "", paste0(", ", sec$openalex$language))))
  else "_None._", "",
  "## 10. Growth of the literature",
  "Papers per year using the concept's name(s) (in this sample):", "", "```", year_bars(on_topic$year), "```", "",
  "Earliest papers in the sample using the name(s):", "", cite_md(first_use), "",
  "# Step 2 OUTCOME CONCEPT — The concept at the level of the individual person", "",
  if (is.null(focus)) c("## 11. The concept as used in this review", "", "_Not run yet: `Rscript run_workflow.R 2`._", "") else focus_report(focus, "concept", 11, definition),
  "## 12. Papers closest to your definition",
  paste0("_Ranked by ", sim_by, " between your definition and the title+abstract. Read these to see how others define it._"), "",
  cite_md(sec$definition), "",
  "## 13. Measurement",
  "_Papers on measuring the concept, closest to your survey item first. Check these for existing scales and items._", "",
  cite_md(sec$measurement), "",
  "### Abstracts closest to your survey item", cite_md(sec$item_close), "",
  "## 14. Same idea, different name",
  "_Close to your definition but not using the names searched. Possible synonyms or neighbouring concepts._", "",
  cite_md(sec$other_names), "",
  "---",
  paste0("_Caveats for steps 1 and 2: closeness (sections 12-14) is ", sim_by, ", not a judgement of relevance. Semantic Scholar covers books and"),
  "non-English work poorly; section 9 adds what OpenAlex has of them. The core search returns the most-cited papers first, so it is capped at",
  sprintf("%d; very recent or rarely cited work is under-represented in section 5. The map in section 1 rests on abstracts of a sample._", max_core))
report <- c(report, "", report_expl)
writeLines(report, file.path(OUT, "report.md"))                     # written again below with the memory's gaps and leads

key_ids <- unique(unlist(map(sec, "paperId")))
save_bibtex(tibble(paperId = key_ids), file.path(OUT, "key_papers.bib"))

# ---- Result for the next steps
write_json(list(step = "1-3", created = format(Sys.time(), "%Y-%m-%d %H:%M"),
                inputs = inp, desired_direction = desired_direction,
                direction_check = list(higher_score_means = dir_chk$higher_score_means %||% NA, reason = dir_chk$reason %||% NA,
                                       item_reversed = item_reversed),
                generated = gen, names_all = I(names_all),
                minutes = as.list(round(setNames(as.numeric(diff(t_step), units = "mins"), names(t_step)[-1]), 1)),
                n_papers = nrow(pool), topic = topic$summary, focus = focus, explanations = expl_result,
                files = list(report = "report.md", papers = "all_papers.csv", bibtex = "key_papers.bib", focus = if (!is.null(focus)) "concept_focus.json") %>% compact()),
           file.path(OUT, "result.json"), pretty = TRUE, auto_unbox = TRUE)

# The run's memory (R/memory.R): records and pages from what steps 1-3 saved; a failure leaves the results as they are.
# The report ends with the gaps and research leads the memory found on the outcome's side.
mem <- memory_update(dirname(OUT))
writeLines(c(report, tryCatch(memory_leads_lines(mem), error = function(e) character()), dream_report_lines(dirname(OUT), "step3"), memory_pointer()), file.path(OUT, "report.md"))
message(sprintf("\nSteps 1-3 done. %d papers. Report: %s", nrow(pool), file.path(OUT, "report.md")))
