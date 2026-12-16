# 05 Platform specification: Zeus Lab

**Zeus Lab** (working name) is the internal platform on which the team develops, tests and runs the AI
Scientist. It is not a product front end. Its users are the ten or so people who write the modules, and
their agents. It runs on the TK's own machines: the platform on one small host, its database and storage on
Orc, the sandbox on Elrond ([06](06_COMPUTE_AND_DEPLOYMENT.md), 2).

What it must do, in the order of the request:

1. Show every run's **inputs and outputs**.
2. Show every **model call**, with timestamps, latency and tokens, and **where a run is stuck** or failed.
3. **Simulate** a module: run it in mock, replay or fixture mode, or with another model, on a chosen input.
4. **Launch runs** and background jobs.
5. Give Gena (and anyone else) a **playground** that cannot break the pipeline.
6. Stay within the resources of small, shared machines and of the model servers.

## 1. Who does what with it

| Person | Typical task | What they need |
|---|---|---|
| Module author (Attila, Alexander, Michelle, Yujin, Bendegúz, Max) | "Does my new reviewer prompt change the ranking?" | Run S4 alone on the inputs of last week's run, in live mode with the new prompt and in replay mode with the old one; compare outputs side by side |
| Literature authors (Levente, Gena) | "Why did step 1 take four hours?" | A timeline of the run with every call; the slowest stage; queue wait vs generation time; tokens |
| Owners (Max, Levente) | "Is the integration branch healthy?" | The nightly mock run and the weekly live run of the integration release, green or red per stage, with the contract checks |
| Gena | "Let the agents read 50,000 abstracts tonight" | A sandbox with a budget, the evidence store read-only, a draft version to write into, no access to the pipeline's queues or keys |
| Everyone | "What did the AI Scientist do in run X and why?" | The run page: study, ideas, reviews, chosen design, results, report, each number linked to the call behind it |

## 2. Pages

| Page | Content | MVP |
|---|---|---|
| **Runs** | Table of runs: study, release, mode, status per stage (coloured glyph + label), started, duration, model calls, tokens, who started it. Filters by study, status, person, release | yes |
| **Run detail** | Header (study, release with SHAs, config, fingerprint); **stage timeline** (Gantt: one bar per stage and module, with calls as ticks; idle gaps visible); stage cards with metrics (ideas generated, accepted, arms, n, effects); errors with the last log lines; links to artifacts | yes |
| **Calls explorer** | Every model call of a run (or of all runs): time, stage, module, model, upstream, status, time to first byte, latency, tokens (prompt / completion / reasoning), retries, cache hit. Click: full prompt and answer (rendered messages, JSON pretty-printed), the CSV rows that cite its `call_id`. Charts: latency per model, concurrency over time, tokens per stage | yes |
| **Artifacts** | File tree of the run folder; viewers for CSV (sortable table), JSON, Markdown, LaTeX source and PDF, PNG; contract check result per file; download | yes |
| **Launch** | Form generated from the run config schema (Ricsi's `zeus_live.yaml` fields: study, generators, reviewers, judges, n_ideas, iteration_rounds, backends, budgets, `through` stage, mode); validation; budget estimate (calls and minutes, from past runs); "dry run" (mock) button | yes |
| **Module playground** | Choose a module and version, an input (a stage folder of a past run, or an edited copy), a mode (live / mock / replay / fixture), models, parameters; run only that module; see outputs, calls and the diff against a baseline | phase 2 |
| **Compare** | Two runs or two module invocations: config diff, artifact diff (rows added, removed, changed; rank changes; score distributions), call statistics | phase 2 |
| **Evidence store** | Fields and versions; studies, findings, treatments as tables; the wiki and dreams rendered; search (words and meaning); changelog between versions | phase 2 |
| **Sandboxes** | Per person: running jobs, budget used, files, the draft evidence versions; "propose for publication" | phase 2 |
| **Models** | What the gateway routes where; health and latency of each upstream (from the gateway and from the Live models data of `css-tk-mkdocs`); budgets and current use | phase 2 |
| **Resources** | Queues, running jobs, CPU / memory / disk of the platform host and the sandbox machine, per-upstream concurrency in use | phase 2 |
| **Releases** | Pinned module versions; which runs used which release; nightly and weekly test results | phase 2 |

## 3. Tracing: what "see where it is stuck" means concretely

- A **stage** has a status and a heartbeat. A stage whose last span is older than its expected maximum
  (per module, from past runs) is marked *stalled* and shown in amber.
- Every **model call** has `started_at`, `first_byte_at`, `ended_at`. Waiting in a server's queue (long
  time to first byte) is shown apart from generating (long stream). This separates "the server is busy"
  from "the model reasons for four minutes".
- **Gaps** between calls inside a stage (barrier waits, PDF downloads, R processing) appear as empty time on
  the timeline; a span `kind=http` covers the scholarly API calls through the cache, `kind=subprocess` the R
  and tool calls.
- **Live view**: the run page updates while the run is going (server-sent events from the API; the worker
  writes spans as they end, the gateway writes calls as they end).
- **From a number to its origin**: every CSV row that carries a `call_id` links to the call; every call links
  back to the rows that cite it.

## 4. Simulation of module behaviour

| Need | How |
|---|---|
| Run a stage without models | `mock` mode: schema-valid fake answers (exists in Zeus, in Levente's R, in Ricsi's `r-mock`) |
| Re-run a stage after a code change, same model answers | `replay` mode: Zeus's cache key (provider, model, temperature, max_tokens, replicate, messages) finds the identical call; changed prompts miss the cache and are reported as "would call the model" |
| Run late stages without early ones | `fixture` mode: copy the outputs of a recorded run for the stages before the one under test |
| Try another model | live mode with an override; the gateway enforces the budget |
| Stress test | mock mode with artificial latency and failure rates (gateway option): checks retries, resume, timeouts |
| Compare implementations of one stage | run both on the same fixture, open Compare |

## 5. Launching runs

- A run is launched from a config (form or YAML upload) and a **release** (default: the latest integration
  release). The run records both.
- The API estimates calls from the config (ideas x reviewers x replicates, arms x personas, ...) and checks
  them against the budget of the person's token before queueing.
- Runs can be stopped, resumed and "continued through" a later stage.
- Scheduled jobs: nightly mock run of the integration release (every stage, every module, contracts
  checked); weekly small live run (few ideas, 50 personas) on the TK models; background builders of the
  evidence store.

## 6. The sandbox (Gena's playground)

| Rule | Implementation |
|---|---|
| Own space | for Gena, **Elrond** (already Gena's machine); for others, a container with a home folder on the platform host; their own git checkout of whatever branch they want, their own Python / R environment |
| Free experimentation | any code, any agent framework (OpenClaw subagents, Claude Code, Codex); long jobs allowed |
| Cannot break the pipeline | no write access to the run store, the published evidence versions, the releases or the job queues of others; sandbox jobs run in the `sandbox` queue with CPU and memory limits (cgroups) |
| Cannot exhaust shared models | gateway token with the lowest priority, a concurrency cap per upstream (for example 2 on GenAI4Science GLM 5.3, 8 on `tk-mistral`) and a daily call cap; raised on request |
| Cannot leak keys | no provider keys in the sandbox at all: only the gateway token, revocable at once |
| Reads shared data | read-only mounts of the published evidence versions, corpora and the HTTP cache |
| Writes data | into its own draft evidence version (`evidence/<field>/draft-gena-<date>/`) |
| Visible | every call traced like a run's; a sandbox page shows jobs, budget and outputs |
| Promotion | code: a pull request to `css-tk-zeus` (or the module's repo) with tests and a fixture; data: "propose for publication" opens a review of the draft version's changelog; an owner publishes it as the next version |

Throughput for "very many abstracts": abstracts are fetched once through the HTTP cache (OpenAlex returns 200
works per page, with abstracts) and stored in the corpora; agents read them from disk, not from the APIs. Model
time is the limit: 50,000 abstracts at 20 per request on `tk-mistral` with 8 parallel requests is about 2,500
requests, roughly 1-2 hours if each takes 20-40 s (an estimate to confirm on the first run). The same on GLM
5.3 at 2 parallel requests would take days, so the sandbox's default route for bulk extraction should be the
fast TK model, with GLM reserved for the hard cases.

## 7. Design

The platform uses the **ELTE TK CSS design system** as implemented in `elte-tk-rca`
(`apps/web/app/globals.css`, `apps/web/tailwind.config.ts`, `docs/design/DESIGN_SYSTEM.md`): theme
"Hivatalos kék" with its dark variant. It is the newer and more complete of the two sources and has the CSS
group's own unit colour. `science-policy-atlas` follows the same TK manual with turquoise as the main colour;
use it for reference only.

| Token | Light | Dark | Use |
|---|---|---|---|
| `css` (unit colour) | `#00659a` | `#00659a` | primary actions, active navigation |
| `css-mely` | `#003e60` | | header band |
| `css-050`, `css-100`, `css-300` | `#eef5fa`, `#d3e5f0`, `#6fa8c9` | `#0f2130`, `#123349`, `#2f7fae` | tints, selected rows, charts |
| `turkiz`, `turkiz-050`, `turkiz-300` | `#196976`, `#e8f1f2`, `#8cbcc4` | `#196976`, `#16282b`, `#3f8a96` | secondary buttons (outline), links in tables |
| `tk-szurke` | `#706f6f` | `#a8a6a6` | secondary text |
| `ink`, `ink-halk` | `#232226`, `#5e5c61` | `#f3f1f2`, `#b4b1b6` | text |
| `felulet`, `felulet-alt`, `papir`, `vonal` | `#ffffff`, `#f4f3f4`, `#efece6`, `#dad7db` | `#17161a`, `#222025`, `#24221f`, `#3a373d` | surfaces, page, lines |
| `jelzes-hiba`, `jelzes-siker`, `jelzes-figyelem` | `#b42318`, `#1e6b3a`, `#8a5a00` | `#f28b82`, `#7bc896`, `#e3b55a` | failed, complete, stalled / partial |
| Fixed palette (`tk.*`) | JTI `#718e93`, PTI `#7b4a7a`, KI `#b54d18`, SZI `#ad901b`, GYK `#6a8f2d`, CSS `#00659a` | same | categorical series in charts (one colour per model or per stage) |

Rules taken over: Jost for headings (Neue Kabel is licensed), Open Sans for text, both self-hosted (the platform host
may have no internet access for fonts); square identity (radius 0 / 2 px / 4 px), no shadows, no italics, no
emoji; **status never by colour alone** (label + geometric glyph, as RCA's `Badge`); focus ring 2 px in
`css-szoveg`; tabular numbers in tables. Stage statuses map to: complete = `jelzes-siker`, running =
`css`, stalled / partial / budget exhausted = `jelzes-figyelem`, failed = `jelzes-hiba`, pending = `tk-szurke`.

With the FastAPI + Jinja choice (A11 in [04](04_TARGET_ARCHITECTURE.md)), the tokens are copied as CSS
variables from `globals.css` (the `rgb(var(--x))` form works in plain CSS) and the components are rebuilt as
small Jinja macros (badge, button, card, table, timeline). Ricsi's `tools/zeus_run.html` already has the
layout of a run page (stage navigation, metrics, tables, details); restyle it with these tokens and turn the
static page into a live one.

## 8. API (first cut)

```
GET  /api/runs?study=&status=&release=            list
POST /api/runs                                   {config, release, mode, through} -> job id
GET  /api/runs/{id}                              run, stages, metrics, manifest
POST /api/runs/{id}/cancel | /resume | /continue?through=S12
GET  /api/runs/{id}/timeline                     spans for the Gantt view
GET  /api/runs/{id}/calls?stage=&model=&status=  call metadata
GET  /api/calls/{id}                             full request and response
GET  /api/runs/{id}/artifacts                    file tree with contract results
GET  /api/runs/{id}/artifacts/{path}             file (CSV as JSON rows on request)
GET  /api/runs/{id}/events                       server-sent events while running
POST /api/modules/{name}/invoke                  {release, input_run, stages_from, mode, params}
GET  /api/compare?a=&b=
GET  /api/evidence/{field}/versions | /{version}/studies | /search?q=
GET  /api/releases | POST /api/releases          pinned manifests
GET  /api/models                                 gateway routes, health, budgets
GET  /api/resources                              queues, workers, host load
```

Authentication: TK network or VPN only, plus a login (local accounts first; the TK's identity provider via
OIDC later, as `elte-tk-rca` plans). Roles: viewer, runner (launch runs within a budget), maintainer
(releases, budgets, publishing evidence versions), admin.

## 9. MVP scope and acceptance

MVP (phase 2 of [08](08_ROADMAP.md)) is done when:

1. A run of the integration release in mock mode, S0-S12, can be launched from the browser and finishes.
2. The same run with TK models (small config) finishes, and its page shows every stage on a timeline with
   every model call, its latency split into waiting and generating, and its tokens.
3. A deliberately broken module (wrong column) shows a failed contract check on the run page, with the file.
4. Levente's step 1 (fast tier) runs as a job through the gateway and the HTTP cache, and its calls appear
   in the calls explorer without any change to its R code except the base URLs.
5. Gena's sandbox exists; a job there cannot exceed its budget, and Gena can open its calls in the explorer.
6. No provider key exists anywhere except in the gateway's secret file.
