# test_predictor_link.R -- toy diagnostic for steps 4 to 7 (seconds; no network, no model).
#
#   Rscript tests/test_predictor_link.R
#
# Runs the real step 6 and step 7 scripts in a temporary folder on a made-up step 3 result,
# with stand-ins for Semantic Scholar and the language model that record every request.
# Checks that steps 4 to 7 do not repeat what step 3 does (searching for the concept,
# coding studies it has coded), that their reports are complete, and that the tiers read what they should.

args_all <- commandArgs(trailingOnly = FALSE)
this <- sub("^--file=", "", args_all[grepl("^--file=", args_all)])
if (length(this)) setwd(dirname(dirname(normalizePath(this))))
tmp <- tempfile("toy_"); d1 <- file.path(tmp, "outcome")
dir.create(file.path(d1, "search_cache"), recursive = TRUE)
Sys.setenv(LIT_OUTPUT = tmp, LLM_MOCK = "1", OFFLINE = "1", LLM_PARALLEL = "1")
suppressMessages({ source("R/semantic_scholar_lit_review.R"); source("R/llm.R") })
fails <- 0
check <- function(ok, what) { cat(if (isTRUE(ok)) "  OK    " else "  FAIL  ", what, "\n", sep = ""); if (!isTRUE(ok)) fails <<- fails + 1 }

# ---- The toy literature
paper <- function(id, title, abstract, cites = 10) tibble(paperId = id, title = title, year = 2020L, venue = "Journal", citations = as.integer(cites),
  authors = "A. Author; B. Author", doi = paste0("10.1/", id), abstract = abstract, pdf = NA_character_, fields = "Political Science", url = NA_character_)
lit <- bind_rows(
  paper("C1", "Leaders who embrace lower affective polarization", "A survey experiment shows that elite civility between party leaders reduces affective polarization among voters."),
  paper("C2", "Social media and affective polarization", "We find that time on social media increases affective polarization in a panel of citizens."),
  paper("C3", "Affective polarization predicts turnout", "Affective polarization increases turnout among voters in elections."),
  paper("C4", "Affective polarization of light in crystals", "Affective polarization is used here as a label for an optical effect in crystals, a laboratory study."),
  paper("N1", "Cross-party friendship and affective polarisation", "Panel data on cross-party friendship between politicians and affective polarisation of voters."),
  paper("P1", "Elite civility and political trust", "An experiment shows that elite civility increases political trust among voters of both parties."),
  paper("A1", "Elite civility and social distance", "An experiment shows elite civility reduces social distance between voters of different parties."),
  paper("M1", "Extended contact theory", "Vicarious contact improves attitudes between groups of voters and parties."))
# Studies step 6 codes (longer abstracts). What each tests: V1-V4 every combination of the predictor or its
# opposite with trust or distrust; V5 no effect of it; V6 an outcome step 7 searches for as well; V7 fits no outcome.
long <- function(x, w) paste(x, "among voters.", paste0("word", w, letters[1:20], collapse = " "), "We report several further analyses of the same data in detail, together with robustness checks.")
lit <- bind_rows(lit,
  paper("V1", "Elite civility builds trust", long("Elite civility raises trust", "va"), 70), paper("V2", "Elite incivility harms trust", long("An experiment: elite incivility lowers trust", "vb"), 60),
  paper("V3", "Elite civility and distrust", long("Elite civility lowers distrust", "vc"), 50), paper("V4", "Elite incivility breeds distrust", long("Elite incivility raises distrust", "vd"), 40),
  paper("V5", "Why elite civility declines", long("We explain elite civility by party competition", "ve"), 30), paper("V6", "Elite civility and distance between groups", long("Elite civility and social distance", "vf"), 20),
  paper("V7", "Elite civility and oddities", long("Elite civility and an odd thing", "vg"), 15))
lit <- bind_rows(lit, paper("X1", "Party heads shaking hands", long("Party heads shaking hands before a debate made voters warmer, an experiment shows", "xa"), 5))
effect <- function(tested, out, res, ev = "causal: randomized") list(predictor_as_studied = paste("leaders'", if (tested == "opposite") "incivility" else "civility"), tested = tested,
  outcome_as_studied = paste(out, "scale"), finding = paste("STEP2 FINDING on", out), outcome = out, evidence = ev, result = res)
effects_of <- list(V1 = list(effect("predictor", "political trust", "increases")), V2 = list(effect("opposite", "political trust", "decreases")),
  V3 = list(effect("predictor", "political distrust", "decreases")), V4 = list(effect("opposite", "political distrust", "increases")), V5 = list(),
  V6 = list(effect("predictor", "social distance", "decreases", "correlational: cross-sectional")), V7 = list(effect("predictor", "odd thing", "null")),
  X1 = list(effect("predictor", "political trust", "increases")))
finding <- function(lab, as, fin, ev, res) list(predictor_as_studied = as, finding = fin, predictor = lab, evidence = ev, result = res)
coded <- list(
  C1 = list(paperId = "C1", role = "outcome", design = "survey experiment", context = "US", future_directions = list(),
            explanations = list(finding("elite civility", "leaders embracing", "STEP1 FINDING lowers it", "causal: randomized", "decreases"))),
  C2 = list(paperId = "C2", role = "outcome", design = "panel/longitudinal", context = "US", future_directions = list(),
            explanations = list(finding("social media use", "hours online", "raises it", "correlational: longitudinal", "increases"))),
  C3 = list(paperId = "C3", role = "predictor_only", design = "cross-sectional observational", context = "", future_directions = list(), explanations = list()),
  C4 = list(paperId = "C4", role = "not_about_concept", design = "experiment", context = "", future_directions = list(), explanations = list()))
write_json(list(coded = coded), file.path(d1, "explanations_coded.json"), auto_unbox = TRUE)
write.csv(mutate(filter(lit, paperId %in% c("C1", "C2", "C3", "C4")), found_by = "core"), file.path(d1, "all_papers.csv"), row.names = FALSE)
write.csv(mutate(filter(lit, paperId == "N1"), found_by = "explanations"), file.path(d1, "search_cache", "explanations.csv"), row.names = FALSE)
write.csv(data.frame(paperId = c("C1", "C2"), key = c("E1", "E2")), file.path(d1, "explanation_findings.csv"), row.names = FALSE)
write_json(list(step = 1, created = "toy", inputs = list(concept = "affective polarization", definition = "Dislike of supporters of other parties.",
  survey_item = list(question = "I dislike them.", response_options = data.frame(label = c("No", "Yes"), score = 1:2))),
  names_all = I("affective polarization"),
  explanations = list(files = list(findings = "explanation_findings.csv", coded = "explanations_coded.json")),
  files = list(papers = "all_papers.csv")), file.path(d1, "result.json"), auto_unbox = TRUE)
before <- tools::md5sum(list.files(d1, recursive = TRUE, full.names = TRUE))

# ---- Stand-ins that record requests
searches <- character(); prompts <- character(); ft_calls <- list(); counts <- character(); n_usual <- 500L; n_civil <- 300L; no_effects <- FALSE; tags_on <- FALSE; tag_calls <- 0L; n_comity <- 200L; with_x1 <- FALSE
install_stubs <- function() {
  g <- globalenv()
  g$search_bulk <- function(query, ...) {
    searches <<- c(searches, query)
    filter(lit, paperId %in% if (grepl("social distance", query)) c("A1", "V5", "V6") else if (grepl("extended contact", query)) "M1" else if (no_effects) c("C1", "P1", "A1") else c("C1", "P1", "A1", paste0("V", 1:7), if (with_x1) "X1")) }
  n_of <- function(query) if (grepl("leaders embracing", query)) 120L else if (grepl("leader embrace", query)) 50L else if (grepl("elite comity|elite incivility", query)) n_comity else if (grepl("cross-party friendship", query)) n_usual else if (grepl("elite collab", query)) 900L else if (grepl("elite civility", query)) n_civil else 0L
  g$search_count <- function(query) { counts <<- c(counts, query); n_of(query) }
  g$search_titles <- function(query, ...) { counts <<- c(counts, query); list(total = n_of(query), titles = if (grepl("elite collab", query)) "Sand cat optimization" else "Leaders and voters") }
  g$search_relevant <- function(query, ...) { searches <<- c(searches, query); filter(lit, paperId == "P1") }
  g$search_snippets <- function(query, ...) tibble(corpusId = c("1", "2"), title = "", section = "", snippet = "A passage.", score = 1, query = query)
  g$get_papers <- function(ids, fields = NULL, raw = FALSE) if (raw)
    list(list(paperId = "C1", corpusId = 1), list(paperId = "A1", corpusId = 2)) else filter(lit, paperId %in% c("C1", "A1"))
  g$foundational_works <- function(...) structure(mutate(filter(lit, paperId %in% c("C2", "M1")), cited_by_n = 3L), n_lists = 4)
  g$save_bibtex <- function(d, file) writeLines(d$paperId, file)
  # Full texts: the databases have C1 and A1; N1 only exists as a PDF. 60,000 characters each.
  g$ft_get <- function(d, pdf = TRUE) {
    ft_calls <<- c(ft_calls, list(list(ids = d$paperId, pdf = pdf)))
    dir.create(FT_DIR, recursive = TRUE, showWarnings = FALSE)
    have <- d$paperId %in% c("C1", "A1", "V1", if (pdf) "N1")
    for (i in which(have)) writeLines(c("# source: toy", rep(paste("Body of", d$paperId[i], strrep("x", 80)), 600)), ft_file(d$paperId[i], ".txt"))
    tibble(paperId = d$paperId, ft_source = ifelse(have, "toy", NA), ft_path = ifelse(have, ft_file(d$paperId, ".txt"), NA_character_))
  }
  g$Sys.sleep <- function(...) NULL
  if (tags_on) {         # OpenAlex tags (R/tags.R): T1 found by tags alone, T2 by meaning, D1 a replication dataset
    g$tags_possible <- function() TRUE
    g$tag_frame <- function(out, key, subject, frame, n = 6) list(tagged = TRUE, titles = tibble(title = "A made-up title"),
      keywords = tibble(id = "leader-embrace", name = "leader embrace", n_titles = 3L, score = 0.9, alternatives = ""), topics = tibble())
    g$tag_papers <- function(tg, ...) { tag_calls <<- tag_calls + 1L
      mutate(bind_rows(paper("T1", "Leaders hugging across parties", long("Leaders hugging across parties raises voters' confidence in experiments", "ta")),
                       paper("T2", "Leaders who greet rivals", long("An experiment: leaders greeting rivals warms voters toward other parties", "tb")),
                       paper("D1", "Replication Data for: Leaders who greet rivals", long("Replication files of leaders greeting rivals and voters", "tc"))),
             found_by = c("tags", "meaning", "meaning"), tagged = c(TRUE, TRUE, FALSE), oa_id = paperId) }
    g$search_titles <- function(query, ...) { counts <<- c(counts, query); list(total = n_of(query), titles = if (grepl("elite collab", query)) "Sand cat optimization" else "Leaders and voters") }
  }
  real <- g$.real_llm_json
  g$llm_json <- function(prompt, schema, ...) {
    prompts <<- c(prompts, prompt)
    p <- names(schema$properties)
    # Dreams (R/dream.R): step 3's explanation 'elite civility' is the predictor; step 6's 'political trust' is step 3's 'political trust'.
    if (identical(p, "items") && grepl("what MORE of the predictor would do to it", prompt, fixed = TRUE)) {      # possible mediators: both requests say it lowers partisan media use
      codes <- regmatches(prompt, gregexpr("(?m)^M[0-9]+(?=: )", prompt, perl = TRUE))[[1]]
      return(list(items = lapply(codes, function(cd) list(code = cd, relation = if (grepl(paste0("(?m)^", cd, ": partisan media use"), prompt, perl = TRUE)) "decreases" else "none")))) }
    if (identical(p, "items")) { codes <- regmatches(prompt, gregexpr("(?m)^X[0-9]+(?=: )", prompt, perl = TRUE))[[1]]
      return(list(items = lapply(codes, function(cd) list(code = cd, relation = if (grepl(paste0("(?m)^", cd, ": elite civility"), prompt, perl = TRUE)) "same" else "none")))) }
    if (setequal(p, c("explanation", "relation"))) return(if (grepl("review: 'political trust'", prompt, fixed = TRUE)) list(explanation = "political trust", relation = "same") else list(explanation = "", relation = "none"))
    if ("predictor_definition" %in% p) return(list(predictor = "elite civility", predictor_definition = "Visible civility between leaders of opposing parties.",
      predictor_terms = c("elite civility", "cross-party friendship", "elite collab"), predictor_markers = c("civilit*", "embrac*"), mechanism_terms = c("extended contact", "vicarious contact"),
      mechanism_context = c("group*", "part*"), opposite_terms = "elite incivility", domain_words = c("voter*", "part*"), free_text_fields = "Political Science"))
    if (identical(p, "off_topic")) return(list(off_topic = if (grepl("Sand cat", prompt)) list("Elite collab") else list()))
    if (identical(p, "terms")) return(list(terms = c("Elite Comity", "cross-party friendship", "affective polarization cues")))
    if ("adjacent_outcome_terms" %in% p) return(list(adjacent_outcome_terms = c("social distance", "political trust"), snippet_queries = c("q1", "q2")))
    pp <- schema$properties$papers$items$properties; ids <- regmatches(prompt, gregexpr("(?<=paperId: )\\S+", prompt, perl = TRUE))[[1]]
    as_answer <- function(x) structure(fromJSON(toJSON(x, auto_unbox = TRUE), simplifyVector = TRUE), model = "toy")
    if ("effects" %in% names(pp)) return(as_answer(list(papers = lapply(ids, function(i) list(paperId = i, role = if (i == "V5") "outcome_only" else "tests_effects",
      effects = if (i == "V7" && !grepl("An earlier coding", prompt)) list(modifyList(effects_of$V7[[1]], list(outcome = "effect"))) else effects_of[[i]],
      design = "survey experiment", context = if (grepl("Full text", prompt)) "FULL TEXT" else "US", future_directions = if (i == "V1") list("Study more countries") else list())))))
    if ("limitations" %in% names(pp)) return(as_answer(list(papers = lapply(ids, function(i) list(paperId = i, future_directions = list(paste("READ", i)), limitations = list("Small"))))))
    if ("families" %in% p) return(as_answer(list(families = list(list(family = "politics", outcomes = list(
      list(definition = "Confidence in political actors", excludes = "", name = "political trust"), list(definition = "Anything else that is measured", excludes = "", name = "attitudes"))),
      list(family = "society", outcomes = list(list(definition = "Willingness to live near the other group", excludes = "", name = "social distance")))))))
    if ("sorted" %in% p) { l <- regmatches(prompt, gregexpr("(?m)^[0-9]+\\. .*$", prompt, perl = TRUE))[[1]]
      book <- regmatches(prompt, gregexpr("(?m)^[A-Z][0-9]+ = [^:\\[]+", prompt, perl = TRUE))[[1]]; at <- function(rx) c(sub(" = .*", "", book[grepl(rx, book)]), "none")[1]
      return(as_answer(list(sorted = lapply(l, function(x) list(no = as.integer(sub("\\..*", "", x)),
        code = if (grepl("trust", x)) at("trust") else if (grepl("distance", x)) at("distance") else "none", reversed = grepl("distrust", x)))))) }
    r <- real(prompt, schema)
    if (!is.null(r$papers$finding_no)) r$papers$finding_no <- 1L
    r
  }
}
.real_llm_json <- llm_json
run <- function(file, tier = "fast", out = tmp) {
  searches <<- character(); prompts <<- character(); ft_calls <<- list()
  Sys.setenv(LIT_TIER = tier, LIT_OUTPUT = out)
  e <- new.env(parent = globalenv())
  e$source <- function(f, local = FALSE, ...) { base::source(f, local = if (isTRUE(local)) e else FALSE); install_stubs() }        # libraries load as usual, then the stand-ins
  err <- tryCatch({ suppressMessages(base::source(file, local = e)); NULL }, error = function(x) conditionMessage(x))
  check(is.null(err), paste0(basename(file), " runs to the end (", tier, ") ", if (length(err)) paste0("(", err, ")") else ""))
}
concept <- "affective polari"

cat("Step 6\n")
run("R/step4_predictor_topic.R")
p2 <- read.csv(file.path(tmp, "predictor", "all_papers.csv"))
check(!any(grepl(concept, searches, ignore.case = TRUE)), "no search uses the concept's name")
check(!any(c("C1", "C2", "C3", "N1") %in% p2$paperId) && all(c("P1", "M1") %in% p2$paperId), "studies of the concept are left to step 3, the others kept")
rep2 <- readLines(file.path(tmp, "predictor", "report.md"))
check(sum(grepl("^## [0-9]+\\. ", rep2)) == 22, "report has its 22 sections")
check(!any(grepl("Social media and affective", rep2)), "step 3's classics are not listed again")
d2 <- file.path(tmp, "predictor")
check(any(grepl("the opposite or absence of", prompts) & grepl("PHRASE: elite incivility", prompts)), "the terms of the opposite are tried too")
check(setequal(read_json(file.path(d2, "generated.json"), simplifyVector = TRUE)$generated$predictor_terms, c("elite civility", "cross-party friendship")), "a phrase that finds another topic is dropped, however many papers it has")
cod <- function(x, id) any(grepl("effects EVERY outcome", x) & grepl(paste0("paperId: ", id, "\n"), x, fixed = TRUE))
check(all(map_lgl(paste0("V", 1:7), ~ cod(prompts, .x))) && !cod(prompts, "P1") && !cod(prompts, "M1"), "studies of the predictor or its opposite are coded; the mechanism's and those without a usable abstract are not")
ef <- read.csv(file.path(d2, "effect_findings.csv"))
check(identical(ef$cluster_result[match(paste0("V", 1:4), ef$paperId)], rep("increases", 4)), "all four cases of opposite and reversed count as: more of the predictor, more trust")
check(sum(grepl("so counted as", ef$result_shown)) == 2 && any(grepl("opposite of the predictor tested", rep2)), "the report shows what was turned round")
oc <- read.csv(file.path(d2, "outcome_clusters.csv"))
check(oc$verdict[oc$cluster == "political trust"] == "confident: increases" && oc$c_inc[oc$cluster == "political trust"] == 4, "the verdict rests on one result per study")
check(!"attitudes" %in% oc$cluster && ef$cluster[ef$paperId == "V7"] == "ungrouped", "a catch-all outcome is not used")
check(ef$outcome[ef$paperId == "V7"] == "odd thing", "a label that names no outcome is asked again")
check(!"V5" %in% ef$paperId && any(grepl("Study more countries", prompts)), "a study without an effect has no findings; directions in abstracts are grouped")
check(!length(ft_calls), "the fast tier reads no full texts")
run("R/step4_predictor_topic.R")
check(!length(searches) && !length(prompts) && identical(rep2, readLines(file.path(tmp, "predictor", "report.md"))), "a rerun repeats no search and gives the same report")

n_usual <- 5L; n_civil <- 0L; few <- file.path(tempfile("toyfew_")); dir.create(few); file.copy(d1, few, recursive = TRUE)
run("R/step4_predictor_topic.R", out = few)
gen2 <- read_json(file.path(few, "predictor", "generated.json"), simplifyVector = TRUE)$generated
check(any(grepl("match only 5 papers", prompts)) && identical(gen2$predictor_terms, c("cross-party friendship", "elite comity")), "terms that match few papers are put to the model again, and those that find other topics are dropped")
check(!any(grepl("affective", gen2$predictor_terms)), "new terms never name the concept")
counts <- character(); run("R/step4_predictor_topic.R", out = few); check(!length(prompts) && !length(counts), "kept terms are not checked again")
n_usual <- 500L; n_civil <- 300L

no_effects <- TRUE; none <- file.path(tempfile("toynone_")); dir.create(none); file.copy(d1, none, recursive = TRUE)
run("R/step4_predictor_topic.R", out = none); no_effects <- FALSE
check(read_json(file.path(none, "predictor", "result.json"))$effects$n_findings == 0, "a search without any study to code gives an empty part 2")
run("R/step7_link.R", out = none)

cat("Step 6, tiers and a new mechanism\n")
t2 <- file.path(tempfile("toytier_")); dir.create(t2); file.copy(c(d1, d2), t2, recursive = TRUE); r2 <- file.path(t2, "predictor")
run("R/step4_predictor_topic.R", "middle", t2)
check(length(ft_calls) == 1 && !ft_calls[[1]]$pdf && !"V5" %in% ft_calls[[1]]$ids && !any(grepl("effects EVERY outcome", prompts)), "middle asks for full texts without PDFs and codes nothing again")
check(any(grepl("what its AUTHORS suggest", prompts)) && any(grepl("READ V1", readLines(file.path(r2, "future_directions.json")))), "middle reads future directions in the full texts")
run("R/step4_predictor_topic.R", "slow", t2)
check(ft_calls[[1]]$pdf && sum(grepl("Full text (shortened)", prompts, fixed = TRUE) & grepl("effects EVERY outcome", prompts)) == 1, "slow codes the study with a full text again")
check(read_json(file.path(r2, "result.json"))$effects$files$coded_fulltext == "effects_coded_fulltext.json", "the full-text codings are passed on")
run("R/step4_predictor_topic.R", "slow", t2); check(!length(prompts) && !length(searches), "a rerun asks nothing")
run("R/step4_predictor_topic.R", "fast", t2); check(!any(grepl("effects EVERY outcome", prompts)) && file.exists(file.path(r2, "effects_coded_fulltext.json")), "fast after slow codes nothing again and keeps the full-text codings")
old <- read_json(file.path(r2, "result.json"), simplifyVector = FALSE); old$inputs$mechanism <- "Another mechanism"; write_json(old, file.path(r2, "result.json"), auto_unbox = TRUE)
run("R/step4_predictor_topic.R", "fast", t2)
check(length(list.files(file.path(t2, "archive"), "effects_coded.json", recursive = TRUE)) == 1 && length(searches) > 0, "a new mechanism moves the old results to the archive")

cat("Step 7\n")
run("R/step7_link.R")
check(length(searches) == 1 && !any(grepl(concept, searches, ignore.case = TRUE)), sprintf("only the adjacent-outcome search is made (%d search), not one for the concept", length(searches)))
full <- prompts[grepl("predictor_as_studied, outcome_as_studied", prompts)]; comp <- prompts[grepl("already coded", prompts)]
asked <- function(x, id) any(grepl(paste0("paperId: ", id, "\n"), x, fixed = TRUE))
check(!asked(full, "C1") && !asked(full, "C2"), "studies coded in step 3 are not coded again")
check(asked(comp, "C1") && any(grepl("STEP1 FINDING", comp)), "they are compared using step 3's findings")
check(!asked(c(full, comp), "C3"), "studies step 3 found to be about the concept's effects are skipped")
check(!asked(c(full, comp), "C4"), "studies step 3 read as not about the concept are not coded a second time")
check(!asked(full, "V6") && asked(comp, "V6") && any(grepl("[on social distance scale] STEP2 FINDING", comp, fixed = TRUE)) && !any(grepl("paperId: C1\n", comp[grepl("paperId: V6\n", comp, fixed = TRUE)], fixed = TRUE)),
      "studies coded in step 6 are compared using its findings, apart from step 3's")
check(!asked(c(full, comp), "V5"), "studies step 6 found to test no effect are skipped")
check(asked(full, "N1") && asked(full, "A1"), "studies step 3 did not code, and new finds, are coded here")
st <- read.csv(file.path(tmp, "link", "coded_studies.csv"))
c1 <- st[st$paperId == "C1", ]; check(identical(st$coded_in[st$paperId == "V6"], "step 6"), "the table says which step coded a study")
check(nrow(c1) == 1 && c1$direction == "reduces outcome" && c1$causal_identification == "randomized" && c1$step1_key == "E1", "direction, design and key carry over from step 3")
rep3 <- readLines(file.path(tmp, "link", "report.md"))
check(all(c("## Discussion", "## Causal and experimental studies", "## References") %in% rep3), "report is complete")
# The run's memory now holds all seven steps: every finding of steps 3, 6 and 7 is a claim, and every [[link]] has a page.
mem_dir <- file.path(tmp, "memory")
cl <- read.csv(file.path(mem_dir, "records", "claims.csv"))
n_tab <- c(`3` = nrow(read.csv(file.path(d1, "explanation_findings.csv"))), `6` = nrow(read.csv(file.path(d2, "effect_findings.csv"))), `7` = nrow(st))
check(identical(as.integer(table(factor(cl$step, names(n_tab)))), unname(n_tab)), sprintf("the memory's claims are the findings tables of steps 3, 6 and 7 (%s)", paste(n_tab, collapse = " / ")))
wiki <- file.path(mem_dir, "wiki"); f <- list.files(wiki, "\\.md$", recursive = TRUE)
targets <- unlist(lapply(file.path(wiki, f), function(x) { l <- readLines(x, warn = FALSE); sub("^\\[\\[", "", unlist(regmatches(l, gregexpr("\\[\\[[^]|]+", l)))) }))
check(all(targets %in% sub("\\.md$", "", basename(f))) && any(grepl("^concepts/effect-political-trust", f)) && any(grepl("^concepts/predictor-", f)),
      "the wiki has pages for the outcome, the predictor and each group of effects, and every link resolves")
check(any(rep3 == "## Open questions from the memory") && any(grepl("memory/wiki/index.md", rep3, fixed = TRUE)), "step 7's report lists the memory's flags and points to it")
run("R/step7_link.R")
check(!length(searches) && !length(prompts), "a rerun repeats no search and no model request")

check(!length(ft_calls), "the fast tier reads no full texts")

cat("Step 7, middle and slow tiers\n")
d3 <- file.path(tmp, "link")
abstract_files <- function() tools::md5sum(file.path(d3, c("compared_papers.json", "coded_papers.json", "searches.csv")))
fast_files <- abstract_files(); fast_table <- readLines(file.path(d3, "coded_studies.csv"))
full_of <- function(id) { x <- prompts[grepl(paste0("paperId: ", id, "\n"), prompts, fixed = TRUE) & grepl("Full text (shortened)", prompts, fixed = TRUE)]; x }
run("R/step7_link.R", "middle")
check(length(ft_calls) == 1 && !ft_calls[[1]]$pdf && setequal(ft_calls[[1]]$ids, c("C1", "C2", "N1", "A1", "V6")), "middle asks the databases for the relevant studies, no PDFs")
check(!any(grepl("predictor_as_studied, outcome_as_studied", full_of("C1"))) && any(grepl("already coded", full_of("C1"))) && any(grepl("STEP1 FINDING", full_of("C1"))), "a study coded in step 3 is compared again, not coded again")
check(any(grepl("predictor_as_studied, outcome_as_studied", full_of("A1"))) && !length(full_of("N1")), "a study coded in step 7 is coded again; one without a text is not")
check(length(prompts) > 0 && all(nchar(prompts) < 45000) && nchar(full_of("A1")[1]) > 7000, "the texts are shortened")
check(!length(searches), "a higher tier searches nothing again")
rep3 <- readLines(file.path(d3, "report.md")); st <- read.csv(file.path(d3, "coded_studies.csv"))
check(any(grepl("Tier: **middle**", rep3, fixed = TRUE)) && any(grepl("Run steps 1 and 3 with --tier middle", rep3)), "the report names the tier, and says step 3 ran in a lower one")
check(setequal(st$paperId[st$read_from == "full text"], c("C1", "A1")) && any(grepl(" † \\| ", rep3)), "studies read in full text are marked")
run("R/step7_link.R", "middle"); check(!length(prompts), "a rerun asks nothing")
run("R/step7_link.R", "slow")
check(ft_calls[[1]]$pdf && length(full_of("N1")) == 1, "slow also reads the PDFs")
check(length(full_of("A1")) == 1 && nchar(full_of("A1")) > 35000 && !any(grepl("paperId: N1", full_of("A1"))), "slow reads longer texts, one study per request")
slow_table <- readLines(file.path(d3, "coded_studies.csv"))
run("R/step7_link.R", "middle"); check(!length(prompts), "middle after slow keeps the longer readings")
run("R/step7_link.R", "fast")
# (the memory's research leads follow the result, so their proposals are written again too)
check(all(grepl("Write the discussion in Markdown|Write a short proposal for ONE study", prompts)) && any(grepl("Write the discussion in Markdown", prompts)) && identical(fast_files, abstract_files()) && identical(fast_table, readLines(file.path(d3, "coded_studies.csv"))), "fast after slow only writes the discussion again and gives the fast result")

cat("Step 7, many studies\n")
big <- tempfile("toybig_"); dir.create(big); file.copy(tmp, big, recursive = TRUE); big <- file.path(big, basename(tmp)); b1 <- file.path(big, "outcome")
unlink(file.path(big, "link"), recursive = TRUE)
ab <- function(i) paste(letters[i %% 26 + 1], letters[i %/% 26 %% 26 + 1], letters[i %/% 676 + 1], letters, sep = "word")
many <- map_dfr(1:800, function(i) paper(paste0("X", i), paste("Affective polarization case", i, paste(ab(i)[1:3], collapse = " ")), paste("Affective polarization", paste(gsub("word", paste0("word", letters[i %% 26 + 1]), ab(i)), collapse = " "))))
write.csv(mutate(many, found_by = "explanations"), file.path(b1, "search_cache", "explanations.csv"), row.names = FALSE)
cb <- setNames(lapply(many$paperId[1:600], function(i) modifyList(coded$C1, list(paperId = i))), many$paperId[1:600])   # 601-800 not coded
write_json(list(coded = c(coded, cb)), file.path(b1, "explanations_coded.json"), auto_unbox = TRUE)
cb$X1$explanations[[1]]$finding <- "FROM THE FULL TEXT"
write_json(list(coded = cb["X1"]), file.path(b1, "explanations_coded_fulltext.json"), auto_unbox = TRUE)
r1 <- read_json(file.path(b1, "result.json"), simplifyVector = FALSE)
r1$explanations$tier <- "slow"; r1$explanations$files$coded_fulltext <- "explanations_coded_fulltext.json"
write_json(r1, file.path(b1, "result.json"), auto_unbox = TRUE)
size <- function(tier) { run("R/step7_link.R", tier, big); x <- read.csv(file.path(big, "link", "coded_studies.csv"))
  c(all = nrow(x), step1 = sum(grepl("^step1", x$found_by)), uncoded = sum(x$paperId %in% many$paperId[601:800])) }
f <- size("fast"); check(f[["step1"]] == 120 && f[["all"]] <= 180, sprintf("fast: 120 studies from step 3 (%d in all)", f[["all"]]))
m <- size("middle"); check(m[["step1"]] == 420 && m[["all"]] <= 600 && m[["uncoded"]] <= 100, sprintf("middle: 420 from step 3 (%d in all, %d not coded there)", m[["all"]], m[["uncoded"]]))
dis <- prompts[grepl("Write the discussion in Markdown", prompts)]
check(length(dis) == 1 && lengths(regmatches(dis, gregexpr("\n\\[S[0-9]+\\]", dis))) == 200 && any(grepl("more are only in the tables", readLines(file.path(big, "link", "report.md")))), "the discussion gets 200 studies and says so")
s <- size("slow"); check(s[["step1"]] >= 700 && s[["uncoded"]] == 100, sprintf("slow: all %d from step 3, but only 100 that step 3 has not coded", s[["step1"]]))
check(any(grepl("FROM THE FULL TEXT", readLines(file.path(big, "link", "coded_studies.csv")))), "step 3's full-text coding is used when it has one")
check(!any(grepl("Run steps 1 and 3 with", readLines(file.path(big, "link", "report.md")))), "no note about step 3's tier when it ran in the same one")

cat("OpenAlex tags (stubbed)\n")
tags_on <- TRUE; tg <- file.path(tempfile("toytags_")); dir.create(tg); file.copy(d1, tg, recursive = TRUE)
run("R/step4_predictor_topic.R", out = tg)
pp <- read.csv(file.path(tg, "predictor", "all_papers.csv"))
check(tag_calls > 0 && "T2" %in% pp$paperId && !"T1" %in% pp$paperId, "a work found by meaning joins the predictor's pool, one found by tags alone does not")
check(!any(grepl("leader embrace", read_json(file.path(tg, "predictor", "generated.json"), simplifyVector = TRUE)$generated$predictor_terms)) &&
      !any(grepl("PHRASE: leader embrace", prompts, fixed = TRUE)), "OpenAlex's keywords are not offered as phrases while the model's find enough papers")
check(cod(prompts, "T2") && !cod(prompts, "D1"), "step 6 codes the work found by meaning, not the replication dataset")
run("R/step7_link.R", out = tg)
cand <- read.csv(file.path(tg, "link", "candidates.csv"))
check("T2" %in% cand$paperId && !any(c("T1", "D1") %in% cand$paperId), "step 7: found by tags alone or a dataset, a work is no candidate; found by meaning, it is")
n_usual <- 5L; n_civil <- 0L; n_comity <- 5L; tg2 <- file.path(tempfile("toytags2_")); dir.create(tg2); file.copy(d1, tg2, recursive = TRUE)
run("R/step4_predictor_topic.R", out = tg2)
t2terms <- read_json(file.path(tg2, "predictor", "generated.json"), simplifyVector = TRUE)$generated$predictor_terms
check(any(grepl("PHRASE: leader embrace", prompts, fixed = TRUE)) && identical(t2terms, c("cross-party friendship", "leader embrace")),
      # (the model phrases still find only 5 papers here)
      "when the model's phrases find too few papers, OpenAlex's keywords are checked and added after them, never in their place")
n_usual <- 500L; n_civil <- 300L; n_comity <- 200L; tags_on <- FALSE

cat("Dreams (stubbed)\n")
# A copy of steps 1-3 with a codebook: 'elite civility' (the predictor under step 3's name) and 'political trust' (confident: decreases).
dream_root <- function() { r <- file.path(tempfile("toydream_")); dir.create(r); file.copy(d1, r, recursive = TRUE); o <- file.path(r, "outcome")
  write_json(list(generated = list(clusters = list(list(family = "f", name = "elite civility", description = "Civility between party leaders"),
                                                   list(family = "f", name = "political trust", description = "Trust in politicians"),
                                                   list(family = "f", name = "partisan media use", description = "Time spent with partisan media")))), file.path(o, "predictor_clusters.json"), auto_unbox = TRUE)
  write.csv(data.frame(paperId = c("C1", "C2"), key = c("E1", "E2"), cluster = c("elite civility", "political trust"), predictor = c("elite civility", "political trust"),
                       predictor_as_studied = c("leaders embracing", "trust in parties"), cluster_result = "decreases"), file.path(o, "explanation_findings.csv"), row.names = FALSE)
  # 'partisan media use' raises the outcome in 4 studies and no study of step 6 is about it: a candidate for a possible mediator.
  write.csv(data.frame(cluster = c("elite civility", "political trust", "partisan media use"), studies = c(1, 3, 4), inc = c(0, 0, 4), dec = c(1, 3, 0), nul = 0, mix = 0, c_studies = 1,
                       verdict = c("too few studies", "confident: decreases", "confident: increases"), verdict_causal = "too few studies", family = "f", description = ""), file.path(o, "explanation_clusters.csv"), row.names = FALSE)
  r }
n_usual <- 5L; n_civil <- 0L; n_comity <- 5L; with_x1 <- TRUE; dr <- dream_root()
run("R/step4_predictor_topic.R", out = dr)
dterms <- read_json(file.path(dr, "predictor", "generated.json"), simplifyVector = TRUE)$generated$predictor_terms
check(any(grepl("PHRASE: leaders embracing", prompts, fixed = TRUE)) && identical(dterms[1], "cross-party friendship") && "leaders embracing" %in% dterms,
      "step 4: when the model's phrases find too few papers, step 3's wording of the predictor is checked and added after them")
d4 <- read_json(file.path(dr, "memory", "dreams", "step4.json"))$proposals
check(length(d4) == 1 && d4[[1]]$concept == "elite civility" && d4[[1]]$fate == "accepted", "step 4: the explanation that is the predictor is found twice, blind, and accepted")
check(cod(prompts, "X1") && read.csv(file.path(dr, "predictor", "effect_findings.csv"))$found_by[read.csv(file.path(dr, "predictor", "effect_findings.csv"))$paperId == "X1"][1] == "dream",
      "step 6: the reading list codes a study no phrase found, marked as found by a dream")
d6 <- read_json(file.path(dr, "memory", "dreams", "step6.json"))
check(d6$topup$added >= 1 && d6$topup$testing >= 1 && d6$topup$added <= 30 && any(vapply(d6$proposals, function(p) p$type == "same_variable" && p$fate == "accepted", TRUE)),
      "step 6: the yield of the reading list is counted, and the effect that is an explanation of step 3 is matched")
run("R/step7_link.R", out = dr)
r7 <- readLines(file.path(dr, "link", "report.md"))
check(any(r7 == "## Indirect paths (from the run's memory)") && any(grepl("| political trust | increases (5 studies) | decreases (3 studies) | more of the predictor, less of the outcome", r7, fixed = TRUE)),
      "step 7: an indirect path through political trust is reported with both halves' evidence")
check(any(grepl("From the review's other parts, checked by rule", prompts, fixed = TRUE)), "step 7: the path is given to the discussion")
d7 <- read_json(file.path(dr, "memory", "dreams", "step7.json"))
med <- Filter(function(p) identical(p$type, "untested_mediator"), d7$proposals)
check(length(med) == 1 && med[[1]]$concept == "partisan media use" && med[[1]]$fate == "accepted" && med[[1]]$implied == "more of the predictor, less of the outcome" &&
      any(grepl("Possible mediator, not yet studied", readLines(file.path(dr, "memory", "wiki", "gaps.md")))),
      "step 7: an explanation of the outcome that no study of the predictor measured is proposed as a possible mediator, twice and blind, and listed as a gap")
check(file.exists(file.path(dr, "memory", "wiki", "dreams.md")) && any(grepl("Indirect path, not tested in one study", readLines(file.path(dr, "memory", "wiki", "gaps.md")))) &&
      any(grepl("political trust", readLines(file.path(dr, "memory", "wiki", "ideas.md")))), "the memory shows the dreams: the path is a gap and a research lead")
Sys.setenv(LIT_DREAM = "note"); dn <- dream_root(); run("R/step4_predictor_topic.R", out = dn)
check(file.exists(file.path(dn, "memory", "dreams", "step4.json")) && !any(grepl("PHRASE: leaders embracing", prompts, fixed = TRUE)) && !cod(prompts, "X1"),
      "LIT_DREAM=note: dreams are made and checked, but no phrase is offered and no study added")
Sys.setenv(LIT_DREAM = "0"); d0 <- dream_root(); run("R/step4_predictor_topic.R", out = d0)
check(!dir.exists(file.path(d0, "memory", "dreams")) && !any(grepl("another part of the review", prompts, fixed = TRUE)), "LIT_DREAM=0: no dream is asked for")
Sys.unsetenv("LIT_DREAM"); n_usual <- 500L; n_civil <- 300L; n_comity <- 200L; with_x1 <- FALSE

check(identical(before, tools::md5sum(list.files(d1, recursive = TRUE, full.names = TRUE))), "step 3's output is untouched")
cat(if (fails == 0) "\nAll toy checks passed.\n" else sprintf("\n%d check(s) failed.\n", fails))
quit(status = if (fails == 0) 0 else 1)
