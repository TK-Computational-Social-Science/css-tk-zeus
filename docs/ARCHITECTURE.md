# Zeus in diagrams

How the code on `balint-integration` works today (18 December 2026, after step 1.11 of the
[roadmap](integration/08_ROADMAP.md)): what the system is made of, what the pipeline does step by
step, how the "AI scientist" runs one study, what was integrated from which branch, and what is
still missing. The target design (platform, gateway, evidence store) is in
[`integration/04_TARGET_ARCHITECTURE.md`](integration/04_TARGET_ARCHITECTURE.md); this page shows
the code as it is.

Colours, where used: **green** works in the code today, **yellow** works in part or only in one
of the two drivers, **red** does not exist yet, **grey** frozen (R, decision D6).

1. [The big picture](#1-the-big-picture)
2. [The pipeline, step by step](#2-the-pipeline-step-by-step)
3. [How the AI scientist runs one study](#3-how-the-ai-scientist-runs-one-study)
4. [Ideas: generation and the reviewer panel](#4-ideas-generation-and-the-reviewer-panel)
5. [Treatments and the experiment design](#5-treatments-and-the-experiment-design)
6. [One model call](#6-one-model-call)
7. [The unified runner (`zeus-run`)](#7-the-unified-runner-zeus-run)
8. [What was integrated](#8-what-was-integrated)
9. [What the code can do today, and what comes next](#9-what-the-code-can-do-today-and-what-comes-next)

## 1. The big picture

A study file goes in; a run folder comes out. Two drivers run the steps: `run_zeus()` (the original
pipeline, through the experiment and its analysis) and `zeus-run` (Ricsi's unified runner, through
the registered report). Every model call of the pipeline, the reviewer panel included, goes through
one layer that logs and caches it, so a run can be resumed, replayed offline or continued by the
other language. Gena's memory maps are a separate tool for now: built with GenAI4Science, read by
`map_review` on demand, not yet called by either driver.

```mermaid
flowchart TB
  IN["Inputs<br/>study.yaml: DV, survey question, answer scale, goal<br/>population CSV, models.yaml + .env, prompts/*.txt"]

  subgraph DRV["Drivers"]
    RZ["run_zeus(): pipeline.py<br/>S0-S12, also from YAML<br/>with tools/run_zeus.py"]
    ZR["zeus-run: unified.py<br/>S0-S8, typed tables, resumable"]
    RPKG["R package<br/>frozen: reads and continues runs"]
  end

  subgraph STEPS["Steps"]
    ST["zeus.steps<br/>ideas, reviews, treatments, design,<br/>room check, responses"]
    POPM["zeus.population<br/>silicon sample"]
    STATS["zeus.stats + plots<br/>t-tests, Holm, Bayes factors"]
    REP["zeus.report_writing<br/>registered report, LaTeX"]
  end

  subgraph MODS["Evidence and scoring modules"]
    LIT["zeus.literature<br/>fixture, provided, Python port, R workflow"]
    SCORE["zeus.idea_scoring<br/>evidence-based, ethics, novelty,<br/>pairwise Bradley-Terry"]
    MAPS["zeus.memory_map, map_review,<br/>map_search, tools/map_build:<br/>Gena's maps, on demand"]
  end

  subgraph LLM["Model layer: zeus.llm"]
    CHAT["chat / chat_many<br/>cache key, budget, parallel workers,<br/>structured JSON, mock answers"]
    LOG[("calls.jsonl<br/>log and cache")]
  end

  subgraph PROV["Model providers, from models.yaml"]
    MOCK["mock-a, mock-b, mock-c<br/>offline"]
    BIF["Bifrost gateway: TK models<br/>tk-qwen, tk-mistral, tk-gemma, ..."]
    OLL["Ollama<br/>local models"]
    OTH["public APIs<br/>OpenAI, Anthropic, Gemini, Groq, ..."]
  end

  G4S["GenAI4Science, GLM 5.3<br/>map builder and the reviewers'<br/>command lines, not in models.yaml"]
  OUT[("Run folder<br/>CSV and Parquet tables, calls.jsonl,<br/>manifest.json, reports/*.tex,<br/>plots/*.png, results.html")]

  IN --> RZ & ZR
  RZ --> ST & POPM & STATS
  ZR --> LIT & ST & SCORE & REP
  ST & SCORE & REP & LIT --> CHAT
  CHAT <--> LOG
  CHAT --> MOCK & BIF & OLL & OTH
  MAPS -. "builds the maps" .-> G4S
  RPKG -. "same cache keys" .-> LOG
  ST & POPM & STATS & REP & LIT & SCORE --> OUT
```

## 2. The pipeline, step by step

Each box names the function that does the step and the file it writes into the run folder. The
two drivers overlap from S2 to S7 and both run the experiment (S9-S12; `zeus-run` since step 1.9, when
given a population); only `zeus-run` writes the literature per idea and the registered report.

```mermaid
flowchart TB
  classDef done fill:#d4edda,stroke:#2e7d32,color:#1b1b1b
  classDef part fill:#fff3cd,stroke:#b8860b,color:#1b1b1b
  classDef gap fill:#f8d7da,stroke:#b71c1c,color:#1b1b1b

  subgraph PRE["Before the experiment: what to test, and the plan"]
    S0["S0 Setup<br/>start_run()<br/>study.yaml, run folder"]
    S1["S1 Literature on the DV<br/>a provided review, the R workflow or a fixture<br/>literature_review_dependent_variable.md"]
    S2["S2 Ideas<br/>generate_ideas(): one or two prompts,<br/>novelty retries<br/>ideas.csv"]
    S3["S3 Literature per idea<br/>Literature.review(idea)<br/>evidence table"]
    S4["S4 Idea review<br/>review_ideas() or the panel of section 4<br/>idea_reviews.csv, idea_ranking.csv"]
    S4b["S4b Iteration<br/>iterate_ideas(): a new idea from the feedback"]
    S5["S5 Treatments<br/>generate_treatments(): texts, placebo, control<br/>treatments.csv"]
    S6["S6 Treatment review<br/>review_treatments(): ethics, then pairwise<br/>treatment_reviews.csv, treatment_ranking.csv"]
    S7["S7 Design<br/>select_design(): best, worst, placebo, control<br/>design.csv"]
    S8["S8 Registered report<br/>generate_report()<br/>reports/IDEA.tex"]
  end

  subgraph EXP["The experiment, with silicon respondents"]
    S10["S10 Silicon sample<br/>sample_personas()<br/>personas.csv"]
    S9["S9 Room check<br/>check_room(): the first 50 personas without a text,<br/>is there room to move? Dienes<br/>room_check.csv"]
    S11["S11 Responses<br/>simulate_responses(): one call per person and arm<br/>responses.csv"]
    S12["S12 Analysis<br/>analyze() + plot_results(): Welch or paired t,<br/>Holm, Bayes factors<br/>analysis.csv, arm_summary.csv, plots/*.png"]
  end

  subgraph POST["After the experiment"]
    S13["S13 Results paper<br/>not written yet"]
    S14["S14 Paper review<br/>citation scorer, reviewer panel: not yet"]
  end

  S0 --> S1 --> S2 --> S3 --> S4
  S4 -- "not good enough" --> S4b --> S3
  S4 -- "top ideas" --> S5 --> S6 --> S7 --> S8
  S7 --> S10 --> S9 --> S11 --> S12
  S8 --> S13
  S12 --> S13 --> S14
  S14 -- "revise" --> S13

  class S0,S2,S4,S4b,S5,S6,S7,S10,S11,S12 done
  class S1,S3,S8,S9 part
  class S13,S14 gap
```

Yellow: S1 runs Levente's R workflow only from a separate checkout (`ZEUS_LITERATURE_WORKFLOW`;
step 1.8 pins it), and `run_zeus()` only copies a review file given to `start_run()`; S3 and S8 are
in `zeus-run` only; S9 is in `run_zeus()` only. The S numbers follow the
[pipeline reference](integration/02_PIPELINE_REFERENCE.md); the code samples the personas (S10)
before the room check (S9), which asks the first of them, and S11 reuses those calls.

## 3. How the AI scientist runs one study

The research cycle as the code runs it, with the models in their roles. Generator models propose,
a panel of other models criticises, silicon respondents answer the survey, and statistics decide.
`zeus-run` runs all of it in one command since step 1.9: with a population file it goes on from the
registered report to the sample, the room check, the respondents and the analysis. `run_zeus()` still
runs the shorter chain (with the rubric review, without the per-idea literature and the report).

```mermaid
sequenceDiagram
  autonumber
  actor R as Researcher
  participant Z as Zeus
  participant L as Literature
  participant G as Generator models
  participant P as Reviewer panel
  participant S as Silicon respondents
  participant A as Statistics

  R->>Z: study.yaml: what to change, how it is measured, in which direction
  Z->>L: review the literature on the dependent variable
  L-->>Z: summary and evidence rows with sources
  Z->>G: propose mechanisms, then experiments, with the literature in the prompt
  G-->>Z: ideas: mechanism, design, predicted direction and effect size
  loop each idea
    Z->>L: literature on its predictor and on the link to the DV
  end
  Z->>P: review every idea, several models, several replicates
  P-->>Z: scores, decisions, pairwise preferences, novelty, ethics
  opt feedback rounds
    Z->>G: a revised idea from the reviewers' feedback
    G-->>Z: new idea, reviewed like the others
  end
  Z->>G: treatment texts for the top ideas, a placebo text
  Z->>P: ethics check of every text, then pairwise comparisons
  Z->>Z: design: best and worst treatment, placebo, control
  Z->>G: registered report: introduction, theory, methods
  Note over Z,A: experiment
  Z->>Z: draw the silicon sample from the population file
  Z->>S: room check: the first 50 personas answer without a text
  Z->>S: every persona answers the survey question after its arm
  S-->>Z: answers on the scale of the study
  Z->>A: arms against control
  A-->>R: effects, Holm-corrected p values, Bayes factors, plots
  Note over R,A: results paper and paper review: not written yet
```

## 4. Ideas: generation and the reviewer panel

How an idea is made and judged. `run_zeus()` uses the rubric review (left); `zeus-run` uses the
evidence-based review, the pairwise Bradley-Terry ranking and the embedding novelty score
together, and selects from their combined scores. How the reviewers are weighted against each
other is still open (roadmap 4.2).

```mermaid
flowchart LR
  classDef done fill:#d4edda,stroke:#2e7d32,color:#1b1b1b
  classDef part fill:#fff3cd,stroke:#b8860b,color:#1b1b1b

  subgraph GEN["Generation: Alexander, Michelle"]
    direction TB
    LITIN["literature summary of the DV"] --> PM["propose_mechanisms.txt<br/>mechanisms only"]
    PM --> NOV{"new?<br/>exact and near duplicates,<br/>idea_novelty.txt check"}
    NOV -- "no: retry" --> PM
    NOV -- "yes" --> DE["design_experiments.txt<br/>full idea, predicted effect: Dienes"]
    ONE["idea_generation.txt<br/>Michelle's one-call prompt"]
  end

  IDEAS[("ideas.csv / ideas.parquet")]
  DE --> IDEAS
  ONE --> IDEAS

  subgraph RUB["run_zeus(): rubric review"]
    IR["idea_review.txt<br/>every reviewer x replicates"] --> RANK["accepted: more than half say accept,<br/>no ethics flag<br/>idea_ranking.csv"]
  end

  subgraph PANEL["zeus-run: the panel"]
    EV["evidence-based review: Attila<br/>scores with the idea's literature,<br/>ethical compliance"]
    BT["pairwise judgments: Yujin<br/>Bradley-Terry, bootstrap"]
    EN["embedding novelty: Bendegúz<br/>v2.1, when an index is configured"]
    SEL["idea_scores, selection_feedback<br/>eligible, ranked, top k selected"]
    EV --> SEL
    BT --> SEL
    EN --> SEL
  end

  ETH["ethical prescreening: Attila<br/>also runs on its own"]
  MAPR["literature review from a map: Gena<br/>separate, on demand"]

  IDEAS --> IR
  IDEAS --> EV & BT & EN
  SEL -- "feedback: Intuition, Plan, Ideal outcome" --> IT["next round: a revised idea"]
  RANK -- "too few accepted" --> IT2["iterate_ideas(): new ideas<br/>with the reviewers' criticism"]
  IT --> IDEAS
  IT2 --> IDEAS
  RANK --> TOP["top ideas to S5"]
  SEL --> TOP

  class PM,NOV,DE,ONE,IR,RANK,EV,BT,SEL,ETH done
  class EN,MAPR part
```

## 5. Treatments and the experiment design

Michelle's treatment review, the same in both languages: an ethics check per text, then pairwise
comparisons inside one idea, which text activates the proposed mechanism more faithfully and
which excludes other mechanisms better. Flagged texts are not compared.

```mermaid
flowchart LR
  TOP["selected ideas"] --> TG["treatment_generation.txt<br/>n texts per idea, length from study.yaml"]
  TOP --> PG["placebo_generation.txt<br/>one placebo text"]
  TG --> ETH{"ethics check<br/>every reviewer, every text"}
  ETH -- "any reviewer flags it" --> OUT1["not compared,<br/>ethics_flags = 1"]
  ETH -- "ok" --> PW["pairwise review: treatment_review.txt<br/>both orders: mechanism, purity, winner"]
  PW --> WS["win share per text, a tie counts half<br/>treatment_ranking.csv"]
  WS --> D["select_design()"]
  PG --> D
  CTRL["control: no text"] --> D
  D --> DES[("design.csv<br/>best and worst treatment per idea,<br/>placebo, control")]
```

## 6. One model call

Every step asks for its model calls in a batch. A call that was made before, with the same model,
settings, replicate and messages, is not sent again: its answer is read from the run's
`calls.jsonl`. This is what makes runs resumable, lets the tests run offline, and lets Python
continue a run that R started without a single new call.

```mermaid
sequenceDiagram
  participant St as Step, e.g. review_ideas()
  participant C as zeus.llm.chat_many
  participant J as calls.jsonl
  participant M as Provider: mock, Bifrost, Ollama, public APIs

  St->>C: jobs: model, messages, stage, replicate
  C->>C: cache key = SHA-256 of provider, model, temperature,<br/>max tokens, replicate, messages and the JSON schema
  C->>J: is the key there?
  alt cached
    J-->>C: the logged answer, no new call
  else new
    C->>C: budget: max_calls, else stop with BudgetExceeded
    C->>M: POST chat/completions, several workers in parallel
    M-->>C: answer, tokens, latency
    C->>C: with structured outputs: does the JSON match the schema?
    C->>J: append the record: call_id, status, json_valid, tokens
  end
  C-->>St: answers in job order
  Note over C,J: R computes the same key, so the two languages share one cache
```

### Tracing (`zeus.trace`, Python)

Next to `calls.jsonl`, a Python run writes `spans.jsonl`: one line per span when it ends. The run
folder is one trace; its spans are the `zeus-run` invocation, its stages, the agents and tools that
steps wrap in `trace.agent(...)` / `trace.tool(...)`, and one `llm` span per model call, cached calls
included (`zeus.cache_hit`). A logged call carries `span_id`, `parent_span_id` and `trace_id`, so the
prompt and answer stay in `calls.jsonl` only. Spans also name the entities they read and produced
(`reads`, `produces`: `idea:7`, `review:7:r2`): the platform joins them into the dataflow graph.
Ids and attribute names follow OpenTelemetry (W3C trace ids, GenAI semantic conventions), so the
spans can be exported to Langfuse or any OTLP collector. `ZEUS_TRACE=0` turns tracing off; a span
that cannot be written never stops a run.

A step gives each job of `chat_many` an `agent` dict (role, reads, produces, round, group_key): every
call then gets its own agent span with the llm span under it. Roles in zeus-run: ideator (one per idea
prompt), novelty_checker, evidence_reviewer, reviewer, judge, iterator, treatment_writer,
placebo_writer, ethics_reviewer, reporter, respondent; `sample_personas` is a step that produces the
personas. A persona is an entity the respondent reads, not an agent of its own. Ids that exist only
after the answer is parsed (ideas, treatments) are tied to their call with `trace.link`. The platform
imports agents, entities and inputs into the tables `agent`, `entity`, `span_input`
(`GET /api/runs/{run}/dataflow`).

### Forensic audit (`zeus.audit`, Python)

After a run (`python -m zeus.audit <run>`, or `audit: true` in `zeus-run`'s settings), the deterministic
checks of the Forensic Metascience AI Toolkit run on what the run wrote and computed: statcheck over the
registered reports and literature reviews, GRIM and GRIMMER on every arm's mean and SD, the p from t and
df and the difference against its CI for every comparison. No model is called. Each check is a finding in
`audit/forensic.jsonl` and a `tool` span under one `forensic-audit` step span; the summary goes into
`manifest.json` and onto Zeus Lab's run page. The toolkit (PolyForm Noncommercial, at most 500 papers
without permission, credit required) runs in its own container (`deploy/forensic/`) and is not a
dependency. See [audit/FORENSIC.md](audit/FORENSIC.md).

## 7. The unified runner (`zeus-run`)

Ricsi's runner keeps a manifest with the status of each stage and a fingerprint of the settings,
the study, the prompts, the code and the model endpoints. Each stage writes typed Parquet tables,
and the handoffs are checked: every id a table refers to must point at a row that exists. A
stopped run (budget, error) continues where it stopped when it is started again with the same
fingerprint; a changed setting needs a new `run_id`.

```mermaid
flowchart LR
  CFG["examples/zeus_mock.yaml<br/>or a live config"] --> SETUP

  subgraph ZR["zeus-run CONFIG --through STAGE"]
    SETUP["setup<br/>run_settings.json, manifest.json,<br/>fingerprint, source commits"]
    CON["concept<br/>Literature.review()"]
    IDE["ideas<br/>generate_ideas()"]
    REV["review<br/>idea literature, panel,<br/>feedback rounds"]
    TRE["treatments<br/>generate, review, design"]
    REPS["reports<br/>generate_report() per selected idea"]
    SETUP --> CON --> IDE --> REV --> TRE --> REPS
  end

  CON -.-> T1[("evidence.parquet")]
  IDE -.-> T2[("ideas.parquet")]
  REV -.-> T3[("idea_scores, idea_reviews,<br/>pairwise_judgments,<br/>selection_feedback")]
  TRE -.-> T4[("treatments, treatment_reviews,<br/>treatment_ranking, design")]
  REPS -.-> T5[("reports/*.tex")]
  T5 --> VIEW["tools/render_zeus_run.py<br/>results.html"]

  STOP{"budget or error"} -. "manifest: budget_exhausted or failed,<br/>run again to continue" .-> SETUP
  REV -. "no idea eligible" .-> NOE["status no_eligible_ideas,<br/>treatments and reports skipped"]
```

## 8. What was integrated

`main` has the pipeline in R and Python (v0.2) and four merged pull requests: #1 the Bifrost
models, #4 the literature review on the DV, #5 report writing, #3 Michelle's prompts and her
treatment review (in R). The six team branches in the graph all started from #1.
`balint-integration` brings them in one at a time: a merge commit where a branch's history is code,
one commit of its code only (a square in the graph) where its history also carries data, which is
then fetched by checksum instead of committed. Nothing is merged into `main` yet: that will be a
pull request to the repository's owners at the end (roadmap 4.7).

```mermaid
gitGraph
  commit id: "5d43eeb v0.1"
  commit id: "b549b2d v0.2 R and Python"
  commit id: "1415b08 PR 1 Bifrost"
  branch idea-generation
  commit id: "6085a43 Alexander"
  checkout main
  branch Yujin_branch
  commit id: "3a9f471 Yujin"
  checkout main
  branch ideas_review
  commit id: "d2ddc18 Attila, Bendegúz"
  checkout main
  branch dienes-predictions
  commit id: "ce476ea Bálint"
  checkout main
  branch contract-examples
  commit id: "ba44496 Ricsi"
  checkout main
  branch Gena_memory_maps
  commit id: "e6c9fb2 Gena"
  checkout main
  branch Gena_branch
  commit id: "ccf46c0 Gena scorers"
  checkout main
  commit id: "0762305 PR 4 literature"
  commit id: "753e77f PR 5 report"
  commit id: "1763540 PR 3 Michelle"
  branch balint-integration
  commit id: "d469a9b plan, docs, CI"
  commit id: "748ada5 D6 one language"
  commit id: "1c6c5ee 1.0 treatment review in Python"
  merge idea-generation id: "a0b3e26 1.1 two-step ideas"
  commit id: "7ed46c4 R UTF-8 fix"
  merge Yujin_branch id: "cf97479 1.2 pairwise BT"
  commit id: "9a41bae 1.3 ideas_review code" type: HIGHLIGHT
  merge dienes-predictions id: "c746428 1.4 Dienes"
  merge contract-examples id: "3bd3d00 1.5 zeus-run"
  commit id: "263c876 1.6 memory map code" type: HIGHLIGHT
  commit id: "Python 3.10 fix"
  commit id: "1.7 scorer code" type: HIGHLIGHT
  commit id: "1.8 literature workflow pinned"
  commit id: "1.9 experiment in zeus-run"
  commit id: "1.10 fixtures, contracts in CI"
  commit id: "1.11 README, language rule"
  commit id: "2.3 platform trace store"
  commit id: "2.5 platform API"
  commit id: "2.6 platform pages"
  commit id: "2.4 platform jobs"
  commit id: "2.1-2.2 gateway, HTTP cache"
  commit id: "2.7-2.8 deployment, sandbox"
```

The graph shortens two names: `dienes-predictions` is `balint/dienes-predictions` and
`contract-examples` is `ricsi/contract-examples`. Each branch is shown by the commit that was taken.

| step | from | what it brought | how |
|---|---|---|---|
| 1.0 | `main` (Michelle, R) | the pairwise treatment review, ported to Python | new code |
| 1.1 | `idea-generation` (Alexander) | two-step idea generation, novelty retries, topics, YAML runs | merge |
| 1.2 | `Yujin_branch` | pairwise Bradley-Terry check of idea reviews | merge |
| 1.3 | `ideas_review` (Attila, Bendegúz) | evidence-based review, ethical prescreening, embedding novelty | code only, data fetched |
| 1.4 | `balint/dienes-predictions` | predicted effects, room check, Bayes factors (Python only) | merge |
| 1.5 | `ricsi/contract-examples` | `zeus-run`, typed tables, contracts, run viewer | merge |
| 1.6 | `Gena_memory_maps` | memory maps, literature review from a map, map builder | code only, data fetched |
| 1.7 | `Gena_branch` | idea grader (opt-in in `run_zeus`), citation predictor, the scorer service | code only, file by file |
| 1.8 | `levente/lit-review-v2` | the literature workflow v2 for `zeus-run`'s `r` backend, with tiers | pinned commit, fetched; adapter |
| 1.9 | (this branch) | sample, room check, responses and analysis as `zeus-run` stages | new code |
| 1.10 | (this branch) | module fixtures from mock runs, contracts checked in CI (`contracts`, `mock-e2e`) | new code |
| 1.11 | (this branch) | the README on the integrated pipeline and the language rule (D6) | docs |
| 1.12 | `levente/lit-review-v2`, `Gena_memory_maps` | Levente's seven-step workflow in Python (`zeus.litreview`), HyDE and supporting/opposing search, MemoryWiki hand-over to Gena's wiki and dreams, prior-free ideas | port + new code |
| 2.3 | (this branch) | Zeus Lab trace store and importer (`platform/`): old run folders become runs, stages, calls and files in Postgres or SQLite | new code |
| 2.5 | (this branch) | Zeus Lab API, read side: runs, timeline, calls with their prompts and citing rows, artifacts | new code |
| 2.6 | (this branch) | Zeus Lab pages: runs, run with timeline and contract checks, calls, one call, files | new code |
| 2.4 | (this branch) | Zeus Lab jobs and workers: launch a run from the browser, queues, leases, cancel, limits | new code |
| 2.1 | (this branch) | Zeus Lab model gateway: one endpoint, keys only there, gateway tokens, per-model limits and priorities, every call traced | new code |
| 2.2 | (this branch) | Zeus Lab scholarly HTTP cache: one cache and rate gate per API for all modules | new code |
| 2.7 | (this branch) | deployment files (`deploy/`): Docker image per commit, Compose, Caddy login, Postgres on Orc, backups, Portainer stacks, Hungarian guides | new code |
| 2.8 | (this branch) | Gena's sandbox on Elrond: sandbox token with a daily cap, cache, draft evidence folder (guide, section 11) | docs |

## 9. What the code can do today, and what comes next

In the lower box, yellow means the code exists elsewhere (on a team branch, in the other driver, in
part) and has to be brought in; red means it is not written yet.

```mermaid
flowchart TB
  classDef done fill:#d4edda,stroke:#2e7d32,color:#1b1b1b
  classDef part fill:#fff3cd,stroke:#b8860b,color:#1b1b1b
  classDef gap fill:#f8d7da,stroke:#b71c1c,color:#1b1b1b
  classDef frozen fill:#e2e3e5,stroke:#6c757d,color:#1b1b1b

  subgraph NOW["Today"]
    direction TB
    A1["a whole study offline with mock models<br/>both drivers, both examples"]
    A2["live runs: the TK's models on Bifrost<br/>or public APIs"]
    A3["ideas with predicted effects,<br/>novelty-checked"]
    A4["a reviewer panel: rubric, evidence,<br/>pairwise BT, novelty, ethics, idea grader"]
    A5["treatments reviewed Michelle's way,<br/>a four-arm design"]
    A6["registered report drafts in LaTeX"]
    A7["silicon experiment and analysis<br/>t-tests, Holm, Bayes factors"]
    A8["resume, replay and budget<br/>through the call cache"]
    A9["literature reviews from a memory map"]
    A10["R package: reads and continues runs"]
    A11["forensic audit of a run:<br/>statcheck, GRIM, p and CI checks"]
    A1 ~~~ A5 ~~~ A9
    A2 ~~~ A6 ~~~ A10
    A3 ~~~ A7
    A4 ~~~ A8 ~~~ A11
  end

  subgraph NEXT["Next on the roadmap"]
    B1["Gena_branch: map evidence in the idea prompt<br/>(1.7 scorers: done)"]
    B2["Levente's workflow v2: call log and budget,<br/>Bifrost header (1.8 pin: done)"]
    B3["zeus-run on the TK machines:<br/>a live study to analysis (1.9 wiring: done)"]
    B4["platform on the TK machines: first deployment<br/>(2.1-2.8 code and guide done)"]
    B5["S13 results paper, S14 paper review"]
    B6["selection policy across the reviewers"]
  end

  NOW --> NEXT
  B1 --> B3
  B2 --> B3
  B3 --> B4
  B3 --> B5
  B6 --> B5

  class A1,A2,A3,A4,A5,A6,A7,A8,A9 done
  class A10 frozen
  class B1,B2,B3,B4,B6 part
  class B5 gap
```

The details of each step, its inputs and outputs: [`integration/02_PIPELINE_REFERENCE.md`](integration/02_PIPELINE_REFERENCE.md).
The plan and its estimates: [`integration/08_ROADMAP.md`](integration/08_ROADMAP.md).
