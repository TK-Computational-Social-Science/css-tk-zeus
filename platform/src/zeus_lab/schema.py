"""The trace store: the tables of docs/integration/04_TARGET_ARCHITECTURE.md, section 3.6.

One schema for Postgres (deployment: a database on Orc) and SQLite (development, tests, and the MVP
fallback of docs/integration/06_COMPUTE_AND_DEPLOYMENT.md, section 2). Only metadata lives here. Prompts,
answers and result tables stay in the run folder; `llm_call.request_path` and `response_path` point to
the line of the file that holds them ("calls.jsonl:12").

Beyond 3.6, three things were added because the importer and the run page need them:
- run: run_id (the folder's own name for the run), folder, layout, source, fingerprint, manifest_json,
  model_calls, imported_at;
- stage_run.position (the stage order of the pipeline), llm_call.cache_key;
- the table contract_check: one row per contract checked on a run, with its problems, so that a failed
  check that names a missing file (no artifact row to hang it on) still shows on the run page.

Times are stored in UTC.
"""
from __future__ import annotations

import datetime as dt

from sqlalchemy import (JSON, Boolean, Column, DateTime, Float, ForeignKey, Index, Integer, MetaData,
                        String, Table, Text, UniqueConstraint)
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator):
    """A time stored in UTC and read back as an aware UTC time, on Postgres and on SQLite (which keeps
    no time zone)."""
    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and value.tzinfo is not None:
            value = value.astimezone(dt.timezone.utc)
            if dialect.name == "sqlite":
                value = value.replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=dt.timezone.utc)
        return value.astimezone(dt.timezone.utc) if value is not None else None


metadata = MetaData()

release = Table(
    "release", metadata,
    Column("id", String(64), primary_key=True),
    Column("name", Text, nullable=False),
    Column("created_at", UTCDateTime()),
    Column("manifest_json", JSON, nullable=False),      # module or branch name -> commit
)

run = Table(
    "run", metadata,
    Column("id", String(64), primary_key=True),
    Column("run_id", Text),                              # the name the run gave itself (manifest run_id)
    Column("study_id", Text),
    Column("release_id", String(64), ForeignKey("release.id")),
    Column("folder", Text, nullable=False, unique=True),
    Column("layout", String(32)),                        # zeus_run | run_zeus | idea_review | folder
    Column("source", String(16), nullable=False),        # import | platform
    Column("fingerprint", Text),
    Column("config_json", JSON),
    Column("manifest_json", JSON),
    Column("mode", String(16)),                          # live | mock | replay | fixture | mixed
    Column("status", String(16)),                        # complete | partial | failed | running | unknown
    Column("created_by", Text),
    Column("started_at", UTCDateTime()),
    Column("ended_at", UTCDateTime()),
    Column("error", Text),
    Column("model_calls", Integer),
    Column("imported_at", UTCDateTime()),
)

stage_run = Table(
    "stage_run", metadata,
    Column("id", String(128), primary_key=True),
    Column("run_id", String(64), ForeignKey("run.id"), nullable=False, index=True),
    Column("stage", Text, nullable=False),
    Column("position", Integer),
    Column("module", Text),
    Column("module_sha", Text),
    Column("mode", String(16)),
    Column("status", String(16)),
    Column("started_at", UTCDateTime()),
    Column("ended_at", UTCDateTime()),
    Column("error", Text),
    Column("attempt", Integer, nullable=False, default=1),
)

span = Table(
    "span", metadata,
    Column("id", String(160), primary_key=True),
    Column("parent_id", String(160), ForeignKey("span.id")),
    Column("run_id", String(64), ForeignKey("run.id"), nullable=False),
    Column("stage_run_id", String(128), ForeignKey("stage_run.id")),
    Column("kind", String(16), nullable=False),          # module | step | llm | http | subprocess
    Column("name", Text),
    Column("started_at", UTCDateTime()),
    Column("ended_at", UTCDateTime()),
    Column("status", String(16)),
    Column("attrs_json", JSON),
    Index("ix_span_run", "run_id", "started_at"),
)

llm_call = Table(
    "llm_call", metadata,
    Column("span_id", String(160), ForeignKey("span.id"), primary_key=True),
    Column("upstream", Text),                            # provider (models.yaml) or gateway upstream
    Column("model", Text),                               # the name in models.yaml
    Column("model_id", Text),                            # the upstream's model id
    Column("token_id", Text),                            # gateway token (none for imported calls)
    Column("ttfb_ms", Float),
    Column("latency_ms", Float),
    Column("prompt_tokens", Integer),
    Column("completion_tokens", Integer),
    Column("reasoning_tokens", Integer),
    Column("retries", Integer),
    Column("cache_hit", Boolean),
    Column("request_path", Text),
    Column("response_path", Text),
    Column("call_id", String(64), index=True),
    Column("cache_key", String(128)),
)

artifact = Table(
    "artifact", metadata,
    Column("id", String(160), primary_key=True),
    Column("run_id", String(64), ForeignKey("run.id"), nullable=False),
    Column("stage", Text),
    Column("path", Text, nullable=False),
    Column("sha256", String(64)),
    Column("bytes", Integer),
    Column("rows", Integer),
    Column("contract", Text),
    Column("contract_ok", Boolean),
    Column("produced_by_span", String(160), ForeignKey("span.id")),
    Column("created_at", UTCDateTime()),
    UniqueConstraint("run_id", "path", name="uq_artifact_run_path"),
)

contract_check = Table(
    "contract_check", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("run_id", String(64), ForeignKey("run.id"), nullable=False, index=True),
    Column("contract", Text, nullable=False),
    Column("version", Text),
    Column("ok", Boolean, nullable=False),
    Column("problems_json", JSON, nullable=False),
    Column("checked_at", UTCDateTime()),
)

# The job table (step 2.4; 04, section 3.7): one row per thing to run, taken by workers from three queues.
# A worker holds a lease that it renews while the job runs; a lease that runs out (a crashed worker) puts
# the job back in its queue until max_attempts, then into "dead".
job = Table(
    "job", metadata,
    Column("id", String(32), primary_key=True),
    Column("kind", String(16), nullable=False),          # pipeline | module | command
    Column("queue", String(16), nullable=False),         # pipeline | background | sandbox
    Column("priority", Integer, nullable=False, default=0),
    Column("status", String(16), nullable=False),        # queued | running | done | failed | cancelled | dead
    Column("spec_json", JSON, nullable=False),           # what to run: the run config, or a command
    Column("run_folder", Text),
    Column("run_key", String(64)),                       # the run in the trace store, once imported
    Column("attempts", Integer, nullable=False, default=0),
    Column("max_attempts", Integer, nullable=False, default=2),
    Column("lease_owner", Text),
    Column("lease_until", UTCDateTime()),
    Column("cancel_requested", Boolean, nullable=False, default=False),
    Column("created_by", Text),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("started_at", UTCDateTime()),
    Column("ended_at", UTCDateTime()),
    Column("exit_code", Integer),
    Column("error", Text),
    Column("log_path", Text),
    Index("ix_job_queue", "status", "queue", "priority", "created_at"),
)

# Gateway tokens (step 2.1; 04, section 3.2): one per person, run, sandbox or service. Only the SHA-256 of
# the token is stored; the token itself is shown once, when it is made.
gateway_token = Table(
    "gateway_token", metadata,
    Column("id", String(32), primary_key=True),
    Column("name", Text, nullable=False, unique=True),
    Column("kind", String(16), nullable=False),          # person | run | sandbox | service
    Column("token_sha256", String(64), nullable=False, unique=True),
    Column("queue", String(16), nullable=False),         # pipeline | background | sandbox: the priority
    Column("daily_call_cap", Integer),                   # none: no cap
    Column("active", Boolean, nullable=False, default=True),
    Column("created_at", UTCDateTime(), nullable=False),
    Column("last_used_at", UTCDateTime()),
)

# Endpoints and models added on the Models page (zeus_lab.endpoints), next to models.yaml. The key is
# encrypted with the deployment's ZEUS_LAB_SECRET_KEY; the pages never show it again.
endpoint = Table(
    "endpoint", metadata,
    Column("name", String(64), primary_key=True),        # the provider name: "<name>:<model id>" in configs
    Column("base_url", Text, nullable=False),            # OpenAI-compatible, ending in /v1
    Column("auth_header", String(64), nullable=False),   # Authorization | x-bf-vk | x-api-key | none
    Column("auth_prefix", String(16), nullable=False),   # "Bearer " for Authorization, else ""
    Column("key_encrypted", Text),                       # Fernet token; none: no key
    Column("key_hint", String(16)),                      # the key's last 4 characters, to tell keys apart
    Column("note", Text),
    Column("created_by", Text),
    Column("created_at", UTCDateTime(), nullable=False),
)

custom_model = Table(
    "custom_model", metadata,
    Column("name", String(64), primary_key=True),        # a short name like models.yaml's (tk-mistral)
    Column("provider", String(64), nullable=False),      # an endpoint or a models.yaml provider
    Column("model", Text, nullable=False),               # the provider's own model id
    Column("settings_json", JSON),                       # temperature, max_tokens, max_concurrency, extra_body
    Column("created_by", Text),
    Column("created_at", UTCDateTime(), nullable=False),
)

# Agent tracing (docs: the agent tracing proposal, 19 December 2026). A run that writes spans.jsonl
# (zeus.trace) also has agent, tool and step spans, kept in the span table (kind agent | tool | step |
# invocation; the agent's id, the round and the tracer's own span id in attrs_json). Three more tables
# hold what the dataflow graph needs:
# - agent: one row per role with one configuration (model, prompt template hash, persona template);
# - entity: a thing a span produced and other spans read (idea:7, review:7:r2), with the span that made it;
# - span_input: which entities a span read, in which role (subject, context, feedback, vote, opponent)
#   and at which position of its prompt (the A or B side of a pairwise comparison).
# An edge of the dataflow graph is entity.produced_by_span -> span_input.span_id.
agent = Table(
    "agent", metadata,
    Column("id", String(96), primary_key=True),
    Column("run_id", String(64), ForeignKey("run.id"), nullable=False, index=True),
    Column("role", Text, nullable=False),               # ideator | reviewer | judge | iterator | respondent ...
    Column("name", Text, nullable=False),
    Column("model", Text),
    Column("prompt_sha", String(32)),
    Column("persona_template", Text),
    Column("config_json", JSON),
)

entity = Table(
    "entity", metadata,
    Column("id", String(255), primary_key=True),
    Column("run_id", String(64), ForeignKey("run.id"), nullable=False, index=True),
    Column("kind", String(32), nullable=False),          # the key's prefix: idea | review | treatment | persona ...
    Column("key", Text, nullable=False),                 # idea:7
    Column("produced_by_span", String(160), ForeignKey("span.id")),   # none: made outside the trace
    Column("locator", Text),                             # where it lives: "ideas.parquet#idea_id=7"
    UniqueConstraint("run_id", "key", name="uq_entity_run_key"),
)

span_input = Table(
    "span_input", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("span_id", String(160), ForeignKey("span.id"), nullable=False, index=True),
    Column("entity_id", String(255), ForeignKey("entity.id"), nullable=False, index=True),
    Column("role", String(16)),                          # subject | context | feedback | vote | opponent
    Column("position", Integer),
)

# Children before parents: the order in which a run's rows are deleted before a re-import.
RUN_CHILDREN = (contract_check, artifact, span_input, entity, agent, llm_call, span, stage_run)
