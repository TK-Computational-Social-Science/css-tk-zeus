"""Arm parity: the outcome prompt must be identical in every arm except for the stimulus.

A silicon answer's prompt = frame + persona block + stimulus block. Remove the two recorded
blocks from the logged messages and what is left (the "frame": instructions, question,
options, answer format) must hash identically for every response in the study.

This catches the classic bug where the control prompt offers "not sure" but the treatment
prompt does not, or the question wording drifts between arms.
"""

from __future__ import annotations

import hashlib
import re
from typing import Any

_WS = re.compile(r"\s+")


def messages_text(messages: list[dict[str, Any]]) -> str:
    parts = []
    for m in messages:
        content = m.get("content", "")
        if isinstance(content, list):
            content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
        parts.append(f"[{m.get('role', '?')}]\n{content}")
    return "\n".join(parts)


def normalize_ws(text: str) -> str:
    return _WS.sub(" ", text).strip()


def frame_text(messages: list[dict[str, Any]], persona_block: str, stimulus_block: str) -> str:
    """Messages with the persona and stimulus blocks removed (first occurrence each), whitespace-normalized."""
    text = messages_text(messages)
    for block in (stimulus_block, persona_block):
        if block:
            if block not in text:
                raise ValueError("block not found verbatim in the prompt")
            text = text.replace(block, "", 1)
    return normalize_ws(text)


def frame_hash(messages: list[dict[str, Any]], persona_block: str = "", stimulus_block: str = "") -> str:
    return hashlib.sha256(frame_text(messages, persona_block, stimulus_block).encode()).hexdigest()[:16]
