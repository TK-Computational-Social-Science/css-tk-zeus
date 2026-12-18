"""Prompt assembly, conservative JSON recovery, and simplified review validation."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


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
N_POINTS = 2                                   # strengths and weaknesses asked for per idea (see validate_review)
POINT_WORDS, POINT_WORDS_TOL = 20, 3           # words asked for per point; outside +-TOL is a format warning
SEVERITIES = ("fatal", "major", "minor")


def _normalize_severity(val: Any) -> Optional[str]:
    s = str(val or "").strip().lower()
    return next((x for x in SEVERITIES if s.startswith(x)), None)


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


def format_comparison_block(comparison_papers: Sequence[Dict[str, Any]]) -> str:
    """Format neighbor reference papers (title + abstract) inside <comparison_papers>."""
    blocks: List[str] = []
    for ref in comparison_papers:
        rid = str(ref.get("ref_id") or ref.get("arxiv_id") or ref.get("idea_id") or "").strip()
        title = str(ref.get("title") or "(untitled)").strip()
        abstract = str(ref.get("abstract") or "").strip() or "(abstract not provided)"
        meta_parts = []
        if ref.get("list"):
            meta_parts.append(f"source={ref['list']}")
        if ref.get("rank"):
            meta_parts.append(f"rank={ref['rank']}")
        meta_str = f" ({', '.join(meta_parts)})" if meta_parts else ""
        blocks.append(f"[ref_id={rid}] Title: {title}{meta_str}\nAbstract:\n{abstract}")
    return "\n\n---\n\n".join(blocks)


def build_idea_prompts(
    system_template: str,
    user_template: str,
    idea: Dict[str, Any],
    *,
    theoretical_context: Optional[str] = None,
    comparison_papers: Optional[Sequence[Dict[str, Any]]] = None,
) -> Tuple[str, str]:
    """Assemble (system_prompt, user_prompt) for one idea."""
    ctx_text = (theoretical_context or "").strip() or "None provided."
    refs = list(comparison_papers or [])

    if refs:
        cmp_headline = " and compare its relative strengths and weaknesses against the reference paper abstracts in <comparison_papers>"
        cmp_section = (
            "\n<comparison_papers>\n"
            "Compare the target idea against EACH reference paper abstract below. For every paper, "
            "produce a structured JSON object with:\n"
            "- \"compared_to_title\": exact title of the reference paper,\n"
            "- \"compared_to_id\": exact ref_id (arxiv_id) from <comparison_papers>,\n"
            "- \"strengths\": a JSON list of 1-3 concise, standalone statements explaining concrete ways "
            "the target idea is stronger than or advances beyond this paper (e.g., causal isolation, "
            "novel mechanism, lower cost/simpler deployment, or gap filled),\n"
            "- \"weaknesses\": a JSON list of 1-3 concise, standalone statements explaining concrete ways "
            "the target idea is weaker than, confounded compared to, or overlapped by this paper.\n"
            "Do NOT prefix list items with '+' or '-' signs, and do NOT collapse multiple points into one string.\n\n"
            f"{format_comparison_block(refs)}\n"
            "</comparison_papers>\n"
        )
        cmp_json_field = (
            '  "comparisons": [\n'
            '    {\n'
            '      "compared_to_title": "exact title of that reference paper",\n'
            '      "compared_to_id": "exact ref_id (e.g. arxiv_id) from <comparison_papers>",\n'
            '      "strengths": [\n'
            '        "Concrete strength point 1 relative to this paper.",\n'
            '        "Concrete strength point 2 relative to this paper (if applicable)."\n'
            '      ],\n'
            '      "weaknesses": [\n'
            '        "Concrete weakness or overlap point 1 relative to this paper.",\n'
            '        "Concrete weakness or overlap point 2 relative to this paper (if applicable)."\n'
            '      ]\n'
            '    }\n'
            '  ],\n'
        )
    else:
        cmp_headline = ""
        cmp_section = ""
        cmp_json_field = ""

    user_prompt = (
        user_template.replace("{{COMPARISON_HEADLINE}}", cmp_headline)
        .replace("{{THEORETICAL_CONTEXT}}", ctx_text)
        .replace("{{COMPARISON_SECTION}}", cmp_section)
        .replace("{{COMPARISONS_JSON_FIELD}}", cmp_json_field)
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


def _strip_bullet_prefix(text: str) -> str:
    return re.sub(r"^(?:\*\*\s*[+\-]\s*\*\*|[+\-•*])\s+", "", text.strip()).strip()


def _normalize_point_list(val: Any) -> List[str]:
    """Normalize comparative strengths/weaknesses into a clean list of standalone strings."""
    if val is None:
        return []
    if isinstance(val, list):
        out: List[str] = []
        for item in val:
            s = _strip_bullet_prefix(str(item)) if item is not None else ""
            if s:
                out.append(s)
        return out
    raw = str(val).strip()
    if not raw:
        return []
    parts = [raw]
    if "\n" in raw:
        parts = raw.splitlines()
    elif " | " in raw:
        parts = raw.split(" | ")
    return [cleaned for p in parts if (cleaned := _strip_bullet_prefix(p))]


def validate_review(
    parsed: Optional[Dict[str, Any]],
    *,
    expected_ref_ids: Optional[Sequence[str]] = None,
) -> Dict[str, Any]:
    """Validate the simplified review JSON (plus optional comparisons) and compute mean_score."""
    if not isinstance(parsed, dict):
        return {
            "schema_valid": False,
            "validation_errors": ["Response could not be parsed as a JSON object."],
            "normalized_review": None,
            "mean_score": None,
        }

    errors: List[str] = []

    # PRELIMINARY RUN (2026-12-17, Yujin): strengths/weaknesses came back as one paragraph each, in a different
    # shape for every idea: "(1) ... (2) ...", "...; ...", or plain sentences, 62-172 words, with severity labels
    # ("FATAL FLAW (Methodology):", "Minor notes:") inside the text. The pairwise BT stage has to show every idea
    # with the same number of points of the same length, so it split these paragraphs with regular expressions,
    # which broke on unforeseen labels (a "Minor notes:" label reached the judges for the two top-ranked ideas).
    # Fix: the prompt now asks for JSON lists of exactly 3 points each, most important first, and the severity of
    # each weakness in a separate "weakness_severity" list. They are kept as lists below (strength_points,
    # weakness_points, weakness_severity). "strengths"/"weaknesses" stay as before (points joined with " | ") so
    # reviews.csv, report.md and older readers do not change. A different number of points is NOT an error (no
    # re-ask is spent on it); it is listed in format_warnings. Old paragraph answers are still accepted.
    # PRELIMINARY RUN (2026-12-18, Yujin): 3 + 3 points of 17-30 words each gave the BT judges uneven amounts of
    # text per idea and per side, and the overall ranking matched intended quality less well than with 2 + 2 points
    # (.42 vs .64 over the 9 good test ideas). Cutting the points to one length afterwards would cut most of them
    # mid-sentence, often losing the key clause. Fix: the prompt asks for EXACTLY 2 + 2 points of EXACTLY 20 words
    # each (examples rewritten to match); a point outside 20 +- 3 words is a format warning, not a re-ask.
    strength_points = _normalize_point_list(parsed.get("strengths"))
    weakness_points = _normalize_point_list(parsed.get("weaknesses"))
    strengths = " | ".join(strength_points)
    weaknesses = " | ".join(weakness_points)
    if not strengths:
        errors.append("Missing 'strengths'.")
    if not weaknesses:
        errors.append("Missing 'weaknesses'.")
    format_warnings: List[str] = []
    is_list = isinstance(parsed.get("strengths"), list) and isinstance(parsed.get("weaknesses"), list)
    if not is_list:
        format_warnings.append("strengths/weaknesses given as text, not as JSON lists")
    elif (len(strength_points), len(weakness_points)) != (N_POINTS, N_POINTS):
        format_warnings.append(f"{len(strength_points)} strength(s) / {len(weakness_points)} weakness(es), "
                               f"asked for {N_POINTS} each")
    off = [len(p.split()) for p in strength_points + weakness_points
           if is_list and abs(len(p.split()) - POINT_WORDS) > POINT_WORDS_TOL]
    if off:
        format_warnings.append(f"{len(off)} point(s) not about {POINT_WORDS} words ({', '.join(map(str, off))} words)")
    raw_sev = parsed.get("weakness_severity")
    sev_list = raw_sev if isinstance(raw_sev, list) else []
    weakness_severity = [_normalize_severity(x) for x in sev_list[: len(weakness_points)]]
    weakness_severity += [None] * (len(weakness_points) - len(weakness_severity))
    if is_list and (len(sev_list) != len(weakness_points) or None in weakness_severity):
        format_warnings.append("weakness_severity missing or not one of fatal/major/minor for every weakness")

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

    clean_comparisons: List[Dict[str, Any]] = []
    raw_comps = parsed.get("comparisons")
    expected_ids = [str(r).strip() for r in (expected_ref_ids or []) if str(r).strip()]
    if expected_ids:
        if not isinstance(raw_comps, list) or not raw_comps:
            errors.append("Missing or empty 'comparisons' list.")
        else:
            seen_refs = set()
            for item in raw_comps:
                if not isinstance(item, dict):
                    continue
                cid = str(item.get("compared_to_id") or "").strip()
                ctitle = str(item.get("compared_to_title") or "").strip()
                cstr = _normalize_point_list(item.get("strengths"))
                cweak = _normalize_point_list(item.get("weaknesses"))
                if not cid or not cstr or not cweak:
                    errors.append(f"Incomplete comparison item: {item!r}")
                    continue
                seen_refs.add(cid)
                clean_comparisons.append({
                    "compared_to_title": ctitle,
                    "compared_to_id": cid,
                    "strengths": cstr,
                    "weaknesses": cweak,
                })
            missing_refs = [rid for rid in expected_ids if rid not in seen_refs]
            if missing_refs:
                errors.append(f"Missing comparison entries for ref_id(s): {', '.join(missing_refs)}")
    elif isinstance(raw_comps, list):
        for item in raw_comps:
            if isinstance(item, dict):
                clean_comparisons.append({
                    "compared_to_title": str(item.get("compared_to_title") or "").strip(),
                    "compared_to_id": str(item.get("compared_to_id") or "").strip(),
                    "strengths": _normalize_point_list(item.get("strengths")),
                    "weaknesses": _normalize_point_list(item.get("weaknesses")),
                })

    mean_score = (
        round(sum(scores[a] for a in SCORE_AXES) / len(SCORE_AXES), 4)
        if len(scores) == len(SCORE_AXES)
        else None
    )

    normalized: Dict[str, Any] = {
        "strengths": strengths,
        "weaknesses": weaknesses,
        "strength_points": strength_points,
        "weakness_points": weakness_points,
        "weakness_severity": weakness_severity,
        "format_warnings": format_warnings,
        **{a: scores.get(a) for a in SCORE_AXES},
        "ethical_compliance": ethical,
        "decision": decision,
        "confidence": clean_conf,
    }
    if expected_ids or clean_comparisons:
        normalized["comparisons"] = clean_comparisons

    return {
        "schema_valid": len(errors) == 0,
        "validation_errors": errors,
        "normalized_review": normalized,
        "mean_score": mean_score,
    }
