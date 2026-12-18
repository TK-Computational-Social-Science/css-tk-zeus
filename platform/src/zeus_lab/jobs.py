"""Jobs: submit, claim with a lease, renew, finish, cancel, recover (step 2.4; 04, section 3.7).

The pattern of elte-tk-rca: stable ids, bounded attempts, a dead state, leases for crash recovery. A claim
is a conditional UPDATE (status still queued), so two workers never take the same job, on SQLite and on
Postgres alike.

A job's spec is one of:
- {"kind": "pipeline", "config": {...zeus-run settings...}, "through": "analysis" | None,
   "base_dir": "<folder that relative paths in the config are relative to>"}
- {"kind": "module", "stage": "...", "source": "fixture:<name>" | "run:<key>", "models": {...}, "budget": n}
  (one stage rerun on a copy of a finished run; zeus_lab.modules)
- {"kind": "command", "argv": [...], "cwd": "..."}   (builders and tools; also what the tests run)
"""
from __future__ import annotations

import datetime as dt
import secrets

from sqlalchemy import and_, or_, select, update
from sqlalchemy.engine import Engine

from . import schema as s

QUEUES = ("pipeline", "background", "sandbox")
PRIORITY = {"pipeline": 30, "background": 20, "sandbox": 10}     # pipeline > background > sandbox
OPEN = ("queued", "running")
FINAL = ("done", "failed", "cancelled", "dead")


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def new_id() -> str:
    return now().strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)


def submit(engine: Engine, spec: dict, *, queue: str = "pipeline", created_by: str | None = None,
           max_attempts: int = 2, priority: int | None = None) -> dict:
    if queue not in QUEUES:
        raise ValueError(f"queue must be one of {', '.join(QUEUES)}")
    if spec.get("kind") not in {"pipeline", "module", "command"}:
        raise ValueError("spec kind must be pipeline, module or command")
    row = dict(id=new_id(), kind=spec["kind"], queue=queue,
               priority=PRIORITY[queue] if priority is None else priority, status="queued", spec_json=spec,
               attempts=0, max_attempts=max_attempts, cancel_requested=False, created_by=created_by,
               created_at=now())
    with engine.begin() as conn:
        conn.execute(s.job.insert().values(**row))
    return get(engine, row["id"])


def get(engine: Engine, job_id: str) -> dict | None:
    with engine.connect() as conn:
        row = conn.execute(select(s.job).where(s.job.c.id == job_id)).first()
    return dict(row._mapping) if row else None


def list_jobs(engine: Engine, status: str | None = None, limit: int = 200) -> list[dict]:
    query = select(s.job).order_by(s.job.c.created_at.desc()).limit(limit)
    if status:
        query = query.where(s.job.c.status == status)
    with engine.connect() as conn:
        return [dict(r._mapping) for r in conn.execute(query)]


def recover(engine: Engine) -> int:
    """Jobs whose lease ran out (their worker died): back to the queue, or dead after max_attempts.
    A job whose cancel was requested is cancelled instead."""
    t = now()
    expired = and_(s.job.c.status == "running", s.job.c.lease_until < t)
    with engine.begin() as conn:
        n = conn.execute(update(s.job).where(expired, s.job.c.cancel_requested.is_(True))
                         .values(status="cancelled", ended_at=t, lease_owner=None, lease_until=None,
                                 error="cancelled; its worker stopped answering")).rowcount
        n += conn.execute(update(s.job).where(expired, s.job.c.attempts >= s.job.c.max_attempts)
                          .values(status="dead", ended_at=t, lease_owner=None, lease_until=None,
                                  error="lease expired after the last attempt")).rowcount
        n += conn.execute(update(s.job).where(expired)
                          .values(status="queued", lease_owner=None, lease_until=None)).rowcount
    return n


def claim(engine: Engine, worker: str, queues=QUEUES, lease_seconds: int = 60) -> dict | None:
    """The next job of these queues (highest priority, then oldest), leased to this worker."""
    recover(engine)
    for _ in range(5):                                     # another worker may win the race: try the next
        with engine.begin() as conn:
            row = conn.execute(select(s.job.c.id).where(s.job.c.status == "queued", s.job.c.queue.in_(queues),
                                                        s.job.c.cancel_requested.is_(False))
                               .order_by(s.job.c.priority.desc(), s.job.c.created_at).limit(1)).first()
            if row is None:
                return None
            t = now()
            won = conn.execute(update(s.job).where(s.job.c.id == row.id, s.job.c.status == "queued")
                               .values(status="running", lease_owner=worker,
                                       lease_until=t + dt.timedelta(seconds=lease_seconds),
                                       attempts=s.job.c.attempts + 1, started_at=t, ended_at=None,
                                       exit_code=None, error=None)).rowcount
        if won:
            return get(engine, row.id)
    return None


def renew(engine: Engine, job_id: str, worker: str, lease_seconds: int = 60) -> bool:
    """Extend the lease; False if the job is no longer this worker's. The caller checks cancel_requested."""
    with engine.begin() as conn:
        return bool(conn.execute(update(s.job).where(s.job.c.id == job_id, s.job.c.lease_owner == worker,
                                                     s.job.c.status == "running")
                                 .values(lease_until=now() + dt.timedelta(seconds=lease_seconds))).rowcount)


def finish(engine: Engine, job_id: str, worker: str, status: str, *, exit_code: int | None = None,
           error: str | None = None, **fields) -> None:
    if status not in FINAL:
        raise ValueError(status)
    with engine.begin() as conn:
        conn.execute(update(s.job).where(s.job.c.id == job_id, s.job.c.lease_owner == worker)
                     .values(status=status, exit_code=exit_code, error=error, ended_at=now(), lease_owner=None,
                             lease_until=None, **fields))


def update_fields(engine: Engine, job_id: str, **fields) -> None:
    with engine.begin() as conn:
        conn.execute(update(s.job).where(s.job.c.id == job_id).values(**fields))


def cancel(engine: Engine, job_id: str) -> dict | None:
    """A queued job is cancelled at once; a running one is marked, and its worker stops it at the next renewal."""
    t = now()
    with engine.begin() as conn:
        conn.execute(update(s.job).where(s.job.c.id == job_id, s.job.c.status == "queued")
                     .values(status="cancelled", cancel_requested=True, ended_at=t))
        conn.execute(update(s.job).where(s.job.c.id == job_id, s.job.c.status == "running")
                     .values(cancel_requested=True))
    return get(engine, job_id)


def retry(engine: Engine, job_id: str) -> dict | None:
    """Put a finished job back in its queue (a pipeline job resumes: its run_id is fixed)."""
    with engine.begin() as conn:
        conn.execute(update(s.job).where(s.job.c.id == job_id, or_(*[s.job.c.status == f for f in FINAL]))
                     .values(status="queued", cancel_requested=False, attempts=0, ended_at=None,
                             exit_code=None, error=None))
    return get(engine, job_id)
