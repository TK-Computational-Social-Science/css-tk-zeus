"""Shared helpers: settings from the environment, key files, rate gates, small text helpers.

Port of the shared parts of R/semantic_scholar_lit_review.R (read_key_file, .rate_gate) and R/llm.R.
The R workflow keeps one process per step and forks for parallel work; here parallel work runs in
threads of one process, so a rate gate is a lock and a time stamp in memory.
"""
from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


def offline() -> bool:
    return env("OFFLINE") == "1"


def mock() -> bool:
    return env("LLM_MOCK") == "1"


def read_key_file(path) -> str:
    """The first line that is not empty and not a # comment ('' if the file is missing)."""
    p = Path(path)
    if not p.is_file():
        return ""
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    return ""


def key(file_name: str, env_name: str, folder=".") -> str:
    """A key from the workflow's own key file (.key, .openalex_key, .core_key) in `folder`, else from the
    environment (S2_API_KEY, OPENALEX_API_KEY, CORE_API_KEY, the names of Zeus's .env). EXAMPLE- placeholders
    count as no key."""
    k = read_key_file(Path(folder) / file_name) or env(env_name)
    return "" if k.startswith("EXAMPLE-") else k


_gates: dict[str, tuple[threading.Lock, list]] = {}
_gates_lock = threading.Lock()


def rate_gate(name: str, interval: float = 0.5) -> None:
    """At most one call every `interval` seconds to service `name`, across all threads of the run."""
    with _gates_lock:
        lock, last = _gates.setdefault(name, (threading.Lock(), [0.0]))
    with lock:
        wait = interval - (time.time() - last[0])
        if wait > 0:
            time.sleep(wait)
        last[0] = time.time()


def first(*xs):
    """R's %||% over several values: the first that is not None."""
    for x in xs:
        if x is not None:
            return x
    return None


def na(x) -> bool:
    """R's is.na for a scalar: None, NaN or pandas NA."""
    if x is None:
        return True
    try:
        return x != x                     # NaN
    except Exception:                     # noqa: BLE001  pandas NA raises on bool()
        return True


def s(x) -> str:
    """A value as text, '' for NA."""
    return "" if na(x) else str(x)


def squash(x: str) -> str:
    return re.sub(r"\s+", " ", x or "").strip()


def message(*parts) -> None:
    print("".join(str(p) for p in parts), flush=True)
