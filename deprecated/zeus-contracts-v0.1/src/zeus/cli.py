"""Command line: ``zeus validate | init | schemas | rules | summary | smoke``."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

import yaml

from . import __version__
from .contracts import RUN_FILES, StudySpec, export_json_schemas
from .store import Run, read_jsonl
from .validate import rules_table, validate_run


def _validate(args: argparse.Namespace) -> int:
    worst = 0
    for d in args.run_dirs:
        report = validate_run(d)
        if args.json:
            print(json.dumps(report.to_dict(), indent=2))
        else:
            print(report.text(max_per_rule=args.max_per_rule))
        if not report.ok or (args.strict and report.warnings):
            worst = 1
    return worst


def _init(args: argparse.Namespace) -> int:
    raw = yaml.safe_load(Path(args.study).read_text())
    study = StudySpec.model_validate(raw)
    run = Run.create(study, root=args.root, run_id=args.run_id, description=args.description or "", team=args.team)
    print(run.path)
    return 0


def _schemas(args: argparse.Namespace) -> int:
    for p in export_json_schemas(args.out):
        print(p)
    return 0


def _rules(args: argparse.Namespace) -> int:
    print(rules_table())
    return 0


def _summary(args: argparse.Namespace) -> int:
    d = Path(args.run_dir)
    for name, spec in RUN_FILES.items():
        p = d / name
        if not p.exists():
            continue
        if spec.many:
            recs, bad = read_jsonl(p)
            extra = f" ({len(bad)} bad lines)" if bad else ""
            print(f"{name:26} {len(recs):6d} records{extra}")
        else:
            print(f"{name:26} present")
    calls, _ = read_jsonl(d / "calls.jsonl")
    if calls:
        print("\ncalls by stage / model / status:")
        for (stage, model, status), n in sorted(Counter((c.get("stage"), c.get("model_alias"), c.get("status")) for c in calls).items()):
            print(f"  {stage:18} {model:20} {status:6} {n}")
        tok_in = sum((c.get("usage") or {}).get("prompt_tokens", 0) or 0 for c in calls)
        tok_out = sum((c.get("usage") or {}).get("completion_tokens", 0) or 0 for c in calls)
        print(f"tokens: {tok_in} prompt, {tok_out} completion")
    return 0


def _smoke(args: argparse.Namespace) -> int:
    """One real call to check credentials and the model id (writes to a throwaway run dir)."""
    import tempfile

    from .llm import LLMClient

    study = StudySpec(study_id="smoke", dv_name="smoke test", concept_definition="Connectivity check.",
                      survey_question="Is this a test?", response_options=[{"code": 1, "label": "Yes"}, {"code": 2, "label": "No"}],
                      higher_is_more=True, direction="increase")
    with tempfile.TemporaryDirectory() as tmp:
        run = Run.create(study, root=tmp)
        call = LLMClient(run, max_calls=1).chat(args.model, [{"role": "user", "content": 'Reply with only this JSON: {"answer": 1}'}],
                                               stage="smoke", max_tokens=args.max_tokens)
        print(f"model={call.model_alias} ({call.model_id}) provider={call.provider} status={call.status} "
              f"latency={call.latency_s}s finish={call.finish_reason}")
        print(f"text: {call.response_text!r}" if call.status == "ok" else f"error: {call.error}")
        return 0 if call.status == "ok" else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="zeus", description=f"Zeus Protocol infrastructure {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("validate", help="check a run directory against the contracts and rules")
    v.add_argument("run_dirs", nargs="+")
    v.add_argument("--json", action="store_true", help="machine-readable report")
    v.add_argument("--strict", action="store_true", help="fail on warnings too")
    v.add_argument("--max-per-rule", type=int, default=10)
    v.set_defaults(fn=_validate)

    i = sub.add_parser("init", help="create a run directory from a study YAML")
    i.add_argument("study")
    i.add_argument("--root", default="runs")
    i.add_argument("--run-id")
    i.add_argument("--team")
    i.add_argument("--description")
    i.set_defaults(fn=_init)

    s = sub.add_parser("schemas", help="export JSON Schemas of all contracts (for R, JS, ...)")
    s.add_argument("--out", default="contracts")
    s.set_defaults(fn=_schemas)

    r = sub.add_parser("rules", help="list validation rules")
    r.set_defaults(fn=_rules)

    m = sub.add_parser("summary", help="counts and call statistics of a run")
    m.add_argument("run_dir")
    m.set_defaults(fn=_summary)

    k = sub.add_parser("smoke", help="one real model call to check credentials")
    k.add_argument("model")
    k.add_argument("--max-tokens", type=int, default=200)
    k.set_defaults(fn=_smoke)

    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
