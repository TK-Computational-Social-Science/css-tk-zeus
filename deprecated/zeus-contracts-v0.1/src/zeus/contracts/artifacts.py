"""The stage contracts: one model per artifact a stage hands to the next.

Pipeline (hackathon step numbers)::

    0 StudySpec ─► 1 Idea ─► 2 Review(idea) ─► 3 Arm ─► 4 Review(treatment)
        ─► Preregistration (frozen) ─► 5 Persona + SiliconResponse ─► 6 AnalysisResult
        ─► 7 Paper ─► 8 Review(paper) ─► 9 Claim (knowledge base)

    LLMCall: every model call of every stage, in calls.jsonl.

A team may build any stage however it likes (any language, any model, by hand) as long as
it reads and writes these shapes. ``zeus validate <run_dir>`` checks the shapes and the
cross-stage rules in ``zeus.rules``.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Literal

from pydantic import Field, field_validator, model_validator

from .common import CONTRACT_VERSION, ID_PATTERN, Contract, Direction, ProducedBy, Score, nonempty, word_count

# --------------------------------------------------------------------------- step 0


class ResponseOption(Contract):
    code: int = Field(description="Numeric code used in analysis (e.g. 1..4).")
    label: str = Field(description="Exact wording shown to respondents.")

    _label = field_validator("label")(nonempty)


class WordRange(Contract):
    min: int = Field(ge=0)
    max: int = Field(ge=1)

    @model_validator(mode="after")
    def _order(self) -> "WordRange":
        if self.min > self.max:
            raise ValueError("treatment_words.min must be <= max")
        return self


class StudySpec(Contract):
    """Step 0 output / the human input: what the machine should move, and how it is measured."""

    study_id: str = Field(pattern=ID_PATTERN)
    dv_name: str = Field(description="Name of the dependent variable, e.g. 'Support for phoneless schools'.")
    concept_definition: str = Field(description="Conceptual definition, at most 100 words.")
    survey_question: str = Field(description="Exact outcome question text.")
    response_options: list[ResponseOption] = Field(min_length=2)
    higher_is_more: bool = Field(
        description="True if a higher option code means MORE of the DV. Replaces 'reverse coded?' so the sign is never ambiguous."
    )
    direction: Direction = Field(description="Goal: drive the DV up ('increase') or down ('decrease').")
    nonsubstantive_codes: list[int] = Field(
        default_factory=list, description="Codes excluded from means (e.g. 'Not sure'). Must be among the option codes."
    )
    treatment_words: WordRange = Field(
        default_factory=lambda: WordRange(min=80, max=120),
        description="Allowed length of treatment / placebo texts, in words.",
    )
    population: str = Field(default="US adults")
    language: str = Field(default="en")
    produced_by: ProducedBy = Field(default_factory=lambda: ProducedBy(kind="human"))

    _text = field_validator("dv_name", "concept_definition", "survey_question")(nonempty)

    @field_validator("concept_definition")
    @classmethod
    def _max_100_words(cls, v: str) -> str:
        n = word_count(v)
        if n > 100:
            raise ValueError(f"concept_definition has {n} words; the protocol allows at most 100")
        return v

    @model_validator(mode="after")
    def _codes(self) -> "StudySpec":
        codes = [o.code for o in self.response_options]
        if len(set(codes)) != len(codes):
            raise ValueError(f"duplicate response option codes: {codes}")
        labels = [o.label.strip().lower() for o in self.response_options]
        if len(set(labels)) != len(labels):
            raise ValueError("duplicate response option labels")
        bad = set(self.nonsubstantive_codes) - set(codes)
        if bad:
            raise ValueError(f"nonsubstantive_codes {sorted(bad)} are not option codes {codes}")
        if len(set(codes) - set(self.nonsubstantive_codes)) < 2:
            raise ValueError("need at least two substantive response options")
        return self

    @property
    def codes(self) -> list[int]:
        return [o.code for o in self.response_options]

    @property
    def substantive_codes(self) -> list[int]:
        return [c for c in self.codes if c not in self.nonsubstantive_codes]

    def label(self, code: int) -> str:
        return next(o.label for o in self.response_options if o.code == code)

    def goal_sign(self) -> int:
        """Multiply (arm mean - control mean) on the code scale by this to get 'effect toward the goal'."""
        return (1 if self.higher_is_more else -1) * (1 if self.direction == "increase" else -1)


# --------------------------------------------------------------------------- step 1


class Idea(Contract):
    """Step 1: a causal idea (mechanism) for moving the DV with a short text stimulus."""

    idea_id: str = Field(pattern=ID_PATTERN)
    study_id: str = Field(pattern=ID_PATTERN)
    title: str
    mechanism: str = Field(description="The causal mechanism, in one or two sentences.")
    description: str = Field(description="Full idea text (motivation, plan, why it is new).")
    predicted_direction: Direction = Field(description="Which way the idea predicts the DV moves.")
    produced_by: ProducedBy

    _text = field_validator("title", "mechanism", "description")(nonempty)


# --------------------------------------------------------------------- steps 2, 4, 8


class Review(Contract):
    """One reviewer's verdict on one idea, treatment or paper (steps 2, 4, 8).

    ``replicate`` distinguishes repeated independent reviews by the same reviewer model.
    Scores are self-describing (value + scale), so any rubric fits.
    """

    review_id: str = Field(pattern=ID_PATTERN)
    target_type: Literal["idea", "treatment", "paper"]
    target_id: str = Field(pattern=ID_PATTERN)
    rubric_id: str = Field(description="Name/version of the rubric, e.g. 'zeus_idea_v1'.")
    reviewer: str = Field(description="Reviewer label (usually the model alias, or a person's initials).")
    replicate: int = Field(default=0, ge=0)
    scores: dict[str, Score] = Field(default_factory=dict, description="Sub-scores, e.g. originality, soundness.")
    overall: Score
    confidence: Score | None = None
    decision: Literal["accept", "reject"]
    ethics_concern: bool = Field(description="True if the reviewer raised any ethical concern.")
    ethics_notes: str | None = None
    summary: str | None = None
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    produced_by: ProducedBy

    @model_validator(mode="after")
    def _ethics_notes(self) -> "Review":
        if self.ethics_concern and not (self.ethics_notes or "").strip():
            raise ValueError("ethics_concern=true requires ethics_notes")
        return self


# --------------------------------------------------------------------------- step 3


class Arm(Contract):
    """Step 3: an experimental arm. A true control has no text."""

    arm_id: str = Field(pattern=ID_PATTERN)
    study_id: str = Field(pattern=ID_PATTERN)
    arm_type: Literal["treatment", "placebo", "control"]
    idea_id: str | None = Field(default=None, description="Required for treatments; empty for control/placebo.")
    text: str = Field(default="", description="The stimulus shown to respondents. Empty for a true control.")
    produced_by: ProducedBy

    @model_validator(mode="after")
    def _shape(self) -> "Arm":
        if self.arm_type == "control":
            if self.text.strip():
                raise ValueError("a control arm must have empty text (true control); use arm_type='placebo' for a neutral text")
            if self.idea_id:
                raise ValueError("a control arm has no idea_id")
        else:
            if not self.text.strip():
                raise ValueError(f"a {self.arm_type} arm needs text")
        if self.arm_type == "treatment" and not self.idea_id:
            raise ValueError("a treatment arm needs idea_id")
        return self

    @property
    def words(self) -> int:
        return word_count(self.text)


# ------------------------------------------------------------- frozen before step 5


class PreregArm(Contract):
    arm_id: str = Field(pattern=ID_PATTERN)
    role: Literal["best", "worst", "control", "placebo", "other"]
    predicted_effect: Literal["toward_goal", "away_from_goal", "none"] = Field(
        description="Prediction for this arm versus control, relative to the study goal."
    )
    ethics_override: str | None = Field(
        default=None,
        description="Required justification if any reviewer raised an ethics concern about this arm and it is run anyway.",
    )


class Preregistration(Contract):
    """Frozen before any silicon response exists. Responses cite its hash; editing it later breaks the hash."""

    prereg_id: str = Field(pattern=ID_PATTERN)
    study_id: str = Field(pattern=ID_PATTERN)
    created_at: datetime
    arms: list[PreregArm] = Field(min_length=2)
    control_arm_id: str = Field(pattern=ID_PATTERN)
    design: Literal["within", "between"] = Field(
        description="within = every persona answers in every arm (independent calls); between = each persona gets one arm."
    )
    primary_test: Literal["welch", "paired"]
    alpha: float = Field(default=0.05, gt=0, lt=1)
    correction: Literal["none", "holm", "bonferroni"] = "holm"
    respondent_models: list[str] = Field(min_length=1)
    n_personas: int = Field(ge=2)
    replicates: int = Field(default=1, ge=1, description="Independent answers per persona x arm x model.")
    outcome_frame_hash: str = Field(
        description="Hash of the outcome prompt with persona and stimulus blocks removed (zeus.frame.frame_hash). Must be equal for every arm."
    )
    selection_rule: str = Field(description="How arms were picked from the reviews, in words.")
    hypotheses: list[str] = Field(default_factory=list)
    produced_by: ProducedBy = Field(default_factory=lambda: ProducedBy(kind="code"))

    @model_validator(mode="after")
    def _arms(self) -> "Preregistration":
        ids = [a.arm_id for a in self.arms]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate arm_id in preregistration")
        controls = [a for a in self.arms if a.role == "control"]
        if [a.arm_id for a in controls] != [self.control_arm_id]:
            raise ValueError("exactly one arm must have role='control' and it must be control_arm_id")
        if self.primary_test == "paired" and self.design != "within":
            raise ValueError("a paired test needs design='within'")
        return self

    def content_hash(self) -> str:
        """Hash of everything except ``meta``. Responses and analyses must cite this."""
        d = self.model_dump(mode="json", exclude={"meta"})
        return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]


# --------------------------------------------------------------------------- step 5


class Persona(Contract):
    persona_id: str = Field(pattern=ID_PATTERN)
    attributes: dict[str, Any] = Field(description="E.g. age, gender, party. Values: str / number / null.")
    source: str = Field(description="Where the persona came from, e.g. 'census_raking_2024' or 'manual'.")
    weight: float = Field(default=1.0, gt=0)


class SiliconResponse(Contract):
    """Step 5: one simulated respondent's answer to the outcome question in one arm."""

    response_id: str = Field(pattern=ID_PATTERN)
    study_id: str = Field(pattern=ID_PATTERN)
    prereg_hash: str = Field(description="Preregistration.content_hash() at the time of the run.")
    arm_id: str = Field(pattern=ID_PATTERN)
    persona_id: str = Field(pattern=ID_PATTERN)
    respondent_model: str
    replicate: int = Field(default=0, ge=0)
    call_id: str = Field(description="The calls.jsonl record of this answer.")
    persona_block: str = Field(description="Exact persona text inserted into the prompt ('' if none).")
    stimulus_block: str = Field(description="Exact stimulus text inserted into the prompt, incl. any lead-in ('' for control).")
    raw_text: str | None
    status: Literal["ok", "recovered", "failed"]
    value: int | None = Field(description="Option code, or null if parsing failed. Never imputed.")
    parse_method: str | None = None
    error: str | None = None

    @model_validator(mode="after")
    def _value_status(self) -> "SiliconResponse":
        if self.status == "failed" and self.value is not None:
            raise ValueError("status='failed' must have value=null (never impute)")
        if self.status != "failed" and self.value is None:
            raise ValueError(f"status='{self.status}' needs a value")
        return self


# --------------------------------------------------------------------------- step 6


class Comparison(Contract):
    arm_id: str = Field(pattern=ID_PATTERN)
    control_arm_id: str = Field(pattern=ID_PATTERN)
    respondent_model: str | None = Field(default=None, description="null = pooled over respondent models.")
    test: Literal["welch", "paired"]
    n_arm: int = Field(ge=0)
    n_control: int = Field(ge=0)
    mean_arm: float | None
    mean_control: float | None
    diff: float | None = Field(description="mean_arm - mean_control, on the option-code scale.")
    effect_toward_goal: float | None = Field(description="diff signed so that positive = moved the DV in the goal direction.")
    se: float | None
    t: float | None
    df: float | None
    p: float | None
    p_adjusted: float | None
    ci_low: float | None
    ci_high: float | None
    cohen_d: float | None


class CorrelationResult(Contract):
    x: str = Field(description="E.g. 'treatment_review_overall'.")
    y: str = Field(description="E.g. 'effect_toward_goal'.")
    method: Literal["pearson", "spearman"]
    n: int
    r: float | None
    p: float | None


class AnalysisResult(Contract):
    analysis_id: str = Field(pattern=ID_PATTERN)
    study_id: str = Field(pattern=ID_PATTERN)
    prereg_hash: str
    comparisons: list[Comparison]
    excluded: dict[str, int] = Field(
        default_factory=dict, description="Counts left out of the means: {'failed': n, 'nonsubstantive': n}."
    )
    correlations: list[CorrelationResult] = Field(default_factory=list)
    produced_by: ProducedBy = Field(default_factory=lambda: ProducedBy(kind="code"))


# --------------------------------------------------------------------- steps 7 and 9


class Paper(Contract):
    paper_id: str = Field(pattern=ID_PATTERN)
    study_id: str = Field(pattern=ID_PATTERN)
    analysis_id: str = Field(pattern=ID_PATTERN)
    title: str
    abstract: str
    body_markdown: str
    claim_ids: list[str] = Field(default_factory=list, description="Claims (claims.jsonl) the paper asserts.")
    produced_by: ProducedBy


ClaimStatus = Literal["exploratory", "supported", "not_supported", "replication_requested", "contradicted"]


class Claim(Contract):
    """Step 9 knowledge-base entry. Machine-checkable: status must follow from the cited numbers.

    Lesson from the AI-Scientist audit: free-text summaries promoted sub-noise gains to
    'replicated winners'. Here a claim's status is checked against the analysis it cites.
    """

    claim_id: str = Field(pattern=ID_PATTERN)
    study_id: str = Field(pattern=ID_PATTERN)
    analysis_id: str = Field(pattern=ID_PATTERN)
    arm_id: str = Field(pattern=ID_PATTERN)
    respondent_model: str | None = None
    evidence_type: Literal["silicon", "human"]
    statement: str
    effect_toward_goal: float | None
    p_adjusted: float | None
    status: ClaimStatus
    produced_by: ProducedBy


# --------------------------------------------------------------------------- calls


class LLMCall(Contract):
    """One model call, success or failure. Written by zeus.llm.LLMClient (or any equivalent logger)."""

    call_id: str = Field(pattern=ID_PATTERN)
    timestamp: datetime
    stage: str = Field(description="E.g. 'ideas', 'idea_review', 'treatments', 'silicon', 'paper'.")
    model_alias: str
    model_id: str
    provider: str
    params: dict[str, Any] = Field(default_factory=dict, description="temperature, max_tokens, seed, ... (never credentials)")
    messages: list[dict[str, Any]]
    response_text: str | None
    reasoning_text: str | None = None
    finish_reason: str | None = None
    usage: dict[str, Any] = Field(default_factory=dict)
    latency_s: float | None = None
    status: Literal["ok", "error"]
    error: str | None = None
    attempts: int = Field(default=1, ge=1)
    replicate: int = Field(default=0, ge=0)
    cache_key: str | None = None
    prompt_id: str | None = None
    prompt_hash: str | None = None

    @model_validator(mode="after")
    def _status(self) -> "LLMCall":
        if self.status == "ok" and self.response_text is None:
            raise ValueError("status='ok' needs response_text")
        if self.status == "error" and not self.error:
            raise ValueError("status='error' needs error")
        return self


class Manifest(Contract):
    run_id: str = Field(pattern=ID_PATTERN)
    study_id: str = Field(pattern=ID_PATTERN)
    contract_version: str = CONTRACT_VERSION
    created_at: datetime
    zeus_version: str | None = None
    git_commit: str | None = None
    description: str = ""
    team: str | None = None
