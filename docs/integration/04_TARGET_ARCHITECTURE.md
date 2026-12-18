# 04 Target architecture

Goal of v1: one survey experiment, end to end (S0-S14 of [02](02_PIPELINE_REFERENCE.md)), on the TK's own machines,
with every input, output and model call visible, every module runnable on its own in live, mock or replay
mode, and room for exploratory work (Gena's maps and dreams) that cannot break the pipeline.

## 1. Principles

1. **The run folder stays the source of truth.** Files (CSV, JSON, Markdown, LaTeX) in one folder per run,
   as Zeus does today: readable in Excel, editable by hand, language-neutral, diffable. The platform indexes
   run folders; it never becomes the only place where results live.
2. **Modules are replaceable behind contracts.** A stage is defined by what it reads and writes (Ricsi's
   contracts), not by whose code runs it. Two implementations of a stage can coexist and be compared.
3. **Every model call goes through one gateway.** Tracing, budgets and keys are solved once, for Python, R,
   agents and third-party code alike, without changing the modules' code beyond a base URL.
4. **Pinned versions, never branch heads.** A run records the exact commit of every module it used. The
   platform deploys releases (a manifest of commits), so a push never changes a running system.
5. **Expensive, study-level work is done once and stored.** Literature coding, corpora, embeddings live in
   shared, versioned stores; runs read pinned snapshots ([03](03_LITERATURE_PERFORMANCE.md)).
6. **GPU work is a service.** Trained scorers run on GPU hosts behind an API; the platform host never needs a GPU.
7. **Exploration has its own lane.** Sandboxes get their own workspace, budget and queue, and read-only
   access to shared stores. Promotion into the pipeline goes through review.

## 2. Component view

```mermaid
flowchart TB
  subgraph USERS["People and agents"]
    U1["Researchers<br/>(browser)"]
    U2["Module authors<br/>(git, CLI)"]
    U3["Sandbox agents<br/>(Gena: OpenClaw, Claude, Codex)"]
  end

  subgraph VM["Platform host (CPU only; Faramir proposed)"]
    UI["Zeus Lab UI"]
    API["Platform API<br/>(FastAPI)"]
    W["Workers<br/>pipeline queue · background queue · sandbox queue"]
    MG["Model gateway<br/>OpenAI-compatible proxy:<br/>keys, budgets, run tags, trace"]
    HC["Scholarly HTTP cache<br/>S2 · OpenAlex · Crossref · CORE · Europe PMC"]
  end

  subgraph DUR["Database and durable storage (Orc proposed)"]
    Q[("Job table<br/>Postgres")]
    TS[("Trace store<br/>Postgres")]
    RS[("Run store<br/>run folders")]
    ES[("Evidence store<br/>per field, versioned")]
    CS[("Corpora<br/>full texts, arXiv embeddings")]
  end

  subgraph SBX["Sandbox machine (Elrond)"]
    SB["Sandboxes<br/>Gena's agents"]
  end

  subgraph EXT["Services on other machines"]
    BF["Bifrost<br/>TK models (tk-mistral, tk-qwen, tk-gemma, ...)"]
    G4S["GenAI4Science<br/>GLM 5.3"]
    SC["Scorer service on a GPU host<br/>citation scorer · idea grader"]
    SCH["Scholarly APIs"]
  end

  U1 --> UI --> API
  U2 -- "releases (pinned SHAs)" --> API
  API --> Q --> W
  W -- "zeus-run, R modules, tools" --> RS
  W --> MG
  W --> HC
  SB --> MG
  SB --> HC
  SB -. "read-only snapshots" .-> ES
  U3 --> SB
  MG --> BF & G4S & SC
  HC --> SCH
  MG --> TS
  W --> TS
  API --> TS & RS & ES
  W --> ES & CS
```

## 3. Components

### 3.1 Pipeline core (the `zeus` packages)

- `css-tk-zeus` keeps the Python package `zeus` and the R package. It holds the modules, the contracts, the
  orchestrator and the prompts. It has no web code.
- **Orchestrator**: Ricsi's `zeus.unified` is the starting point (stages, checkpoints, `manifest.json`,
  fingerprint, budget handling, handoff validation). To add: stages S9-S12 (room check, sample, responses,
  analysis: they exist on `main`, they need wiring), S13 (results paper, new) and S14 (citation scorer
  client from `Gena_branch`).
- **Module registry**: one manifest per module, next to its code:

```yaml
# modules/idea_review_evidence/module.yaml   (proposed format)
module: idea_review_evidence
stage: S4
implements: [evidence_idea_review@0.2]       # contract name and version (contracts/examples/*.contract.yaml)
owner: Attila Gulyás
language: python
entrypoint: zeus.idea_scoring.evidence_based.run_idea_review:main
source: {repo: css-tk-zeus, path: python/src/zeus/idea_scoring/evidence_based}
reads:  [ideas.csv, evidence.csv]
writes: [reviews.csv, idea_summary.csv, comparisons.csv]
modes: [live, mock, replay]
models: {reviewer: glm-5.3}
resources: {cpu: 1, memory_gb: 1, max_parallel_calls: 3}
```

- **Modes**, required for every module:

| Mode | Model calls | Use |
|---|---|---|
| `live` | real, through the gateway | real runs |
| `mock` | well-formed fake answers (Zeus's `mock-a/b/c`; Levente's `LLM_MOCK=1`; `r-mock` backend) | wiring, UI work, CI |
| `replay` | answers from a previous run's `calls.jsonl` (Zeus's cache key makes this exact) or the gateway's response store | re-run a stage after a code change with no model cost; reproduce a bug |
| `fixture` | no calls; the stage's outputs are copied from a recorded fixture (Ricsi's `fixture` literature backend) | run later stages without the slow ones |

### 3.2 Model gateway

One OpenAI-compatible endpoint on the platform host. Every module, the R workflow, agu, Gena's tools and the sandbox
agents use it as their base URL.

| Function | Detail |
|---|---|
| Routing | Model names of `models.yaml` → upstream (Bifrost, GenAI4Science, scorer service, a frontier API); fallback order per model (Levente's `llm_endpoints.json` idea, centralised) |
| Keys | Upstream keys live only in the gateway's secret file. Clients get a **gateway token** per person, per sandbox and per run. A token in a commit can be revoked in one place and opens nothing outside the platform |
| Budgets | Per upstream: maximum concurrent requests and requests per second **across all runs and people** (for example GenAI4Science GLM 5.3: 4 at a time in total; `tk-mistral`: 16; `tk-qwen`: 4). Per token: priority (pipeline > background > sandbox) and a daily call cap |
| Run tags | Clients send `X-Zeus-Run`, `X-Zeus-Stage`, `X-Zeus-Module` headers (the platform's workers set them as environment variables; zeus.llm adds them). Untagged calls are attributed to their token |
| Trace | Per call: start, time to first byte, end, upstream, model, status, retries, prompt / completion / reasoning tokens, request and response bodies (bodies in files, metadata in the trace store). Streaming passes through |
| Cache | Optional exact-match response cache (off by default for sampling temperatures above 0) |

Options: **LiteLLM proxy** (open source; routing, budgets, fallbacks and logging callbacks exist; heavier, a
Postgres and possibly Redis) or an **own thin proxy** (FastAPI + httpx, a few hundred lines; exactly the
features above). Recommendation: a one-day spike with LiteLLM; if run tags, streaming and per-upstream
concurrency cannot be had cleanly, build the thin proxy. Bifrost stays the TK's gateway to its own GPUs; the
Zeus gateway sits in front of it for the pipeline's needs (attribution per run, cross-provider budgets).

### 3.3 Scholarly HTTP cache

A caching proxy for Semantic Scholar, OpenAlex, Crossref, CORE, Europe PMC and the publishers' APIs. Same
request, same answer, for everyone, for a configurable time (search results: days; paper records: weeks).
Per-host rate gates (S2: about 1 request per second for a key) are enforced once for all modules instead of
once per process. The API keys (S2, OpenAlex, CORE) are added by the proxy. Modules need a base-URL setting
(several hard-code the hosts today: small patches in Levente's `R/semantic_scholar_lit_review.R`,
`R/openalex.R`, Gena's `lit_search.py`, agu's `literature_search.py`).

### 3.4 Evidence store

| Aspect | Proposal |
|---|---|
| Unit | one **field** (a DV / concept, for example `polarization_affect`), versioned: `evidence/<field>/<version>/` |
| Content | studies (one row per study, merged duplicates, `same_study_as`), findings (one row per study x predictor or treatment), treatments, measures, benchmarks (effect sizes), reviews' conclusions, gaps; embeddings index; wiki pages as a derived view |
| Schema | the union of Levente's coding (role, predictor, evidence, result, design, context) and Gena's records (finding, mechanism, quote, claims, role, relevance, full_text, said_before); a joint contract `evidence_store@1.0` written by the two of them |
| Writers | builders only: Levente's workflow (as a builder), Gena's `map_build` tools, later others. Modules append notes (`remember`, `add_evidence`) to a side log, as `memory_map.py` already does |
| Readers | S1 and S3 (`literature_review()`), S4 (evidence reviewer, novelty), S8 and S13 (reports, bibliography) |
| Versioning | a run records the version it read; a new version is published by a builder job, with a changelog (Gena's `wiki/log.md` and `said_before` are the model) |
| Storage | files (JSONL / Parquet + `manifest.json`) on durable storage (Orc's RAID or the institute's storage, [06](06_COMPUTE_AND_DEPLOYMENT.md), 2), backed up; not in git. Postgres + pgvector later if queries need it |

Gena's map is the first content of the store and Gena's tools are its first builder. The sandbox writes to a
**draft version**; publishing a version is a reviewed step ([07](07_GOVERNANCE.md)).

### 3.5 Corpora

Large, slow-changing inputs: full texts (CORE, PMC, PDFs: never committed), the arXiv embedding reference
of `embedding_novelty` (7.6 GB parquets, 5.9 GB memmap), the citation scorer's corpus (stays on the GPU
machine). Read-only mounts for workers and sandboxes.

### 3.6 Trace store

Postgres tables, filled by the gateway (calls), the workers (runs, stages, module invocations) and an
importer for `calls.jsonl`, `literature_llm_requests.jsonl` and `reviews_raw.jsonl` from older runs.

```
run(id, study_id, release_id, config_json, mode, status, created_by, started_at, ended_at, error)
stage_run(id, run_id, stage, module, module_sha, mode, status, started_at, ended_at, error, attempt)
span(id, parent_id, run_id, stage_run_id, kind, name, started_at, ended_at, status, attrs_json)
          -- kind: module | step | llm | http | subprocess
llm_call(span_id, upstream, model, model_id, token_id, ttfb_ms, latency_ms, prompt_tokens,
         completion_tokens, reasoning_tokens, retries, cache_hit, request_path, response_path, call_id)
artifact(id, run_id, stage, path, sha256, bytes, rows, contract, contract_ok, produced_by_span, created_at)
release(id, name, created_at, manifest_json)     -- the pinned SHAs of every module
```

`call_id` links a trace row to the `call_id` cited in the CSVs, so a number in `analysis.csv` can be
followed to the prompt and answer behind it.

### 3.7 Execution: jobs and workers

- A **job** is: run a pipeline through stage X; run one module on a given input folder; run a builder; run a
  sandbox command. Jobs are rows in Postgres (the RCA pattern of `elte-tk-rca`: stable operation IDs,
  bounded attempts, a dead-letter state, leases for crash recovery).
- **Workers** take jobs from three queues: `pipeline` (highest priority), `background` (builders, slow-tier
  literature, re-indexing), `sandbox`. Each job runs in its own working directory, with the code of a
  pinned release (a prepared virtualenv and R library per release), as a subprocess with CPU and memory
  limits, and with the gateway URL and a run token in its environment.
- **Resume** is free: Zeus and the R workflow already reuse every finished call and file; a retried job
  continues where the last one stopped.
- **Cancel** stops the subprocess; streaming requests close and the servers stop generating (Levente's
  `llm.R` already relies on this).
- A workflow engine (Prefect 3, used in `elte-tk-rca`) is optional. It adds a UI for flows, schedules and
  global concurrency limits; the gateway already provides the limits that matter. Decide after the MVP.

### 3.8 Platform API and UI

See [05](05_PLATFORM_SPEC.md).

## 4. The module contract, in one page

A module that wants to be part of the pipeline:

1. Has a `module.yaml` (section 3.1) and implements a named contract version.
2. Reads only the files its contract lists, from the run folder it is given (`ZEUS_RUN_DIR`), and writes only
   the files it promises.
3. Sends model calls to `ZEUS_LLM_BASE_URL` with `ZEUS_LLM_TOKEN` (or through `zeus.llm`, which does it), and
   tags them with `ZEUS_RUN_ID` / `ZEUS_STAGE`.
4. Sends scholarly API calls through `ZEUS_HTTP_CACHE` when it makes any.
5. Supports `mock` and `replay` (and `fixture` if it is slow).
6. Never guesses: an unreadable answer is recorded as failed (Zeus rule), and the module exits non-zero only
   if it produced nothing usable.
7. Is resumable: running it twice on the same inputs costs nothing the second time.
8. Ships a fixture (a small input folder and its expected outputs) that CI checks with `check_contract.py`.

## 5. Decisions (ADR style)

| # | Decision | Options | Recommendation | Why |
|---|---|---|---|---|
| A1 | Where the platform code lives | (a) inside `css-tk-zeus`; (b) new private repo `css-tk-zeus-lab` | **(b)**; decided 18 December 2026: **(a)**, in `platform/` on `balint-integration` | `css-tk-zeus` is public and merged only by its owners; the platform contains infrastructure details and changes at its own pace; it consumes pinned releases of the pipeline. With (a), infrastructure details stay in the deployment's secret files, never in `platform/` |
| A2 | Source of truth for results | run folders vs database | **run folders**, indexed by the platform | today's design; works offline, in R and Python, in Excel |
| A3 | Model traffic | direct per module vs gateway | **gateway** | the only way to trace R, agu, Gena's tools and agents without rewriting them; keys out of sandboxes; cross-run budgets |
| A4 | Gateway implementation | LiteLLM / own / Bifrost only | **spike LiteLLM, else own** | section 3.2 |
| A5 | Literature | per-run search vs evidence store | **evidence store + pinned snapshots** | [03](03_LITERATURE_PERFORMANCE.md) |
| A6 | Orchestration language | Python, R, both | **Python orchestrates; R modules run as subprocesses with contracts** | Ricsi's pipeline already does this; R code can join without being rewritten first (A7) |
| A7 | R/Python parity | every step in both / core steps only / none | **none: one implementation, in Python** (D6, proposed 17 December); R code joins as a contract module or is ported once and replay-checked; `r/` frozen after the first port ([07](07_GOVERNANCE.md), 6) | parity doubles every change and is broken already ([01](01_CURRENT_STATE.md), 5); no reliable R-to-Python compiler exists; run folders stay plain CSV, so R users can still analyse every run |
| A8 | Workflow engine | own job table / Prefect / Celery | **own job table now**, Prefect later if needed | fewer moving parts on small machines; same pattern as `elte-tk-rca` |
| A9 | GPU scorers | on the platform host / as services | **services on GPU hosts** (Gena's `scorer_service.py`) | the platform host has no GPU; the scorer needs ~12-16 GB VRAM at 24k tokens |
| A10 | IDs | positional / revisions + content hash | **`(idea_id, revision)` + content hash**, as in Ricsi's `artifacts.py` and the `integration_handoffs` contract | reruns and iterations need immutable references |
| A11 | Frontend stack | Next.js (RCA) / FastAPI + server-rendered (Jinja, HTMX) | **FastAPI + Jinja/HTMX first**, with RCA's design tokens; OpenAPI kept clean so a Next.js UI can replace it | the team writes Python and R; no Node build; Ricsi's Jinja templates are reusable |
| A12 | Data in git | as now / out | **out**: code and small fixtures in git, data in the stores | [01](01_CURRENT_STATE.md), 8 |
