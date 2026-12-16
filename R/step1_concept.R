# step1_concept.R -- STEP 1: literature review on the concept (the outcome).
#
# Input:   inputs/step1_concept.json   (concept, definition, desired direction
#                                       ("increase"/"decrease"), survey item with scored options)
# Output:  output/step1_concept/
#            generated.json  what the language model generated from the input (synonyms); editable
#            result.json     inputs + generated content, read by step 2
#            report.md, all_papers.csv, key_papers.bib
# Sources: Semantic Scholar (searches, abstracts, recommendations) and OpenAlex
#          (reference lists for the foundational works; an extra search that mainly
#          adds books, chapters and non-English work). OpenAlex is optional.
# Run from the project folder:  Rscript R/step1_concept.R   (or via run_workflow.R)

source("R/semantic_scholar_lit_review.R")
source("R/openalex.R")
source("R/llm.R")

IN  <- "inputs/step1_concept.json"
OUT <- "output/step1_concept"
dir.create(OUT, recursive = TRUE, showWarnings = FALSE)
max_core <- 1000     # papers pulled from the main search (most-cited first)

inp <- read_json(IN, simplifyVector = TRUE)
clean <- function(x) gsub("\\s+", " ", trimws(x))
concept    <- clean(inp$concept)
definition <- clean(inp$definition)
question   <- clean(inp$survey_item$question)
options    <- as_tibble(inp$survey_item$response_options)          # label, score
# Whether we want to drive the concept up or down. Not used in this workflow's
# searches; validated and passed on in result.json for other workflows.
desired_direction <- tolower(inp$desired_direction %||% "")
if (!desired_direction %in% c("increase", "decrease"))
  stop('inputs/step1_concept.json: "desired_direction" must be "increase" or "decrease"', call. = FALSE)
survey_item <- sprintf("%s (%s)", question,
                       paste(sprintf("%s = %s", options$label, options$score), collapse = "; "))

# ---- Generated: other names the literature uses for the concept
message("\n[0/6] Generating search names")
gen <- generate_cached(
  file.path(OUT, "generated.json"),
  based_on = inp[setdiff(names(inp), "desired_direction")],   # direction doesn't change the synonyms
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

names_all <- unique(tolower(c(concept, gen$synonyms)))
phrase_q  <- phrase_query(names_all)

# ---- 1. Core literature: papers using the concept's name(s), most cited first
message("\n[1/6] Core search: ", phrase_q)
core <- search_bulk(phrase_q, max_results = max_core) %>% mutate(src = "core")

# ---- 2. Measurement literature
meas_q <- paste(phrase_q, "+ (measur* | scale | survey | item* | index | thermometer | instrument | validat*)")
message("\n[2/6] Measurement search")
meas <- search_bulk(meas_q, max_results = 500) %>% mutate(src = "measurement")

# ---- 3. Relevance searches on the definition (without the concept's name, to find
#         the same idea under other names) and on the survey question.
message("\n[3/6] Relevance search on definition and survey question")
name_words <- unlist(strsplit(names_all, "[[:space:]]+"))
rel_def  <- search_keywords(keywords(definition, drop = name_words), "definition")
rel_item <- search_keywords(keywords(question), "item")

pool <- merge_found(core, meas, rel_def, rel_item)

# ---- 4. Foundational works: what the most-cited core papers themselves cite.
seeds <- core %>% arrange(desc(citations)) %>% head(100)
message("\n[4/6] Reading reference lists of the ", nrow(seeds), " most-cited core papers")
foundational <- foundational_works(seeds$paperId, seed_dois = seeds$doi)
n_reflists <- attr(foundational, "n_lists")
n_by_src <- attr(foundational, "n_lists_by_source")
seeds <- head(seeds, 10)

# ---- 5. Recent work similar to the key papers (recommender)
message("\n[5/6] Recommendations")
recent <- recommend(seeds$paperId, limit = 100) %>% mutate(found_by = "recommended")

# ---- OpenAlex search for the concept's names: adds what Semantic Scholar lacks
#      (mostly books, chapters and non-English work). Works already in the pool,
#      by DOI or title, are dropped; the rest get their Semantic Scholar record
#      where one exists (by DOI), and stay OpenAlex records otherwise.
message("\n[5b/6] OpenAlex search for the concept's names")
norm_title <- function(x) gsub("[^a-z0-9]", "", tolower(x))
oa_extra <- oa_try({
  w <- oa_works(paste0("title_and_abstract.search:", paste0('"', names_all, '"', collapse = "|")),
                OA_SELECT, max = 400, sort = "cited_by_count:desc")
  d <- oa_to_df(w)
  d <- d %>% filter(!(!is.na(doi) & tolower(doi) %in% tolower(na.omit(pool$doi))),
                    !norm_title(title) %in% norm_title(pool$title))
  d
}, tibble())
if (nrow(oa_extra)) {
  # Prefer the Semantic Scholar record (it has an abstract more often) when there is one.
  s2all <- if (any(!is.na(oa_extra$doi))) get_papers(paste0("DOI:", na.omit(oa_extra$doi))) else tibble()
  s2all <- if (nrow(s2all)) filter(s2all, !is.na(doi)) %>% mutate(doi_l = tolower(doi))
           else tibble(doi_l = character(), paperId = character())
  # Same paper already in the pool under Semantic Scholar's record: drop it.
  oa_extra <- filter(oa_extra, is.na(doi) | !tolower(doi) %in% s2all$doi_l[s2all$paperId %in% pool$paperId])
  s2m <- filter(s2all, !paperId %in% pool$paperId)
  oa_extra <- bind_rows(
    oa_extra %>% filter(tolower(doi) %in% s2m$doi_l) %>% select(doi, oa_type, language) %>%
      mutate(doi_l = tolower(doi)) %>% select(-doi) %>% inner_join(s2m, by = "doi_l") %>% select(-doi_l),
    oa_extra %>% filter(is.na(doi) | !tolower(doi) %in% s2m$doi_l)) %>%
    distinct(paperId, .keep_all = TRUE) %>% mutate(found_by = "openalex")
}
message(sprintf("  %d works added from OpenAlex", nrow(oa_extra)))

pool <- bind_rows(pool,
                  oa_extra,
                  foundational %>% filter(!paperId %in% pool$paperId) %>%
                    select(-cited_by_n) %>% mutate(found_by = "foundational"),
                  recent %>% filter(!paperId %in% pool$paperId)) %>%
  distinct(paperId, .keep_all = TRUE)

# ---- Scoring and tags
txt <- paste(pool$title, ifelse(is.na(pool$abstract), "", pool$abstract))
pool$sim_definition <- round(text_similarity(definition, txt), 3)
pool$sim_item       <- round(text_similarity(question, txt), 3)
pool$names_concept  <- grepl(paste(names_all, collapse = "|"), txt, ignore.case = TRUE)
pool$measurement    <- grepl("measur|scale|survey item|questionnaire|psychometric|validat|thermometer|indicator",
                             txt, ignore.case = TRUE)
pool$review         <- grepl("\\breview\\b|meta-analy|overview|state of the", txt, ignore.case = TRUE)
pool$cited_by_n_core <- foundational$cited_by_n[match(pool$paperId, foundational$paperId)]
pool <- pool %>% arrange(desc(citations)) %>%
  relocate(title, year, citations, found_by, sim_definition, sim_item, names_concept,
           measurement, review, cited_by_n_core, authors, venue, doi)
save_csv(pool, file.path(OUT, "all_papers.csv"))

# ---- Part 2: what explains the concept (sections 10-16 of the report)
source("R/step1_explanations.R", local = TRUE)

# ---- 6. Report
message("\n[6/6] Writing report")
on_topic <- pool %>% filter(names_concept)
sec <- list(
  most_cited   = on_topic %>% arrange(desc(citations)) %>% head(25),
  foundational = foundational %>% head(20),
  reviews      = on_topic %>% filter(review) %>% arrange(desc(citations)) %>% head(10),
  definition   = pool %>% filter(!is.na(abstract)) %>% arrange(desc(sim_definition)) %>% head(15),
  measurement  = pool %>% filter(measurement, names_concept | sim_item > 0.1) %>%
                   arrange(desc(sim_item + sim_definition / 2), desc(citations)) %>% head(20),
  openalex     = pool %>% filter(found_by == "openalex") %>% arrange(desc(citations)) %>% head(15),
  item_close   = pool %>% filter(!is.na(abstract)) %>% arrange(desc(sim_item)) %>% head(10),
  recent       = on_topic %>% filter(year >= as.integer(format(Sys.Date(), "%Y")) - 2) %>%
                   arrange(desc(citations)) %>% head(15),
  other_names  = pool %>% filter(!names_concept, !is.na(abstract),
                                 grepl("definition|item", found_by),
                                 sim_definition + sim_item >= 0.1) %>%
                   arrange(desc(sim_definition + sim_item)) %>% head(10))
first_use <- on_topic %>% filter(!is.na(year)) %>% arrange(year) %>% head(5)

report <- c(
  paste("# Step 1 — Literature review:", concept), "",
  sprintf("_Generated %s from Semantic Scholar and OpenAlex. %d papers collected; %d use the concept's name(s). %s_",
          Sys.Date(), nrow(pool), nrow(on_topic), oa_note()), "",
  "**Definition:** ", definition, "",
  "**Desired direction:** ", desired_direction, "",
  "**Survey item:** ", question, "",
  "| Response | Score |", "|---|---|", sprintf("| %s | %s |", options$label, options$score), "",
  "**Names searched** _(concept + synonyms generated by a language model, see generated.json)_: ",
  paste(names_all, collapse = "; "), "",
  "# Part 1 — The concept", "",
  "## 1. Most-cited papers on the concept", cite_md(sec$most_cited), "",
  "## 2. Foundational works",
  sprintf("_Papers most often cited by the most-cited papers on the concept (the field's classics). Based on the %d of the top 100 papers with a reference list available (%d from OpenAlex, %d from Semantic Scholar)._",
          n_reflists, n_by_src[["openalex"]], n_by_src[["semantic_scholar"]]), "",
  cite_md(sec$foundational, if (nrow(sec$foundational))
    sprintf("cited by %d of %d", sec$foundational$cited_by_n, n_reflists)), "",
  "## 3. Reviews and overviews", cite_md(sec$reviews), "",
  "## 4. Papers closest to your definition",
  "_Ranked by word overlap between your definition and the title+abstract. Read these to see how others define it._", "",
  cite_md(sec$definition), "",
  "## 5. Measurement",
  "_Papers on measuring the concept, closest to your survey item first. Check these for existing scales and items._", "",
  cite_md(sec$measurement), "",
  "### Abstracts closest to your survey item", cite_md(sec$item_close), "",
  "## 6. Same idea, different name",
  "_Close to your definition but not using the names searched. Possible synonyms or neighbouring concepts._", "",
  cite_md(sec$other_names), "",
  "## 7. Recent work (last 3 years), most cited", cite_md(sec$recent), "",
  "## 8. Found through OpenAlex only",
  "_Works using the concept's name(s) that the Semantic Scholar searches missed, most cited first. Often books, chapters and non-English work; many have no abstract, so they are not scored in sections 4-6._", "",
  if (nrow(sec$openalex)) cite_md(sec$openalex, sprintf("[%s%s]", sec$openalex$oa_type,
    ifelse(is.na(sec$openalex$language) | sec$openalex$language == "en", "", paste0(", ", sec$openalex$language))))
  else "_None._", "",
  "## 9. Growth of the literature",
  "Papers per year using the concept's name(s) (in this sample):", "", "```", year_bars(on_topic$year), "```", "",
  "Earliest papers in the sample using the name(s):", "", cite_md(first_use), "",
  "---",
  "_Caveats: similarity scores are word overlap, not meaning. Semantic Scholar covers books and",
  "non-English work poorly; section 8 adds what OpenAlex has of them. The core search returns the most-cited papers first, so it is capped at",
  sprintf("%d; very recent or rarely cited work is under-represented in sections 1 and 8._", max_core))
report <- c(report, "", report_expl)
writeLines(report, file.path(OUT, "report.md"))

key_ids <- unique(unlist(map(sec, "paperId")))
save_bibtex(tibble(paperId = key_ids), file.path(OUT, "key_papers.bib"))

# ---- Result for the next steps
write_json(list(step = 1, created = format(Sys.time(), "%Y-%m-%d %H:%M"),
                inputs = inp, desired_direction = desired_direction,
                generated = gen, names_all = I(names_all),
                n_papers = nrow(pool), explanations = expl_result,
                files = list(report = "report.md", papers = "all_papers.csv", bibtex = "key_papers.bib")),
           file.path(OUT, "result.json"), pretty = TRUE, auto_unbox = TRUE)

message(sprintf("\nStep 1 done. %d papers. Report: %s", nrow(pool), file.path(OUT, "report.md")))
