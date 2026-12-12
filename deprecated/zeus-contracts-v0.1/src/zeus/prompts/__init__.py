"""Versioned prompt templates (pattern from noosphere): every call records prompt id + content hash.

Templates are YAML files with ``id``, ``system``, ``user`` (``$placeholders``) and a
``description``. Never edit a template that has been used in a run: copy it to ``_v2``.
Teams can keep their own templates in any directory and pass it as ``extra_dirs``.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from string import Template
from typing import Any

import yaml

TEMPLATES_DIR = Path(__file__).parent / "templates"


@dataclass(frozen=True)
class PromptTemplate:
    id: str
    system: str
    user: str
    description: str = ""

    @property
    def hash(self) -> str:
        return hashlib.sha256((self.system + "\x00" + self.user).encode()).hexdigest()[:12]

    def render(self, **variables: Any) -> list[dict[str, str]]:
        """Fill ``$placeholders``; a missing variable raises KeyError (no silent blanks)."""
        msgs = []
        system = Template(self.system).substitute(variables).strip()
        if system:
            msgs.append({"role": "system", "content": system})
        msgs.append({"role": "user", "content": Template(self.user).substitute(variables).strip()})
        return msgs


@lru_cache(maxsize=None)
def _load(path: Path) -> PromptTemplate:
    d = yaml.safe_load(path.read_text())
    return PromptTemplate(id=d["id"], system=d.get("system", ""), user=d["user"], description=(d.get("description") or "").strip())


def get_prompt(prompt_id: str, extra_dirs: list[str | Path] | None = None) -> PromptTemplate:
    for directory in [*(Path(p) for p in extra_dirs or []), TEMPLATES_DIR]:
        path = directory / f"{prompt_id}.yaml"
        if path.exists():
            return _load(path.resolve())
    raise KeyError(f"Unknown prompt {prompt_id!r}. Available: {list_prompts()}")


def list_prompts() -> list[str]:
    return sorted(p.stem for p in TEMPLATES_DIR.glob("*.yaml"))


__all__ = ["PromptTemplate", "get_prompt", "list_prompts"]
