# 02 Pipeline reference: the survey-experiment pipeline as it is

One run of the AI Scientist v1 is one **survey experiment**: from a research target (a dependent variable and
the survey question that measures it) to ideas, treatments, a silicon sample, statistics and a written
report. This page lists every stage, which code implements it on which branch, and the files it reads and
writes. Stage numbers (S0-S14) are new; they are used in all documents of this folder and proposed for the
contracts and the platform.

Legend for "State": **main** = on `main`; **branch** = only on a branch; **unified** = wired into Ricsi's
`zeus-run`; **gap** = nothing implements it.

## 1. Overview

```mermaid
flowchart TB
  subgraph PRE["Before the experiment (registered report)"]
    S0["S0 Setup<br/>study.yaml"] --> S1["S1 Concept literature<br/>(DV)"]
    S1 --> S2["S2 Idea generation"]
    S2 --> S3["S3 Idea literature<br/>(predictor, link)"]
    S3 --> S4["S4 Idea review<br/>rubric · evidence · novelty · pairwise · ethics · grader"]
    S4 -- "feedback" --> S4b["S4b Iteration"]
    S4b --> S3
    S4 --> S5["S5 Treatments<br/>+ placebo + control"]
    S5 --> S6["S6 Treatment review<br/>ethics + pairwise"]
    S6 --> S7["S7 Design selection<br/>design.csv"]
    S7 --> S8["S8 Registered report<br/>(pre-data draft)"]
  end
  subgraph EXP["The experiment"]
    S9["S9 Room check<br/>(pilot)"] --> S10["S10 Silicon sample<br/>personas.csv"]
    S10 --> S11["S11 Responses<br/>responses.csv"]
    S11 --> S12["S12 Analysis<br/>t-tests, Holm, Bayes factors, plots"]
  end
  subgraph POST["After the experiment"]
    S13["S13 Results paper<br/>(GAP)"] --> S14["S14 Paper review<br/>citation scorer · reviewer"]
    S14 -- "revise" --> S13
  end
  S7 --> S9
  S8 --> S13
  S12 --> S13
  EV[("Evidence store<br/>memory maps · coded studies")] -.-> S1 & S3 & S4 & S8 & S13
```

Ricsi's unified pipeline (`zeus-run`) covers **S0-S8**. `main`'s `run_zeus()` covers S2, S4, S4b, S5-S7,
S10-S12. Nothing runs S0 to S12 in one go yet, and S13 does not exist.

## 2. Cross-cutting files of a run

| File | Written by | What it is |
|---|---|---|
| `study.yaml` | the user, copied by `start_run()` | The research target. Fields: `study_id`, `dv_name`, `survey_question`, `response_options`, `reverse_coded`, `concept_definition`, `goal` (increase / decrease), `treatment_words`, `persona` |
| `calls.jsonl` | `zeus.llm` (Python and R) | One line per model call: `call_id`, `cache_key`, `time` (end, UTC), `stage`, `model`, `model_id`, `temperature`, `max_tokens`, messages, output, `status`, `error`, `latency_s`, `prompt_tokens`, `completion_tokens`. **Also the cache**: a call with the same `cache_key` is never sent twice, in either language |
| `manifest.json` | `zeus.unified` | Run fingerprint, source revisions of the merged code, stage status (`complete`, `partial`, `failed`, `budget_exhausted`, `no_eligible_ideas`), model call count, last error |
| `run_settings.json` | `zeus.unified` | The resolved run configuration |
| `literature_llm_requests.jsonl` | `zeus.literature` (R backend) | Model calls of the R literature workflow, logged apart from `calls.jsonl` |

Model calls outside `calls.jsonl` (not traceable today): Levente's R workflow when run on its own (its
caches are per study in `output/`), Gena's map builders (`tools/map_build/`, own cache), agu and Attila's
reviewer (`reviews_raw.jsonl`), Yujin's BT (own logs), Bendegúz's novelty scorer (no model calls).

## 3. Stage by stage

### S0 Setup

| | |
|---|---|
| Function | `start_run(study, root, run_id, models, prompts_dir, workers, max_calls)` (Python `zeus/run.py`, R `R/run.R`); `open_run(dir)` to resume |
| Branches | **main**; `idea-generation` adds named topics (`studies/<topic>/study.yaml` in both packages) and YAML run configs (`configs/*.yaml`, `tools/run_zeus.py`); **unified** adds `run_settings.json`, `manifest.json` and the fingerprint check |
| Input | `study.yaml`, `models.yaml`, `.env`, prompts folder |
| Output | run folder `runs/<run_id>/` with `study.yaml` |
| Models | none |
| Open | Three versions of `affective_polarization/study.yaml` exist (Gena's `examples/`, `idea-generation`'s `studies/`, Ricsi's). One canonical study registry is needed. The sketch lists `treatment/mechanism?` and `persona` as setup fields: `persona` exists; a mechanism is an output of S2, not an input |

### S1 Concept literature (the dependent variable)

Three implementations. The unified pipeline selects one with `literature_backend`.

| Implementation | Branch | Function | Input | Output | Cost |
|---|---|---|---|---|---|
| Levente's R workflow, step 1 | `levente/lit-review-v2` (v2), vendored v1 in `ricsi/contract-examples` (`zeus/literature_r/`; not merged in 1.5: the unified runner finds the workflow through `ZEUS_LITERATURE_WORKFLOW`) | `Rscript run_workflow.R 1 --tier fast\|middle\|slow` | `inputs/step1_concept.json` (concept, definition, desired direction, survey item) | `output/step1_concept/`: `report.md` (16 sections), `result.json`, `generated.json`, `all_papers.csv`, `key_papers.bib`, `explanations_coded.json`, `explanation_findings.csv`, `explanation_clusters.csv`, `predictor_clusters.json`, `future_directions.json`, `explanations_synthesis.json`, `directions_themes.json`, `search_cache/`, `output/fulltext/` | 30 min (fast, capped) to many hours (slow); see [03](03_LITERATURE_PERFORMANCE.md) |
| A finished review, provided | **main** (PR #4) | `run_literature_review_dependent_variable(run, source)` | `literature_review_affective_polarization.md` | `literature_review_dependent_variable.md` in the run | none |
| Gena's memory map | `Gena_memory_maps`, code on `balint-integration` since 1.6 | `zeus.map_review.literature_review(memory_map, study=...)` | `memory_maps/<map>/` (data: `tools/fetch_memory_map_data.py`) | `literature_review.md`, `literature_rows.csv`, `literature_review.json`; `status`, `coverage`, `checks` | seconds without a model (evidence digest), one model call with `model=` |

Unified: `Literature(run, backend="provided"|"fixture"|"r"|"r-mock").review()` → `evidence` table and the
concept summary file.

### S2 Idea generation

| | |
|---|---|
| Function | `generate_ideas(run, models, n, batches, temperature)` (**main**, both languages). `idea-generation`: `generate_ideas(..., idea_prompts=["propose_mechanisms", "design_experiments"], idea_novelty_attempts=k)` with `_novel_mechanisms()`, deduplication and typicality checks |
| Prompts | `idea_generation.txt` (main); `propose_mechanisms.txt`, `design_experiments.txt`, `idea_novelty.txt` (`idea-generation`, also in Ricsi's branch) |
| Input | `study.yaml`, S1 summary (`literature_review_dependent_variable.md`, or the concept file in unified runs) |
| Output | `ideas.csv`: `idea_id`, `round` (0 = first batch), `model`, `title`, `mechanism`, `description`, `predicted_direction`, `call_id`. Unified adds `revision`, `parent_idea_id`, `parent_revision`. `balint/dienes-predictions` adds `predicted_effect`, `max_effect`, `effect_reasoning` (on `balint-integration` since 1.4, Python only; both idea paths and the iteration) |
| Other idea sources | Gena's dreams write `memory_maps/<map>/ideas/<date>-<model>/ideas.csv` and `IDEAS.md`, with "twins" (already published) checked on Semantic Scholar. These are research output, not a pipeline stage yet |
| Models | `tk-qwen` (generation), GLM 5.3 on GenAI4Science in Ricsi's live config, any `models.yaml` name |

### S3 Idea literature (per idea: the predictor and its link to the DV)

| Implementation | Branch | Function | Output |
|---|---|---|---|
| Levente step 2 (predictor, any outcome) | `levente/lit-review-v2` | `Rscript run_workflow.R 2` with `inputs/step2_mechanism.json` | `output/step2_predictor/`: `generated.json`, `result.json`, `report.md`, `all_papers.csv`, `key_papers.bib` |
| Levente step 3 (predictor → concept) | same | `Rscript run_workflow.R 3` | `output/step3_link/`: `report.md`, `result.json`, `generated.json`, `coded_studies.csv`, `candidates.csv`, `key_papers.bib`, `coded_papers.json`, `synthesis.json`, `search_meta.json` |
| Gena's map, short review per idea | `Gena_memory_maps`, on `balint-integration` since 1.6 | `literature_review(memory_map, study=..., idea=...)`; idea notes `idea_notes/I*.md` | as in S1 |
| Unified | `ricsi/contract-examples`, on `balint-integration` since 1.5 | `literature.review(concept=concept, idea=idea)` per idea and review round | `evidence` table rows (`evidence_id`, scope idea) |

**Where the literature text goes** (the "?" on the sketch): today into the idea review in the unified
pipeline (`unified_review.evidence_reviews` receives it). It should also go into S8 (the registered report's
theory section, with `key_papers.bib` as its bibliography; `REPORT_WRITING.md` lists this as a TODO and the
BibTeX handling is commented out) and into S13.

### S4 Idea review

Seven reviewers exist. Each answers a different question; they are complements, not alternatives.

| Reviewer | Question | Branch | Function / entry point | Output | Models |
|---|---|---|---|---|---|
| Rubric review (TESS-style sheet) | Is it original, sound, promising? accept/reject | **main** | `review_ideas(run, reviewers, replicates)`, `rank_reviews()` | `idea_reviews.csv`, `idea_ranking.csv` (`status` accepted = majority accept and no ethics flag) | `tk-mistral`, `tk-gemma` |
| Ethical prescreening | Is it acceptable to run? | `ideas_review` | `idea_scoring/ethical_prescreening/prescreen.py` with `ethical_guidelines.txt` (test principles) | prescreen table | configurable (OpenAI-compatible) |
| Evidence-based review (8 dimensions) | Novelty, literature differentiation, testability, soundness, ... given the evidence | `ideas_review` (Attila's fork of agu); copy in Ricsi | `evidence_based/run_idea_review.py` (YAML config) | `reviews.csv`, `reviews_raw.jsonl`, `comparisons.csv/json`, `idea_summary.csv`, `report.md`, `run_meta.json` | GLM 5.3 |
| Embedding novelty | Has anyone combined this mechanism with this outcome? | `ideas_review` (Bendegúz) | `embedding_novelty/run_pipeline.sh` (stages `ref validate anchors neighbors unscored abstracts`) | `reports/novelty_scores.csv`, `idea_neighbors*.csv`, `idea_neighbor_abstracts.csv` | none (gte-base on CPU, 2.06 M arXiv abstracts) |
| Pairwise Bradley-Terry | Which idea is better, relative to the others? | `Yujin_branch`; copy in Ricsi | `tools/bt_idea_review/bt_ideas_md.py`, `review_reliability.py` | BT scores, bootstrap intervals, reliability checks | three families (Qwen, Gemma, gpt-oss) |
| Idea grader (trained) | bad / ok / great | `Gena_branch` | `zeus.idea_grader.grade_ideas()` via `tk-idea-grader` (scorer service) | `idea_grades.csv` | own classifier on GPU |
| Testability (Dienes) | Does it state a predicted effect and a maximum? | `balint/dienes-predictions` (on `balint-integration` since 1.4, Python only) | reviewers rate `testability` (1-4) | in `idea_reviews.csv` | as rubric |

Unified: `unified_review.py` combines evidence reviews, pairwise judgments and novelty into `idea_scores`,
`pairwise_judgments`, `selection_feedback` (status `eligible` / `selected`, rank, feedback).

Caveat on embedding novelty: its reference corpus is **arXiv** (2007-2024). arXiv covers economics,
computer science and some computational social science, but little of the political-psychology literature
on affective polarization. A "novel" verdict there means "not combined on arXiv". The same method on the
evidence store's corpus (OpenAlex / Semantic Scholar abstracts of the field) would answer the real question.

### S4b Iteration

| | |
|---|---|
| Function | `iterate_ideas(run, model, reviewers, replicates, max_attempts, n_accepted)` (**main**); unified: `_new_idea()` per feedback round, `iteration_rounds`, `eligible_target` |
| Input | ideas with their reviews and rankings; criticism text (`_feedback()`) |
| Output | new rows in `ideas.csv` with `round >= 1` and the review files |

### S5 Treatments

| | |
|---|---|
| Function | `generate_treatments(run, model, top_k, n_per_idea, ideas, placebo)` (**main**, both languages; R prompts updated by Michelle) |
| Unified | on `ricsi/contract-examples`, `treatment_backend: r` called R through `r_treatments.py` → `r/unified_treatments.R`; on `balint-integration` (1.5) the unified runner calls Python's `generate_treatments()`, `review_treatments()` (the port of Michelle's review) and `select_design()`; the R bridge was not merged (D6) |
| Input | selected ideas, `study.yaml` (`treatment_words`) |
| Output | `treatments.csv`: `arm_id`, `arm_type` (treatment / placebo / control), `idea_id`, `text`, `n_words`, `model`, `call_id` |
| Prompts | `treatment_generation.txt`, `placebo_generation.txt` (no invented facts; plain language for the general population) |

### S6 Treatment review

| | |
|---|---|
| R (**main**, PR #3) | `review_treatments()`: an ethics call per text and reviewer (`stage = treatment_ethics`; flags deception, harm, invented facts) → texts flagged are dropped; then pairwise comparison within an idea by two criteria (faithful activation of the mechanism, exclusion of confounding mechanisms) → a winner |
| Python (**main**) | still the rubric review; **out of date** against R and against the changed shared prompt. On `balint-integration` it is a port of R's (same calls, same tables; [08](08_ROADMAP.md), 1.0) |
| Unified | pairwise in R: `treatment_pairwise_judgments` (`winner_mechanism`, `winner_purity`, `winner`) |
| Output | `treatment_reviews.csv`, `treatment_pairwise_judgments.csv`, `treatment_ranking.csv` |

### S7 Design selection

`select_design(run, worst, placebo)` (**main**, both languages) → `design.csv`: `arm_id`, `role`
(best / worst / placebo / control), `text`. Editable by hand before S9.

### S8 Registered report (pre-data)

| | |
|---|---|
| Function | `generate_reports(run, ...)`, `generate_report(run, research_idea_id, ...)`, `query_report_fields()` (Python, **main**, PR #5); unified `_reports()` |
| Input | `ideas.csv`, `design.csv`, `literature_review_dependent_variable.md` |
| Output | `reports/<idea_id>.tex` from `templates/report.tex.template`: title, introduction, theory (one hypothesis), methods |
| Missing (`REPORT_WRITING.md`) | mechanism literature in the prompt, PDF compilation, leaving rejected ideas out, a real author, R version, a place in `run_zeus()`; BibTeX commented out |

This is the "Write" box of the sketch. It is a **proposal written before the data**, the first report of the
AI Scientist. The paper after the data is S13.

### S9 Room check (pilot)

`check_room(run, models, n=50, design)` (`balint/dienes-predictions`, on `balint-integration` since 1.4,
Python only): the first n personas answer without a stimulus; arms whose expected standard error is at
least half the room to move, or whose predicted effect exceeds the room, are flagged. Its calls are reused
by S11.

### S10 Silicon sample

`load_population(source)`, `sample_personas(run, population, n=600, seed, weight_column)`,
`render_persona(row, study)` (**main**, both languages) → `personas.csv`. The example population
(`examples/population_synthetic_us.csv`) is fake; the census-based file is still to be chosen (the
mkdocs page names ANES). Validation of silicon answers against real ones is not built (noosphere's metrics
are the candidate).

### S11 Responses

`simulate_responses(run, models, design="within"|"between", seed)` (**main**) → `responses.csv`:
`persona_id`, `arm_id`, `role`, `model`, `design`, `code`, `status`, `raw`. Cost: 600 personas x 8 arms =
4,800 calls within subjects, 600 between. `tk-mistral` (16 parallel requests) is the respondent model.

### S12 Analysis

`analyze(run, alpha)` (**main**): each arm against control, Welch or paired t-test, Holm, CI, Cohen's d,
`effect_toward_goal` → `analysis.csv`, `arm_summary.csv`. `plot_results(run)` → `plots/*.png`.
`balint/dienes-predictions` adds `log_bf_half_normal()`, `robustness_region()`, `room_to_move()`, a Bayes
factor per arm (`bf`, conclusion H1 / H0 / insensitive) and `bf_idea` with the idea's own `max_effect`
(on `balint-integration` since 1.4, Python only: R's `analyze()` keeps the t-tests).

### S13 Results paper (gap)

Nothing writes a paper from the registered report (S8), the design (S7) and the results (S12). Proposal: a
module that takes the S8 `.tex` as the front half, adds results, discussion and limitations from
`analysis.csv`, `arm_summary.csv`, plots and the evidence store, and outputs `paper.tex` / `paper.md` in the
anonymized form the citation scorer was trained on (`[AUTHOR]`, `[JOURNAL]`, `[CITATION]`, no reference
list) next to the human-readable version.

### S14 Paper review

| Reviewer | State | Entry point |
|---|---|---|
| Citation scorer (12-month citations, 31 levels) | trained model; client and service on `Gena_branch` | `zeus.citation_predictor.predict_run_citations(run, paper, model="tk-paper-scorer")` → `citation_predictions.csv` (`predicted`, `p_predicted`, `expected`, `p_cited`, `classes`, `p`, `call_id`) |
| Manuscript reviewer (LLM panel) | not in our repositories (agu's methodology mentions a CJSSP manuscript-review pipeline) | - |
| Loop back to S13 | open question in the contract: "Should a low prediction send the paper back, and how many times?" | - |

## 4. Function index

| Function | Python | R | Branch | Stage |
|---|---|---|---|---|
| `start_run`, `open_run` | `run.py` | `run.R` | main | S0 |
| `run_zeus` | `pipeline.py` | `pipeline.R` | main | S2-S12 |
| `run_unified`, `zeus-run` | `unified.py` (on `balint-integration` since 1.5) | - | ricsi | S0-S8 |
| `run_literature_review_dependent_variable` | `steps.py` | - | main | S1 |
| `Literature.review` | `literature.py` (on `balint-integration` since 1.5; the R workflow from `ZEUS_LITERATURE_WORKFLOW`) | (calls R) | ricsi | S1, S3 |
| `literature_review`, `which_map`, `find_evidence`, `add_evidence`, `remember`, `recall` | `map_review.py`, `memory_map.py` (on `balint-integration` since 1.6; also `map_search.py`, `idea_evidence.py`) | - | Gena_memory_maps | S1, S3, evidence store |
| `run_workflow.R` steps 1-3 | - | `R/step1_concept.R`, `R/step1_explanations.R`, `R/step2_predictor.R`, `R/step3_link.R` | levente/lit-review-v2 | S1, S3 |
| `generate_ideas` | `steps.py` | `steps.R` | main, idea-generation | S2 |
| `review_ideas`, `rank_reviews` | `steps.py` | `steps.R` | main | S4 |
| `prescreen` | `idea_scoring/ethical_prescreening/prescreen.py` (on `balint-integration` since 1.3) | - | ideas_review | S4 |
| `run_idea_review` | `idea_scoring/evidence_based/run_idea_review.py` (on `balint-integration` since 1.3) | - | ideas_review, ricsi | S4 |
| `score_ideas`, `neighbors` | `idea_scoring/embedding_novelty/*.py` (on `balint-integration` since 1.3) | - | ideas_review | S4 |
| `bt_ideas_md` | `tools/bt_idea_review/` (on `balint-integration`: `idea_scoring/pairwise/`, as in ricsi) | - | Yujin_branch, ricsi | S4 |
| `grade_ideas` | `idea_grader.py` | - | Gena_branch | S4 |
| `iterate_ideas` | `steps.py` | `steps.R` | main | S4b |
| `generate_treatments` | `steps.py` | `steps.R` | main | S5 |
| `review_treatments` | `steps.py` (rubric, outdated; on `balint-integration` the port of R's) | `steps.R` (ethics + pairwise) | main | S6 |
| `select_design` | `steps.py` | `steps.R` | main | S7 |
| `generate_reports`, `generate_report` | `report_writing.py` | - | main | S8 |
| `check_room` | `steps.py` | - (frozen, D6) | balint/dienes-predictions (on `balint-integration` since 1.4) | S9 |
| `load_population`, `sample_personas`, `render_persona` | `population.py` | `population.R` | main | S10 |
| `simulate_responses` | `steps.py` | `steps.R` | main | S11 |
| `analyze`, `plot_results` | `stats.py`, `plots.py` | `stats.R`, `plots.R` | main (+ Bayes factors in Python, since 1.4) | S12 |
| `predict_run_citations` | `citation_predictor.py` | - | Gena_branch | S14 |
| `chat`, `chat_many` | `llm.py` | `llm.R` | main | all |

## 5. Gaps, in order of importance for v1

1. **S9-S12 are not in the unified pipeline.** The survey experiment itself has to be wired after S7.
2. **S13 results paper** does not exist.
3. **One evidence store** instead of three literature codes ([04](04_TARGET_ARCHITECTURE.md), section 3.4).
4. **Python S6** behind R; prompts out of sync on `main` (fixed on `balint-integration`, [08](08_ROADMAP.md) P0.3).
5. **Real population file** for S10 and a validation of silicon answers.
6. **Selection policy** across seven idea reviewers: who decides, with which weights, how ties are broken
   (open question of Ricsi's `integration_handoffs` contract).
7. **IDs and revisions**: positional `idea_id`s on `main`, revisions in unified; one scheme for all modules.
