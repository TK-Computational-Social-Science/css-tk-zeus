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
| 2.6 | UI (`zeus_lab.ui`): Runs, Run detail with the stage timeline, Calls explorer, one call, Files, a file viewer, Launch, Jobs | done |
| 2.4 | Jobs and workers (`zeus_lab.jobs`, `zeus_lab.worker`) | done; release environments come with 2.7 |
| 2.1, 2.2, 2.7, 2.8 | Gateway, HTTP cache, deployment, sandbox | next; they need the TK machines to be tested for real |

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

Not yet: release environments (a virtualenv and R library per pinned release; until the deployment, a
worker runs the code it is installed with), a call budget check before queueing, and a login.

## Tests

```bash
pytest -q platform/tests                                       # SQLite
ZEUS_LAB_TEST_DB=postgresql+psycopg://... pytest -q platform/tests   # the same tests on Postgres
```

The tests run on the module fixtures of step 1.10 (`fixtures/`); one launches a mock run from the Launch
page and lets a worker run it to the analysis (MVP criterion 1, on one machine). The CI job `platform` runs
them on SQLite and Postgres 16.
