# Zeus Protocol

Automated survey experiments with language models. The input is a research target and a survey
question. From there Zeus runs the whole chain: the literature, ideas and their review, treatment
texts, a registered report written before any data, a silicon experiment and its analysis. The
pipeline is implemented once, in **Python**; the R package reads and continues runs and is frozen
(see [Languages](#languages-one-implementation-in-python-d6)). There are two ways to run it:

- **`zeus-run`**, the integrated pipeline: one command from a YAML file, from the study to the
  analysis, with the literature per idea (Levente's workflow), the reviewer panel (Attila's evidence
  review, Yujin's pairwise ranking, novelty), Michelle's treatment review, Max's registered report
  and, with a population file, the experiment; typed Parquet tables, resumable stages, contracts
  checked in CI. See [The unified runner](#the-unified-runner-zeus-run-python).
- **`run_zeus()`** and the step functions below: the original CSV chain, the same in R and Python,
  for working step by step, by hand or in a notebook.

The steps of the CSV chain:

| step | what happens | R / Python function | writes |
|---|---|---|---|
| 0 | research input and survey question: a topic name or a study file | `start_run("affective_polarization")` | `study.yaml`, `literature_review.md` |
| 0b | literature review on the dependent variable (Python; see [The literature review](#the-literature-review)) | `run_literature_review_dependent_variable()` | `literature_review_dependent_variable.md` |
| 1 | idea generation with several models | `generate_ideas()` | `ideas.csv` |
| 2 | repeated peer review of the ideas, ranking | `review_ideas()` | `idea_reviews.csv`, `idea_ranking.csv` |
| 2b | new ideas, learning from the accepted and rejected ones (with reviewer criticism) | `iterate_ideas()` | adds to the three files above |
| 3 | treatment texts for the best ideas, plus a placebo and a true control | `generate_treatments()` | `treatments.csv` |
| 4 | review of the treatments, ranking: an ethics check, then pairwise comparisons of the texts of one idea (Michelle's design) | `review_treatments()` | `treatment_reviews.csv`, `treatment_ranking.csv` |
| 4b | selection: best and worst treatment per idea, placebo, control | `select_design()` | `design.csv` |
| 5 | silicon sample, e.g. 600 people from a census-based population file | `load_population()`, `sample_personas()` | `personas.csv` |
| 5a | room to move: can the arms show anything at all? (a few control answers, reused later; Python, see [Dienes 2019](#what-does-an-idea-predict-dienes-2019-python)) | `check_room()` | `room_check.csv` |
| 5b | silicon respondents answer in the control and treatment groups | `simulate_responses()` | `responses.csv` |
| 6 | basic statistics: each arm vs control, t-test, Holm, CI, Cohen's d, Bayes factor (Python) | `analyze()` | `analysis.csv`, `arm_summary.csv` |
| 6b | figures | `plot_results()` | `plots/*.png` |
| 7 | a registered report per idea, written before any data (Python only; see [Registered reports](#registered-reports-python)) | `generate_reports()` | `reports/<idea_id>.tex` |
| all | every model call, with the exact prompt and answer | (automatic) | `calls.jsonl` |
| all | the trace: every stage, agent, tool and model call as a span with its parent and the entities it read and produced (Python) | (automatic; `zeus.trace` for agents) | `spans.jsonl` |

`run_zeus()` runs steps 0 to 6b in one call; steps 0b and 7 are run on their own.

**One run = one folder.** Each step reads the CSV files of the previous steps and writes its own.
The files are the same in R and Python, so you can start in Python and continue in R (or the
other way round), open any file in Excel, or edit one by hand (for example `design.csv`, to
choose the arms yourself) and continue.

## Status (18 December 2026)

v0.2 (12 December) ran end to end in both languages with offline mock models, and each language
continued the other's runs without a single new model call and with identical statistics. Since
then `main` has merged the TK models through Bifrost and one model call per silicon respondent
(#1), a literature review on the dependent variable (#4), report writing (#5) and Michelle's
treatment prompts and treatment review (#3). On this branch (`balint-integration`) Michelle's prompts
are also copied into both packages, her review is ported to Python, two team branches are merged
(Alexander's idea generation, `idea-generation`: two-step generation, novelty retries, topics, YAML
runs; Yujin's pairwise Bradley-Terry check, `Yujin_branch`), and the code of `ideas_review` is in
(Attila's evidence-based review and ethical prescreening, Bendegúz's embedding novelty; see
[Idea scoring](#idea-scoring-python)). Bálint's Dienes predictions are merged in Python only: ideas
state their predicted effect, `check_room()` runs before the sample and `analyze()` adds Bayes
factors (see [Dienes 2019](#what-does-an-idea-predict-dienes-2019-python)). Ricsi's unified runner
`zeus-run` is merged too: one command from the study to registered-report drafts, with resumable
stages and typed Parquet tables between them; it calls the merged modules, not copies of them (see
[The unified runner](#the-unified-runner-zeus-run-python)). Gena's memory maps are in as code: the
map store, the literature review written from a map, the search over it and the tools that build a
map; the maps themselves are data and are fetched (see [Memory maps](#memory-maps-and-the-literature-review-from-a-map-python)).
Every module that runs offline has a fixture checked against its contract in CI. `zeus-run` now goes on from the registered reports to
the silicon experiment and its analysis when given a population. Levente's literature workflow v2 is pinned at
a commit and run by `zeus-run`'s `r` backend, with its tiers (see [The unified runner](#the-unified-runner-zeus-run-python)).
Its seven-step version is ported to Python (`zeus.litreview`, `python` backend) with Gena's and Levi's
MemoryWiki review on top: HyDE search, supporting and opposing queries, the wiki and its dreams, and
prior-free ideas beside the literature-based ones (see [The literature workflow in Python](#the-literature-workflow-in-python-zeuslitreview)).
Gena's two trained scorers are in as clients (from `Gena_branch`): the idea grader (bad / ok / great),
which `run_zeus(..., idea_grader="tk-idea-grader")` can let count in the order of the ideas, and the
citation predictor for a finished paper, with the service that serves both (see
[Our own scorers](#our-own-scorers-idea-grader-and-citation-predictor-python)). Phase 2, the Zeus Lab platform,
has started in [`platform/`](platform/README.md): its trace store imports run folders, so every run, stage, model
call and file so far can be listed and a `call_id` in a table followed to its prompt and answer, from the
command line, through its API or on its pages (`zeus-lab serve`: runs, a timeline per run, every call with
its prompt and answer, every file with its contract result), and a mock run can be launched from its
Launch page and run by a worker (`zeus-lab worker`). A finished run can be audited without a model: the
Forensic Metascience AI Toolkit's statcheck, GRIM and p/CI checks run on its reports and results, as
findings in the trace and on the run page (`python -m zeus.audit`, see [Forensic audit](docs/audit/FORENSIC.md)). So today:

- **Both languages review treatments Michelle's way** (step 4): an ethics check, then pairwise
  comparisons of the texts of one idea. The Python version is a port of R's: on the same run folder
  it makes no new model calls and writes the same `treatment_reviews.csv`, `treatment_ranking.csv`
  and `design.csv`. Steps 0b and 7 exist in Python only.
- **Michelle's prompts are in effect in both languages.** See [Prompts](#prompts).
- **Tests pass** (18 December, Python 3.10 and 3.13, R 4.3, offline): Python 184 of 184, including the
  test in which Python continues an R run through the treatment review, complete `zeus-run` mock
  runs, Gena's 53 tests of the memory maps and her 16 tests of the scorers (and one of the YAML launcher with the grader), 6 of the literature workflow's adapter 2 of the experiment stages in `zeus-run` and 14 of the contracts on the module fixtures (6 more skip: 3 need a checkout of Ricsi's v1 literature
  workflow, 1 needs R and the workflow's R packages, 2 need `run_zeus(memory_map=)` from `Gena_branch`); R 44 of 44,
  including one in a C locale. Both examples run end to end. On `main` itself, before this branch,
  `test_prompts_in_sync` fails and R's treatment review stops with "prompt needs {{treatment}}".

How it all fits together, in diagrams (the architecture, the pipeline step by step, how the AI
scientist runs one study, the reviewer panel, one model call, what was integrated from which branch,
what comes next): [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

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
Python example audits mechanisms, then expands the surviving ideas without designing the stimulus.
It uses novelty screening and retries only if ideas are missing.
The "effects" in a mock run are noise, and the example population is synthetic (see below).

## Run with the TK's own models (Bifrost)

On the TK network or VPN, with a Bifrost virtual key (ask the Bifrost administrator) and the
gateway address (on the team's documentation site, Reference > API calls; this public repository
does not contain it):

```bash
cp .env.example .env        # then fill in BIFROST_BASE_URL=... and BIFROST_VIRTUAL_KEY=...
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
(`models=["gemini-flash", ...]`). In Python, `zeus.check_room(run, models=["gpt-oss-20b"])` before
`simulate_responses()` checks the room to move first; its calls are reused there
([Dienes 2019](#what-does-an-idea-predict-dienes-2019-python)).

**Stopped or crashed?** `run <- open_run("runs/<folder>")` and run the steps again. Every answer
that is already in `calls.jsonl` is reused for free, also from the other language. Only failed
or new calls are sent.

**Cost.** With the defaults: 20 ideas x 2 reviewers x 5 = 200 review calls. Treatment review:
9 ethics checks x 2 reviewers = 18, plus 6 ordered pairs per idea x 3 ideas x 2 reviewers x 2
replicates (the default) = 72, so 90; with `replicates = 5`, as in the example above,
18 + 180 = 198. Then 600 personas x 8 arms = 4,800 respondent calls (`design = "within"`,
every persona answers in every arm, as in the 2025 script;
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

## The literature review

`literature_review_affective_polarization.md` (Levente's review, PR #4) is the review on the
dependent variable of the example study. In Python,
`zeus.steps.run_literature_review_dependent_variable(run)` copies it into the run folder as
`literature_review_dependent_variable.md`; it always copies this one file, whatever the study.
Report writing (step 7) puts it into its prompt. R reads a `literature_review*.md` file from the
run folder, or a `literature_review:` field in the study file, but no shared prompt uses it yet.


## The literature workflow in Python (`zeus.litreview`)

Gena's and Levi's diagrams (19 December) put the literature in two places: a review of the dependent
variable (broad concept, crystallized concept, known predictors) before the ideas, and for each idea a
review of its mechanism (broad and crystallized predictor, its known consequences, direct evidence for
the link), both writing to a MemoryWiki. Levente's seven steps are exactly these two boxes, so
`zeus.litreview` is a Python port of his workflow (v0.3.5, commit `99bbf9a` of `levente/lit-review-v2`):
the same prompts, schemas, caches, tiers and output files, plus a log of every model call.

```bash
python -m zeus.litreview --work . 1 2 3 --tier fast        # DV review: inputs/outcome.json -> output/outcome/
python -m zeus.litreview --work . 4 5 6 7                   # mechanism review: inputs/mechanism.json -> output/predictor/, output/link/
python -m zeus.litreview.memory --subject "..." --keywords a b --out out/ --map memory_maps/mine
```

`zeus.litreview.memory` is the first diagram: HyDE search (hypothetical abstracts as search probes), the
initial set ranked by closeness to them, supporting and opposing queries written from what the set
claims, expansion, then the papers go into a memory map (created or expanded; papers found by opposing
queries are marked `contradict`) and to Gena's `tools/map_build/wiki.py` (take in, or dream and build
for a new map) and `dream.py`. Those two run unchanged in a work folder next to the map and need
Gena's model keys (`SCICLOUD_API_KEY` or `BIFROST_VIRTUAL_KEY`); without them the commands are written to
`wiki_todo.json` and the stages say `skipped`. In `zeus-run`: `literature_backend: python`, optional
`literature_memory_map: <folder>` (the MemoryWiki review then follows the DV review and every idea's
review), and `idea_sources: [literature, prior_free]` for prior-free ideas beside the literature-based
ones (prior-free ids carry `_pf_`). Levente is still building his own version; this port is to be
corrected against his code when it lands.

## Memory maps and the literature review from a map (Python)

Gena's modules (from `Gena_memory_maps`) stand apart from the steps: no step imports or calls them,
they touch no file of a run, and a test keeps it so. Call them when you want them.

**Memory map** (`zeus.memory_map`): a store of checked literature, one folder per research area in
`memory_maps/`, with one checked row per published paper. Any module can read it (`which_map`,
`find_evidence`, `recall`) and write to it (`add_evidence` for papers, `remember` for notes such as
an idea and its grade or a result). `zeus.map_search` searches a map by embeddings, and
`zeus.idea_evidence` turns the papers closest to a study into a block for the idea prompts (the
option `run_zeus(..., memory_map=...)` that uses it is on `Gena_branch`, not here). The format and
the limits: [`memory_maps/README.md`](memory_maps/README.md). How a map is built, and how to build
one for a new research area: [`tools/map_build/README.md`](tools/map_build/README.md).

**Literature review from a map** (`zeus.map_review.literature_review()`):

```python
from zeus.map_review import literature_review

rev = literature_review(study="examples/affective_polarization/study.yaml")           # the dependent variable
rev = literature_review(study="examples/affective_polarization/study.yaml", idea=idea)  # one idea
rev = literature_review("Does contact with the other side reduce partisan animosity?")  # a question
print(rev["text"])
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
review is written. Its prompts are `prompts/literature_*.txt` (Python only).

**The maps are data, not in git.** Only `memory_maps/README.md` is; the one map so far (affective
polarization, about 900 studies, 11 MB with its index, wiki and dreams) is restored, byte for
byte, from the `Gena_memory_maps` commit `e6c9fb2` and checked against the SHA-256s in
`tools/memory_map_data.json`:

```bash
python tools/fetch_memory_map_data.py            # the whole map, about 11 MB
python tools/fetch_memory_map_data.py evidence   # or some groups: evidence, tables, index, wiki, notes, dreams, ideas-example
python examples/literature_review.py             # then: reviews from the map, no model
```

The tests use a 34-row excerpt that is in git (`examples/literature_review/map_excerpt/`, with the
expected answers in `parity.json`; `python tools/literature_parity.py --check`). Seven tests read
the repository's map and skip without it; CI fetches `evidence` first.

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

## What does an idea predict? (Dienes 2019, Python)

A theory can only be tested if it says how large an effect it expects, in the units of the
measure, and how large the effect could be at most (Z. Dienes, 2019, "How do I know what my theory
predicts?", *Advances in Methods and Practices in Psychological Science* 2(4), 364-377). Zeus uses
the paper in three places, in Python: `r/` is frozen (D6), so R's `analyze()` keeps the t-tests
only and R does not store the predictions, although it sends the same idea prompts.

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

The threshold is `analyze(run, bf_threshold=3)`. The calculation reproduces the worked examples
of the paper (`python/tests/test_stats.py`). Two cautions: the room to move uses the control mean
of the same data, which Dienes accepts because it bounds the effect without being the tested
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
there and copy them into the packages with `python tools/sync_prompts.py`, or use your own folder:
`start_run(..., prompts_dir = "my_prompts")`.

The treatment prompts are Michelle's (PR #3): `treatment_generation.txt`,
`placebo_generation.txt` and `treatment_review.txt`, used by both languages.
`treatment_review.txt` is pairwise (`{{treatment_a}}`, `{{treatment_b}}`): which of two texts of
one idea activates the proposed mechanism more faithfully, and which avoids other mechanisms
better. The ethics check before it is a short fixed message in the code (the same in R and
Python). `report_writing.txt` (step 7) is a Jinja template, read by Python from its package.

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

## Idea scoring (Python)

Three modules from `ideas_review` (Attila, Bendegúz) in `zeus.idea_scoring`; their overview is
[`python/src/zeus/idea_scoring/readme.MD`](python/src/zeus/idea_scoring/readme.MD). They run on
their own for now: how their verdicts combine with `review_ideas()` is step 4.2 of the
integration plan.

- **Evidence-based review** (`evidence_based/run_idea_review.py`): an LLM referee scores each idea
  on theoretical grounding, methodology, logical consistency and ethical compliance, optionally
  against the abstracts of its nearest papers (`--compare-csv`). Settings come from `--config`
  (template: `example_config.yaml`). Keys stay in `.env`: a model from `models.yaml` takes its
  provider's key, and a model given by URL takes `api_key: env:NAME` (or `--api-key env:NAME`).
  A personal `config.yaml` next to the template is ignored by git.
- **Ethical prescreening** (`ethical_prescreening/prescreen.py`): one LLM checks ideas, treatments
  or any text against `ethical_guidelines.txt`.
- **Embedding novelty** (`embedding_novelty/`): without any LLM, how often an idea's mechanism has
  already been combined with the outcome in 2.06 million arXiv abstracts, and the nearest papers.
  It needs its own environment (PyTorch, the embedding model and the arXiv reference; see its
  README). Its validated method is v2.1; the v2.2 code in the folder failed its identification
  gate and is not used for results (see its `AGENTS.md`).

Their data is not in git: the novelty index, the canonical v2.1 reports, the older 56-paper
reference, the method draft and the call logs of the idea test set. One command puts it back
where the code expects it, checking every file against its SHA-256 in
`tools/idea_scoring_data.json`:

```bash
python tools/fetch_idea_scoring_data.py           # all, about 20 MB
python tools/fetch_idea_scoring_data.py reports   # or some groups: index, reports, legacy, draft, test-set-calls
```

The files come from the `ideas_review` commit `d2ddc18`: from this repository's git objects if it
has them, otherwise from GitHub; `--base-url` reads them from a data store with the same paths.
Two tests need the reports and skip without them; CI fetches them first.

## Our own scorers: idea grader and citation predictor (Python)

Gena's two trained classifiers (from `Gena_branch`) are served by our own scorer service, not by
Bifrost. They are not chat models: each takes one text and answers with probabilities. Both have a
name in `models.yaml` (provider `scorer`, address in `ZEUS_SCORER_URL`, key in `ZEUS_SCORER_KEY`
if the service has one), their calls go into `calls.jsonl` like every other call, and a text scored
once is not sent again. A failed call is never guessed. The model name `mock` makes up numbers
offline.

- **Idea grader** (`zeus.idea_grader`, `tk-idea-grader`): a LoRA on Qwen 3.5 9B trained on the ideas
  of published papers, written as intuition, mechanism and design; it says whether the paper behind
  an idea became bad, ok or great by its citations. `grade_ideas(ideas)` grades any table or list
  of ideas into `idea_grades.csv` (`grade`, `label`, `expected_grade` from 0 to 2, `p_bad`,
  `p_ok`, `p_great`, `complete`, `call_id`). In a run, `grade_run_ideas(run)` reads `ideas.csv`:
  the intuition and the plan come from the labelled description ("Intuition: ... Plan: ... Ideal
  outcome: ..."), and the design is the plan written out with the study's control group and
  question. `rank_with_grades(run, weight=0.5)` then lets the grades count in the order of
  `idea_ranking.csv`: who is accepted stays with the reviewers, and among the accepted (and among
  the rejected) ideas the order is the weighted mean of the reviewers' and the grader's positions.
  `run_zeus(..., idea_grader="tk-idea-grader", grade_weight=0.5)` does both after steps 1 and 2b,
  and `tools/run_zeus.py` takes the same two keys in its YAML. Without them nothing changes; if the
  service cannot be reached the ideas get `status = failed` and the order stays the reviewers'.
  With `memory_map=` (Python, called by hand) each idea also gets the closest papers of a map, and
  `remember=True` writes the graded ideas into the map as notes.
- **Citation predictor** (`zeus.citation_predictor`, `tk-paper-scorer`): a LoRA on Qwen 3.5 9B
  trained on the full texts of sociology and political science articles (up to 24,576 tokens); it
  gives a distribution over 0, 1, ... 29, 30 or more citations in 12 months.
  `predict_run_citations(run)` scores the run's `paper.md` (or `report.md`, ...) into
  `citation_predictions.csv`. No step writes a full paper yet, so no step calls it (a test keeps
  it so); it is meant for S14, the paper review.

```bash
python examples/scorers.py                       # offline, made-up numbers
python examples/scorers.py tk-idea-grader        # the served grader (ZEUS_SCORER_URL in .env)
python -m zeus.idea_grader ideas.csv --model tk-idea-grader
python -m zeus.citation_predictor paper.md --model tk-paper-scorer
```

The service is `tools/scorer_service.py` (standard library only, OpenAI chat format). The backends
it loads on the GPU machine, and how to start and check them, are in
[`tools/scorer_backends/`](tools/scorer_backends/README.md); the models and their training stay in
`citation-scorer`. Their contracts: `contracts/examples/idea_grade.contract.yaml` and
`citation_prediction.contract.yaml`.

## Checking the idea reviewers (Python)

Two tools by Yujin, in `zeus.idea_scoring.pairwise`, check whether LLM reviewers tell good ideas
from bad ones:

- **Pairwise Bradley-Terry check** (`bt_ideas_md`). Three judge families compare every pair of the
  idea team's 20-idea test set (intended quality 1 to 10, which the judges never see) in both
  orders. A penalized Bradley-Terry model with a position term per judge ranks the ideas, and the
  ranking is compared with the answer key, with bootstrap intervals and checks such as leave one
  judge out. `--sim` replaces the judges by simulated ones with a known ranking, to check the
  estimation without model calls. A real run makes about 1,140 calls to GenAI4Science
  (`GENAI4SCI_BASE_URL` and `GENAI4SCI_API_KEY` in `.env`); its call log is reused on reruns. The
  test set is [`tests/idea_test_set/`](tests/idea_test_set/README.md); `--ideas` takes another.

  ```bash
  python -m zeus.idea_scoring.pairwise.bt_ideas_md . --sim       # from the repository root
  ```

- **Review reliability** (`review_reliability`). Reads a run's `idea_reviews.csv` (scores per
  idea, reviewer and replicate) and reports the spread of the scores, agreement between reviewers
  (Krippendorff's alpha), the share of score variance due to the ideas themselves, and
  accept/reject agreement. It writes `idea_reviews_reliability.csv` and `.md` next to the table.
  (`treatment_reviews.csv` now holds pairwise verdicts, not scores, so there is nothing to read
  there.)

  ```bash
  python -m zeus.idea_scoring.pairwise.review_reliability runs/<run>/idea_reviews.csv
  ```

## The unified runner (`zeus-run`, Python)

Ricsi's `zeus.unified` runs a study from setup to registered-report drafts, and with a population
file on through the silicon experiment to the analysis, in one command, from a YAML file, and resumes
a run where it stopped. Its stages are setup, concept (the literature on the outcome), ideas, review,
treatments and reports, then sample, room, responses and analysis (step 1.9; only when the settings
name `population`), and they call the modules above: the two-step idea
generation, a literature review per idea, Attila's evidence-based review, Yujin's pairwise
Bradley-Terry ranking, the embedding novelty score (when a v2.1 instrument is configured),
Michelle's treatment review and Max's report writer. Between stages it writes typed Parquet tables
(`ideas.parquet`, `idea_scores.parquet`, `treatment_reviews.parquet`, ...; schemas in
`zeus/artifacts.py`) and checks that every id in them points at a row that exists. `manifest.json`
holds the status of each stage, a fingerprint of the settings, prompts and code (a changed setting
needs a new `run_id`) and the commits of the merged branches.

```bash
zeus-run examples/zeus_mock.yaml --through ideas   # mock models, offline; stops after the ideas
zeus-run examples/zeus_mock.yaml                   # continues the same run to the analysis
python tools/render_zeus_run.py runs/unified-mock-michelle   # writes results.html into the run
```

The literature comes from one of five backends: `fixture` (synthetic, the default of mock runs),
`provided` (a finished review file and no searches;
[`examples/zeus_live.yaml`](examples/zeus_live.yaml) uses the affective polarization review),
`python` or `python-mock`, which run the Python port of Levente's seven-step workflow in the process
(see [The literature workflow in Python](#the-literature-workflow-in-python-zeuslitreview)), and
`r` or `r-mock`, which run Levente's R workflow v2 with `Rscript` (`r-mock` mocks its model answers,
not its searches). The workflow keeps its own history on `levente/lit-review-v2`; Zeus pins one
commit of it (`tools/literature_workflow.json`, step 1.8 of the roadmap) and restores it:

```bash
python tools/fetch_literature_workflow.py        # the pinned commit into modules/literature_workflow/
```

`ZEUS_LITERATURE_WORKFLOW` can name another checkout instead (for example Levente's own, with its
key files). `literature_tier: fast | middle | slow` sets how much the workflow reads (fast: about 20
minutes, middle: an hour, slow: hours; its `run_workflow.R` says what each reads). Keys: the
workflow's own files (`.key` for Semantic Scholar, `.env` for its language model, ...) or, if it has
none, `S2_API_KEY`, `OPENALEX_API_KEY`, `CORE_API_KEY` and `ZEUS_LITERATURE_BASE_URL`,
`ZEUS_LITERATURE_API_KEY`, `ZEUS_LITERATURE_MODEL` from `.env`; they are put in the work folder for
the run only. The workflow's model calls are not logged in `calls.jsonl` and do not count towards
`max_calls`. Each evidence folder keeps the workflow's own files (codings, codebook, searches) in
`workflow_files/` and records the workflow's commit and tier. With
`structured_outputs: true` the treatment, ethics, pairwise and report calls send a JSON schema, and
`calls.jsonl` records whether each answer matched it (`json_valid`).

**The experiment stages.** After the registered reports (written before any data), a run with
`population: <file>` in its YAML draws `n_personas` people (default 600; `personas.parquet` keeps the
file's columns), checks the room to move on the control answers of the first `room_pilot` personas
(default 50; the counts of `floor` and `exceeds_room` flags go into `manifest.json`), lets the
`respondents` models answer in every arm (`respondent_design: within`, or `between`) and analyses
each arm against the control (t-tests, Holm, Bayes factors; `analysis.parquet`, `arm_summary.parquet`,
`plots/`). The calls of the room check are reused by the responses. Without `population` nothing
changes: the run ends with the reports.

The contracts of the steps are in [`contracts/`](contracts/README.md): what each stage reads and
writes, and `check_contract.py`, which checks a run folder against a contract. Every module that
runs offline has a fixture in `fixtures/`, a small run folder made by the real code with mock models
(`python tools/make_fixtures.py`); `contracts/fixtures.yaml` says which contract is checked on which
fixture, and `python tools/check_fixtures.py` checks them all (the CI jobs `contracts` and
`mock-e2e`, which also makes them afresh).

## Files of a run

| file | one row per | main columns |
|---|---|---|
| `ideas.csv` | idea | `idea_id`, `round` (0 = first batch, 1+ = iteration), `model`, `title`, `mechanism`, `description`, `predicted_direction`; in Python also `predicted_effect`, `max_effect`, `effect_reasoning` |
| `idea_reviews.csv` | review | `idea_id`, `reviewer`, `replicate`, scores, `overall`, `confidence`, `score` (= overall x confidence), `ethics_concern`, `decision`, `weaknesses` |
| `idea_ranking.csv` | idea | `n_reviews`, `n_accept`, `mean_score`, `ethics_flags`, `rank`, `status` (accepted = majority accept, no ethics flag) |
| `treatments.csv` | text | `arm_id`, `arm_type` (treatment / placebo / control), `idea_id`, `text`, `n_words` |
| `treatment_reviews.csv` | R: comparison of two texts; Python: review | R: `idea_id`, `arm_a`, `arm_b`, `reviewer`, `replicate`, `winner_mechanism`, `winner_purity`, `winner` (A / B / TIE), `reason`. Python: as for ideas |
| `treatment_ranking.csv` | text | R: `n_matches`, `wins`, `mean_score` (share of comparisons won), `ethics_flags`, `rank`, `status` (only the winner of each idea is accepted). Python: as for ideas |
| `design.csv` | arm in the experiment | `arm_id`, `role` (best / worst / placebo / control), `text` |
| `personas.csv` | sampled person | `persona_id` + the population columns |
| `room_check.csv` (Python) | model x arm | `n_pilot`, `mean_control`, `sd_control`, `room_to_move`, `n_per_arm`, `expected_se`, `predicted_effect`, `max_effect`, `flags` (floor / exceeds_room) |
| `responses.csv` | answer | `persona_id`, `arm_id`, `role`, `model`, `design`, `code`, `status` (ok / failed), `raw` |
| `arm_summary.csv` | model x arm | `n`, `n_failed`, `mean`, `sd`, `ci_low`, `ci_high` |
| `analysis.csv` | model x arm vs control | `test`, `diff`, `effect_toward_goal`, `ci_low`, `ci_high`, `t`, `df`, `p`, `p_holm`, `significant`, `cohens_d`, `review_score`; in Python also `room_to_move`, `h1_scale`, `bf`, `log10_bf`, `bf_conclusion`, `rr_low`, `rr_high`, `idea_max_effect`, `bf_idea` |
| `calls.jsonl` | model call | `call_id` (cited by the CSVs), stage, model, messages, output, status, error, tokens |
| `idea_grades.csv` (Python, opt-in) | idea | `grade` (0 bad, 1 ok, 2 great), `label`, `expected_grade`, `p_bad`, `p_ok`, `p_great`, `complete`, `status`, `call_id`; with grades, `idea_ranking.csv` also gets `rank_reviewers`, `grade`, `expected_grade` |
| `citation_predictions.csv` (Python, by hand) | paper | `predicted`, `p_predicted`, `expected`, `p_cited`, `classes`, `p`, `call_id` |
| `literature_review_dependent_variable.md` | run | the literature review used by step 7 (Python) |
| `reports/<idea_id>.tex` | idea | the registered report (Python) |

A failed answer is never guessed: it gets `status = failed` and is left out of the statistics
(`n_failed` in `arm_summary.csv`).

## Repository layout

```
prompts/            shared prompt files
models.yaml         model names -> providers (no keys)
examples/           topics (<topic>/study.yaml), synthetic population, run_r.R, run_python.py,
                    literature_review.py, memory_map.py (+ literature_review/: the map excerpt)
memory_maps/        literature maps (README.md in git; the maps are fetched, see Memory maps)
configs/            YAML run configurations for tools/run_zeus.py
r/                  R package (R/, tests/testthat/)
python/             Python package (src/zeus/, tests/; src/zeus/templates/: the report template;
                    src/zeus/idea_scoring/: evidence-based review, ethical prescreening, embedding
                    novelty, and pairwise/: Yujin's Bradley-Terry check and review reliability;
                    src/zeus/unified.py, artifacts.py, literature.py: the unified runner zeus-run;
                    src/zeus/memory_map.py, map_review.py, map_search.py, idea_evidence.py: maps;
                    src/zeus/idea_grader.py, citation_predictor.py, served_scorer.py: our scorers)
tests/idea_test_set/  20 ideas of known quality (the answer key for the reviewers)
contracts/          contracts of the steps: examples, template, check_contract.py, fixtures.yaml
fixtures/           module fixtures made with mock models (tools/make_fixtures.py), checked against contracts
tools/              sync_prompts.py, run_zeus.py, check_idea_novelty.py, check_hygiene.py,
                    make_synthetic_population.py, fetch_idea_scoring_data.py (+ its manifest),
                    render_zeus_run.py + zeus_run.html (run viewer), run_zeus_live,
                    fetch_memory_map_data.py (+ its manifest), literature_parity.py, map_readme.py,
                    map_build/ (the scripts that build a memory map, and topic files for further maps),
                    scorer_service.py + scorer_backends/ (the service of our two scorers),
                    fetch_literature_workflow.py, pin_literature_workflow.py (+ literature_workflow.json),
                    devlog/ (the alpha dev log: every commit on every branch, summarized by a model)
modules/literature_workflow/   Levente's workflow at its pinned commit (fetched, not in git)
docs/ARCHITECTURE.md   Zeus in diagrams (Mermaid; GitHub draws them)
docs/integration/   the integration plan (see below)
deprecated/         v0.1 contracts + validator, for later integration
REPORT_WRITING.md   how step 7 works and what it still lacks
literature_review_affective_polarization.md   the literature review that step 0b copies
```

Tests: `Rscript -e 'testthat::test_local("r")'` and `cd python && pytest`. The Python tests also
run R on the same run folder when R and the R package are installed. `test_prompts_in_sync` checks
that the package copies equal `prompts/`. CI (`.github/workflows/ci.yml`) runs all of this on every
push to `balint-integration`, both examples with the mock models, `tools/check_hygiene.py` (no large
or data files, no machine addresses, no keys) and gitleaks. A second workflow
(`.github/workflows/devlog.yml`) writes the alpha dev log after every push: every new commit on any
branch, summarized for developers and as a digest for the leadership ([tools/devlog](tools/devlog/README.md)).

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
the plan, each as a commit of its own: Michelle's prompts in both packages (P0.3), CI (P0.5), no
machine addresses in the repository (P0.7) and the first port from R (step 1.0).

## Languages: one implementation, in Python (D6)

The rule this branch follows (decision D6, [07](docs/integration/07_GOVERNANCE.md), section 6; the
owners' approval is still open):

- **The pipeline has one implementation, in Python.** New steps, and changes to steps, go into the
  Python package. `zeus-run` and `run_zeus()` both call it.
- **R code joins in one of two ways.** As a *contract module*: it stays in R, keeps its own home and
  history, and Zeus runs it with `Rscript` on the files of its contract, at a pinned commit (Levente's
  literature workflow, step 1.8). Or as a *port*: it is ported once to Python and checked by replaying
  its model calls, so the Python version makes no new call and writes the same tables (Michelle's
  pairwise treatment review, step 1.0; the CI step `port-check`).
- **The R package `r/` is frozen.** It still runs the CSV chain and reads and continues runs made in
  Python (and Python continues R's), so existing R scripts keep working; it gets no new features.
  Python-only today: steps 0b and 7, the room check and Bayes factors, the scorers, the memory maps
  and `zeus-run`.
- **No R-to-Python compiler** in the build, and no second implementation of a step.
