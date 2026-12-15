# Zeus Protocol

Automated survey experiments with language models, in **R and Python**. The input is a research
target and a survey question. From there Zeus runs the whole chain:

| step | what happens | R / Python function | writes |
|---|---|---|---|
| 0 | research input and survey question | `start_run("study.yaml")` | `study.yaml` |
| 1 | idea generation with several models | `generate_ideas()` | `ideas.csv` |
| 2 | repeated peer review of the ideas, ranking | `review_ideas()` | `idea_reviews.csv`, `idea_ranking.csv` |
| 2b | new ideas, learning from the accepted and rejected ones (with reviewer criticism) | `iterate_ideas()` | adds to the three files above |
| 3 | treatment texts for the best ideas, plus a placebo and a true control | `generate_treatments()` | `treatments.csv` |
| 4 | peer review of the treatments, ranking | `review_treatments()` | `treatment_reviews.csv`, `treatment_ranking.csv` |
| 4b | selection: best and worst treatment per idea, placebo, control | `select_design()` | `design.csv` |
| 5 | silicon sample, e.g. 600 people from a census-based population file | `load_population()`, `sample_personas()` | `personas.csv` |
| 5a | room to move: can the arms show anything at all? (a few control answers, reused later) | `check_room()` | `room_check.csv` |
| 5b | silicon respondents answer in the control and treatment groups | `simulate_responses()` | `responses.csv` |
| 6 | basic statistics: each arm vs control, t-test, Holm, CI, Cohen's d, Bayes factor | `analyze()` | `analysis.csv`, `arm_summary.csv` |
| 6b | figures | `plot_results()` | `plots/*.png` |
| all | every model call, with the exact prompt and answer | (automatic) | `calls.jsonl` |

`run_zeus()` runs all steps in one call.

**One run = one folder.** Each step reads the CSV files of the previous steps and writes its own.
The files are the same in R and Python, so you can start in Python and continue in R (or the
other way round), open any file in Excel, or edit one by hand (for example `design.csv`, to
choose the arms yourself) and continue.

Status: v0.2, 2026-12-12. Both languages run end to end with offline mock models, and each one
continues the other's runs without a single new model call and with identical statistics. Not
yet run with real models in this version. The formal contracts and validator of v0.1 are in
[`deprecated/`](deprecated/DEPRECATED.md), kept for later integration.

## Install

R (4.1 or newer):

```r
install.packages(c("jsonlite", "yaml", "digest", "httr", "ggplot2", "remotes"))
remotes::install_github("TK-Computational-Social-Science/css-tk-zeus", subdir = "r")
```

Python (3.10 or newer):

```bash
pip install "git+https://github.com/TK-Computational-Social-Science/css-tk-zeus.git#subdirectory=python"
```

From a clone: `R CMD INSTALL r` and `pip install -e python`. The repository is private: the
`install_github` / `git+https` lines need a GitHub login with access (in R a `GITHUB_PAT`); a clone
over SSH plus the "from a clone" commands is usually simpler.

## Try it offline (fake answers, no keys)

```bash
Rscript examples/run_r.R
```

```bash
python examples/run_python.py
```

Both use the models `mock-a`, `mock-b` and `mock-c`, which return well-formed random answers. The
"effects" in a mock run are noise, and the example population is synthetic (see below).

## Run with the TK's own models (Bifrost)

On the TK network or VPN, with a Bifrost virtual key (ask the Bifrost administrator):

```bash
cp .env.example .env        # then fill in BIFROST_VIRTUAL_KEY=...; BIFROST_BASE_URL is preset
python examples/check_setup.py      # or: Rscript examples/check_setup.R  -> must end with READY
```

`models.yaml` has short names for the TK models: `tk-mistral` (fast, many requests at once: good
for reviews and respondents), `tk-qwen` (Qwen 3.6 27B, for generation), `tk-gemma` (Gemma 4 26B).
`tk-deepseek` is kept for when DeepSeek is served again. Model names on the servers change; when
one is replaced:

```r
list_models("bifrost")                          # what the gateway serves right now
check_models(c("tk-mistral", "tk-deepseek"))    # are my names still served? (no cost)
generate_ideas(run, models = "bifrost:vllm/<new name>")   # any served name, no models.yaml edit
```

The documentation site's **Live models** page shows the same list, refreshed every 5 minutes.
Settings worth knowing (all in `models.yaml`, per model): `max_concurrency` (parallel requests from
your script: the institute shares each GPU), `max_tokens` (reasoning
models need 32768, or they return empty answers), `timeout` (600 s, Bifrost's own limit).

A step whose every call fails stops with the first error (wrong key, URL, model name, no VPN)
instead of continuing with nothing. Cut-off answers (`finish_reason: length`) count as failed.

## Run with other providers

1. Copy `.env.example` to `.env` next to your script and fill in the keys you have. Never put a
   key into a script: a live key was once committed in the 2025 R script.
2. Check the model names in `models.yaml` (short name -> provider + model id). Any
   OpenAI-compatible API works: OpenAI, Anthropic, Gemini, xAI, Groq, OpenRouter, Ollama, vLLM,
   Bifrost.
3. Write your own `study.yaml` (copy `examples/phoneless_schools/study.yaml`).

```r
library(zeus)
run <- start_run("study.yaml", max_calls = 6000)       # max_calls: stop before spending more
generate_ideas(run, models = c("gemini-flash", "gpt-oss-120b"), n = 10)
review_ideas(run, reviewers = c("gemini-pro", "gpt-oss-20b"), replicates = 5)
iterate_ideas(run, model = "gemini-flash", reviewers = c("gemini-pro", "gpt-oss-20b"), max_attempts = 3)
generate_treatments(run, model = "gemini-flash", top_k = 3, n_per_idea = 3)
review_treatments(run, reviewers = c("gemini-pro", "gpt-oss-20b"), replicates = 5)
select_design(run)
sample_personas(run, load_population("my_census_file.csv"), n = 600)
check_room(run, models = "gpt-oss-20b")                 # free: its calls are reused below
simulate_responses(run, models = "gpt-oss-20b", design = "within")
analyze(run)
plot_results(run)
```

Python is the same with `import zeus` and `zeus.` in front of each function
(`models=["gemini-flash", ...]`).

**Stopped or crashed?** `run <- open_run("runs/<folder>")` and run the steps again. Every answer
that is already in `calls.jsonl` is reused for free, also from the other language. Only failed
or new calls are sent.

**Cost.** With the defaults: 20 ideas x 2 reviewers x 5 = 200 review calls; 9 treatments x 2 x 5
= 90; and 600 personas x 8 arms = 4,800 respondent calls (`design = "within"`, every persona
answers in every arm, as in the 2025 script). `design = "between"` assigns each persona to one
arm: 600 calls.

## The study file

```yaml
study_id: phoneless_schools
dv_name: Support for phoneless schools
survey_question: Some elementary, middle, and high schools require ...
response_options:                 # in order; the first one gets code 1
  - I strongly support a phone-free school
  - ...
reverse_coded: yes                # yes = a higher code means LESS of the DV
concept_definition: Phoneless school policy support is ...
goal: increase                    # or decrease
treatment_words: [80, 120]
persona:                          # how a sampled person is described (optional)
  format: interview               # or list
  questions: {age: What is your age in years?, party: ...}
```

`analysis.csv` has `diff` (arm minus control, in answer codes) and `effect_toward_goal`, which
is `diff` signed by `reverse_coded` and `goal`: positive means the arm moved the DV toward the goal.

## What does an idea predict? (Dienes 2019)

A theory can only be tested if it says how large an effect it expects, in the units of the
measure, and how large the effect could be at most (Z. Dienes, 2019, "How do I know what my theory
predicts?", *Advances in Methods and Practices in Psychological Science* 2(4), 364-377). Zeus uses
the paper in three places.

**Ideas state a prediction.** Each idea gives `predicted_effect` and `max_effect` in answer-scale
points toward the goal, and `effect_reasoning`, one sentence on where the numbers come from. The
reviewers see them and rate `testability` (1-4): is there a usable, risky prediction, and is it
reasonable given the room the answers have to move?

**Room to move, before the sample.** The control group's mean can move at most to the end of the
scale in the direction of the goal. `check_room()` asks the first `n` personas (default 50) the
question without a stimulus and writes `room_check.csv` with the room to move and the expected
standard error of an arm-vs-control difference in the full sample. Flags:

- `floor`: the expected standard error is at least half the room to move. No result can then be
  evidence either way (a floor or ceiling effect): change the question, the goal or the sample
  size before running the experiment.
- `exceeds_room`: the idea predicts a larger shift than the room left.

Its calls are the ones `simulate_responses()` makes for the control arm, so they are reused at
no cost.

**Bayes factors next to the t-tests.** A non-significant t-test does not say whether an arm does
nothing or whether the data are too weak to tell. For every arm `analyze()` adds:

| column | meaning |
|---|---|
| `room_to_move` | distance from the control mean to the end of the scale, toward the goal |
| `h1_scale` | `room_to_move / 2`: H1 is a half-normal distribution (mode 0, this standard deviation) on `effect_toward_goal` |
| `bf`, `log10_bf` | Bayes factor of H1 ("the arm moves the answers toward the goal") against H0 ("no effect"), normal likelihood |
| `bf_conclusion` | `H1` (bf > 3), `H0` (bf < 1/3: evidence that the arm does nothing) or `insensitive` |
| `rr_low`, `rr_high` | robustness region: the H1 scales (searched up to twice the room to move) that give the same conclusion; `0` and `inf` mean the region reaches the end of the search |
| `idea_max_effect`, `bf_idea` | the Bayes factor again, with the idea's own prediction as H1: scale = `max_effect / 2` |

The threshold is `analyze(run, bf_threshold = 3)`. The calculation reproduces the worked examples
of the paper (tests in both languages). Two cautions: the room to move uses the control mean of
the same data, which Dienes accepts because it bounds the effect without being the tested
difference; and silicon samples are large, so even tiny effects reach `H1`. Read the size of the
effect (`effect_toward_goal`, in answer points), not only the conclusion. For the placebo,
`H0` is the expected result.

## The population (silicon sample)

The data source is not fixed. `load_population()` takes any table, one row per person:

- R: CSV, TSV, RDS, RData, or any data.frame (e.g. from `haven::read_dta()`).
- Python: CSV, TSV, Excel, Stata, SPSS, Parquet, or any pandas DataFrame.

Every column becomes a persona attribute, except `id` and `weight` (names set in the study file
under `persona:`). A `weight` column makes the draw weighted (e.g. raking weights).
`persona: columns: [...]` limits which columns are shown to the model; `persona: questions:` gives
the interviewer question per column for the interview format of the 2025 script.

`examples/population_synthetic_us.csv` is **fake**: 5,000 rows with attributes drawn independently
from rounded US shares (`tools/make_synthetic_population.py`). It only makes the examples run.
Replace it with the census-based file once it is chosen. R and Python draw different people from
the same file and seed, because their random number generators differ. To use the same sample in
both, draw once and continue the run in the other language.

## Prompts

The prompts are in `prompts/*.txt`, shared by both languages (copies in the packages). Edit them
there and run `python tools/sync_prompts.py`, or use your own folder:
`start_run(..., prompts_dir = "my_prompts")`. They are the prompts of the Zeus R scripts
(Littvay & Tamaki, 2024-2025), with fixes:

- The goal and DV come from the study file. The 2025 script hard-coded "decrease affective
  polarization" in the idea-iteration prompt.
- The output is JSON instead of splitting text on "THOUGHT:".
- The treatment prompt bans invented facts. The 2025 run accepted a pledge text with made-up
  signature counts.
- The control and treatment prompts are identical except for the stimulus block. In the 2025
  script only the control offered "not sure". A test checks this.

## Files of a run

| file | one row per | main columns |
|---|---|---|
| `ideas.csv` | idea | `idea_id`, `round` (0 = first batch, 1+ = iteration), `model`, `title`, `mechanism`, `description`, `predicted_direction`, `predicted_effect`, `max_effect`, `effect_reasoning` |
| `idea_reviews.csv` | review | `idea_id`, `reviewer`, `replicate`, scores, `overall`, `confidence`, `score` (= overall x confidence), `ethics_concern`, `decision`, `weaknesses` |
| `idea_ranking.csv` | idea | `n_reviews`, `n_accept`, `mean_score`, `ethics_flags`, `rank`, `status` (accepted = majority accept, no ethics flag) |
| `treatments.csv` | text | `arm_id`, `arm_type` (treatment / placebo / control), `idea_id`, `text`, `n_words` |
| `treatment_reviews.csv`, `treatment_ranking.csv` | review / text | as for ideas |
| `design.csv` | arm in the experiment | `arm_id`, `role` (best / worst / placebo / control), `text` |
| `personas.csv` | sampled person | `persona_id` + the population columns |
| `room_check.csv` | model x arm | `n_pilot`, `mean_control`, `sd_control`, `room_to_move`, `n_per_arm`, `expected_se`, `predicted_effect`, `max_effect`, `flags` (floor / exceeds_room) |
| `responses.csv` | answer | `persona_id`, `arm_id`, `role`, `model`, `design`, `code`, `status` (ok / failed), `raw` |
| `arm_summary.csv` | model x arm | `n`, `n_failed`, `mean`, `sd`, `ci_low`, `ci_high` |
| `analysis.csv` | model x arm vs control | `test`, `diff`, `effect_toward_goal`, `ci_low`, `ci_high`, `t`, `df`, `p`, `p_holm`, `significant`, `cohens_d`, `room_to_move`, `h1_scale`, `bf`, `log10_bf`, `bf_conclusion`, `rr_low`, `rr_high`, `idea_max_effect`, `bf_idea`, `review_score` |
| `calls.jsonl` | model call | `call_id` (cited by the CSVs), stage, model, messages, output, status, error, tokens |

A failed answer is never guessed: it gets `status = failed` and is left out of the statistics
(`n_failed` in `arm_summary.csv`).

## Repository layout

```
prompts/            shared prompt files
models.yaml         model names -> providers (no keys)
examples/           study file, synthetic population, run_r.R, run_python.py
r/                  R package (R/, tests/testthat/)
python/             Python package (src/zeus/, tests/)
tools/              sync_prompts.py, make_synthetic_population.py
deprecated/         v0.1 contracts + validator, for later integration
```

Tests: `Rscript -e 'testthat::test_local("r")'` and `cd python && pytest`. The Python tests also
run R on the same run folder when R and the R package are installed.
