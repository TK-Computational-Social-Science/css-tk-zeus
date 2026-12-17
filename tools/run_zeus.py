"""Run the Python Zeus pipeline from a YAML config. Run from the repo root for .env."""
from argparse import ArgumentParser
from datetime import datetime
from pathlib import Path

import yaml

import zeus
from zeus.config import TOPICS
from zeus.llm import resolve_model


ROLES = ("generators", "reviewers", "respondents")
PATHS = ("population", "models", "prompts_dir", "literature", "root")
POSITIVE = ("max_calls", "workers", "n_ideas", "review_replicates", "top_k", "n_per_idea", "n_personas")
NONNEGATIVE = ("iterate_attempts", "idea_novelty_attempts", "seed")
REQUIRED = {"study", "population", "max_calls", *ROLES}
ALLOWED = REQUIRED | {*PATHS, *POSITIVE, *NONNEGATIVE, "idea_prompts", "design", "idea_grader", "grade_weight"}


def run_from_config(path: Path):
    source = path.read_bytes()
    settings = yaml.safe_load(source)
    if not isinstance(settings, dict) or not all(isinstance(key, str) for key in settings):
        raise ValueError("run config must be a YAML mapping with named settings")
    missing, unknown = REQUIRED - settings.keys(), settings.keys() - ALLOWED
    if missing:
        raise ValueError(f"missing settings: {', '.join(sorted(missing))}")
    if unknown:
        raise ValueError(f"unknown settings: {', '.join(sorted(unknown))}")

    for key in (*ROLES, "idea_prompts"):
        if key in settings:
            items = settings[key]
            if not isinstance(items, list) or not items or not all(isinstance(x, str) and x.strip() for x in items):
                raise ValueError(f"{key} must be a non-empty list of names")
    for key in (*POSITIVE, *NONNEGATIVE):
        minimum = int(key in POSITIVE)
        if key in settings and (type(settings[key]) is not int or settings[key] < minimum):
            raise ValueError(f"{key} must be an integer >= {minimum}")
    if settings.get("design", "within") not in ("within", "between"):
        raise ValueError("design must be 'within' or 'between'")
    if "idea_grader" in settings and not (isinstance(settings["idea_grader"], str) and settings["idea_grader"].strip()):
        raise ValueError("idea_grader must be a model name, e.g. tk-idea-grader")
    weight = settings.get("grade_weight", 0.5)
    if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not 0 <= weight <= 1:
        raise ValueError("grade_weight must be a number between 0 and 1")

    for key in ("study", *PATHS):
        if key not in settings:
            continue
        value = settings[key]
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"set {key} in {path.name} to a non-empty path or, for study, a built-in topic name")
        if key == "study" and value in TOPICS:
            continue
        resolved = (path.parent / Path(value).expanduser()).resolve()
        if key == "prompts_dir" and not resolved.is_dir():
            raise ValueError(f"{key} is not a directory: {resolved}")
        if key not in ("root", "prompts_dir") and not resolved.is_file():
            raise ValueError(f"{key} file not found: {resolved}")
        settings[key] = resolved

    population = zeus.load_population(settings.pop("population"))
    if len(population) < settings.get("n_personas", 600):
        raise ValueError(f"population has only {len(population)} rows; lower n_personas or use a larger file")
    models = zeus.load_models(settings.get("models"))
    for role in ROLES:
        for model in settings[role]:
            resolve_model(models, model)
    if settings.get("idea_grader") and settings["idea_grader"] != "mock":
        resolve_model(models, settings["idea_grader"])
    settings["models"] = models

    run_id = f"{path.stem}_{datetime.now():%Y%m%d-%H%M%S-%f}"
    start = {key: settings[key] for key in ("study", "root", "models", "prompts_dir", "literature", "workers", "max_calls")
             if key in settings}
    run = zeus.start_run(run_id=run_id, **start)
    run.path("run_config.yaml").write_bytes(source)
    return zeus.run_zeus(run_dir=run.dir, population=population, **settings)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path, help="YAML file with run settings")
    args = parser.parse_args()
    try:
        run_from_config(args.config.resolve())
    except (OSError, KeyError, ValueError, RuntimeError, yaml.YAMLError) as exc:
        parser.exit(1, f"Zeus: {exc}\n")


if __name__ == "__main__":
    main()
