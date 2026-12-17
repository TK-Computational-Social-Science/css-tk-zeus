"""Reading the study file, the model list, .env files and prompt files."""
from __future__ import annotations

import os
import re
from importlib import resources
from pathlib import Path
from typing import Any

import yaml

PACKAGE_DIR = Path(str(resources.files("zeus")))

# The topics a run can start from by name: start_run("affective_polarization").
# Each one is a folder in examples/ (copied into the package by tools/sync_prompts.py) with a
# study.yaml and, optionally, a literature_review.md for the idea-generation prompt.
TOPICS = ("phoneless_schools", "affective_polarization", "prejudice_immigrants")
LITERATURE_FILE = "literature_review.md"
DV_LIT_REVIEW_FILE = "literature_review_dependent_variable.md"
DEFAULT_LITERATURE_STUDY = "affective_polarization"
DEFAULT_LITERATURE_SOURCE = PACKAGE_DIR / "studies" / DEFAULT_LITERATURE_STUDY / DV_LIT_REVIEW_FILE
DEFAULT_LITERATURE_REVISION = "f40f237219be5effa3f676fbb2e74936f4194a5b"
DEFAULT_LITERATURE_URL = (
    "https://github.com/TK-Computational-Social-Science/css-tk-zeus/"
    f"blob/{DEFAULT_LITERATURE_REVISION}/literature_review_affective_polarization.md"
)
NO_LITERATURE = "(No literature summary is available for this study.)"


def resolve_study(study: Any) -> Any:
    """A topic name -> the study file of that topic; a path or a dict is returned unchanged."""
    if isinstance(study, (str, Path)) and str(study) in TOPICS:
        return PACKAGE_DIR / "studies" / str(study) / "study.yaml"
    if isinstance(study, str) and not study.lower().endswith((".yaml", ".yml")) and not Path(study).exists():
        raise ValueError(f"unknown topic {study!r}: choose one of {', '.join(TOPICS)}, "
                         "or give the path of a study file")
    return study


def find_literature(study: Any) -> Path | None:
    """The literature_review.md next to a study file (topic or path), if there is one."""
    if isinstance(study, dict):
        return None
    p = Path(resolve_study(study)).parent / LITERATURE_FILE
    return p if p.exists() else None


def _as_bool(x: Any) -> bool:
    if isinstance(x, bool):
        return x
    return str(x).strip().lower() in {"yes", "true", "1", "y"}


def load_study(path_or_dict: str | Path | dict) -> dict:
    """Read and check a study file (YAML). Returns a plain dict with defaults filled in."""
    if isinstance(path_or_dict, dict):
        s = dict(path_or_dict)
    else:
        with open(path_or_dict, encoding="utf-8") as f:
            s = yaml.safe_load(f)
    missing = [k for k in ("study_id", "dv_name", "survey_question", "response_options",
                           "concept_definition", "goal") if not s.get(k)]
    if missing:
        raise ValueError(f"study file is missing: {', '.join(missing)}")
    if str(s["goal"]).lower() not in {"increase", "decrease"}:
        raise ValueError("goal must be 'increase' or 'decrease'")
    s["goal"] = str(s["goal"]).lower()
    opts = s["response_options"]
    if len(opts) < 2:
        raise ValueError("response_options needs at least two options")
    s["response_options"] = [str(o) for o in opts]
    s["reverse_coded"] = _as_bool(s.get("reverse_coded", False))
    tw = s.get("treatment_words", [80, 120])
    s["treatment_words"] = [int(tw[0]), int(tw[1])]
    s.setdefault("persona", {})
    s["persona"] = {"id_column": "id", "weight_column": "weight", "format": "list",
                    "columns": None, "questions": {}, **(s["persona"] or {})}
    return s


def goal_sign(study: dict) -> int:
    """+1 if a higher answer code means moving toward the goal, else -1."""
    higher_is_more = not study["reverse_coded"]
    return 1 if higher_is_more == (study["goal"] == "increase") else -1


def load_models(path: str | Path | None = None) -> dict:
    """Model list: the given file, else ./models.yaml, else the copy shipped with the package."""
    for p in [path, "models.yaml", PACKAGE_DIR / "models.yaml"]:
        if p and Path(p).exists():
            with open(p, encoding="utf-8") as f:
                return yaml.safe_load(f)
    raise FileNotFoundError("no models.yaml found")


def load_dotenv(path: str | Path = ".env") -> None:
    """Read KEY=VALUE lines into the environment (existing variables win)."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if v and k not in os.environ:
            os.environ[k] = v


def read_prompt(name: str, prompts_dir: str | Path | None = None) -> tuple[str, str]:
    """Return (system, user) templates of a prompt file."""
    d = Path(prompts_dir) if prompts_dir else PACKAGE_DIR / "prompts"
    text = (d / f"{name}.txt").read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.match(r"=== SYSTEM ===\n(.*?)\n=== USER ===\n(.*)\Z", text, re.S)
    if not m:
        raise ValueError(f"{name}.txt must have a '=== SYSTEM ===' and a '=== USER ===' part")
    return m.group(1).strip("\n"), m.group(2).strip("\n")


def fill(template: str, **values: Any) -> str:
    """Replace {{name}}; an unknown name is an error, so typos fail loudly."""
    def sub(m: re.Match) -> str:
        key = m.group(1)
        if key not in values:
            raise KeyError(f"prompt needs {{{{{key}}}}} but it was not given")
        return str(values[key])
    return re.sub(r"\{\{(\w+)\}\}", sub, template)


def study_block(study: dict) -> str:
    opts = "; ".join(f"{i + 1} = {o}" for i, o in enumerate(study["response_options"]))
    return (f"You are studying {study['dv_name']}.\n"
            f"Definition: {study['concept_definition']}\n"
            f"Outcome question: {study['survey_question']}\n"
            f"Response options: {opts}")
