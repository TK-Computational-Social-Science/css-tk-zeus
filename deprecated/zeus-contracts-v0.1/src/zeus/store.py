"""Run directory: crash-safe JSONL/JSON storage with contract checks on write.

    run = Run.create(study, root="runs")          # runs/<study_id>-<timestamp>/
    run.append("ideas.jsonl", idea)               # validated, appended, fsync'd
    ideas = run.read("ideas.jsonl")               # -> list[Idea]
    run.write("preregistration.json", prereg)     # refuses to change it once responses exist

JSONL append + fsync per record (from noosphere): an interrupted run keeps every finished
record, and a half-written last line is skipped on read and repaired before the next append.
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from pydantic import BaseModel

from . import __version__
from .contracts import RUN_FILES, Manifest, StudySpec

_LOCKS: dict[Path, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def _lock_for(path: Path) -> threading.Lock:
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(path.resolve(), threading.Lock())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def git_commit(cwd: str | Path | None = None) -> str | None:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=cwd, capture_output=True, text=True, timeout=5
        )
        return out.stdout.strip() or None
    except Exception:
        return None


def read_jsonl(path: str | Path) -> tuple[list[dict[str, Any]], list[int]]:
    """Records plus the line numbers that were not valid JSON (e.g. a crash mid-write)."""
    path = Path(path)
    records, bad = [], []
    if not path.exists():
        return records, bad
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                bad.append(i)
                continue
            if isinstance(obj, dict):
                records.append(obj)
            else:
                bad.append(i)
    return records, bad


def append_jsonl(path: str | Path, records: Iterable[dict[str, Any]]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock_for(path):
        _repair_trailing_newline(path)
        with open(path, "a", encoding="utf-8") as f:
            for rec in records:
                f.write(json.dumps(rec, ensure_ascii=False, default=str, allow_nan=False) + "\n")
            f.flush()
            os.fsync(f.fileno())


def _repair_trailing_newline(path: Path) -> None:
    if path.exists() and path.stat().st_size > 0:
        with open(path, "rb+") as f:
            f.seek(-1, os.SEEK_END)
            if f.read(1) != b"\n":
                f.write(b"\n")


class FrozenArtifactError(RuntimeError):
    pass


class Run:
    """A run directory. Every stage reads its inputs from here and writes its outputs here."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.is_dir():
            raise FileNotFoundError(f"run directory {self.path} does not exist")

    # ------------------------------------------------------------------ create/open

    @classmethod
    def create(
        cls,
        study: StudySpec,
        root: str | Path = "runs",
        *,
        run_id: str | None = None,
        description: str = "",
        team: str | None = None,
    ) -> "Run":
        run_id = run_id or f"{study.study_id}-{utcnow().strftime('%Y%m%dT%H%M%SZ')}"
        path = Path(root) / run_id
        path.mkdir(parents=True, exist_ok=False)
        run = cls(path)
        manifest = Manifest(
            run_id=run_id,
            study_id=study.study_id,
            created_at=utcnow(),
            zeus_version=__version__,
            git_commit=git_commit(Path.cwd()),
            description=description,
            team=team,
        )
        run.write("manifest.json", manifest)
        run.write("study.json", study)
        return run

    @classmethod
    def open(cls, path: str | Path) -> "Run":
        return cls(path)

    # ------------------------------------------------------------------------- io

    def file(self, name: str) -> Path:
        if name not in RUN_FILES:
            raise KeyError(f"{name!r} is not a contract file. Known: {sorted(RUN_FILES)}")
        return self.path / name

    def exists(self, name: str) -> bool:
        return self.file(name).exists()

    def _check_type(self, name: str, obj: BaseModel) -> None:
        spec = RUN_FILES[name]
        if not isinstance(obj, spec.model):
            raise TypeError(f"{name} holds {spec.model.__name__}, got {type(obj).__name__}")
        if spec.review_target and getattr(obj, "target_type", None) != spec.review_target:
            raise ValueError(f"{name} holds reviews with target_type={spec.review_target!r}")

    def append(self, name: str, records: BaseModel | Iterable[BaseModel]) -> None:
        spec = RUN_FILES[name]
        if not spec.many:
            raise TypeError(f"{name} is a single JSON object; use write()")
        recs = [records] if isinstance(records, BaseModel) else list(records)
        for r in recs:
            self._check_type(name, r)
            r.__class__.model_validate(r.model_dump())  # re-validate (catches post-construction edits)
        append_jsonl(self.file(name), (r.model_dump(mode="json") for r in recs))

    def write(self, name: str, obj: BaseModel, *, overwrite: bool = False) -> None:
        spec = RUN_FILES[name]
        if spec.many:
            raise TypeError(f"{name} is JSONL; use append()")
        self._check_type(name, obj)
        path = self.file(name)
        if name == "preregistration.json" and path.exists() and self.exists("responses.jsonl"):
            raise FrozenArtifactError("preregistration.json is frozen: responses already cite it. Start a new run.")
        if path.exists() and not overwrite and name not in ("manifest.json",):
            raise FileExistsError(f"{path} exists; pass overwrite=True to replace it")
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(obj.model_dump(mode="json"), indent=2, ensure_ascii=False, allow_nan=False) + "\n")
        os.replace(tmp, path)

    def read(self, name: str) -> Any:
        """Parsed, validated contents: a list for JSONL files, one object (or None) for JSON files."""
        spec = RUN_FILES[name]
        path = self.file(name)
        if spec.many:
            records, _ = read_jsonl(path)
            return [spec.model.model_validate(r) for r in records]
        if not path.exists():
            return None
        return spec.model.model_validate_json(path.read_text())

    @property
    def study(self) -> StudySpec:
        study = self.read("study.json")
        if study is None:
            raise FileNotFoundError(f"{self.path}/study.json missing")
        return study

    def __repr__(self) -> str:
        return f"Run({str(self.path)!r})"
