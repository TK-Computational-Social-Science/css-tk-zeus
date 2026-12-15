# Zeus end to end in R, step by step.
#   Rscript examples/run_r.R          # offline with mock models (fake answers)
#   Rscript examples/run_r.R --tk     # the TK's own models through Bifrost (VPN + key in .env)
#   Rscript examples/run_r.R --real   # cloud models: keys in .env, model names in models.yaml
# Install once:  install.packages(c("jsonlite","yaml","digest","httr","ggplot2"))
#                remotes::install_github("TK-Computational-Social-Science/css-tk-zeus", subdir = "r")
# Resume a run:  run <- open_run("runs/<folder>")   (logged calls are reused for free)
library(zeus)

args <- commandArgs(trailingOnly = FALSE)
here <- dirname(normalizePath(sub("^--file=", "", grep("^--file=", args, value = TRUE)[1])))
real <- "--real" %in% args
tk <- "--tk" %in% args

if (tk) {     # the TK models; run examples/check_setup.R first
  generators <- c("tk-qwen", "tk-mistral"); reviewers <- c("tk-mistral", "tk-gemma"); respondents <- "tk-mistral"
} else if (real) {   # edit to the models you have keys for
  generators <- c("gemini-flash", "gpt-oss-120b"); reviewers <- c("gemini-pro", "gpt-oss-20b"); respondents <- "gpt-oss-20b"
} else {
  generators <- c("mock-a", "mock-b"); reviewers <- c("mock-b", "mock-c"); respondents <- "mock-c"
}

run <- start_run(file.path(here, "phoneless_schools", "study.yaml"), root = "runs",
                 models = file.path(here, "..", "models.yaml"), max_calls = 20000)
print(run)

generate_ideas(run, models = generators, n = 10)                       # 1. ideas
review_ideas(run, reviewers = reviewers, replicates = 5)               # 2. peer review + ranking
iterate_ideas(run, model = generators[1], reviewers = reviewers,       # 2b. learn from feedback
              replicates = 5, max_attempts = 3)
generate_treatments(run, model = generators[1], top_k = 3, n_per_idea = 3)  # 3. treatments
review_treatments(run, reviewers = reviewers, replicates = 5)          # 4. treatment review
select_design(run)                                                     # 4b. best/worst/placebo/control

# 5. silicon sample. Replace the file with the census-based population once it is chosen.
population <- load_population(file.path(here, "population_synthetic_us.csv"))
sample_personas(run, population, n = 600, seed = 1)
check_room(run, models = respondents)                                  # 5a. room to move (calls reused)
simulate_responses(run, models = respondents, design = "within")

analyze(run)                                                           # 6. statistics
plot_results(run)                                                      #    figures
