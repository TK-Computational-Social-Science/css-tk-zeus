"""The platform API, read side (step 2.5 of docs/integration/08_ROADMAP.md; 05, section 8).

    zeus-lab serve                        # http://127.0.0.1:8100/api/runs, docs at /api/docs

| Endpoint | Gives |
|---|---|
| GET /api/health | the store's dialect and the number of runs |
| GET /api/runs?study=&status=&layout= | runs, newest first, with their number of calls |
| GET /api/runs/{run} | a run, its stages in order, its contract checks, counts per stage |
| GET /api/runs/{run}/timeline | stages and calls with start and end, for the Gantt view |
| GET /api/runs/{run}/calls?stage=&model=&status= | call metadata in time order |
| GET /api/runs/{run}/graph | the run as a computation graph: nodes (stages), edges (tables), not paged |
| GET /api/calls/{span_id} | one call: metadata, the prompt and answer records, the table rows citing it |
| GET /api/calls?call_id= | where a call_id cited in a table was traced |
| GET /api/runs/{run}/artifacts | the run's files with hash, rows, stage and contract result |
| GET /api/runs/{run}/artifacts/{path}?format=rows&offset=&limit= | a file, or a table as JSON rows |
| POST /api/import | import the configured run roots again (ZEUS_LAB_RUN_ROOTS) |
| POST /api/runs | launch a run: a zeus-run config, the last stage, the queue; returns the job |
| GET /api/jobs, /api/jobs/{id}, /api/jobs/{id}/log | jobs, one job, the end of its log |
| POST /api/jobs/{id}/cancel, /retry | stop a job (running: at the worker's next heartbeat); queue it again |

{run} is the run's key (16 hex characters) or its run_id when that is unique. Jobs are run by
`zeus-lab worker` (step 2.4). Login and roles come with the deployment (step 2.7); until then the API binds
to 127.0.0.1.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from sqlalchemy import func, select
from sqlalchemy.engine import Engine

from . import __version__, importer, jobs, store
from . import schema as s

STAGES = ("setup", "concept", "ideas", "review", "treatments", "reports", "sample", "room", "responses",
          "analysis")                            # zeus.unified.STAGES
TABLE_SUFFIXES = {".csv", ".parquet"}
MAX_TABLE_BYTES = 50_000_000


def run_roots(value: str | None = None) -> list[Path]:
    """The folders POST /api/import scans: ZEUS_LAB_RUN_ROOTS, separated by the OS path separator."""
    value = value if value is not None else os.environ.get("ZEUS_LAB_RUN_ROOTS", "")
    return [Path(p) for p in value.split(os.pathsep) if p.strip()]


def _rows(conn, query) -> list[dict]:
    return [dict(r._mapping) for r in conn.execute(query)]


def _read_table(path: Path, columns=None):
    import pandas as pd
    if path.suffix == ".parquet":
        return pd.read_parquet(path, columns=columns)
    if columns:
        return pd.read_csv(path, usecols=lambda c: c in columns, dtype=str)
    return pd.read_csv(path)


def _json_rows(df) -> dict:
    data = json.loads(df.to_json(orient="split", date_format="iso", default_handler=str))
    return {"columns": data["columns"], "rows": data["data"]}


def get_run(conn, ref: str) -> dict:
    """A run by its key, or by its run_id when that names one run."""
    found = _rows(conn, select(s.run).where(s.run.c.id == ref))
    if not found:
        found = _rows(conn, select(s.run).where(s.run.c.run_id == ref))
    if not found:
        raise HTTPException(404, f"no run {ref!r}")
    if len(found) > 1:
        raise HTTPException(409, f"run_id {ref!r} names {len(found)} runs; use the key: "
                                 + ", ".join(r["id"] for r in found))
    return found[0]


def file_of(run: dict, rel: str) -> Path:
    """A file of the run folder; nothing outside it."""
    base = Path(run["folder"]).resolve()
    path = (base / rel).resolve()
    if base not in path.parents or not path.is_file():
        raise HTTPException(404, f"no file {rel!r} in run {run['id']}")
    return path


def list_runs(engine: Engine, study=None, status=None, layout=None) -> list[dict]:
    out = store.list_runs(engine)
    for key, value in (("study_id", study), ("status", status), ("layout", layout)):
        if value:
            out = [r for r in out if r[key] == value]
    for r in out:
        r.pop("manifest_json", None)
        r.pop("config_json", None)
    return out


def run_detail(engine: Engine, ref: str) -> dict:
    with engine.connect() as conn:
        run = get_run(conn, ref)
        stages = _rows(conn, select(s.stage_run).where(s.stage_run.c.run_id == run["id"])
                       .order_by(s.stage_run.c.position))
        per_stage = dict(conn.execute(
            select(s.stage_run.c.stage, func.count(s.span.c.id))
            .join(s.span, s.span.c.stage_run_id == s.stage_run.c.id)
            .where(s.stage_run.c.run_id == run["id"], s.span.c.kind == "llm")
            .group_by(s.stage_run.c.stage)).all())
        errors = dict(conn.execute(
            select(s.stage_run.c.stage, func.count(s.span.c.id))
            .join(s.span, s.span.c.stage_run_id == s.stage_run.c.id)
            .where(s.stage_run.c.run_id == run["id"], s.span.c.kind == "llm", s.span.c.status != "ok")
            .group_by(s.stage_run.c.stage)).all())
        files = dict(conn.execute(
            select(s.artifact.c.stage, func.count()).where(s.artifact.c.run_id == run["id"])
            .group_by(s.artifact.c.stage)).all())
        checks = _rows(conn, select(s.contract_check).where(s.contract_check.c.run_id == run["id"])
                       .order_by(s.contract_check.c.contract))
        release = None
        if run["release_id"]:
            release = (_rows(conn, select(s.release).where(s.release.c.id == run["release_id"])) or [None])[0]
    for st in stages:
        st["calls"] = per_stage.get(st["stage"], 0)
        st["failed_calls"] = errors.get(st["stage"], 0)
        st["files"] = files.get(st["stage"], 0)
    return {"run": run, "release": release, "stages": stages, "contract_checks": checks}


def timeline(engine: Engine, ref: str) -> dict:
    with engine.connect() as conn:
        run = get_run(conn, ref)
        stages = _rows(conn, select(s.stage_run.c.id, s.stage_run.c.stage, s.stage_run.c.status,
                                    s.stage_run.c.started_at, s.stage_run.c.ended_at)
                       .where(s.stage_run.c.run_id == run["id"]).order_by(s.stage_run.c.position))
        spans = _rows(conn, select(s.span.c.id, s.span.c.stage_run_id, s.span.c.kind, s.span.c.name,
                                   s.span.c.started_at, s.span.c.ended_at, s.span.c.status,
                                   s.llm_call.c.model, s.llm_call.c.latency_ms)
                      .outerjoin(s.llm_call, s.llm_call.c.span_id == s.span.c.id)
                      .where(s.span.c.run_id == run["id"], s.span.c.kind != "module")
                      .order_by(s.span.c.started_at, s.span.c.id))
    return {"run": {k: run[k] for k in ("id", "run_id", "status", "started_at", "ended_at")},
            "stages": stages, "spans": spans}


def run_calls(engine: Engine, ref: str, stage=None, model=None, status=None) -> list[dict]:
    with engine.connect() as conn:
        run = get_run(conn, ref)
    out = store.run_calls(engine, run["id"])
    for key, value in (("stage", stage), ("model", model), ("status", status)):
        if value:
            out = [c for c in out if c[key] == value]
    return out


def call_detail(engine: Engine, span_id: str) -> dict:
    with engine.connect() as conn:
        found = _rows(conn, select(s.span, s.llm_call, s.run.c.folder, s.stage_run.c.stage)
                      .join(s.llm_call, s.llm_call.c.span_id == s.span.c.id)
                      .join(s.run, s.run.c.id == s.span.c.run_id)
                      .outerjoin(s.stage_run, s.stage_run.c.id == s.span.c.stage_run_id)
                      .where(s.span.c.id == span_id))
        if not found:
            raise HTTPException(404, f"no call {span_id!r}")
        call = found[0]
        tables = _rows(conn, select(s.artifact.c.path).where(
            s.artifact.c.run_id == call["run_id"], s.artifact.c.bytes <= MAX_TABLE_BYTES))
    folder = call.pop("folder")
    request = importer.read_pointer(folder, call["request_path"])
    response = None
    if call["response_path"] and call["response_path"] != call["request_path"]:
        response = importer.read_pointer(folder, call["response_path"])
    cited_by = []
    if call["call_id"]:
        for t in tables:
            if Path(t["path"]).suffix not in TABLE_SUFFIXES:
                continue
            try:
                df = _read_table(Path(folder) / t["path"], columns=["call_id"])
            except Exception:  # noqa: BLE001  a table without the column, or unreadable: not citing
                continue
            if "call_id" not in df.columns:
                continue
            hits = [int(i) for i in df.index[df["call_id"].astype(str) == call["call_id"]]]
            if hits:
                cited_by.append({"path": t["path"], "rows": hits})
    return {"call": call, "request": request, "response": response, "cited_by": cited_by}


def artifacts(engine: Engine, ref: str) -> list[dict]:
    with engine.connect() as conn:
        run = get_run(conn, ref)
        return _rows(conn, select(s.artifact).where(s.artifact.c.run_id == run["id"])
                     .order_by(s.artifact.c.path))


def table_rows(path: Path, offset: int = 0, limit: int = 200) -> dict:
    if path.suffix not in TABLE_SUFFIXES:
        raise HTTPException(400, "format=rows needs a .csv or .parquet file")
    if path.stat().st_size > MAX_TABLE_BYTES:
        raise HTTPException(413, "table too large to show; download it with format=file")
    df = _read_table(path)
    return {"total": len(df), "offset": offset, **_json_rows(df.iloc[offset:offset + limit])}


def launch_spec(config, through: str | None = None, base_dir: str | None = None) -> dict:
    """A pipeline job's spec from a zeus-run config (a mapping or YAML text). zeus-run checks the settings
    themselves; here only what the worker relies on."""
    import yaml
    if isinstance(config, str):
        try:
            config = yaml.safe_load(config)
        except yaml.YAMLError as exc:
            raise HTTPException(400, f"the config is not valid YAML: {exc}") from exc
    if not isinstance(config, dict):
        raise HTTPException(400, "the config must be a mapping of zeus-run settings")
    if config.get("mode", "mock") not in {"mock", "live"}:
        raise HTTPException(400, "mode must be mock or live")
    rid = config.get("run_id")
    if rid is not None and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", str(rid)):
        raise HTTPException(400, "run_id must be a simple folder name")
    config.pop("root", None)                            # the worker decides where runs are written
    if through is not None and through not in STAGES:
        raise HTTPException(400, f"through must be one of {', '.join(STAGES)}")
    return {"kind": "pipeline", "config": config, "through": through, "base_dir": base_dir}


def job_or_404(engine: Engine, job_id: str) -> dict:
    job = jobs.get(engine, job_id)
    if job is None:
        raise HTTPException(404, f"no job {job_id!r}")
    return job


def job_log(job: dict, tail: int = 200) -> str:
    if not job.get("log_path"):
        return ""
    try:
        lines = Path(job["log_path"]).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(lines[-tail:])


def create_app(engine: Engine | None = None, roots: list[Path] | None = None, ui: bool = True,
               login: bool = False) -> FastAPI:
    """login=True puts the basic-auth login of zeus_lab.auth in front (when ZEUS_UI_PASSWORD_HASH is set)."""
    engine = engine or store.connect()
    roots = run_roots() if roots is None else roots
    app = FastAPI(title="Zeus Lab", version=__version__, docs_url="/api/docs", openapi_url="/api/openapi.json")
    if login:
        from .auth import add_login
        add_login(app)

    @app.get("/api/health")
    def health():
        with engine.connect() as conn:
            runs = conn.execute(select(func.count()).select_from(s.run)).scalar_one()
        return {"status": "ok", "version": __version__, "database": engine.dialect.name, "runs": runs}

    @app.get("/api/runs")
    def api_runs(study: str | None = None, status: str | None = None, layout: str | None = None):
        return list_runs(engine, study, status, layout)

    @app.get("/api/runs/{ref}")
    def api_run(ref: str):
        return run_detail(engine, ref)

    @app.get("/api/runs/{ref}/timeline")
    def api_timeline(ref: str):
        return timeline(engine, ref)

    @app.get("/api/runs/{ref}/graph")
    def api_graph(ref: str):
        from . import graph
        return graph.build(engine, ref)

    @app.get("/api/runs/{ref}/dataflow")
    def api_dataflow(ref: str, collapse: str | None = None):
        from . import dataflow
        return dataflow.build(engine, ref, collapse)

    @app.get("/api/runs/{ref}/calls")
    def api_run_calls(ref: str, stage: str | None = None, model: str | None = None, status: str | None = None):
        return run_calls(engine, ref, stage, model, status)

    @app.get("/api/calls")
    def api_calls_by_id(call_id: str = Query(..., min_length=1)):
        return store.find_call(engine, call_id)

    @app.get("/api/calls/{span_id:path}")
    def api_call(span_id: str):
        return call_detail(engine, span_id)

    @app.get("/api/runs/{ref}/artifacts")
    def api_artifacts(ref: str):
        return artifacts(engine, ref)

    @app.get("/api/runs/{ref}/artifacts/{rel:path}")
    def api_artifact_file(ref: str, rel: str, format: str = "file", offset: int = Query(0, ge=0),
                          limit: int = Query(200, ge=1, le=5000)):
        with engine.connect() as conn:
            run = get_run(conn, ref)
        path = file_of(run, rel)
        if format == "file":
            return FileResponse(path, filename=path.name)
        if format != "rows":
            raise HTTPException(400, "format is file or rows")
        return {"path": rel, **table_rows(path, offset, limit)}

    @app.post("/api/import")
    def api_reimport():
        if not roots:
            raise HTTPException(400, "no run roots configured (ZEUS_LAB_RUN_ROOTS)")
        out = []
        for root in roots:
            if root.is_dir():
                out.extend(importer.import_tree(engine, root))
        return {"imported": out}

    @app.post("/api/runs")
    def api_launch(body: dict = Body(...)):
        """Launch a run: {"config": {...} or "YAML text", "through": "analysis", "queue": "pipeline"}."""
        spec = launch_spec(body.get("config"), body.get("through"))
        return jobs.submit(engine, spec, queue=body.get("queue", "pipeline"), created_by=body.get("created_by"))

    @app.get("/api/jobs")
    def api_jobs(status: str | None = None):
        return jobs.list_jobs(engine, status)

    @app.get("/api/jobs/{job_id}")
    def api_job(job_id: str):
        return job_or_404(engine, job_id)

    @app.get("/api/jobs/{job_id}/log", response_class=PlainTextResponse)
    def api_job_log(job_id: str, tail: int = Query(200, ge=1, le=20000)):
        return job_log(job_or_404(engine, job_id), tail)

    @app.post("/api/jobs/{job_id}/cancel")
    def api_cancel(job_id: str):
        job_or_404(engine, job_id)
        return jobs.cancel(engine, job_id)

    @app.post("/api/jobs/{job_id}/retry")
    def api_retry(job_id: str):
        job_or_404(engine, job_id)
        return jobs.retry(engine, job_id)

    if ui:
        from .ui import mount
        mount(app, engine)
    return app
