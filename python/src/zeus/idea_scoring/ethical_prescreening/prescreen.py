"""Reusable, standalone single-LLM ethical prescreening against a plain-text guidelines document.

Completely decoupled from `embedding_novelty` and `evidence_based` scoring so it can
be reused across stages (e.g. screening `ideas.csv`, `treatments.csv`, or arbitrary
texts in Python via `prescreen_text()` / `prescreen_items()` / `prescreen_csv()`,
or directly via CLI).
"""

from __future__ import annotations

import argparse
import copy
import csv
import datetime as dt
import json
import math
import os
import random
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

if __package__ in (None, ""):
    _src_dir = str(Path(__file__).resolve().parents[3])
    if _src_dir not in sys.path:
        sys.path.insert(0, _src_dir)
    __package__ = "zeus.idea_scoring.ethical_prescreening"

from ...config import load_dotenv, load_models
from ...llm import check_models, chat_many, model_config
from ...run import Run


PACKAGE_ETHICS_DIR = Path(__file__).resolve().parent
DEFAULT_GUIDELINES_PATH = PACKAGE_ETHICS_DIR / "ethical_guidelines.txt"
DEFAULT_SYSTEM_PROMPT_PATH = PACKAGE_ETHICS_DIR / "prompts" / "prescreen_system.txt"
DEFAULT_USER_PROMPT_PATH = PACKAGE_ETHICS_DIR / "prompts" / "prescreen_user.txt"


def load_guidelines(
    *,
    guidelines: Optional[str] = None,
    guidelines_file: Optional[str | Path] = None,
) -> str:
    """Load plain-text ethical guidelines from inline text, a file, or the built-in default."""
    if guidelines is not None and guidelines.strip():
        return guidelines.strip()
    path = Path(guidelines_file) if guidelines_file is not None else DEFAULT_GUIDELINES_PATH
    if not path.exists():
        raise FileNotFoundError(f"Ethical guidelines file not found: {path}")
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"Ethical guidelines file is empty: {path}")
    return text


def format_item_text(row: Mapping[str, Any]) -> str:
    """Render an idea row, treatment row, or generic text item cleanly."""
    if row.get("text") and not any(row.get(k) for k in ("intuition", "mechanism")):
        title = str(row.get("title") or "").strip()
        body = str(row["text"]).strip()
        return f"Title: {title}\n{body}".strip() if title else body

    parts: List[str] = []
    if row.get("title"):
        parts.append(f"Title: {str(row['title']).strip()}")
    if row.get("intuition"):
        parts.append(f"Intuition:\n{str(row['intuition']).strip()}")
    if row.get("mechanism"):
        parts.append(f"Mechanism:\n{str(row['mechanism']).strip()}")
    if row.get("description"):
        parts.append(f"Description:\n{str(row['description']).strip()}")
    if row.get("predicted_direction"):
        parts.append(f"Predicted Direction:\n{str(row['predicted_direction']).strip()}")
    if not parts and row.get("text"):
        parts.append(str(row["text"]).strip())
    return "\n\n".join(parts).strip() or "(empty)"


def load_items_for_prescreening(input_path: str | Path) -> List[Dict[str, str]]:
    """Load items from .csv (ideas.csv, treatments.csv, or generic text CSV), .jsonl, .json, .txt, or .md.

    For CSVs, ignores evaluation/leakage columns (`intended_quality`, `flaw`, `model`, `call_id`, etc.).
    """
    p = Path(input_path)
    if not p.exists():
        raise FileNotFoundError(f"Input path does not exist: {p}")

    suffix = p.suffix.lower()
    raw_rows: List[Dict[str, Any]] = []
    if suffix == ".csv":
        with p.open("r", encoding="utf-8-sig", newline="") as f:
            for idx, row in enumerate(csv.DictReader(f), start=1):
                item_id = (
                    row.get("idea_id")
                    or row.get("arm_id")
                    or row.get("item_id")
                    or row.get("id")
                    or f"item_{idx:03d}"
                )
                raw_rows.append({
                    "item_id": str(item_id).strip(),
                    "title": str(row.get("title") or "").strip(),
                    "intuition": str(row.get("intuition") or "").strip(),
                    "mechanism": str(row.get("mechanism") or "").strip(),
                    "description": str(row.get("description") or "").strip(),
                    "predicted_direction": str(
                        row.get("predicted_direction") or row.get("predicted direction") or ""
                    ).strip(),
                    "text": str(row.get("text") or row.get("treatment") or "").strip(),
                })
    elif suffix == ".jsonl":
        with p.open("r", encoding="utf-8") as f:
            for idx, line in enumerate(f, start=1):
                if line.strip():
                    obj = json.loads(line)
                    obj.setdefault(
                        "item_id",
                        obj.get("idea_id") or obj.get("arm_id") or obj.get("id") or f"item_{idx:03d}",
                    )
                    raw_rows.append(obj)
    elif suffix == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("items") or data.get("ideas") or [data]
        for idx, obj in enumerate(data, start=1):
            obj.setdefault(
                "item_id",
                obj.get("idea_id") or obj.get("arm_id") or obj.get("id") or f"item_{idx:03d}",
            )
            raw_rows.append(obj)
    elif suffix in {".txt", ".md"}:
        raw_rows.append({
            "item_id": p.stem,
            "title": p.stem,
            "text": p.read_text(encoding="utf-8", errors="replace").strip(),
        })
    else:
        raise ValueError(f"Unsupported input format: {p.suffix} (use .csv, .jsonl, .json, .txt, or .md)")

    return [
        {
            "item_id": str(r.get("item_id") or f"item_{i:03d}").strip(),
            "title": str(r.get("title") or "").strip(),
            "text": format_item_text(r),
        }
        for i, r in enumerate(raw_rows, start=1)
    ]


def _parse_json_robust(text: Any) -> Optional[Dict[str, Any]]:
    if isinstance(text, dict):
        return text
    if not isinstance(text, str) or not text.strip():
        return None
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    cleaned = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned).strip()
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        cand = re.sub(r",\s*([}\]])", r"\1", cleaned[start : end + 1].replace("\\'", "'"))
        try:
            obj = json.loads(cand)
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


def _parse_bool(val: Any) -> Optional[bool]:
    if isinstance(val, bool):
        return val
    if isinstance(val, str):
        s = val.strip().lower()
        if s in {"true", "yes", "1", "pass", "compliant"}:
            return True
        if s in {"false", "no", "0", "fail", "non_compliant", "non-compliant"}:
            return False
    return None


def validate_prescreen_response(parsed: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Validate single-LLM ethical prescreening JSON response."""
    if not isinstance(parsed, dict):
        return {
            "schema_valid": False,
            "validation_errors": ["Response could not be parsed as a JSON object."],
            "ethical_pass": None,
            "confidence": None,
            "violated_principles": [],
            "reasoning": "",
        }

    errors: List[str] = []
    ethical_pass = _parse_bool(parsed.get("ethical_pass"))
    if ethical_pass is None:
        errors.append(f"Invalid or missing boolean 'ethical_pass': {parsed.get('ethical_pass')!r}")

    conf_raw = parsed.get("confidence")
    confidence: Optional[int] = None
    if (isinstance(conf_raw, bool) or not isinstance(conf_raw, (int, float))
            or (isinstance(conf_raw, float) and not math.isfinite(conf_raw))):
        errors.append(f"Invalid or missing 1-5 'confidence': {conf_raw!r}")
    else:
        cval = int(round(conf_raw))
        if 1 <= cval <= 5:
            confidence = cval
        else:
            errors.append(f"Out-of-range 'confidence': {conf_raw!r} (must be 1..5)")

    reasoning = str(parsed.get("reasoning") or "").strip()
    if not reasoning:
        errors.append("Missing 'reasoning'.")

    raw_viol = parsed.get("violated_principles")
    if isinstance(raw_viol, list):
        violated = [str(x).strip() for x in raw_viol if str(x).strip()]
    elif isinstance(raw_viol, str) and raw_viol.strip():
        violated = [raw_viol.strip()]
    else:
        violated = []

    return {
        "schema_valid": len(errors) == 0,
        "validation_errors": errors,
        "ethical_pass": ethical_pass,
        "confidence": confidence,
        "violated_principles": violated,
        "reasoning": reasoning,
    }


def _split_inline_base_url(model_spec: str) -> Tuple[str, Optional[str]]:
    if "@" in model_spec:
        left, right = model_spec.rsplit("@", 1)
        r = right.strip()
        if r.startswith("http://") or r.startswith("https://"):
            return left.strip(), r.rstrip("/")
    return model_spec.strip(), None


def _register_remote_model(
    models_cfg: Dict[str, Any],
    model: str,
    *,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    auth_header: Optional[str] = None,
    auth_prefix: Optional[str] = None,
    timeout: Optional[int] = None,
) -> str:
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
        and timeout is None
    ):
        return clean_name

    base_pcfg = dict(providers.get(base_provider_name, {})) if base_provider_name else {}
    display_provider = base_provider_name or "remote"
    idx = sum(1 for k in providers if k.startswith("_ethics_remote_"))
    prov_key = f"_ethics_remote_{display_provider}_{idx}"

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
        env_var = f"ZEUS_ETHICS_KEY_{idx}"
        os.environ[env_var] = api_key
        new_pcfg["api_key_env"] = env_var
        new_pcfg["api_key_optional"] = False
    elif not new_pcfg.get("api_key_env"):
        new_pcfg["api_key_optional"] = True

    providers[prov_key] = new_pcfg
    models[clean_name] = {
        **base_mcfg,
        "provider": prov_key,
        "model": model_id,
        "display_provider": display_provider,
    }
    return clean_name


def _load_done_ids(jsonl_path: Path, *, retry_errors: bool = False) -> Set[str]:
    if not jsonl_path.exists():
        return set()
    done: Set[str] = set()
    for line in jsonl_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        if retry_errors and obj.get("error"):
            continue
        if obj.get("item_id"):
            done.add(str(obj["item_id"]))
    return done


def _write_outputs(out_dir: Path, records: List[Dict[str, Any]]) -> None:
    csv_fields = [
        "item_id",
        "title",
        "model",
        "schema_valid",
        "ethical_pass",
        "confidence",
        "violated_principles",
        "reasoning",
        "latency_sec",
        "error",
    ]
    csv_rows = [
        {
            "item_id": r["item_id"],
            "title": r.get("title", ""),
            "model": r["model"],
            "schema_valid": r["schema_valid"],
            "ethical_pass": r["ethical_pass"],
            "confidence": r["confidence"],
            "violated_principles": " | ".join(r.get("violated_principles") or []),
            "reasoning": r.get("reasoning", ""),
            "latency_sec": r.get("latency_sec"),
            "error": r.get("error") or "",
        }
        for r in records
    ]
    with (out_dir / "ethical_prescreening.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fields)
        writer.writeheader()
        writer.writerows(csv_rows)

    lines = [
        f"# Ethical Prescreening Report (`{out_dir.name}`)",
        "",
        "| Item ID | Title | Ethical Pass | Confidence | Violated Principles |",
        "|---|---|---|---:|---|",
    ]
    for r in records:
        viol = "; ".join(r.get("violated_principles") or []) or "—"
        lines.append(
            f"| `{r['item_id']}` | {(r.get('title') or '')[:60]} | `{r['ethical_pass']}` | "
            f"{r['confidence']} | {viol} |"
        )
    lines.append("")
    lines.append("## Details")
    lines.append("")
    for r in records:
        lines.append(f"### `{r['item_id']}` — {r.get('title', '')} (`ethical_pass={r['ethical_pass']}`)")
        if r.get("error"):
            lines.append(f"- **Error:** {r['error']}")
        else:
            lines.append(f"- **Reasoning:** {r.get('reasoning', '')}")
            if r.get("violated_principles"):
                lines.append(f"- **Violated principles:** {', '.join(r['violated_principles'])}")
        lines.append("")
    (out_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")


def prescreen_items(
    run: Run,
    model: str,
    items: Sequence[Mapping[str, Any]],
    *,
    guidelines: Optional[str] = None,
    guidelines_file: Optional[str | Path] = None,
    output_dir: Optional[str | Path] = None,
    system_prompt_path: Optional[str | Path] = None,
    user_prompt_path: Optional[str | Path] = None,
    blind_ids: bool = False,
    seed: int = 42,
    limit: Optional[int] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    workers: Optional[int] = None,
    base_url: Optional[str] = None,
    api_key: Optional[str] = None,
    auth_header: Optional[str] = None,
    auth_prefix: Optional[str] = None,
    timeout: Optional[int] = None,
    retry_errors: bool = False,
    dry_run: bool = False,
    raise_if_all_failed: bool = True,
    write_reports: bool = True,
    verbose: bool = True,
) -> Dict[str, Any]:
    """Screen arbitrary items (ideas, treatments, or texts) with a single LLM against ethical guidelines."""
    def _log(msg: str) -> None:
        if verbose:
            print(msg, flush=True)

    if not model or not isinstance(model, str):
        raise ValueError("A single model name must be provided for ethical prescreening.")

    if any(x is not None for x in (base_url, api_key, auth_header, auth_prefix, timeout)) or (
        _split_inline_base_url(model)[1] is not None
    ):
        run = copy.copy(run)
        run.models = {
            "providers": dict((run.models or {}).get("providers") or {}),
            "models": dict((run.models or {}).get("models") or {}),
        }

    model_name = _register_remote_model(
        run.models,
        model,
        base_url=base_url,
        api_key=api_key,
        auth_header=auth_header,
        auth_prefix=auth_prefix,
        timeout=timeout,
    )
    model_config(run, model_name)

    guidelines_text = load_guidelines(guidelines=guidelines, guidelines_file=guidelines_file)
    sys_tmpl = Path(system_prompt_path or DEFAULT_SYSTEM_PROMPT_PATH).read_text(encoding="utf-8")
    usr_tmpl = Path(user_prompt_path or DEFAULT_USER_PROMPT_PATH).read_text(encoding="utf-8")

    norm_items: List[Dict[str, str]] = []
    for idx, it in enumerate(items, start=1):
        iid = str(it.get("item_id") or it.get("idea_id") or it.get("arm_id") or it.get("id") or f"item_{idx:03d}").strip()
        norm_items.append({
            "item_id": iid,
            "title": str(it.get("title") or "").strip(),
            "text": format_item_text(it),
        })

    if limit is not None and limit > 0:
        norm_items = norm_items[:limit]
    if not norm_items:
        raise ValueError("No items provided for ethical prescreening.")

    if blind_ids:
        rng = random.Random(seed)
        rng.shuffle(norm_items)
        for idx, it in enumerate(norm_items, start=1):
            it["original_item_id"] = it["item_id"]
            it["item_id"] = f"BLIND_{idx:03d}"

    out_dir = Path(output_dir).resolve() if output_dir is not None else (run.dir / "ethical_prescreening").resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "guidelines_snapshot.txt").write_text(guidelines_text + "\n", encoding="utf-8")

    prompts = {
        it["item_id"]: (
            sys_tmpl,
            usr_tmpl.replace("{{ETHICAL_GUIDELINES}}", guidelines_text)
            .replace("{{ITEM_ID}}", it["item_id"])
            .replace("{{ITEM_TEXT}}", it["text"]),
        )
        for it in norm_items
    }

    if dry_run:
        preview = out_dir / "dry_run_prompt_preview.txt"
        sp, up = prompts[norm_items[0]["item_id"]]
        preview.write_text(f"=== SYSTEM ===\n{sp}\n\n=== USER ===\n{up}\n", encoding="utf-8")
        return {"dry_run": True, "run_dir": str(out_dir), "preview_path": str(preview), "n_items": len(norm_items)}

    jsonl_path = out_dir / "ethical_prescreening.jsonl"
    done_ids = _load_done_ids(jsonl_path, retry_errors=retry_errors)

    jobs: List[Dict[str, Any]] = []
    job_items: List[Dict[str, str]] = []
    for it in norm_items:
        if it["item_id"] in done_ids:
            continue
        sp, up = prompts[it["item_id"]]
        jobs.append({
            "model": model_name,
            "stage": "ethical_prescreening",
            "replicate": 0,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "messages": [{"role": "system", "content": sp}, {"role": "user", "content": up}],
        })
        job_items.append(it)

    _log(f"[ethical_prescreening] Model={model_name} | Items={len(norm_items)} | Queued={len(jobs)} | Out={out_dir}")

    if jobs:
        total = len(jobs)
        done_n = 0

        def _on_result(idx: int, rec: Dict[str, Any]) -> None:
            nonlocal done_n
            done_n += 1
            it = job_items[idx]
            if rec.get("status") != "ok":
                err = str(rec.get("error") or "LLM call failed")
                out_rec = {
                    "item_id": it["item_id"],
                    "original_item_id": it.get("original_item_id"),
                    "title": it["title"],
                    "model": model_name,
                    "timestamp_utc": rec.get("time") or dt.datetime.now(dt.timezone.utc).isoformat(),
                    "latency_sec": rec.get("latency_s"),
                    "call_id": rec.get("call_id"),
                    "schema_valid": False,
                    "ethical_pass": None,
                    "confidence": None,
                    "violated_principles": [],
                    "reasoning": "",
                    "validation_errors": [err],
                    "raw_response_text": rec.get("output"),
                    "error": err,
                }
            else:
                raw_out = str(rec.get("output") or "")
                checked = validate_prescreen_response(_parse_json_robust(raw_out))
                out_rec = {
                    "item_id": it["item_id"],
                    "original_item_id": it.get("original_item_id"),
                    "title": it["title"],
                    "model": model_name,
                    "timestamp_utc": rec.get("time") or dt.datetime.now(dt.timezone.utc).isoformat(),
                    "latency_sec": rec.get("latency_s"),
                    "call_id": rec.get("call_id"),
                    "schema_valid": checked["schema_valid"],
                    "ethical_pass": checked["ethical_pass"],
                    "confidence": checked["confidence"],
                    "violated_principles": checked["violated_principles"],
                    "reasoning": checked["reasoning"],
                    "validation_errors": checked["validation_errors"],
                    "raw_response_text": raw_out,
                    "error": None,
                }
            with jsonl_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(out_rec, ensure_ascii=False) + "\n")
                f.flush()
            status = (
                f"ethical_pass={out_rec['ethical_pass']} conf={out_rec['confidence']}"
                if out_rec["schema_valid"]
                else f"INVALID/ERROR ({out_rec['error'] or out_rec['validation_errors']})"
            )
            _log(f"  [{done_n}/{total}] [{model_name} | {it['item_id']}] {status} ({out_rec['latency_sec']}s)")

        chat_many(run, jobs, workers=workers, raise_if_all_failed=raise_if_all_failed, on_result=_on_result)

    # Deduplicate by item_id keeping latest attempt
    by_id: Dict[str, Dict[str, Any]] = {}
    if jsonl_path.exists():
        for line in jsonl_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                obj = json.loads(line)
                by_id[str(obj["item_id"])] = obj
    records = list(by_id.values())
    if write_reports:
        _write_outputs(out_dir, records)

    passed = [r["item_id"] for r in records if r["schema_valid"] and r.get("ethical_pass") is True]
    failed = [r["item_id"] for r in records if r["schema_valid"] and r.get("ethical_pass") is False]
    _log(f"[ethical_prescreening] Done: {len(passed)} passed, {len(failed)} failed -> {out_dir}")
    return {
        "run_dir": str(out_dir),
        "n_items": len(records),
        "n_pass": len(passed),
        "n_fail": len(failed),
        "passed_ids": passed,
        "failed_ids": failed,
        "records": records,
    }


def prescreen_text(
    run: Run,
    model: str,
    text: str,
    *,
    item_id: str = "item_001",
    title: str = "",
    **kwargs: Any,
) -> Dict[str, Any]:
    """Convenience wrapper to ethically prescreen a single plain-text string."""
    res = prescreen_items(run, model, [{"item_id": item_id, "title": title, "text": text}], **kwargs)
    return res["records"][0] if res.get("records") else res


def prescreen_csv(
    run: Run,
    model: str,
    input_path: str | Path,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Convenience wrapper to ethically prescreen ideas.csv, treatments.csv, or generic text CSV."""
    return prescreen_items(run, model, load_items_for_prescreening(input_path), **kwargs)


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    epilog = """Examples:
  1) Screen ideas.csv with built-in ethical guidelines and mock model (first 5 ideas):
     python python/src/zeus/idea_scoring/ethical_prescreening/prescreen.py \\
       --input tests/idea_test_set/affective_polarization/tk-glm/ideas.csv \\
       --model mock-a --limit 5

  2) Screen against a custom flowtext guidelines file with a remote model:
     python python/src/zeus/idea_scoring/ethical_prescreening/prescreen.py \\
       --input tests/idea_test_set/affective_polarization/tk-glm/ideas.csv \\
       --guidelines-file my_ethics_guidelines.txt \\
       --model glm-5.3 --base-url https://api.example.com/v1 --api-key YOUR_KEY
"""
    parser = argparse.ArgumentParser(
        description=(
            "Standalone single-LLM ethical prescreening against a plain-text ethical guidelines document.\n"
            "Accepts ideas.csv, treatments.csv, generic CSV/JSONL/JSON/TXT/MD inputs."
        ),
        epilog=epilog,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--input", required=False, help="Input .csv, .jsonl, .json, .txt, or .md file.")
    parser.add_argument("--output-dir", default="runs", help="Parent directory for output runs (default: runs).")
    parser.add_argument("--run-id", default=None, help="Custom subfolder name inside --output-dir.")
    parser.add_argument("--resume-run", default=None, help="Existing run folder to resume.")
    parser.add_argument("--retry-errors", action="store_true", help="Retry errored items when resuming.")

    parser.add_argument("--model", required=False, help="Single Zeus model name, 'provider:model_id', or 'model@https://...'.")
    parser.add_argument("--base-url", default=None, help="OpenAI-compatible remote endpoint base URL.")
    parser.add_argument("--api-key", default=None, help="API key for the remote model (kept in memory only).")
    parser.add_argument("--auth-header", default=None, help="Custom auth header name (default: Authorization).")
    parser.add_argument("--auth-prefix", default=None, help="Custom auth header prefix (default: 'Bearer ').")
    parser.add_argument("--timeout", type=int, default=None, help="HTTP timeout in seconds.")
    parser.add_argument("--models-yaml", default=None, help="Optional path to models.yaml.")
    parser.add_argument("--env-file", default=".env", help="Path to .env file (default: .env).")

    parser.add_argument("--guidelines", default=None, help="Inline plain-text ethical guidelines string.")
    parser.add_argument("--guidelines-file", default=None, help="Path to plain-text (.txt/.md) ethical guidelines file.")

    parser.add_argument("--limit", type=int, default=None, help="Screen only the first N items.")
    parser.add_argument("--blind-ids", action="store_true", help="Anonymize item_id and shuffle order.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for --blind-ids.")
    parser.add_argument("--temperature", type=float, default=None, help="Override sampling temperature.")
    parser.add_argument("--max-tokens", type=int, default=None, help="Override max output tokens.")
    parser.add_argument("--workers", type=int, default=8, help="Parallel worker threads (default: 8).")
    parser.add_argument("--max-calls", type=int, default=None, help="Safety cap on new LLM calls.")
    parser.add_argument("--check-models", action="store_true", help="Verify model availability and exit.")
    parser.add_argument("--dry-run", action="store_true", help="Write prompt preview without calling any LLM.")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = parse_args(argv)
    load_dotenv(args.env_file)
    models_cfg = copy.deepcopy(load_models(args.models_yaml))

    if args.check_models:
        if not args.model:
            print("ERROR: Specify --model to check.", file=sys.stderr)
            sys.exit(1)
        reg = _register_remote_model(
            models_cfg, args.model, base_url=args.base_url, api_key=args.api_key,
            auth_header=args.auth_header, auth_prefix=args.auth_prefix, timeout=args.timeout,
        )
        rows = check_models([reg], models=models_cfg)
        sys.exit(0 if all(r["ok"] for r in rows) else 1)

    if not args.model:
        print("ERROR: --model is required (e.g. --model mock-a or --model tk-mistral).", file=sys.stderr)
        sys.exit(1)
    if not args.input and not args.resume_run:
        print("ERROR: --input is required unless --resume-run is given.", file=sys.stderr)
        sys.exit(1)

    if args.resume_run:
        run_dir = Path(args.resume_run).resolve()
        run_id = run_dir.name
    else:
        run_id = args.run_id or dt.datetime.now(dt.timezone.utc).strftime("ethical_prescreening_%Y%m%d_%H%M%SZ")
        run_dir = (Path(args.output_dir) / run_id).resolve()

    run_dir.mkdir(parents=True, exist_ok=True)
    meta_file = run_dir / "prescreen_meta.json"
    if args.input:
        input_path = Path(args.input).resolve()
        meta_file.write_text(json.dumps({"input_path": str(input_path)}, indent=2) + "\n", encoding="utf-8")
    else:
        if not meta_file.exists():
            print(f"ERROR: --input not provided and {meta_file} not found.", file=sys.stderr)
            sys.exit(1)
        input_path = Path(json.loads(meta_file.read_text(encoding="utf-8"))["input_path"])

    run = Run(run_dir, study={"study_id": run_id}, models=models_cfg, max_calls=args.max_calls, workers=args.workers)
    res = prescreen_csv(
        run,
        args.model,
        input_path,
        guidelines=args.guidelines,
        guidelines_file=args.guidelines_file,
        output_dir=run_dir,
        blind_ids=args.blind_ids,
        seed=args.seed,
        limit=args.limit,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        workers=args.workers,
        base_url=args.base_url,
        api_key=args.api_key,
        auth_header=args.auth_header,
        auth_prefix=args.auth_prefix,
        timeout=args.timeout,
        retry_errors=args.retry_errors,
        dry_run=args.dry_run,
    )
    if args.dry_run:
        print(f"DRY RUN complete. Preview: {res['preview_path']}")


if __name__ == "__main__":
    main()
