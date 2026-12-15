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
| 5b | silicon respondents answer in the control and treatment groups | `simulate_responses()` | `responses.csv` |
| 6 | basic statistics: each arm vs control, t-test, Holm, CI, Cohen's d | `analyze()` | `analysis.csv`, `arm_summary.csv` |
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
for reviews and respondents), `tk-glm` (GLM 5.3, for generating ideas and treatments), `tk-qwen` (Qwen 3.6 27B),
`tk-gemma` (Gemma 4 26B). GLM 5.3 has two addresses, and they are the same model for every purpose:
`tk-glm` reaches it on our Sparks and `scicloud-glm` on HUN-REN's science cloud, with your own key
(`SCICLOUD_API_KEY`). What it writes is labelled `glm-5.3` either way.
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
`start_run(..., prompts_dir = "my_prompts")`. They are the prompts of the Zeus R scripts
(Littvay & Tamaki, 2024-2025), with fixes:

- The goal and DV come from the study file. The 2025 script hard-coded "decrease affective
  polarization" in the idea-iteration prompt.
- The output is JSON instead of splitting text on "THOUGHT:".
- The treatment prompt bans invented facts. The 2025 run accepted a pledge text with made-up
  signature counts.
- The control and treatment prompts are identical except for the stimulus block. In the 2025
  script only the control offered "not sure". A test checks this.

**The memory map in idea generation** (`zeus.idea_evidence`). Without it the generator of ideas
sees only the study file. With `run_zeus(..., memory_map="memory_maps")` it also reads what earlier
studies found:

- The 30 papers of the map closest to the study (`evidence_rows`) are put into the idea prompt of
  steps 1 and 2b, one line per paper: its number, authors and year, the design, the finding, the
  size of the effect and what it left open. The generator is told to build on what worked, not to
  repeat what was tested or failed, to aim at what was left open, and to name the papers an idea
  rests on by their number, like `[E36]`.
- `idea_evidence_shown.csv` in the run folder has the papers that were shown, with their full
  references and links. `idea_evidence.csv` has one row per paper named by an idea; a number that
  was not shown is kept with `known = False`, so a made-up reference is seen.
- No other step sees the papers, and no prompt file changes: without `memory_map` the idea prompt
  is the same text as before. If no map covers the study, the run warns and goes on without.

```python
run = zeus.run_zeus("examples/affective_polarization/study.yaml", "examples/population_synthetic_us.csv",
                    generators=["tk-glm"], reviewers=["tk-gemma", "tk-qwen"], respondents=["tk-mistral"],
                    memory_map="memory_maps", idea_grader="tk-idea-grader")
# or one step at a time:
from zeus.idea_evidence import evidence_for_run, link_idea_evidence
evidence = evidence_for_run(run, "memory_maps")            # writes idea_evidence_shown.csv
zeus.generate_ideas(run, ["tk-glm"], n=10, evidence=evidence)
link_idea_evidence(run)                                    # writes idea_evidence.csv
```

First live check (15 December 2026, GLM 5.3, affective polarization, six ideas each way, graded by
the idea grader): with the map, four of six ideas were graded great and the mean expected grade was
1.28; without it, one of six and 1.11. All six ideas written with the map named papers (15
mentions of 11 papers, none made up). Six ideas each way is a first look, not a measurement.

## Files of a run

| file | one row per | main columns |
|---|---|---|
| `ideas.csv` | idea | `idea_id`, `round` (0 = first batch, 1+ = iteration), `model`, `title`, `intuition`, `mechanism`, `description`, `predicted_direction` |
| `idea_reviews.csv` | review | `idea_id`, `reviewer`, `replicate`, scores, `overall`, `confidence`, `score` (= overall x confidence), `ethics_concern`, `decision`, `weaknesses` |
| `idea_ranking.csv` | idea | `n_reviews`, `n_accept`, `mean_score`, `ethics_flags`, `rank`, `status` (accepted = majority accept, no ethics flag) |
| `idea_evidence_shown.csv`, `idea_evidence.csv` | paper shown / paper named by an idea | only with `memory_map`: `ref`, `short`, `finding`, `effect`, `left_open`, `cite`, `doi`; `idea_id`, `ref`, `known` |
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

## Memory map, literature review and our own scorers (separate modules)

Four modules that stand apart from the steps: no step imports or calls them, and each can be used
on its own. The literature review touches no file of a run. The two scorers can also be pointed
at a run folder. `run_zeus()` has two options that use these modules, both off unless you ask:
`idea_grader=` (the idea grader grades the ideas between the steps) and `memory_map=` (the
generator of ideas is shown the papers of the memory map closest to the study). See below.

**Memory map** (`zeus.memory_map`, Python): a store of checked literature, one
folder per research area in `memory_maps/`, with one checked row per published paper. Any module
can read it (`which_map`, `find_evidence`, `recall`) and write to it (`add_evidence` for papers,
`remember` for notes such as an idea and its grade or a result). See `memory_maps/README.md`.
How the maps were built, and how to build one for a new research area: `tools/map_build/README.md`.

**Literature review** (`literature_review()`): answers with a review written from a memory map.

```python
from zeus.literature import literature_review

rev = literature_review(study="examples/affective_polarization/study.yaml")           # the dependent variable
rev = literature_review(study="examples/affective_polarization/study.yaml", idea=idea)  # one idea
rev = literature_review("Does contact with the other side reduce partisan animosity?")  # a question
print(rev["text"])
```
```
python -m zeus.literature --study examples/affective_polarization/study.yaml --out runs/review
```

| you give | you get |
|---|---|
| a study | the full review of its dependent variable: the treatments tested on it, then one part per claim of the map |
| a study and an idea | the short review of that idea: its predictor (concepts, definitions), how it moves the dependent variable, the experiments so far |
| a question | the entries closest to the question, as a short review |

Without a model the answer is the evidence digest: the papers' own findings, grouped, each with
its id. With `model = "tk-gemma"` (any name from `models.yaml`) the model writes the prose from
the chosen rows only. Every id and number it uses is checked against the map, and the reference
list always comes from the map. If the map does not cover the topic, the answer says so and no
review is written.

Details, the format of a map and the limits: `memory_maps/README.md`. Try it:
`python examples/literature_review.py`.

**Idea grader** (`zeus.idea_grader`, Python): our own idea model grades ideas bad / ok / great.

```python
from zeus.idea_grader import grade_ideas

grades = grade_ideas("runs/my_run/ideas.csv")       # a table of ideas, a list of ideas, or one idea
grades = grade_ideas(ideas, memory_map="memory_maps", study="study.yaml", remember=True)
```
```
python -m zeus.idea_grader runs/my_run/ideas.csv --map memory_maps --study study.yaml
```

The grader is a classifier (a LoRA on Qwen 3.5 9B), not a chat model. It was trained on the ideas
of 8,760 published sociology and political science papers, each rewritten in the Zeus format
(intuition, mechanism, design; no results), to say how often the paper was cited in its first
12 months: bad (never), ok (once or twice), great (three times or more). You get one row per
idea: `grade` (0, 1, 2), `label`, the three probabilities and `expected_grade` (0 to 2, for
ranking). On 677 held-out papers the expected grade and the real citations correlate at 0.54
(Spearman), and the grade is the right one of the three for 53%: use it to rank and sift ideas,
not as a verdict on one idea. Most of its training papers are not experiments (22 experiments in
the held-out set), and an idea without all three parts is marked `complete = False`.

Inside a run the grader is an optional part of the pipeline: `run_zeus(..., idea_grader="tk-idea-grader")`
grades the ideas of step 1 and the new ideas of step 2b into `idea_grades.csv` (one row per idea,
with the `call_id` of the logged call), and the grades count in the choice of ideas:

- Which ideas are accepted stays with the reviewers (their votes and their ethics flags), and
  accepted ideas stay ahead of rejected ones.
- Among the accepted ideas (and among the rejected ones) the order in `idea_ranking.csv` becomes
  the mean of two positions: the reviewers' and the grader's (by expected grade). The treatments
  of step 3 are written for the first ideas of that order. `grade_weight` is the grader's share:
  0.5 by default, 0 leaves the reviewers' order.
- `idea_ranking.csv` gets three more columns: `rank_reviewers`, `grade`, `expected_grade`.
- If the grader cannot be reached, or one idea has no grade, the order stays the reviewers' and
  the run goes on: a grade is never guessed.

Inside a run the grader reads each idea as intuition, mechanism and design, with the design
written out in full: a survey experiment, the text the idea describes, a control group that reads
nothing, and the study's outcome question. Its training designs name the control group and the
outcome, and it grades an idea lower when they are missing.

The two parts can be called on their own: `zeus.idea_grader.grade_run_ideas(run)` and
`rank_with_grades(run, weight=0.5)`. Ideas are now written with an `intuition` (why it should
work), a `mechanism` and a `description`, the three parts the grader was trained on, so the
ideas of a run are graded as complete. The R pipeline has neither: it reads the same idea prompt
and drops the intuition.

A test set of ideas of known quality is in `examples/idea_test_set/`: twenty ideas written to order
by GLM 5.3, from horrible to brilliant and two of each quality, for the affective polarization study
(`tools/make_idea_test_set.py` writes such a set for any study). On these twenty ideas the
grader's expected grade follows the intended quality at 0.56 (rank correlation): it puts the weak
ideas below the rest but hardly tells the ordinary from the best. See the README there.

With `memory_map`, every idea also gets the closest papers of the map (`closest`) and the earlier
ideas that resemble it (`earlier`); with `remember=True` the graded ideas are written into the map
as notes, bad ones included, so a later run can ask what was already tried
(`recall(map, kind="idea", label="bad")`).

**Citation predictor** (`zeus.citation_predictor`, Python): our own paper model reads a whole
paper and says how well cited it is likely to be. For the later stages, when a paper is written
and reviewed.

```python
from zeus.citation_predictor import predict_citations

pred = predict_citations("runs/my_run/paper.md")    # a text file, a text, or several
```

One row per paper: the most likely class, the expected number, the chance of at least one
citation, and the whole distribution. The classes come from the model that is served: 0, 1, ...
29 and 30 or more citations by other scholarly works within 12 months.

The model is a LoRA on Qwen 3.5 9B that reads the whole article (up to 24,576 tokens; a longer
one is cut at the end). It was trained on anonymised articles without their reference lists,
together with a prior for the journal and year of each article. A new paper has no journal, so
the served model uses the share of each count among its 10,425 training papers as the prior. In
that form, on 3,551 test articles, its expected count and the real count correlate at 0.61
(Spearman; 0.68 with the journal known), and at 0.45 among the articles of one journal; it tells
a cited from an uncited article with an AUC of 0.80. It errs by about 2 citations on average
and is too low on average (2.1 expected against 2.7 real): read it as a ranking of drafts, not
as a count.

For the stages that write the paper, `zeus.citation_predictor.predict_run_citations(run)` reads
the paper in the run folder (`paper.md`, `report.md`, ... or the file you name) and writes
`citation_predictions.csv`; a new draft replaces its row. No step writes a paper yet, so nothing
in `run_zeus()` calls it.

Both modules send their texts to our scorer service (`tools/scorer_service.py`, which keeps the
models loaded on our own graphics cards and answers in the OpenAI chat format). Put its address
in `.env` as `ZEUS_SCORER_URL` and its key as `ZEUS_SCORER_KEY` (ask Gena for both). How the two
models are loaded, started and checked against their trainers' numbers is in
`tools/scorer_backends/README.md`. The names `tk-idea-grader` and `tk-paper-scorer` are in
`models.yaml`. What each step reads and writes is in
`contracts/examples/idea_grade.contract.yaml` and `citation_prediction.contract.yaml`. Calls are
logged in `calls.jsonl` like every Zeus call, and a text scored once is not sent again. A call
that fails gives `status = failed` with the error and no number. `model="mock"` gives made-up
numbers offline: `python examples/scorers.py`.

## Repository layout

```
prompts/            shared prompt files
models.yaml         model names -> providers (no keys)
examples/           study files, synthetic population, run_r.R, run_python.py, literature_review.py, memory_map.py, scorers.py
memory_maps/        literature maps: read and written by the memory map module (no step reads them)
r/                  R package (R/, tests/testthat/)
python/             Python package (src/zeus/, tests/)
tools/              sync_prompts.py, make_synthetic_population.py, literature_parity.py, scorer_service.py, map_readme.py, make_idea_test_set.py,
                    scorer_backends/ (the two served models: how they are loaded, started and checked),
                    map_build/ (the scripts that build a memory map, and the topic file of each of the three maps)
deprecated/         v0.1 contracts + validator, for later integration
```

Tests: `Rscript -e 'testthat::test_local("r")'` and `cd python && pytest`. The Python tests also
run R on the same run folder when R and the R package are installed.
