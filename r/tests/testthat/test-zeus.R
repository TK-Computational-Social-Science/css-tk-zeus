root <- normalizePath(file.path(testthat::test_path(), "..", "..", ".."), mustWork = FALSE)
if (!file.exists(file.path(root, "models.yaml"))) root <- Sys.getenv("ZEUS_REPO", root)
study_path <- file.path(root, "examples", "phoneless_schools", "study.yaml")
pop_path <- file.path(root, "examples", "population_synthetic_us.csv")
models_path <- file.path(root, "models.yaml")
OPTS <- c("a lot", "somewhat", "a little", "not at all")

test_that("answers are parsed and never guessed", {
  expect_equal(parse_answer("2", OPTS), 2)
  expect_equal(parse_answer(" 3.\n", OPTS), 3)
  expect_equal(parse_answer('{"answer": 4}', OPTS), 4)
  expect_equal(parse_answer("<think>maybe 1 or 2</think>2", OPTS), 2)
  expect_equal(parse_answer("Somewhat", OPTS), 2)
  expect_true(is.na(parse_answer("1 or 2", OPTS)))
  expect_true(is.na(parse_answer("7", OPTS)))
  expect_true(is.na(parse_answer("2.5", OPTS)))
  expect_true(is.na(parse_answer("", OPTS)))
})

test_that("JSON is found in model text", {
  expect_equal(extract_json('Here:\n```json\n{"a": "x } y", "b": {"c": 1}}\n```'), list(a = "x } y", b = list(c = 1L)))
  expect_null(extract_json("no json"))
  expect_equal(extract_json('{bad} then {"ok": true}'), list(ok = TRUE))
})

test_that("initial ideas require a tail score and exclude stimulus design", {
  idea <- list(title = "A quiet classroom", mechanism = "Fewer interruptions build support",
               description = "Intuition: Fewer interruptions help. Plan: Explain the benefit. Ideal outcome: More support.",
               predicted_direction = "increase", typicality_prob = 0.01)
  expect_true(zeus:::valid_initial_idea(idea))
  expect_false(zeus:::valid_initial_idea(modifyList(idea, list(typicality_prob = 0.15))))
  expect_false(zeus:::valid_initial_idea(modifyList(idea, list(typicality_prob = "0.05"))))
  idea$description <- sub("Ideal outcome:", "Design: Use a teacher's voice. Ideal outcome:", idea$description)
  expect_false(zeus:::valid_initial_idea(idea))
})

test_that("statistics match t.test", {
  set.seed(1); a <- sample(1:4, 80, TRUE); b <- sample(1:4, 60, TRUE)
  w <- zeus:::welch_test(a, b); ref <- t.test(a, b)
  expect_equal(w$t, unname(ref$statistic)); expect_equal(w$p, ref$p.value)
  expect_equal(c(w$ci_low, w$ci_high), as.numeric(ref$conf.int))
  set.seed(2); a <- sample(1:4, 50, TRUE); b <- sample(1:4, 50, TRUE)
  p <- zeus:::paired_test(a - b); ref <- t.test(a, b, paired = TRUE)
  expect_equal(p$t, unname(ref$statistic)); expect_equal(p$p, ref$p.value)
  expect_true(is.na(zeus:::welch_test(rep(2, 10), rep(2, 10))$p))
})

test_that("cache key is identical to Python's", {
  msgs <- list(list(role = "system", content = "Árvíztűrő tükörfúrógép"),
               list(role = "user", content = "Question?\n1. a"))
  expect_equal(cache_key("openai", "gpt-x", 1.0, NULL, 2, msgs),
               "119c3e274e70b8cbe60e8a3088e81a193c8f5776216ca09aa197dcba9959cf5f")
})

test_that("the full pipeline runs offline and resumes for free", {
  skip_if_not(file.exists(study_path), "repository files not found")
  tmp <- tempfile(); dir.create(tmp)
  run <- start_run(study_path, root = tmp, run_id = "t", models = models_path, workers = 1)
  suppressMessages(suppressWarnings({
    generate_ideas(run, c("mock-a", "mock-b"), n = 4)
    review_ideas(run, c("mock-b", "mock-c"), replicates = 3)
    iterate_ideas(run, "mock-a", c("mock-b", "mock-c"), replicates = 3, max_attempts = 2)
    generate_treatments(run, "mock-a", top_k = 2, n_per_idea = 3)
    review_treatments(run, c("mock-b", "mock-c"), replicates = 3)
    d <- select_design(run)
    sample_personas(run, load_population(pop_path), n = 40)
    simulate_responses(run, "mock-c")
    an <- analyze(run)
    files <- plot_results(run)
  }))
  expect_true(all(file.exists(files)))
  expect_true(any(read_table(run, "ideas.csv")$round > 0))
  tr <- read_table(run, "treatment_reviews.csv")             # pairwise review with treatment_review.txt
  expect_true(all(tr$winner %in% c("A", "B", "TIE")))
  rk <- read_table(run, "treatment_ranking.csv")
  expect_true(all(tapply(rk$status == "accepted", rk$idea_id, sum) == 1))   # one winner per idea
  expect_equal(nrow(read_table(run, "responses.csv")), 40 * nrow(d))
  expect_equal(nrow(an), nrow(d) - 1)
  expect_true(all(an$effect_toward_goal == -an$diff))   # reverse coded, goal increase

  run2 <- open_run(file.path(tmp, "t"), models = models_path, workers = 1)
  suppressMessages({generate_ideas(run2, c("mock-a", "mock-b"), n = 4); simulate_responses(run2, "mock-c")})
  expect_equal(run2$new_calls, 0)

  run3 <- start_run(study_path, root = tmp, run_id = "b", models = models_path, max_calls = 3, workers = 1)
  suppressMessages(generate_ideas(run3, "mock-a", n = 3))
  expect_error(review_ideas(run3, "mock-b", replicates = 5), "budget")
})

test_that("identical personas answer independently (no shared cached answer)", {
  skip_if_not(file.exists(study_path), "repository files not found")
  tmp <- tempfile(); dir.create(tmp)
  run <- start_run(study_path, root = tmp, run_id = "dup", models = models_path, workers = 1)
  zeus:::write_table(run, "design.csv", data.frame(arm_id = c("t1", "control"), role = c("best", "control"),
    idea_id = c("i1", NA), text = c("Some treatment text.", ""), stringsAsFactors = FALSE))
  pop <- data.frame(id = sprintf("S%d", 1:30), gender = "female", age = 40, party = "Democrat", weight = 1)
  suppressMessages({sample_personas(run, pop, n = 30); simulate_responses(run, "mock-c")})
  r <- read_table(run, "responses.csv")
  expect_equal(run$new_calls, 60)
  expect_true(all(tapply(r$call_id, r$arm_id, function(x) length(unique(x))) == 30))
})

test_that("text stays UTF-8 in a C locale (cron jobs, LANG unset)", {
  old <- Sys.getlocale("LC_CTYPE")
  on.exit(Sys.setlocale("LC_CTYPE", old), add = TRUE)
  Sys.setlocale("LC_CTYPE", "C")
  txt <- "Yl\u00e4-Anttila \u2014 \u201cszia\u201d \u0151"
  bytes <- charToRaw(enc2utf8(txt))
  has_bytes <- function(path) grepl(rawToChar(bytes), rawToChar(readBin(path, "raw", file.size(path))), fixed = TRUE, useBytes = TRUE)
  tmp <- tempfile(); dir.create(tmp)
  # a study file with the text in the middle: read_yaml() stopped there and dropped the rest
  s <- yaml::yaml.load(paste(readLines(study_path, encoding = "UTF-8"), collapse = "\n"))
  s$concept_definition <- txt
  y <- file.path(tmp, "study.yaml")
  writeBin(charToRaw(enc2utf8(with_utf8_ctype(yaml::as.yaml(s)))), y)
  expect_equal(load_study(y)$concept_definition, txt)
  expect_equal(load_study(y)$goal, s$goal)
  run <- start_run(y, root = tmp, run_id = "c", models = models_path, workers = 1)
  expect_true(has_bytes(file.path(run$dir, "study.yaml")))
  expect_equal(load_study(file.path(run$dir, "study.yaml"))$concept_definition, txt)
  write_table(run, "t.csv", data.frame(text = txt, stringsAsFactors = FALSE))
  expect_true(has_bytes(file.path(run$dir, "t.csv")))
  expect_equal(read_table(run, "t.csv")$text, txt)
  log_call(run, list(cache_key = "k1", status = "ok", output = txt))
  expect_true(has_bytes(file.path(run$dir, "calls.jsonl")))
  expect_equal(get("k1", envir = open_run(run$dir, models = models_path, workers = 1)$cache)$output, txt)
  p <- file.path(tmp, "pop.csv"); writeBin(c(charToRaw("id,name\n1,"), bytes, as.raw(10L)), p)
  expect_equal(load_population(p)$name, txt)
  expect_equal(Sys.getlocale("LC_CTYPE"), "C")
})
