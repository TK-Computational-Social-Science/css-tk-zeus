"""Stage contracts and the run-directory layout.

``RUN_FILES`` is the single source of truth for which file holds which artifact. A run
directory may contain any subset; the validator checks what is there and what each file
requires upstream.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel

from .artifacts import (
    AnalysisResult,
    Arm,
    Claim,
    Comparison,
    CorrelationResult,
    Idea,
    LLMCall,
    Manifest,
    Paper,
    Persona,
    PreregArm,
    Preregistration,
    ResponseOption,
    Review,
    SiliconResponse,
    StudySpec,
    WordRange,
)
from .common import CONTRACT_VERSION, Contract, ProducedBy, Score, word_count


@dataclass(frozen=True)
class RunFile:
    name: str  # file name inside the run directory
    model: type[BaseModel]
    many: bool  # JSONL (many records) or JSON (one object)
    id_field: str
    step: str
    review_target: str | None = None  # for review files: the target_type they must hold


RUN_FILES: dict[str, RunFile] = {
    f.name: f
    for f in [
        RunFile("manifest.json", Manifest, False, "run_id", "-"),
        RunFile("study.json", StudySpec, False, "study_id", "0"),
        RunFile("calls.jsonl", LLMCall, True, "call_id", "all"),
        RunFile("ideas.jsonl", Idea, True, "idea_id", "1"),
        RunFile("idea_reviews.jsonl", Review, True, "review_id", "2", review_target="idea"),
        RunFile("arms.jsonl", Arm, True, "arm_id", "3"),
        RunFile("treatment_reviews.jsonl", Review, True, "review_id", "4", review_target="treatment"),
        RunFile("preregistration.json", Preregistration, False, "prereg_id", "4->5"),
        RunFile("personas.jsonl", Persona, True, "persona_id", "5"),
        RunFile("responses.jsonl", SiliconResponse, True, "response_id", "5"),
        RunFile("analysis.json", AnalysisResult, False, "analysis_id", "6"),
        RunFile("papers.jsonl", Paper, True, "paper_id", "7"),
        RunFile("paper_reviews.jsonl", Review, True, "review_id", "8", review_target="paper"),
        RunFile("claims.jsonl", Claim, True, "claim_id", "9"),
    ]
}


def export_json_schemas(out_dir: str | Path) -> list[Path]:
    """Write one JSON Schema per run file (for R's jsonvalidate, JS, or any other language)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    written = []
    for f in RUN_FILES.values():
        schema = f.model.model_json_schema()
        schema["$id"] = f"zeus/{CONTRACT_VERSION}/{f.name}.schema.json"
        schema["description"] = (
            f"Zeus contract {CONTRACT_VERSION}, file '{f.name}' "
            f"({'one JSON object per line' if f.many else 'one JSON object'}). "
            + (schema.get("description") or "")
        ).strip()
        path = out / f"{f.name}.schema.json"
        path.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n")
        written.append(path)
    return written


__all__ = [
    "AnalysisResult",
    "Arm",
    "CONTRACT_VERSION",
    "Claim",
    "Comparison",
    "Contract",
    "CorrelationResult",
    "Idea",
    "LLMCall",
    "Manifest",
    "Paper",
    "Persona",
    "PreregArm",
    "Preregistration",
    "ProducedBy",
    "RUN_FILES",
    "ResponseOption",
    "Review",
    "RunFile",
    "Score",
    "SiliconResponse",
    "StudySpec",
    "WordRange",
    "export_json_schemas",
    "word_count",
]
