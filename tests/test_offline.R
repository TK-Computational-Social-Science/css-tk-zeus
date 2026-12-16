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
}
cat(if (fails == 0) "\nAll offline checks passed.\n" else sprintf("\n%d check(s) failed.\n", fails))
quit(status = if (fails == 0) 0 else 1)
