"""Prompt assembly, conservative JSON recovery, and simplified review validation."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


SCORE_AXES = (
    "theoretical_grounding",
    "methodology",
    "logical_consistency",
)
CONFIDENCE_ELEMENTS = (
    "theoretical_grounding",
    "methodology",
    "logical_consistency",
    "ethical_compliance",
    "decision",
)
VALID_DECISIONS = ("keep", "reject")


def load_prompt_pair(system_path: str | Path, user_path: str | Path) -> Tuple[str, str]:
    """Load system and user prompt templates."""
    return (
        Path(system_path).read_text(encoding="utf-8"),
        Path(user_path).read_text(encoding="utf-8"),
    )


def format_idea_body(idea: Dict[str, Any]) -> str:
    """Render idea fields from the Zeus ideas.csv structure."""
    parts: List[str] = []
    if idea.get("intuition"):
        parts.append(f"Intuition:\n{idea['intuition']}")
    if idea.get("mechanism"):
        parts.append(f"Mechanism:\n{idea['mechanism']}")
    if idea.get("description"):
        parts.append(f"Description:\n{idea['description']}")
    if idea.get("predicted_direction"):
        parts.append(f"Predicted Direction:\n{idea['predicted_direction']}")
    return "\n\n".join(parts).strip() or "(empty)"


def build_idea_prompts(
    system_template: str,
    user_template: str,
    idea: Dict[str, Any],
    *,
    literature_review: Optional[str] = None,
) -> Tuple[str, str]:
    """Assemble (system_prompt, user_prompt) for one idea."""
    lit_text = (literature_review or "").strip() or "None provided."
    user_prompt = (
        user_template.replace("{{LITERATURE_REVIEW}}", lit_text)
        .replace("{{IDEA_ID}}", str(idea.get("idea_id", "")))
        .replace("{{IDEA_TITLE}}", str(idea.get("title") or "(untitled)"))
        .replace("{{IDEA_BODY}}", format_idea_body(idea))
    )
    return system_template, user_prompt


def extract_think_blocks(text: str) -> Tuple[str, Optional[str]]:
    """Separate <think>...</think> blocks from final response text if present."""
    if not text:
        return "", None
    traces = re.findall(r"<think>(.*?)</think>", text, flags=re.DOTALL)
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    trace = "\n\n---\n\n".join(t.strip() for t in traces if t.strip()) if traces else None
    return cleaned, trace


def _escape_raw_newlines_in_strings(s: str) -> str:
    out: List[str] = []
    in_str = False
    escaped = False
    for ch in s:
        if escaped:
            out.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_str:
            out.append(ch)
            escaped = True
            continue
        if ch == '"':
            in_str = not in_str
            out.append(ch)
            continue
        if in_str and ch == "\n":
            out.append("\\n")
        elif in_str and ch == "\r":
            out.append("\\r")
        elif in_str and ch == "\t":
            out.append("\\t")
        else:
            out.append(ch)
    return "".join(out)


def parse_llm_json_robust(text: Any) -> Optional[Dict[str, Any]]:
    """Parse LLM JSON output conservatively without corrupting valid escaped strings."""
    if isinstance(text, dict):
        return text
    if not isinstance(text, str) or not text.strip():
        return None

    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    cleaned = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        if isinstance(parsed, str):
            parsed2 = json.loads(parsed)
            if isinstance(parsed2, dict):
                return parsed2
    except Exception:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    candidate = cleaned[start : end + 1] if (start != -1 and end != -1 and end > start) else cleaned

    for attempt in (
        candidate,
        re.sub(r",\s*([}\]])", r"\1", candidate.replace("\\'", "'")),
        _escape_raw_newlines_in_strings(re.sub(r",\s*([}\]])", r"\1", candidate.replace("\\'", "'"))),
    ):
        try:
            parsed = json.loads(attempt)
            if isinstance(parsed, dict):
                return parsed
        except Exception:
            continue

    return None


def _parse_int_1_to_5(val: Any) -> Optional[int]:
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        return None
    ival = int(round(val))
    return ival if 1 <= ival <= 5 else None


def _parse_bool(val: Any) -> Optional[bool]:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        s = val.strip().lower()
        if s in {"true", "yes", "1", "pass", "compliant"}:
            return True
        if s in {"false", "no", "0", "fail", "non_compliant", "non-compliant"}:
            return False
    return None


def normalize_decision(val: Any) -> Optional[str]:
    if not isinstance(val, str):
        return None
    s = re.sub(r"[\s\-]+", "_", val.strip().lower())
    if s in VALID_DECISIONS:
        return s
    if s in {"accept", "retain", "keep_idea"} or "keep" in s or "accept" in s:
        return "keep"
    if s in {"drop", "discard", "reject_idea"} or "reject" in s or "drop" in s:
        return "reject"
    return None


def _normalize_text(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, list):
        return " | ".join(str(x).strip() for x in val if str(x).strip())
    return str(val).strip()


def validate_review(parsed: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate the simplified review JSON and compute mean_score."""
    if not isinstance(parsed, dict):
        return {
            "schema_valid": False,
            "validation_errors": ["Response could not be parsed as a JSON object."],
            "normalized_review": None,
            "mean_score": None,
        }

    errors: List[str] = []

    strengths = _normalize_text(parsed.get("strengths"))
    weaknesses = _normalize_text(parsed.get("weaknesses"))
    if not strengths:
        errors.append("Missing 'strengths'.")
    if not weaknesses:
        errors.append("Missing 'weaknesses'.")

    scores: Dict[str, int] = {}
    for axis in SCORE_AXES:
        ival = _parse_int_1_to_5(parsed.get(axis))
        if ival is None:
            errors.append(f"Invalid or missing 1-5 score for '{axis}': {parsed.get(axis)!r}")
        else:
            scores[axis] = ival

    ethical = _parse_bool(parsed.get("ethical_compliance"))
    if ethical is None:
        errors.append(f"Invalid or missing boolean 'ethical_compliance': {parsed.get('ethical_compliance')!r}")

    decision = normalize_decision(parsed.get("decision"))
    if decision is None:
        errors.append(f"Invalid or missing 'decision': {parsed.get('decision')!r}")

    raw_conf = parsed.get("confidence")
    clean_conf: Dict[str, int] = {}
    if not isinstance(raw_conf, dict):
        errors.append("Missing or non-object 'confidence' field.")
    else:
        for elem in CONFIDENCE_ELEMENTS:
            cval = _parse_int_1_to_5(raw_conf.get(elem))
            if cval is None:
                errors.append(f"Invalid or missing 1-5 confidence for '{elem}': {raw_conf.get(elem)!r}")
            else:
                clean_conf[elem] = cval

    mean_score = (
        round(sum(scores[a] for a in SCORE_AXES) / len(SCORE_AXES), 4)
        if len(scores) == len(SCORE_AXES)
        else None
    )

    normalized = {
        "strengths": strengths,
        "weaknesses": weaknesses,
        **{a: scores.get(a) for a in SCORE_AXES},
        "ethical_compliance": ethical,
        "decision": decision,
        "confidence": clean_conf,
    }

    return {
        "schema_valid": len(errors) == 0,
        "validation_errors": errors,
        "normalized_review": normalized,
        "mean_score": mean_score,
    }
