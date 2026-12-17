# Zeus Protocol

Automated survey experiments with language models, in **R and Python**. The input is a research
target and a survey question. From there Zeus runs the whole chain:

| step | what happens | R / Python function | writes |
|---|---|---|---|
| 0 | research input and survey question | `start_run("study.yaml")` | `study.yaml` |
| 0b | literature review on the dependent variable (Python; see [The literature review](#the-literature-review)) | `run_literature_review_dependent_variable()` | `literature_review_dependent_variable.md` |
| 1 | idea generation with several models | `generate_ideas()` | `ideas.csv` |
| 2 | repeated peer review of the ideas, ranking | `review_ideas()` | `idea_reviews.csv`, `idea_ranking.csv` |
| 2b | new ideas, learning from the accepted and rejected ones (with reviewer criticism) | `iterate_ideas()` | adds to the three files above |
| 3 | treatment texts for the best ideas, plus a placebo and a true control | `generate_treatments()` | `treatments.csv` |
| 4 | review of the treatments, ranking. R: an ethics check, then pairwise comparisons of the texts of one idea. Python: still a score per text | `review_treatments()` | `treatment_reviews.csv`, `treatment_ranking.csv` |
| 4b | selection: best and worst treatment per idea, placebo, control | `select_design()` | `design.csv` |
| 5 | silicon sample, e.g. 600 people from a census-based population file | `load_population()`, `sample_personas()` | `personas.csv` |
| 5b | silicon respondents answer in the control and treatment groups | `simulate_responses()` | `responses.csv` |
| 6 | basic statistics: each arm vs control, t-test, Holm, CI, Cohen's d | `analyze()` | `analysis.csv`, `arm_summary.csv` |
| 6b | figures | `plot_results()` | `plots/*.png` |
| 7 | a registered report per idea, written before any data (Python only; see [Registered reports](#registered-reports-python)) | `generate_reports()` | `reports/<idea_id>.tex` |
| all | every model call, with the exact prompt and answer | (automatic) | `calls.jsonl` |

`run_zeus()` runs steps 0 to 6b in one call; steps 0b and 7 are run on their own.

**One run = one folder.** Each step reads the CSV files of the previous steps and writes its own.
The files are the same in R and Python, so you can start in Python and continue in R (or the
other way round), open any file in Excel, or edit one by hand (for example `design.csv`, to
choose the arms yourself) and continue.

## Status (17 December 2026)

v0.2 (12 December) ran end to end in both languages with offline mock models, and each language
continued the other's runs without a single new model call and with identical statistics. Since
then `main` has merged the TK models through Bifrost and one model call per silicon respondent
(#1), a literature review on the dependent variable (#4), report writing (#5) and Michelle's
treatment prompts and treatment review (#3). On this branch (`balint-integration`) Michelle's prompts
are also copied into both packages. So today:

- **The two languages differ at step 4.** R's `review_treatments()` checks ethics first and then
  compares the texts of one idea in pairs; Python's still scores each text. The two write
  different `treatment_reviews.csv` files and can pick different designs from the same texts.
  Steps 0b and 7 exist in Python only.
- **Michelle's prompts are in effect in both languages.** Python's treatment review keeps the
  earlier rubric in its own file, `treatment_review_rubric.txt`. See [Prompts](#prompts).
- **Tests pass** (17 December, Python 3.13 and R 4.3, offline): Python 25 of 25, including the
  test in which Python continues an R run; R 30 of 30. Both examples run end to end. On `main`
  itself, before this branch, `test_prompts_in_sync` fails and R's treatment review stops with
  "prompt needs {{treatment}}".

The plan for putting the team's other branches together is in
[`docs/integration/`](docs/integration/README.md) (see [Integration plan](#integration-plan)). The
formal contracts and validator of v0.1 are in [`deprecated/`](deprecated/DEPRECATED.md), kept for
later integration.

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

From a clone: `R CMD INSTALL r` and `pip install -e python`. The repository is public, so the
lines above need no GitHub login. Step 0b reads its file from the repository folder, so it needs
the clone and `pip install -e python`.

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

On the TK network or VPN, with a Bifrost virtual key (ask the Bifrost administrator) and the
gateway address (on the team's documentation site, Reference > API calls; this public repository
does not contain it):

```bash
cp .env.example .env        # then fill in BIFROST_BASE_URL=... and BIFROST_VIRTUAL_KEY=...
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
simulate_responses(run, models = "gpt-oss-20b", design = "within")
analyze(run)
plot_results(run)
```

Python is the same with `import zeus` and `zeus.` in front of each function
(`models=["gemini-flash", ...]`).

**Stopped or crashed?** `run <- open_run("runs/<folder>")` and run the steps again. Every answer
that is already in `calls.jsonl` is reused for free, also from the other language. Only failed
or new calls are sent.

**Cost.** With the defaults: 20 ideas x 2 reviewers x 5 = 200 review calls. Treatment review in
Python: 9 treatments x 2 reviewers x 5 = 90. In R: 9 ethics checks x 2 reviewers = 18, plus 6
ordered pairs per idea x 3 ideas x 2 reviewers x 2 replicates (R's default) = 72, so 90; with
`replicates = 5`, as in the example above, 18 + 180 = 198. Then 600 personas x 8 arms = 4,800
respondent calls (`design = "within"`, every persona answers in every arm, as in the 2025 script;
each persona gets its own call). `design = "between"` assigns each persona to one arm: 600 calls.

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

## The literature review

`literature_review_affective_polarization.md` (Levente's review, PR #4) is the review on the
dependent variable of the example study. In Python,
`zeus.steps.run_literature_review_dependent_variable(run)` copies it into the run folder as
`literature_review_dependent_variable.md`; it always copies this one file, whatever the study.
Report writing (step 7) puts it into its prompt. R reads a `literature_review*.md` file from the
run folder, or a `literature_review:` field in the study file, but no shared prompt uses it yet.

## Registered reports (Python)

Step 7 writes a registered report per idea: the plan of the study, written before any data are
collected, so it has no results. A model writes the title, introduction, theory (one hypothesis)
and methods from the idea, its arms in `design.csv` and the literature review; a LaTeX template
turns them into `reports/<idea_id>.tex`.

```python
import zeus
from zeus.steps import run_literature_review_dependent_variable

run = zeus.open_run("runs/<folder>")
run_literature_review_dependent_variable(run)
zeus.generate_reports(run, model="tk-qwen")     # ideas=["<idea_id>"] for some ideas only
```

Running it again overwrites the reports. Not done yet ([`REPORT_WRITING.md`](REPORT_WRITING.md)):
compiling to PDF, a reference list, leaving rejected ideas out, the R version, and a place in
`run_zeus()`.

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
there and copy them into the packages with `python tools/sync_prompts.py`, or use your own folder:
`start_run(..., prompts_dir = "my_prompts")`.

The treatment prompts are Michelle's (PR #3): `treatment_generation.txt`,
`placebo_generation.txt` and `treatment_review.txt`, used by both languages, except one:

- `treatment_review.txt` is pairwise (`{{treatment_a}}`, `{{treatment_b}}`): which of two texts of
  one idea activates the proposed mechanism more faithfully, and which avoids other mechanisms
  better. R's `review_treatments()` uses it.
- `treatment_review_rubric.txt` is the earlier rubric (`{{treatment}}`, a score per text). Python's
  `review_treatments()` uses it until the team decides how Python should review treatments: port
  the pairwise review, or call R. A folder given as `prompts_dir` needs both files.
- `report_writing.txt` (step 7) is a Jinja template, read by Python from its package.

They are the prompts of the Zeus R scripts (Littvay & Tamaki, 2024-2025), with fixes:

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
| `ideas.csv` | idea | `idea_id`, `round` (0 = first batch, 1+ = iteration), `model`, `title`, `mechanism`, `description`, `predicted_direction` |
| `idea_reviews.csv` | review | `idea_id`, `reviewer`, `replicate`, scores, `overall`, `confidence`, `score` (= overall x confidence), `ethics_concern`, `decision`, `weaknesses` |
| `idea_ranking.csv` | idea | `n_reviews`, `n_accept`, `mean_score`, `ethics_flags`, `rank`, `status` (accepted = majority accept, no ethics flag) |
| `treatments.csv` | text | `arm_id`, `arm_type` (treatment / placebo / control), `idea_id`, `text`, `n_words` |
| `treatment_reviews.csv` | R: comparison of two texts; Python: review | R: `idea_id`, `arm_a`, `arm_b`, `reviewer`, `replicate`, `winner_mechanism`, `winner_purity`, `winner` (A / B / TIE), `reason`. Python: as for ideas |
| `treatment_ranking.csv` | text | R: `n_matches`, `wins`, `mean_score` (share of comparisons won), `ethics_flags`, `rank`, `status` (only the winner of each idea is accepted). Python: as for ideas |
| `design.csv` | arm in the experiment | `arm_id`, `role` (best / worst / placebo / control), `text` |
| `personas.csv` | sampled person | `persona_id` + the population columns |
| `responses.csv` | answer | `persona_id`, `arm_id`, `role`, `model`, `design`, `code`, `status` (ok / failed), `raw` |
| `arm_summary.csv` | model x arm | `n`, `n_failed`, `mean`, `sd`, `ci_low`, `ci_high` |
| `analysis.csv` | model x arm vs control | `test`, `diff`, `effect_toward_goal`, `ci_low`, `ci_high`, `t`, `df`, `p`, `p_holm`, `significant`, `cohens_d`, `review_score` |
| `calls.jsonl` | model call | `call_id` (cited by the CSVs), stage, model, messages, output, status, error, tokens |
| `literature_review_dependent_variable.md` | run | the literature review used by step 7 (Python) |
| `reports/<idea_id>.tex` | idea | the registered report (Python) |

A failed answer is never guessed: it gets `status = failed` and is left out of the statistics
(`n_failed` in `arm_summary.csv`).

## Repository layout

```
prompts/            shared prompt files
models.yaml         model names -> providers (no keys)
examples/           study file, synthetic population, run_r.R, run_python.py
r/                  R package (R/, tests/testthat/)
python/             Python package (src/zeus/, tests/; src/zeus/templates/: the report template)
tools/              sync_prompts.py, make_synthetic_population.py
docs/integration/   the integration plan (see below)
deprecated/         v0.1 contracts + validator, for later integration
REPORT_WRITING.md   how step 7 works and what it still lacks
literature_review_affective_polarization.md   the literature review that step 0b copies
```

Tests: `Rscript -e 'testthat::test_local("r")'` and `cd python && pytest`. The Python tests also
run R on the same run folder when R and the R package are installed. `test_prompts_in_sync` checks
that the package copies equal `prompts/`. CI (`.github/workflows/ci.yml`) runs all of this on every
push to `balint-integration`, both examples with the mock models, `tools/check_hygiene.py` (no large
or data files, no machine addresses, no keys) and gitleaks.

## Integration plan

The team's work is spread over about fifteen branches (literature review, idea review, memory maps,
the unified `zeus-run` pipeline and more) and two other repositories (`citation-scorer`,
`agu_idea_review_pipeline`). The documents in [`docs/integration/`](docs/integration/README.md) say
what is on each branch, how the pipeline really runs (stages S0-S14), why the literature review
takes hours, and how to put the pieces together without breaking anyone's work: an integration
branch in front of `main`, a sandbox that is never merged, a shared model gateway and caches, the
"Zeus Lab" platform for following runs and their model calls, and where it all can run on the TK's
own machines. Start with [the summary](docs/integration/00_SUMMARY.md). The documents change no
code; they are proposed from the branch `balint-integration`, which also carries the first fixes of
the plan, each as a commit of its own: Michelle's prompts in both packages (P0.3), CI (P0.5) and no
machine addresses in the repository (P0.7).

One proposal there changes how R is used (decision D6, [07](docs/integration/07_GOVERNANCE.md),
section 6): the pipeline keeps one implementation, in Python. R code joins either as a module that
reads and writes the files of its contract, or by being ported once to Python and checked by
replaying its model calls (the Python version must make no new calls). The R package is frozen after
the first port, Michelle's pairwise review. Nothing changes for anyone's R code until the owners
decide.
