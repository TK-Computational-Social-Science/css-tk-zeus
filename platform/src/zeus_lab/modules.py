"""Module tests: one pipeline stage rerun on its own, on a copy of a finished run (Zeus Lab's main use).

Everyone can run the whole pipeline from a terminal; what the platform adds is trying one module, say the
treatment writer with another model, on fixed inputs, and seeing what it did. A module test is a job of kind
`module`:

    {"kind": "module", "stage": "treatments", "source": "fixture:zeus_run" | "run:<run key>",
     "models": {"generators": ["sci-glm"]}, "budget": 50}

The worker copies the source run (`zeus-run --fork-from`, zeus.unified.fork_run), takes the source run's
settings with the chosen models, and runs `--through <stage>`. The stages before it replay from the copied
files and call cache; only the tested stage makes new model calls. The run page then shows those calls,
the stage's files and its contract checks.
"""
from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.engine import Engine

from . import store

REPO = Path(__file__).resolve().parents[3]
FIXTURES = REPO / "fixtures"

# The stages a module test can rerun, the settings that choose their models (zeus.unified.MODULE_ROLES),
# and what the page says about them.
MODULES = [
    {"stage": "ideas", "title": "Idea generation", "roles": ["generators"],
     "about": "New research ideas from the concept literature."},
    {"stage": "review", "title": "Idea review", "roles": ["reviewers", "pairwise_judges"],
     "about": "Evidence reviews, pairwise comparisons and the selection of ideas."},
    {"stage": "treatments", "title": "Treatment writing", "roles": ["generators"],
     "about": "Treatment and placebo texts for the selected ideas, their ethics check and the design."},
    {"stage": "reports", "title": "Report writing", "roles": ["report_model"],
     "about": "The registered-report draft (LaTeX) of each designed idea."},
    {"stage": "room", "title": "Room to move", "roles": ["respondents"], "population": True,
     "about": "Control answers of the first silicon respondents: is there room for an effect?"},
    {"stage": "responses", "title": "Silicon respondents", "roles": ["respondents"], "population": True,
     "about": "Every silicon respondent answers in every arm."},
]
BY_STAGE = {m["stage"]: m for m in MODULES}
# The files a stage writes, the first shown as a table on the result page (zeus.unified.STAGE_OUTPUTS).
OUTPUTS = {
    "ideas": ["ideas.parquet"],
    "review": ["selection_feedback.parquet", "idea_reviews.parquet", "pairwise_judgments.parquet",
               "idea_scores.parquet"],
    "treatments": ["treatments.parquet", "design.parquet", "treatment_reviews.parquet",
                   "treatment_ranking.parquet"],
    "reports": [],
    "room": ["room_check.parquet"],
    "responses": ["responses.parquet"],
}
ROLE_LABELS = {"generators": "Generator", "reviewers": "Reviewers", "pairwise_judges": "Pairwise judges",
               "report_model": "Report writer", "respondents": "Respondents"}
SINGLE = {"report_model"}                    # a single model name; the other roles take lists
STAGE_ORDER = ["setup", "concept", "ideas", "review", "treatments", "reports", "sample", "room", "responses",
               "analysis"]


class ModuleError(ValueError):
    pass


def _manifest(folder: Path) -> dict:
    try:
        return json.loads((folder / "manifest.json").read_text())
    except (OSError, ValueError):
        return {}


def sources(engine: Engine) -> list[dict]:
    """Run folders a module test can start from: the fixtures, then the platform's finished zeus-run runs."""
    out = []
    for folder in sorted(FIXTURES.glob("*/")):
        manifest = _manifest(folder)
        if manifest.get("stages") and (folder / "run_settings.json").is_file():
            out.append({"ref": f"fixture:{folder.name}", "label": f"fixture {folder.name} (mock)",
                        "folder": str(folder), "complete": _complete(manifest)})
    for run in store.list_runs(engine):
        folder = Path(run["folder"])
        if run.get("layout") != "zeus_run" or not (folder / "run_settings.json").is_file():
            continue
        manifest = _manifest(folder)
        if manifest.get("fork"):
            continue                          # a module test is not a good source: it stops at its stage
        out.append({"ref": f"run:{run['id']}", "label": f"run {run['run_id']} ({run.get('mode') or '?'})",
                    "folder": str(folder), "complete": _complete(manifest)})
    return out


def _complete(manifest: dict) -> list[str]:
    stages = manifest.get("stages") or {}
    return [name for name in STAGE_ORDER if stages.get(name) == "complete"]


def source_folder(engine: Engine, ref: str) -> Path:
    kind, _, name = (ref or "").partition(":")
    if kind == "fixture" and name and "/" not in name and name not in {".", ".."}:
        folder = FIXTURES / name
    elif kind == "run" and name:
        found = [r for r in store.list_runs(engine) if r["id"] == name]
        if not found:
            raise ModuleError(f"no run {name!r}")
        folder = Path(found[0]["folder"])
    else:
        raise ModuleError("choose a source run")
    if not (folder / "manifest.json").is_file():
        raise ModuleError(f"{ref} is not a zeus-run folder")
    return folder


def module_spec(engine: Engine, stage: str, source: str, models: dict, budget) -> dict:
    """A module job's spec, checked as far as the page can check it (zeus-run checks the rest)."""
    module = BY_STAGE.get(stage)
    if module is None:
        raise ModuleError(f"choose a module: {', '.join(BY_STAGE)}")
    folder = source_folder(engine, source)
    manifest = _manifest(folder)
    earlier = STAGE_ORDER[:STAGE_ORDER.index(stage)]
    missing = [name for name in earlier if (manifest.get("stages") or {}).get(name) != "complete"]
    if missing:
        raise ModuleError(f"the source has not completed {', '.join(missing)}, which {module['title'].lower()} "
                          "reads; choose another source")
    settings = json.loads((folder / "run_settings.json").read_text())
    if module.get("population") and not settings.get("population"):
        raise ModuleError(f"{module['title']} needs a run with a silicon sample (a population)")
    chosen = {}
    for role in module["roles"]:
        value = models.get(role)
        names = [value] if isinstance(value, str) else list(value or [])
        names = [n.strip() for n in names if n and n.strip()]
        if names:
            chosen[role] = names[0] if role in SINGLE else names
    try:
        budget = int(budget or 50)
    except (TypeError, ValueError):
        raise ModuleError("the call budget must be a whole number") from None
    if not 1 <= budget <= 5000:
        raise ModuleError("the call budget must be between 1 and 5000")
    return {"kind": "module", "stage": stage, "source": source, "models": chosen, "budget": budget}


def module_config(engine: Engine, spec: dict, runs_root: Path, job_id: str) -> tuple[dict, Path]:
    """zeus-run settings of a module job and the folder it forks from: the source run's own settings with
    the chosen models, written under the worker's runs folder, the budget on top of the copied calls."""
    folder = source_folder(engine, spec["source"])
    config = json.loads((folder / "run_settings.json").read_text())
    for key, value in list(config.items()):              # fixtures write <repo> and <fixtures> for their paths
        if isinstance(value, str) and ("<repo>" in value or "<fixtures>" in value):
            value = value.replace("<repo>", str(REPO)).replace("<fixtures>", str(FIXTURES))
            if key == "env_file" and not Path(value).exists():
                config.pop(key)
                continue
            config[key] = value
    config.update(spec.get("models") or {})
    copied = sum(1 for line in (folder / "calls.jsonl").read_text().splitlines() if line.strip()) \
        if (folder / "calls.jsonl").is_file() else 0
    config["max_calls"] = copied + int(spec.get("budget") or 50)
    config["root"] = str(runs_root)
    config["run_id"] = f"module-{spec['stage']}-{job_id}"
    return config, folder


def fork_summary(folder: Path) -> dict | None:
    """What a module test did: its stage and source, and the model calls it made itself (the calls after the
    copied ones), for the run page."""
    manifest = _manifest(folder)
    fork = manifest.get("fork")
    if not fork:
        return None
    calls = []
    path = folder / "calls.jsonl"
    if path.is_file():
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        for line in lines[fork.get("source_calls", 0):]:
            try:
                record = json.loads(line)
            except ValueError:
                continue
            output = record.get("output")
            if output is not None and not isinstance(output, str):
                output = json.dumps(output, ensure_ascii=False)
            calls.append({"call_id": record.get("call_id"), "stage": record.get("stage"),
                          "model": record.get("model"), "status": record.get("status") or
                          ("error" if record.get("error") else "ok"), "error": record.get("error"),
                          "latency_s": record.get("latency_s"),
                          "tokens": (record.get("prompt_tokens") or 0) + (record.get("completion_tokens") or 0),
                          "excerpt": (output or "")[:400]})
    models = sorted({c["model"] for c in calls if c["model"]})
    groups = {}
    for c in calls:
        g = groups.setdefault((c["stage"], c["model"]), {"stage": c["stage"], "model": c["model"], "calls": 0,
                                                         "failed": 0, "seconds": 0.0, "tokens": 0})
        g["calls"] += 1
        g["failed"] += c["status"] != "ok"
        g["seconds"] += c["latency_s"] or 0
        g["tokens"] += c["tokens"]
    module = BY_STAGE.get(fork["stage"], {"title": fork["stage"]})
    return {"stage": fork["stage"], "title": module["title"], "source_run": fork.get("source_run"),
            "copied_calls": fork.get("source_calls", 0), "new_calls": calls, "models": models,
            "groups": list(groups.values()),
            "status": (manifest.get("stages") or {}).get(fork["stage"], "pending"),
            "error": manifest.get("last_error")}


def outputs(folder: Path, stage: str) -> list[str]:
    """The files the tested stage wrote, relative to the run folder."""
    found = [name for name in OUTPUTS.get(stage, []) if (folder / name).is_file()]
    if stage == "reports" and (folder / "reports").is_dir():
        found += sorted(str(p.relative_to(folder)) for p in (folder / "reports").rglob("*") if p.is_file())
    return found
