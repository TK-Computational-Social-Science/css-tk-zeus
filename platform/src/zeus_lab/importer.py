"""Import run folders into the trace store, so that runs made before the platform are visible on day one
(step 2.3 of docs/integration/08_ROADMAP.md).

What is read, and from where:

| File | Gives |
|---|---|
| manifest.json (zeus-run) | run_id, study, fingerprint, stage statuses, source revisions (a release) |
| run_settings.json (zeus-run) | the config and the mode |
| study.yaml (run_zeus folders) | the study |
| calls.jsonl (zeus.llm, every runner) | one llm span and llm_call per line; time = end, latency_s = duration |
| spans.jsonl (zeus.trace, Python runs since T1) | invocation, agent, tool and step spans; agents; the entities spans read and produced; an llm span hangs under its agent |
| literature_llm_requests.jsonl + literature_llm_answers.jsonl (R workflow v1) | one llm span per request |
| reviews_raw.jsonl, at any depth (Attila's evidence-based reviewer) | calls not already in calls.jsonl |
| every other file | an artifact row: path, sha256, bytes, rows, the stage it belongs to |
| contracts/fixtures.yaml + contracts/examples | contract checks for the folder's layout |

Importing the same folder again replaces its rows: the run's key is a hash of the folder's path.
Nothing in the run folder is changed.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import importlib.util
import json
import os
import re
from collections import Counter
from pathlib import Path
from typing import Iterable, Iterator

import yaml
from sqlalchemy import delete, insert, select
from sqlalchemy.engine import Connection, Engine

from . import schema as s

REPO = Path(__file__).resolve().parents[3]          # platform/src/zeus_lab/importer.py -> the repository
CONTRACTS_DIR = Path(os.environ.get("ZEUS_LAB_CONTRACTS") or REPO / "contracts")

# The stages of zeus-run in order (zeus.unified.STAGES), for folders that have no manifest.
STAGE_ORDER = ("setup", "concept", "ideas", "review", "treatments", "reports", "sample", "room", "responses",
               "analysis")
# Stage statuses of zeus-run that end a stage without a fault (zeus.unified.main's exit code 0).
FINISHED = {"complete", "no_design", "no_eligible_ideas"}
# The stage of zeus-run that a call's own stage name belongs to (zeus.llm's stage= values).
CALL_STAGES = {
    "ideas": "ideas", "idea_novelty": "ideas", "idea_iteration": "ideas",
    "idea_review": "review", "evidence_review": "review", "pairwise_idea_review": "review",
    "bt_pairwise": "review", "ideas_review": "review",
    "treatments": "treatments", "placebo": "treatments", "treatment_review": "treatments",
    "treatment_ethics": "treatments",
    "report_writing": "reports",
    "respondent": "responses",
}
# The stage an output file belongs to, by its first path part without the suffix.
FILE_STAGES = {
    "study": "setup", "run_settings": "setup", "manifest": "setup",
    "literature_review": "concept", "literature_review_dependent_variable": "concept",
    "ideas": "ideas",
    "idea_scores": "review", "idea_reviews": "review", "pairwise_judgments": "review",
    "selection_feedback": "review", "idea_grades": "review", "idea_ranking": "review",
    "citation_predictions": "review",
    "treatments": "treatments", "treatment_reviews": "treatments", "treatment_ranking": "treatments",
    "reports": "reports", "report": "reports", "evidence": "reports",
    "personas": "sample", "design": "sample",
    "room_check": "room", "responses": "responses",
    "arm_summary": "analysis", "analysis": "analysis", "plots": "analysis",
}
MAX_ROW_COUNT_BYTES = 50_000_000


def run_key(folder: Path) -> str:
    return hashlib.sha256(str(folder.resolve()).encode("utf-8")).hexdigest()[:16]


def detect_layout(folder: Path) -> str:
    """zeus_run (the unified runner), run_zeus (tools/run_zeus.py), idea_review (Attila's reviewer) or
    folder. The names match the fixtures in contracts/fixtures.yaml."""
    if (folder / "manifest.json").is_file() and (folder / "run_settings.json").is_file():
        return "zeus_run"
    if (folder / "study.yaml").is_file() and ((folder / "calls.jsonl").is_file() or (folder / "ideas.csv").is_file()):
        return "run_zeus"
    if (folder / "reviews_raw.jsonl").is_file():
        return "idea_review"
    return "folder"


def looks_like_run(folder: Path) -> bool:
    return detect_layout(folder) != "folder" or (folder / "calls.jsonl").is_file()


def find_runs(root: Path) -> list[Path]:
    """The run folders at or below root; a run's own subfolders are not searched."""
    root = Path(root)
    if looks_like_run(root):
        return [root]
    found: list[Path] = []
    for child in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        found.extend(find_runs(child))
    return found


# --------------------------------------------------------------------------------------------- reading

def _time(value) -> dt.datetime | None:
    if not value:
        return None
    try:
        if isinstance(value, (int, float)):
            return dt.datetime.fromtimestamp(float(value), dt.timezone.utc)
        t = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def _utc(t: dt.datetime | None) -> dt.datetime | None:
    return t.astimezone(dt.timezone.utc) if t else None


def _jsonl(path: Path) -> Iterator[tuple[int, dict]]:
    """(line number, record) for each readable line; a broken line (an interrupted write) is skipped."""
    with path.open(encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if line.strip():
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(rec, dict):
                    yield n, rec


def _read_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _rows(path: Path) -> int | None:
    if path.stat().st_size > MAX_ROW_COUNT_BYTES:
        return None
    try:
        if path.suffix == ".parquet":
            import pyarrow.parquet as pq
            return pq.read_metadata(path).num_rows
        if path.suffix == ".csv":
            with path.open(encoding="utf-8", newline="") as f:
                return max(sum(1 for _ in csv.reader(f)) - 1, 0)
        if path.suffix == ".jsonl":
            with path.open(encoding="utf-8") as f:
                return sum(1 for line in f if line.strip())
    except Exception:  # noqa: BLE001  a file that cannot be read still gets its row, without a count
        return None
    return None


def call_stage(name: str | None) -> str | None:
    if not name:
        return None
    return CALL_STAGES.get(name) or CALL_STAGES.get(name.split(":", 1)[0])


def file_stage(rel: str) -> str | None:
    first = rel.split("/", 1)[0]
    return FILE_STAGES.get(first.split(".", 1)[0])


def _num(value, scale: float = 1.0) -> float | None:
    try:
        return None if value is None else float(value) * scale
    except (TypeError, ValueError):
        return None


def _int(value) -> int | None:
    try:
        return None if value is None else int(value)
    except (TypeError, ValueError):
        return None


# ----------------------------------------------------------------------------------------- the calls

def _calls_jsonl(folder: Path) -> Iterator[dict]:
    path = folder / "calls.jsonl"
    if not path.is_file():
        return
    for n, rec in _jsonl(path):
        end = _time(rec.get("time"))
        latency = _num(rec.get("latency_s"))
        start = end - dt.timedelta(seconds=latency) if end and latency is not None else end
        yield dict(source="calls", line=n, name=rec.get("stage"), started_at=start, ended_at=end,
                   status=rec.get("status") or ("error" if rec.get("error") else "ok"),
                   error=rec.get("error"), upstream=rec.get("provider"), model=rec.get("model"),
                   model_id=rec.get("model_id"), latency_ms=_num(latency, 1000.0),
                   prompt_tokens=_int(rec.get("prompt_tokens")),
                   completion_tokens=_int(rec.get("completion_tokens")),
                   reasoning_tokens=_int(rec.get("reasoning_tokens")),
                   call_id=rec.get("call_id"), cache_key=rec.get("cache_key"),
                   trace_span_id=rec.get("span_id"),
                   request_path=f"calls.jsonl:{n}", response_path=f"calls.jsonl:{n}",
                   attrs={"replicate": rec.get("replicate"), "temperature": rec.get("temperature"),
                          "max_tokens": rec.get("max_tokens")})


def _literature_calls(folder: Path) -> Iterator[dict]:
    """The R workflow's own log (v1 convention, ZEUS_LLM_LOG): requests and answers in two files, paired by
    request_id. Field names vary between versions, so several spellings are accepted."""
    requests = folder / "literature_llm_requests.jsonl"
    if not requests.is_file():
        return
    answers_path = folder / "literature_llm_answers.jsonl"
    answers = {}
    if answers_path.is_file():
        answers = {str(rec.get("request_id")): (n, rec) for n, rec in _jsonl(answers_path)}
    for n, req in _jsonl(requests):
        rid = str(req.get("request_id", n))
        an, ans = answers.get(rid, (None, {}))
        merged = {**req, **ans}
        start = _time(req.get("started_at") or req.get("time") or req.get("timestamp"))
        end = _time(ans.get("ended_at") or ans.get("time") or ans.get("timestamp"))
        latency = _num(merged.get("latency_s") if merged.get("latency_s") is not None else merged.get("latency"))
        if end is None and start and latency is not None:
            end = start + dt.timedelta(seconds=latency)
        if latency is None and start and end:
            latency = (end - start).total_seconds()
        usage = merged.get("usage") if isinstance(merged.get("usage"), dict) else {}
        status = merged.get("status") or ("error" if merged.get("error") else ("ok" if ans else "no answer"))
        yield dict(source="literature", line=n, name=req.get("stage") or req.get("step") or "literature",
                   started_at=start, ended_at=end, status=str(status), error=merged.get("error"),
                   upstream=merged.get("provider") or merged.get("endpoint"), model=merged.get("model"),
                   model_id=merged.get("model_id") or merged.get("model"), latency_ms=_num(latency, 1000.0),
                   prompt_tokens=_int(merged.get("prompt_tokens") or usage.get("prompt_tokens")),
                   completion_tokens=_int(merged.get("completion_tokens") or usage.get("completion_tokens")),
                   reasoning_tokens=_int(merged.get("reasoning_tokens") or usage.get("reasoning_tokens")),
                   call_id=req.get("call_id") or rid, cache_key=None,
                   request_path=f"literature_llm_requests.jsonl:{n}",
                   response_path=f"literature_llm_answers.jsonl:{an}" if an else None,
                   attrs={"request_id": rid})


def _review_calls(folder: Path, known: set[str]) -> Iterator[dict]:
    """Calls of the evidence-based reviewer that calls.jsonl does not hold (a standalone review run)."""
    for path in sorted(folder.rglob("reviews_raw.jsonl")):
        rel = path.relative_to(folder).as_posix()
        for n, rec in _jsonl(path):
            if rec.get("call_id") and rec["call_id"] in known:
                continue
            end = _time(rec.get("timestamp_utc"))
            latency = _num(rec.get("latency_sec"))
            start = end - dt.timedelta(seconds=latency) if end and latency is not None else end
            ok = rec.get("schema_valid") and not rec.get("error")
            yield dict(source="reviews", line=n, name="ideas_review", started_at=start, ended_at=end,
                       status="ok" if ok else "error", error=rec.get("error"), upstream=rec.get("provider"),
                       model=rec.get("model_key"), model_id=rec.get("model_name"),
                       latency_ms=_num(latency, 1000.0), prompt_tokens=None, completion_tokens=None,
                       reasoning_tokens=None, call_id=rec.get("call_id"), cache_key=None,
                       request_path=f"{rel}:{n}", response_path=f"{rel}:{n}",
                       attrs={"idea_id": rec.get("idea_id"), "repeat_idx": rec.get("repeat_idx")})


def collect_calls(folder: Path) -> list[dict]:
    calls = list(_calls_jsonl(folder)) + list(_literature_calls(folder))
    known = {c["call_id"] for c in calls if c.get("call_id")}
    calls += list(_review_calls(folder, known))
    for c in calls:
        c["started_at"], c["ended_at"] = _utc(c["started_at"]), _utc(c["ended_at"])
    return calls


# -------------------------------------------------------------------------------------- the contracts

def _load_checker(contracts_dir: Path):
    path = contracts_dir / "check_contract.py"
    spec = importlib.util.spec_from_file_location("zeus_lab_check_contract", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def contracts_for(layout: str, contracts_dir: Path = CONTRACTS_DIR) -> list[Path]:
    """The contracts that contracts/fixtures.yaml checks on fixtures of this layout."""
    mapping = contracts_dir / "fixtures.yaml"
    if not mapping.is_file():
        return []
    checked = (yaml.safe_load(mapping.read_text(encoding="utf-8")) or {}).get("checked") or {}
    names = [name for name, layouts in checked.items() if layout in (layouts or [])]
    return [p for name in names if (p := contracts_dir / "examples" / f"{name}.contract.yaml").is_file()]


def check_contracts(folder: Path, layout: str, contracts_dir: Path = CONTRACTS_DIR) -> list[dict]:
    """One result per contract: name, version, problems, and the files the contract declares."""
    paths = contracts_for(layout, contracts_dir)
    if not paths:
        return []
    checker = _load_checker(contracts_dir)
    results = []
    for path in paths:
        contract, problems, _skipped = checker.check(path, folder)
        files = set()
        for spec in contract.get("inputs", []) + contract.get("outputs", []):
            name = spec.get("file")
            if not name:
                continue
            if "<" in name:
                files.update(p.relative_to(folder).as_posix()
                             for p in folder.glob(re.sub(r"<[^>]+>", "*", name)))
            else:
                files.add(name)
        results.append(dict(contract=contract.get("contract", path.name.split(".")[0]),
                            version=str(contract.get("version", "")), problems=problems, files=files))
    return results


def _file_ok(rel: str, problems: Iterable[str]) -> bool:
    return not any(p.startswith(f"{rel}:") or p.startswith(f"{rel}.") for p in problems)


# ----------------------------------------------------------------------------------------- the import

def _stages(manifest: dict | None, calls: list[dict], files: list[str]) -> list[tuple[str, str]]:
    """(stage, status) in pipeline order: the manifest's stages; for a folder without a manifest, the stages
    its calls and files belong to, with the status "found" (outputs exist; whether the stage finished is
    not recorded)."""
    if manifest and isinstance(manifest.get("stages"), dict):
        return [(name, str(status)) for name, status in manifest["stages"].items()]
    present = {call_stage(c["name"]) for c in calls} | {file_stage(rel) for rel in files}
    return [(name, "found") for name in STAGE_ORDER if name in present]


def _run_status(stages: list[tuple[str, str]], calls: list[dict]) -> str:
    statuses = {status for _, status in stages}
    if not stages:
        return "unknown"
    if statuses & {"failed", "error"}:
        return "failed"
    if "budget_exhausted" in statuses:
        return "budget_exhausted"
    if statuses <= FINISHED:
        return "complete"
    if statuses == {"found"}:
        return "unknown"
    return "partial"


def _mode(settings: dict | None, calls: list[dict]) -> str | None:
    if settings and settings.get("mode"):
        return str(settings["mode"])
    upstreams = {c["upstream"] for c in calls if c.get("upstream")}
    if not upstreams:
        return None
    if upstreams == {"mock"}:
        return "mock"
    return "mixed" if "mock" in upstreams else "live"


def _release(conn: Connection, manifest: dict | None, when: dt.datetime | None) -> str | None:
    revisions = (manifest or {}).get("source_revisions")
    if not isinstance(revisions, dict) or not revisions:
        return None
    body = json.dumps(revisions, sort_keys=True)
    rid = hashlib.sha256(body.encode("utf-8")).hexdigest()[:16]
    if conn.execute(select(s.release.c.id).where(s.release.c.id == rid)).first() is None:
        conn.execute(insert(s.release).values(id=rid, name=f"observed-{rid[:8]}", created_at=when,
                                              manifest_json=revisions))
    return rid


# ----------------------------------------------------------------------------------------- the trace

TRACE_KINDS = {"invocation", "step", "agent", "tool"}       # stage and llm spans come from the manifest and calls


def read_trace(folder: Path) -> tuple[list[dict], list[dict]]:
    """The spans and the links of spans.jsonl (zeus.trace), each a dict as written; none when the run has
    no trace."""
    path = folder / "spans.jsonl"
    if not path.is_file():
        return [], []
    spans, links = [], []
    for _, rec in _jsonl(path):
        if rec.get("kind") == "link":
            links.append(rec)
        elif isinstance(rec.get("span_id"), str):
            spans.append(rec)
    return spans, links


def _entity_ref(item) -> dict | None:
    """A reads or produces item: "idea:7", or {"entity": "idea:7", "role": ..., "position": ..., "locator": ...}."""
    if isinstance(item, str) and item:
        return {"entity": item}
    if isinstance(item, dict) and isinstance(item.get("entity"), str) and item["entity"]:
        return item
    return None


def _hashed(key: str, *parts) -> str:
    return f"{key}:" + hashlib.sha256("\x1f".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:24]


def agent_of(key: str, attrs: dict) -> dict:
    """The agent row of an agent span: its role and configuration, the same id for the same configuration."""
    role = attrs.get("zeus.agent.role") or attrs.get("gen_ai.agent.name") or "agent"
    name = attrs.get("gen_ai.agent.name") or role
    model = attrs.get("gen_ai.request.model")
    sha = attrs.get("zeus.agent.prompt_sha")
    persona = attrs.get("zeus.agent.persona_template")
    return dict(id=_hashed(key, "agent", role, name, model, sha, persona), run_id=key, role=role, name=name,
                model=model, prompt_sha=sha, persona_template=persona, config_json=None)


def _trace_rows(key: str, trace: list[dict], stage_spans: dict[str, str], stage_ids: dict[str, str],
                links: list[dict] = ()):
    """Span, agent, entity and span_input rows from a trace, and the map tracer span id -> span row id.
    Stage spans map onto the run's stage spans (one per stage, also across resumes); invocation, agent,
    tool and step spans become rows; llm spans are left to the calls (cached calls are counted on their
    parent as cached_calls)."""
    by_id = {t["span_id"]: t for t in trace}
    row_of: dict[str, str] = {}
    for t in trace:
        if t.get("kind") == "stage" and t.get("name") in stage_spans:
            row_of[t["span_id"]] = stage_spans[t["name"]]
        elif t.get("kind") in TRACE_KINDS:
            row_of[t["span_id"]] = f"{key}:t:{t['span_id']}"

    def depth(t, seen=0):
        p = by_id.get(t.get("parent_span_id"))
        return 0 if p is None or seen > 64 else 1 + depth(p, seen + 1)

    def stage_of(t, seen=0):
        while t is not None and seen < 64:
            if t.get("kind") == "stage":
                return t.get("name")
            t, seen = by_id.get(t.get("parent_span_id")), seen + 1
        return None

    cached = Counter(t.get("parent_span_id") for t in trace
                     if t.get("kind") == "llm" and (t.get("attributes") or {}).get("zeus.cache_hit"))
    spans, agents, made, reads = [], {}, {}, []
    for t in sorted((t for t in trace if t.get("kind") in TRACE_KINDS), key=depth):
        attrs = dict(t.get("attributes") or {})
        row = dict(id=row_of[t["span_id"]], parent_id=row_of.get(t.get("parent_span_id")), run_id=key,
                   stage_run_id=stage_ids.get(stage_of(t)), kind=t["kind"], name=t.get("name"),
                   started_at=_time(t.get("start")), ended_at=_time(t.get("end")), status=t.get("status"),
                   attrs_json=None)
        extra = {"otel_span_id": t["span_id"], "otel_trace_id": t.get("trace_id")}
        if t["kind"] == "agent":
            a = agent_of(key, attrs)
            agents[a["id"]] = a
            extra["agent"] = a["id"]
        if cached.get(t["span_id"]):
            extra["cached_calls"] = cached[t["span_id"]]
        if t.get("error"):
            extra["error"] = str(t["error"])[:500]
        row["attrs_json"] = {**{k: v for k, v in attrs.items() if v is not None}, **extra}
        spans.append(row)
    # Links (trace.link): entities produced by the agent behind a call, known only after its answer was parsed.
    # The producer is the parent of the call's llm span, preferring the call that was actually made.
    producer_of_call: dict[str, str] = {}
    for t in sorted((t for t in trace if t.get("kind") == "llm"),
                    key=lambda t: bool((t.get("attributes") or {}).get("zeus.cache_hit"))):
        cid = (t.get("attributes") or {}).get("zeus.call_id")
        row = row_of.get(t.get("parent_span_id"))
        if cid and row and cid not in producer_of_call:
            producer_of_call[cid] = row
    for link in links:
        row = producer_of_call.get(str(link.get("call_id")))
        for item in (link.get("produces") or []) if row else []:
            ref = _entity_ref(item)
            if ref and ref["entity"] not in made:
                made[ref["entity"]] = (row, ref.get("locator"))
    for t in trace:
        row = row_of.get(t["span_id"])
        if row is None:
            continue
        for item in t.get("produces") or []:
            ref = _entity_ref(item)
            if ref:
                made[ref["entity"]] = (row, ref.get("locator"))
        for item in t.get("reads") or []:
            ref = _entity_ref(item)
            if ref:
                reads.append((row, ref))
    entities = {}
    for ekey in [*made, *(ref["entity"] for _, ref in reads)]:
        if ekey not in entities:
            producer, locator = made.get(ekey, (None, None))
            entities[ekey] = dict(id=_hashed(key, "entity", ekey), run_id=key, kind=ekey.split(":", 1)[0][:32],
                                  key=ekey, produced_by_span=producer, locator=locator)
    inputs = [dict(span_id=row, entity_id=entities[ref["entity"]]["id"], role=ref.get("role"),
                   position=_int(ref.get("position"))) for row, ref in reads]
    return row_of, by_id, spans, list(agents.values()), list(entities.values()), inputs


def _delete_run(conn: Connection, key: str) -> None:
    spans = select(s.span.c.id).where(s.span.c.run_id == key)
    conn.execute(delete(s.span_input).where(s.span_input.c.span_id.in_(spans)))
    conn.execute(delete(s.entity).where(s.entity.c.run_id == key))
    conn.execute(delete(s.agent).where(s.agent.c.run_id == key))
    conn.execute(delete(s.contract_check).where(s.contract_check.c.run_id == key))
    conn.execute(delete(s.artifact).where(s.artifact.c.run_id == key))
    conn.execute(delete(s.llm_call).where(s.llm_call.c.span_id.in_(spans)))
    conn.execute(s.span.update().where(s.span.c.run_id == key).values(parent_id=None))
    conn.execute(delete(s.span).where(s.span.c.run_id == key))
    conn.execute(delete(s.stage_run).where(s.stage_run.c.run_id == key))
    conn.execute(delete(s.run).where(s.run.c.id == key))


def import_run(engine: Engine, folder, *, contracts: bool = True, contracts_dir: Path = CONTRACTS_DIR) -> dict:
    """Import one run folder (again). Returns a summary: key, run_id, layout, status, calls, artifacts,
    contract results."""
    folder = Path(folder).resolve()
    if not folder.is_dir():
        raise FileNotFoundError(folder)
    key = run_key(folder)
    layout = detect_layout(folder)
    manifest = _read_json(folder / "manifest.json") if layout == "zeus_run" else None
    settings = _read_json(folder / "run_settings.json") if layout == "zeus_run" else None
    study = None
    if manifest:
        study = manifest.get("study_id")
    elif (folder / "study.yaml").is_file():
        try:
            data = yaml.safe_load((folder / "study.yaml").read_text(encoding="utf-8")) or {}
            study = data.get("id") or data.get("study_id") or data.get("name")
        except yaml.YAMLError:
            pass
    calls = collect_calls(folder)
    trace, links = read_trace(folder)
    files = [p.relative_to(folder).as_posix() for p in sorted(folder.rglob("*")) if p.is_file()]
    files = [rel for rel in files if not any(part.startswith(".") for part in rel.split("/"))]
    stages = _stages(manifest, calls, files)
    times = [t for c in calls for t in (c["started_at"], c["ended_at"]) if t]
    started = min(times) if times else None
    ended = max(times) if times else None
    if started is None:
        mtime = dt.datetime.fromtimestamp(folder.stat().st_mtime, dt.timezone.utc)
        started = ended = mtime
    status = _run_status(stages, calls)
    checks = check_contracts(folder, layout, contracts_dir) if contracts else []
    now = dt.datetime.now(dt.timezone.utc)

    with engine.begin() as conn:
        _delete_run(conn, key)
        release_id = _release(conn, manifest, started)
        conn.execute(insert(s.run).values(
            id=key, run_id=(manifest or {}).get("run_id") or folder.name, study_id=study,
            release_id=release_id, folder=str(folder), layout=layout, source="import",
            fingerprint=(manifest or {}).get("fingerprint"), config_json=settings, manifest_json=manifest,
            mode=_mode(settings, calls), status=status, started_at=started, ended_at=ended,
            error=(manifest or {}).get("last_error"),
            model_calls=len(calls), imported_at=now))

        stage_ids: dict[str, str] = {}
        stage_spans: dict[str, str] = {}
        by_stage: dict[str, list[dict]] = {}
        for c in calls:
            by_stage.setdefault(call_stage(c["name"]) or "", []).append(c)
        for position, (stage, stage_status) in enumerate(stages):
            sid = f"{key}:{stage}:1"
            own = by_stage.get(stage, [])
            own_times = [t for c in own for t in (c["started_at"], c["ended_at"]) if t]
            first, last = (min(own_times), max(own_times)) if own_times else (None, None)
            conn.execute(insert(s.stage_run).values(
                id=sid, run_id=key, stage=stage, position=position, module=None, module_sha=None,
                mode=_mode(settings, own) if own else _mode(settings, []), status=stage_status,
                started_at=first, ended_at=last, attempt=1))
            span_id = f"{key}:stage:{stage}"
            conn.execute(insert(s.span).values(
                id=span_id, parent_id=None, run_id=key, stage_run_id=sid, kind="module", name=stage,
                started_at=first, ended_at=last, status=stage_status, attrs_json={"calls": len(own)}))
            stage_ids[stage], stage_spans[stage] = sid, span_id

        row_of, traced, trace_spans, agent_rows, entity_rows, input_rows = _trace_rows(
            key, trace, stage_spans, stage_ids, links)
        if trace_spans:
            conn.execute(insert(s.span), trace_spans)
        if agent_rows:
            conn.execute(insert(s.agent), agent_rows)

        span_rows, call_rows = [], []
        for c in calls:
            stage = call_stage(c["name"])
            span_id = f"{key}:{c['source']}:{c['line']}"
            own = traced.get(c.get("trace_span_id") or "")
            parent = row_of.get(own.get("parent_span_id")) if own else None
            attrs = {k: v for k, v in (c.get("attrs") or {}).items() if v is not None}
            if c.get("error"):
                attrs["error"] = str(c["error"])[:500]
            if own:
                attrs["otel_span_id"] = own["span_id"]
            span_rows.append(dict(id=span_id, parent_id=parent or stage_spans.get(stage), run_id=key,
                                  stage_run_id=stage_ids.get(stage), kind="llm", name=c["name"],
                                  started_at=c["started_at"], ended_at=c["ended_at"], status=c["status"],
                                  attrs_json=attrs or None))
            call_rows.append(dict(span_id=span_id, upstream=c["upstream"], model=c["model"],
                                  model_id=c["model_id"], token_id=None, ttfb_ms=None,
                                  latency_ms=c["latency_ms"], prompt_tokens=c["prompt_tokens"],
                                  completion_tokens=c["completion_tokens"],
                                  reasoning_tokens=c["reasoning_tokens"], retries=None, cache_hit=False,
                                  request_path=c["request_path"], response_path=c["response_path"],
                                  call_id=c["call_id"], cache_key=c["cache_key"]))
        if span_rows:
            conn.execute(insert(s.span), span_rows)
            conn.execute(insert(s.llm_call), call_rows)
        if entity_rows:
            conn.execute(insert(s.entity), entity_rows)
        if input_rows:
            conn.execute(insert(s.span_input), input_rows)

        contract_of: dict[str, list[str]] = {}
        problems_of: dict[str, list[str]] = {}
        for check in checks:
            for rel in check["files"]:
                contract_of.setdefault(rel, []).append(check["contract"])
                problems_of.setdefault(rel, []).extend(check["problems"])
            conn.execute(insert(s.contract_check).values(
                run_id=key, contract=check["contract"], version=check["version"], ok=not check["problems"],
                problems_json=check["problems"], checked_at=now))

        artifact_rows = []
        for rel in files:
            path = folder / rel
            stage = file_stage(rel)
            names = contract_of.get(rel)
            artifact_rows.append(dict(
                id=f"{key}:{rel}", run_id=key, stage=stage, path=rel, sha256=_sha256(path),
                bytes=path.stat().st_size, rows=_rows(path), contract=",".join(sorted(set(names))) if names else None,
                contract_ok=_file_ok(rel, problems_of.get(rel, [])) if names else None,
                produced_by_span=stage_spans.get(stage),
                created_at=dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc)))
        if artifact_rows:
            conn.execute(insert(s.artifact), artifact_rows)

    return dict(key=key, run_id=(manifest or {}).get("run_id") or folder.name, layout=layout, status=status,
                calls=len(calls), artifacts=len(artifact_rows), stages=len(stages),
                calls_by_source=dict(Counter(c["source"] for c in calls)),
                agents=len(agent_rows), entities=len(entity_rows),
                contracts={c["contract"]: (not c["problems"]) for c in checks})


def import_tree(engine: Engine, root, **kwargs) -> list[dict]:
    """Import every run folder at or below root."""
    return [import_run(engine, folder, **kwargs) for folder in find_runs(Path(root))]


def read_pointer(folder, pointer: str) -> dict | None:
    """The record a request_path or response_path points to, read from the run folder: a line of a JSONL
    file ("calls.jsonl:12") or a whole compressed JSON file (the gateway's "2026-12-18/ab12.json.gz")."""
    if not pointer:
        return None
    base = Path(folder).resolve()
    if pointer.endswith(".json.gz"):
        path = (base / pointer).resolve()
        if base not in path.parents or not path.is_file():
            return None
        import gzip
        try:
            with gzip.open(path, "rt", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return None
        return data if isinstance(data, dict) else None
    if ":" not in pointer:
        return None
    rel, _, line = pointer.rpartition(":")
    path = (base / rel).resolve()
    if base not in path.parents or not path.is_file() or not line.isdigit():
        return None
    for n, rec in _jsonl(path):
        if n == int(line):
            return rec
    return None
