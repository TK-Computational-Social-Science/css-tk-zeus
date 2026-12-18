"""zeus-lab: the platform's command line.

    zeus-lab init                         make the tables (SQLite file or Postgres database)
    zeus-lab import runs/ fixtures/       import every run folder at or below each path (again)
    zeus-lab runs                         list the imported runs
    zeus-lab calls <run key>              the model calls of one run
    zeus-lab call <call_id>               where a call_id cited in a result table was traced
    zeus-lab serve [--port 8100]          the pages and the API (docs at /api/docs); 127.0.0.1 until login exists
    zeus-lab launch config.yaml           queue a zeus-run job (the config's relative paths: from its folder)
    zeus-lab jobs                         the jobs, newest first
    zeus-lab worker --runs <folder>       take jobs and run them (--once: one job, then stop)
    zeus-lab gateway --config gateway.yaml   the model gateway (port 8200)
    zeus-lab token create <name> --kind person|run|sandbox|service [--daily-cap N]   prints the token once
    zeus-lab token ensure <name> --from-env VAR [--kind service]                 a token whose value the environment holds
    zeus-lab token list | revoke <name>
    zeus-lab secret-key                                                            the key that encrypts the Models page's API keys
    zeus-lab hash-password                                                         the pages' login (ZEUS_UI_PASSWORD_HASH)
    zeus-lab cache --config httpcache.yaml   the scholarly HTTP cache (port 15100)

The store is chosen with --db or ZEUS_LAB_DB (default: sqlite:///zeus_lab.db in the current folder).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import importer, store


def _fmt(value) -> str:
    if value is None:
        return "-"
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, float):
        return f"{value:.0f}"
    return str(value)


def _table(rows: list[dict], columns: list[str]) -> str:
    cells = [[_fmt(r.get(c)) for c in columns] for r in rows]
    widths = [max([len(c)] + [len(row[i]) for row in cells]) for i, c in enumerate(columns)]
    line = lambda values: "  ".join(v.ljust(w) for v, w in zip(values, widths)).rstrip()  # noqa: E731
    return "\n".join([line(columns)] + [line(row) for row in cells])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="zeus-lab", description=__doc__.split("\n\n")[0])
    parser.add_argument("--db", help="database URL (default: ZEUS_LAB_DB or sqlite:///zeus_lab.db)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="make the tables")
    imp = sub.add_parser("import", help="import run folders")
    imp.add_argument("paths", nargs="+")
    imp.add_argument("--no-contracts", action="store_true", help="skip the contract checks")
    sub.add_parser("runs", help="list runs")
    calls = sub.add_parser("calls", help="the model calls of a run")
    calls.add_argument("run")
    call = sub.add_parser("call", help="find a call_id")
    call.add_argument("call_id")
    serve = sub.add_parser("serve", help="run the API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8100)
    serve.add_argument("--roots", help="run folders that POST /api/import scans (default: ZEUS_LAB_RUN_ROOTS)")
    launch = sub.add_parser("launch", help="queue a zeus-run job")
    launch.add_argument("config")
    launch.add_argument("--through", help="the last stage")
    launch.add_argument("--queue", default="pipeline")
    sub.add_parser("jobs", help="list jobs")
    worker = sub.add_parser("worker", help="run jobs")
    worker.add_argument("--runs", required=True, help="the folder runs are written to")
    worker.add_argument("--queues", default="pipeline,background,sandbox")
    worker.add_argument("--once", action="store_true", help="run one job if there is one, then stop")
    worker.add_argument("--memory-mb", type=int, help="memory limit per job")
    worker.add_argument("--cpu-seconds", type=int, help="CPU time limit per job")
    gw = sub.add_parser("gateway", help="run the model gateway")
    gw.add_argument("--config", required=True)
    gw.add_argument("--host", default="127.0.0.1")
    gw.add_argument("--port", type=int, default=8200)
    tok = sub.add_parser("token", help="gateway tokens")
    tok_sub = tok.add_subparsers(dest="token_command", required=True)
    tc = tok_sub.add_parser("create")
    tc.add_argument("name")
    tc.add_argument("--kind", default="person", choices=["person", "run", "sandbox", "service"])
    tc.add_argument("--queue", choices=["pipeline", "background", "sandbox"])
    tc.add_argument("--daily-cap", type=int)
    te = tok_sub.add_parser("ensure", help="create or update a token whose value an environment variable holds")
    te.add_argument("name")
    te.add_argument("--from-env", required=True, metavar="VAR", help="the environment variable with the value")
    te.add_argument("--kind", default="service", choices=["person", "run", "sandbox", "service"])
    te.add_argument("--queue", choices=["pipeline", "background", "sandbox"])
    te.add_argument("--daily-cap", type=int)
    tok_sub.add_parser("list")
    tr = tok_sub.add_parser("revoke")
    tr.add_argument("name")
    sub.add_parser("hash-password", help="hash a password for ZEUS_UI_PASSWORD_HASH (the pages' login)")
    sub.add_parser("secret-key", help="a new ZEUS_LAB_SECRET_KEY (encrypts the keys of the Models page)")
    hc = sub.add_parser("cache", help="run the scholarly HTTP cache")
    hc.add_argument("--config", required=True)
    hc.add_argument("--host", default="127.0.0.1")
    hc.add_argument("--port", type=int, default=15100)
    args = parser.parse_args(argv)

    if args.command == "secret-key":          # needs no database
        from .endpoints import new_secret_key
        print(new_secret_key())
        return 0
    if args.command == "hash-password":       # needs no database
        import getpass

        from .auth import hash_password
        first = getpass.getpass("password: ")
        if not first or first != getpass.getpass("again: "):
            print("the two passwords differ (or are empty)", file=sys.stderr)
            return 1
        print(hash_password(first))
        return 0
    if args.command == "cache":               # needs no database
        import uvicorn

        from .httpcache import CacheConfig, create_cache
        uvicorn.run(create_cache(CacheConfig.load(args.config)), host=args.host, port=args.port)
        return 0
    engine = store.connect(args.db)
    if args.command == "init":
        print(f"tables ready in {engine.url.render_as_string(hide_password=True)}")
    elif args.command == "import":
        found = 0
        for path in args.paths:
            if not Path(path).is_dir():
                print(f"not a folder: {path}", file=sys.stderr)
                return 1
            for summary in importer.import_tree(engine, path, contracts=not args.no_contracts):
                found += 1
                failed = [name for name, ok in summary["contracts"].items() if not ok]
                print(f"{summary['key']}  {summary['run_id']}  {summary['layout']}  {summary['status']}  "
                      f"{summary['calls']} calls  {summary['artifacts']} files"
                      + (f"  contracts failed: {', '.join(failed)}" if failed else ""))
        if not found:
            print("no run folders found", file=sys.stderr)
            return 1
    elif args.command == "runs":
        print(_table(store.list_runs(engine),
                     ["id", "run_id", "study_id", "layout", "mode", "status", "started_at", "calls", "folder"]))
    elif args.command == "calls":
        print(_table(store.run_calls(engine, args.run),
                     ["started_at", "stage", "name", "model", "status", "latency_ms", "prompt_tokens",
                      "completion_tokens", "call_id"]))
    elif args.command == "call":
        rows = store.find_call(engine, args.call_id)
        if not rows:
            print(f"no traced call with call_id {args.call_id}", file=sys.stderr)
            return 1
        for row in rows:
            record = importer.read_pointer(row["folder"], row["request_path"])
            print(json.dumps({"run": row["run_id"], "folder": row["folder"], "stage": row["name"],
                              "model": row["model"], "request_path": row["request_path"],
                              "messages": (record or {}).get("messages"),
                              "output": (record or {}).get("output")}, indent=2, default=str))
    elif args.command == "launch":
        import yaml

        from .api import launch_spec
        from . import jobs
        from fastapi import HTTPException
        path = Path(args.config).resolve()
        try:
            spec = launch_spec(yaml.safe_load(path.read_text(encoding="utf-8")), args.through, str(path.parent))
        except HTTPException as exc:
            print(exc.detail, file=sys.stderr)
            return 1
        job = jobs.submit(engine, spec, queue=args.queue)
        print(f"job {job['id']} queued ({job['queue']})")
    elif args.command == "jobs":
        from . import jobs
        print(_table(jobs.list_jobs(engine), ["id", "queue", "status", "attempts", "created_at", "ended_at",
                                              "exit_code", "run_key"]))
    elif args.command == "worker":
        from .worker import Worker
        w = Worker(engine, args.runs, queues=[q for q in args.queues.split(",") if q],
                   memory_mb=args.memory_mb, cpu_seconds=args.cpu_seconds)
        if args.once:
            done = w.run_once()
            print(f"job {done['id']}: {done['status']}" if done else "no job queued")
            return 0 if done is None or done["status"] == "done" else 1
        w.run_forever()
    elif args.command == "gateway":
        import uvicorn

        from .gateway import GatewayConfig, create_gateway
        uvicorn.run(create_gateway(engine, GatewayConfig.load(args.config)), host=args.host, port=args.port)
    elif args.command == "token":
        from . import gateway
        if args.token_command == "create":
            token = gateway.create_token(engine, args.name, args.kind, args.queue, args.daily_cap)
            print(f"token for {args.name} ({args.kind}); shown once, store it in the user's .env:")
            print(token)
        elif args.token_command == "ensure":
            value = os.environ.get(args.from_env, "")
            if not value:
                print(f"{args.from_env} is not set: no token {args.name}", file=sys.stderr)
                return 1
            state = gateway.ensure_token(engine, args.name, value, args.kind, args.queue, args.daily_cap)
            print(f"token {args.name} ({args.kind}): {state}")
        elif args.token_command == "list":
            print(_table(gateway.list_tokens(engine), ["name", "kind", "queue", "daily_call_cap", "active",
                                                       "created_at", "last_used_at"]))
        else:
            if not gateway.revoke_token(engine, args.name):
                print(f"no token named {args.name}", file=sys.stderr)
                return 1
            print(f"revoked {args.name}")
    elif args.command == "serve":
        import uvicorn

        from .api import create_app, run_roots
        roots = run_roots(args.roots) if args.roots else None
        uvicorn.run(create_app(engine, roots, login=True), host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    sys.exit(main())
