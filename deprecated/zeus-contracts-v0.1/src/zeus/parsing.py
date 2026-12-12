"""Raw model text -> JSON object or a validated survey answer. Adapted from noosphere.normalization.

The rule that matters: **never invent a value.** Ambiguous, out-of-range or missing answers
come back as ``failed`` with a reason, and the analysis counts them as excluded.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Literal

from .contracts import StudySpec

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)
ANSWER_KEYS = ("answer", "choice", "option", "response", "selected_option")


def strip_reasoning(text: str) -> tuple[str, str | None]:
    """Remove ``<think>...</think>`` blocks. Returns (text, error-if-unterminated)."""
    text = _THINK_RE.sub("", text or "")
    lower = text.lower()
    if "<think>" in lower:
        return text[: lower.index("<think>")].strip(), "unterminated <think> block"
    if "</think>" in lower:
        text = text[lower.rindex("</think>") + len("</think>") :]
    return text.strip(), None


def _json_candidates(text: str) -> list[str]:
    """Fenced blocks first, then every balanced top-level {...} substring."""
    cands = [m.strip() for m in _FENCE_RE.findall(text)]
    depth, start, in_str, esc = 0, None, False, False
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"' and depth > 0:
            in_str = True
        elif ch == "{":
            if depth == 0:
                start = i
            depth += 1
        elif ch == "}" and depth > 0:
            depth -= 1
            if depth == 0 and start is not None:
                cands.append(text[start : i + 1])
    return cands


def _repair(s: str) -> str:
    s = re.sub(r",\s*([}\]])", r"\1", s)  # trailing commas
    s = re.sub(r"\bTrue\b", "true", s)
    s = re.sub(r"\bFalse\b", "false", s)
    s = re.sub(r"\bNone\b", "null", s)
    s = re.sub(r"([{,]\s*)([A-Za-z_][A-Za-z0-9_ ]*?)(\s*:)", lambda m: f'{m.group(1)}"{m.group(2)}"{m.group(3)}', s)
    return s


def parse_json_object(text: str) -> tuple[dict[str, Any] | None, str]:
    """First JSON object found in the text. Returns (object, method: json | json_repaired | none)."""
    body, _ = strip_reasoning(text)
    for cand in _json_candidates(body):
        for method, s in (("json", cand), ("json_repaired", _repair(cand))):
            try:
                obj = json.loads(s, strict=False)
            except json.JSONDecodeError:
                continue
            if isinstance(obj, dict):
                return obj, method
    return None, "none"


@dataclass
class ParsedAnswer:
    status: Literal["ok", "recovered", "failed"]
    value: int | None = None
    method: str = "none"
    error: str | None = None


def _to_code(v: Any, study: StudySpec) -> int | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)) and float(v).is_integer() and int(v) in study.codes:
        return int(v)
    if isinstance(v, str):
        s = v.strip().strip(".").lower()
        if re.fullmatch(r"\d+", s) and int(s) in study.codes:
            return int(s)
        m = re.match(r"^(\d+)\s*[.):-]", s)
        if m and int(m.group(1)) in study.codes:
            return int(m.group(1))
        exact = [o.code for o in study.response_options if o.label.strip().lower() == s]
        if len(exact) == 1:
            return exact[0]
    return None


def parse_answer(text: str | None, study: StudySpec, *, finish_reason: str | None = None) -> ParsedAnswer:
    """Survey answer -> option code. JSON ``{"answer": <code>}`` is ``ok``; unambiguous prose is ``recovered``."""
    trunc = " (truncated: max_tokens reached)" if finish_reason == "length" else ""
    if not text or not text.strip():
        return ParsedAnswer("failed", error="empty response" + trunc)
    body, think_err = strip_reasoning(text)
    if not body:
        return ParsedAnswer("failed", error=(think_err or "empty after removing reasoning") + trunc)

    obj, method = parse_json_object(body)
    if obj is not None:
        key = next((k for k in ANSWER_KEYS if k in obj), None)
        if key is None:
            return ParsedAnswer("failed", method=method, error=f"JSON has no answer key: {sorted(obj)}")
        code = _to_code(obj[key], study)
        if code is None:
            return ParsedAnswer("failed", method=method, error=f"invalid answer {obj[key]!r}; valid codes {study.codes}")
        return ParsedAnswer("ok", code, method)

    codes = {int(x) for x in re.findall(r"\b(?:answer|option|choice)\b\W{0,5}(\d+)", body, re.I) if int(x) in study.codes}
    if len(codes) == 1:
        return ParsedAnswer("recovered", codes.pop(), "regex_answer")
    if re.fullmatch(r"\s*\d+\s*\.?\s*", body) and int(re.sub(r"\D", "", body)) in study.codes:
        return ParsedAnswer("recovered", int(re.sub(r"\D", "", body)), "bare_number")
    bare = body.strip().strip(".!\"' ").lower()
    exact = [o.code for o in study.response_options if o.label.strip().lower() == bare]
    if len(exact) == 1:
        return ParsedAnswer("recovered", exact[0], "label_exact")
    hits = [
        o
        for o in study.response_options
        if len(o.label.split()) >= 2 and re.search(r"\b" + re.escape(o.label) + r"\b", body, re.I)
    ]
    hits = [o for o in hits if not any(o is not p and o.label.lower() in p.label.lower() for p in hits)]
    if len(hits) == 1:
        return ParsedAnswer("recovered", hits[0].code, "label_match")
    err = "ambiguous: several options mentioned" if len(hits) > 1 or len(codes) > 1 else "no JSON and no unambiguous answer"
    return ParsedAnswer("failed", error=err + trunc)
