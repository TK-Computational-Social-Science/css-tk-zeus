#' All steps in one call. Pass run_dir to resume a run (logged calls are reused).
run_zeus <- function(study, population, generators, reviewers, respondents, root = "runs", run_dir = NULL,
                     n_ideas = 10, review_replicates = 5, iterate_attempts = 3, top_k = 3, n_per_idea = 3,
                     n_personas = 600, design = "within", seed = 1, max_calls = NULL, models = NULL,
                     prompts_dir = NULL, workers = 8, literature = NULL) {
  run <- if (!is.null(run_dir)) open_run(run_dir, models, prompts_dir, max_calls, workers)
         else start_run(study, root, models = models, prompts_dir = prompts_dir, max_calls = max_calls, workers = workers,
                        literature = literature)
  message("run folder: ", run$dir)
  generate_ideas(run, generators, n = n_ideas)
  review_ideas(run, reviewers, replicates = review_replicates)
  if (iterate_attempts > 0) iterate_ideas(run, generators[1], reviewers, replicates = review_replicates,
                                          max_attempts = iterate_attempts)
  generate_treatments(run, generators[1], top_k = top_k, n_per_idea = n_per_idea)
  review_treatments(run, reviewers, replicates = review_replicates)
  select_design(run)
  sample_personas(run, population, n = n_personas, seed = seed)
  simulate_responses(run, respondents, design = design, seed = seed)
  analyze(run)
  plot_results(run)
  invisible(run)
}
