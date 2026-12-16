"""A run = one study = one folder. Every step reads and writes plain CSV files in it."""
from __future__ import annotations

import datetime as _dt
import json
import threading
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd
import yaml

import shutil

from .config import LITERATURE_FILE, find_literature, load_dotenv, load_models, load_study, resolve_study


class Run:
    """The run folder plus the settings the steps need (study, models, prompts, call budget)."""

    def __init__(self, dir: str | Path, study: dict, models: dict, prompts_dir=None,
                 max_calls: int | None = None, workers: int = 8):
        self.dir = Path(dir)
        self.study = study
        self.models = models
        self.prompts_dir = prompts_dir
        self.max_calls = max_calls
        self.workers = workers
        self.new_calls = 0
        self.lock = threading.Lock()
        self.cache: dict[str, dict] = {}
        log = self.dir / "calls.jsonl"
        if log.exists():
            for line in log.read_text(encoding="utf-8").splitlines():
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue          # a line cut off by a crash
                if rec.get("status") == "ok":
                    self.cache[rec["cache_key"]] = rec

    def __repr__(self) -> str:
        return f"Run({str(self.dir)!r}, study={self.study['study_id']!r})"

    def path(self, name: str) -> Path:
        return self.dir / name

    def read(self, name: str) -> pd.DataFrame:
        """A table of the run; empty if the step has not run yet."""
        p = self.path(name)
        if not p.exists() or p.stat().st_size == 0:
            return pd.DataFrame()
        return pd.read_csv(p, keep_default_na=True, na_values=[""], dtype={"call_id": str})

    def write(self, name: str, df: pd.DataFrame) -> pd.DataFrame:
        path = self.path(name)
        with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            temp = Path(handle.name)
        try:
            df.to_csv(temp, index=False)
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
        return df

    def add(self, name: str, new: pd.DataFrame, key: list[str]) -> pd.DataFrame:
        """Append rows; a row with the same key replaces the old one."""
        old = self.read(name)
        both = pd.concat([old, new], ignore_index=True) if len(old) else new
        both = both.drop_duplicates(subset=key, keep="last")
        return self.write(name, both)


def start_run(study, root: str | Path = "runs", run_id: str | None = None, models=None,
              prompts_dir=None, max_calls: int | None = None, workers: int = 8,
              env_file: str | Path = ".env", literature: str | Path | None = None) -> Run:
    """Create a new run folder from a topic name (see zeus.config.TOPICS), a study file or a dict.

    literature: a literature summary file for the idea-generation prompt. Default: the
    literature_review.md next to the study file, if there is one. It is copied into the run folder."""
    load_dotenv(env_file)
    lit = Path(literature) if literature else find_literature(study)
    s = load_study(resolve_study(study))
    run_id = run_id or f"{s['study_id']}_{_dt.datetime.now().strftime('%Y%m%d-%H%M%S')}"
    d = Path(root) / run_id
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "study.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(s, f, sort_keys=False, allow_unicode=True)
    if lit is not None:
        shutil.copyfile(lit, d / LITERATURE_FILE)
    m = models if isinstance(models, dict) else load_models(models)
    return Run(d, s, m, prompts_dir, max_calls, workers)


def open_run(dir: str | Path, models=None, prompts_dir=None, max_calls: int | None = None,
             workers: int = 8, env_file: str | Path = ".env") -> Run:
    """Continue an existing run (also one started from R). Logged calls are reused for free."""
    load_dotenv(env_file)
    d = Path(dir)
    s = load_study(d / "study.yaml")
    m = models if isinstance(models, dict) else load_models(models)
    return Run(d, s, m, prompts_dir, max_calls, workers)
