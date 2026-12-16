# test_offline.R -- check the workflow's code without any server or model.
#
#   Rscript tests/test_offline.R
#
# 1. Unit checks of pieces that broke before (combining parallel answers, reshaping model
#    answers, clustering, mock answers that echo study ids).
# 2. A complete step 1 (fast tier) on 15 studies with mock model answers (LLM_MOCK=1) and
#    no network (OFFLINE=1), in a temporary folder, reusing the saved searches in
#    output/step1_concept/search_cache. It must produce a report with all sections.
# Runs in about a minute. Nothing in output/ is changed.

args_all <- commandArgs(trailingOnly = FALSE)
this <- sub("^--file=", "", args_all[grepl("^--file=", args_all)])
if (length(this)) setwd(dirname(dirname(normalizePath(this))))
Sys.setenv(LLM_MOCK = "1", OFFLINE = "1")
suppressMessages({ source("R/semantic_scholar_lit_review.R"); source("R/llm.R"); source("R/clustering.R") })
fails <- 0
check <- function(ok, what) { cat(if (isTRUE(ok)) "  OK    " else "  FAIL  ", what, "\n", sep = ""); if (!isTRUE(ok)) fails <<- fails + 1 }

cat("1. Unit checks\n")
x <- setNames(list(tibble(a = letters[1:40]), NULL, tibble(a = letters[1:11])), c("1", "2", "13"))
check(nrow(bind_rows(tibble(a = character()), unname(x))) == 51, "parallel answers (a named list with gaps) combine into rows")
df_rows <- function(df) if (!is.data.frame(df) || !nrow(df)) list() else
  lapply(seq_len(nrow(df)), function(i) lapply(df, function(col) if (is.list(col)) col[[i]] else col[i]))
r <- df_rows(data.frame(id = c("a", "b"), n = 1:2))
check(length(r) == 2 && r[[2]]$id == "b", "model answers reshape into one list per study")
lab <- c("exposure to partisan media", "partisan media use", "partisan news exposure", "cross-party contact",
         "interparty contact", "positive cross-party contact", "economic inequality", "income inequality")
cl <- cluster_texts(lab, per_cluster = 3)
check(length(cl$cluster) == length(lab) && cl$cluster[1] == cl$cluster[2] && cl$cluster[4] == cl$cluster[5],
      sprintf("clustering groups similar labels (%s)", cl$method))
m <- llm_json("paperId: P1\nx\npaperId: P2\ny", obj_schema(list(papers = list(type = "array",
       items = obj_schema(list(paperId = list(type = "string"), role = list(type = "string", enum = list("outcome", "other"))))))))
check(identical(as.character(m$papers$paperId), c("P1", "P2")), "mock answers echo the study ids asked about")

source("R/studies.R")
check(all(has_name(c("Affective Polarisation in Europe", "outparty animosity", "out\u2013party animosity"), c("affective polarization", "out-party animosity"))) &&
      !has_name("polarization of light", "affective polarization"), "names match British spelling and hyphen variants")
ab <- paste("participants either reduced their exposure to online political articles during several weeks or greatly increased",
            "consumption while surveys measured knowledge attitudes wellbeing partisan feelings across three different countries")
d <- tibble(paperId = c("a", "b", "c", "d"), title = c("Null effects of news exposure", "Correction: Null effects of news exposure",
            "A causal test of a news vacation", "Something else entirely"), abstract = c(ab, ab, ab, "Short unrelated text about voting rules"),
            doi = c("10.1057/x", "10.1057/y", "10.21203/rs.3.rs-1/v1", "10.1/z"), venue = "", citations = c(5, 9, 50, 1))
u <- dedupe_studies(d)
check(identical(u$paperId, c("a", "d")) && u$n_versions[1] == 3, "article, correction and preprint merge into the article")
ty <- study_type(c("A systematic review of media effects", "Survey experiment on contact", "Trends in Europe", "An overview of my data"),
                 c("", "We randomized", "Panel data. The manuscript passed peer review.", ""))
check(identical(ty, c("review", "experiment", "other", "review")), "study types: 'peer review' alone is not a review")
pk <- pick_by_shares(tibble(paperId = as.character(1:100), citations = 100:1), rep(c("experiment", "other"), c(90, 10)), 20,
                     c(review = .2, experiment = .4, other = .4))
check(nrow(pk) == 20 && sum(as.integer(pk$paperId) > 90) == 8, "shares hold when one type dominates; empty shares are refilled")
al <- list(role = c("outcome", "not_about_concept"), design = c("survey experiment", "unclear"), evidence = c("causal: randomized", "unclear"),
           result = c("increases", "null", "not reported"))
ex <- function(lab, res = "increases", fin = "More hostility") list(predictor = lab, predictor_as_studied = "x", finding = fin, evidence = "unclear", result = res)
pc <- list(role = "outcome", design = "unclear", explanations = list(ex("correlational"), ex("partisan media use"), ex("family ties", "null", "Tested; abstract reports no results")))
check(length(coding_problems(pc, al)) == 2, "checks catch an empty label and a 'null' without a result")
cc <- clean_coding(pc, al)
check(length(cc$explanations) == 2 && cc$explanations[[2]]$result == "not reported" && !length(coding_problems(cc, al)), "what still fails is taken out or corrected")

# The search cache, with the functions as step 1 defines them
L <- readLines("R/step1_concept.R"); eval(parse(text = L[grep("^read_cached <- ", L):(grep("^# ---- 1. Core literature", L) - 1)]))
cache_dir <- tempfile(); dir.create(cache_dir); n_calls <- 0
search <- function(x) { n_calls <<- n_calls + 1; x }
r1 <- cached("down", search(tibble()), complete = function() FALSE)
r2 <- cached("down", search(tibble(paperId = "p")))
r3 <- cached("down", search(tibble(paperId = "q")))
check(nrow(r1) == 0 && r2$paperId == "p" && r3$paperId == "p" && n_calls == 2, "a failed search is not saved, a complete one is reused")

cat("2. Step 1, fast tier, 15 studies, mock model, no network\n")
src <- "output/step1_concept"
if (!file.exists(file.path(src, "search_cache", "meta.json")) || !file.exists(file.path(src, "generated.json"))) {
  check(FALSE, "needs saved searches: run step 1 once first (output/step1_concept/search_cache)")
} else {
  tmp <- file.path(tempdir(), "offline_test"); unlink(tmp, recursive = TRUE)
  dir.create(file.path(tmp, "step1_concept"), recursive = TRUE)
  file.copy(file.path(src, "generated.json"), file.path(tmp, "step1_concept"))
  file.copy(file.path(src, "search_cache"), file.path(tmp, "step1_concept"), recursive = TRUE)
  log <- file.path(tmp, "run.log")
  status <- system2("Rscript", c("run_workflow.R", "1", "--tier", "fast"), stdout = log, stderr = log,
                    env = c(paste0("LIT_OUTPUT=", tmp), "EXPL_LIMIT=15", "LLM_MOCK=1", "OFFLINE=1"))
  check(status == 0, "step 1 runs to the end")
  rep <- file.path(tmp, "step1_concept", "report.md")
  sections <- if (file.exists(rep)) sum(grepl("^## (1[0-6]|[1-9])\\. ", readLines(rep))) else 0
  check(sections == 16, sprintf("report has all 16 sections (found %d)", sections))
  check(file.exists(file.path(tmp, "step1_concept", "explanation_clusters.csv")), "cluster table written")
  if (status != 0) cat(tail(readLines(log), 15), sep = "\n")

  # A changed concept: the old results are moved aside, and none of the old searches is reused
  # (the run then stops, as there is no network).
  inp2 <- jsonlite::read_json("inputs/step1_concept.json"); inp2$concept <- "social trust"
  f2 <- file.path(tmp, "other.json"); jsonlite::write_json(inp2, f2, auto_unbox = TRUE)
  suppressWarnings(system2("Rscript", c("run_workflow.R", "1"), stdout = log, stderr = log,
                           env = c(paste0("LIT_OUTPUT=", tmp), paste0("LIT_INPUT=", f2), "LLM_MOCK=1", "OFFLINE=1")))
  check(length(list.files(file.path(tmp, "archive"), "report.md", recursive = TRUE)) == 1 &&
        !length(list.files(file.path(tmp, "step1_concept", "search_cache"), "csv$")), "a new concept archives the old results and reuses none of its searches")
}
cat(if (fails == 0) "\nAll offline checks passed.\n" else sprintf("\n%d check(s) failed.\n", fails))
quit(status = if (fails == 0) 0 else 1)
