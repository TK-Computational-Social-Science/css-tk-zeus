"""Simplified `ideas_review` runner integrated with Zeus LLM and Run cache.

Inputs:
- Optional literature review text/file (or mocked ONLY when `--mock-literature` is enabled)
- Ideas CSV (`title`, `intuition`, `mechanism`, `description`, `predicted_direction`;
  other columns such as `intended_quality`, `flaw`, `model`, `call_id` are ignored)

Outputs (per review):
- strengths, weaknesses
- theoretical_grounding (1-5), methodology (1-5), logical_consistency (1-5)
- ethical_compliance (true/false)
- decision ("keep" / "reject")
- confidence (1-5 for each of the 5 evaluated elements)
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

if __package__ in (None, ""):
    _src_dir = str(Path(__file__).resolve().parents[3])
    if _src_dir not in sys.path:
        sys.path.insert(0, _src_dir)
    __package__ = "zeus.idea_scoring.evidence_based"

from ...config import load_dotenv, load_models
from ...llm import check_models, chat_many, model_config
from ...run import Run
from .analyze_idea_reviews import analyze_run
from .io_utils import (
    MOCK_LITERATURE_REVIEW,
    append_jsonl_threadsafe,
    load_completed_keys,
    load_ideas,
    prepare_ideas_for_run,
)
from .parsing_and_scoring import (
    build_idea_prompts,
    extract_think_blocks,
    load_prompt_pair,
    parse_llm_json_robust,
    validate_review,
)


PACKAGE_SCORING_DIR = Path(__file__).resolve().parent
DEFAULT_SYSTEM_PROMPT_PATH = PACKAGE_SCORING_DIR / "prompts" / "idea_review_system.txt"
DEFAULT_USER_PROMPT_PATH = PACKAGE_SCORING_DIR / "prompts" / "idea_review_user.txt"


def _split_inline_base_url(model_spec: str) -> Tuple[str, Optional[str]]:
    """Split 'model@https://host/v1' without breaking model ids containing ':' or '/'."""
    if "@" in model_spec:
        left, right = model_spec.rsplit("@", 1)
        r = right.strip()
        if r.startswith("http://") or r.startswith("https://"):
            return left.strip(), r.rstrip("/")
    return model_spec.strip(), None


def _resolve_per_model_override(
    value: Optional[str | Mapping[str, str]],
    model_name: str,
    clean_name: str,
    base_provider: Optional[str],
) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, Mapping):
        for candidate in (model_name, clean_name, base_provider):
            if candidate and candidate in value:
                return value[candidate]
        return value.get("*")
    return value


def _parse_api_key_args(
    raw_keys: Sequence[str],
    model_specs: Sequence[str],
) -> Tuple[Optional[str], Dict[str, str]]:
    """Parse repeatable --api-key flags supporting both literal keys and 'target=KEY'."""
    targets = set(model_specs)
    for spec in model_specs:
        clean, _ = _split_inline_base_url(spec)
        targets.add(clean)
        if ":" in clean:
            targets.add(clean.split(":", 1)[0])

    default_key: Optional[str] = None
    per_target: Dict[str, str] = {}
    for entry in raw_keys:
        if "=" in entry:
            lhs, rhs = entry.split("=", 1)
            if lhs.strip() in targets and rhs.strip():
                per_target[lhs.strip()] = rhs.strip()
                continue
        if entry.strip():
            default_key = entry.strip()
    return default_key, per_target


def register_remote_model(
    models_cfg: Dict[str, Any],
    model: str,
    *,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    auth_header: Optional[str] = None,
    auth_prefix: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    timeout: Optional[int] = None,
) -> str:
    """Register or override an arbitrary remote model (with optional base_url & api_key) in models_cfg."""
    clean_name, inline_url = _split_inline_base_url(model)
    eff_url = (base_url or inline_url or "").strip().rstrip("/") or None

    models = models_cfg.setdefault("models", {})
    providers = models_cfg.setdefault("providers", {})

    base_mcfg: Dict[str, Any] = {}
    base_provider_name: Optional[str] = None
    model_id = clean_name

    if clean_name in models:
        base_mcfg = dict(models[clean_name])
        base_provider_name = str(base_mcfg["provider"])
        model_id = str(base_mcfg["model"])
    elif ":" in clean_name and clean_name.split(":", 1)[0] in providers:
        base_provider_name, model_id = clean_name.split(":", 1)
        base_mcfg = dict(providers[base_provider_name].get("model_defaults") or {})
    elif eff_url is None:
        return clean_name

    if (
        base_provider_name is not None
        and eff_url is None
        and api_key is None
        and auth_header is None
        and auth_prefix is None
        and temperature is None
        and max_tokens is None
        and timeout is None
    ):
        return clean_name

    base_pcfg = dict(providers.get(base_provider_name, {})) if base_provider_name else {}
    display_provider = base_provider_name or "remote"

    idx = sum(1 for k in providers if k.startswith("_remote_"))
    prov_key = f"_remote_{display_provider}_{idx}"
    new_pcfg = dict(base_pcfg)
    if eff_url:
        new_pcfg["base_url"] = eff_url
        new_pcfg.pop("base_url_env", None)
    if timeout is not None:
        new_pcfg["timeout"] = timeout
    if auth_header is not None:
        new_pcfg["auth_header"] = auth_header
    if auth_prefix is not None:
        new_pcfg["auth_prefix"] = auth_prefix

    if api_key is not None:
        env_var = f"ZEUS_IDEAS_REVIEW_KEY_{idx}"
        os.environ[env_var] = api_key
        new_pcfg["api_key_env"] = env_var
        new_pcfg["api_key_optional"] = False
    elif not new_pcfg.get("api_key_env"):
        new_pcfg["api_key_optional"] = True

    providers[prov_key] = new_pcfg

    new_mcfg: Dict[str, Any] = {
        **base_mcfg,
        "provider": prov_key,
        "model": model_id,
        "display_provider": display_provider,
    }
    if temperature is not None:
        new_mcfg["temperature"] = temperature
    if max_tokens is not None:
        new_mcfg["max_tokens"] = max_tokens

    models[clean_name] = new_mcfg
    return clean_name


def _build_raw_record(
    *,
    idea: Dict[str, Any],
    model_name: str,
    mcfg: Dict[str, Any],
    repeat_idx: int,
    literature_mode: str,
    llm_rec: Dict[str, Any],
) -> Dict[str, Any]:
    provider = str(mcfg.get("display_provider") or mcfg.get("provider", llm_rec.get("provider", "")))
    model_id = str(mcfg.get("model", llm_rec.get("model_id", model_name)))

    base = {
        "idea_id": idea["idea_id"],
        "original_idea_id": idea.get("original_idea_id"),
        "idea_title": idea.get("title", ""),
        "model_key": model_name,
        "provider": provider,
        "model_name": model_id,
        "repeat_idx": repeat_idx,
        "temperature": llm_rec.get("temperature"),
        "literature_mode": literature_mode,
        "timestamp_utc": llm_rec.get("time") or dt.datetime.now(dt.timezone.utc).isoformat(),
        "latency_sec": llm_rec.get("latency_s"),
        "call_id": llm_rec.get("call_id"),
    }

    if llm_rec.get("status") != "ok":
        err = str(llm_rec.get("error") or "LLM call failed")
        return {
            **base,
            "raw_response_text": llm_rec.get("output"),
            "thinking_trace": None,
            "parsed_review": None,
            "schema_valid": False,
            "validation_errors": [err],
            "mean_score": None,
            "error": err,
        }

    raw_text = str(llm_rec.get("output") or "")
    clean_text, thinking_trace = extract_think_blocks(raw_text)
    parsed = parse_llm_json_robust(clean_text)
    checked = validate_review(parsed)

    return {
        **base,
        "raw_response_text": raw_text,
        "thinking_trace": thinking_trace,
        "parsed_review": checked["normalized_review"],
        "schema_valid": checked["schema_valid"],
        "validation_errors": checked["validation_errors"],
        "mean_score": checked["mean_score"],
        "error": None,
    }


def review_ideas(
    run: Run,
    models: Sequence[str] | str,
    *,
    ideas_path: Optional[str | Path] = None,
    output_dir: Optional[str | Path] = None,
    literature_review: Optional[str] = None,
    mock_literature: bool = False,
    system_prompt_path: Optional[str | Path] = None,
    user_prompt_path: Optional[str | Path] = None,
    replicates: int = 1,
    blind_ids: bool = False,
    seed: int = 42,
    limit: Optional[int] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    workers: Optional[int] = None,
    base_url: Optional[str | Mapping[str, str]] = None,
    api_key: Optional[str | Mapping[str, str]] = None,
    auth_header: Optional[str] = None,
    auth_prefix: Optional[str] = None,
    timeout: Optional[int] = None,
    retry_errors: bool = False,
    dry_run: bool = False,
    raise_if_all_failed: bool = True,
    verbose: bool = True,
) -> Dict[str, Any]:
    """Run simplified `ideas_review` scoring and summary generation on a Zeus Run."""
    def _log(msg: str) -> None:
        if verbose:
            print(msg, flush=True)

    raw_model_names = [models] if isinstance(models, str) else list(models)
    if not raw_model_names:
        raise ValueError("At least one model must be provided.")

    in_path = Path(ideas_path) if ideas_path is not None else run.path("ideas.csv")
    _log(f"[ideas_review] Loading ideas from {in_path}...")

    if any(x is not None for x in (base_url, api_key, auth_header, auth_prefix, timeout)) or any(
        _split_inline_base_url(m)[1] is not None for m in raw_model_names
    ):
        run = copy.copy(run)
        run.models = {
            "providers": dict((run.models or {}).get("providers") or {}),
            "models": dict((run.models or {}).get("models") or {}),
        }

    model_names: List[str] = []
    for raw_name in raw_model_names:
        clean_name, _ = _split_inline_base_url(raw_name)
        base_prov = clean_name.split(":", 1)[0] if ":" in clean_name else None
        eff_url = _resolve_per_model_override(base_url, raw_name, clean_name, base_prov)
        eff_key = _resolve_per_model_override(api_key, raw_name, clean_name, base_prov)
        model_names.append(
            register_remote_model(
                run.models,
                raw_name,
                base_url=eff_url,
                api_key=eff_key,
                auth_header=auth_header,
                auth_prefix=auth_prefix,
                timeout=timeout,
            )
        )

    out_dir = Path(output_dir).resolve() if output_dir is not None else (run.dir / "ideas_review").resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    sys_p_path = Path(system_prompt_path) if system_prompt_path is not None else DEFAULT_SYSTEM_PROMPT_PATH
    usr_p_path = Path(user_prompt_path) if user_prompt_path is not None else DEFAULT_USER_PROMPT_PATH
    system_tmpl, user_tmpl = load_prompt_pair(sys_p_path, usr_p_path)

    ideas_raw = load_ideas(in_path)
    if limit is not None and limit > 0:
        ideas_raw = ideas_raw[:limit]
    if not ideas_raw:
        raise ValueError(f"No ideas loaded from {in_path}")
    ideas = prepare_ideas_for_run(ideas_raw, blind_ids=blind_ids, seed=seed)

    # Literature review input: explicit text, optional mock switch, or none
    if literature_review is not None and literature_review.strip():
        eff_lit: Optional[str] = literature_review.strip()
        lit_mode = "provided"
    elif mock_literature:
        eff_lit = MOCK_LITERATURE_REVIEW
        lit_mode = "mock"
    else:
        eff_lit = None
        lit_mode = "none"

    mcfg_by_name: Dict[str, Dict[str, Any]] = {}
    for name in model_names:
        mcfg, _ = model_config(run, name)
        mcfg_by_name[name] = mcfg

    prompts_by_idea: Dict[str, Tuple[str, str]] = {
        idea["idea_id"]: build_idea_prompts(system_tmpl, user_tmpl, idea, literature_review=eff_lit)
        for idea in ideas
    }

    (out_dir / "run_meta.json").write_text(
        json.dumps(
            {
                "input_path": str(in_path.resolve()),
                "models": model_names,
                "replicates": max(1, int(replicates)),
                "blind_ids": blind_ids,
                "literature_mode": lit_mode,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    if dry_run:
        preview_path = out_dir / "dry_run_prompt_preview.txt"
        sp, up = prompts_by_idea[ideas[0]["idea_id"]]
        preview_path.write_text(f"=== SYSTEM ===\n{sp}\n\n=== USER ===\n{up}\n", encoding="utf-8")
        return {
            "dry_run": True,
            "run_dir": str(out_dir),
            "preview_path": str(preview_path),
            "n_ideas": len(ideas),
            "n_models": len(model_names),
            "literature_mode": lit_mode,
        }

    raw_jsonl_path = out_dir / "reviews_raw.jsonl"
    completed = load_completed_keys(raw_jsonl_path, retry_errors=retry_errors)
    repeats = max(1, int(replicates))

    jobs: List[Dict[str, Any]] = []
    meta: List[Tuple[Dict[str, Any], str, int]] = []
    skipped = 0
    for name in model_names:
        for rep in range(repeats):
            for idea in ideas:
                if (idea["idea_id"], name, rep) in completed:
                    skipped += 1
                    continue
                sp, up = prompts_by_idea[idea["idea_id"]]
                jobs.append({
                    "model": name,
                    "stage": "ideas_review",
                    "replicate": rep,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "messages": [
                        {"role": "system", "content": sp},
                        {"role": "user", "content": up},
                    ],
                })
                meta.append((idea, name, rep))

    _log("=" * 70)
    _log(f" Output Dir  : {out_dir}")
    _log(f" Ideas       : {len(ideas)} (blind_ids={blind_ids})")
    _log(f" Models      : {model_names} (repeats={repeats})")
    _log(f" Literature  : {lit_mode}")
    _log(f" Tasks       : {len(jobs)} queued ({skipped} already in reviews_raw.jsonl)")
    _log("=" * 70)

    if jobs:
        eff_workers = workers or run.workers
        _log(f"[ideas_review] Checking endpoint reachability and running {len(jobs)} call(s) (workers={eff_workers})...")
        done_count = 0
        total_jobs = len(jobs)

        def _on_result(job_idx: int, llm_rec: Dict[str, Any]) -> None:
            nonlocal done_count
            done_count += 1
            idea, name, rep = meta[job_idx]
            record = _build_raw_record(
                idea=idea,
                model_name=name,
                mcfg=mcfg_by_name[name],
                repeat_idx=rep,
                literature_mode=lit_mode,
                llm_rec=llm_rec,
            )
            append_jsonl_threadsafe(raw_jsonl_path, record)
            pr = record["parsed_review"]
            if record["schema_valid"] and pr:
                status = (
                    f"decision={pr['decision']} mean={record['mean_score']} "
                    f"(T={pr['theoretical_grounding']}, M={pr['methodology']}, "
                    f"L={pr['logical_consistency']}, ethical={pr['ethical_compliance']})"
                )
            else:
                status = f"INVALID/ERROR ({record['error'] or record['validation_errors']})"
            _log(
                f"  [{done_count}/{total_jobs}] [{name} | rep={rep} | {idea['idea_id']}] "
                f"{status} ({record['latency_sec']}s)"
            )

        chat_many(
            run,
            jobs,
            workers=workers,
            raise_if_all_failed=raise_if_all_failed,
            on_result=_on_result,
        )

    _log("[ideas_review] Aggregating reviews into reviews.csv, idea_summary.csv, report.md...")
    summary = analyze_run(out_dir)
    _log(
        f"[ideas_review] Done: {summary['n_ideas']} ideas ({summary['n_keep_ideas']} keep), "
        f"{summary['n_models']} model(s) -> {out_dir}"
    )
    return summary


# Backwards-compatible alias
score_ideas = review_ideas


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run simplified `ideas_review` on ideas.csv with optional literature review."
    )
    parser.add_argument("--input", required=False, help="Input ideas.csv (or .jsonl/.json)")
    parser.add_argument("--output-dir", default="runs", help="Parent directory for output runs (default: runs)")
    parser.add_argument("--run-id", default=None, help="Custom run folder name (default: timestamped UTC id)")
    parser.add_argument("--resume-run", default=None, help="Existing run directory to resume/append")
    parser.add_argument("--retry-errors", action="store_true", help="Retry previously failed calls when resuming")

    parser.add_argument(
        "--model",
        action="append",
        dest="models",
        default=[],
        help="Repeatable model spec: models.yaml name, 'provider:model_id', or 'model_id@https://endpoint/v1'",
    )
    parser.add_argument("--base-url", default=None, help="OpenAI-compatible remote base URL")
    parser.add_argument(
        "--api-key",
        action="append",
        dest="api_keys",
        default=[],
        help="API key for remote model(s); pass 'KEY' or repeatable 'model_or_provider=KEY'",
    )
    parser.add_argument("--auth-header", default=None, help="Custom auth header name (default: Authorization)")
    parser.add_argument("--auth-prefix", default=None, help="Custom auth header prefix (default: 'Bearer ')")
    parser.add_argument("--timeout", type=int, default=None, help="HTTP timeout in seconds")
    parser.add_argument("--models-yaml", default=None, help="Optional path to models.yaml")
    parser.add_argument("--env-file", default=".env", help="Path to .env file (default: .env)")

    parser.add_argument("--literature-review", default=None, help="Optional literature review text (a few paragraphs)")
    parser.add_argument("--literature-review-file", default=None, help="Path to a text/markdown file with the literature review")
    parser.add_argument(
        "--mock-literature",
        action="store_true",
        help="Inject a built-in mock literature review (off by default)",
    )

    parser.add_argument("--system-prompt", default=None, help="Optional custom system prompt path")
    parser.add_argument("--user-prompt", default=None, help="Optional custom user prompt path")
    parser.add_argument("--repeats", type=int, default=1, help="Evaluations per (idea, model) pair")
    parser.add_argument("--blind-ids", action="store_true", help="Anonymize idea_id to BLIND_001... and shuffle")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for blinding shuffle")
    parser.add_argument("--limit", type=int, default=None, help="Evaluate only the first N ideas")

    parser.add_argument("--temperature", type=float, default=None, help="Override sampling temperature")
    parser.add_argument("--max-tokens", type=int, default=None, help="Override max_tokens")
    parser.add_argument("--workers", type=int, default=8, help="ThreadPool worker count")
    parser.add_argument("--max-calls", type=int, default=None, help="Budget cap for new LLM calls")

    parser.add_argument("--check-models", action="store_true", help="Check model availability and exit")
    parser.add_argument("--dry-run", action="store_true", help="Write prompt preview without calling LLMs")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = parse_args(argv)
    load_dotenv(args.env_file)
    models_cfg = copy.deepcopy(load_models(args.models_yaml))

    default_key, per_target_keys = _parse_api_key_args(args.api_keys, args.models)
    api_key_arg: Optional[str | Dict[str, str]]
    if per_target_keys:
        api_key_arg = dict(per_target_keys)
        if default_key is not None:
            api_key_arg["*"] = default_key
    else:
        api_key_arg = default_key

    if args.check_models:
        if not args.models:
            print("ERROR: Specify at least one --model to check.", file=sys.stderr)
            sys.exit(1)
        checked_names = []
        for raw_name in args.models:
            clean_name, _ = _split_inline_base_url(raw_name)
            base_prov = clean_name.split(":", 1)[0] if ":" in clean_name else None
            eff_key = _resolve_per_model_override(api_key_arg, raw_name, clean_name, base_prov)
            checked_names.append(
                register_remote_model(
                    models_cfg,
                    raw_name,
                    base_url=args.base_url,
                    api_key=eff_key,
                    auth_header=args.auth_header,
                    auth_prefix=args.auth_prefix,
                    timeout=args.timeout,
                )
            )
        rows = check_models(checked_names, models=models_cfg)
        sys.exit(0 if all(r["ok"] for r in rows) else 1)

    if not args.models:
        print("ERROR: Specify at least one --model (e.g. --model mock-a or --model openai:gpt-4o --api-key ...).", file=sys.stderr)
        sys.exit(1)

    if not args.input and not args.resume_run:
        print("ERROR: --input is required unless --resume-run is given.", file=sys.stderr)
        sys.exit(1)

    if args.resume_run:
        run_dir = Path(args.resume_run).resolve()
        run_id = run_dir.name
    else:
        run_id = args.run_id or dt.datetime.now(dt.timezone.utc).strftime("ideas_review_%Y%m%d_%H%M%SZ")
        run_dir = (Path(args.output_dir) / run_id).resolve()

    run_dir.mkdir(parents=True, exist_ok=True)
    input_path = Path(args.input).resolve() if args.input else None
    if input_path is None:
        meta_file = run_dir / "run_meta.json"
        if not meta_file.exists():
            print(f"ERROR: --input not provided and {meta_file} not found.", file=sys.stderr)
            sys.exit(1)
        input_path = Path(json.loads(meta_file.read_text(encoding="utf-8"))["input_path"])

    lit_text = args.literature_review
    if args.literature_review_file:
        lit_text = Path(args.literature_review_file).read_text(encoding="utf-8")

    run = Run(
        run_dir,
        study={"study_id": run_id},
        models=models_cfg,
        max_calls=args.max_calls,
        workers=args.workers,
    )

    summary = review_ideas(
        run,
        models=args.models,
        ideas_path=input_path,
        output_dir=run_dir,
        literature_review=lit_text,
        mock_literature=args.mock_literature,
        system_prompt_path=args.system_prompt,
        user_prompt_path=args.user_prompt,
        replicates=args.repeats,
        blind_ids=args.blind_ids,
        seed=args.seed,
        limit=args.limit,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        workers=args.workers,
        base_url=args.base_url,
        api_key=api_key_arg,
        auth_header=args.auth_header,
        auth_prefix=args.auth_prefix,
        timeout=args.timeout,
        retry_errors=args.retry_errors,
        dry_run=args.dry_run,
    )

    if args.dry_run:
        print(f"DRY RUN complete (literature={summary['literature_mode']}). Preview: {summary['preview_path']}")


if __name__ == "__main__":
    main()
