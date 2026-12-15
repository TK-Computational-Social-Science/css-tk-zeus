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
  expect_equal(nrow(read_table(run, "responses.csv")), 40 * nrow(d))
  expect_equal(nrow(an), nrow(d) - 1)
  expect_true(all(an$effect_toward_goal == -an$diff))   # reverse coded, goal increase
  expect_true(all(c("room_to_move", "h1_scale", "bf", "bf_conclusion", "rr_low", "rr_high", "bf_idea") %in% names(an)))
  expect_true(all(an$h1_scale == an$room_to_move / 2) && all(!is.na(an$bf)))
  expect_true(all(an$bf_conclusion %in% c("H1", "H0", "insensitive")))
  ideas <- read_table(run, "ideas.csv")
  expect_true(all(!is.na(ideas$predicted_effect)) && all(!is.na(ideas$max_effect)))
  expect_true("testability" %in% names(read_table(run, "idea_reviews.csv")))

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

# Shared with python/tests/test_stats.py: examples worked in Dienes (2019).
test_that("Bayes factors reproduce Dienes (2019)", {
  ex <- rbind(c(-0.05, 0.11, 0.58, 0.13), c(114, 21, 56, 2.86e5), c(0.59, 0.26, 1.25, 4.74),
              c(0.03, 0.02, 0.17, 0.66), c(-5.7, 7.4, 8.5, 0.43), c(2, 7.8, 5, 0.94))
  for (i in seq_len(nrow(ex)))
    expect_equal(exp(zeus:::log_bf_half_normal(ex[i, 1], ex[i, 2], ex[i, 3])), ex[i, 4], tolerance = 0.05)
  rr <- zeus:::robustness_region(0.59, 0.26, 1.25, 2.5)
  expect_true(rr[1] >= 0.15 && rr[1] <= 0.18 && rr[2] >= 2.1 && rr[2] <= 2.2)
  expect_equal(zeus:::robustness_region(-0.05, 0.11, 0.58, 1.15)[2], Inf)
  expect_equal(zeus:::bf_conclusion(zeus:::log_bf_half_normal(2, 7.8, 5)), "insensitive")
  expect_equal(zeus:::room_to_move(1.6, -1, 4), 0.6)
})

test_that("the room check reuses its calls in the full sample", {
  skip_if_not(file.exists(study_path), "repository files not found")
  tmp <- tempfile(); dir.create(tmp)
  run <- start_run(study_path, root = tmp, run_id = "room", models = models_path, workers = 1)
  zeus:::write_table(run, "design.csv", data.frame(arm_id = c("t1", "control"), role = c("best", "control"),
    idea_id = c("i1", NA), text = c("Some treatment text.", ""), stringsAsFactors = FALSE))
  suppressMessages({
    sample_personas(run, load_population(pop_path), n = 30)
    rc <- check_room(run, "mock-c", n = 10)
    simulate_responses(run, "mock-c")
  })
  expect_equal(nrow(rc), 1); expect_equal(rc$n_pilot, 10)
  expect_equal(run$new_calls, 60 - 10 + 10)   # 10 pilot calls, then 50 new ones
})
