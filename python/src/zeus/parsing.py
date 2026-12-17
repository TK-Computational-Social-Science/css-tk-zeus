"""Turning model text into data. Never guesses: unreadable answers come back as failed."""
from __future__ import annotations

import json
import re

_THINK = re.compile(r"<think>.*?</think>", re.S | re.I)


def extract_json(text: str | None):
    """The first JSON object in a text (also inside ```json fences). None if there is none."""
    if not text:
        return None
    text = _THINK.sub("", text)
    start = text.find("{")
    while start != -1:
        depth, in_str, esc = 0, False, False
        for i in range(start, len(text)):
            c = text[i]
            if in_str:
                if esc:
                    esc = False
                elif c == "\\":
                    esc = True
                elif c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except json.JSONDecodeError:
                        break
        start = text.find("{", start + 1)
    return None


def parse_answer(text: str | None, options: list[str]) -> int | None:
    """Answer code 1..k from a respondent's reply, or None if it is not clear."""
    if not text:
        return None
    t = _THINK.sub("", text).strip()
    k = len(options)
    obj = extract_json(t)
    if isinstance(obj, dict) and "answer" in obj:
        try:
            v = int(obj["answer"])
            return v if 1 <= v <= k else None
        except (TypeError, ValueError):
            return None
    nums = {int(x) for x in re.findall(r"(?<!\d)(?<!\d\.)\d+(?!\d)(?!\.\d)", t)}
    if len(nums) == 1:
        v = nums.pop()
        return v if 1 <= v <= k else None
    if not nums:
        low = t.lower().strip(" .\"'")
        for i, o in enumerate(options):
            if low == o.lower():
                return i + 1
    return None


def as_bool(x) -> bool:
    if isinstance(x, bool):
        return x
    return str(x).strip().lower() in {"true", "yes", "1", "y"}    # as R's as_bool()


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")
