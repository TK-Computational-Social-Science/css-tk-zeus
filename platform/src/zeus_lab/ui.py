"""The platform's pages (step 2.6; 05, sections 2 and 7): Runs, Run detail with the stage timeline, Calls
explorer, one call, Artifacts and a file viewer. Server-rendered with Jinja (decision A11), in the TK's
"Hivatalos kék" tokens, light and dark. The pages read the same functions as the API.
"""
from __future__ import annotations

import datetime as dt
from collections import defaultdict
import json
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.engine import Engine

from . import __version__, api, jobs, store

HERE = Path(__file__).parent
TEXT_SUFFIXES = {".json", ".jsonl", ".md", ".txt", ".yaml", ".yml", ".tex", ".bib", ".log", ".csv"}
MAX_TEXT_BYTES = 2_000_000
DEFAULT_CONFIG = Path(__file__).resolve().parents[3] / "examples" / "zeus_mock.yaml"   # the Launch form's start

# Status -> (glyph, CSS class). Status is never shown by colour alone (05, section 7).
STATUS = {
    "complete": ("●", "ok"), "ok": ("●", "ok"), "no_design": ("●", "ok"), "no_eligible_ideas": ("●", "ok"),
    "running": ("◐", "run"), "queued": ("○", "run"),
    "done": ("●", "ok"), "cancelled": ("■", "muted"), "dead": ("✕", "fail"),
    "partial": ("▲", "warn"), "budget_exhausted": ("▲", "warn"), "stalled": ("▲", "warn"),
    "no answer": ("▲", "warn"),
    "failed": ("✕", "fail"), "error": ("✕", "fail"),
    "found": ("◇", "muted"), "pending": ("○", "muted"), "unknown": ("○", "muted"),
    # Verdicts of the forensic audit (zeus.audit.forensic), the toolkit's epistemic scale.
    "impossible": ("✕", "fail"), "highly_suspicious": ("▲", "fail"), "suspicious": ("▲", "warn"),
    "indeterminate": ("○", "muted"), "consistent": ("●", "ok"), "nothing_to_check": ("○", "muted"),
}


def _aware(t):
    if t is None:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def duration(start, end) -> str:
    if not start or not end:
        return "–"
    seconds = (_aware(end) - _aware(start)).total_seconds()
    if seconds < 60:
        return f"{seconds:.0f} s"
    if seconds < 3600:
        return f"{seconds // 60:.0f} min {seconds % 60:.0f} s"
    return f"{seconds // 3600:.0f} h {seconds % 3600 // 60:.0f} min"


def when(t) -> str:
    """A time in UTC (the pages label it so)."""
    return _aware(t).strftime("%Y-%m-%d %H:%M:%S") if t else "–"


def size(n) -> str:
    if n is None:
        return "–"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return str(n)


def number(n) -> str:
    return "–" if n is None else f"{n:,.0f}".replace(",", " ")


def gantt(data: dict, width: int = 960) -> dict:
    """Positions for the stage timeline: one row per stage, a bar from its first to its last call, a tick
    per call. Times without a recorded start (stages that made no call) get no bar."""
    label_w, pad, row_h = 128, 16, 28
    spans = [sp for sp in data["spans"] if sp["started_at"]]
    times = [_aware(t) for sp in spans for t in (sp["started_at"], sp["ended_at"]) if t]
    times += [_aware(t) for st in data["stages"] for t in (st["started_at"], st["ended_at"]) if t]
    if not times:
        return {"rows": [], "ticks": [], "height": 0, "width": width, "empty": True}
    t0, t1 = min(times), max(times)
    total = max((t1 - t0).total_seconds(), 1.0)
    plot_w = width - label_w - pad
    x = lambda t: label_w + plot_w * ((_aware(t) - t0).total_seconds() / total)  # noqa: E731
    rows = []
    for i, st in enumerate(data["stages"]):
        y = 32 + i * row_h
        bar = None
        if st["started_at"] and st["ended_at"]:
            x0, x1 = x(st["started_at"]), x(st["ended_at"])
            bar = {"x": x0, "w": max(x1 - x0, 3)}
        ticks = [{"x": x(sp["started_at"]), "w": max(x(sp["ended_at"]) - x(sp["started_at"]), 1.5)
                  if sp["ended_at"] else 1.5, "status": STATUS.get(sp["status"] or "", ("", "muted"))[1],
                  "title": f"{sp['name']} · {sp['model'] or ''} · {sp['status']}", "id": sp["id"]}
                 for sp in spans if sp["stage_run_id"] == st["id"]]
        rows.append({"stage": st["stage"], "status": st["status"], "y": y, "bar": bar, "calls": ticks})
    axis = []
    for k in range(5):
        seconds = total * k / 4
        label = f"+{seconds:.1f} s" if total < 10 else "+" + duration(t0, t0 + dt.timedelta(seconds=seconds))
        axis.append({"x": label_w + plot_w * k / 4, "label": label})
    return {"rows": rows, "ticks": axis, "height": 32 + len(rows) * row_h + 8, "width": width,
            "label_w": label_w, "row_h": row_h, "empty": False, "start": t0, "total": total}


def mount(app: FastAPI, engine: Engine) -> None:
    templates = Jinja2Templates(directory=str(HERE / "templates"))
    env = templates.env
    env.filters.update(duration=lambda pair: duration(*pair), when=when, size=size, number=number)
    env.globals.update(STATUS=STATUS, version=__version__)
    app.mount("/static", StaticFiles(directory=str(HERE / "static")), name="static")

    def page(request: Request, name: str, **context) -> HTMLResponse:
        return templates.TemplateResponse(request, name, context)

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def runs_page(request: Request, study: str | None = None, status: str | None = None):
        runs = api.list_runs(engine)
        studies = sorted({r["study_id"] for r in runs if r["study_id"]})
        statuses = sorted({r["status"] for r in runs if r["status"]})
        shown = [r for r in runs if (not study or r["study_id"] == study) and (not status or r["status"] == status)]
        return page(request, "runs.html", runs=shown, studies=studies, statuses=statuses, study=study,
                    status=status, total=len(runs))

    @app.get("/runs/{ref}", response_class=HTMLResponse, include_in_schema=False)
    def run_page(request: Request, ref: str):
        detail = api.run_detail(engine, ref)
        chart = gantt(api.timeline(engine, ref))
        return page(request, "run.html", gantt=chart, **detail)

    @app.get("/runs/{ref}/graph", response_class=HTMLResponse, include_in_schema=False)
    def graph_page(request: Request, ref: str, select: str | None = None, call: str | None = None,
                   expand: str | None = None, agent: str | None = None):
        from . import dataflow, graph
        data = graph.build(engine, ref)
        flow = dataflow.build(engine, ref, "agent")
        chosen = None
        if call:
            chosen = api.call_detail(engine, call)["call"]
            select = chosen["stage"]
        for name in (select, expand):
            if name and name not in data["layers"]:
                raise HTTPException(404, f"no stage {name!r} in run {data['run']['id']}")
        agents = {n["id"]: n for n in flow["nodes"] if n["layer"] == expand}
        if agent and agent not in agents:
            raise HTTPException(404, f"no agent {agent!r} in stage {expand!r}")
        drawn = graph.layout(data, None if agent else select, expand, flow, agent)
        nodes = {n["id"]: n for n in data["nodes"]}
        failed = [f | {"stage": n["id"]} for n in data["nodes"] for f in n["failed"]]
        roles = defaultdict(int)
        for n in flow["nodes"]:
            roles[n["layer"]] += 1
        flow_edges = [e for e in flow["edges"] if agent in (e["from"], e["to"])] if agent else []
        return page(request, "graph.html", run=data["run"], graph=drawn, nodes=nodes, selected=select,
                    node=nodes.get(select), call=chosen, failed=failed, expand=expand, roles=roles,
                    agent=agents.get(agent), agents=agents, agent_edges=flow_edges,
                    agent_model=next((a["model"] for a in flow["agents"]
                                      if agent in agents and a["id"] == agents[agent]["agent"]), None),
                    inputs=[e for e in data["edges"] if e["to"] == select],
                    outputs=[e for e in data["edges"] if e["from"] == select])

    @app.get("/runs/{ref}/calls", response_class=HTMLResponse, include_in_schema=False)
    def calls_page(request: Request, ref: str, stage: str | None = None, model: str | None = None,
                   status: str | None = None):
        detail = api.run_detail(engine, ref)
        every = api.run_calls(engine, ref)
        shown = [c for c in every if (not stage or c["stage"] == stage) and (not model or c["model"] == model)
                 and (not status or c["status"] == status)]
        options = {key: sorted({c[key] for c in every if c[key]}) for key in ("stage", "model", "status")}
        tokens = sum((c["prompt_tokens"] or 0) + (c["completion_tokens"] or 0) for c in shown)
        return page(request, "calls.html", run=detail["run"], calls=shown, options=options, total=len(every),
                    selected={"stage": stage, "model": model, "status": status}, tokens=tokens)

    @app.get("/calls/{span_id:path}", response_class=HTMLResponse, include_in_schema=False)
    def call_page(request: Request, span_id: str):
        detail = api.call_detail(engine, span_id)
        record = detail["request"] or {}
        answer = detail["response"] or record
        output = answer.get("output") if "output" in answer else answer.get("raw_response_text")
        pretty = output
        if isinstance(output, str):
            try:
                pretty = json.dumps(json.loads(output), indent=2, ensure_ascii=False)
            except (ValueError, TypeError):
                pretty = output
        elif output is not None:
            pretty = json.dumps(output, indent=2, ensure_ascii=False)
        messages = record.get("messages") if isinstance(record.get("messages"), list) else None
        return page(request, "call.html", call=detail["call"], cited_by=detail["cited_by"], messages=messages,
                    output=pretty, record=record)

    @app.get("/find-call", include_in_schema=False)
    def find_call(call_id: str):
        found = store.find_call(engine, call_id)
        if not found:
            raise HTTPException(404, f"no traced call with call_id {call_id!r}")
        return RedirectResponse(f"/calls/{found[0]['span_id']}", status_code=303)

    @app.get("/runs/{ref}/files", response_class=HTMLResponse, include_in_schema=False)
    def files_page(request: Request, ref: str):
        detail = api.run_detail(engine, ref)
        return page(request, "files.html", run=detail["run"], files=api.artifacts(engine, ref),
                    checks=detail["contract_checks"])

    @app.get("/runs/{ref}/files/{rel:path}", response_class=HTMLResponse, include_in_schema=False)
    def file_page(request: Request, ref: str, rel: str, offset: int = Query(0, ge=0),
                  highlight: int | None = None):
        detail = api.run_detail(engine, ref)
        path = api.file_of(detail["run"], rel)
        meta = next((a for a in api.artifacts(engine, ref) if a["path"] == rel), None)
        table = text = None
        if path.suffix in api.TABLE_SUFFIXES and path.stat().st_size <= api.MAX_TABLE_BYTES:
            if highlight is not None:
                offset = max(highlight - highlight % 100, 0)
            table = api.table_rows(path, offset, 100)
        elif path.suffix in TEXT_SUFFIXES and path.stat().st_size <= MAX_TEXT_BYTES:
            text = path.read_text(encoding="utf-8", errors="replace")
            if path.suffix == ".json":
                try:
                    text = json.dumps(json.loads(text), indent=2, ensure_ascii=False)
                except ValueError:
                    pass
        return page(request, "file.html", run=detail["run"], rel=rel, meta=meta, table=table, text=text,
                    highlight=highlight, image=path.suffix in {".png", ".svg", ".jpg"})

    @app.get("/launch", response_class=HTMLResponse, include_in_schema=False)
    def launch_page(request: Request):
        example = DEFAULT_CONFIG.read_text(encoding="utf-8") if DEFAULT_CONFIG.is_file() else "mode: mock\n"
        example = "\n".join(line for line in example.splitlines()
                             if not line.startswith(("root:", "run_id:")))
        return page(request, "launch.html", config=example, stages=api.STAGES, error=None, base=str(DEFAULT_CONFIG.parent))

    @app.post("/launch", include_in_schema=False)
    async def launch_submit(request: Request):
        form = {k: v[0] for k, v in parse_qs((await request.body()).decode("utf-8")).items()}
        try:
            spec = api.launch_spec(form.get("config", ""), form.get("through") or None)
            job = jobs.submit(engine, spec, queue=form.get("queue", "pipeline"))
        except (HTTPException, ValueError) as exc:
            detail = exc.detail if isinstance(exc, HTTPException) else str(exc)
            return page(request, "launch.html", config=form.get("config", ""), stages=api.STAGES, error=detail,
                        base=str(DEFAULT_CONFIG.parent))
        return RedirectResponse(f"/jobs/{job['id']}", status_code=303)

    @app.get("/jobs", response_class=HTMLResponse, include_in_schema=False)
    def jobs_page(request: Request):
        return page(request, "jobs.html", jobs=jobs.list_jobs(engine))

    @app.get("/jobs/{job_id}", response_class=HTMLResponse, include_in_schema=False)
    def job_page(request: Request, job_id: str):
        job = api.job_or_404(engine, job_id)
        return page(request, "job.html", job=job, log=api.job_log(job, 300))

    @app.post("/jobs/{job_id}/{action}", include_in_schema=False)
    def job_action(job_id: str, action: str):
        api.job_or_404(engine, job_id)
        if action == "cancel":
            jobs.cancel(engine, job_id)
        elif action == "retry":
            jobs.retry(engine, job_id)
        else:
            raise HTTPException(404, f"no action {action!r}")
        return RedirectResponse(f"/jobs/{job_id}", status_code=303)

    # ------------------------------------------------------------------ module tests: one stage on fixed inputs
    def model_names() -> list[str]:
        from zeus.config import load_models

        from . import endpoints as ep
        base = load_models(None)
        _, merged, _ = ep.registry(engine, base)
        return sorted(merged)

    def modules_page_data(error=None, form=None):
        from . import modules as mod
        tests = [j for j in jobs.list_jobs(engine) if j["kind"] == "module"][:30]
        return dict(modules=mod.MODULES, sources=mod.sources(engine), models=model_names(),
                    role_labels=mod.ROLE_LABELS, tests=tests, error=error, form=form or {})

    @app.get("/modules", response_class=HTMLResponse, include_in_schema=False)
    def modules_page(request: Request):
        return page(request, "modules.html", **modules_page_data())

    @app.post("/modules", include_in_schema=False)
    async def modules_submit(request: Request):
        from . import modules as mod
        raw = parse_qs((await request.body()).decode("utf-8"))
        form = {k: v[0] for k, v in raw.items()}
        stage = form.get("stage", "")
        roles = mod.BY_STAGE.get(stage, {}).get("roles", [])
        chosen = {role: raw.get(f"{stage}.{role}", []) for role in roles}
        try:
            spec = mod.module_spec(engine, stage, form.get("source", ""), chosen, form.get("budget"))
            user = getattr(request.state, "user", None)
            job = jobs.submit(engine, spec, queue="pipeline", created_by=user)
        except (mod.ModuleError, ValueError) as exc:
            return page(request, "modules.html", **modules_page_data(str(exc), form))
        return RedirectResponse(f"/modules/{job['id']}", status_code=303)

    @app.get("/modules/{job_id}", response_class=HTMLResponse, include_in_schema=False)
    def module_result(request: Request, job_id: str):
        from . import modules as mod
        job = api.job_or_404(engine, job_id)
        if job["kind"] != "module":
            return RedirectResponse(f"/jobs/{job_id}", status_code=303)
        spec = job["spec_json"]
        folder = Path(job["run_folder"]) if job.get("run_folder") else None
        summary = mod.fork_summary(folder) if folder and folder.is_dir() else None
        files, preview, checks, run = [], None, [], None
        if summary:
            files = mod.outputs(folder, spec["stage"])
            tables = [f for f in files if f.endswith(".parquet")]
            if tables:
                try:
                    preview = {"name": tables[0], **api.table_rows(folder / tables[0], 0, 20)}
                except HTTPException:
                    preview = None
        if job.get("run_key"):
            try:
                detail = api.run_detail(engine, job["run_key"])
                run, checks = detail["run"], detail["contract_checks"]
            except HTTPException:
                pass
        module = mod.BY_STAGE.get(spec["stage"], {"title": spec["stage"]})
        return page(request, "module.html", job=job, spec=spec, module=module, summary=summary, files=files,
                    preview=preview, checks=checks, run=run, log=api.job_log(job, 40),
                    role_labels=mod.ROLE_LABELS)

    # ------------------------------------------------------------------ models: models.yaml + the page's own
    def models_page_data(error=None, form=None):
        from zeus.config import load_models

        from . import endpoints as ep
        base = load_models(None)
        return dict(yaml_providers={k: v for k, v in (base.get("providers") or {}).items() if not v.get("mock")},
                    yaml_models={k: v for k, v in (base.get("models") or {}).items()
                                 if not ((base.get("providers") or {}).get(v.get("provider")) or {}).get("mock")},
                    endpoints=ep.list_endpoints(engine), custom=ep.list_models(engine),
                    can_store_keys=ep.can_store_keys(), auth_styles=list(ep.AUTH_STYLES), error=error,
                    form=form or {})

    @app.get("/models", response_class=HTMLResponse, include_in_schema=False)
    def models_page(request: Request):
        return page(request, "models.html", **models_page_data())

    @app.post("/models/{what}", include_in_schema=False)
    async def models_add(request: Request, what: str):
        from zeus.config import load_models

        from . import endpoints as ep
        form = {k: v[0] for k, v in parse_qs((await request.body()).decode("utf-8")).items()}
        base = load_models(None)
        yaml_providers = set(base.get("providers") or {})
        try:
            if what == "endpoint":
                ep.add_endpoint(engine, form.get("name", ""), form.get("base_url", ""), form.get("auth", "bearer"),
                                form.get("key"), form.get("note"), created_by="page", reserved=yaml_providers)
            elif what == "model":
                providers = yaml_providers | {e["name"] for e in ep.list_endpoints(engine)}
                ep.add_model(engine, form.get("name", ""), form.get("provider", ""), form.get("model", ""),
                             {k: form.get(k) for k in ep.SETTINGS}, providers=providers,
                             reserved=set(base.get("models") or {}), created_by="page")
            else:
                raise HTTPException(404, f"nothing to add as {what!r}")
        except ep.EndpointError as exc:
            form.pop("key", None)                     # never echo a key back into the page
            return page(request, "models.html", **models_page_data(str(exc), form))
        return RedirectResponse("/models", status_code=303)

    @app.post("/models/{what}/{name}/delete", include_in_schema=False)
    def models_delete(what: str, name: str):
        from . import endpoints as ep
        if what == "endpoint":
            ep.remove_endpoint(engine, name)
        elif what == "model":
            ep.remove_model(engine, name)
        else:
            raise HTTPException(404, f"nothing to remove as {what!r}")
        return RedirectResponse("/models", status_code=303)

    @app.exception_handler(HTTPException)
    async def not_found(request: Request, exc: HTTPException):
        if request.url.path.startswith("/api/"):
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
        return templates.TemplateResponse(request, "error.html", {"status": exc.status_code, "detail": exc.detail},
                                          status_code=exc.status_code)
