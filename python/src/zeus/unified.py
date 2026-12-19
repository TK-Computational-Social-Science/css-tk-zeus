"""Run Zeus from study setup through registered-report drafts."""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

import pandas as pd
import yaml

from . import trace
from .artifacts import TABLES, UnifiedRun, digest, validate_handoffs, write_json, write_text
from .config import LITERATURE_FILE, PACKAGE_DIR, TOPICS, load_dotenv, load_models, load_study, resolve_study
from .idea_scoring.unified_review import Novelty, evidence_reviews, pairwise_reviews
from .literature import Literature, _line_count, workflow_files
from .llm import BudgetExceeded, chat, resolve_model
from .parsing import extract_json
from .progress import log, timestamp
from .report_writing import generate_report
from .plots import plot_results
from .population import load_population, sample_personas
from .run import start_run
from .stats import analyze
from .steps import (
    IDEA_ORIGINS, _base, _idea_row, _messages, _novel_mechanisms, generate_ideas, generate_treatments, idea_text,
    check_room, review_treatments, run_literature_review_dependent_variable, select_design, simulate_responses,
)

# The branch commits whose code this runner calls, as merged on balint-integration (steps 1.1-1.5
# of docs/integration/08_ROADMAP.md). Written into each run's manifest.json.
SOURCES = {
    "main": "17635400ebb0568f176e5e05a873c5986416c349",
    "idea-generation": "6085a4369b0c1cf633f7bba225423c9aa7a1958c",
    "ideas_review": "d2ddc18cb1e345bd514f2eb45bac582ae3d9dec1",
    "Yujin_branch": "3a9f471db067c168490c51f6ab1513d2f21b4dbe",
    "report-writing": "753e77fd00f3891c53d864187b30fc30a1c891e6",
    "michelle": "aed8145f4a4b8376c0be76514fc1de51964d1221",
    "balint/dienes-predictions": "ce476eaccd5166551588d1ba688d470a4880d8cf",
    "ricsi/contract-examples": "ba444964851c1e9525d023d2065697e57e5f0882",
}
STAGES = ("setup", "concept", "ideas", "review", "treatments", "reports",
          "sample", "room", "responses", "analysis")
# The silicon experiment (S9-S12, step 1.9), after the registered report is written: it runs only when
# the settings name a population file.
EXPERIMENT = STAGES[STAGES.index("reports") + 1:]
# Stage statuses that end a stage with a fault: its span gets status "error" and the run's last error.
STAGE_FAULTS = {"failed", "budget_exhausted"}
EXPERIMENT_DEFAULTS = {"n_personas": 600, "room_pilot": 50, "respondent_design": "within", "seed": 1}
DEFAULTS = {
    "mode": "mock", "n_ideas": 2, "batches": 1, "review_replicates": 1, "min_valid_reviews": 1,
    "iteration_rounds": 1, "eligible_target": 0, "top_k": 2, "n_per_idea": 2, "placebo": True,
    "max_calls": 100, "max_search_requests": 1500, "max_code": 150,
    "max_pair_judgments": 60, "pair_bootstrap": 30, "workers": 4,
    "idea_prompts": ["propose_mechanisms", "design_experiments"],
    "idea_novelty_attempts": 0, "structured_outputs": False,
}
PATHS = ("models", "prompts_dir", "env_file", "root", "novelty_index", "novelty_model", "literature_source",
         "population", "literature_memory_map")
MODEL_LISTS = ("generators", "reviewers", "pairwise_judges")
# The forensic audit after the last stage (zeus.audit.forensic). It reads the run and changes nothing in
# it, so it is left out of the fingerprint: switching it on does not make a finished run a different run.
AUDIT_SETTINGS = ("audit", "forensic_command")


def read_settings(path):
    path = Path(path).resolve()
    data = yaml.safe_load(path.read_text())
    if not isinstance(data, dict):
        raise ValueError("config must be a YAML mapping")
    return _settings(data, path.parent)


def _settings(data, base):
    allowed = {*DEFAULTS, *PATHS, *MODEL_LISTS, "study", "run_id", "report_model", "literature_backend",
               "literature_source_url", "literature_source_revision", "treatment_backend",
               "literature_tier", "literature_memory_map", "idea_sources", "respondents", *EXPERIMENT_DEFAULTS,
               *AUDIT_SETTINGS}
    unknown = data.keys() - allowed
    if unknown:
        raise ValueError(f"unknown run settings: {', '.join(map(str, unknown))}")
    config = {**DEFAULTS, **data}
    mode = config["mode"]
    if mode not in {"mock", "live"}:
        raise ValueError("mode must be mock or live")
    config.setdefault("study", "affective_polarization")
    config.setdefault("root", "runs")
    config.setdefault("env_file", Path.cwd() / ".env")
    config.setdefault("literature_backend", "fixture" if mode == "mock" else "r")
    if config["literature_backend"] not in ({"fixture", "r-mock", "python-mock", "provided"} if mode == "mock" else {"r", "python", "provided"}):
        raise ValueError("invalid literature backend for run mode")
    if config["literature_backend"] == "provided" and not config.get("literature_source"):
        raise ValueError("provided literature requires literature_source")
    if config.get("literature_tier", "fast") not in {"fast", "middle", "slow"}:
        raise ValueError("literature_tier must be fast, middle or slow")
    config.setdefault("treatment_backend", "python")
    if config["treatment_backend"] != "python":
        # The R bridge (r_treatments.py) was not merged: R is frozen (D6), and Python has the port.
        raise ValueError("treatment_backend must be python")
    for key in MODEL_LISTS:
        if mode == "mock":
            config.setdefault(key, ["mock-a"])
        values = config.get(key)
        if not isinstance(values, list) or not values or not all(isinstance(v, str) and v for v in values):
            raise ValueError(f"{key} must contain one or more model names")
        if len(set(values)) != len(values):
            raise ValueError(f"{key} contains duplicate model names")
    config.setdefault("report_model", config["generators"][0])
    if not isinstance(config["report_model"], str) or not config["report_model"].strip():
        raise ValueError("report_model must be a model name")
    for key, default in DEFAULTS.items():
        if type(default) is int:
            minimum = 0 if key in {"iteration_rounds", "eligible_target", "pair_bootstrap", "max_search_requests",
                                   "max_calls", "max_pair_judgments", "idea_novelty_attempts"} else 1
            if type(config[key]) is not int or config[key] < minimum:
                raise ValueError(f"{key} must be an integer >= {minimum}")
    if not isinstance(config["placebo"], bool):
        raise ValueError("placebo must be true or false")
    if not isinstance(config["structured_outputs"], bool):
        raise ValueError("structured_outputs must be true or false")
    if not isinstance(config.get("audit", False), bool):
        raise ValueError("audit must be true or false")
    if config.get("forensic_command") is not None and not (isinstance(config["forensic_command"], str)
                                                         and config["forensic_command"].strip()):
        raise ValueError("forensic_command must be a command line")
    if config["min_valid_reviews"] > len(config["reviewers"]) * config["review_replicates"]:
        raise ValueError("min_valid_reviews exceeds the number of scheduled reviews")
    prompts = config["idea_prompts"]
    if prompts is not None and (not isinstance(prompts, list) or not prompts
                                or not all(isinstance(name, str) and name.isidentifier() for name in prompts)
                                or len(set(prompts)) != len(prompts)):
        raise ValueError("idea_prompts must be null or a list of unique prompt names")
    if config["idea_novelty_attempts"] and "propose_mechanisms" not in (prompts or [])[:-1]:
        raise ValueError("idea novelty requires 'propose_mechanisms' before the final prompt")
    experiment = {"respondents", *EXPERIMENT_DEFAULTS} & config.keys()
    if config.get("population") is None and experiment:
        raise ValueError(f"{', '.join(sorted(experiment))} need population (the file the silicon sample is drawn from)")
    if config.get("population") is not None:
        for key, default in EXPERIMENT_DEFAULTS.items():
            config.setdefault(key, default)
        if mode == "mock":
            config.setdefault("respondents", ["mock-a"])
        values = config.get("respondents")
        if not isinstance(values, list) or not values or not all(isinstance(v, str) and v for v in values) \
                or len(set(values)) != len(values):
            raise ValueError("respondents must contain one or more different model names")
        for key in ("n_personas", "room_pilot", "seed"):
            if type(config[key]) is not int or config[key] < (0 if key == "seed" else 1):
                raise ValueError(f"{key} must be an integer >= {0 if key == 'seed' else 1}")
        if config["respondent_design"] not in ("within", "between"):
            raise ValueError("respondent_design must be within or between")
    for key in PATHS:
        if key in config:
            config[key] = str((base / Path(config[key]).expanduser()).resolve())
    study = config["study"]
    if isinstance(study, str) and study not in TOPICS:
        config["study"] = str((base / Path(study).expanduser()).resolve())
    return config


def _validate_study(path_or_topic):
    study = load_study(resolve_study(path_or_topic))
    for name in ("study_id", "dv_name", "concept_definition", "survey_question"):
        if not isinstance(study[name], str) or not study[name].strip():
            raise ValueError(f"study field {name} must be nonempty text")
    if any(not label.strip() for label in study["response_options"]):
        raise ValueError("response option labels must be nonempty")
    low, high = study["treatment_words"]
    if low < 1 or high < low:
        raise ValueError("treatment_words must contain increasing positive bounds")
    return study


# Module tests (Zeus Lab, phase 2): a copy of a finished run in which one stage and the stages after it
# are emptied, so that `--through <stage>` reruns only that stage. The stages before it replay from the copied
# files and the call cache. What each stage writes (tables are <name>.parquet, folders are removed whole):
STAGE_OUTPUTS = {
    "ideas": ["ideas"],
    "review": ["idea_reviews", "pairwise_judgments", "idea_scores", "selection_feedback"],
    "treatments": ["treatments", "treatment_reviews", "treatment_ranking", "design"],
    "reports": ["reports/"],
    "sample": ["personas"],
    "room": ["room_check"],
    "responses": ["responses"],
    "analysis": ["analysis", "arm_summary", "plots/"],
}
# The settings that choose the models of a stage: the ones a module test may change.
MODULE_ROLES = {
    "ideas": ["generators"],
    "review": ["reviewers", "pairwise_judges"],
    "treatments": ["generators"],
    "reports": ["report_model"],
    "room": ["respondents"],
    "responses": ["respondents"],
}
MANIFEST_BY_STAGE = {"review": ["review_round", "iteration_stop", "selected_ideas"], "reports": ["reports"],
                     "room": ["room_flags"]}


def fork_run(source, directory, stage):
    """Copy the run folder `source` to `directory` with `stage` and every later stage emptied. The next
    `zeus-run --through <stage>` in `directory` accepts the new settings (models, budget) once: the stages
    before `stage` keep their files and the evidence keeps its ids. Returns the number of copied model calls."""
    source, directory = Path(source), Path(directory)
    if stage not in STAGE_OUTPUTS:
        raise ValueError(f"stage {stage} cannot be tested on its own; choose one of {', '.join(STAGE_OUTPUTS)}")
    old = source / "manifest.json"
    if not old.is_file():
        raise ValueError(f"{source} is not a unified run folder (no manifest.json)")
    manifest = json.loads(old.read_text())
    earlier = STAGES[:STAGES.index(stage)]
    missing = [name for name in earlier if manifest.get("stages", {}).get(name) != "complete"]
    if missing:
        raise ValueError(f"{source.name} has not completed {', '.join(missing)}; it cannot feed {stage}")
    if directory.exists() and any(path.name != ".lock" for path in directory.iterdir()):
        raise ValueError(f"{directory} is not empty")
    shutil.copytree(source, directory, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".lock"))
    later = STAGES[STAGES.index(stage):]
    for name in later:
        for output in STAGE_OUTPUTS.get(name, []):
            path = directory / (output.rstrip("/") if output.endswith("/") else output + ".parquet")
            if path.is_dir():
                shutil.rmtree(path)
            elif path.exists():
                path.unlink()
        for key in MANIFEST_BY_STAGE.get(name, []):
            manifest.pop(key, None)
    if stage == "review":
        # Feedback-round ideas are written by the review stage.
        import pyarrow.compute as pc
        import pyarrow.parquet as pq
        ideas = pq.read_table(directory / "ideas.parquet")        # keeps the artifact schema
        pq.write_table(ideas.filter(pc.equal(ideas["round"], 0)), directory / "ideas.parquet")
    if "reports" in later:
        manifest["reports"] = {}                 # a new run starts with an empty mapping, too
    calls = _line_count(directory / "calls.jsonl")
    manifest["stages"] = {name: manifest["stages"][name] for name in earlier}
    manifest.pop("last_error", None)
    manifest["fork"] = dict(source_run=manifest["run_id"], stage=stage, source_fingerprint=manifest["fingerprint"],
                            source_calls=calls, sealed=False)
    manifest["run_id"] = directory.name
    write_json(directory / "manifest.json", manifest)
    return calls


def _source_fingerprint(config, study, models):
    prompts = Path(config.get("prompts_dir", PACKAGE_DIR / "prompts"))
    prompt_source = {p.name: p.read_text() for p in sorted(prompts.glob("*.txt"))}
    settings = {name: value for name, value in config.items()
                if name not in {"root", "run_id", "max_calls", "max_search_requests", "workers", "env_file",
                                *AUDIT_SETTINGS}}
    implementation = [
        *PACKAGE_DIR.glob("*.py"), *PACKAGE_DIR.glob("idea_scoring/**/*.py"),
        *PACKAGE_DIR.glob("idea_scoring/**/prompts/*.txt"), *PACKAGE_DIR.glob("templates/*.template"),
    ]
    code = {str(path.relative_to(PACKAGE_DIR)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(implementation)}
    if config["literature_backend"] in {"r", "r-mock"}:
        code.update({f"literature/{name}": hashlib.sha256(path.read_bytes()).hexdigest()
                     for name, path in workflow_files().items()})
    if config["literature_backend"] in {"python", "python-mock"}:
        code.update({f"litreview/{path.name}": hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in sorted((PACKAGE_DIR / "litreview").glob("*.py"))})
    providers = {
        provider.get("base_url_env"): os.getenv(provider["base_url_env"], "")
        for provider in models["providers"].values() if provider.get("base_url_env")
    }
    endpoints = [providers, os.getenv("ZEUS_LITERATURE_BASE_URL"), os.getenv("ZEUS_LITERATURE_MODEL")]
    source = config.get("literature_source")
    provided_hash = hashlib.sha256(Path(source).read_bytes()).hexdigest() if source else None
    population = config.get("population")
    population_hash = hashlib.sha256(Path(population).read_bytes()).hexdigest() if population else None
    indices = config.get("novelty_index")
    instrument = {}
    if indices:
        instrument = {
            name: hashlib.sha256(path.read_bytes()).hexdigest()
            for name in ("zeus_novelty.json", "anchors.json", "anchors_dir.npy", "anchors_placebo.npy")
            if (path := Path(indices) / name).is_file()
        }
    return digest([SOURCES, study, settings, models, prompt_source, code, endpoints, instrument, provided_hash,
                   population_hash])


def _new_idea(run, rnd, feedback, evidence, generator, novelty_attempts):
    parents = sorted(feedback, key=lambda row: (row["rank"] is None, row["rank"] or 0, row["idea_id"]))
    ideas = {row["idea_id"]: row for row in run.read("ideas").to_dict("records")}
    accepted, other = [], []
    for row in parents:
        text = f"{idea_text(ideas[row['idea_id']])}\nReview feedback: {row['feedback']}"
        detail = evidence[row["idea_id"]]
        text += f"\nLiterature coverage: {detail.record['status']}.\n"
        text += detail.summary(3)[:1500]
        (accepted if row["status"] == "eligible" else other).append(text)
    system, user = _messages(
        run, "idea_iteration", accepted_ideas="\n\n".join(accepted) or "No eligible ideas",
        rejected_ideas="\n\n".join(other) or "No rejected or pending ideas", **_base(run),
    )
    user["content"] += "\n\nConcept literature:\n" + run.path(LITERATURE_FILE).read_text(encoding="utf-8")
    user["content"] += "\n\nUse the labels Intuition:, Plan:, and Ideal outcome: in description."
    known = [row["mechanism"] for row in ideas.values()]
    for attempt in range(max(novelty_attempts, 1)):
        replicate = rnd if not novelty_attempts else (rnd - 1) * novelty_attempts + attempt
        with trace.agent(run, "iterator", model=generator, round=rnd,
                         reads=[{"entity": f"idea:{row['idea_id']}", "role": "feedback"} for row in parents]):
            result = chat(run, generator, [system, user], "unified_iteration", replicate=replicate,
                          hint={"goal": run.study["goal"], "words": run.study["treatment_words"]})
        response = extract_json(result["output"])
        if not isinstance(response, dict) or not all(
            isinstance(response.get(field), str) and response[field].strip()
            for field in ("title", "mechanism", "description", "predicted_direction")
        ) or response["predicted_direction"].strip().lower() not in ("increase", "decrease"):
            raise ValueError(f"iteration {rnd} did not return a complete idea; see call {result['call_id']}")
        if not novelty_attempts:
            break
        keep, notes = _novel_mechanisms(run, generator, [response["mechanism"]], known, replicate, None)
        if keep:
            break
        user["content"] += "\n\nAvoid these earlier rejected proposals:\n" + "\n".join(notes)
    else:
        return False
    parent = parents[0]
    row = _idea_row(response, f"{generator}_r{rnd}_1", rnd, generator, result["call_id"])
    row.update(parent_idea_id=parent["idea_id"], parent_revision=parent["revision"], revision=1)
    run.add("ideas", pd.DataFrame([row]), ["idea_id", "revision"])
    trace.link(run, result["call_id"], f"idea:{row['idea_id']}")
    return True


def _round_reviews(run, ideas, concept, evidence, novelty, config, rnd):
    log(f"[review] Round {rnd}: evidence reviews for {len(ideas)} idea(s)")
    reviews, scores, decisions = evidence_reviews(
        run, ideas, concept, evidence, config["reviewers"], config["review_replicates"], rnd,
        config["min_valid_reviews"],
    )
    log(f"[review] Round {rnd}: pairwise comparisons")
    observations, bt_scores = pairwise_reviews(
        run, ideas, config["pairwise_judges"], rnd, config["max_pair_judgments"], config["pair_bootstrap"],
    )
    log(f"[review] Round {rnd}: novelty scoring and selection")
    for name, rows in (
        ("idea_reviews", reviews), ("pairwise_judgments", observations),
        ("idea_scores", [*scores, *bt_scores, *novelty.scores(ideas, rnd, run.study["goal"])]),
        ("selection_feedback", decisions),
    ):
        run.add(name, pd.DataFrame(rows).reindex(columns=TABLES[name][0].names), list(TABLES[name][1]))
    return decisions


def _reports(run, config, selected, evidence, concept, manifest, save, show_files):
    designed = set(run.read("design")["idea_id"].dropna())
    for selected_idea in selected:
        iid = selected_idea["idea_id"]
        source = evidence[iid]
        provenance = dict(idea_id=iid, revision=selected_idea["revision"],
                          evidence_id=source.record["evidence_id"], evidence_status=source.record["status"],
                          concept_evidence_id=concept.record["evidence_id"])
        if iid in designed:
            log(f"[reports] Preparing report for {iid}")
            arms = run.read("design")
            arms = arms.loc[arms["idea_id"] == iid, "arm_id"].tolist() if len(arms) else []
            with trace.agent(run, "reporter", model=config["report_model"], group_key=f"idea:{iid}",
                             reads=[{"entity": f"idea:{iid}", "role": "subject"},
                                    {"entity": f"evidence:{source.record['evidence_id']}", "role": "context"},
                                    *({"entity": f"treatment:{a}", "role": "context"} for a in arms)]) as reporter:
                generate_report(
                    run, iid, config["report_model"], concept_literature=concept.summary(1),
                    output_id="idea-" + digest([iid, selected_idea["revision"]])[:20],
                    provenance=provenance,
                )
                reporter.produces(f"report:{iid}")
            provenance["status"] = "complete"
        else:
            provenance.update(status="missing_design", reason="No usable reviewed treatment arm")
            log(f"[reports] Skipping {iid}: no usable reviewed treatment arm")
        manifest["reports"][iid] = provenance
        save()
        show_files()


def _audit(run, config, manifest):
    """The forensic audit (settings `audit: true`), after the last stage. It never fails the run: when the
    toolkit cannot run, manifest["audit"] says why."""
    if not config.get("audit"):
        return
    from .audit import forensic
    log("[audit] Forensic checks (Forensic Metascience AI Toolkit)")
    try:
        manifest["audit"] = forensic.audit(run.dir, command=config.get("forensic_command"),
                                           update_manifest=False, tracer=trace.tracer(run))
        summary = manifest["audit"]
        log(f"[audit] {summary['checks']} checks, {summary['flagged']} flagged -> {forensic.FINDINGS_FILE}")
    except (forensic.ForensicUnavailable, forensic.LicenceLimit) as err:
        manifest["audit"] = {"status": "failed", "error": str(err)}
        log(f"[audit] not run: {err}")


def run_unified(study=None, *, through=None, **settings):
    """Run or replay the unified pipeline. A fixed run_id enables resume. `through` defaults to the
    last stage: "analysis" when the settings name a population, else "reports"."""
    if study is not None:
        settings["study"] = study
    return _execute(_settings(settings, Path.cwd()), through)


def _execute(config, through=None):
    through = through or ("analysis" if config.get("population") else "reports")
    if through not in STAGES:
        raise ValueError(f"unknown stage: {through}")
    if through in EXPERIMENT and not config.get("population"):
        raise ValueError(f"stage {through} needs population (the file the silicon sample is drawn from)")
    study = _validate_study(config["study"])
    load_dotenv(config["env_file"])
    models = load_models(config.get("models"))
    root = Path(config["root"])
    rid = config.get("run_id")
    if rid is None:
        from datetime import datetime
        rid = "zeus_" + datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    if not isinstance(rid, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", rid):
        raise ValueError("run_id must be a simple directory name")

    directory = root / rid
    # A module test may put a live model on a mock run's stage: the earlier stages only replay.
    forked = (directory / "manifest.json").is_file() and "fork" in json.loads((directory / "manifest.json").read_text())
    selected_models = {*config["generators"], *config["reviewers"],
                       *config["pairwise_judges"], config["report_model"], *config.get("respondents", [])}
    for name in selected_models:
        _, provider = resolve_model(models, name)
        if not forked and bool(provider.get("mock")) != (config["mode"] == "mock"):
            raise ValueError("mock and live provider settings cannot be mixed in a run")
    log(f"Run directory: {directory.resolve()}")
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError(f"another process is running Zeus in {directory}") from None
        return _locked_run(config, study, models, directory, through)


def _locked_run(config, study, models, directory, through):
    log("[setup] Starting")
    seen_files = {}

    def show_files():
        for path in sorted(directory.rglob('*')):
            if not path.is_file() or path.name in {'.lock', trace.SPANS_FILE} or any(
                part in {'.literature-work', 'evidence'} for part in path.relative_to(directory).parts
            ):
                continue
            stat = path.stat()
            signature = (stat.st_mtime_ns, stat.st_size)
            if seen_files.get(path) != signature:
                log(f"[file] {path}")
                seen_files[path] = signature

    # Existing artifacts on resume are only reported when they change.
    for path in directory.rglob('*'):
        if path.is_file():
            stat = path.stat()
            seen_files[path] = (stat.st_mtime_ns, stat.st_size)
    manifest_path = directory / "manifest.json"
    fingerprint = _source_fingerprint(config, study, models)
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text())
        fork = manifest.get("fork")
        if fork and not fork["sealed"]:
            # A module test takes the new settings once; its evidence keeps the source run's ids.
            manifest["literature_fingerprint"] = fork["source_fingerprint"]
            manifest["fingerprint"] = fingerprint
            fork["sealed"] = True
            write_json(manifest_path, manifest)
        if manifest["fingerprint"] != fingerprint:
            raise ValueError("run settings or study changed; use a new run_id")
    else:
        if any(path.name != ".lock" for path in directory.iterdir()):
            raise ValueError("run folder already contains data without a unified run manifest")
        manifest = dict(schema_version=1, study_id=study["study_id"], run_id=directory.name,
                        fingerprint=fingerprint, source_revisions=dict(SOURCES), stages={}, reports={})
        write_json(manifest_path, manifest)
    base = start_run(
        study, root=directory.parent, run_id=directory.name, models=models,
        prompts_dir=config.get("prompts_dir"), workers=config["workers"], max_calls=config["max_calls"],
        env_file=config["env_file"],
    )
    run = UnifiedRun(base.dir, base.study, base.models, base.prompts_dir, base.max_calls, base.workers)
    run.log_progress = True
    run.structured_outputs = config["structured_outputs"]
    run.new_calls = _line_count(run.path("calls.jsonl")) + _line_count(run.path("literature_llm_requests.jsonl"))
    write_json(run.path("run_settings.json"), config)

    def save():
        manifest["model_calls"] = run.new_calls
        write_json(manifest_path, manifest)

    clock = trace.StageClock(run, "zeus-run", **{"zeus.run_id": directory.name, "zeus.through": through,
                                                  "zeus.mode": config["mode"]})

    def checkpoint(stage, status="complete"):
        manifest["stages"][stage] = status
        save()
        show_files()
        log(f"[{stage}] {status}")
        clock.finish(stage, status, manifest.get("last_error") if status in STAGE_FAULTS else None)
        return through == stage

    active = clock.begin("setup")
    manifest.pop("last_error", None)
    try:
        if checkpoint(active):
            return run
        active = clock.begin("concept")
        log("[concept] Starting concept literature handoff")
        source = config.get("literature_source")
        if config["literature_backend"] == "provided":
            source = run_literature_review_dependent_variable(run, source)
        literature = Literature(run, backend=config["literature_backend"],
                                max_search_requests=config["max_search_requests"], max_code=config["max_code"],
                                fingerprint=manifest.get("literature_fingerprint", fingerprint), source=source,
                                source_url=config.get("literature_source_url"),
                                source_revision=config.get("literature_source_revision"),
                                tier=config.get("literature_tier", "fast"),
                                memory_map=config.get("literature_memory_map"))
        concept = literature.review()
        write_text(run.path(LITERATURE_FILE), concept.summary(1))
        run.add("evidence", pd.DataFrame([concept.record]), ["evidence_id"])
        if checkpoint(active):
            return run
        active = clock.begin("ideas")
        log("[ideas] Starting idea generation")
        initial = run.read("ideas")
        origins = list(config.get("idea_sources") or ["literature"])
        if not origins or set(origins) - set(IDEA_ORIGINS):
            raise ValueError(f"idea_sources must name some of {', '.join(IDEA_ORIGINS)}")
        for origin in origins:            # literature-based ideas, and prior-free ones (no literature in the prompt)
            tag = "r0" if origin == "literature" else "pf"
            if initial.empty or not (initial["idea_id"].astype(str).str.contains(f"_{tag}_", regex=False)).any():
                generated = generate_ideas(run, config["generators"], n=config["n_ideas"],
                                           batches=config["batches"], idea_prompts=config["idea_prompts"],
                                           idea_novelty_attempts=config["idea_novelty_attempts"], origin=origin)
                if generated.empty:
                    raise ValueError(f"the generator returned no usable {origin.replace('_', '-')} ideas")
                initial = run.read("ideas")
        initial = run.read("ideas")
        intended = config["n_ideas"] * config["batches"] * len(config["generators"]) * len(origins)
        validate_handoffs(run, active)
        if checkpoint(active, "complete" if (initial["round"] == 0).sum() == intended else "partial"):
            return run

        active = clock.begin("review")
        log("[review] Starting idea literature and review")
        novelty = Novelty(config["mode"], run.study, config.get("novelty_index"), config.get("novelty_model"))
        evidence = {}
        for rnd in range(config["iteration_rounds"] + 1):
            table = run.read("ideas")
            if rnd and not (table["round"] == rnd).any():
                log(f"[review] Generating feedback-round idea {rnd}")
                if not _new_idea(run, rnd, decisions, evidence, config["generators"][0],
                                 config["idea_novelty_attempts"]):
                    manifest["iteration_stop"] = "novelty_shortfall"
                    break
                table = run.read("ideas")
            ideas = table.loc[table["round"] <= rnd].to_dict("records")
            for idea in ideas:
                if idea["idea_id"] not in evidence:
                    source = literature.review(concept=concept, idea=idea)
                    evidence[idea["idea_id"]] = source
                    run.add("evidence", pd.DataFrame([source.record]), ["evidence_id"])
                    show_files()
            decisions = _round_reviews(run, ideas, concept, evidence, novelty, config, rnd)
            manifest["review_round"] = rnd
            save()
            eligible = sorted((row for row in decisions if row["status"] == "eligible"), key=lambda row: row["rank"])
            if config["eligible_target"] and len(eligible) >= config["eligible_target"]:
                manifest["iteration_stop"] = "eligible_target"
                break
        else:
            manifest["iteration_stop"] = "round_cap"

        selected = eligible[:config["top_k"]]
        for row in selected:
            row["status"] = "selected"
        run.add("selection_feedback", pd.DataFrame(decisions), list(TABLES["selection_feedback"][1]))
        manifest["selected_ideas"] = [row["idea_id"] for row in selected]
        validate_handoffs(run, active)
        if checkpoint(active):
            return run
        if not selected:
            checkpoint("treatments", "no_eligible_ideas")
            if through == "reports":
                checkpoint("reports", "no_eligible_ideas")
            return run

        active = clock.begin("treatments")
        log("[treatments] Starting treatment and placebo generation")
        arms = generate_treatments(
            run, config["generators"][0], ideas=manifest["selected_ideas"],
            n_per_idea=config["n_per_idea"], placebo=config["placebo"],
        )
        if (arms["arm_type"] == "treatment").any():
            show_files()
            log("[treatments] Starting treatment reviews (ethics check, then pairwise comparison)")
            ranking = review_treatments(run, config["reviewers"], replicates=config["review_replicates"])
            if not ranking.empty:
                show_files()
                log("[treatments] Selecting experiment design")
                select_design(run, placebo=config["placebo"])
        designs = set(run.read("design")["idea_id"].dropna())
        validate_handoffs(run, active)
        if checkpoint(active, "complete" if designs == set(manifest["selected_ideas"]) else "partial"):
            return run

        active = clock.begin("reports")
        log("[reports] Starting report writing")
        _reports(run, config, selected, evidence, concept, manifest, save, show_files)
        if checkpoint(active, "complete" if designs == set(manifest["selected_ideas"]) else "partial"):
            manifest.pop("last_error", None)
            _audit(run, config, manifest)
            save()
            return run
        if not designs:
            for stage in EXPERIMENT[:EXPERIMENT.index(through) + 1]:
                checkpoint(stage, "no_design")
            return run

        active = clock.begin("sample")
        if run.read("personas").empty:
            log("[sample] Drawing the silicon sample")
            with trace.step(run, "sample_personas") as sampling:
                drawn = sample_personas(run, load_population(config["population"]), n=config["n_personas"],
                                        seed=config["seed"])
                sampling.produces(*(f"persona:{p}" for p in drawn["persona_id"]))
        validate_handoffs(run, active)
        if checkpoint(active):
            return run

        active = clock.begin("room")
        log("[room] Room to move: control answers of the first personas")
        room = check_room(run, config["respondents"], n=config["room_pilot"], design=config["respondent_design"])
        manifest["room_flags"] = {flag: int(room["flags"].fillna("").str.contains(flag).sum())
                                  for flag in ("floor", "exceeds_room")}
        validate_handoffs(run, active)
        if checkpoint(active):
            return run

        active = clock.begin("responses")
        log("[responses] Silicon respondents answer in every arm")
        simulate_responses(run, config["respondents"], design=config["respondent_design"], seed=config["seed"])
        responses = run.read("responses")
        validate_handoffs(run, active)
        if checkpoint(active, "complete" if (responses["status"] == "ok").all() else "partial"):
            return run

        active = clock.begin("analysis")
        log("[analysis] Arms against control: t-tests, Holm, Bayes factors")
        analyze(run)
        plot_results(run)
        validate_handoffs(run, active)
        checkpoint(active)
        manifest.pop("last_error", None)
        _audit(run, config, manifest)
        save()
        return run
    except BudgetExceeded as err:
        manifest["last_error"] = str(err)
        checkpoint(active, "budget_exhausted")
        clock.close("error", str(err))
        return run
    except Exception as err:
        manifest["last_error"] = str(err)
        checkpoint(active, "failed")
        clock.close("error", f"{type(err).__name__}: {err}")
        raise
    finally:
        clock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--through", choices=STAGES, default=None,
                        help="the last stage to run (default: analysis with a population, else reports)")
    parser.add_argument("--fork-from", type=Path, default=None, metavar="RUN_FOLDER",
                        help="module test: copy this finished run and rerun only the --through stage with the "
                             "settings of CONFIG (the run folder of CONFIG must be new)")
    args = parser.parse_args()
    try:
        config = read_settings(args.config)
        through = args.through or ("analysis" if config.get("population") else "reports")
        if args.fork_from is not None:
            if args.through is None:
                raise ValueError("--fork-from needs --through: the stage to test")
            if config.get("run_id") is None:
                raise ValueError("--fork-from needs a run_id in the settings")
            target = Path(config["root"]) / config["run_id"]
            fork = (json.loads((target / "manifest.json").read_text()).get("fork")
                    if (target / "manifest.json").is_file() else None)
            if fork is None:
                fork_run(args.fork_from, target, through)
                log(f"Module test: {through} on a copy of {args.fork_from}")
            elif fork["stage"] != through:
                raise ValueError(f"{target} is a module test of {fork['stage']}, not {through}")
        run = _execute(config, through)
        manifest = json.loads(run.path("manifest.json").read_text())
    except (OSError, KeyError, TypeError, ValueError, RuntimeError, yaml.YAMLError) as exc:
        parser.exit(1, timestamp(f"Zeus: {exc}") + "\n")
    log(f"Run directory: {run.dir}")
    status = manifest["stages"].get(through)
    log(f"{through}: {status or 'pending'}")
    return 0 if status in {"complete", "no_eligible_ideas", "no_design"} else 2


if __name__ == "__main__":
    raise SystemExit(main())
