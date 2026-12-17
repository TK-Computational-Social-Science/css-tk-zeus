# Zeus Protocol

Automated survey experiments with language models, in **R and Python**. The input is a research
target and a survey question. From there Zeus runs the whole chain:

| step | what happens | R / Python function | writes |
|---|---|---|---|
| 0 | research input and survey question: a topic name or a study file | `start_run("affective_polarization")` | `study.yaml`, `literature_review.md` |
| 1 | idea generation with several models | `generate_ideas()` | `ideas.csv` |
| 2 | repeated peer review of the ideas, ranking | `review_ideas()` | `idea_reviews.csv`, `idea_ranking.csv` |
| 2b | new ideas, learning from the accepted and rejected ones (with reviewer criticism) | `iterate_ideas()` | adds to the three files above |
| 3 | treatment texts for the best ideas, plus a placebo and a true control | `generate_treatments()` | `treatments.csv` |
| 4 | peer review of the treatments, ranking | `review_treatments()` | `treatment_reviews.csv`, `treatment_ranking.csv` |
| 4b | selection: best and worst treatment per idea, placebo, control | `select_design()` | `design.csv` |
| 5 | silicon sample, e.g. 600 people from a census-based population file | `load_population()`, `sample_personas()` | `personas.csv` |
| 5b | silicon respondents answer in the control and treatment groups | `simulate_responses()` | `responses.csv` |
| 6 | basic statistics: each arm vs control, t-test, Holm, CI, Cohen's d | `analyze()` | `analysis.csv`, `arm_summary.csv` |
| 6b | figures | `plot_results()` | `plots/*.png` |
| all | every model call, with the exact prompt and answer | (automatic) | `calls.jsonl` |

`run_zeus()` runs all steps in one call.

**One run = one folder.** Each step reads the CSV files of the previous steps and writes its own.
The files are the same in R and Python, so you can start in Python and continue in R (or the
other way round), open any file in Excel, or edit one by hand (for example `design.csv`, to
choose the arms yourself) and continue.

The CSV workflow runs end to end with offline mock models. R uses pairwise treatment review and Python uses a per-text rubric. The shared idea and respondent calls can be reused across languages, and both can analyze the recorded responses.

For study setup through registered-report drafts, use the [unified Python-led pipeline](python/README.md#unified-pipeline). It calls team-owned Python and R stages and publishes Parquet handoffs. The earlier formal contracts and validator are available under [deprecated](deprecated/DEPRECATED.md).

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
Python example audits mechanisms, then expands the surviving ideas without designing the stimulus.
It uses novelty screening and retries only if ideas are missing.
The "effects" in a mock run are noise, and the example population is synthetic (see below).

## Run with the TK's own models (Bifrost)

On the TK network or VPN, with a Bifrost virtual key (ask the Bifrost administrator):

```bash
cp .env.example .env        # then fill in BIFROST_VIRTUAL_KEY=...; BIFROST_BASE_URL is preset
python examples/check_setup.py      # or: Rscript examples/check_setup.R  -> must end with READY
```

**Launch a configured Python run.** In [`configs/phoneless_schools.yaml`](configs/phoneless_schools.yaml),
set `population` to your own data file. This config starts with a small run; adjust the
models, `idea_prompts` order, `idea_novelty_attempts`, sample size, and `max_calls` there. From the repo root:

```bash
python tools/run_zeus.py configs/phoneless_schools.yaml
```

Paths in the YAML are relative to that YAML file (absolute paths also work). The starter config
reads templates directly from `prompts/`. Each launch starts a new folder under `runs/` and saves
`run_config.yaml` there before sending model calls. Keep keys in `.env`, not in the YAML.
Use `examples/run_python.py` without flags for the offline demo.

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

### Topics

A run can start from one of three topics by name, instead of a path:

| topic | DV | goal | study file |
|---|---|---|---|
| `phoneless_schools` | Support for phoneless schools | increase | `examples/phoneless_schools/study.yaml` |
| `affective_polarization` | Affective polarization (dislike and distrust of the supporters of the least-liked party) | decrease | `examples/affective_polarization/study.yaml` |
| `prejudice_immigrants` | Prejudice towards immigrants | decrease | `examples/prejudice_immigrants/study.yaml` |

```r
run <- start_run("affective_polarization")    # or a path: start_run("my/study.yaml")
```

Any other name stops with the list of topics. The topic study files are written out in full
(every key, defaults included, no comments), the form `start_run()` saves in a run folder. After
editing one, run `python tools/sync_prompts.py`: it copies `examples/<topic>/` into both packages.

**Literature summary.** The idea-generation prompt has a `{{literature_review}}` block. It is
filled from `literature_review.md` in the run folder, which `start_run()` copies from
`start_run(..., literature = "file.md")` or, by default, from the `literature_review.md` next to
the study file. Without one the prompt says that no summary is available, and a warning is shown.

`analysis.csv` has `diff` (arm minus control, in answer codes) and `effect_toward_goal`, which
is `diff` signed by `reverse_coded` and `goal`: positive means the arm moved the DV toward the goal.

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
`start_run(..., prompts_dir = "my_prompts")`.

**Multi-prompt idea generation (Python, opt-in).** To brainstorm and audit unusual mechanisms,
then expand the surviving ideas without designing their stimuli:

```python
zeus.generate_ideas(run, models=["mock-a"], n=4,
                    idea_prompts=["propose_mechanisms", "design_experiments"])
```

`zeus.run_zeus(..., idea_prompts=[...])` accepts the same list. To add or reorder steps,
edit the list and the templates' references to prior replies; see the
[template contract](docs/idea_generation_contract_input.md#multi-prompt-generation-python).
Use a new run to try a different sequence, and pass the same list and templates when resuming.
Without `idea_prompts`, Python and R use `idea_generation.txt` to do both parts in one call.
The audit and model-estimated typicality scores are in `calls.jsonl`, not `ideas.csv`.

**Novelty retries (Python).** With `propose_mechanisms` before the final prompt, set
`idea_novelty_attempts: 3` in the run YAML (or `idea_novelty_attempts=3` in `generate_ideas()`
or `run_zeus()`) for one initial pass and up to two retries. Zeus checks mechanisms across
models and batches before design, skips exact repeats and clear paraphrases, and asks each
batch only for the ideas still missing. Borderline cases go through to peer review. If the
model check is unavailable or unusable, only exact repeats are skipped.
The terminal shows how many proposals passed, how many duplicates were skipped, and whether
the model check was skipped. Existing ideas are not deleted from `ideas.csv`. See `calls.jsonl`
for the model's novelty decisions when available. The starter YAML enables this; `0` disables it.
Completed initial selections are saved in `initial_ideas.json` and reused on resume with the
same settings, even if a previously unavailable novelty model has recovered. This preserves
`ideas.csv` IDs and existing reviews. Use a new run to change the selection settings.
`iterate_attempts` still controls the separate post-review loop, whose additions are screened
when novelty retries are enabled.

Before a larger real run, try the six hand-labeled novelty cases from the repo root:

```bash
python tools/check_idea_novelty.py tk-qwen
```

This sends **one live model call**. It reports missed paraphrases and related ideas that were
wrongly skipped. It is a small sanity check, not a general measure of model quality.

The original prompts are from the Zeus R scripts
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
| `ideas.csv` | idea | `idea_id`, `round` (0 = first batch, 1+ = iteration), `model`, `title`, `mechanism`, `description`, `predicted_direction` |
| `idea_reviews.csv` | review | `idea_id`, `reviewer`, `replicate`, scores, `overall`, `confidence`, `score` (= overall x confidence), `ethics_concern`, `decision`, `weaknesses` |
| `idea_ranking.csv` | idea | `n_reviews`, `n_accept`, `mean_score`, `ethics_flags`, `rank`, `status` (accepted = majority accept, no ethics flag) |
| `treatments.csv` | text | `arm_id`, `arm_type` (treatment / placebo / control), `idea_id`, `text`, `n_words` |
| `treatment_reviews.csv`, `treatment_ranking.csv` | review / text | as for ideas |
| `design.csv` | arm in the experiment | `arm_id`, `role` (best / worst / placebo / control), `text` |
| `personas.csv` | sampled person | `persona_id` + the population columns |
| `responses.csv` | answer | `persona_id`, `arm_id`, `role`, `model`, `design`, `code`, `status` (ok / failed), `raw` |
| `arm_summary.csv` | model x arm | `n`, `n_failed`, `mean`, `sd`, `ci_low`, `ci_high` |
| `analysis.csv` | model x arm vs control | `test`, `diff`, `effect_toward_goal`, `ci_low`, `ci_high`, `t`, `df`, `p`, `p_holm`, `significant`, `cohens_d`, `review_score` |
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
contracts/          draft contracts of the steps: examples, template, check_contract.py
deprecated/         v0.1 contracts + validator, for later integration
```

Tests: `Rscript -e 'testthat::test_local("r")'` and `cd python && pytest`. The Python tests also
run R on the same run folder when R and the R package are installed.
