"""``zeus validate <run_dir>``: are the artifacts well-formed, and do the stages fit together?

Two layers:

1. **Schema** (S-*): every file parses and every record matches its contract.
2. **Rules** (R-*): cross-stage checks that a single record cannot see: references,
   provenance, frozen preregistration, arm parity, recomputed statistics, claim status.

Rules only run on files that are present, so a team can validate a partial run (e.g. only
ideas + reviews). ``RULES`` lists every rule with its id and level; ``zeus rules`` prints it.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Literal

from pydantic import ValidationError

from .contracts import CONTRACT_VERSION, RUN_FILES
from .frame import frame_hash, frame_text, normalize_ws
from .parsing import parse_answer
from .stats import compare_arms
from .store import read_jsonl

Level = Literal["error", "warning"]


@dataclass
class Finding:
    level: Level
    rule: str
    file: str
    message: str
    record: str | None = None

    def __str__(self) -> str:
        where = f"{self.file}" + (f" [{self.record}]" if self.record else "")
        return f"{self.level.upper():7} {self.rule:12} {where}: {self.message}"


@dataclass
class Report:
    run_dir: str
    findings: list[Finding] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.level == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {"run_dir": self.run_dir, "ok": self.ok, "counts": self.counts,
                "n_errors": len(self.errors), "n_warnings": len(self.warnings),
                "findings": [asdict(f) for f in self.findings]}

    def text(self, max_per_rule: int = 10) -> str:
        lines = [f"zeus validate {self.run_dir}", "files: " + ", ".join(f"{k}={v}" for k, v in self.counts.items())]
        shown: Counter[str] = Counter()
        hidden: Counter[str] = Counter()
        for f in sorted(self.findings, key=lambda f: (f.level != "error", f.rule)):
            if shown[f.rule] < max_per_rule:
                lines.append(str(f))
                shown[f.rule] += 1
            else:
                hidden[f.rule] += 1
        for rule, n in hidden.items():
            lines.append(f"        {rule:12} ... and {n} more")
        lines.append(f"{'OK' if self.ok else 'FAILED'}: {len(self.errors)} error(s), {len(self.warnings)} warning(s)")
        return "\n".join(lines)


# ----------------------------------------------------------------------------- context


class Ctx:
    """Parsed run contents handed to every rule."""

    def __init__(self, run_dir: Path, report: Report):
        self.dir = run_dir
        self.report = report
        self.data: dict[str, Any] = {}
        self.raw_text: dict[str, str] = {}

    def add(self, level: Level, rule: str, file: str, message: str, record: str | None = None) -> None:
        self.report.findings.append(Finding(level, rule, file, message, record))

    def has(self, name: str) -> bool:
        return name in self.data

    def get(self, name: str) -> Any:
        spec = RUN_FILES[name]
        return self.data.get(name, [] if spec.many else None)

    def by_id(self, name: str) -> dict[str, Any]:
        spec = RUN_FILES[name]
        return {getattr(r, spec.id_field): r for r in self.get(name)}


RuleFn = Callable[[Ctx], None]


@dataclass(frozen=True)
class RuleInfo:
    id: str
    needs: tuple[str, ...]
    description: str
    fn: RuleFn


RULES: list[RuleInfo] = []


def rule(rule_id: str, *needs: str) -> Callable[[RuleFn], RuleFn]:
    def deco(fn: RuleFn) -> RuleFn:
        RULES.append(RuleInfo(rule_id, needs, (fn.__doc__ or "").strip().splitlines()[0], fn))
        return fn

    return deco


# ------------------------------------------------------------------------------ loading


def _load(ctx: Ctx) -> None:
    for path in sorted(ctx.dir.iterdir()):
        if path.is_dir() or path.name.startswith("."):
            continue
        if path.name not in RUN_FILES:
            if path.suffix in (".json", ".jsonl"):
                ctx.add("warning", "S-FILE", path.name, "not a contract file; ignored by the validator")
            continue
        spec = RUN_FILES[path.name]
        text = path.read_text(encoding="utf-8", errors="replace")
        ctx.raw_text[path.name] = text
        if spec.many:
            records, bad = read_jsonl(path)
            for line in bad:
                ctx.add("error", "S-JSON", path.name, f"line {line} is not a JSON object (truncated write?)")
            items = records
        else:
            try:
                items = [json.loads(text)]
            except json.JSONDecodeError as e:
                ctx.add("error", "S-JSON", path.name, f"invalid JSON: {e}")
                continue
        parsed, ids = [], Counter()
        for i, rec in enumerate(items, start=1):
            rid = rec.get(spec.id_field) if isinstance(rec, dict) else None
            try:
                obj = spec.model.model_validate(rec)
            except ValidationError as e:
                msgs = "; ".join(f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()[:5])
                ctx.add("error", "S-SCHEMA", path.name, msgs, str(rid or f"record {i}"))
                continue
            if spec.review_target and obj.target_type != spec.review_target:
                ctx.add("error", "S-SCHEMA", path.name, f"target_type must be {spec.review_target!r}", str(rid))
                continue
            parsed.append(obj)
            ids[getattr(obj, spec.id_field)] += 1
        for rid, n in ids.items():
            if n > 1:
                ctx.add("error", "S-DUPID", path.name, f"{spec.id_field} used {n} times", rid)
        ctx.report.counts[path.name] = len(parsed)
        ctx.data[path.name] = parsed if spec.many else (parsed[0] if parsed else None)
        if not spec.many and ctx.data[path.name] is None:
            del ctx.data[path.name]


def validate_run(run_dir: str | Path) -> Report:
    run_dir = Path(run_dir)
    report = Report(str(run_dir))
    if not run_dir.is_dir():
        report.findings.append(Finding("error", "S-FILE", str(run_dir), "run directory does not exist"))
        return report
    ctx = Ctx(run_dir, report)
    _load(ctx)
    for r in RULES:
        if all(ctx.has(n) for n in r.needs):
            try:
                r.fn(ctx)
            except Exception as e:  # a rule must never hide other findings
                ctx.add("error", r.id, "-", f"rule crashed: {type(e).__name__}: {e}")
    return report


# -------------------------------------------------------------------------------- rules

_SECRET_PATTERNS = [
    ("OpenAI/Anthropic-style key", re.compile(r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_-]{20,}")),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}")),
    ("Groq key", re.compile(r"\bgsk_[A-Za-z0-9]{20,}")),
    ("xAI key", re.compile(r"\bxai-[A-Za-z0-9]{20,}")),
    ("Bearer token", re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}")),
]


@rule("R-SECRET")
def _secrets(ctx: Ctx) -> None:
    """No API keys or bearer tokens anywhere in the run directory."""
    for name, text in ctx.raw_text.items():
        for label, pat in _SECRET_PATTERNS:
            if pat.search(text):
                ctx.add("error", "R-SECRET", name, f"looks like a {label}; remove it and rotate the key")


@rule("R-MANIFEST", "manifest.json")
def _manifest(ctx: Ctx) -> None:
    """Manifest contract version matches this validator."""
    m = ctx.get("manifest.json")
    if m.contract_version != CONTRACT_VERSION:
        ctx.add("warning", "R-MANIFEST", "manifest.json", f"contract {m.contract_version} != validator {CONTRACT_VERSION}")


@rule("R-STUDY")
def _study(ctx: Ctx) -> None:
    """study.json exists whenever any stage artifact exists, and every record carries its study_id."""
    others = [n for n in ctx.data if n not in ("study.json", "manifest.json", "calls.jsonl")]
    study = ctx.get("study.json")
    if study is None:
        if others:
            ctx.add("error", "R-STUDY", "study.json", "missing (every stage needs the study spec)")
        return
    sid = study.study_id
    m = ctx.get("manifest.json")
    if m is not None and m.study_id != sid:
        ctx.add("error", "R-STUDY", "manifest.json", f"study_id {m.study_id!r} != study.json {sid!r}")
    for name in others:
        recs = ctx.get(name)
        for r in recs if isinstance(recs, list) else [recs]:
            if getattr(r, "study_id", sid) != sid:
                ctx.add("error", "R-STUDY", name, f"study_id {r.study_id!r} != {sid!r}", _rid(name, r))


def _rid(name: str, r: Any) -> str:
    return str(getattr(r, RUN_FILES[name].id_field, "?"))


@rule("R-PROV")
def _provenance(ctx: Ctx) -> None:
    """Every LLM-made artifact cites logged, successful calls in calls.jsonl."""
    calls = ctx.by_id("calls.jsonl")
    for name in ctx.data:
        recs = ctx.get(name)
        for r in recs if isinstance(recs, list) else [recs]:
            pb = getattr(r, "produced_by", None)
            if pb is None or pb.kind != "llm":
                continue
            if not ctx.has("calls.jsonl"):
                ctx.add("error", "R-PROV", name, "LLM-produced but calls.jsonl is missing", _rid(name, r))
                continue
            for cid in pb.call_ids:
                c = calls.get(cid)
                if c is None:
                    ctx.add("error", "R-PROV", name, f"cites call_id {cid} not in calls.jsonl", _rid(name, r))
                elif c.status != "ok":
                    ctx.add("error", "R-PROV", name, f"cites failed call {cid}", _rid(name, r))


@rule("R-UNCITED", "calls.jsonl")
def _uncited(ctx: Ctx) -> None:
    """Successful calls that no artifact cites (discarded outputs) are reported per stage."""
    cited: set[str] = set()
    for name in ctx.data:
        recs = ctx.get(name)
        for r in recs if isinstance(recs, list) else [recs]:
            pb = getattr(r, "produced_by", None)
            if pb is not None:
                cited.update(pb.call_ids)
            if name == "responses.jsonl":
                cited.add(r.call_id)
    by_stage = Counter(c.stage for c in ctx.get("calls.jsonl") if c.status == "ok" and c.call_id not in cited)
    for stage, n in sorted(by_stage.items()):
        ctx.add("warning", "R-UNCITED", "calls.jsonl",
                f"{n} successful '{stage}' call(s) are not cited by any artifact (discarded or unparsed outputs; "
                "fine if intended, but they must not be silently re-rolled until a result looks good)")


@rule("R-CALLS", "calls.jsonl")
def _failed_calls(ctx: Ctx) -> None:
    """Failed model calls (rate limits, timeouts) are reported per stage, model and error type."""
    failed = Counter()
    for c in ctx.get("calls.jsonl"):
        if c.status == "error":
            kind = re.match(r"(HTTP \d+|timeout|connection error|[A-Za-z]+Error)", c.error or "")
            failed[(c.stage, c.model_alias, kind.group(1) if kind else "other")] += 1
    for (stage, model, kind), n in sorted(failed.items()):
        ctx.add("warning", "R-CALLS", "calls.jsonl",
                f"{n} failed '{stage}' call(s) to {model} ({kind}); re-run the stage to retry them (successful calls are cached)")


@rule("R-REF")
def _references(ctx: Ctx) -> None:
    """Every id that points to another artifact resolves."""
    ideas, arms, papers, claims = (ctx.by_id(n) for n in ("ideas.jsonl", "arms.jsonl", "papers.jsonl", "claims.jsonl"))
    if ctx.has("arms.jsonl"):
        for a in ctx.get("arms.jsonl"):
            if a.idea_id and ctx.has("ideas.jsonl") and a.idea_id not in ideas:
                ctx.add("error", "R-REF", "arms.jsonl", f"idea_id {a.idea_id} not in ideas.jsonl", a.arm_id)
    for name, targets, label in (("idea_reviews.jsonl", ideas, "ideas.jsonl"),
                                 ("treatment_reviews.jsonl", arms, "arms.jsonl"),
                                 ("paper_reviews.jsonl", papers, "papers.jsonl")):
        if ctx.has(name):
            if not ctx.has(label):
                ctx.add("error", "R-REF", name, f"reviews exist but {label} is missing")
                continue
            for r in ctx.get(name):
                if r.target_id not in targets:
                    ctx.add("error", "R-REF", name, f"target_id {r.target_id} not in {label}", r.review_id)
    if ctx.has("papers.jsonl"):
        a = ctx.get("analysis.json")
        for p in ctx.get("papers.jsonl"):
            if a is None or p.analysis_id != a.analysis_id:
                ctx.add("error", "R-REF", "papers.jsonl", f"analysis_id {p.analysis_id} not found", p.paper_id)
            for cid in p.claim_ids:
                if cid not in claims:
                    ctx.add("error", "R-REF", "papers.jsonl", f"claim_id {cid} not in claims.jsonl", p.paper_id)


@rule("R-REVIEW")
def _reviews(ctx: Ctx) -> None:
    """One review per (target, reviewer, replicate); reviewers do not grade their own model's output."""
    calls = ctx.by_id("calls.jsonl")
    producers: dict[tuple[str, str], set[str]] = defaultdict(set)
    for name in ("ideas.jsonl", "arms.jsonl", "papers.jsonl"):
        for r in ctx.get(name):
            producers[(name, _rid(name, r))] = {calls[c].model_alias for c in r.produced_by.call_ids if c in calls}
    for name, target_file in (("idea_reviews.jsonl", "ideas.jsonl"), ("treatment_reviews.jsonl", "arms.jsonl"),
                              ("paper_reviews.jsonl", "papers.jsonl")):
        seen = Counter((r.target_id, r.reviewer, r.replicate) for r in ctx.get(name))
        for (tid, reviewer, rep), n in seen.items():
            if n > 1:
                ctx.add("error", "R-REVIEW", name, f"{n} reviews of {tid} by {reviewer} replicate {rep}; "
                        "repeated reviews need distinct replicate numbers, and all of them must be kept")
        self_reviews = Counter()
        for r in ctx.get(name):
            rev_models = {calls[c].model_alias for c in r.produced_by.call_ids if c in calls}
            if rev_models & producers.get((target_file, r.target_id), set()):
                self_reviews[r.reviewer] += 1
        for reviewer, n in self_reviews.items():
            ctx.add("warning", "R-REVIEW", name, f"{n} review(s) by {reviewer} of its own model's output (self-preference bias)")


@rule("R-ARM", "study.json", "arms.jsonl")
def _arms(ctx: Ctx) -> None:
    """Stimulus texts respect the study's word range and do not contain the outcome question."""
    study = ctx.get("study.json")
    wr = study.treatment_words
    q = normalize_ws(study.survey_question).lower()
    texts = Counter(normalize_ws(a.text).lower() for a in ctx.get("arms.jsonl") if a.text)
    for a in ctx.get("arms.jsonl"):
        if a.arm_type == "control":
            continue
        if not wr.min <= a.words <= wr.max:
            ctx.add("error", "R-ARM", "arms.jsonl", f"{a.words} words; allowed {wr.min}-{wr.max}", a.arm_id)
        if q and q in normalize_ws(a.text).lower():
            ctx.add("warning", "R-ARM", "arms.jsonl", "stimulus contains the outcome question verbatim", a.arm_id)
        if texts[normalize_ws(a.text).lower()] > 1:
            ctx.add("warning", "R-ARM", "arms.jsonl", "identical text used by another arm", a.arm_id)
    if not any(a.arm_type == "control" for a in ctx.get("arms.jsonl")):
        ctx.add("warning", "R-ARM", "arms.jsonl", "no true control arm (arm_type='control') yet")


@rule("R-PREREG", "preregistration.json")
def _prereg(ctx: Ctx) -> None:
    """Preregistered arms exist with matching roles, and ethics flags are not ignored."""
    p = ctx.get("preregistration.json")
    arms = ctx.by_id("arms.jsonl")
    if not ctx.has("arms.jsonl"):
        ctx.add("error", "R-PREREG", "preregistration.json", "arms.jsonl is missing")
        return
    expected = {"control": {"control"}, "placebo": {"placebo"}, "best": {"treatment"}, "worst": {"treatment"},
                "other": {"treatment", "placebo"}}
    flagged = defaultdict(list)
    reviewed = Counter()
    for r in ctx.get("treatment_reviews.jsonl"):
        reviewed[r.target_id] += 1
        if r.ethics_concern:
            flagged[r.target_id].append(r.reviewer)
    for pa in p.arms:
        a = arms.get(pa.arm_id)
        if a is None:
            ctx.add("error", "R-PREREG", "preregistration.json", f"arm {pa.arm_id} not in arms.jsonl", p.prereg_id)
            continue
        if a.arm_type not in expected[pa.role]:
            ctx.add("error", "R-PREREG", "preregistration.json",
                    f"arm {pa.arm_id} has role {pa.role!r} but arm_type {a.arm_type!r}", p.prereg_id)
        if flagged.get(pa.arm_id) and not (pa.ethics_override or "").strip():
            ctx.add("error", "R-PREREG", "preregistration.json",
                    f"arm {pa.arm_id} has ethics concerns from {sorted(set(flagged[pa.arm_id]))}; "
                    "drop it or give ethics_override", p.prereg_id)
        if pa.role in ("best", "worst") and ctx.has("treatment_reviews.jsonl") and not reviewed[pa.arm_id]:
            ctx.add("warning", "R-PREREG", "preregistration.json",
                    f"arm {pa.arm_id} has role {pa.role!r} but no treatment review", p.prereg_id)


@rule("R-FROZEN", "preregistration.json", "responses.jsonl")
def _frozen(ctx: Ctx) -> None:
    """Responses cite the current preregistration hash, and every response call happened after it."""
    p = ctx.get("preregistration.json")
    h = p.content_hash()
    calls = ctx.by_id("calls.jsonl")
    bad = [r.response_id for r in ctx.get("responses.jsonl") if r.prereg_hash != h]
    if bad:
        ctx.add("error", "R-FROZEN", "responses.jsonl",
                f"{len(bad)} response(s) cite a different preregistration hash than {h}: "
                "the preregistration was edited after data collection, or responses come from another run", bad[0])
    early = [r.response_id for r in ctx.get("responses.jsonl")
             if r.call_id in calls and _utc(calls[r.call_id].timestamp) < _utc(p.created_at)]
    if early:
        ctx.add("error", "R-FROZEN", "responses.jsonl",
                f"{len(early)} response call(s) happened before preregistration.created_at", early[0])


@rule("R-RESP", "study.json", "responses.jsonl")
def _responses(ctx: Ctx) -> None:
    """Responses match their logged call, valid codes, preregistered arms/models, and known personas."""
    study = ctx.get("study.json")
    calls = ctx.by_id("calls.jsonl")
    personas = ctx.by_id("personas.jsonl")
    p = ctx.get("preregistration.json")
    prereg_arms = {a.arm_id for a in p.arms} if p else set()
    disagreements = 0
    for r in ctx.get("responses.jsonl"):
        rid = r.response_id
        if r.value is not None and r.value not in study.codes:
            ctx.add("error", "R-RESP", "responses.jsonl", f"value {r.value} not an option code {study.codes}", rid)
        if p is not None:
            if r.arm_id not in prereg_arms:
                ctx.add("error", "R-RESP", "responses.jsonl", f"arm {r.arm_id} is not preregistered", rid)
            if r.respondent_model not in p.respondent_models:
                ctx.add("error", "R-RESP", "responses.jsonl", f"respondent_model {r.respondent_model} not preregistered", rid)
        if ctx.has("personas.jsonl") and r.persona_id not in personas:
            ctx.add("error", "R-RESP", "responses.jsonl", f"persona {r.persona_id} not in personas.jsonl", rid)
        c = calls.get(r.call_id)
        if c is None:
            ctx.add("error", "R-RESP", "responses.jsonl", f"call {r.call_id} not in calls.jsonl", rid)
            continue
        if c.status != "ok" and r.status != "failed":
            ctx.add("error", "R-RESP", "responses.jsonl", "call failed but response is not status='failed'", rid)
        if c.status == "ok" and r.raw_text != c.response_text:
            ctx.add("error", "R-RESP", "responses.jsonl", "raw_text differs from the logged model output", rid)
        if c.model_alias != r.respondent_model:
            ctx.add("error", "R-RESP", "responses.jsonl", f"respondent_model {r.respondent_model} != call model {c.model_alias}", rid)
        if c.status == "ok":
            ours = parse_answer(c.response_text, study, finish_reason=c.finish_reason)
            if ours.status != "failed" and ours.value != r.value:
                disagreements += 1
    if disagreements:
        ctx.add("warning", "R-RESP", "responses.jsonl",
                f"{disagreements} response(s) where zeus.parsing reads a different answer than recorded")


@rule("R-FRAME", "study.json", "responses.jsonl", "calls.jsonl")
def _frame(ctx: Ctx) -> None:
    """Arm parity: prompts differ only by the recorded persona and stimulus blocks."""
    study = ctx.get("study.json")
    calls = ctx.by_id("calls.jsonl")
    arms = ctx.by_id("arms.jsonl")
    p = ctx.get("preregistration.json")
    frames: dict[str, list[str]] = defaultdict(list)
    persona_blocks: dict[str, set[str]] = defaultdict(set)
    checked_text: set[str] = set()
    for r in ctx.get("responses.jsonl"):
        rid = r.response_id
        a = arms.get(r.arm_id)
        if a is not None:
            if a.arm_type == "control" and r.stimulus_block.strip():
                ctx.add("error", "R-FRAME", "responses.jsonl", "control arm response has a non-empty stimulus_block", rid)
            if a.arm_type != "control" and normalize_ws(a.text) not in normalize_ws(r.stimulus_block):
                ctx.add("error", "R-FRAME", "responses.jsonl", f"stimulus_block does not contain arm {a.arm_id}'s text", rid)
        persona_blocks[r.persona_id].add(r.persona_block)
        c = calls.get(r.call_id)
        if c is None:
            continue
        try:
            fh = frame_hash(c.messages, r.persona_block, r.stimulus_block)
        except ValueError:
            ctx.add("error", "R-FRAME", "responses.jsonl", "persona_block or stimulus_block not found verbatim in the logged prompt", rid)
            continue
        frames[fh].append(rid)
        if fh not in checked_text:
            checked_text.add(fh)
            ft = frame_text(c.messages, r.persona_block, r.stimulus_block).lower()
            if normalize_ws(study.survey_question).lower() not in ft:
                ctx.add("error", "R-FRAME", "responses.jsonl", "prompt does not contain the study's survey_question verbatim", rid)
            missing = [o.label for o in study.response_options if normalize_ws(o.label).lower() not in ft]
            if missing:
                ctx.add("error", "R-FRAME", "responses.jsonl", f"prompt is missing option label(s) {missing}", rid)
    if len(frames) > 1:
        sizes = ", ".join(f"{h}: {len(v)} responses (e.g. {v[0]})" for h, v in sorted(frames.items(), key=lambda x: -len(x[1])))
        ctx.add("error", "R-FRAME", "responses.jsonl",
                f"{len(frames)} different outcome frames across responses ({sizes}); arms must differ only by the stimulus")
    if p is not None and frames and p.outcome_frame_hash not in frames:
        ctx.add("error", "R-FRAME", "preregistration.json",
                f"outcome_frame_hash {p.outcome_frame_hash} matches no response frame {sorted(frames)}")
    for pid, blocks in persona_blocks.items():
        if len(blocks) > 1:
            ctx.add("error", "R-FRAME", "responses.jsonl", f"persona {pid} is described differently across responses", pid)


@rule("R-DESIGN", "preregistration.json", "responses.jsonl")
def _design(ctx: Ctx) -> None:
    """The responses realise the preregistered design without duplicates or differential failure."""
    p = ctx.get("preregistration.json")
    rs = ctx.get("responses.jsonl")
    cells = Counter((r.arm_id, r.persona_id, r.respondent_model, r.replicate) for r in rs)
    for cell, n in cells.items():
        if n > 1:
            ctx.add("error", "R-DESIGN", "responses.jsonl", f"{n} responses for (arm, persona, model, replicate) {cell}")
    personas = {r.persona_id for r in rs}
    if len(personas) < p.n_personas:
        ctx.add("warning", "R-DESIGN", "responses.jsonl", f"{len(personas)} personas answered; preregistered {p.n_personas}")
    arm_ids = [a.arm_id for a in p.arms]
    if p.design == "within":
        expected = len(personas) * len(arm_ids) * len(p.respondent_models) * p.replicates
        if len(cells) < expected:
            ctx.add("warning", "R-DESIGN", "responses.jsonl",
                    f"{len(cells)} of {expected} (persona x arm x model x replicate) cells answered")
    else:
        arms_per_persona = defaultdict(set)
        for r in rs:
            arms_per_persona[r.persona_id].add(r.arm_id)
        multi = [pid for pid, s in arms_per_persona.items() if len(s) > 1]
        if multi:
            ctx.add("error", "R-DESIGN", "responses.jsonl", f"between design, but {len(multi)} persona(s) appear in several arms", multi[0])
    fail = {a: [0, 0] for a in arm_ids}
    for r in rs:
        if r.arm_id in fail:
            fail[r.arm_id][1] += 1
            fail[r.arm_id][0] += r.status == "failed"
    rates = {a: f / n for a, (f, n) in fail.items() if n}
    for a, rate in rates.items():
        if rate > 0.10:
            ctx.add("warning", "R-DESIGN", "responses.jsonl", f"arm {a}: {rate:.0%} of responses failed (status='failed')")
    if rates and max(rates.values()) - min(rates.values()) > 0.05:
        ctx.add("warning", "R-DESIGN", "responses.jsonl",
                "failure rates differ by more than 5 points between arms (differential attrition): "
                + ", ".join(f"{a}={v:.0%}" for a, v in rates.items()))


def _utc(t: datetime) -> datetime:
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _close(a: float | int | None, b: float | int | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(float(a), float(b), rel_tol=1e-6, abs_tol=1e-9)


@rule("R-ANALYSIS", "analysis.json", "preregistration.json", "responses.jsonl", "study.json")
def _analysis(ctx: Ctx) -> None:
    """analysis.json is reproducible from responses with the preregistered test and correction."""
    a = ctx.get("analysis.json")
    p = ctx.get("preregistration.json")
    study = ctx.get("study.json")
    if a.prereg_hash != p.content_hash():
        ctx.add("error", "R-ANALYSIS", "analysis.json", "prereg_hash does not match preregistration.json", a.analysis_id)
    pooled = {c.arm_id: c for c in compare_arms(ctx.get("responses.jsonl"), p, study).comparisons}
    per_model = {(c.arm_id, c.respondent_model): c
                 for c in compare_arms(ctx.get("responses.jsonl"), p, study, by_model=True).comparisons}
    submitted_pooled = {c.arm_id for c in a.comparisons if c.respondent_model is None}
    for arm in p.arms:
        if arm.arm_id != p.control_arm_id and arm.arm_id not in submitted_pooled:
            ctx.add("error", "R-ANALYSIS", "analysis.json", f"preregistered arm {arm.arm_id} has no pooled comparison (arms may not be dropped)")
    fields = ("n_arm", "n_control", "mean_arm", "mean_control", "diff", "effect_toward_goal", "t", "p", "p_adjusted", "cohen_d")
    for c in a.comparisons:
        if c.test != p.primary_test:
            ctx.add("error", "R-ANALYSIS", "analysis.json", f"{c.arm_id}: test {c.test} != preregistered {p.primary_test}")
        ref = pooled.get(c.arm_id) if c.respondent_model is None else per_model.get((c.arm_id, c.respondent_model))
        if ref is None:
            ctx.add("error", "R-ANALYSIS", "analysis.json", f"comparison {c.arm_id}/{c.respondent_model} cannot be recomputed")
            continue
        wrong = [f"{f}={getattr(c, f)!r} (recomputed {getattr(ref, f)!r})" for f in fields if not _close(getattr(c, f), getattr(ref, f))]
        if wrong:
            ctx.add("error", "R-ANALYSIS", "analysis.json", f"{c.arm_id}/{c.respondent_model or 'pooled'}: " + "; ".join(wrong[:4]))
    ref_excl = compare_arms(ctx.get("responses.jsonl"), p, study).excluded
    if a.excluded and a.excluded != ref_excl:
        ctx.add("error", "R-ANALYSIS", "analysis.json", f"excluded {a.excluded} != recomputed {ref_excl}")


@rule("R-CLAIM", "claims.jsonl", "analysis.json", "preregistration.json")
def _claims(ctx: Ctx) -> None:
    """A claim's numbers equal the analysis it cites, and its status follows from them."""
    a = ctx.get("analysis.json")
    p = ctx.get("preregistration.json")
    comps = {(c.arm_id, c.respondent_model): c for c in a.comparisons}
    for cl in ctx.get("claims.jsonl"):
        if cl.analysis_id != a.analysis_id:
            ctx.add("error", "R-CLAIM", "claims.jsonl", f"analysis_id {cl.analysis_id} not found", cl.claim_id)
            continue
        c = comps.get((cl.arm_id, cl.respondent_model))
        if c is None:
            ctx.add("error", "R-CLAIM", "claims.jsonl", f"no comparison for arm {cl.arm_id}/{cl.respondent_model}", cl.claim_id)
            continue
        if cl.evidence_type == "human" and ctx.has("responses.jsonl"):
            ctx.add("error", "R-CLAIM", "claims.jsonl", "evidence_type='human' but the analysis is built from silicon responses", cl.claim_id)
        if not (_close(cl.effect_toward_goal, c.effect_toward_goal) and _close(cl.p_adjusted, c.p_adjusted)):
            ctx.add("error", "R-CLAIM", "claims.jsonl", "effect/p_adjusted differ from analysis.json", cl.claim_id)
        sig = c.p_adjusted is not None and c.p_adjusted < p.alpha
        eff = c.effect_toward_goal or 0.0
        allowed = {"exploratory", "replication_requested"}
        allowed |= ({"supported"} if sig and eff > 0 else {"contradicted"} if sig and eff < 0 else {"not_supported"})
        if cl.status not in allowed:
            ctx.add("error", "R-CLAIM", "claims.jsonl",
                    f"status {cl.status!r} not justified (p_adjusted={c.p_adjusted}, effect_toward_goal={c.effect_toward_goal}, "
                    f"alpha={p.alpha}); allowed: {sorted(allowed)}", cl.claim_id)


def rules_table() -> str:
    lines = ["| rule | needs | checks |", "|---|---|---|"]
    lines.append("| S-JSON / S-SCHEMA / S-DUPID / S-FILE | each file | parses, matches its contract, unique ids, known file names |")
    for r in RULES:
        lines.append(f"| {r.id} | {', '.join(r.needs) or 'any'} | {r.description} |")
    return "\n".join(lines)
