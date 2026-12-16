# Pipeline map: the AI Scientist v1 (survey experiment)

This page maps the pipeline of the AI Scientist's first version (one **survey experiment**, from a research
target to a reviewed paper) to the code that exists: which function, on which branch or repository, reads and
writes what, and what is still missing.

!!! abstract "State of 16 December 2026, evening"

    - Most of the work of the hackathon is on **ten branches** of `css-tk-zeus`, not on `main`. `main` has Zeus
      v0.2 plus the literature review (#4), report writing (#5) and Michelle's treatment review (#3).
    - Ricsi's **unified pipeline** (`zeus-run`, branch `ricsi/contract-examples`) runs stages S0-S8 with
      contracts for every hand-off. The experiment itself (S9-S12) runs on `main` but is not yet wired into it.
    - The **results paper (S13) does not exist**. "Report writing" on `main` is the registered report, written
      before the data (S8).
    - `css-tk-zeus` is **public** since 16 December: no keys, no internal addresses in it.
    - The full reference, the integration plan and the platform design are in `css-tk-zeus`,
      [`docs/integration/`](https://github.com/TK-Computational-Social-Science/css-tk-zeus/tree/claude/focused-tesla-g5fmcf/docs/integration).

## The pipeline

```mermaid
flowchart TB
  subgraph PRE["Before the experiment"]
    S0["S0 Setup<br/>study.yaml"]:::main --> S1["S1 Concept literature (DV)"]:::branch
    S1 --> S2["S2 Idea generation"]:::branch
    S2 --> S3["S3 Idea literature<br/>(predictor, link to DV)"]:::branch
    S3 --> S4["S4 Idea review<br/>7 reviewers"]:::branch
    S4 -- feedback --> S4b["S4b Iteration"]:::main
    S4b --> S3
    S4 --> S5["S5 Treatments<br/>+ placebo + control"]:::main
    S5 --> S6["S6 Treatment review<br/>ethics + pairwise"]:::main
    S6 --> S7["S7 Design selection"]:::main
    S7 --> S8["S8 Registered report<br/>(pre-data)"]:::main
  end
  subgraph EXP["The experiment"]
    S9["S9 Room check (pilot)"]:::branch --> S10["S10 Silicon sample"]:::main
    S10 --> S11["S11 Responses"]:::main
    S11 --> S12["S12 Analysis<br/>t-tests, Holm, Bayes factors"]:::main
  end
  subgraph POST["After the experiment"]
    S13["S13 Results paper"]:::gap --> S14["S14 Paper review<br/>citation scorer"]:::branch
    S14 -- revise --> S13
  end
  S7 --> S9
  S8 --> S13
  S12 --> S13
  EV[("Evidence store<br/>memory maps, coded studies")]:::gap -.-> S1 & S3 & S4 & S8 & S13

  classDef main fill:#d9ecf5,stroke:#00659a,color:#002b44
  classDef branch fill:#fff4d6,stroke:#b07d00,color:#3d2b00
  classDef gap fill:#fde2e1,stroke:#b42318,color:#4a0f0a
```

Blue: on `main`. Yellow: on a branch (or in the unified pipeline). Red: to build. The evidence store is the
proposed shared home of the literature work (one per field, versioned).

### From the hackathon board to the stages

| Board step (15 Dec) | Stages now |
|---|---|
| 0 Setup | S0 |
| 1 Idea generation | S1 concept literature, S2 generation |
| 2a Idea review | S3 idea literature, S4 review |
| 2b New / improved ideas | S4b iteration |
| 3 Treatment | S5 treatments, S6 treatment review, S7 design |
| 4 Sample | S9 room check, S10 sample, S11 responses |
| 5 Analyse and write | S12 analysis, S8 registered report (pre-data), S13 results paper (gap) |
| 6 Review | S14 paper review |

## Stage by stage

| Stage | Function (Python; R where it exists) | Where | Reads | Writes |
|---|---|---|---|---|
| **S0 Setup** | `start_run()`, `open_run()`; topics and YAML run configs (`tools/run_zeus.py`) | `main`; `idea-generation`; unified adds `manifest.json`, `run_settings.json` | `study.yaml`, `models.yaml`, `.env` | run folder |
| **S1 Concept literature** | Levente: `Rscript run_workflow.R 1 --tier fast\|middle\|slow`; `main`: `run_literature_review_dependent_variable()` (a finished review); Gena: `map_review.literature_review()` | `levente/lit-review-v2`; `main` (#4); `Gena_memory_maps` | concept definition, survey item | `report.md`, `result.json`, `all_papers.csv`, `key_papers.bib`; `literature_review_dependent_variable.md` |
| **S2 Idea generation** | `generate_ideas()`; two steps `propose_mechanisms` → `design_experiments`, novelty re-generation, deduplication | `main`; `idea-generation` | `study.yaml`, S1 summary | `ideas.csv` (`title`, `mechanism`, `description`, `predicted_direction`; + `predicted_effect`, `max_effect` on `balint/dienes-predictions`) |
| **S3 Idea literature** | Levente steps 2 (predictor) and 3 (predictor → DV); Gena's per-idea review; unified `literature.review(concept, idea)` | `levente/lit-review-v2`; `Gena_memory_maps`; `ricsi/contract-examples` | idea, concept | `coded_studies.csv`, `key_papers.bib`, `synthesis.json`; `evidence` rows |
| **S4 Idea review** | see the reviewers below; unified `unified_review.py` combines them | `main`, `ideas_review`, `Yujin_branch`, `Gena_branch`, `balint/dienes-predictions`, `ricsi/contract-examples` | `ideas.csv`, evidence | `idea_reviews.csv`, `idea_ranking.csv`, `reviews.csv`, `novelty_scores.csv`, `idea_grades.csv`, `idea_scores`, `selection_feedback` |
| **S4b Iteration** | `iterate_ideas()`; unified feedback rounds | `main`; unified | reviews, criticism | new rows in `ideas.csv` (`round` ≥ 1, revisions) |
| **S5 Treatments** | `generate_treatments()` (newest prompts by Michelle, in `prompts/`; not yet copied into the packages); unified calls R | `main` | selected ideas | `treatments.csv` (treatment, placebo, control arms) |
| **S6 Treatment review** | R: ethics filter, then pairwise by mechanism fidelity and purity; Python: rubric (out of date) | `main` (#3) | `treatments.csv` | `treatment_reviews.csv`, `treatment_pairwise_judgments.csv`, `treatment_ranking.csv` |
| **S7 Design selection** | `select_design()` | `main` | rankings | `design.csv` (best, worst, placebo, control) |
| **S8 Registered report** | `generate_reports()` (LaTeX template); proposal written **before** the data | `main` (#5) | `ideas.csv`, `design.csv`, DV literature review | `reports/<idea_id>.tex` |
| **S9 Room check** | `check_room()`: pilot answers without stimulus; flags arms with no room to move | `balint/dienes-predictions` | `design.csv`, personas | flags; calls reused by S11 |
| **S10 Silicon sample** | `load_population()`, `sample_personas()`, `render_persona()` | `main` | population file (the example is synthetic) | `personas.csv` |
| **S11 Responses** | `simulate_responses()` (within or between subjects) | `main` | personas, design | `responses.csv` |
| **S12 Analysis** | `analyze()`, `plot_results()`; Bayes factors (`log_bf_half_normal()`, `robustness_region()`) | `main`; `balint/dienes-predictions` | `responses.csv` | `analysis.csv`, `arm_summary.csv`, `plots/*.png` |
| **S13 Results paper** | **none** | - | S8 report, S12 results, evidence | (to build) `paper.tex`, and an anonymized version for the scorer |
| **S14 Paper review** | `citation_predictor.predict_run_citations()` through the scorer service | `Gena_branch` | anonymized full text | `citation_predictions.csv` |

### The seven idea reviewers (S4)

| Reviewer | Question | Branch | Owner |
|---|---|---|---|
| Rubric (TESS-style sheet) | original, sound, promising? accept / reject | `main` | Zeus |
| Ethical prescreening | acceptable to run? | `ideas_review` | Attila |
| Evidence-based review, 8 dimensions (fork of agu) | novelty, differentiation from the literature, testability, soundness, given the evidence | `ideas_review` | Attila |
| Embedding novelty | has anyone combined this mechanism with this outcome? (2.06 M arXiv abstracts, gte-base, CPU) | `ideas_review` | Bendegúz |
| Pairwise Bradley-Terry | which idea is better than which? (3 judge families, both orders, bootstrap) | `Yujin_branch` | Yujin |
| Idea grader (trained) | bad / ok / great | `Gena_branch` | Gena |
| Testability after Dienes | does it state a predicted and a maximum effect? | `balint/dienes-predictions` | Bálint |

How their verdicts are combined into one selection is an open decision.

## Branches

| Branch | Author | What | State |
|---|---|---|---|
| `main` | merges by the owners | Zeus v0.2, R and Python, + #3, #4, #5 | Python tests red: Michelle's new treatment prompts are not yet in the packaged copies, so the R pairwise review cannot run with the default prompts |
| `idea-generation` | Alexander | two-step idea generation, novelty, deduplication, YAML configs; the newest idea prompts (`6085a43`) | ready for review |
| `ideas_review` | Attila, Bendegúz | ethical prescreening, evidence-based review, embedding novelty | contains generated data; code to be taken without it |
| `Yujin_branch` | Yujin | pairwise BT over ideas, reliability | standalone tool |
| `balint/dienes-predictions` | Bálint | predicted effects, room check, Bayes factors | R and Python |
| `ricsi/contract-examples` | Ricsi | contracts, `check_contract.py`, unified pipeline, run viewer | integration prototype; copies other branches' code |
| `Gena_memory_maps` | Gena | memory map of affective polarization (879 studies), wiki, dreams, map search, builders | PR #2 open; research playground |
| `Gena_branch` | Gena | earlier maps, idea grader, citation scorer client and service | scorer code to keep |
| `levente/lit-review-v2` | Levente | R literature workflow, steps 1-3, tiers | separate history; middle tier runs for hours |
| `michelle`, `report-writing`, `run-literature-review` | Michelle, Max | | merged |

## Repositories

| Repository | What it is | Stages | State |
|---|---|---|---|
| **css-tk-zeus** (public) | The pipeline, R and Python. One run is one folder of CSV files; every model call in `calls.jsonl` | S0-S14 | see branches above |
| **agu_idea_review_pipeline** | Rubric-based idea reviewer: 8 anchored dimensions, CSS weight profile, literature retrieval, agreement statistics | S4 (upstream of Attila's fork) | the fork in `ideas_review` is ahead of it |
| **citation-scorer** | Qwen3.5-9B base, 4-bit, LoRA rank 16; reads the anonymized full text of a sociology or political-science article; predicts 12-month citations (31 levels) | S14 | interim results differ by checkpoint: 36.1 % of variance and rank correlation 0.59 on 500 held-out papers (its README, 12 Dec); 0.61 on 3,551 test papers without journal (Gena's contract). Runs on a GPU machine, not on Bifrost |
| **Open-Access-Paper-Collection** | `openaccess_socpol` database: open-access sociology and political-science papers and their citing works | data for S1-S4, S14 | source of the citation scorer's corpus |
| **css-tk-discovery** | read-only measurement of the inference infrastructure | - | [Live models](../live-models.md) |
| **noosphere** (snapshot) | research-automation framework; silicon-sampling metrics and slop-detector are reusable | S10-S11 validation, S8/S13 prose | frozen |

## Where the pieces meet

| From | To | Format | State |
|---|---|---|---|
| S1/S3 literature | S2 generation, S4 review, S8 report | `literature_review_dependent_variable.md`; unified `evidence` table | DV review into S2: on `main`; per-idea evidence into S4: unified; into S8: TODO (`REPORT_WRITING.md`) |
| `ideas.csv` | agu / Attila's reviewer | JSONL with `text` built by `idea_text()` | in the unified review |
| reviewers' scores | selection | `idea_scores`, `selection_feedback` (unified) | policy to decide |
| `design.csv` | S9-S11 | CSV | exists on `main`; not wired into the unified pipeline |
| `responses.csv` | validation against real answers | answer distributions per question | needs a real population file and reference data |
| S12 results + S8 report | S13 results paper | LaTeX | to build |
| paper draft | citation scorer | anonymized full text (`[AUTHOR]`, `[JOURNAL]`, `[CITATION]`, no reference list) | client and service on `Gena_branch`; needs a GPU machine |

Model endpoints and keys: [API calls](../reference/api.md), [Network and permissions](../reference/network.md).

## What is planned

The integration plan (`docs/integration/08_ROADMAP.md` in `css-tk-zeus`) proposes:

1. **Phase 0**: revoke the leaked key, make `main` green, add CI and code owners.
2. **Phase 1**: one protected branch, `integration/v1`, that takes every branch's code in a fixed order behind
   Ricsi's contracts, with a mock run of S0-S12 in CI.
3. **Phase 2**: **Zeus Lab**, an internal platform on the TK machines: every run's inputs, outputs and model calls with
   timings, where a run is stuck, module playground, a sandbox for exploratory agents.
4. **Phase 3**: the literature review in minutes instead of hours (an evidence store built once per field).
5. **Phase 4**: live end-to-end runs, the results paper (S13), the review loop (S14), validation of silicon
   samples; release v1.
