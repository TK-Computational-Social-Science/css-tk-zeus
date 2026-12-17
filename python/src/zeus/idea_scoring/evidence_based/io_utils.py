"""Input loading, neighbors-CSV comparison loading, blinding, and JSONL persistence."""

from __future__ import annotations

import csv
import json
import random
import threading
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


_WRITE_LOCK = threading.Lock()

MOCK_THEORETICAL_CONTEXT = (
    "Prior survey-experiment research on intergroup attitudes and affective polarization "
    "shows that brief informational corrections about out-party norms or misperceived "
    "hostility often produce immediate, modest shifts in warmth ratings, whereas "
    "interventions relying on moral reproach or explicit social-desirability pressure risk "
    "reactance or demand artifacts rather than genuine attitude change.\n\n"
    "Common-ingroup identity and perspective-taking manipulations have been replicated "
    "widely with heterogeneous and often short-lived effects, while approaches targeting "
    "perceived interdependence, elite-vs-voter decoupling, or forecasting errors remain "
    "comparatively less saturated and depend heavily on tight construct alignment between "
    "the stimulus and the outcome measure."
)


def load_ideas(input_path: str | Path) -> List[Dict[str, Any]]:
    """Load research ideas from .csv (Zeus ideas.csv schema), .jsonl, or .json.

    For .csv inputs, only `idea_id` (or `id`, defaulting to `idea_001`...) and the
    content fields (`title`, `intuition`, `mechanism`, `description`,
    `predicted_direction`) are retained; all other columns (e.g.
    `intended_quality`, `model`, `flaw`, `call_id`, `round`) are ignored.
    """
    p = Path(input_path)
    if not p.exists():
        raise FileNotFoundError(f"Input path does not exist: {p}")

    raw_items: List[Dict[str, Any]] = []
    suffix = p.suffix.lower()
    if suffix == ".csv":
        with p.open("r", encoding="utf-8-sig", newline="") as f:
            for idx, row in enumerate(csv.DictReader(f), start=1):
                raw_items.append({
                    "idea_id": row.get("idea_id") or row.get("id") or f"idea_{idx:03d}",
                    "title": row.get("title") or "",
                    "intuition": row.get("intuition") or "",
                    "mechanism": row.get("mechanism") or "",
                    "description": row.get("description") or "",
                    "predicted_direction": (
                        row.get("predicted_direction")
                        or row.get("predicted direction")
                        or ""
                    ),
                })
    elif suffix == ".jsonl":
        with p.open("r", encoding="utf-8") as f:
            for idx, line in enumerate(f, start=1):
                s = line.strip()
                if s:
                    obj = json.loads(s)
                    obj.setdefault("idea_id", f"idea_{idx:03d}")
                    raw_items.append(obj)
    elif suffix == ".json":
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data = data.get("ideas") or [data]
        for idx, obj in enumerate(data, start=1):
            obj.setdefault("idea_id", f"idea_{idx:03d}")
            raw_items.append(obj)
    else:
        raise ValueError(f"Unsupported input format: {p.suffix} (use .csv, .jsonl, or .json)")

    normalized: List[Dict[str, Any]] = []
    for idx, item in enumerate(raw_items, start=1):
        normalized.append({
            "idea_id": str(item.get("idea_id") or item.get("id") or f"idea_{idx:03d}").strip(),
            "title": str(item.get("title") or "").strip(),
            "intuition": str(item.get("intuition") or "").strip(),
            "mechanism": str(item.get("mechanism") or "").strip(),
            "description": str(item.get("description") or "").strip(),
            "predicted_direction": str(
                item.get("predicted_direction") or item.get("predicted direction") or ""
            ).strip(),
        })
    return normalized


def load_comparison_neighbors(compare_csv_path: Optional[str | Path]) -> Dict[str, List[Dict[str, str]]]:
    """Load per-idea neighbor papers from an embedding_novelty neighbors CSV (with `abstract`).

    Supports leading `#` comment lines (as in `idea_neighbors_all.csv`) and groups rows
    by `idea_id`. Duplicate `arxiv_id` entries for the same `idea_id` (e.g. appearing
    in both `combination_evidence` and `semantic_nearest`) are merged in order.
    Returns `{}` if `compare_csv_path` is None or does not exist.
    """
    if not compare_csv_path:
        return {}
    p = Path(compare_csv_path)
    if not p.exists() or not p.is_file():
        return {}

    with p.open("r", encoding="utf-8-sig", newline="") as f:
        lines = [ln for ln in f if ln.strip() and not ln.lstrip().startswith("#")]

    if not lines:
        return {}

    grouped: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    seen_per_idea: Dict[str, Dict[str, int]] = defaultdict(dict)

    for idx, row in enumerate(csv.DictReader(lines), start=1):
        iid = str(row.get("idea_id") or "").strip()
        if not iid:
            continue
        arxiv_id = str(row.get("arxiv_id") or "").strip()
        list_name = str(row.get("list") or "").strip()
        rank = str(row.get("rank") or "").strip()
        ref_id = arxiv_id or (f"{list_name}_{rank}" if list_name and rank else f"ref_{idx:03d}")
        title = str(row.get("title") or "").strip()
        abstract = str(row.get("abstract") or "").strip()
        score = str(row.get("score") or "").strip()

        if ref_id in seen_per_idea[iid]:
            existing = grouped[iid][seen_per_idea[iid][ref_id]]
            if list_name and list_name not in existing["list"]:
                existing["list"] = f"{existing['list']}, {list_name}" if existing["list"] else list_name
            if not existing["abstract"] and abstract:
                existing["abstract"] = abstract
            continue

        seen_per_idea[iid][ref_id] = len(grouped[iid])
        grouped[iid].append({
            "ref_id": ref_id,
            "arxiv_id": arxiv_id,
            "title": title,
            "abstract": abstract,
            "list": list_name,
            "rank": rank,
            "score": score,
        })

    return dict(grouped)


def prepare_ideas_for_run(
    ideas: List[Dict[str, Any]],
    *,
    blind_ids: bool = False,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """Optionally anonymize IDs and shuffle presentation order for blinded evaluation."""
    out = [dict(x) for x in ideas]
    if blind_ids:
        rng = random.Random(seed)
        rng.shuffle(out)
        for idx, item in enumerate(out, start=1):
            item["original_idea_id"] = item["idea_id"]
            item["idea_id"] = f"BLIND_{idx:03d}"
    return out


def append_jsonl_threadsafe(path: str | Path, record: Dict[str, Any]) -> None:
    """Thread-safe append of one JSONL line with immediate flush."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False) + "\n"
    with _WRITE_LOCK:
        with p.open("a", encoding="utf-8") as f:
            f.write(line)
            f.flush()


def load_completed_keys(
    raw_jsonl_path: str | Path,
    *,
    retry_errors: bool = False,
) -> Set[Tuple[str, str, int, str]]:
    """Return set of (idea_id, model_key, repeat_idx, compared_to_id) already recorded."""
    p = Path(raw_jsonl_path)
    if not p.exists():
        return set()
    done: Set[Tuple[str, str, int, str]] = set()
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
            except Exception:
                continue
            # PRELIMINARY RUN (2026-12-17, Yujin): an answer that came back but could not be parsed (T15: broken
            # JSON) has error=None and schema_valid=False, so --retry-errors skipped it and it could never be
            # re-asked. Such answers are now retried too (see count_invalid_answers for the re-ask itself).
            if retry_errors and (obj.get("error") or not obj.get("schema_valid", True)):
                continue
            iid = str(obj.get("idea_id", ""))
            mkey = str(obj.get("model_key", ""))
            rep = int(obj.get("repeat_idx", 0))
            cmp_id = str(obj.get("compared_to_id") or "")
            if iid and mkey:
                done.add((iid, mkey, rep, cmp_id))
    return done


def count_invalid_answers(raw_jsonl_path: str | Path) -> Dict[Tuple[str, str, int, str], int]:
    """Per (idea_id, model_key, repeat_idx, compared_to_id): how many answers arrived but failed parsing/validation.

    Added 2026-12-17 (Yujin): Zeus caches every answer that arrived, keyed on the request, so re-sending the same
    request returns the same broken answer from calls.jsonl. A re-ask must therefore be a different request; the
    runner uses this count to give it a new Zeus replicate number (the logical repeat_idx stays the same)."""
    p = Path(raw_jsonl_path)
    out: Dict[Tuple[str, str, int, str], int] = {}
    if not p.exists():
        return out
    with p.open("r", encoding="utf-8") as f:
        for line in f:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            if obj.get("error") or obj.get("schema_valid", True):
                continue                      # transport errors are not cached; valid answers need no re-ask
            key = (str(obj.get("idea_id", "")), str(obj.get("model_key", "")), int(obj.get("repeat_idx", 0)),
                   str(obj.get("compared_to_id") or ""))
            out[key] = out.get(key, 0) + 1
    return out
