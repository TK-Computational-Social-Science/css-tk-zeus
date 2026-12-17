"""Simplified `ideas_review` runner integrated with Zeus LLM and Run cache.

Inputs:
- Optional theoretical context text/file (or mocked ONLY when `--mock-theoretical-context` is enabled)
- Optional neighbor-papers CSV (`--compare-csv`) in the `idea_neighbors_all.csv`
  format (augmented with an `abstract` column), against which per-paper
  comparative strengths/weaknesses are produced (one combined batch call per
  target idea by default, or one separate call per paper with `--compare-one-by-one`)
- Ideas CSV (`title`, `intuition`, `mechanism`, `description`, `predicted_direction`;
  other columns such as `intended_quality`, `flaw`, `model`, `call_id` are ignored)
"""

from __future__ import annotations

import argparse
import copy
import datetime as dt
import difflib
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

import requests
import yaml

if __package__ in (None, ""):
    _src_dir = str(Path(__file__).resolve().parents[3])
    if _src_dir not in sys.path:
        sys.path.insert(0, _src_dir)
    __package__ = "zeus.idea_scoring.evidence_based"

from ...config import load_dotenv, load_models
from ...llm import _base_url, _headers, check_models, chat_many, model_config
from ...run import Run
from .analyze_idea_reviews import analyze_run
from .io_utils import (
    MOCK_THEORETICAL_CONTEXT,
    append_jsonl_threadsafe,
    load_comparison_neighbors,
    count_invalid_answers,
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
    extra_body: Optional[Mapping[str, Any]] = None,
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
        and extra_body is None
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
    if extra_body is not None:
        merged_extra = dict(new_mcfg.get("extra_body") or {})
        merged_extra.update(dict(extra_body))
        new_mcfg["extra_body"] = merged_extra

    models[clean_name] = new_mcfg
    return clean_name


_FAMILIES = ("glm", "qwen", "gemma", "mistral", "llama", "deepseek", "gpt", "claude", "phi", "olmo")


def _model_family(name: str) -> Optional[str]:
    low = str(name or "").lower()
    return next((f for f in _FAMILIES if f in low), None)


def _same_family_warnings(in_path: Path, model_names: Sequence[str], mcfg_lookup: Any) -> List[str]:
    """PRELIMINARY RUN (2026-12-17, Yujin): glm-5.3 reviewed ideas written by tk-glm. A model tends to rate text
    from its own family more favourably (self-preference), so the reviewer should come from another family than
    the idea generator (and, downstream, than the pairwise judges). Warning only; the `model` column of the ideas
    CSV is read for this and nothing else."""
    if in_path.suffix.lower() != ".csv":
        return []
    import csv
    with in_path.open("r", encoding="utf-8-sig", newline="") as f:
        writers = {str(r.get("model") or "").strip() for r in csv.DictReader(f)} - {""}
    out = []
    for name in model_names:
        fam = _model_family(name) or _model_family(str(mcfg_lookup(name).get("model") or ""))
        same = sorted(w for w in writers if fam and _model_family(w) == fam)
        if same:
            out.append(f"[sanity] WARN: reviewer '{name}' is from the same model family ({fam}) as the idea "
                       f"writer(s) {', '.join(same)}; prefer a reviewer from another family (self-preference).")
    return out


def _build_raw_record(
    *,
    idea: Dict[str, Any],
    model_name: str,
    mcfg: Dict[str, Any],
    repeat_idx: int,
    theoretical_context_mode: str,
    compared_to_id: str,
    expected_ref_ids: Sequence[str],
    llm_rec: Dict[str, Any],
) -> Dict[str, Any]:
    provider = str(mcfg.get("display_provider") or mcfg.get("provider", llm_rec.get("provider", "")))
    model_id = str(mcfg.get("model", llm_rec.get("model_id", model_name)))

    base = {
        "idea_id": idea["idea_id"],
        "original_idea_id": idea.get("original_idea_id"),
        "idea_title": idea.get("title", ""),
        "idea": {
            k: str(idea.get(k) or "")
            for k in ("title", "intuition", "mechanism", "description", "predicted_direction")
        },
        "model_key": model_name,
        "provider": provider,
        "model_name": model_id,
        "repeat_idx": repeat_idx,
        "compared_to_id": compared_to_id,
        "temperature": llm_rec.get("temperature"),
        "theoretical_context_mode": theoretical_context_mode,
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
    checked = validate_review(parsed, expected_ref_ids=expected_ref_ids)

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


def run_sanity_checks(
    run: Run,
    *,
    in_path: Path,
    sys_prompt_path: Path,
    usr_prompt_path: Path,
    ideas: Sequence[Dict[str, Any]],
    model_names: Sequence[str],
    compare_csv: Optional[str | Path] = None,
    neighbors_by_id: Optional[Mapping[str, List[Dict[str, str]]]] = None,
    workers: Optional[int] = None,
    replicates: int = 1,
    timeout: Optional[int] = None,
    dry_run: bool = False,
    ping_endpoints: bool = True,
    log_fn: Any = None,
) -> Dict[str, Any]:
    """Run fast preflight checks on files, inputs, parameters, credentials, and LLM endpoints."""
    def _log(msg: str) -> None:
        if log_fn is not None:
            log_fn(msg)

    if int(replicates) < 1:
        raise ValueError(f"Sanity check failed: repeats must be >= 1 (got {replicates}).")
    eff_workers = workers if workers is not None else run.workers
    if int(eff_workers) < 1:
        raise ValueError(f"Sanity check failed: workers must be >= 1 (got {eff_workers}).")
    if timeout is not None and int(timeout) <= 0:
        raise ValueError(f"Sanity check failed: timeout must be > 0 (got {timeout}).")

    if not in_path.is_file():
        raise FileNotFoundError(f"Sanity check failed: input ideas file not found: {in_path}")
    if not ideas:
        raise ValueError(f"Sanity check failed: no ideas loaded from {in_path}")
    _log(f"[sanity] OK: input ideas -> {in_path} ({len(ideas)} idea(s))")

    for label, p in (("system prompt", sys_prompt_path), ("user prompt", usr_prompt_path)):
        if not p.is_file():
            raise FileNotFoundError(f"Sanity check failed: {label} template not found: {p}")
    _log(f"[sanity] OK: prompt templates -> {sys_prompt_path.name}, {usr_prompt_path.name}")

    if compare_csv is not None:
        cmp_p = Path(compare_csv)
        if not cmp_p.is_file():
            raise FileNotFoundError(f"Sanity check failed: compare_csv file not found: {cmp_p}")
        nb = neighbors_by_id or {}
        matched_ideas = 0
        matched_papers = 0
        empty_abstracts = 0
        for idea in ideas:
            lookup_id = str(idea.get("original_idea_id") or idea["idea_id"])
            refs = nb.get(lookup_id) or []
            if refs:
                matched_ideas += 1
                matched_papers += len(refs)
                empty_abstracts += sum(1 for r in refs if not str(r.get("abstract") or "").strip())
        if matched_ideas == 0:
            _log(
                f"[sanity] WARN: compare_csv exists ({cmp_p}) but matched 0/{len(ideas)} idea(s); "
                "continuing standalone."
            )
        elif empty_abstracts > 0:
            _log(
                f"[sanity] WARN: compare_csv matched {matched_ideas}/{len(ideas)} ideas "
                f"({matched_papers} papers), but {empty_abstracts} paper(s) have empty abstract."
            )
        else:
            _log(
                f"[sanity] OK: compare_csv matched {matched_ideas}/{len(ideas)} ideas "
                f"({matched_papers} neighbor papers with abstracts)."
            )

    ping_cache: Dict[Tuple[str, Tuple[Tuple[str, str], ...]], Tuple[int, Optional[set[str]]]] = {}
    results: List[Dict[str, Any]] = []

    for name in model_names:
        mcfg, pcfg = model_config(run, name)
        prov = str(mcfg.get("provider") or "")
        model_id = str(mcfg.get("model") or name)

        if pcfg.get("mock"):
            _log(f"[sanity] OK: model '{name}' -> mock (offline)")
            results.append({"model": name, "status": "mock"})
            continue

        base = _base_url(pcfg, prov)
        if not (base.startswith("http://") or base.startswith("https://")):
            raise ValueError(f"Sanity check failed: invalid base_url '{base}' for model '{name}'.")
        headers = _headers(pcfg)

        if dry_run or not ping_endpoints:
            _log(f"[sanity] OK: model '{name}' -> credentials/config ready ({base}, ping skipped)")
            results.append({"model": name, "status": "skipped_ping", "base_url": base})
            continue

        cache_key = (base, tuple(sorted((str(k), str(v)) for k, v in headers.items())))
        if cache_key not in ping_cache:
            ping_timeout = min(10.0, float(timeout or pcfg.get("timeout") or 10.0))
            try:
                resp = requests.get(f"{base}/models", headers=headers, timeout=ping_timeout)
            except requests.RequestException as exc:
                raise ConnectionError(
                    f"Sanity check failed: cannot reach LLM endpoint for '{name}' at {base} "
                    f"({type(exc).__name__}: {exc})"
                ) from exc

            served_ids: Optional[set[str]] = None
            if resp.status_code == 200:
                try:
                    payload = resp.json()
                    if isinstance(payload, dict) and isinstance(payload.get("data"), list):
                        served_ids = {
                            str(item["id"])
                            for item in payload["data"]
                            if isinstance(item, dict) and item.get("id") is not None
                        }
                except ValueError:
                    served_ids = None
            ping_cache[cache_key] = (resp.status_code, served_ids)

        status_code, served_ids = ping_cache[cache_key]
        if status_code in (401, 403):
            raise RuntimeError(
                f"Sanity check failed: authentication rejected (HTTP {status_code}) for '{name}' "
                f"at {base} (check API key / auth header)."
            )
        if status_code >= 500:
            raise ConnectionError(
                f"Sanity check failed: LLM endpoint for '{name}' returned HTTP {status_code} at {base}."
            )
        if status_code == 200:
            if served_ids and model_id not in served_ids:
                low_map = {s.lower(): s for s in served_ids}
                near = [low_map[x] for x in difflib.get_close_matches(model_id.lower(), list(low_map), n=3, cutoff=0.6)]
                hint = f"; similar: {', '.join(near)}" if near else ""
                _log(
                    f"[sanity] WARN: endpoint for '{name}' ({base}) reachable (HTTP 200), "
                    f"but '{model_id}' not listed in /models{hint}"
                )
            else:
                _log(f"[sanity] OK: endpoint for '{name}' ({base}) reachable (HTTP 200)")
        else:
            _log(
                f"[sanity] WARN: endpoint for '{name}' ({base}) reachable "
                f"(GET /models -> HTTP {status_code}), proceeding."
            )
        results.append({"model": name, "status": f"http_{status_code}", "base_url": base})

    return {"ok": True, "models": results}


def review_ideas(
    run: Run,
    models: Sequence[str] | str,
    *,
    ideas_path: Optional[str | Path] = None,
    output_dir: Optional[str | Path] = None,
    compare_csv: Optional[str | Path] = None,
    compare_one_by_one: bool = False,
    theoretical_context: Optional[str] = None,
    mock_theoretical_context: bool = False,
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
    extra_body: Optional[Mapping[str, Any]] = None,
    retry_errors: bool = False,
    dry_run: bool = False,
    sanity_check: bool = True,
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
    if not in_path.is_file():
        raise FileNotFoundError(f"Input ideas file not found: {in_path}")

    sys_p_path = Path(system_prompt_path) if system_prompt_path is not None else DEFAULT_SYSTEM_PROMPT_PATH
    usr_p_path = Path(user_prompt_path) if user_prompt_path is not None else DEFAULT_USER_PROMPT_PATH
    if not sys_p_path.is_file():
        raise FileNotFoundError(f"System prompt template not found: {sys_p_path}")
    if not usr_p_path.is_file():
        raise FileNotFoundError(f"User prompt template not found: {usr_p_path}")

    if any(x is not None for x in (base_url, api_key, auth_header, auth_prefix, timeout, extra_body)) or any(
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
                extra_body=extra_body,
            )
        )

    _log(f"[ideas_review] Loading ideas from {in_path}...")
    system_tmpl, user_tmpl = load_prompt_pair(sys_p_path, usr_p_path)

    ideas_raw = load_ideas(in_path)
    if limit is not None and limit > 0:
        ideas_raw = ideas_raw[:limit]
    if not ideas_raw:
        raise ValueError(f"No ideas loaded from {in_path}")
    ideas = prepare_ideas_for_run(ideas_raw, blind_ids=blind_ids, seed=seed)

    neighbors_by_id = load_comparison_neighbors(compare_csv)

    if sanity_check:
        run_sanity_checks(
            run,
            in_path=in_path,
            sys_prompt_path=sys_p_path,
            usr_prompt_path=usr_p_path,
            ideas=ideas,
            model_names=model_names,
            compare_csv=compare_csv,
            neighbors_by_id=neighbors_by_id,
            workers=workers,
            replicates=replicates,
            timeout=timeout,
            dry_run=dry_run,
            ping_endpoints=True,
            log_fn=_log,
        )

    for msg in _same_family_warnings(in_path, model_names, mcfg_lookup=lambda n: model_config(run, n)[0]):
        _log(msg)

    out_dir = Path(output_dir).resolve() if output_dir is not None else (run.dir / "ideas_review").resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    if theoretical_context is not None and theoretical_context.strip():
        eff_ctx: Optional[str] = theoretical_context.strip()
        ctx_mode = "provided"
    elif mock_theoretical_context:
        eff_ctx = MOCK_THEORETICAL_CONTEXT
        ctx_mode = "mock"
    else:
        eff_ctx = None
        ctx_mode = "none"

    mcfg_by_name: Dict[str, Dict[str, Any]] = {}
    for name in model_names:
        mcfg, _ = model_config(run, name)
        mcfg_by_name[name] = mcfg

    # Build per-task prompt units: (idea, compared_to_id, refs_for_call, system_p, user_p)
    unit_list: List[Tuple[Dict[str, Any], str, List[Dict[str, Any]], str, str]] = []
    matched_ref_count = 0
    for idea in ideas:
        lookup_id = str(idea.get("original_idea_id") or idea["idea_id"])
        refs = list(neighbors_by_id.get(lookup_id, [])) if neighbors_by_id else []
        matched_ref_count += len(refs)
        if refs and compare_one_by_one:
            for ref in refs:
                sp, up = build_idea_prompts(
                    system_tmpl, user_tmpl, idea, theoretical_context=eff_ctx, comparison_papers=[ref]
                )
                unit_list.append((idea, ref["ref_id"], [ref], sp, up))
        else:
            sp, up = build_idea_prompts(
                system_tmpl, user_tmpl, idea, theoretical_context=eff_ctx, comparison_papers=refs
            )
            unit_list.append((idea, "", refs, sp, up))

    (out_dir / "run_meta.json").write_text(
        json.dumps(
            {
                "input_path": str(in_path.resolve()),
                "models": model_names,
                "replicates": max(1, int(replicates)),
                "limit": limit,
                "blind_ids": blind_ids,
                "theoretical_context_mode": ctx_mode,
                "compare_csv": str(Path(compare_csv).resolve()) if compare_csv else None,
                "compare_one_by_one": bool(compare_one_by_one and neighbors_by_id),
                "n_matched_comparison_papers": matched_ref_count,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    if dry_run:
        preview_path = out_dir / "dry_run_prompt_preview.txt"
        _, _, _, sp, up = unit_list[0]
        preview_path.write_text(f"=== SYSTEM ===\n{sp}\n\n=== USER ===\n{up}\n", encoding="utf-8")
        return {
            "dry_run": True,
            "run_dir": str(out_dir),
            "preview_path": str(preview_path),
            "n_ideas": len(ideas),
            "n_models": len(model_names),
            "n_matched_comparison_papers": matched_ref_count,
            "theoretical_context_mode": ctx_mode,
        }

    raw_jsonl_path = out_dir / "reviews_raw.jsonl"
    completed = load_completed_keys(raw_jsonl_path, retry_errors=retry_errors)
    invalid_before = count_invalid_answers(raw_jsonl_path) if retry_errors else {}
    repeats = max(1, int(replicates))

    jobs: List[Dict[str, Any]] = []
    meta: List[Tuple[Dict[str, Any], str, int, str, List[str]]] = []
    skipped = 0
    for name in model_names:
        for rep in range(repeats):
            for idea, cmp_id, refs_for_call, sp, up in unit_list:
                if (idea["idea_id"], name, rep, cmp_id) in completed:
                    skipped += 1
                    continue
                expected_ids = [r["ref_id"] for r in refs_for_call]
                hint = (
                    {"compare_refs": [{"idea_id": r["ref_id"], "title": r["title"]} for r in refs_for_call]}
                    if refs_for_call
                    else None
                )
                # a re-ask after n unparseable answers is sent as Zeus replicate rep + 1000 * n, so that it is a
                # new request and not the cached broken answer (see count_invalid_answers)
                n_bad = invalid_before.get((idea["idea_id"], name, rep, cmp_id), 0)
                jobs.append({
                    "model": name,
                    "stage": "ideas_review",
                    "replicate": rep + 1000 * n_bad,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "hint": hint,
                    "messages": [
                        {"role": "system", "content": sp},
                        {"role": "user", "content": up},
                    ],
                })
                meta.append((idea, name, rep, cmp_id, expected_ids))

    _log("=" * 70)
    _log(f" Output Dir  : {out_dir}")
    _log(f" Ideas       : {len(ideas)} (limit={limit}, blind_ids={blind_ids})")
    _log(f" Models      : {model_names} (repeats={repeats})")
    _log(f" TheoContext : {ctx_mode}")
    _log(f" Comparisons : {matched_ref_count} paper(s) (one_by_one={bool(compare_one_by_one and neighbors_by_id)})")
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
            idea, name, rep, cmp_id, expected_ids = meta[job_idx]
            record = _build_raw_record(
                idea=idea,
                model_name=name,
                mcfg=mcfg_by_name[name],
                repeat_idx=rep,
                theoretical_context_mode=ctx_mode,
                compared_to_id=cmp_id,
                expected_ref_ids=expected_ids,
                llm_rec=llm_rec,
            )
            append_jsonl_threadsafe(raw_jsonl_path, record)
            pr = record["parsed_review"]
            pair_tag = f" | vs={cmp_id}" if cmp_id else ""
            if record["schema_valid"] and pr:
                n_cmp = len(pr.get("comparisons") or [])
                cmp_info = f" cmps={n_cmp}" if n_cmp else ""
                status = (
                    f"decision={pr['decision']} mean={record['mean_score']} "
                    f"(T={pr['theoretical_grounding']}, M={pr['methodology']}, "
                    f"L={pr['logical_consistency']}, ethical={pr['ethical_compliance']}{cmp_info})"
                )
            else:
                status = f"INVALID/ERROR ({record['error'] or record['validation_errors']})"
            _log(
                f"  [{done_count}/{total_jobs}] [{name} | rep={rep} | {idea['idea_id']}{pair_tag}] "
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
        f"{summary['n_models']} model(s), {summary['n_comparisons']} comparison(s) -> {out_dir}"
    )
    return summary


# Backwards-compatible alias
score_ideas = review_ideas


_CONFIG_ALIASES = {
    "model": "models",
    "ideas_path": "input",
    "replicates": "repeats",
    "api_key": "api_keys",
    "system_prompt_path": "system_prompt",
    "user_prompt_path": "user_prompt",
}

_CONFIG_BOOL_KEYS = {
    "retry_errors",
    "blind_ids",
    "compare_one_by_one",
    "mock_theoretical_context",
    "check_models",
    "dry_run",
    "skip_sanity_check",
}

_CONFIG_ALLOWED_KEYS = {
    "input",
    "output_dir",
    "run_id",
    "resume_run",
    "limit",
    "repeats",
    "seed",
    "models",
    "base_url",
    "api_keys",
    "auth_header",
    "auth_prefix",
    "timeout",
    "models_yaml",
    "env_file",
    "extra_body",
    "compare_csv",
    "theoretical_context",
    "theoretical_context_file",
    "system_prompt",
    "user_prompt",
    "temperature",
    "max_tokens",
    "workers",
    "max_calls",
    *_CONFIG_BOOL_KEYS,
}


def load_run_config(config_path: str | Path) -> Dict[str, Any]:
    """Load and validate a YAML (or JSON) config file for `run_idea_review.py`."""
    p = Path(config_path)
    if not p.exists():
        raise FileNotFoundError(f"Config file not found: {p}")
    raw = yaml.safe_load(p.read_text(encoding="utf-8-sig"))
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ValueError(f"Config file {p} must define a YAML mapping (key: value) at top level.")

    normalized: Dict[str, Any] = {}
    unknown: List[str] = []
    for k, v in raw.items():
        if str(k).startswith(("_", "$")):
            continue
        key = str(k).strip().replace("-", "_")
        key = _CONFIG_ALIASES.get(key, key)
        if key not in _CONFIG_ALLOWED_KEYS:
            unknown.append(str(k))
            continue
        if key in _CONFIG_BOOL_KEYS and not isinstance(v, bool):
            raise ValueError(f"Config key '{k}' must be a boolean (true/false), got {type(v).__name__}.")
        normalized[key] = v

    if unknown:
        raise ValueError(
            f"Unknown key(s) in config {p}: {sorted(unknown)}. "
            f"Valid keys: {sorted(_CONFIG_ALLOWED_KEYS)}"
        )

    if "models" in normalized and normalized["models"] is not None:
        m = normalized["models"]
        if isinstance(m, str):
            normalized["models"] = [m] if m.strip() else []
        elif isinstance(m, list):
            normalized["models"] = [str(x) for x in m if str(x).strip()]
        else:
            raise ValueError("Config key 'models' must be a string or list of strings.")

    if "extra_body" in normalized and normalized["extra_body"] is not None:
        if not isinstance(normalized["extra_body"], Mapping):
            raise ValueError("Config key 'extra_body' must be a mapping/object.")

    cfg_dir = p.resolve().parent
    for path_key in (
        "input",
        "models_yaml",
        "env_file",
        "compare_csv",
        "theoretical_context_file",
        "system_prompt",
        "user_prompt",
        "resume_run",
    ):
        raw_val = normalized.get(path_key)
        if isinstance(raw_val, str) and raw_val.strip():
            cand = Path(raw_val)
            if not cand.is_absolute() and not cand.exists():
                rel_to_cfg = (cfg_dir / cand).resolve()
                if rel_to_cfg.exists():
                    normalized[path_key] = str(rel_to_cfg)

    return normalized


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    pre = argparse.ArgumentParser(add_help=False)
    pre.add_argument("--config", default=None)
    pre_args, _ = pre.parse_known_args(argv)
    cfg = load_run_config(pre_args.config) if pre_args.config else {}

    epilog = """Examples:
  1) Offline test with mock models on the first 3 ideas:
     python python/src/zeus/idea_scoring/evidence_based/run_idea_review.py \\
       --input tests/idea_test_set/affective_polarization/tk-glm/ideas.csv \\
       --model mock-a --model mock-b --limit 3

  2) Remote OpenAI-compatible model with explicit API key and mock theoretical context:
     python python/src/zeus/idea_scoring/evidence_based/run_idea_review.py \\
       --input tests/idea_test_set/affective_polarization/tk-glm/ideas.csv \\
       --model glm-5.3 --base-url https://api.example.com/v1 --api-key YOUR_KEY \\
       --mock-theoretical-context --limit 5

  3) Comparative evaluation against neighbor abstracts CSV (1 batch call/idea):
     python python/src/zeus/idea_scoring/evidence_based/run_idea_review.py \\
       --input tests/idea_test_set/affective_polarization/tk-glm/ideas.csv \\
       --compare-csv python/src/zeus/idea_scoring/embedding_novelty/reports/idea_neighbors_all.csv \\
       --limit 3 --model mock-a

  4) One-by-one comparative evaluation (1 separate LLM call per neighbor paper):
     python python/src/zeus/idea_scoring/evidence_based/run_idea_review.py \\
       --input tests/idea_test_set/affective_polarization/tk-glm/ideas.csv \\
       --compare-csv python/src/zeus/idea_scoring/embedding_novelty/reports/idea_neighbors_all.csv \\
       --compare-one-by-one --limit 3 --model mock-a

  5) Resume an interrupted run (retrying previous errors):
     python python/src/zeus/idea_scoring/evidence_based/run_idea_review.py \\
       --resume-run python/runs/ideas_review_20261216_105007Z --model glm-5.3 --retry-errors

  6) Run from a YAML config file (CLI flags override any field in config.yaml):
     python python/src/zeus/idea_scoring/evidence_based/run_idea_review.py \\
       --config python/src/zeus/idea_scoring/evidence_based/example_config.yaml --limit 3

Python module integration (inside Zeus):
  import zeus
  from zeus.idea_scoring.evidence_based.run_idea_review import review_ideas

  run = zeus.start_run("study.yaml")
  summary = review_ideas(run, models=["tk-mistral", "tk-gemma"], compare_csv="idea_neighbors_all.csv")
"""
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate survey-experiment research ideas (ideas_review step) using Zeus LLMs.\n\n"
            "Reads ideas from CSV (only idea_id, title, intuition, mechanism, description,\n"
            "predicted_direction; all other columns such as intended_quality/flaw are ignored).\n"
            "Outputs reviews_raw.jsonl, reviews.csv, idea_summary.csv, report.md, and\n"
            "(when --compare-csv is used) comparisons.csv."
        ),
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    io_grp = parser.add_argument_group("Input, output & subsetting")
    io_grp.add_argument(
        "--config",
        default=None,
        help="Path to a YAML config file with run parameters (CLI flags override config values).",
    )
    io_grp.add_argument(
        "--input",
        required=False,
        help="Path to input ideas file (.csv, .jsonl, or .json). Required unless --resume-run is used.",
    )
    io_grp.add_argument(
        "--output-dir",
        default="runs",
        help="Parent directory where a timestamped run folder is created (default: runs).",
    )
    io_grp.add_argument(
        "--run-id",
        default=None,
        help="Custom subfolder name inside --output-dir (default: ideas_review_YYYYMMDD_HHMMSSZ).",
    )
    io_grp.add_argument(
        "--resume-run",
        default=None,
        help="Path to an existing run folder to resume; already-completed reviews are skipped.",
    )
    io_grp.add_argument(
        "--retry-errors",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="With --resume-run, re-run calls that previously recorded an error.",
    )
    io_grp.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Evaluate only the first N ideas from --input (useful for quick smoke tests).",
    )
    io_grp.add_argument(
        "--repeats",
        type=int,
        default=1,
        help="Number of independent review replicates per (idea, model) pair (default: 1).",
    )
    io_grp.add_argument(
        "--blind-ids",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Replace idea_id with BLIND_001... and shuffle presentation order deterministically.",
    )
    io_grp.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Random seed used when --blind-ids shuffles ideas (default: 42).",
    )

    mdl_grp = parser.add_argument_group("Models & remote API configuration")
    mdl_grp.add_argument(
        "--model",
        action="append",
        dest="models",
        default=None,
        help=(
            "Repeatable model specification: a short name from models.yaml ('tk-mistral', 'mock-a'), "
            "'provider:model_id' ('openai:gpt-4o', 'bifrost:vllm/Qwen3.6-27B'), or "
            "'model_id@https://endpoint/v1'."
        ),
    )
    mdl_grp.add_argument(
        "--base-url",
        default=None,
        help="Base URL for an arbitrary OpenAI-compatible remote endpoint (e.g. https://api.deepseek.com/v1).",
    )
    mdl_grp.add_argument(
        "--api-key",
        action="append",
        dest="api_keys",
        default=None,
        help=(
            "API key for remote model(s) kept in memory only (never saved to disk). "
            "Pass 'KEY' for all models, or repeat 'model_or_provider=KEY'."
        ),
    )
    mdl_grp.add_argument(
        "--auth-header",
        default=None,
        help="Custom HTTP authentication header name (default: Authorization).",
    )
    mdl_grp.add_argument(
        "--auth-prefix",
        default=None,
        help="Custom prefix before the API key in the auth header (default: 'Bearer ').",
    )
    mdl_grp.add_argument(
        "--timeout",
        type=int,
        default=None,
        help="HTTP request timeout in seconds for remote model calls.",
    )
    mdl_grp.add_argument(
        "--models-yaml",
        default=None,
        help="Path to a custom models.yaml (defaults to ./models.yaml or Zeus's built-in models.yaml).",
    )
    mdl_grp.add_argument(
        "--env-file",
        default=".env",
        help="Path to .env file holding provider keys/URLs (default: .env).",
    )

    cmp_grp = parser.add_argument_group("Comparative evaluation (optional)")
    cmp_grp.add_argument(
        "--compare-csv",
        default=None,
        help=(
            "Optional neighbors CSV file (format: embedding_novelty/reports/idea_neighbors_all.csv "
            "extended with an `abstract` column; leading `#` comment lines are skipped). Rows are matched "
            "to each target idea by `idea_id`, deduplicated by `arxiv_id`, and their `title` + `abstract` "
            "are compared against the target idea to produce `comparisons` in JSON and comparisons.csv. "
            "If omitted or missing/empty, runs in standalone mode."
        ),
    )
    cmp_grp.add_argument(
        "--compare-one-by-one",
        action=argparse.BooleanOptionalAction,
        default=False,
        help=(
            "Only used with --compare-csv: run a separate LLM call for each matched neighbor paper "
            "instead of one combined batch call per target idea (default: batch)."
        ),
    )

    ctx_grp = parser.add_argument_group("Theoretical context input (optional, off by default)")
    ctx_grp.add_argument(
        "--theoretical-context",
        default=None,
        help="Inline theoretical context text (a few paragraphs) passed in <theoretical_context>.",
    )
    ctx_grp.add_argument(
        "--theoretical-context-file",
        default=None,
        help="Path to a .txt/.md file containing the theoretical context text.",
    )
    ctx_grp.add_argument(
        "--mock-theoretical-context",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Inject a built-in 2-paragraph mock theoretical context for testing (off by default).",
    )

    inf_grp = parser.add_argument_group("Prompts, decoding & execution control")
    inf_grp.add_argument(
        "--system-prompt",
        default=None,
        help="Override path to system prompt template (default: prompts/idea_review_system.txt).",
    )
    inf_grp.add_argument(
        "--user-prompt",
        default=None,
        help="Override path to user prompt template (default: prompts/idea_review_user.txt).",
    )
    inf_grp.add_argument(
        "--temperature",
        type=float,
        default=None,
        help="Override model sampling temperature (defaults to each model's setting in models.yaml).",
    )
    inf_grp.add_argument(
        "--max-tokens",
        type=int,
        default=None,
        help="Override max output tokens (reasoning models may need e.g. 8192-32768).",
    )
    inf_grp.add_argument(
        "--workers",
        type=int,
        default=8,
        help="Maximum parallel worker threads for LLM calls (default: 8).",
    )
    inf_grp.add_argument(
        "--max-calls",
        type=int,
        default=None,
        help="Safety cap on total new LLM calls in this run.",
    )
    inf_grp.add_argument(
        "--extra-body",
        default=None,
        help=(
            "Optional JSON object merged into the chat/completions request body "
            "(e.g. '{\"chat_template_kwargs\": {\"enable_thinking\": false}}')."
        ),
    )
    inf_grp.add_argument(
        "--check-models",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Verify that the specified --model names are served by their providers and exit (no cost).",
    )
    inf_grp.add_argument(
        "--dry-run",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Render prompts and write dry_run_prompt_preview.txt without calling any LLM.",
    )
    inf_grp.add_argument(
        "--skip-sanity-check",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Skip preflight sanity checks (file checks and LLM endpoint /models ping).",
    )

    scalar_defaults = {
        k: v
        for k, v in cfg.items()
        if k not in {"models", "api_keys", "extra_body"}
    }
    if scalar_defaults:
        parser.set_defaults(**scalar_defaults)

    args = parser.parse_args(argv)
    args.config = pre_args.config
    if args.models is None:
        args.models = list(cfg.get("models") or [])
    args.config_api_key = cfg.get("api_keys") if args.api_keys is None else None
    if args.extra_body is not None:
        parsed_eb = json.loads(args.extra_body)
        if not isinstance(parsed_eb, Mapping):
            raise ValueError("--extra-body must be a JSON object.")
        args.extra_body = dict(parsed_eb)
    elif cfg.get("extra_body") is not None:
        args.extra_body = dict(cfg["extra_body"])

    return args


def _resolve_cli_or_config_api_keys(
    cli_api_keys: Optional[Sequence[str]],
    config_api_key: Any,
    model_specs: Sequence[str],
) -> Optional[str | Dict[str, str]]:
    if cli_api_keys is not None:
        raw_list = list(cli_api_keys)
    elif config_api_key is None:
        return None
    elif isinstance(config_api_key, Mapping):
        return {str(k): str(v) for k, v in config_api_key.items() if str(v).strip()}
    elif isinstance(config_api_key, str):
        return config_api_key.strip() or None
    elif isinstance(config_api_key, Sequence):
        raw_list = [str(x) for x in config_api_key]
    else:
        raise ValueError("Config key 'api_keys' must be a string, list of strings, or object mapping.")

    default_key, per_target_keys = _parse_api_key_args(raw_list, model_specs)
    if per_target_keys:
        out: Dict[str, str] = dict(per_target_keys)
        if default_key is not None:
            out["*"] = default_key
        return out
    return default_key


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = parse_args(argv)
    if args.models_yaml and not Path(args.models_yaml).is_file():
        print(f"ERROR: --models-yaml file not found: {args.models_yaml}", file=sys.stderr)
        sys.exit(1)
    if args.env_file and args.env_file != ".env" and not Path(args.env_file).is_file():
        print(f"ERROR: --env-file not found: {args.env_file}", file=sys.stderr)
        sys.exit(1)

    load_dotenv(args.env_file)
    models_cfg = copy.deepcopy(load_models(args.models_yaml))

    api_key_arg = _resolve_cli_or_config_api_keys(args.api_keys, args.config_api_key, args.models)

    if args.check_models:
        if not args.models:
            print("ERROR: Specify at least one --model to check.", file=sys.stderr)
            sys.exit(1)
        checked_names = []
        for raw_name in args.models:
            clean_name, _ = _split_inline_base_url(raw_name)
            base_prov = clean_name.split(":", 1)[0] if ":" in clean_name else None
            eff_url = _resolve_per_model_override(args.base_url, raw_name, clean_name, base_prov)
            eff_key = _resolve_per_model_override(api_key_arg, raw_name, clean_name, base_prov)
            checked_names.append(
                register_remote_model(
                    models_cfg,
                    raw_name,
                    base_url=eff_url,
                    api_key=eff_key,
                    auth_header=args.auth_header,
                    auth_prefix=args.auth_prefix,
                    timeout=args.timeout,
                    extra_body=args.extra_body,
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
        if not run_dir.is_dir():
            print(f"ERROR: --resume-run directory not found: {run_dir}", file=sys.stderr)
            sys.exit(1)
        run_id = run_dir.name
    else:
        run_id = args.run_id or dt.datetime.now(dt.timezone.utc).strftime("ideas_review_%Y%m%d_%H%M%SZ")
        run_dir = (Path(args.output_dir) / run_id).resolve()

    input_path = Path(args.input).resolve() if args.input else None
    if input_path is None:
        meta_file = run_dir / "run_meta.json"
        if not meta_file.exists():
            print(f"ERROR: --input not provided and {meta_file} not found.", file=sys.stderr)
            sys.exit(1)
        input_path = Path(json.loads(meta_file.read_text(encoding="utf-8"))["input_path"])
    elif not input_path.is_file():
        print(f"ERROR: --input file not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    ctx_text = args.theoretical_context
    if args.theoretical_context_file:
        ctx_file = Path(args.theoretical_context_file)
        if not ctx_file.is_file():
            print(f"ERROR: --theoretical-context-file not found: {ctx_file}", file=sys.stderr)
            sys.exit(1)
        ctx_text = ctx_file.read_text(encoding="utf-8")

    run_dir.mkdir(parents=True, exist_ok=True)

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
        compare_csv=args.compare_csv,
        compare_one_by_one=args.compare_one_by_one,
        theoretical_context=ctx_text,
        mock_theoretical_context=args.mock_theoretical_context,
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
        extra_body=args.extra_body,
        retry_errors=args.retry_errors,
        dry_run=args.dry_run,
        sanity_check=not args.skip_sanity_check,
    )

    if args.dry_run:
        print(f"DRY RUN complete (theoretical_context={summary['theoretical_context_mode']}). Preview: {summary['preview_path']}")


if __name__ == "__main__":
    main()
