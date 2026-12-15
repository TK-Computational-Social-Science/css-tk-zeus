# The memory map: a store of checked literature that modules read from and write to.
# The expected answers are in examples/literature_review/parity.json (section "memory"), written
# by the Python package: both languages must give them.
mm_root <- normalizePath(file.path(testthat::test_path(), "..", "..", ".."), mustWork = FALSE)
if (!file.exists(file.path(mm_root, "models.yaml"))) mm_root <- Sys.getenv("ZEUS_REPO", mm_root)
mm_parity <- jsonlite::fromJSON(file.path(mm_root, "examples", "literature_review", "parity.json"),
                                simplifyVector = FALSE)$memory
a_map <- function() {
  d <- file.path(tempdir(), paste0("mm_", as.integer(runif(1, 1, 1e9))))
  dir.create(d)
  file.copy(file.path(mm_root, "examples", "literature_review", "map_excerpt"), d, recursive = TRUE)
  file.path(d, "map_excerpt")
}

test_that("the store gives the answers shared with Python", {
  m <- a_map(); e <- mm_parity$expect
  added <- add_evidence(m, mm_parity$rows, source = "parity")
  expect_equal(added$added, as.character(unlist(e$added)))
  expect_equal(vapply(added$skipped, function(x) x$title, ""), as.character(unlist(e$skipped)))
  expect_length(add_evidence(m, mm_parity$rows, source = "parity")$added, 0)
  for (n in mm_parity$notes) do.call(remember, c(list(m, n$kind, n$text, n$source), n$fields))
  found <- find_evidence(m, question = mm_parity$query, max_rows = 5)
  expect_equal(found$ref, as.character(unlist(e$found)))
  expect_equal(found$score, as.numeric(unlist(e$found_scores)), tolerance = 1e-9)
  hits <- recall(m, mm_parity$query)
  expect_equal(hits$id, as.character(unlist(e$recall)))
  expect_equal(hits$score, as.numeric(unlist(e$recall_scores)), tolerance = 1e-9)
  expect_equal(recall(m, kind = "idea")$id, as.character(unlist(e$newest_ideas)))
  expect_equal(recall(m, kind = "idea", grade = 0)$id, as.character(unlist(e$bad_ideas)))
  which <- which_map(m, question = mm_parity$query)
  expect_equal(which[c("map", "coverage", "covered")], e$which)
  expect_length(load_memory_map(m)$evidence, e$papers_after)
})

test_that("added papers are appended and the built map is not rewritten", {
  m <- a_map()
  before <- tools::md5sum(file.path(m, "evidence.json"))
  out <- add_evidence(m, list(title = "A new paper", finding = "It found something.", claims = "C1"), source = "t")
  expect_equal(out$added, "E349")
  expect_length(out$skipped, 0)
  expect_equal(tools::md5sum(file.path(m, "evidence.json")), before)
  line <- jsonlite::fromJSON(readLines(file.path(m, "added.jsonl")), simplifyVector = FALSE)
  expect_equal(line$ref, "E349"); expect_equal(line$role, "background"); expect_equal(line$claims, list("C1"))
  expect_equal(line$added_by, "t")
  expect_false(dir.exists(file.path(m, ".lock")))
  expect_true("E349" %in% find_evidence(m, question = "a new paper found something")$ref)
})

test_that("rows that cannot be used are refused and nothing is written", {
  m <- a_map(); good <- list(title = "Good", finding = "Fine.")
  for (bad in list(list(title = "No finding"), list(title = "Bad claim", finding = "x", claims = list("C99")),
                   list(title = "Bad role", finding = "x", role = "proves")))
    expect_error(add_evidence(m, list(good, bad), source = "t"))
  expect_false(file.exists(file.path(m, "added.jsonl")))
  expect_false(dir.exists(file.path(m, ".lock")))
  expect_error(add_evidence(m, good, source = " "))
  expect_error(add_evidence(dirname(m), good, source = "t"))
})

test_that("notes are remembered and recalled", {
  m <- a_map()
  expect_equal(nrow(recall(m)), 0)
  n1 <- remember(m, "idea", "Correct misperceptions of the other side.", "idea_review", grade = 2, refs = "E184")
  n2 <- remember(m, "result", "No effect of the cephalopod text.", "analysis", study_id = "ap")
  expect_equal(c(n1$id, n2$id), c("N1", "N2"))
  expect_equal(n1$refs, list("E184"))
  newest <- recall(m)
  expect_equal(newest$id, c("N2", "N1")); expect_true(all(is.na(newest$score)))
  hits <- recall(m, list(title = "Correcting misperceptions"))
  expect_equal(hits$id, "N1")
  expect_equal(hits$fields[[1]], list(grade = 2L, refs = list("E184")))
  expect_equal(recall(m, kind = c("result"), study_id = "ap")$id, "N2")
  expect_equal(nrow(recall(m, kind = "result", study_id = "other")), 0)
  expect_error(remember(m, "Idea!", "t", "s")); expect_error(remember(m, "idea", " ", "s"))
  expect_error(remember(m, "idea", "t", "")); expect_error(remember(m, "idea", "t", "s", id = "N9"))
  expect_error(remember(m, "idea", "t", "s", refs = "E99999"))
  expect_length(readLines(file.path(m, "notes.jsonl")), 2)
})

test_that("a note written by Python is read the same, and the other way round", {
  m <- a_map()
  cat('{"id": "N1", "kind": "idea", "time": "2026-12-15T10:00:00Z", "source": "python", "text": "Café talks with the other side", "grade": 1, "refs": ["E184"]}\n',
      file = file.path(m, "notes.jsonl"))
  n <- remember(m, "idea", "A second idea", "r")
  expect_equal(n$id, "N2")
  got <- recall(m, "talks with the other side")
  expect_equal(got$id, "N1"); expect_equal(got$fields[[1]]$grade, 1L)
})

test_that("which_map chooses the map that covers the topic", {
  expect_equal(which_map(dirname(a_map()), question = "How do carbon taxes affect household energy use?")$covered, "not covered")
  w <- which_map(file.path(mm_root, "memory_maps"),
                 study = file.path(mm_root, "examples", "affective_polarization", "study.yaml"))
  expect_equal(c(w$map, w$covered), c("polarization_affect", "covered"))
})
