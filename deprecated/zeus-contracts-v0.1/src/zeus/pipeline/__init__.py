"""Reference implementation of steps 1-6. Replace any stage with your own; keep the contracts.

    run = Run.create(study)
    client = LLMClient(run)
    ideas = generate_ideas(run, client, "gemini-flash", n=10)
    review(run, client, "idea", ["gpt-oss-120b"], replicates=5)
    ...
    analyze(run)

Each function reads its inputs from the run directory and appends its outputs there, so
stages can be run by different people, in different sessions, or swapped for a team's own
code (R, a notebook, by hand) as long as the output passes ``zeus validate``.
"""

from __future__ import annotations

import random
import re
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

from pydantic import ValidationError

from ..contracts import (
    AnalysisResult,
    Arm,
    Idea,
    Persona,
    PreregArm,
    Preregistration,
    ProducedBy,
    Review,
    Score,
    SiliconResponse,
    StudySpec,
)
from ..frame import frame_hash
from ..llm import LLMClient, parallel_map
from ..parsing import parse_answer, parse_json_object
from ..prompts import PromptTemplate, get_prompt
from ..stats import compare_arms, review_effect_correlation
from ..store import Run, utcnow

STIMULUS_LEAD = "Please read the following text carefully."


def slug(*parts: Any) -> str:
    s = "-".join(str(p) for p in parts if p is not None and str(p) != "")
    return re.sub(r"[^A-Za-z0-9_.:-]+", "_", s).strip("_")[:128]


def study_block(study: StudySpec) -> str:
    opts = "\n".join(f"{o.code}. {o.label}" for o in study.response_options)
    return (
        f"Outcome (dependent variable): {study.dv_name}\n"
        f"Definition: {study.concept_definition}\n"
        f"Outcome question: {study.survey_question}\n"
        f"Response options:\n{opts}"
    )


def _base_vars(study: StudySpec) -> dict[str, Any]:
    return {
        "study_block": study_block(study),
        "dv_name": study.dv_name,
        "concept": study.concept_definition,
        "direction": study.direction,
        "words": (study.treatment_words.min + study.treatment_words.max) // 2,
        "min_words": study.treatment_words.min,
        "max_words": study.treatment_words.max,
    }


def _llm(call_id: str, model: str, tpl: PromptTemplate) -> ProducedBy:
    return ProducedBy(kind="llm", call_ids=[call_id], model=model, prompt_id=tpl.id, prompt_hash=tpl.hash)


def _append_new(run: Run, name: str, records: list) -> list:
    """Append only records whose id is not in the file yet, so re-running a stage resumes it."""
    from ..contracts import RUN_FILES

    id_field = RUN_FILES[name].id_field
    have = {getattr(r, id_field) for r in run.read(name)}
    new = [r for r in records if getattr(r, id_field) not in have]
    run.append(name, new)
    return records


def _call(client: LLMClient, model: str, tpl: PromptTemplate, stage: str, replicate: int = 0, **vars: Any):
    return client.chat(model, tpl.render(**vars), stage=stage, replicate=replicate, prompt_id=tpl.id, prompt_hash=tpl.hash)


# ------------------------------------------------------------------------------ step 1


def generate_ideas(run: Run, client: LLMClient, model: str, *, n: int = 10, replicate: int = 0,
                   prompt_id: str = "idea_generation_v1") -> list[Idea]:
    study = run.study
    tpl = get_prompt(prompt_id)
    call = _call(client, model, tpl, "ideas", replicate, n=n, **_base_vars(study))
    if call.status != "ok":
        raise RuntimeError(f"idea generation failed: {call.error}")
    obj, _ = parse_json_object(call.response_text or "")
    raw = (obj or {}).get("ideas") or []
    ideas = []
    for i, d in enumerate(raw, start=1):
        try:
            ideas.append(Idea(
                idea_id=slug("idea", model, f"r{replicate}", i), study_id=study.study_id, title=d["title"],
                mechanism=d["mechanism"], description=d["description"],
                predicted_direction=d.get("predicted_direction", study.direction),
                produced_by=_llm(call.call_id, model, tpl),
            ))
        except (KeyError, TypeError, ValidationError):
            continue  # unusable item; the raw call stays in calls.jsonl
    return _append_new(run, "ideas.jsonl", ideas)


# --------------------------------------------------------------------------- steps 2, 4

RUBRICS: dict[str, dict[str, tuple[float, float]]] = {
    "idea_review_v1": {k: (1, 4) for k in ("originality", "quality", "promise", "soundness", "contribution")},
    "treatment_review_v1": {k: (1, 4) for k in ("alignment", "external_validity", "internal_validity",
                                                 "originality", "contribution", "soundness")},
}


def review_from_json(obj: dict[str, Any], *, rubric_id: str, target_type: str, target_id: str, reviewer: str,
                     replicate: int, produced_by: ProducedBy) -> Review:
    """Map a reviewer's JSON onto the Review contract (raises on anything missing or out of range)."""
    def num(key: str) -> float:
        return float(obj[key])

    decision = str(obj["decision"]).strip().lower()
    return Review(
        review_id=slug(target_id, reviewer, f"r{replicate}"), target_type=target_type, target_id=target_id,
        rubric_id=rubric_id, reviewer=reviewer, replicate=replicate,
        scores={k: Score(value=num(k), min=lo, max=hi) for k, (lo, hi) in RUBRICS[rubric_id].items()},
        overall=Score(value=num("overall"), min=1, max=10),
        confidence=Score(value=num("confidence"), min=1, max=5) if "confidence" in obj else None,
        decision="accept" if decision.startswith("accept") else "reject",
        ethics_concern=bool(obj.get("ethics_concern", False)),
        ethics_notes=(obj.get("ethics_notes") or None) or ("flagged without notes" if obj.get("ethics_concern") else None),
        summary=obj.get("summary"), strengths=list(obj.get("strengths") or []), weaknesses=list(obj.get("weaknesses") or []),
        produced_by=produced_by,
    )


def review(run: Run, client: LLMClient, target_type: str, reviewer_models: Sequence[str], *, replicates: int = 5,
           target_ids: Iterable[str] | None = None, workers: int = 4, prompt_id: str | None = None) -> list[Review]:
    """Every reviewer model reviews every target ``replicates`` times. Unparseable reviews are skipped (and logged)."""
    study = run.study
    if target_type == "idea":
        tpl = get_prompt(prompt_id or "idea_review_v1")
        out_file = "idea_reviews.jsonl"
        targets = {i.idea_id: {"proposal": f"{i.title}\n\nMechanism: {i.mechanism}\n\n{i.description}"}
                   for i in run.read("ideas.jsonl")}
    elif target_type == "treatment":
        tpl = get_prompt(prompt_id or "treatment_review_v1")
        out_file = "treatment_reviews.jsonl"
        ideas = {i.idea_id: i for i in run.read("ideas.jsonl")}
        targets = {a.arm_id: {"idea": f"{ideas[a.idea_id].title}\n\n{ideas[a.idea_id].description}", "treatment": a.text}
                   for a in run.read("arms.jsonl") if a.arm_type == "treatment"}
    else:
        raise ValueError("target_type must be 'idea' or 'treatment'")
    if target_ids is not None:
        keep = set(target_ids)
        targets = {k: v for k, v in targets.items() if k in keep}
    done = {(r.target_id, r.reviewer, r.replicate) for r in run.read(out_file)}
    jobs = [(tid, m, rep) for tid in targets for m in reviewer_models for rep in range(replicates)
            if (tid, m, rep) not in done]

    def one(job: tuple[str, str, int]) -> Review | None:
        tid, model, rep = job
        call = _call(client, model, tpl, f"{target_type}_review", rep, **_base_vars(study), **targets[tid])
        if call.status != "ok":
            return None
        obj, _ = parse_json_object(call.response_text or "")
        try:
            r = review_from_json(obj or {}, rubric_id=tpl.id, target_type=target_type, target_id=tid, reviewer=model,
                                 replicate=rep, produced_by=_llm(call.call_id, model, tpl))
        except (KeyError, TypeError, ValueError, ValidationError):
            return None
        run.append(out_file, r)
        return r

    return [r for r in parallel_map(one, jobs, workers) if r is not None]


@dataclass
class Ranked:
    target_id: str
    mean_overall: float  # 0..1 (normalized)
    accept_share: float
    n_reviews: int
    ethics_flags: int


def rank(reviews: Iterable[Review]) -> list[Ranked]:
    """Targets sorted best first: accept share, then mean normalized overall score."""
    by: dict[str, list[Review]] = defaultdict(list)
    for r in reviews:
        by[r.target_id].append(r)
    out = [Ranked(t, sum(r.overall.normalized for r in rs) / len(rs), sum(r.decision == "accept" for r in rs) / len(rs),
                  len(rs), sum(r.ethics_concern for r in rs)) for t, rs in by.items()]
    return sorted(out, key=lambda x: (-x.accept_share, -x.mean_overall, x.target_id))


# ------------------------------------------------------------------------------ step 3


def generate_treatments(run: Run, client: LLMClient, model: str, idea_ids: Iterable[str], *, n_per_idea: int = 3,
                        prompt_id: str = "treatment_generation_v1") -> list[Arm]:
    study = run.study
    tpl = get_prompt(prompt_id)
    ideas = {i.idea_id: i for i in run.read("ideas.jsonl")}
    arms = []
    for iid in idea_ids:
        idea = ideas[iid]
        call = _call(client, model, tpl, "treatments", 0, n=n_per_idea, idea=f"{idea.title}\n\nMechanism: {idea.mechanism}\n\n{idea.description}",
                     **_base_vars(study))
        if call.status != "ok":
            continue
        obj, _ = parse_json_object(call.response_text or "")
        for k, t in enumerate((obj or {}).get("treatments") or [], start=1):
            text = t.get("text") if isinstance(t, dict) else t
            if isinstance(text, str) and text.strip():
                arms.append(Arm(arm_id=slug(iid, "t", k), study_id=study.study_id, arm_type="treatment", idea_id=iid,
                                text=text.strip(), produced_by=_llm(call.call_id, model, tpl)))
    return _append_new(run, "arms.jsonl", arms)


def generate_placebo(run: Run, client: LLMClient, model: str, *, prompt_id: str = "placebo_generation_v1") -> Arm:
    study = run.study
    tpl = get_prompt(prompt_id)
    call = _call(client, model, tpl, "placebo", 0, **_base_vars(study))
    obj, _ = parse_json_object(call.response_text or "")
    if call.status != "ok" or not obj or not obj.get("text"):
        raise RuntimeError("placebo generation failed; see calls.jsonl")
    arm = Arm(arm_id="placebo", study_id=study.study_id, arm_type="placebo", text=obj["text"].strip(),
              produced_by=_llm(call.call_id, model, tpl))
    _append_new(run, "arms.jsonl", [arm])
    return arm


def add_control(run: Run, arm_id: str = "control") -> Arm:
    arm = Arm(arm_id=arm_id, study_id=run.study.study_id, arm_type="control", produced_by=ProducedBy(kind="code"))
    _append_new(run, "arms.jsonl", [arm])
    return arm


# -------------------------------------------------------------------- preregistration


def render_persona(persona: Persona) -> str:
    """compact_v1 from noosphere: one attribute per line."""
    return "\n".join(f"- {k.replace('_', ' ').capitalize()}: {v}" for k, v in persona.attributes.items() if v is not None)


def stimulus_block(arm: Arm) -> str:
    return "" if arm.arm_type == "control" else f"{STIMULUS_LEAD}\n\n{arm.text}"


def respondent_messages(study: StudySpec, persona_block: str, stim_block: str, prompt_id: str = "respondent_v1"):
    tpl = get_prompt(prompt_id)
    opts = "\n".join(f"{o.code}. {o.label}" for o in study.response_options)
    return tpl, tpl.render(persona_block=persona_block, stimulus_block=stim_block, question=study.survey_question, options=opts)


def outcome_frame_hash(study: StudySpec, prompt_id: str = "respondent_v1") -> str:
    _, msgs = respondent_messages(study, "", "", prompt_id)
    return frame_hash(msgs)


def preregister(run: Run, arms: Sequence[PreregArm], *, respondent_models: Sequence[str], n_personas: int,
                design: str = "within", primary_test: str | None = None, replicates: int = 1, alpha: float = 0.05,
                correction: str = "holm", selection_rule: str, hypotheses: Sequence[str] = (),
                prompt_id: str = "respondent_v1") -> Preregistration:
    study = run.study
    existing = run.read("preregistration.json")
    if existing is not None:
        return existing  # frozen: re-running a pipeline keeps the original preregistration
    controls = [a.arm_id for a in arms if a.role == "control"]
    prereg = Preregistration(
        prereg_id=slug("prereg", study.study_id), study_id=study.study_id, created_at=utcnow(), arms=list(arms),
        control_arm_id=controls[0] if controls else "", design=design,
        primary_test=primary_test or ("paired" if design == "within" else "welch"), alpha=alpha, correction=correction,
        respondent_models=list(respondent_models), n_personas=n_personas, replicates=replicates,
        outcome_frame_hash=outcome_frame_hash(study, prompt_id), selection_rule=selection_rule, hypotheses=list(hypotheses),
        meta={"respondent_prompt_id": prompt_id},
    )
    run.write("preregistration.json", prereg)
    return prereg


# ------------------------------------------------------------------------------ step 5


def simulate(run: Run, client: LLMClient, personas: Sequence[Persona], *, workers: int = 8, seed: int = 0) -> list[SiliconResponse]:
    """Ask every persona the outcome question in its arm(s). Resumable: finished cells are skipped."""
    study = run.study
    prereg: Preregistration = run.read("preregistration.json")
    if prereg is None:
        raise RuntimeError("write preregistration.json first (zeus.pipeline.preregister)")
    phash = prereg.content_hash()
    prompt_id = prereg.meta.get("respondent_prompt_id", "respondent_v1")
    arms = {a.arm_id: a for a in run.read("arms.jsonl")}
    existing = {p.persona_id for p in run.read("personas.jsonl")}
    run.append("personas.jsonl", [p for p in personas if p.persona_id not in existing])

    arm_ids = [a.arm_id for a in prereg.arms]
    if prereg.design == "within":
        plan = [(p, a) for p in personas for a in arm_ids]
    else:  # balanced random assignment, reproducible from the preregistration hash
        order = list(personas)
        random.Random(f"{seed}-{phash}").shuffle(order)
        plan = [(p, arm_ids[i % len(arm_ids)]) for i, p in enumerate(order)]
    done = {(r.arm_id, r.persona_id, r.respondent_model, r.replicate) for r in run.read("responses.jsonl")}
    jobs = [(p, a, m, rep) for p, a in plan for m in prereg.respondent_models for rep in range(prereg.replicates)
            if (a, p.persona_id, m, rep) not in done]

    def one(job: tuple[Persona, str, str, int]) -> SiliconResponse | None:
        persona, arm_id, model, rep = job
        pblock, sblock = render_persona(persona), stimulus_block(arms[arm_id])
        tpl, msgs = respondent_messages(study, pblock, sblock, prompt_id)
        call = client.chat(model, msgs, stage="silicon", replicate=rep, prompt_id=tpl.id, prompt_hash=tpl.hash)
        if call.status != "ok":
            # Infrastructure failure (rate limit, timeout): logged in calls.jsonl, no response
            # record, so the next simulate() retries it. Parse failures below are model
            # behaviour and are recorded (never re-asked until the model complies).
            return None
        parsed = parse_answer(call.response_text, study, finish_reason=call.finish_reason)
        resp = SiliconResponse(
            response_id=slug(arm_id, persona.persona_id, model, f"r{rep}"), study_id=study.study_id, prereg_hash=phash,
            arm_id=arm_id, persona_id=persona.persona_id, respondent_model=model, replicate=rep, call_id=call.call_id,
            persona_block=pblock, stimulus_block=sblock, raw_text=call.response_text, status=parsed.status,
            value=parsed.value, parse_method=parsed.method, error=parsed.error,
        )
        run.append("responses.jsonl", resp)
        return resp

    return [r for r in parallel_map(one, jobs, workers) if r is not None]


# ------------------------------------------------------------------------------ step 6


def analyze(run: Run, *, by_model: bool = False, analysis_id: str = "primary") -> AnalysisResult:
    """The preregistered comparisons, plus (if treatment reviews exist) review score vs effect."""
    study = run.study
    prereg = run.read("preregistration.json")
    responses = run.read("responses.jsonl")
    result = compare_arms(responses, prereg, study, analysis_id=analysis_id)
    if by_model:
        result.comparisons += compare_arms(responses, prereg, study, by_model=True).comparisons
    ranked = {r.target_id: r.mean_overall for r in rank(run.read("treatment_reviews.jsonl"))}
    if len([a for a in prereg.arms if a.arm_id in ranked]) >= 3:
        result.correlations.append(review_effect_correlation(result, ranked))
    run.write("analysis.json", result, overwrite=True)
    return result
