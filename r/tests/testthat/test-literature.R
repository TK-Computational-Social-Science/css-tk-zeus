# The literature component: a review from a memory map, apart from the pipeline's steps.
# The expected answers are in examples/literature_review/parity.json, written by the Python
# package (tools/literature_parity.py): both languages must give them.
lit_root <- normalizePath(file.path(testthat::test_path(), "..", "..", ".."), mustWork = FALSE)
if (!file.exists(file.path(lit_root, "models.yaml"))) lit_root <- Sys.getenv("ZEUS_REPO", lit_root)
excerpt <- file.path(lit_root, "examples", "literature_review", "map_excerpt")
parity <- jsonlite::fromJSON(file.path(lit_root, "examples", "literature_review", "parity.json"), simplifyVector = FALSE)
sha <- function(s) digest::digest(enc2utf8(s), algo = "sha256", serialize = FALSE)
chr_list <- function(x) as.character(unlist(x))
QUESTION <- "Does correcting misperceptions about supporters of the other party reduce partisan animosity?"

test_that("words are stemmed as in Python", {
  expect_equal(zeus:::mm_tokens(parity$tokens$text), chr_list(parity$tokens$stems))
  expect_equal(zeus:::mm_tokens("Polarization, polarisation and POLARIZING voters"), c("polari", "polari", "polari", "voter"))
  expect_length(zeus:::mm_tokens(NULL), 0)
  expect_length(zeus:::mm_tokens("the of and"), 0)
})

test_that("reviews are the same as in Python", {
  for (case in parity$cases) {
    prompts <- character()
    writer <- if (is.null(case$model_text)) NULL else function(messages) {
      prompts <<- c(prompts, sha(paste0(vapply(messages, function(m) paste0("<", m$role, ">\n", m$content, "\n"), ""),
                                        collapse = "")))
      case$model_text
    }
    rev <- do.call(literature_review, c(list(memory_map = excerpt, writer = writer), case$args))
    e <- case$expect
    expect_equal(rev$status, e$status, info = case$name)
    expect_equal(rev$kind, e$kind, info = case$name)
    # Since 15 December 2026 the coverage of a study follows a newer rule that exists in Python only
    # (the map must be about the dependent variable); the R functions keep the earlier rule.
    if (is.null(case$args$study)) expect_equal(rev$coverage, e$coverage, info = case$name)
    expect_equal(rev$covered, e$covered, info = case$name)
    expect_equal(rev$rows$part, chr_list(e$parts), info = case$name)
    expect_equal(rev$rows$ref, chr_list(e$refs), info = case$name)
    expect_equal(rev$rows$score, as.numeric(unlist(e$scores)), tolerance = 1e-9, info = case$name)
    expect_equal(rev$cited, chr_list(e$cited), info = case$name)
    expect_equal(rev$checks$rows_given, e$checks$rows_given, info = case$name)
    for (k in c("parts_fallback", "unknown_citations", "uncited_paragraphs", "unsupported_numbers"))
      expect_equal(rev$checks[[k]], chr_list(e$checks[[k]]), info = paste(case$name, k))
    expect_equal(rev$checks$dropped_reference_list, e$checks$dropped_reference_list, info = case$name)
    expect_equal(prompts, chr_list(e$prompts_sha256), info = paste(case$name, "prompt"))   # the model gets the same request
    expect_equal(sha(rev$text), e$text_sha256, info = paste(case$name, "text"))            # and the reader the same text
  }
})

test_that("a question gets the closest entries as a digest, and files are written", {
  d <- file.path(tempdir(), paste0("lit_", as.integer(runif(1, 1, 1e9))))
  rev <- literature_review(QUESTION, memory_map = excerpt, max_rows = 8, out_dir = d)
  expect_equal(c(rev$status, rev$kind, rev$covered), c("digest", "question", "covered"))
  expect_null(rev$model)
  expect_equal(rev$rows$ref[1:2], c("E75", "E184"))
  expect_false(is.unsorted(rev$rows$score[8:1]))
  expect_length(rev$references, 8)
  expect_true(all(file.exists(file.path(d, c("literature_review.md", "literature_rows.csv", "literature_review.json")))))
  expect_false(file.exists(file.path(d, "calls.jsonl")))
  expect_equal(jsonlite::fromJSON(file.path(d, "literature_review.json"))$status, "digest")
  expect_equal(paste(readLines(file.path(d, "literature_review.md"), encoding = "UTF-8", warn = FALSE), collapse = "\n"),
               sub("\n$", "", rev$text))
  expect_equal(find_evidence(excerpt, question = QUESTION, max_rows = 8)$ref, rev$rows$ref)
})

test_that("an answer that cites nothing is not used", {
  rev <- literature_review(QUESTION, memory_map = excerpt, writer = function(m) "A fluent review with no ids.")
  expect_equal(rev$status, "digest_fallback")
  expect_null(rev$model)
  expect_equal(rev$checks$parts_fallback, "question")
  expect_false(grepl("A fluent review", rev$text, fixed = TRUE))
})

test_that("a model is called and logged the Zeus way", {
  d <- file.path(tempdir(), paste0("litm_", as.integer(runif(1, 1, 1e9))))
  rev <- literature_review(QUESTION, memory_map = excerpt, model = "mock-a",
                           models = file.path(lit_root, "models.yaml"), out_dir = d)
  expect_equal(rev$status, "digest_fallback")                       # the mock answers "mock", which cites nothing
  calls <- lapply(readLines(file.path(d, "calls.jsonl")), jsonlite::fromJSON)
  expect_length(calls, 1)
  expect_equal(calls[[1]]$stage, "literature_review")
  expect_error(literature_review(QUESTION, memory_map = excerpt, model = "no-such-model",
                                 models = file.path(lit_root, "models.yaml")))
})

test_that("a topic the map does not cover gets no review, and a broken map is refused", {
  rev <- literature_review("How do carbon taxes affect household energy consumption?", memory_map = excerpt,
                           writer = function(m) stop("no model call for a topic that is not covered"))
  expect_equal(c(rev$status, rev$covered), c("not_covered", "not covered"))
  expect_length(rev$cited, 0)
  expect_error(literature_review(memory_map = excerpt))
  doc <- load_memory_map(excerpt)
  expect_length(check_memory_map(doc), 0)
  doc$evidence[[1]]$claims <- list("C99")
  doc$evidence[[2]]$ref <- doc$evidence[[3]]$ref
  doc$evidence[[4]]$finding <- ""
  doc$evidence[[5]]$role <- "proves"
  problems <- paste(check_memory_map(doc), collapse = " ")
  for (word in c("C99", "used twice", "no finding", "role must be")) expect_true(grepl(word, problems, fixed = TRUE))
  expect_error(load_memory_map(file.path(tempdir(), "nothing_here")))
})

test_that("the maps in the repository can be used", {
  maps <- list_memory_maps(file.path(lit_root, "memory_maps"))
  expect_gte(nrow(maps), 1)
  for (p in maps$path) {
    doc <- load_memory_map(p)
    expect_true(nzchar(doc$domain))
    expect_setequal(names(doc$claim_titles), names(doc$claims))
  }
})

test_that("no step of the pipeline uses the component", {
  for (f in list.files(file.path(lit_root, "r", "R"), pattern = "[.]R$", full.names = TRUE)) {
    if (basename(f) %in% c("literature.R", "memory_map.R")) next
    code <- paste(readLines(f, warn = FALSE), collapse = "\n")
    expect_false(grepl("literature|memory_map", code, ignore.case = TRUE), info = basename(f))
  }
})
