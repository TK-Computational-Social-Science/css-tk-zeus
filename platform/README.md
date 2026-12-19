# Zeus Lab (platform)

The platform around the Zeus pipeline: Phase 2 of [the roadmap](../docs/integration/08_ROADMAP.md),
specified in [05](../docs/integration/05_PLATFORM_SPEC.md) and
[04](../docs/integration/04_TARGET_ARCHITECTURE.md). It lives here, in `platform/` on `balint-integration`
(decision of 18 December 2026, in place of the separate repository A1 proposed). This repository is public,
so nothing in `platform/` names a machine, an address or a key: those go into the deployment's secret files.

The run folder stays the source of truth (A2). The platform indexes run folders; it never becomes the
only place where a result lives.

## What is here

| Step | Part | State |
|---|---|---|
| 2.3 | Trace store (`zeus_lab.schema`) and importer (`zeus_lab.importer`) | done |
| 2.5 | API (`zeus_lab.api`) | done; live updates are page reloads for now, server-sent events later |
| 2.6 | UI (`zeus_lab.ui`): Modules (module tests), Runs, Run detail with the stage timeline, the run as a computation graph (`zeus_lab.graph`), Calls explorer, one call, Files, a file viewer, Full run (Launch), Models, Jobs; sign-in page | done |
| 2.4 | Jobs and workers (`zeus_lab.jobs`, `zeus_lab.worker`) | done; the release environment is the Docker image of 2.7 |
| 2.1 | Model gateway (`zeus_lab.gateway`, `zeus-lab gateway`, `zeus-lab token`) and the Models page (`zeus_lab.endpoints`: own endpoints and keys) | code and tests done; first real run on Faramir |
| 2.2 | Scholarly HTTP cache (`zeus_lab.httpcache`, `zeus-lab cache`) | code and tests done; the base-URL patches in Levente's and Gena's search code are still open |
| 2.7 | Deployment ([`deploy/`](../deploy/INSTALL_HU.md): image, Compose, Caddy login, Postgres on Orc, backups; Portainer stacks in `deploy/portainer/`) | files and Hungarian guides done; the Faramir stack runs end to end in Docker; not yet started on the machines |
| 2.8 | Sandbox (Gena on Elrond: sandbox token with a daily cap, cache, draft evidence folder) | described in [INSTALL_HU.md](../deploy/INSTALL_HU.md), section 11 |

## The trace store

The tables of 04, section 3.6: `run`, `stage_run`, `span`, `llm_call`, `artifact`, `release`, plus
`contract_check` (one row per contract checked on a run, so that a missing file shows too). One schema
for Postgres (the deployment: a database on Orc) and SQLite (development, tests, and the MVP fallback of
06, section 2). Only metadata is stored. A call's prompt and answer stay in the run folder;
`llm_call.request_path` points to the line that holds them (`calls.jsonl:12`).

`llm_call.call_id` is the `call_id` that Zeus writes into its tables, so a number in `analysis.parquet`
or `ideas.csv` leads to the prompt and the answer behind it (`zeus-lab call <call_id>`).

## The importer

Runs made before the platform become visible at once. For each run folder it reads:

| File | Gives |
|---|---|
| `manifest.json`, `run_settings.json` (`zeus-run`) | run id, study, fingerprint, stage statuses, last error, config, mode; the source revisions become a release |
| `study.yaml` (`tools/run_zeus.py` folders) | the study; stages are inferred from the calls and files, with status `found` |
| `calls.jsonl` | one `llm` span per call, under the stage it belongs to; `time` is the end, `latency_s` the duration |
| `literature_llm_requests.jsonl`, `literature_llm_answers.jsonl` | the R workflow's calls (v1 convention), paired by `request_id` |
| `reviews_raw.jsonl`, at any depth | calls of the evidence-based reviewer that `calls.jsonl` does not hold |
| every other file | an artifact: path, SHA-256, bytes, rows, stage |
| `contracts/fixtures.yaml` | the contracts checked on folders of that layout; the result per contract and per file |

Importing a folder again replaces its rows. Hidden files and folders (`.literature-work/`, `.lock`) are
left out. Nothing in the run folder is changed.

## Use

```bash
pip install -e "platform[dev]"           # add [postgres] for a Postgres store
zeus-lab import runs/ fixtures/          # every run folder at or below each path
zeus-lab runs                            # the runs, newest first
zeus-lab calls <run key>                 # one run's calls in time order
zeus-lab call <call_id>                  # the prompt and answer behind a call_id
```

The store is `--db` or `ZEUS_LAB_DB`; the default is `sqlite:///zeus_lab.db` in the current folder. For
Postgres: `postgresql+psycopg://zeus@<host>/zeus_lab`, with the password in `PGPASSWORD` or `~/.pgpass`.

## The API (read side)

`zeus-lab serve` starts it on 127.0.0.1:8100; the endpoints are listed at `/api/docs`.

| Endpoint | Gives |
|---|---|
| `GET /api/runs?study=&status=&layout=` | runs, newest first, with their number of calls |
| `GET /api/runs/{run}` | a run, its release, its stages in order (calls, failed calls, files per stage), its contract checks |
| `GET /api/runs/{run}/timeline` | stages and calls with start and end, for the Gantt view |
| `GET /api/runs/{run}/calls?stage=&model=&status=` | call metadata in time order |
| `GET /api/runs/{run}/graph` | the run as a computation graph: stages as nodes (kind model, code or gate), the tables they hand on as edges with their row counts; not paged |
| `GET /api/runs/{run}/dataflow` | the dataflow between agents, from the run's `spans.jsonl`: one node per agent, tool or step invocation (same fields as the graph's nodes), an edge from the span that produced an entity (`idea:7`) to each span that read it; `?collapse=agent` merges a role's calls, edge `count` = entities across; empty for a run without a trace |
| `GET /api/calls/{span_id}` | one call: metadata, the prompt and answer, and the table rows that cite its `call_id` |
| `GET /api/calls?call_id=` | where a `call_id` cited in a table was traced |
| `GET /api/runs/{run}/artifacts`, `/artifacts/{path}?format=rows` | the files; one file, or a table as JSON rows |
| `POST /api/import` | import the folders in `ZEUS_LAB_RUN_ROOTS` again |

`{run}` is the run's key or its `run_id` when that is unique. There is no login yet (it comes with the
deployment, step 2.7), so the API listens on 127.0.0.1 only unless `--host` says otherwise.

## The pages

`zeus-lab serve` also serves the pages, at `/`:

| Page | Shows |
|---|---|
| Runs | every run: study, kind, mode, status, start, duration, model calls, release; filters by study and status |
| Run | status, metrics, the error a run stopped with, the stage timeline (a bar per stage, a tick per call, failed calls in red), stages with calls, failed calls and files, contract checks with their problems, settings and pinned sources |
| Calls | a run's calls with filters by stage, model and status: time, latency, tokens, `call_id` |
| Call | the prompt as messages, the answer (JSON pretty-printed), timing and tokens, and the table rows that cite its `call_id` |
| Files | every file with stage, rows, size, contract result and hash; failed contracts on top |
| File | tables page by page (a cited row highlighted, each `call_id` a link to its call), JSON and text, images |

Server-rendered with Jinja (A11) in the "Hivatalos kék" tokens of `elte-tk-rca`, light and dark by the
system setting; status is a label with a glyph, never colour alone. Jost and Open Sans are to be
self-hosted with the deployment (2.7); until then system fonts stand in.

## Module tests (the Modules page)

The platform's main use: rerun **one stage** on fixed inputs and see what it did. Everyone can run the whole
pipeline from a terminal; the Modules page is for trying the treatment writer, the reviewers or the silicon
respondents with another model, without rerunning everything before them.

Choose a module (ideas, review, treatments, reports, room, responses), the run its inputs come from (the
fixture `fixtures/zeus_run` or any finished zeus-run run of the platform), the model of its role and a call
budget. The worker runs `zeus-run <settings> --fork-from <source run> --through <stage>`
(`zeus.unified.fork_run`): it copies the source run, empties the stage and every later one, and takes the
source run's settings with the chosen models. The stages before it replay from the copied files and call
cache, so only the tested stage makes new calls; the evidence keeps the source run's ids. The result page
(`/modules/<job>`) shows the new calls per step and model with their answers, the table the stage wrote and
its contract checks. The same works from a terminal:

```bash
zeus-run my_settings.yaml --fork-from runs/zeus_20261218 --through treatments   # run_id must be new
```

Keeping the source run's model replays its answers; a live model on a mock source is allowed, because the
earlier stages only replay.

## Jobs and workers

A job is a row in the `job` table: a `zeus-run` config (kind `pipeline`) or a command, in one of three
queues (pipeline before background before sandbox). A worker claims the next job with a lease, runs it as
a subprocess in its own session, renews the lease every few seconds and stops the process group when the
job is cancelled. A job whose worker dies is queued again when its lease runs out, and marked `dead` after
its last attempt. A pipeline job has a fixed run_id, so running it again resumes where it stopped.

```bash
zeus-lab worker --runs /srv/zeus/runs --memory-mb 4000      # one per machine; --once for one job
zeus-lab launch examples/zeus_mock.yaml                      # or the Launch page, or POST /api/runs
zeus-lab jobs
```

Each job has a folder `<runs>/.jobs/<job id>/` with its `config.yaml` and `log.txt`. While it runs, the
worker imports the run folder every 30 seconds, so the run page follows it (the page reloads itself); at
the end the run is imported once more with its contract checks.

Not yet: a call budget check before queueing. The release environment is the Docker image (one tag per
commit, `deploy/Dockerfile`); the login is Caddy's, in front of the pages (`deploy/`).

## The model gateway

One OpenAI-compatible endpoint in front of Bifrost, the scorer service and the providers of `models.yaml`
(04, section 3.2). Provider keys live only in the gateway's secret file; clients hold a gateway token.

```bash
zeus-lab token create worker --kind service          # printed once; the store keeps its SHA-256
zeus-lab token create gena --kind sandbox --daily-cap 3000
zeus-lab gateway --config gateway.yaml               # port 8200; deploy/env/gateway.yaml.example
```

Clients send the token as `Authorization: Bearer` or as Bifrost's `x-bf-vk`, so code written for Bifrost
works when `BIFROST_BASE_URL` points at `http://<gateway>:8200/bifrost/v1`. `zeus` itself sends every provider (Bifrost, GenAI4Science, OpenAI, Anthropic,
Gemini, the scorer) through the gateway when `ZEUS_GATEWAY_URL` and `ZEUS_GATEWAY_TOKEN` are set: to
`<gateway>/<provider>/v1` with the token, so the process holds no provider key; the worker of a deployment
does this. `POST /v1/chat/completions`
takes a `models.yaml` name (`tk-mistral`) or `<provider>:<model id>`. Each upstream model has a
concurrency limit across all runs and people; waiting calls go by the token's queue (pipeline, background,
sandbox), and a sandbox token holds at most `sandbox_share` of a model's slots. Every call becomes a span
and an `llm_call` row (time to first byte, latency, tokens, queue wait, token name), tagged with the run and
stage when the client sends `X-Zeus-Run` and `X-Zeus-Stage` (`zeus-run` does when the platform starts it);
the request and answer go to a compressed file under `bodies_dir`. Calls without a run tag are grouped per
token and day into runs with the layout `gateway`.

## The Models page: your own endpoints and keys

`/models` lists the models of `models.yaml` (the TK's on Bifrost, GenAI4Science as `sci-glm` (GLM 5.3),
`sci-qwen`, `sci-gemma`, `sci-gpt-oss`, `sci-mistral`, the public APIs) and lets anyone add an
OpenAI-compatible endpoint (name, base URL, how the key is sent: `bearer`, `x-bf-vk` or `x-api-key`, the
key) and model names on it (`zeus_lab.endpoints`, tables `endpoint` and `custom_model`). The key is
encrypted with the deployment's `ZEUS_LAB_SECRET_KEY` (`zeus-lab secret-key`, Fernet) and never shown again,
only its last four characters. The gateway rereads the endpoints every few seconds and decrypts the key when
it forwards a call; the worker gives each run a `models.yaml` with the page's names added (no keys), so a
config can say `generators: [elte-llama-70b]` or `elte:<model id>`.

## Zeus Lab on your own computer

```bash
tools/zeus_lab_local.sh setup     # once: venv, database, secret files in ~/zeus-lab-local
tools/zeus_lab_local.sh start     # pages http://127.0.0.1:8100, gateway :8200, a worker
tools/zeus_lab_local.sh restart   # after editing ~/zeus-lab-local/secrets/gateway.env (provider keys)
```

## The scholarly HTTP cache

```bash
zeus-lab cache --config httpcache.yaml               # port 15100; deploy/env/httpcache.yaml.example
curl 'http://localhost:15100/s2/graph/v1/paper/search?query=polarization'
```

`/<host>/<path>` for `s2`, `openalex`, `crossref`, `core` and `europepmc`. The cache adds the API key
from its secret file, keeps one rate per host for everyone, keeps 200 answers (searches for days, records
for weeks; `Cache-Control: no-cache` skips it) and says `x-zeus-cache: hit` or `miss`. Keys never enter the
cache key or the store (one SQLite file, safe to delete).

## Deployment

[`deploy/`](../deploy/INSTALL_HU.md) holds the image (`deploy/Dockerfile`, tagged with the commit), the
Compose file for Faramir (pages and API behind a Caddy login on port 8100, worker, gateway on 8200, cache
on 15100), Postgres for Orc, example secret files (`deploy/env/*.example`) and `deploy/backup.sh` (nightly
`pg_dump` on Orc, run folders copied to Orc). Everything runs as the user's own account with Docker, no
sudo. The step-by-step guide is in Hungarian: [INSTALL_HU.md](../deploy/INSTALL_HU.md).

Without an account on the machines, the same platform goes up as two Portainer stacks built straight from
this branch ([PORTAINER_HU.md](../deploy/PORTAINER_HU.md)): `deploy/portainer/orc.yml` (Postgres and a
nightly `pg_dump`) and `deploy/portainer/faramir.yml` (pages, worker, gateway, cache). They need no host
folder: data in named volumes, keys and passwords in the stack's variables. The pages then have their own
login (`zeus_lab.auth`: `ZEUS_UI_PASSWORD_HASH` from `zeus-lab hash-password`, PBKDF2), the gateway and
the cache read their keys from the environment (`secrets_from_env: true`), and the lab container sets the
worker's token from `ZEUS_WORKER_TOKEN` at every start (`zeus-lab token ensure`). The Faramir stack was run
end to end in Docker: login, a gateway call with the key swapped, and a mock run launched from the pages and
finished by the worker. Over the VPN only
ports 8000-15000 are reachable, which is why the pages and the gateway are inside that range and the
database and the cache outside it.

## Tests

```bash
pytest -q platform/tests                                       # SQLite
ZEUS_LAB_TEST_DB=postgresql+psycopg://... pytest -q platform/tests   # the same tests on Postgres
```

The tests run on the module fixtures of step 1.10 (`fixtures/`); one launches a mock run from the Launch
page and lets a worker run it to the analysis (MVP criterion 1, on one machine). The CI job `platform` runs
them on SQLite and Postgres 16.

## The graph view

`/runs/{run}/graph` draws a run the way one draws a network: each stage is a box (rounded: it made model
calls; square: code only; dashed: a check), each arrow the table one stage hands to the next, labelled
`name [rows]`. Clicking a box highlights what it came from and what it fed, and the side panel lists its
inputs, outputs and failed calls. A failed call is the only red on the page; opening it shows the error and
the traceback through the run (the stages upstream of it, nearest first) and what ran downstream. This is
concept B of the run visualization design (19 December 2026). The edges of a `zeus-run` folder are written
out in `zeus_lab.graph.ZEUS_EDGES`; other layouts get a chain in stage order. For a run with a trace (`spans.jsonl`), a
stage opens into its agents (`?expand=<stage>`, from `GET /api/runs/{run}/dataflow?collapse=agent`): one box per
role in a dashed group, in rows of the dataflow, with feedback between rounds as loops on the right;
clicking an agent lists what it read and handed on, with the entity roles (subject, context, feedback,
opponent).
