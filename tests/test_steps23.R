# test_steps23.R -- toy diagnostic for steps 2 and 3 (seconds; no network, no model).
#
#   Rscript tests/test_steps23.R
#
# Runs the real step 2 and step 3 scripts in a temporary folder on a made-up step 1 result,
# with stand-ins for Semantic Scholar and the language model that record every request.
# Checks that steps 2 and 3 do not repeat what step 1 does (searching for the concept,
# coding studies it has coded), that their reports are complete, and that the tiers read what they should.

args_all <- commandArgs(trailingOnly = FALSE)
this <- sub("^--file=", "", args_all[grepl("^--file=", args_all)])
if (length(this)) setwd(dirname(dirname(normalizePath(this))))
tmp <- tempfile("toy_"); d1 <- file.path(tmp, "step1_concept")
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
  paper("N1", "Cross-party friendship and affective polarisation", "Panel data on cross-party friendship between politicians and affective polarisation of voters."),
  paper("P1", "Elite civility and political trust", "An experiment shows that elite civility increases political trust among voters of both parties."),
  paper("A1", "Elite civility and social distance", "An experiment shows elite civility reduces social distance between voters of different parties."),
  paper("M1", "Extended contact theory", "Vicarious contact improves attitudes between groups of voters and parties."))
finding <- function(lab, as, fin, ev, res) list(predictor_as_studied = as, finding = fin, predictor = lab, evidence = ev, result = res)
coded <- list(
  C1 = list(paperId = "C1", role = "outcome", design = "survey experiment", context = "US", future_directions = list(),
            explanations = list(finding("elite civility", "leaders embracing", "STEP1 FINDING lowers it", "causal: randomized", "decreases"))),
  C2 = list(paperId = "C2", role = "outcome", design = "panel/longitudinal", context = "US", future_directions = list(),
            explanations = list(finding("social media use", "hours online", "raises it", "correlational: longitudinal", "increases"))),
  C3 = list(paperId = "C3", role = "predictor_only", design = "cross-sectional observational", context = "", future_directions = list(), explanations = list()))
write_json(list(coded = coded), file.path(d1, "explanations_coded.json"), auto_unbox = TRUE)
write.csv(mutate(filter(lit, paperId %in% c("C1", "C2", "C3")), found_by = "core"), file.path(d1, "all_papers.csv"), row.names = FALSE)
write.csv(mutate(filter(lit, paperId == "N1"), found_by = "explanations"), file.path(d1, "search_cache", "explanations.csv"), row.names = FALSE)
write.csv(data.frame(paperId = c("C1", "C2"), key = c("E1", "E2")), file.path(d1, "explanation_findings.csv"), row.names = FALSE)
write_json(list(step = 1, created = "toy", inputs = list(concept = "affective polarization", definition = "Dislike of supporters of other parties.",
  survey_item = list(question = "I dislike them.", response_options = data.frame(label = c("No", "Yes"), score = 1:2))),
  names_all = I("affective polarization"),
  explanations = list(files = list(findings = "explanation_findings.csv", coded = "explanations_coded.json")),
  files = list(papers = "all_papers.csv")), file.path(d1, "result.json"), auto_unbox = TRUE)
before <- tools::md5sum(list.files(d1, recursive = TRUE, full.names = TRUE))

# ---- Stand-ins that record requests
searches <- character(); prompts <- character(); ft_calls <- list(); counts <- character(); n_usual <- 500L
install_stubs <- function() {
  g <- globalenv()
  g$search_bulk <- function(query, ...) {
    searches <<- c(searches, query)
    filter(lit, paperId %in% if (grepl("social distance", query)) "A1" else if (grepl("extended contact", query)) "M1" else c("C1", "P1", "A1")) }
  g$search_count <- function(query) { counts <<- c(counts, query); if (grepl("elite comity", query)) 200L else if (grepl("cross-party friendship", query)) n_usual else 0L }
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
    have <- d$paperId %in% c("C1", "A1", if (pdf) "N1")
    for (i in which(have)) writeLines(c("# source: toy", rep(paste("Body of", d$paperId[i], strrep("x", 80)), 600)), ft_file(d$paperId[i], ".txt"))
    tibble(paperId = d$paperId, ft_source = ifelse(have, "toy", NA), ft_path = ifelse(have, ft_file(d$paperId, ".txt"), NA_character_))
  }
  g$Sys.sleep <- function(...) NULL
  real <- g$.real_llm_json
  g$llm_json <- function(prompt, schema, ...) {
    prompts <<- c(prompts, prompt)
    p <- names(schema$properties)
    if ("predictor_definition" %in% p) return(list(predictor = "elite civility", predictor_definition = "Visible civility between leaders of opposing parties.",
      predictor_terms = c("elite civility", "cross-party friendship"), predictor_markers = c("civilit*", "embrac*"), mechanism_terms = c("extended contact", "vicarious contact"),
      mechanism_context = c("group*", "part*"), opposite_terms = "elite incivility", domain_words = c("voter*", "part*"), free_text_fields = "Political Science"))
    if (identical(p, "predictor_terms")) return(list(predictor_terms = c("Elite Comity", "cross-party friendship", "affective polarization cues")))
    if ("adjacent_outcome_terms" %in% p) return(list(adjacent_outcome_terms = c("social distance", "political trust"), snippet_queries = c("q1", "q2")))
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
  e$source <- function(f, ...) { base::source(f); install_stubs() }        # libraries load as usual, then the stand-ins
  err <- tryCatch({ suppressMessages(base::source(file, local = e)); NULL }, error = function(x) conditionMessage(x))
  check(is.null(err), paste0(basename(file), " runs to the end (", tier, ") ", if (length(err)) paste0("(", err, ")") else ""))
}
concept <- "affective polari"

cat("Step 2\n")
run("R/step2_predictor.R")
p2 <- read.csv(file.path(tmp, "step2_predictor", "all_papers.csv"))
check(!any(grepl(concept, searches, ignore.case = TRUE)), "no search uses the concept's name")
check(!any(c("C1", "C2", "C3", "N1") %in% p2$paperId) && all(c("P1", "M1") %in% p2$paperId), "studies of the concept are left to step 1, the others kept")
rep2 <- readLines(file.path(tmp, "step2_predictor", "report.md"))
check(sum(grepl("^## [0-9]+\\. ", rep2)) == 10, "report has its 10 sections")
check(!any(grepl("Social media and affective", rep2)), "step 1's classics are not listed again")
run("R/step2_predictor.R")
check(!length(searches) && !length(prompts) && identical(rep2, readLines(file.path(tmp, "step2_predictor", "report.md"))), "a rerun repeats no search and gives the same report")

n_usual <- 5L; few <- file.path(tempfile("toyfew_")); dir.create(few); file.copy(d1, few, recursive = TRUE)
run("R/step2_predictor.R", out = few)
gen2 <- read_json(file.path(few, "step2_predictor", "generated.json"), simplifyVector = TRUE)$generated
check(any(grepl("match only 5 papers", prompts)) && identical(gen2$predictor_terms, c("cross-party friendship", "elite comity")), "terms that match few papers are put to the model again")
check(!any(grepl("affective", gen2$predictor_terms)), "new terms never name the concept")
counts <- character(); run("R/step2_predictor.R", out = few); check(!length(prompts) && !length(counts), "kept terms are not checked again")
n_usual <- 500L

cat("Step 3\n")
run("R/step3_link.R")
check(length(searches) == 1 && !any(grepl(concept, searches, ignore.case = TRUE)), sprintf("only the adjacent-outcome search is made (%d search), not one for the concept", length(searches)))
full <- prompts[grepl("predictor_as_studied, outcome_as_studied", prompts)]; comp <- prompts[grepl("already coded", prompts)]
asked <- function(x, id) any(grepl(paste0("paperId: ", id, "\n"), x, fixed = TRUE))
check(!asked(full, "C1") && !asked(full, "C2"), "studies coded in step 1 are not coded again")
check(asked(comp, "C1") && any(grepl("STEP1 FINDING", comp)), "they are compared using step 1's findings")
check(!asked(c(full, comp), "C3"), "studies step 1 found to be about the concept's effects are skipped")
check(asked(full, "N1") && asked(full, "A1"), "studies step 1 did not code, and new finds, are coded here")
st <- read.csv(file.path(tmp, "step3_link", "coded_studies.csv"))
c1 <- st[st$paperId == "C1", ]
check(nrow(c1) == 1 && c1$direction == "reduces outcome" && c1$causal_identification == "randomized" && c1$step1_key == "E1", "direction, design and key carry over from step 1")
rep3 <- readLines(file.path(tmp, "step3_link", "report.md"))
check(all(c("## Discussion", "## Causal and experimental studies", "## References") %in% rep3), "report is complete")
run("R/step3_link.R")
check(!length(searches) && !length(prompts), "a rerun repeats no search and no model request")

check(!length(ft_calls), "the fast tier reads no full texts")

cat("Step 3, middle and slow tiers\n")
d3 <- file.path(tmp, "step3_link")
abstract_files <- function() tools::md5sum(file.path(d3, c("compared_papers.json", "coded_papers.json", "searches.csv")))
fast_files <- abstract_files(); fast_table <- readLines(file.path(d3, "coded_studies.csv"))
full_of <- function(id) { x <- prompts[grepl(paste0("paperId: ", id, "\n"), prompts, fixed = TRUE) & grepl("Full text (shortened)", prompts, fixed = TRUE)]; x }
run("R/step3_link.R", "middle")
check(length(ft_calls) == 1 && !ft_calls[[1]]$pdf && setequal(ft_calls[[1]]$ids, c("C1", "C2", "N1", "A1")), "middle asks the databases for the relevant studies, no PDFs")
check(!any(grepl("predictor_as_studied, outcome_as_studied", full_of("C1"))) && any(grepl("already coded", full_of("C1"))) && any(grepl("STEP1 FINDING", full_of("C1"))), "a study coded in step 1 is compared again, not coded again")
check(any(grepl("predictor_as_studied, outcome_as_studied", full_of("A1"))) && !length(full_of("N1")), "a study coded in step 3 is coded again; one without a text is not")
check(length(prompts) > 0 && all(nchar(prompts) < 45000) && nchar(full_of("A1")[1]) > 7000, "the texts are shortened")
check(!length(searches), "a higher tier searches nothing again")
rep3 <- readLines(file.path(d3, "report.md")); st <- read.csv(file.path(d3, "coded_studies.csv"))
check(any(grepl("Tier: **middle**", rep3, fixed = TRUE)) && any(grepl("Run step 1 with --tier middle", rep3)), "the report names the tier, and says step 1 ran in a lower one")
check(setequal(st$paperId[st$read_from == "full text"], c("C1", "A1")) && any(grepl(" † \\| ", rep3)), "studies read in full text are marked")
run("R/step3_link.R", "middle"); check(!length(prompts), "a rerun asks nothing")
run("R/step3_link.R", "slow")
check(ft_calls[[1]]$pdf && length(full_of("N1")) == 1, "slow also reads the PDFs")
check(length(full_of("A1")) == 1 && nchar(full_of("A1")) > 35000 && !any(grepl("paperId: N1", full_of("A1"))), "slow reads longer texts, one study per request")
slow_table <- readLines(file.path(d3, "coded_studies.csv"))
run("R/step3_link.R", "middle"); check(!length(prompts), "middle after slow keeps the longer readings")
run("R/step3_link.R", "fast")
check(all(grepl("Write the discussion in Markdown", prompts)) && identical(fast_files, abstract_files()) && identical(fast_table, readLines(file.path(d3, "coded_studies.csv"))), "fast after slow only writes the discussion again and gives the fast result")

cat("Step 3, many studies\n")
big <- tempfile("toybig_"); dir.create(big); file.copy(tmp, big, recursive = TRUE); big <- file.path(big, basename(tmp)); b1 <- file.path(big, "step1_concept")
unlink(file.path(big, "step3_link"), recursive = TRUE)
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
size <- function(tier) { run("R/step3_link.R", tier, big); x <- read.csv(file.path(big, "step3_link", "coded_studies.csv"))
  c(all = nrow(x), step1 = sum(grepl("^step1", x$found_by)), uncoded = sum(x$paperId %in% many$paperId[601:800])) }
f <- size("fast"); check(f[["step1"]] == 100 && f[["all"]] <= 150, sprintf("fast: 100 studies from step 1 (%d in all)", f[["all"]]))
m <- size("middle"); check(m[["step1"]] == 350 && m[["all"]] <= 500 && m[["uncoded"]] <= 100, sprintf("middle: 350 from step 1 (%d in all, %d not coded there)", m[["all"]], m[["uncoded"]]))
dis <- prompts[grepl("Write the discussion in Markdown", prompts)]
check(length(dis) == 1 && lengths(regmatches(dis, gregexpr("\n\\[S[0-9]+\\]", dis))) == 200 && any(grepl("more are only in the tables", readLines(file.path(big, "step3_link", "report.md")))), "the discussion gets 200 studies and says so")
s <- size("slow"); check(s[["step1"]] >= 700 && s[["uncoded"]] == 100, sprintf("slow: all %d from step 1, but only 100 that step 1 has not coded", s[["step1"]]))
check(any(grepl("FROM THE FULL TEXT", readLines(file.path(big, "step3_link", "coded_studies.csv")))), "step 1's full-text coding is used when it has one")
check(!any(grepl("Run step 1 with", readLines(file.path(big, "step3_link", "report.md")))), "no note about step 1's tier when it ran in the same one")

check(identical(before, tools::md5sum(list.files(d1, recursive = TRUE, full.names = TRUE))), "step 1's output is untouched")
cat(if (fails == 0) "\nAll toy checks passed.\n" else sprintf("\n%d check(s) failed.\n", fails))
quit(status = if (fails == 0) 0 else 1)
