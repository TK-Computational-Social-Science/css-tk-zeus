"""Opening the trace store and the queries the API and the command line share."""
from __future__ import annotations

import os

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.engine import Engine

from . import schema as s

DEFAULT_URL = "sqlite:///zeus_lab.db"


def database_url(url: str | None = None) -> str:
    """The URL given, else ZEUS_LAB_DB, else a SQLite file in the current folder."""
    return url or os.environ.get("ZEUS_LAB_DB") or DEFAULT_URL


def connect(url: str | None = None, *, create: bool = True) -> Engine:
    """An engine for the store; with create, the tables are made if they are missing.

    Postgres: postgresql+psycopg://user@host/zeus_lab (the password from PGPASSWORD or ~/.pgpass, never in
    the URL that is written down). SQLite: sqlite:///path/to/zeus_lab.db.
    """
    engine = create_engine(database_url(url), future=True)
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def _foreign_keys(dbapi_connection, _record):          # SQLite checks foreign keys only when asked
            dbapi_connection.execute("PRAGMA foreign_keys=ON")
    if create:
        s.metadata.create_all(engine)
    return engine


def list_runs(engine: Engine) -> list[dict]:
    """Every run, newest first, with its number of stages and calls."""
    calls = (select(s.span.c.run_id, func.count().label("calls"))
             .where(s.span.c.kind == "llm").group_by(s.span.c.run_id).subquery())
    query = (select(s.run, func.coalesce(calls.c.calls, 0).label("calls"))
             .outerjoin(calls, calls.c.run_id == s.run.c.id)
             .order_by(s.run.c.started_at.desc().nulls_last(), s.run.c.id))
    with engine.connect() as conn:
        return [dict(row._mapping) for row in conn.execute(query)]


def run_calls(engine: Engine, run_key: str) -> list[dict]:
    """The model calls of one run in time order, with their span's stage, name, times and status."""
    query = (select(s.span.c.id, s.span.c.name, s.span.c.started_at, s.span.c.ended_at, s.span.c.status,
                    s.stage_run.c.stage, s.llm_call)
             .join(s.llm_call, s.llm_call.c.span_id == s.span.c.id)
             .outerjoin(s.stage_run, s.stage_run.c.id == s.span.c.stage_run_id)
             .where(s.span.c.run_id == run_key)
             .order_by(s.span.c.started_at, s.span.c.id))
    with engine.connect() as conn:
        return [dict(row._mapping) for row in conn.execute(query)]


def find_call(engine: Engine, call_id: str) -> list[dict]:
    """Every traced call with this call_id (the id that result tables cite), with its run folder."""
    query = (select(s.llm_call, s.span.c.run_id, s.span.c.name, s.run.c.folder)
             .join(s.span, s.span.c.id == s.llm_call.c.span_id)
             .join(s.run, s.run.c.id == s.span.c.run_id)
             .where(s.llm_call.c.call_id == call_id))
    with engine.connect() as conn:
        return [dict(row._mapping) for row in conn.execute(query)]
