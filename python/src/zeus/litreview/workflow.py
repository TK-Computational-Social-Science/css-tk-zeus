"""Run the literature-review workflow, step by step. Port of run_workflow.R.

    python -m zeus.litreview                       all seven steps
    python -m zeus.litreview 1 2 3                 steps 1 to 3
    python -m zeus.litreview 7 --tier middle       one step (the steps before it must have run)
    python -m zeus.litreview outcome-topic effects link

The steps:
    1 OUTCOME TOPIC      the literature on the concept, broadly
    2 OUTCOME CONCEPT    the concept at the level of the individual person: scope, definition, measurement
    3 EXPLANATIONS       what explains the concept (studies coded by the language model)
    4 PREDICTOR TOPIC    the literature on the predictor in the mechanism, broadly
    5 PREDICTOR CONCEPT  the predictor at the level of the individual person: scope, variants
    6 EFFECTS            what the predictor affects (studies coded by the language model)
    7 LINK               has anyone tested the predictor's effect on the concept?

Steps 1-3 write to <output>/outcome/, 4-6 to <output>/predictor/, 7 to <output>/link/. A step that fails is
started again (STEP_TRIES, default 3, after STEP_PAUSE seconds) and continues where it stopped;
run_status.json lists the steps, their starts and minutes, the last error and notes for the reader.

Inputs (the only files a person writes): <work>/inputs/outcome.json and <work>/inputs/mechanism.json.
Credentials in <work> (never printed): .key (Semantic Scholar), .env (link=, key=, model= of an
OpenAI-compatible endpoint), llm_endpoints.json (fallbacks). Every model call is logged to
<output>/calls.jsonl.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import sys
import time
import traceback
from pathlib import Path

from . import fulltext, link, llm, openalex, outcome, predictor, s2
from .util import env, message

STEP_NAMES = {"1": "OUTCOME TOPIC", "2": "OUTCOME CONCEPT", "3": "EXPLANATIONS", "4": "PREDICTOR TOPIC",
              "5": "PREDICTOR CONCEPT", "6": "EFFECTS", "7": "LINK"}
SIDE = {"1": "outcome", "2": "outcome", "3": "outcome", "4": "predictor", "5": "predictor", "6": "predictor", "7": "link"}
OLD_FOLDERS = dict(outcome=["steps12_concept", "step1_concept"], predictor=["steps34_predictor", "step2_predictor"],
                   link=["step5_link", "step3_link"])
SHARED = ["generated.json", "direction_check.json", "concept_focus.json", "search_meta.json", "searches.csv"]
TIERS = ("fast", "middle", "slow")


def parse_steps(args) -> list[str]:
    alias = {v.lower().replace(" ", "-"): k for k, v in STEP_NAMES.items()}
    out = []
    for a in args:
        k = a.lower().replace(" ", "-").replace("_", "-")
        out.append(alias.get(k, a))
    unknown = [x for x in out if x not in STEP_NAMES]
    if unknown:
        raise SystemExit(f"Unknown step(s): {', '.join(unknown)}. Use 1 to 7 or: {', '.join(alias)}.")
    return sorted(set(out)) or list(STEP_NAMES)


def jobs_for(steps) -> list[list[str]]:
    """One start per side: the side's later steps are asked for with focus_step / coded_step."""
    by = {}
    for s_ in steps:
        by.setdefault(SIDE[s_], []).append(s_)
    return sorted(by.values(), key=lambda j: j[0])


def setup(work: Path, out_root: Path, calls: Path | None = None) -> None:
    s2.FOLDER = str(work)
    llm.setup(work, log_file=calls or out_root / "calls.jsonl")
    fulltext.set_output(out_root)
    openalex.reset()


def rename_old(out_root: Path) -> None:
    for new, olds in OLD_FOLDERS.items():
        for old in olds:
            if (out_root / old).is_dir() and not (out_root / new).exists():
                (out_root / old).rename(out_root / new)
                message(f"Renamed {out_root / old} to {new}")


def share_from(share: Path, out_root: Path) -> None:
    """LIT_SHARE: start from another run's search names, terms, saved searches and scope (never its codings)."""
    for d, olds in OLD_FOLDERS.items():
        src = next((share / x for x in [d] + olds if (share / x).is_dir()), None)
        to = out_root / d
        if src is None or (to / "generated.json").exists():
            continue
        to.mkdir(parents=True, exist_ok=True)
        for f in SHARED:
            if (src / f).exists():
                shutil.copy2(src / f, to / f)
        if (src / "search_cache").is_dir():
            shutil.copytree(src / "search_cache", to / "search_cache", dirs_exist_ok=True)
        message(f"Search names, terms, saved searches and scope of {d} taken from {src}")


def _where(e: BaseException) -> str:
    """Where in this package an error happened (its own frames only)."""
    tb = [f for f in traceback.extract_tb(e.__traceback__) if "litreview" in f.filename]
    return "".join(f"  {Path(f.filename).name}:{f.lineno} in {f.name}: {f.line}\n" for f in tb[-6:])


def run_job(job, inputs: Path, out_root: Path, tier: str):
    side = SIDE[job[0]]
    focus = any(x in job for x in ("2", "3", "5", "6"))
    coded = any(x in job for x in ("3", "6"))
    if side == "outcome":
        return outcome.run(inputs / "outcome.json", out_root, tier=tier, focus_step=focus, coded_step=coded)
    if side == "predictor":
        return predictor.run(inputs / "mechanism.json", out_root, tier=tier, focus_step=focus, coded_step=coded)
    return link.run(out_root, tier=tier)


def notes(out_root: Path, steps) -> list[str]:
    """What a reader should know before trusting the reports."""
    def rd(d):
        f = out_root / d / "result.json"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None

    def num(x):
        try:
            return float(x)
        except (TypeError, ValueError):
            return 0.0
    r1 = rd("outcome") if set(steps) & {"1", "2", "3"} else None
    r2 = rd("predictor") if set(steps) & {"4", "5", "6"} else None
    r3 = rd("link") if "7" in steps else None
    n = []
    if r1 and (r1.get("direction_check") or {}).get("item_reversed"):
        n.append("The survey item ran against the concept; its scores were turned round for this run (aligned_input.json in the outcome folder).")
    e = (r1 or {}).get("explanations")
    if e and num(e.get("n_explanatory")) < 10:
        n.append(f"Thin: only {int(num(e.get('n_explanatory')))} of {int(num(e.get('n_coded')))} coded studies explain the concept.")
    f = (r2 or {}).get("effects")
    if f:
        if num(f.get("n_testing")) < 10:
            n.append(f"Thin: only {int(num(f.get('n_testing')))} of {int(num(f.get('n_coded')))} coded studies test effects of the predictor.")
        nf, nv, no = num(f.get("n_findings")), num(f.get("n_variant")), num(f.get("n_opposite"))
        if nf > 0 and nv + no > 0.8 * nf:
            n.append(f"Of step 6's {int(nf)} findings only {int(nf - nv - no)} are on the predictor as defined; the rest are on its opposite "
                     f"({int(no)}) or a variant ({int(nv)}).")
    if r3 and num(r3.get("n_relevant")) < 10:
        n.append(f"Thin: step 7 found only {int(num(r3.get('n_relevant')))} relevant studies.")
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m zeus.litreview", description=__doc__.split("\n\n")[0])
    ap.add_argument("steps", nargs="*", help="step numbers or names (default: all seven)")
    ap.add_argument("--tier", default=env("LIT_TIER") or "fast", choices=TIERS)
    ap.add_argument("--work", default=".", help="folder with inputs/ and the credentials (default: current folder)")
    ap.add_argument("--output", default=None, help="output folder (default: LIT_OUTPUT or <work>/output)")
    ap.add_argument("--calls", default=None, help="log of model calls (default: <output>/calls.jsonl)")
    a = ap.parse_args(argv)
    work = Path(a.work).resolve()
    out_root = Path(a.output or env("LIT_OUTPUT") or work / "output").resolve()
    out_root.mkdir(parents=True, exist_ok=True)
    steps = parse_steps(a.steps)
    message(f"Tier: {a.tier}")
    try:
        tries = max(1, int(env("STEP_TRIES") or 3))
    except ValueError:
        tries = 3
    pause = float(env("STEP_PAUSE") or 120)
    setup(work, out_root, Path(a.calls).resolve() if a.calls else None)
    rename_old(out_root)
    if env("LIT_SHARE") and Path(env("LIT_SHARE")).is_dir():
        share_from(Path(env("LIT_SHARE")), out_root)
    status = dict(tier=a.tier, steps_asked=steps, started=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), finished=None, ok=False, steps={})

    def save():
        (out_root / "run_status.json").write_text(json.dumps(status, indent=2, ensure_ascii=False), encoding="utf-8")
    old_cwd = os.getcwd()
    os.chdir(work)
    try:
        for job in jobs_for(steps):
            label = " + ".join(f"{x} {STEP_NAMES[x]}" for x in job)
            t0, err, last, start = time.time(), None, None, 0
            for start in range(1, tries + 1):
                t1 = time.time()
                message(f"\n==================== STEP {label}{f' (start {start})' if start > 1 else ''} ====================")
                try:
                    run_job(job, work / "inputs", out_root, a.tier)
                    err = None
                    break
                except Exception as e:      # noqa: BLE001
                    err = f"{type(e).__name__}: {e}"
                    message(f"\nStep {label} stopped: {err}\n{_where(e)}")
                    if err == last and time.time() - t1 < 60:
                        message("The same error at once: not starting again.")
                        break
                    last = err
                    if start < tries:
                        message(f"Starting it again in {pause:g} s; finished work is reused.")
                        time.sleep(pause)
            res_f = out_root / SIDE[job[0]] / "result.json"
            own = {}
            if res_f.exists():
                r = json.loads(res_f.read_text(encoding="utf-8"))
                own = r.get("minutes") if isinstance(r.get("minutes"), dict) else {job[0]: r.get("minutes")}
            total = round((time.time() - t0) / 60, 1)
            for x in job:
                status["steps"][STEP_NAMES[x]] = dict(step=x, ok=err is None, starts=start,
                                                      minutes=own.get(x) if err is None and own.get(x) is not None else (total if len(job) == 1 else None),
                                                      minutes_script=total, ran_with=[y for y in job if y != x], error=err)
            save()
            if err:
                status["finished"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
                save()
                message(f"\nThe workflow stopped at step {label} after {start} starts. See {out_root / 'run_status.json'}. "
                        "Run the same command again to continue.")
                return 1
    finally:
        os.chdir(old_cwd)
    try:
        status["notes"] = notes(out_root, steps)
    except Exception:       # noqa: BLE001
        status["notes"] = []
    status["models"] = llm.models_used()
    status["finished"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    status["ok"] = True
    save()
    for x in status["notes"]:
        message(f"NOTE: {x}")
    message(f"\nWorkflow finished. Outputs are in {out_root}/ (times per step: run_status.json; every model call: calls.jsonl).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
