# 00 Summary: integration, platform, plan (16 December 2026, evening)

This folder (`docs/integration/`) brings into one place:

- what exists today in `css-tk-zeus` and the repositories around it;
- what the first version of the AI Scientist needs (a **survey-experiment pipeline**);
- how to put the pieces together without breaking anyone's work;
- what platform the team needs for experimenting, and what it costs in work and in machines.

The documents 01-09 hold the detail. This page is the short version for the owners.

## 1. Now (today, tomorrow)

1. **A live API key is in the public repository.** One branch has a configuration file with the key of an
   external model provider committed to it. The exact location has been given to the owners directly and is
   deliberately not written here until the key is revoked. **Revoke it in the provider's portal.** Deleting
   the line is not enough: the key stays in the git history and in every clone.
2. **`main` is red, and Michelle's new treatment prompts are not in effect yet.**
   - One Python test fails (`test_prompts_in_sync`).
   - Michelle's prompts were committed to the shared `prompts/` folder only. Both packages still ship the old
     copies, and an installed package reads only its own copy.
   - As a result, Michelle's R pairwise treatment review stops on the old prompt.
   - The fix keeps Michelle's prompts exactly as they are and copies them everywhere. Only the Python rubric review
     gets its own prompt file. Details: [01](01_CURRENT_STATE.md), 5 and [08](08_ROADMAP.md), P0.3.
   - **Done on `balint-integration` (17 December):** Python 25 of 25 and R 30 of 30 tests pass, both examples
     run end to end, Michelle's three files are unchanged. It waits for the owners and Michelle's approval.
   - **Also done there:** Michelle's pairwise review is ported to Python ([08](08_ROADMAP.md), 1.0), so both
     languages review treatments her way. On the same run folder the Python version makes no new model calls
     and writes the same tables as R.
3. **"Only Max and Levente merge into `main`" is a convention, not a setting.**
   - The ruleset only requires a pull request with one approval and forbids force pushes and deletion.
   - Anyone with write access can merge an approved PR. Today's merges were not done by the owners.
   - At least one non-owner account has admin rights on the repository.
   - There is no CI, no CODEOWNERS and no required check. Every other branch can be force-pushed by anyone.
   - Proposal: [07](07_GOVERNANCE.md), sections 1 and 11.
4. **Turn on secret scanning and push protection.** Free for public repositories, ten minutes.

## 2. What we found ([01](01_CURRENT_STATE.md), [02](02_PIPELINE_REFERENCE.md))

- **15 branches.**
  - Ten of them hold most of the work: about 600 changed files and 280,000 added lines, most of it data.
  - Eight fork from `main` at `1415b08` and are 15-28 commits behind it.
  - Levente's two literature branches have **their own history** (a separate R project).
- **Ricsi's `ricsi/contract-examples`** is the first integration attempt.
  - It has a unified Python orchestrator (`zeus-run`), a contract for every module (15 YAML files) and a
    static HTML run viewer.
  - It runs **S0-S8**. The experiment itself (S9-S12) is not wired in yet.
  - It **copies** other branches' code instead of referencing it: an earlier state of `idea-generation`
    (`77b55df`, with older idea prompts) and a shorter, earlier version of Attila's reviewer.
- **The newest prompts are:**
  - Michelle's treatment prompts, on `main` and `michelle`, in `prompts/` only;
  - Alexander's idea prompts, on `idea-generation` at `6085a43`.
  - In every merge, these win.
- **The same capability exists two to four times:**
  - literature search and coding (Levente in R, Gena in Python, agu, Ricsi's copy);
  - evidence-based idea review (agu, Attila's fork, Ricsi's copy);
  - Bradley-Terry ranking (Yujin, Ricsi's copy, Michelle's R code);
  - three embedders and three indexes;
  - three versions of `study.yaml`.
- **The pipeline has 15 stages, S0-S14,** where the old board had steps 0-6:
  - literature on the dependent variable, idea generation, literature per idea, seven idea reviewers,
    iteration, treatments, treatment review, design;
  - a **registered report (before data)**, room check, silicon sample, responses, analysis;
  - **results paper (does not exist)**, paper review.
- **Correction to the sketch:** `report_writing` under "Write" produces a **pre-data registered-report draft**,
  not the paper. **No module writes the results paper** (S13).
  - agu reviews **ideas**, not papers.
  - The citation scorer scores **full papers**: Qwen3.5-9B, 4-bit, LoRA rank 16, 12-month citations in 31
    levels. Its client and service are on Gena's `Gena_branch`.
- **R/Python parity** is promised by the README and is already broken on `main`.
- **Data in git:** two branches would put tens of thousands of lines of generated data and binary indexes
  into the public repository's history.
- **Tonight's commits:** Ricsi's two undescribed commits (the unified pipeline and its update), and Gena's
  memory-map, dream and wiki changes until 22:21. Details: [01](01_CURRENT_STATE.md), section 3.

## 3. Why lit-review-v2 runs for hours ([03](03_LITERATURE_PERFORMANCE.md))

It does not review the literature of one idea. It reviews **the whole field around the concept**.

- It collects up to 5,000 studies.
- The middle tier sends 1,500 of them, and the slow tier all of them, to a **reasoning model** (GLM 5.3).
- Each request carries 5 studies, 3 requests run at a time, and reasoning is unlimited.
- Rechecks go one study per request. The slow tier codes the full texts again, one per request.
- The one measured number: step 3's 10 requests in a row took about 35 minutes, **about 14 seconds per
  study**.
- Estimates: fast 40-50 minutes, **middle 2.5-4 hours, slow 8-15 hours**.

Quick wins:

- measure first;
- thinking off for coding calls;
- parallel step 3;
- batched rechecks;
- skip hosts that refuse downloads;
- the fast tier in pipeline runs.

The **structural fix**:

- build each field's literature **once**, in the background, into a versioned **evidence store**, with a
  schema shared by Levente and Gena;
- a run then only reads it, and takes minutes instead of hours.

## 4. What we propose

**Architecture ([04](04_TARGET_ARCHITECTURE.md)):**

- Run folders stay the source of truth.
- Every module sits behind a contract and runs in four modes: `live`, `mock`, `replay`, `fixture`.
- Every model call goes through **one gateway**, which handles tracing, keys and budgets shared across
  runs.
- The literature gets an evidence store; the scholarly APIs share one HTTP cache.
- GPU scorers run as services.
- The platform runs **pinned releases**, never branch heads, so a push cannot break a running system.

**Branches ([07](07_GOVERNANCE.md)):**

- `main` (owners only) ← `balint-integration` (CI on every push; protection and two named maintainers once the owners decide) ← topic branches.
- A **sandbox lane that is never merged**: what works comes in as a new, code-only PR.
- Data out of git.
- One language for the pipeline: Python. R code joins as a contract module or is ported once, checked by
  replaying its model calls; `r/` is frozen after the first port. No R-to-Python compiler (D6).
- CODEOWNERS for module authors, and a merge order based on trial merges.

**Platform: "Zeus Lab" ([05](05_PLATFORM_SPEC.md)).** An internal experimentation tool, not a product front end.

- A run list, and a run page with a timeline that shows where a run is stuck.
- Every LLM call with its timestamps, waiting and generation time, and tokens.
- Inputs and outputs with contract checks.
- Launching runs, a module playground (mock, replay, fixture), comparison of runs.
- Built with FastAPI and Jinja/HTMX, using the RCA "Hivatalos kék" design tokens, in light and dark mode.
- It lives in a new private repository (`css-tk-zeus-lab`), because `css-tk-zeus` is public.

**Gena's playground ([05](05_PLATFORM_SPEC.md), 6):**

- Its home is **Elrond**, which is already Gena's machine, so the isolation is physical.
- A gateway token (never a provider key) with a budget and the lowest priority.
- Read-only copies of the shared stores, and a draft evidence version of its own.
- No access to the pipeline's queues or releases.
- The OpenClaw subagents can do anything there, and every call is visible.
- Bulk abstract extraction runs on the fast TK model: 50,000 abstracts in roughly 1-2 hours (estimate).

**Machines ([06](06_COMPUTE_AND_DEPLOYMENT.md)): no large VM exists, so none is assumed.**

- RAM, as the team gave it: Monster 192 GB, Elrond 192 GB, the three Sparks 128 GB unified each, Orc 64 GB,
  Faramir about 32 GB, Vibe 16 GB.
- CPU cores were never measured. Orc has two Xeon E5-2620 v4 (16 cores, 32 threads); the team estimates about
  2x20 cores for Elrond and 2x6 or 2x8 for Monster, to be measured. The free disk of Vibe, Faramir, Orc and
  Elrond is not recorded: the November survey covered only the four GPU hosts.
- Proposal, to confirm by a survey of cores and disk:
  - the platform (API, UI, gateway, workers) on **Faramir** (disposable, no GPU; needs about 4 cores, 8 GB
    RAM, 50 GB disk at minimum; its RAM is enough);
  - its database and durable storage on **Orc's Postgres and RAID**;
  - the sandbox on **Elrond** (192 GB of RAM for Gena's agents);
  - nothing on the busy GPU hosts.
- If Faramir has too few cores or too little disk: the platform on Orc (64 GB, 16 cores), next to its
  database. Vibe (16 GB) is not a fallback. If nothing fits: a small VM from TK IT inside the network.
- The real bottleneck is **shared model time**. The gateway caps concurrency per model, across all runs and
  people (for example GLM 5.3: 4 in total; `tk-mistral`: 16).
- One full v1 run is about 6,500 calls and 1-3 hours, mostly waiting.

## 5. How hard is it ([08](08_ROADMAP.md))

| Job | Difficulty | Effort (estimate) |
|---|---|---|
| A. Put the code together (integration branch, mock end-to-end run in CI) | **moderate**: few conflicts; the three real content conflicts are known | 10-14 person-days |
| B. The platform (gateway, traces, runs, UI, sandbox, on existing machines) | **substantial but routine**: known technology, RCA's patterns | 18-25 person-days for the MVP |
| C. AI Scientist v1 complete in substance (wire S9-S12, S13 paper, S14 review loop, silicon validation, fast literature) | **hard**: decisions, a new module, research | 40-60 person-days, half of it the module authors' research time |

The total is about **71-105 person-days**: roughly **8 weeks** with 1.5-2 people full time on A and B, and the
module authors giving 1-2 days a week. Phase 0 (key, CI, green `main`, rules, machine survey) fits before the
holidays.

| Phase | Content | When |
|---|---|---|
| 0 | key, secret scanning, `main` green (Michelle's prompts in effect), CI, CODEOWNERS, rulesets, survey of Vibe, Faramir, Orc and Elrond, decisions | days 0-2 |
| 1 | `balint-integration`: merges in order, S9-S12 wired, fixtures, mock end-to-end run in CI | weeks 1-2 |
| 2 | Zeus Lab MVP on the chosen machines, Gena's sandbox on Elrond | weeks 2-4 |
| 3 | faster literature review, evidence store, scorer service, playground, comparison | weeks 3-6 |
| 4 | live end-to-end runs, selection policy, S13 paper, S14 review, validation, v1 release, PR to `main`, mkdocs | weeks 5-8 |

## 6. Decisions for the owners

The full list is in [08](08_ROADMAP.md), section 9 (D1-D15). The most urgent:

| # | Decision | Recommendation |
|---|---|---|
| D1 | An integration branch (`balint-integration`) with two named maintainers? | yes |
| D3 | Where the platform runs, given that no large VM exists | Faramir, a database and storage on Orc, the sandbox on Elrond; after the survey |
| D6 | R and Python: one language for the pipeline? | yes, Python; R as contract modules or ported once (replay check); `r/` frozen after the first port |
| D13 | Internal addresses in the public repository | placeholders; the real values in the private mkdocs and in `.env` |
| D15 | Where data lives until the platform's storage exists | a private data repository or institute storage |
| G-c | How to enforce "only the owners merge into `main`" | CODEOWNERS plus required code-owner review now; a stricter "restrict updates" rule only if needed |
| D2 | The platform in a new private repository? | yes, `css-tk-zeus-lab` |
| D5 | Where Levente's R workflow lives | its own repository or a pinned branch; Zeus holds only an adapter |
| D14 | PR #2 | replaced by code-only PRs to `balint-integration` |

## 7. css-tk-mkdocs

The pipeline page (`docs/hackathon/pipeline-map.md`) shows the plan of the morning of 15 December, and most of its
rows are out of date. The rows that differ: [09](09_MKDOCS_UPDATE.md). A ready replacement page, with a Mermaid
diagram, the S0-S14 numbering and the mapping of the old steps: [mkdocs/pipeline.md](mkdocs/pipeline.md). The
machine pages there need the same survey: Vibe's name is now settled and every machine's RAM is recorded,
but CPU cores (known for Orc from its CPU model, estimates for Elrond and Monster) and free disk (Vibe,
Faramir, Orc, Elrond) are still to be measured.

## 8. Documents

| # | Document | For |
|---|---|---|
| 01 | [Current state](01_CURRENT_STATE.md) | everyone |
| 02 | [Pipeline reference S0-S14](02_PIPELINE_REFERENCE.md) | module authors |
| 03 | [Literature review performance](03_LITERATURE_PERFORMANCE.md) | Levente, Gena |
| 04 | [Target architecture](04_TARGET_ARCHITECTURE.md) | platform builders, owners |
| 05 | [Platform specification (Zeus Lab)](05_PLATFORM_SPEC.md) | platform builders |
| 06 | [Machines, compute and deployment](06_COMPUTE_AND_DEPLOYMENT.md) | platform builders, machine owners |
| 07 | [Governance and branching](07_GOVERNANCE.md) | owners, everyone |
| 08 | [Roadmap](08_ROADMAP.md) | owners |
| 09 | [mkdocs update](09_MKDOCS_UPDATE.md) | whoever maintains the documentation |

Every claim carries its source (branch and commit, file and line). Estimates are marked as estimates. These
documents change nobody's code: this folder lives on `balint-integration` and can be proposed to the
owners by PR. The branch also carries the phase 0 fixes P0.3 (Michelle's prompts), P0.5 (CI) and P0.7 (no
machine addresses) and the first port from R (1.0), each as a commit of its own.
