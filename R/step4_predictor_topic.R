# step4_predictor_topic.R -- STEPS 4-6: literature review on the predictor in the mechanism.
#   4 PREDICTOR TOPIC     this file: searches, keyword tags, and a map of the field from a reading of theoretical,
#                         qualitative and quantitative papers (R/topic.R)
#   5 PREDICTOR CONCEPT   R/step5_predictor_concept.R (sourced here): the predictor at the level of the individual person
#   6 EFFECTS             R/step6_effects.R (sourced here): what the predictor affects, coded by the language model
# Reviews which studies use the predictor, how (designs), and what effects they report -- on ANY outcome. It
# deliberately does not link the predictor to the concept of steps 1-3; that is step 7. Studies that name the
# concept are left out: steps 1-3 have already collected and coded them, and step 7 takes them from there.
#
# Input:   inputs/mechanism.json        ({"mechanism": "..."}); LIT_INPUT2 = another file
#          output/outcome/result.json   (from steps 1-3)
# Output:  output/predictor/
#            generated.json  predictor, definition and search terms the language model derived
#                            from the mechanism; editable
#            topic_coded.json, topic_map.json, topic_papers.csv   step 4's reading and map
#            concept_focus.json   step 5's scope; editable
#            result.json     inputs + generated content, read by step 7
#            search_cache/   the searches, reused while the terms are unchanged (see R/cache.R)
#            report.md, all_papers.csv, key_papers.bib
#            effects_coded.json, outcome_clusters.json, effect_findings.csv, ...   step 6
# The tiers (see run_workflow.R) differ in how many papers step 4 reads and step 6 codes; the searches are the same.
# Run from the project folder:  Rscript R/step4_predictor_topic.R   (or via run_workflow.R)

source("R/semantic_scholar_lit_review.R")
source("R/llm.R")
source("R/studies.R")
source("R/cache.R")
source("R/clustering.R")
source("R/openalex.R")
source("R/tags.R")
source("R/fulltext.R")
source("R/codebook.R")
source("R/coding.R")
source("R/topic.R")
source("R/memory.R")
source("R/dream.R")

t_step <- c(start = Sys.time())      # when each step of this script ended, for run_status.json
IN    <- Sys.getenv("LIT_INPUT2", if (!file.exists("inputs/mechanism.json") && file.exists("inputs/step3_mechanism.json")) "inputs/step3_mechanism.json" else "inputs/mechanism.json")   # LIT_INPUT2: another mechanism file; the older file name still works
ROOT  <- Sys.getenv("LIT_OUTPUT", "output")          # LIT_OUTPUT: e.g. a test folder
STEP1 <- file.path(ROOT, "outcome", "result.json")
OUT   <- file.path(ROOT, "predictor")
dir.create(OUT, recursive = TRUE, showWarnings = FALSE)
TIER  <- Sys.getenv("LIT_TIER", "fast")   # fast / middle / slow: see run_workflow.R
if (!file.exists(STEP1)) stop("Run steps 1 to 3 first: ", STEP1, " not found", call. = FALSE)

inp   <- read_json(IN, simplifyVector = TRUE)
step1 <- read_json(STEP1, simplifyVector = TRUE)
clean <- function(x) gsub("\\s+", " ", trimws(x))
mechanism <- clean(inp$mechanism)
outcome   <- step1$inputs$concept
# A different mechanism than last time: move the previous results aside instead of overwriting them.
prev <- if (file.exists(file.path(OUT, "result.json"))) read_json(file.path(OUT, "result.json"), simplifyVector = TRUE)
if (length(prev) && !identical(tolower(clean(prev$inputs$mechanism)), tolower(mechanism))) {
  arch <- archive_results(OUT, prev$generated$predictor %||% "predictor")
  message("The mechanism changed: the results for '", prev$generated$predictor, "' are now in ", arch)
}

# ---- Generated: decipher the mechanism into a predictor and search terms
message("\n[0/5] Deciphering the mechanism into a predictor and search terms")
gen_path  <- file.path(OUT, "generated.json")
gen_basis <- list(mechanism = mechanism, outcome_names = step1$names_all)
gen_kept  <- file.exists(gen_path) && same_json(read_json(gen_path, simplifyVector = TRUE)$based_on, gen_basis)
gen <- generate_cached(
  gen_path,
  based_on = gen_basis,
  system = "You are an expert research librarian and methodologist in the social and behavioral sciences.",
  prompt = paste0(
    "A researcher has a mechanistic, intuitive theory. Decipher it into the PREDICTOR it is ",
    "about, and produce the search terms for a literature review on that predictor, as the ",
    "mechanism conceptualizes it.\n\n",
    "Mechanism: ", mechanism, "\n\n",
    "The theory's outcome is '", outcome, "' (also called: ",
    paste(setdiff(step1$names_all, outcome), collapse = ", "), "). It is reviewed separately. ",
    "This review is about the predictor and its effects on ANY outcome, so do not use the ",
    "outcome's names or words in any search term.\n\n",
    "Fields:\n",
    "- predictor: the predictor in 3-7 words.\n",
    "- predictor_definition: one or two sentences saying what the predictor is, as this mechanism ",
    "conceptualizes it, with concrete examples of what counts.\n",
    "- predictor_terms: 10-16 phrases (2-4 words) that published studies use for this predictor ",
    "or close variants of it, as exact search phrases.\n",
    "- predictor_markers: 10-16 single concrete words that signal the predictor in an abstract ",
    "(e.g. specific behaviors); end a word with * to match its forms (walk* for walk, walks, walking).\n",
    "- mechanism_terms: 10-14 phrases (2-4 words) naming the theoretical pathway(s) in the ",
    "mechanism as the literature names them (established theories and constructs).\n",
    "- mechanism_context: 8-12 single words (with * allowed), at least one of which must appear in ",
    "mechanism papers, keeping the mechanism search in the relevant kind of setting but broad ",
    "enough to include evidence from neighbouring settings.\n",
    "- opposite_terms: 5-10 phrases (2-4 words) for the opposite or absence of the predictor ",
    "(studies of the reverse are evidence about the predictor too).\n",
    "- domain_words: 8-14 single words (with * allowed), at least one of which must appear in ",
    "predictor and opposite papers, to exclude other fields that use the same words.\n",
    "- free_text_fields: 2-5 Semantic Scholar fields of study where this research is published, ",
    "chosen from: Political Science, Sociology, Psychology, Economics, Business, Education, ",
    "Medicine, Philosophy, History, Law, Linguistics, Art, Computer Science, Environmental Science.\n",
    "All terms lowercase. Avoid phrases so generic they match unrelated research."),
  schema = obj_schema(list(
    predictor            = list(type = "string"),
    predictor_definition = list(type = "string"),
    predictor_terms      = str_array("Exact search phrases for the predictor"),
    predictor_markers    = str_array("Single words signalling the predictor; * allowed"),
    mechanism_terms      = str_array("Exact search phrases for the mechanism's pathway"),
    mechanism_context    = str_array("Context words for mechanism searches; * allowed"),
    opposite_terms       = str_array("Exact search phrases for the opposite of the predictor"),
    domain_words         = str_array("Domain words for predictor/opposite searches; * allowed"),
    free_text_fields     = str_array("Semantic Scholar fields of study"))))

any_of <- function(w) paste0("(", paste(w, collapse = " | "), ")")
# Newly generated terms are tried out before the searches. Exact phrases the literature hardly uses find
# nothing (2026-12-17: 0 to 261 papers, depending on the model's wording), and some find other topics
# ("elite collaboration" is also an optimization algorithm). So for the predictor and for its opposite, the model
# sees the most-cited titles behind each phrase and drops the phrases that find something else; while
# the rest match few papers it gives more usual ones, at most twice. Edited terms are kept as they are.
MIN_PAPERS <- 100
TERM_TRIES <- 5     # rounds of asking for other phrases while they match fewer
# none_ok: return no phrases when none survives (default: the phrases given, so a review always has some).
try_terms <- function(terms, subject, tries = TERM_TRIES, none_ok = FALSE) {
  query  <- function(x) paste(phrase_query(x), "+", any_of(gen$domain_words))
  librarian <- "You are an expert research librarian in the social and behavioral sciences."
  terms <- unique(tolower(trimws(terms))); first <- terms
  found <- list(); off <- character(); best <- list(terms = character(), total = -1L)
  for (try in seq_len(tries)) {
    new <- setdiff(terms, names(found))
    for (x in new) found[[x]] <- search_titles(query(x))
    n <- function(x) map_int(x, ~ found[[.x]]$total)
    new <- new[n(new) > 0]
    if (length(new)) {
      ans <- llm_json(system = librarian, effort = "medium",
        prompt = paste0("A literature review needs search phrases for this subject.\n\n", subject,
          "\n\nBelow are phrases with the most-cited papers each one finds. List in off_topic the phrases that mostly find papers on something else: ",
          "another field, another sense of the words, or another kind of actor than the subject is about. Judge by the titles, not by the phrase. ",
          "A phrase is fine when most of its papers would belong in the review, even if none is an exact match.\n\n",
          paste(map_chr(new, ~ paste0("PHRASE: ", .x, "\n", paste("  -", found[[.x]]$titles, collapse = "\n"))), collapse = "\n")),
        schema = obj_schema(list(off_topic = str_array("Phrases from the list, exactly as given; empty if all are fine"))))
      off <- union(off, intersect(tolower(trimws(unlist(ans$off_topic))), new))
    }
    terms <- setdiff(terms[n(terms) > 0], off)
    total <- if (length(terms)) search_count(query(terms)) else 0L
    if (total > best$total) best <- list(terms = terms, total = total)      # a later round may find less: keep the best
    if (total >= MIN_PAPERS || try == tries) break
    message(sprintf("  the terms match only %d papers on the subject; asking for more usual ones", total))
    more <- llm_json(system = librarian, effort = "medium",
      prompt = paste0("A literature review needs search phrases for this subject.\n\n", subject,
        "\n\nThese exact phrases were tried; the usable ones together match only ", total, " papers:\n",
        paste(sprintf("- %s (%s)", names(found), ifelse(names(found) %in% off, "finds papers on other topics", paste(n(names(found)), "papers"))), collapse = "\n"),
        "\n\nGive 10-16 other phrases that published studies actually use in titles and abstracts for this subject, for what it consists of, or for its ",
        "close variants: established names of constructs and behaviors, 2 words where possible, 3 at most, lowercase. They must still be about this ",
        "subject. Do not use the words of this outcome, which is reviewed separately: ", outcome, "."),
      schema = obj_schema(list(terms = str_array("Exact search phrases studies use for the subject"))))$terms
    more <- setdiff(unique(tolower(trimws(unlist(more)))), c("", names(found)))
    more <- more[!has_name(more, step1$names_all)]
    if (!length(more)) break
    terms <- c(terms, more)
  }
  if (length(off)) message("  left out, they find other topics: ", paste(off, collapse = "; "))
  terms <- best$terms
  if (!length(terms)) return(if (none_ok) character() else first)
  message("  terms: ", paste(terms, collapse = "; "))
  terms
}
# terms_unchecked in generated.json: the check did not get through (service down, run killed); the next run repeats it.
set_flag <- function(path, name, value) {
  saved <- read_json(path, simplifyVector = TRUE); saved[[name]] <- value
  write_json(saved, path, pretty = TRUE, auto_unbox = TRUE)
}
# ---- OpenAlex tags (R/tags.R): made-up titles on the predictor, seen broadly and as a property of individual
#      persons, are tagged with OpenAlex's keywords and topics. The keywords and their alternative names are
#      candidate phrases for the check below; the tags and the titles find more papers further down. A
#      predictor the literature has no fixed name for is found this way when exact phrases find little.
message("\nOpenAlex tags for the predictor")
tag_subject <- paste0("Subject: ", gen$predictor, "\nDefinition: ", gen$predictor_definition, "\nThe researcher's reasoning, for orientation only: ", mechanism,
                      "\nThe titles are about this subject and what it affects in general, not about this outcome, which is reviewed separately: ", outcome)
tg_broad  <- tag_frame(OUT, "broad", tag_subject, TAG_FRAMES$broad)
tg_narrow <- tag_frame(OUT, "narrow", tag_subject, TAG_FRAMES$narrow)
# Candidate phrases from the keywords: not the outcome's names, and not phrases so common (over TAG_PHRASE_MAX
# papers) that they name a field, not a subject. try_terms() then judges each by the titles it finds.
TAG_PHRASE_MAX <- 5000
tag_phrases <- function() {
  x <- unique(c(tag_names(tg_narrow), tag_names(tg_broad)))
  x <- x[!has_name(x, step1$names_all) & lengths(strsplit(x, "[[:space:]]+")) >= 2]
  n <- map_int(x, ~ tryCatch(search_count(paste(phrase_query(.x), "+", any_of(gen$domain_words))), error = function(e) 0L))
  x[n > 0 & n <= TAG_PHRASE_MAX]
}

# A dream over steps 1-3's memory (R/dream.R): which of step 3's explanations are this predictor, a variant or its opposite
# (asked twice, blind). Their studies are step 3's and stay there; their wordings may become search phrases below, and step 7
# compares those studies first.
if (dream_on()) { message("\n  Dream: is the predictor among step 3's explanations?"); dream_safely(dream_step4(ROOT, dirname(STEP1), gen$predictor, gen$predictor_definition, step1$names_all), "the predictor in step 3") }

gen_unchecked <- gen_kept && isTRUE(read_json(gen_path, simplifyVector = TRUE)$terms_unchecked)
if (!gen_kept) set_flag(gen_path, "terms_unchecked", TRUE)
gen0 <- gen
if (!gen_kept || gen_unchecked) gen <- tryCatch({
  subject <- paste0("Subject: ", gen$predictor, "\nDefinition: ", gen$predictor_definition)
  # The model's phrases are checked first. OpenAlex's keywords are only added, after their own check, when those
  # still find under MIN_PAPERS papers: in 0.4.0 they displaced the model's phrases ("party leaders" for "political civility").
  gen$predictor_terms <- try_terms(gen$predictor_terms, subject)
  n_found <- tryCatch(search_count(paste(phrase_query(gen$predictor_terms), "+", any_of(gen$domain_words))), error = function(e) NA_integer_)
  # Still too few: first the wordings of step 3's studies of the predictor itself (the dream above), checked like any phrase.
  from_dream <- setdiff(dream_phrases(ROOT), tolower(gen$predictor_terms))
  if (!is.na(n_found) && n_found < MIN_PAPERS && length(from_dream)) {
    message("  candidate phrases from step 3's studies of the predictor: ", paste(from_dream, collapse = "; "))
    gen$predictor_terms <- unique(c(gen$predictor_terms, try_terms(from_dream, subject, tries = 1, none_ok = TRUE)))
    n_found <- tryCatch(search_count(paste(phrase_query(gen$predictor_terms), "+", any_of(gen$domain_words))), error = function(e) n_found)
  }
  if (!is.na(n_found) && n_found < MIN_PAPERS) {
    from_tags <- setdiff(tag_phrases(), tolower(gen$predictor_terms))
    if (length(from_tags)) {
      message("  candidate phrases from OpenAlex's keywords: ", paste(from_tags, collapse = "; "))
      gen$predictor_terms <- unique(c(gen$predictor_terms, try_terms(from_tags, subject, tries = 1, none_ok = TRUE)))
    }
  }
  # The opposite is only screened, not topped up: asked for "more usual" phrases for an opposite that few study, the model
  # gave names of variants ("policy framing" as the opposite of a policy comparison), and step 6 then coded those as opposite.
  gen$opposite_terms <- try_terms(tries = 1, gen$opposite_terms, paste0("Subject: the opposite or absence of '", gen$predictor, "'\nDefinition of '", gen$predictor, "': ", gen$predictor_definition))
  saved <- read_json(gen_path, simplifyVector = TRUE)
  saved$generated[c("predictor_terms", "opposite_terms")] <- gen[c("predictor_terms", "opposite_terms")]; saved$terms_unchecked <- NULL
  write_json(saved, gen_path, pretty = TRUE, auto_unbox = TRUE)
  gen
}, error = function(e) { message("  the search terms could not be checked (", conditionMessage(e), "); the next run tries again"); gen0 })

predictor <- gen$predictor; predictor_definition <- gen$predictor_definition
to_rx <- function(w) paste0("\\b(", paste(gsub("\\*", "\\\\w*", w), collapse = "|"), ")\\b")

# Words of the steps 1-3 outcome are removed from free-text queries so this review
# is about the predictor, not about the outcome.
outcome_words <- unlist(strsplit(tolower(step1$names_all), "[[:space:]]+"))

# ---- 1. Searches (saved one by one in search_cache/, so an interrupted run continues)
SEARCH_VERSION <- 2        # bump when a search query in this step changes
cache_dir <- file.path(OUT, "search_cache")
cached <- search_cache(cache_dir, list(version = SEARCH_VERSION, mechanism = mechanism, outcome_words = outcome_words,
  terms = gen[c("predictor_definition", "predictor_terms", "mechanism_terms", "mechanism_context", "opposite_terms", "domain_words")],
  tags = list(broad = tag_keywords(tg_broad)$id, narrow = tag_keywords(tg_narrow)$id)))
message("\n[1/5] Predictor: ", phrase_query(gen$predictor_terms))
direct <- cached("predictor", search_bulk(paste(phrase_query(gen$predictor_terms), "+", any_of(gen$domain_words)),
                      max_results = 1000) %>% mutate(src = "predictor"))
message("\n[2/5] Mechanism")
mech <- cached("mechanism", search_bulk(paste(phrase_query(gen$mechanism_terms), "+", any_of(gen$mechanism_context)),
                    max_results = 1000) %>% mutate(src = "mechanism"))
message("\n[3/5] Opposite of the predictor")
oppo <- cached("opposite", search_bulk(paste(phrase_query(gen$opposite_terms), "+", any_of(gen$domain_words)),
                    max_results = 1000) %>% mutate(src = "opposite"))
message("\n  Relevance searches on the predictor definition and the mechanism")
# min_hits: the query loses words until it finds at least 40 papers; step 6 codes the closest of them when the
# phrases above find few studies, and the model then says which are about the predictor.
rel_def  <- cached("definition", search_keywords(keywords(predictor_definition, drop = outcome_words), "definition", min_hits = 40))
rel_mech <- cached("mechanism_text", search_keywords(keywords(mechanism, drop = outcome_words), "mechanism_text"))

# OpenAlex: works carrying the kept keywords within the kept topics, and the works closest in meaning to each
# made-up title. They join the pool whatever words they use.
message("\n  OpenAlex: works by tags and by meaning")
# Works found by tags alone do not join the pool (since 0.4.1); they only mark the papers found otherwise.
tags_narrow <- cached("tags_narrow_v2", tag_papers(tg_narrow), complete = oa_available)
tags_broad  <- cached("tags_broad_v2", tag_papers(tg_broad), complete = oa_available)
as_src <- function(d) if (!nrow(d)) tibble() else { d <- d[!tag_only(d), ]; d$src <- d$found_by; d[setdiff(names(d), c("found_by", "oa_id", "oa_type", "language", "tagged"))] }   # (any_of() is this script's own helper)
narrow_ids <- tags_narrow$paperId
tag_marked <- c(tagged_ids(tags_narrow), tagged_ids(tags_broad))

pool <- merge_found(direct, mech, oppo, rel_def, rel_mech, as_src(tags_narrow), as_src(tags_broad)) %>%
  mutate(abstract = gsub("\\s+", " ", trimws(abstract)))
# Free-text searches have no domain filter in the API: require a domain word and field here.
txt <- paste(pool$title, ifelse(is.na(pool$abstract), "", pool$abstract))
srcs <- strsplit(pool$found_by, "+", fixed = TRUE)
free_only <- map_lgl(srcs, ~ all(.x %in% c("definition", "mechanism_text")))
# Works found only by tags or meaning are already inside the kept topics; they need a domain word, no field.
tags_only <- map_lgl(srcs, ~ all(.x %in% c("tags", "meaning")))
in_domain <- grepl(to_rx(gen$domain_words), txt, ignore.case = TRUE, perl = TRUE)
pool <- pool[(!free_only & !tags_only) | (tags_only & in_domain) |
             (free_only & in_domain & grepl(paste(gen$free_text_fields, collapse = "|"), pool$fields)), ]
pool$by_tags    <- grepl("tags|meaning", pool$found_by) | pool$paperId %in% tag_marked
pool$tag_narrow <- pool$paperId %in% narrow_ids
message(sprintf("  %d papers in the pool were found by tags or meaning, %d of them by nothing else", sum(pool$by_tags), sum(pool$found_by %in% c("tags", "meaning", "meaning+tags"))))

# Studies that name the steps 1-3 concept belong to steps 1-3 (collected and coded there).
in_step1 <- has_name(paste(pool$title, coalesce(pool$abstract, "")), step1$names_all)
n_in_step1 <- sum(in_step1)
pool <- pool[!in_step1, ]
message(sprintf("  %d studies naming '%s' left to steps 1-3", n_in_step1, outcome))

# ---- 2. Tags from abstracts: design, findings, null results
message("\n[4/5] Tagging designs and findings")
txt <- paste(pool$title, ifelse(is.na(pool$abstract), "", pool$abstract))
has <- function(p) grepl(p, txt, ignore.case = TRUE, perl = TRUE)
pool$design <- case_when(
  has("meta-analy")                                          ~ "meta-analysis",
  has("systematic review|literature review|\\breview of")   ~ "review",
  has("experiment|randomi[sz]|vignette|conjoint|manipulat|treatment group|field trial") ~ "experiment",
  has("panel data|panel study|longitudinal|waves")           ~ "panel",
  has("content analysis|text analysis|posts|social media data|transcripts|documents|corpus|news coverage|machine learning") ~ "text/content",
  has("survey|respondents|questionnaire|cross-sectional")    ~ "survey",
  has("interview|ethnograph|qualitative|case study")         ~ "qualitative",
  has("theor|framework|conceptual|essay")                    ~ "theory",
  TRUE ~ "unclear")

# Sentences in the abstract that report results
finding_sents <- function(a) {
  if (is.na(a)) return(NA_character_)
  s <- unlist(strsplit(a, "(?<=[.!?])\\s+(?=[A-Z])", perl = TRUE))
  hit <- grepl(paste0("\\b(we find|we found|find that|found that|finds that|show that|shows that|showed|",
                      "reveal|results|suggest|indicate|demonstrate|evidence that|increase|decrease|reduc|",
                      "improv|lower|higher|no effect|null|did not|does not|fail|boost|undermin|associated with|lead to|leads to)"),
               s, ignore.case = TRUE)
  out <- s[hit & !grepl("^(this|the present|in this) (paper|article|study) (examines|explores|investigates)", s, ignore.case = TRUE)]
  if (!length(out)) return(NA_character_)
  paste(head(out, 2), collapse = " ")
}
pool$findings <- map_chr(pool$abstract, finding_sents)
pool$null_result <- grepl("no (significant |detectable |discernible )?effect|null (effect|result|finding)|did not (affect|change|reduce|increase|influence)|does not (affect|change|reduce|increase)|fail(s|ed)? to (affect|change|reduce|find)|no evidence",
                          pool$findings, ignore.case = TRUE)

pool$n_markers <- map_int(txt, ~ length(unique(tolower(
  regmatches(.x, gregexpr(to_rx(c(gen$predictor_terms, gen$predictor_markers)), .x,
                          ignore.case = TRUE, perl = TRUE))[[1]]))))
# Does the title/abstract itself contain a search phrase? (The API sometimes
# matches on other text, so this is the stricter test.)
pool$has_predictor_term <- grepl(to_rx(paste0(gen$predictor_terms, "*")), txt, ignore.case = TRUE, perl = TRUE)
pool$has_opposite_term  <- grepl(to_rx(paste0(gen$opposite_terms, "*")),  txt, ignore.case = TRUE, perl = TRUE)
pool$strong_domain      <- grepl(to_rx(gen$domain_words), txt, ignore.case = TRUE, perl = TRUE)
pool$sim_predictor <- round(text_similarity(predictor_definition, txt), 3)
pool$sim_mechanism <- round(text_similarity(mechanism, txt), 3)
srcs <- strsplit(pool$found_by, "+", fixed = TRUE)
pool$group <- map_chr(srcs, function(s)
  if (any(s %in% c("predictor", "definition", "mechanism_text", "tags", "meaning"))) "predictor"
  else if ("opposite" %in% s) "opposite" else "mechanism")
pool$review <- pool$design %in% c("review", "meta-analysis")
# Relevance to the predictor: word overlap with the definition and mechanism,
# boosted by the number of distinct predictor terms/markers the paper mentions.
pool$relevance <- round(pool$sim_predictor + pool$sim_mechanism + 0.05 * pmin(pool$n_markers, 4), 3)

# ---- 3. Foundational works for predictor+opposite and for the mechanism
message("\n[5/5] Foundational works")
seeds_pred <- pool %>% filter(group != "mechanism") %>% arrange(desc(citations)) %>% head(100)
seeds_mech <- pool %>% filter(group == "mechanism") %>% arrange(desc(citations)) %>% head(100)
# Like the searches, saved; with the number of reference lists they rest on.
foundational <- function(name, ids) {
  lists <- file.path(cache_dir, paste0(name, "_lists.json"))
  d <- cached(name, { f <- foundational_works(ids, top = 30); write_json(attr(f, "n_lists"), lists, auto_unbox = TRUE); f })
  structure(d, n_lists = read_json(lists, simplifyVector = TRUE))
}
found_pred <- foundational("foundational_predictor", seeds_pred$paperId)
found_mech <- foundational("foundational_mechanism", seeds_mech$paperId)
not_step1 <- function(d) if (nrow(d)) d[!has_name(coalesce(d$title, ""), step1$names_all), ] else d
n_lists <- c(attr(found_pred, "n_lists"), attr(found_mech, "n_lists"))
found_pred <- not_step1(found_pred); found_mech <- not_step1(found_mech)

pool <- pool %>% arrange(desc(relevance)) %>%
  relocate(title, year, citations, group, found_by, design, null_result, relevance, n_markers,
           sim_predictor, sim_mechanism, findings, authors, venue, doi, fields)
save_csv(pool, file.path(OUT, "all_papers.csv"))

# ---- 4. What outcomes do these studies report effects on?
#         The words right after effect verbs in finding sentences:
#         "lowers [political trust]", "effect on [vote choice]".
verbs <- paste0("(?:increas|decreas|reduc|lower|rais|improv|undermin|eroded?|erod|boost|harm|",
                "damag|heighten|weaken|strengthen|diminish|foster|predict|affect|influenc|shap|",
                "driv|fuel|exacerbat|mitigat|alleviat|depress|enhanc|amplif)\\w*")
filler <- c("the","a","an","their","its","both","levels","level","of","in","on","more","less",
            "this","these","that","such","subsequent","overall","not","only","also","perceived",
            "significantly","substantially","strongly","respondents","individuals","people","participants",
            "associated","increased","decreased","exposure",
            "whether","how","what","them","those","toward","towards")
extract_outcomes <- function(s) {
  if (is.na(s)) return(character())
  m <- regmatches(s, gregexpr(paste0("(?i)(?:", verbs, "|effects? (?:on|of)|impact on)\\s+((?:[a-z-]+\\s+){0,4}[a-z-]+)"),
                              s, perl = TRUE))[[1]]
  out <- map_chr(m, function(x) {
    w <- strsplit(tolower(x), "\\s+")[[1]][-1]
    w <- w[w != "on" & w != "of"]
    while (length(w) && w[1] %in% c(filler, STOP_WORDS)) w <- w[-1]
    w <- head(w, 2)
    if (length(w) == 2 && w[2] %in% c(filler, STOP_WORDS, "and", "but", "by", "among", "for", "when", "with", "than"))
      w <- w[1]
    if (!length(w) || nchar(w[1]) < 4) NA_character_ else paste(w, collapse = " ")
  })
  unique(na.omit(out))
}
outc <- pool %>% filter(group != "mechanism", design != "theory") %>%
  { map(.$findings, extract_outcomes) } %>% unlist() %>% table() %>% sort(decreasing = TRUE)
outc <- head(outc[outc >= 2], 40)
outcome_table <- if (length(outc)) c("| outcome | papers |", "|---|---|",
  sprintf("| %s | %d |", names(outc), as.integer(outc))) else "_Not enough finding sentences._"

# ---- Step 4, continued: a map of the field from a reading of the papers found on the predictor, its opposite and the
#      mechanism, a quarter each of reviews, theoretical, qualitative and other papers (R/topic.R). Reused per paper.
message("\n[T/5] Reading the field broadly (", TIER, " tier: at most ", TOPIC_MAX[[TIER]], " papers)")
# The searches above stay inside the outcome's field (domain words). The map is about the predictor wherever it is
# studied, so one more search looks for theoretical, qualitative and review work on its phrases in any field.
# These papers are only read for the map: step 6 does not code them. Studies naming the concept stay with steps 1-3.
topic_found <- cached("topic", search_bulk(paste(phrase_query(gen$predictor_terms), "+", TOPIC_WORDS), max_results = 2000) %>% mutate(found_by = "topic"))
topic_cands <- bind_rows(pool, if (nrow(topic_found)) {
  txt <- paste(topic_found$title, coalesce(topic_found$abstract, ""))
  topic_found[!topic_found$paperId %in% pool$paperId & has_name(txt, gen$predictor_terms) & !has_name(txt, step1$names_all), ] }) %>%
  distinct(paperId, .keep_all = TRUE)
topic <- explore_topic(topic_cands, list(name = predictor, definition = paste(predictor_definition, "The researcher's mechanism:", mechanism), kind = "predictor"), OUT, TIER)

t_step[["4"]] <- Sys.time()
# ---- Step 5: the predictor at the level of the individual person (R/step5_predictor_concept.R).
#      With LIT_FOCUS=0 (only step 4 asked for) the saved scope is used if there is one.
focus_file <- file.path(OUT, "concept_focus.json")
if (Sys.getenv("LIT_FOCUS", "1") != "0" || file.exists(focus_file)) source("R/step5_predictor_concept.R", local = TRUE) else focus <- NULL
t_step[["5"]] <- Sys.time()

# ---- Step 6: what the predictor affects, coded by the language model
# Step 6 of the workflow; with LIT_CODED=0 (only step 4 asked for) its last report part and result are reused.
stage_file <- file.path(OUT, "effects_stage.rds")
if (Sys.getenv("LIT_CODED", "1") != "0") {
  source("R/step6_effects.R", local = TRUE)
  saveRDS(list(report = report_effects, result = eff_result), stage_file)
} else if (file.exists(stage_file)) {
  st <- readRDS(stage_file); report_effects <- st$report; eff_result <- st$result
  message("\nStep 6 (effects) not asked for: its report part and result are kept from the last run")
} else {
  report_effects <- c("# Step 6 EFFECTS — What does the predictor affect?", "", "_Not run yet: `Rscript run_workflow.R 6`._"); eff_result <- NULL
}

t_step[["6"]] <- Sys.time()
# ---- 5. Report
fnd <- function(d) d$findings
pred   <- pool %>% filter(group == "predictor")
oppo_d <- pool %>% filter(group == "opposite")
mech_d <- pool %>% filter(group == "mechanism")
exp_d  <- pool %>% filter(group != "mechanism", design == "experiment", !is.na(findings))
design_tab <- pool %>% count(group, design) %>%
  tidyr::pivot_wider(names_from = group, values_from = n, values_fill = 0)
design_md <- c(paste("|", paste(names(design_tab), collapse = " | "), "|"),
               paste("|", paste(rep("---", ncol(design_tab)), collapse = " | "), "|"),
               apply(design_tab, 1, function(r) paste("|", paste(r, collapse = " | "), "|")))

sec <- list(
  closest     = pred %>% filter(!is.na(abstract), has_predictor_term | (n_markers >= 2 & strong_domain)) %>%
                  arrange(desc(relevance)) %>% head(20),
  cited       = pred %>% filter(has_predictor_term) %>% arrange(desc(citations)) %>% head(15),
  experiments = exp_d %>% filter(has_predictor_term | has_opposite_term) %>% arrange(desc(relevance)) %>% head(20),
  nulls       = pool %>% filter(group != "mechanism", null_result, has_predictor_term | has_opposite_term) %>%
                  arrange(desc(relevance)) %>% head(10),
  opposite    = oppo_d %>% filter(!is.na(findings), has_opposite_term) %>% arrange(desc(citations)) %>% head(15),
  mech_cited  = mech_d %>% arrange(desc(citations)) %>% head(15),
  mech_review = mech_d %>% filter(review) %>% arrange(desc(citations)) %>% head(10),
  mech_close  = mech_d %>% filter(!is.na(findings)) %>% arrange(desc(sim_mechanism)) %>% head(10),
  found_pred  = head(found_pred, 15),
  found_mech  = head(found_mech, 15))

report <- c(
  paste("# Steps 4 to 6 — Literature review of the predictor:", predictor), "",
  sprintf("_Generated %s from Semantic Scholar. %d papers: %d on the predictor, %d on its opposite, %d on the mechanism._",
          Sys.Date(), nrow(pool), nrow(pred), nrow(oppo_d), nrow(mech_d)), "",
  "**Mechanism (input):** ", mechanism, "",
  "_Deciphered by a language model (see generated.json):_", "",
  "**Predictor:** ", predictor, "", "**As conceptualized here:** ", predictor_definition, "",
  "**Searched as the predictor:** ", paste(gen$predictor_terms, collapse = "; "), "",
  "**Searched as the mechanism:** ", paste(gen$mechanism_terms, collapse = "; "), "",
  "**Searched as the opposite:** ", paste(gen$opposite_terms, collapse = "; "), "",
  if (!is.null(tg_broad) || !is.null(tg_narrow)) c(
    "**OpenAlex tags** _(tags.json: a language model wrote titles of papers that could exist, OpenAlex gave them its keywords and topics; papers carrying these, and papers closest in meaning to the titles, were added to the phrase searches)_:", "",
    tag_lines(tg_broad, "The predictor broadly"), tag_lines(tg_narrow, "The predictor in individual persons"),
    sprintf("- Papers found this way: %d, of which %d were not found by any phrase search (`tags` or `meaning` under found_by in all_papers.csv).",
            sum(pool$by_tags), sum(pool$found_by %in% c("tags", "meaning", "meaning+tags"))), ""),
  "# Step 4 PREDICTOR TOPIC — The literature on the predictor, broadly", "",
  sprintf("_Every approach and level: theoretical, qualitative and quantitative work. Step 5 then narrows to the individual person. This review covers effects on any outcome except %s: %d studies naming it were left out here, because steps 1-3 cover them and step 7 links the two._", outcome, n_in_step1), "",
  topic_report(topic$read, topic$sample, topic$map, TIER, first = 1)$lines,
  "## 5. Study designs",
  "_Classified from abstracts by keywords; check before relying on it._", "", design_md, "",
  "## 6. Most-cited studies of the predictor", cite_md(sec$cited, paste0("[", sec$cited$design, "]")), "",
  "## 7. The mechanism",
  "### Most-cited", cite_md(sec$mech_cited, paste0("[", sec$mech_cited$design, "]")), "",
  "### Reviews and meta-analyses", cite_md(sec$mech_review), "",
  "### Closest to the mechanism as described", cite_md(sec$mech_close, fnd(sec$mech_close)), "",
  "## 8. Foundational works",
  sprintf("### Predictor and opposite _(from %d reference lists)_", n_lists[1]),
  cite_md(sec$found_pred, if (nrow(sec$found_pred)) sprintf("cited by %d", sec$found_pred$cited_by_n)), "",
  sprintf("### Mechanism _(from %d reference lists)_", n_lists[2]),
  cite_md(sec$found_mech, if (nrow(sec$found_mech)) sprintf("cited by %d", sec$found_mech$cited_by_n)), "",
  "## 9. Growth of the predictor literature", "", "```", year_bars(c(pred$year, oppo_d$year)), "```", "",
  "# Step 5 PREDICTOR CONCEPT — The predictor at the level of the individual person", "",
  if (is.null(focus)) c("## 10. The predictor as used in this review", "", "_Not run yet: `Rscript run_workflow.R 5`._", "") else focus_report(focus, "predictor", 10, predictor_definition),
  "## 11. Studies closest to the predictor as conceptualized",
  "_Ranked by word overlap with the predictor definition and mechanism, boosted for each predictor term mentioned. Finding sentences are quoted from the abstract._", "",
  cite_md(sec$closest, paste0("[", sec$closest$design, "] ", fnd(sec$closest))), "",
  "## 12. Experimental evidence (predictor and opposite)",
  "_Experiments give the most direct evidence on effects. Closest to the mechanism first._", "",
  cite_md(sec$experiments, fnd(sec$experiments)), "",
  "## 13. What outcomes have been studied",
  "_Words following effect verbs (\"lowers ...\", \"effect on ...\") in the finding sentences of empirical predictor and opposite studies, counted once per paper: a rough map of what these studies report effects on. Search all_papers.csv for a term to find the papers._", "",
  outcome_table, "",
  "## 14. Null or negative findings",
  "_Studies whose abstracts report no effect. Important for judging the theory._", "",
  cite_md(sec$nulls, fnd(sec$nulls)), "",
  "## 15. The opposite of the predictor",
  cite_md(sec$opposite, paste0("[", sec$opposite$design, "] ", fnd(sec$opposite))), "",
  "---",
  "_Caveats for steps 4 and 5: designs, findings and null results in sections 5 and 11-15 are pulled from abstracts by keyword rules, so they",
  "are leads, not coded results. Similarity is word overlap. Semantic Scholar covers books and",
  "non-English work poorly, and the searches are capped at the 1000 most-cited papers each. The map in section 1 rests on abstracts of a sample._", "",
  dream_step4_lines(ROOT), report_effects)
writeLines(report, file.path(OUT, "report.md"))                     # written again below with the memory's gaps and leads

key_ids <- unique(unlist(map(sec, "paperId")))
save_bibtex(tibble(paperId = key_ids), file.path(OUT, "key_papers.bib"))

# ---- Result for the next steps
write_json(list(step = "4-6", created = format(Sys.time(), "%Y-%m-%d %H:%M"),
                inputs = inp, step1 = STEP1, generated = gen,
                minutes = as.list(round(setNames(as.numeric(diff(t_step), units = "mins"), names(t_step)[-1]), 1)), n_papers = nrow(pool), n_left_to_step1 = n_in_step1, topic = topic$summary, focus = focus, effects = eff_result,
                files = list(report = "report.md", papers = "all_papers.csv", bibtex = "key_papers.bib")),
           file.path(OUT, "result.json"), pretty = TRUE, auto_unbox = TRUE)

# The run's memory (R/memory.R), now with steps 4-6; a failure leaves the results as they are.
mem <- memory_update(ROOT)
writeLines(c(report, tryCatch(memory_leads_lines(mem), error = function(e) character()), dream_report_lines(ROOT, c("step4", "step6")), memory_pointer()), file.path(OUT, "report.md"))
message(sprintf("\nSteps 4-6 done. %d papers. Report: %s", nrow(pool), file.path(OUT, "report.md")))
