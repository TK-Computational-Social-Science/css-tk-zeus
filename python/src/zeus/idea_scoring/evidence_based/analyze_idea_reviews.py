"""Concise post-hoc aggregator for ideas_review outputs.

Produces inside `--run-dir`:
- reviews.csv         : One row per review record
- comparisons.csv     : Comparative strengths/weaknesses per reference paper (when present)
- comparisons.json    : Structured JSON array of per-paper comparisons (when present)
- idea_summary.csv    : Aggregated per-idea scores, confidences, and keep/reject decision
- combined_ideas.jsonl: One pairwise-ready combined text dossier per idea (JSONL)
- combined_ideas.json : Pretty-printed JSON list of pairwise-ready combined text dossiers
- report.md           : Readable summary table with per-idea strengths, weaknesses & comparisons
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

if __package__ in (None, ""):
    _src_dir = str(Path(__file__).resolve().parents[3])
    if _src_dir not in sys.path:
        sys.path.insert(0, _src_dir)
    __package__ = "zeus.idea_scoring.evidence_based"

from .io_utils import load_ideas
from .parsing_and_scoring import CONFIDENCE_ELEMENTS, SCORE_AXES


def _mean(vals: List[float]) -> Optional[float]:
    return round(statistics.mean(vals), 4) if vals else None


def _as_point_list(val: Any) -> List[str]:
    if isinstance(val, list):
        return [str(x).strip() for x in val if str(x).strip()]
    if val is None:
        return []
    s = str(val).strip()
    return [s] if s else []


def _load_raw_dedup(raw_path: Path) -> List[Dict[str, Any]]:
    raw_records: List[Dict[str, Any]] = []
    with raw_path.open("r", encoding="utf-8") as f:
        for line in f:
            s = line.strip()
            if s:
                raw_records.append(json.loads(s))

    # Deduplicate on (idea_id, model_key, repeat_idx, compared_to_id), keeping latest attempt
    dedup: Dict[Tuple[str, str, int, str], Dict[str, Any]] = {}
    for rec in raw_records:
        key = (
            str(rec.get("idea_id")),
            str(rec.get("model_key")),
            int(rec.get("repeat_idx", 0)),
            str(rec.get("compared_to_id") or ""),
        )
        dedup[key] = rec
    return list(dedup.values())


def _load_fallback_ideas_map(rdir: Path, ideas_path: Optional[str | Path]) -> Dict[str, Dict[str, Any]]:
    path_to_load = Path(ideas_path) if ideas_path else None
    if path_to_load is None:
        meta_path = rdir / "run_meta.json"
        if meta_path.is_file():
            try:
                raw_in = json.loads(meta_path.read_text(encoding="utf-8")).get("input_path")
                if raw_in:
                    path_to_load = Path(raw_in)
            except Exception:
                path_to_load = None
    if path_to_load is None or not path_to_load.is_file():
        return {}
    return {str(item["idea_id"]): item for item in load_ideas(path_to_load)}


def format_combined_idea_text(
    idea: Mapping[str, Any],
    evaluations: Sequence[Mapping[str, Any]],
    *,
    include_reviewer_labels: bool = False,
) -> str:
    """Format one idea's original text, overall strengths/weaknesses, and comparative literature points
    into a clean, self-contained block suitable for downstream LLM pairwise-comparison prompts."""
    lines: List[str] = ["[ORIGINAL RESEARCH IDEA]"]
    field_specs = (
        ("Title", "title"),
        ("Intuition", "intuition"),
        ("Mechanism", "mechanism"),
        ("Description", "description"),
        ("Predicted Direction", "predicted_direction"),
    )
    for label, key in field_specs:
        val = str(idea.get(key) or "").strip()
        if val:
            lines.append(f"{label}: {val}")

    valid_evals = list(evaluations)
    multi = len(valid_evals) > 1

    lines.append("")
    lines.append("[STANDALONE STRENGTHS & WEAKNESSES]")
    if not valid_evals:
        lines.append("None available.")
    else:
        for idx, ev in enumerate(valid_evals, start=1):
            if multi:
                tag = f"Evaluation {idx}"
                if include_reviewer_labels and ev.get("model_key"):
                    tag += f" ({ev['model_key']}, rep {ev.get('repeat_idx', 0)})"
                lines.append(f"{tag}:")
                indent = "  "
            else:
                indent = ""
            if ev.get("strength_points") and ev.get("weakness_points"):
                sev = list(ev.get("weakness_severity") or [])
                lines.append(f"{indent}Strengths:")
                lines += [f"{indent}  - {pt}" for pt in ev["strength_points"]]
                lines.append(f"{indent}Weaknesses:")
                lines += [f"{indent}  - " + (f"[{sev[k]}] " if k < len(sev) and sev[k] else "") + pt
                          for k, pt in enumerate(ev["weakness_points"])]
                continue
            strengths_txt = str(ev.get("strengths") or "").strip() or "(none)"
            weaknesses_txt = str(ev.get("weaknesses") or "").strip() or "(none)"
            lines.append(f"{indent}Strengths: {strengths_txt}")
            lines.append(f"{indent}Weaknesses: {weaknesses_txt}")

    lines.append("")
    lines.append("[COMPARATIVE STRENGTHS & WEAKNESSES VS. RELATED LITERATURE]")
    has_any_cmp = any(ev.get("comparisons") for ev in valid_evals)
    if not has_any_cmp:
        lines.append("None provided (standalone evaluation only).")
    else:
        for idx, ev in enumerate(valid_evals, start=1):
            cmps = ev.get("comparisons") or []
            if not cmps:
                continue
            if multi:
                tag = f"Evaluation {idx}"
                if include_reviewer_labels and ev.get("model_key"):
                    tag += f" ({ev['model_key']}, rep {ev.get('repeat_idx', 0)})"
                lines.append(f"{tag}:")
                base_indent = "  "
            else:
                base_indent = ""
            for c_idx, c in enumerate(cmps, start=1):
                cid = str(c.get("compared_to_id") or "").strip() or "(unknown-id)"
                ctitle = str(c.get("compared_to_title") or "").strip() or "(untitled)"
                lines.append(f'{base_indent}{c_idx}. "{ctitle}" (arXiv:{cid})')
                c_str = _as_point_list(c.get("strengths"))
                c_weak = _as_point_list(c.get("weaknesses"))
                lines.append(f"{base_indent}   Strengths vs. this paper:")
                for pt in c_str or ["(none)"]:
                    lines.append(f"{base_indent}     - {pt}")
                lines.append(f"{base_indent}   Weaknesses vs. this paper:")
                for pt in c_weak or ["(none)"]:
                    lines.append(f"{base_indent}     - {pt}")

    return "\n".join(lines).strip()


def build_idea_dossiers(
    run_dir: str | Path,
    *,
    ideas_path: Optional[str | Path] = None,
    include_reviewer_labels: bool = False,
) -> List[Dict[str, Any]]:
    """Build one combined pairwise-ready text dossier per idea from a review run directory."""
    rdir = Path(run_dir)
    raw_path = rdir / "reviews_raw.jsonl"
    if not raw_path.exists():
        raise FileNotFoundError(f"Missing reviews_raw.jsonl in {rdir}")

    records = _load_raw_dedup(raw_path)
    fallback_ideas = _load_fallback_ideas_map(rdir, ideas_path)

    grouped_recs: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for rec in records:
        grouped_recs[str(rec.get("idea_id"))].append(rec)

    dossiers: List[Dict[str, Any]] = []
    for iid in sorted(grouped_recs):
        recs = grouped_recs[iid]
        first = recs[0]
        orig_id = first.get("original_idea_id")
        lookup_id = str(orig_id or iid)

        idea_obj: Dict[str, Any] = {}
        for r in recs:
            if isinstance(r.get("idea"), Mapping) and any(str(v or "").strip() for v in r["idea"].values()):
                idea_obj = dict(r["idea"])
                break
        if not idea_obj and lookup_id in fallback_ideas:
            src = fallback_ideas[lookup_id]
            idea_obj = {
                k: str(src.get(k) or "")
                for k in ("title", "intuition", "mechanism", "description", "predicted_direction")
            }
        if not idea_obj.get("title"):
            idea_obj["title"] = str(first.get("idea_title") or "")

        # Group valid reviews by (model_key, repeat_idx) so one_by_one calls merge cleanly
        eval_groups: Dict[Tuple[str, int], Dict[str, Any]] = {}
        for r in recs:
            if not r.get("schema_valid"):
                continue
            parsed = r.get("parsed_review") or {}
            mkey = str(r.get("model_key") or "")
            rep = int(r.get("repeat_idx", 0))
            ekey = (mkey, rep)
            if ekey not in eval_groups:
                eval_groups[ekey] = {
                    "model_key": mkey,
                    "repeat_idx": rep,
                    "strengths": str(parsed.get("strengths") or "").strip(),
                    "weaknesses": str(parsed.get("weaknesses") or "").strip(),
                    # PRELIMINARY RUN (2026-12-17, Yujin): the pairwise BT stage needs the points as a list, not
                    # one paragraph (see validate_review). Older runs have no lists; readers fall back to the text.
                    "strength_points": list(parsed.get("strength_points") or []),
                    "weakness_points": list(parsed.get("weakness_points") or []),
                    "weakness_severity": list(parsed.get("weakness_severity") or []),
                    "comparisons": [],
                    "_seen_cmps": set(),
                    "_seen_str": set(),
                    "_seen_weak": set(),
                }
            eg = eval_groups[ekey]
            s_val = str(parsed.get("strengths") or "").strip()
            w_val = str(parsed.get("weaknesses") or "").strip()
            if s_val and s_val not in eg["_seen_str"]:
                eg["_seen_str"].add(s_val)
                if eg["strengths"] and s_val != eg["strengths"]:
                    eg["strengths"] = f"{eg['strengths']} | {s_val}"
            if w_val and w_val not in eg["_seen_weak"]:
                eg["_seen_weak"].add(w_val)
                if eg["weaknesses"] and w_val != eg["weaknesses"]:
                    eg["weaknesses"] = f"{eg['weaknesses']} | {w_val}"
            for c in parsed.get("comparisons") or []:
                if not isinstance(c, dict):
                    continue
                cid = str(c.get("compared_to_id") or "").strip()
                ctitle = str(c.get("compared_to_title") or "").strip()
                c_str = _as_point_list(c.get("strengths"))
                c_weak = _as_point_list(c.get("weaknesses"))
                dedup_cmp_key = (cid, tuple(c_str), tuple(c_weak))
                if dedup_cmp_key in eg["_seen_cmps"]:
                    continue
                eg["_seen_cmps"].add(dedup_cmp_key)
                eg["comparisons"].append({
                    "compared_to_title": ctitle,
                    "compared_to_id": cid,
                    "strengths": c_str,
                    "weaknesses": c_weak,
                })

        eval_list: List[Dict[str, Any]] = []
        for eg in eval_groups.values():
            eval_list.append({
                "model_key": eg["model_key"],
                "repeat_idx": eg["repeat_idx"],
                "strengths": eg["strengths"],
                "weaknesses": eg["weaknesses"],
                "strength_points": eg["strength_points"],
                "weakness_points": eg["weakness_points"],
                "weakness_severity": eg["weakness_severity"],
                "comparisons": eg["comparisons"],
            })

        combined_text = format_combined_idea_text(
            idea_obj,
            eval_list,
            include_reviewer_labels=include_reviewer_labels,
        )
        dossiers.append({
            "idea_id": iid,
            "original_idea_id": orig_id,
            "idea_title": idea_obj.get("title", ""),
            "idea": idea_obj,
            "n_evaluations": len(eval_list),
            "n_comparisons": sum(len(e["comparisons"]) for e in eval_list),
            "evaluations": eval_list,
            "combined_text": combined_text,
        })

    return dossiers


def analyze_run(
    run_dir: str | Path,
    *,
    ideas_path: Optional[str | Path] = None,
    include_reviewer_labels: bool = False,
) -> Dict[str, Any]:
    """Aggregate reviews_raw.jsonl into reviews.csv, idea_summary.csv, combined_ideas.{json,jsonl}, and report.md."""
    rdir = Path(run_dir)
    raw_path = rdir / "reviews_raw.jsonl"
    if not raw_path.exists():
        raise FileNotFoundError(f"Missing reviews_raw.jsonl in {rdir}")

    records = _load_raw_dedup(raw_path)

    review_fields = (
        [
            "idea_id",
            "idea_title",
            "model_key",
            "provider",
            "model_name",
            "repeat_idx",
            "compared_to_id",
            "schema_valid",
        ]
        + list(SCORE_AXES)
        + ["mean_score", "ethical_compliance", "decision"]
        + [f"conf_{e}" for e in CONFIDENCE_ELEMENTS]
        + ["strengths", "weaknesses", "weakness_severity", "format_warnings", "latency_sec", "error"]
    )

    csv_rows: List[Dict[str, Any]] = []
    comparison_rows: List[Dict[str, Any]] = []
    comparison_json_items: List[Dict[str, Any]] = []
    by_idea: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    for rec in records:
        parsed = rec.get("parsed_review") or {}
        conf = parsed.get("confidence") or {}
        comps = parsed.get("comparisons") or []
        row = {
            "idea_id": rec.get("idea_id"),
            "idea_title": rec.get("idea_title", ""),
            "model_key": rec.get("model_key"),
            "provider": rec.get("provider", ""),
            "model_name": rec.get("model_name", ""),
            "repeat_idx": rec.get("repeat_idx", 0),
            "compared_to_id": rec.get("compared_to_id") or "",
            "schema_valid": bool(rec.get("schema_valid")),
            "mean_score": rec.get("mean_score"),
            "ethical_compliance": parsed.get("ethical_compliance"),
            "decision": parsed.get("decision"),
            "strengths": parsed.get("strengths", ""),
            "weaknesses": parsed.get("weaknesses", ""),
            "weakness_severity": " | ".join(str(x) for x in (parsed.get("weakness_severity") or [])),
            "format_warnings": "; ".join(parsed.get("format_warnings") or []),
            "latency_sec": rec.get("latency_sec"),
            "error": rec.get("error") or "",
        }
        for axis in SCORE_AXES:
            row[axis] = parsed.get(axis)
        for elem in CONFIDENCE_ELEMENTS:
            row[f"conf_{elem}"] = conf.get(elem)

        csv_rows.append(row)
        by_idea[str(rec.get("idea_id"))].append({**row, "comparisons": comps})

        for c in comps:
            if isinstance(c, dict):
                c_strengths = _as_point_list(c.get("strengths"))
                c_weaknesses = _as_point_list(c.get("weaknesses"))
                c_title = str(c.get("compared_to_title") or "")
                c_id = str(c.get("compared_to_id") or "")
                comparison_json_items.append({
                    "idea_id": rec.get("idea_id"),
                    "idea_title": rec.get("idea_title", ""),
                    "model_key": rec.get("model_key"),
                    "repeat_idx": rec.get("repeat_idx", 0),
                    "compared_to_title": c_title,
                    "compared_to_id": c_id,
                    "strengths": c_strengths,
                    "weaknesses": c_weaknesses,
                })
                comparison_rows.append({
                    "idea_id": rec.get("idea_id"),
                    "idea_title": rec.get("idea_title", ""),
                    "model_key": rec.get("model_key"),
                    "repeat_idx": rec.get("repeat_idx", 0),
                    "compared_to_title": c_title,
                    "compared_to_id": c_id,
                    "strengths": json.dumps(c_strengths, ensure_ascii=False),
                    "weaknesses": json.dumps(c_weaknesses, ensure_ascii=False),
                })

    with (rdir / "reviews.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=review_fields)
        writer.writeheader()
        writer.writerows(csv_rows)

    if comparison_rows:
        comp_fields = [
            "idea_id",
            "idea_title",
            "model_key",
            "repeat_idx",
            "compared_to_title",
            "compared_to_id",
            "strengths",
            "weaknesses",
        ]
        with (rdir / "comparisons.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=comp_fields)
            writer.writeheader()
            writer.writerows(comparison_rows)
        (rdir / "comparisons.json").write_text(
            json.dumps(comparison_json_items, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    summary_rows: List[Dict[str, Any]] = []
    for iid in sorted(by_idea):
        rows_i = by_idea[iid]
        valid_i = [r for r in rows_i if r["schema_valid"]]
        n_valid = len(valid_i)
        n_keep = sum(1 for r in valid_i if r["decision"] == "keep")
        ethical_ok = sum(1 for r in valid_i if r["ethical_compliance"] is True)
        ethical_fail = sum(1 for r in valid_i if r["ethical_compliance"] is False)

        mean_score = _mean([float(r["mean_score"]) for r in valid_i if r["mean_score"] is not None])
        keep_rate = round(n_keep / n_valid, 4) if n_valid else 0.0
        ethical_pass_rate = round(ethical_ok / n_valid, 4) if n_valid else 0.0
        accepted = n_valid > 0 and n_keep > 0.5 * n_valid and ethical_fail == 0

        srow: Dict[str, Any] = {
            "idea_id": iid,
            "idea_title": rows_i[0]["idea_title"],
            "n_reviews": len(rows_i),
            "n_valid": n_valid,
            "n_keep": n_keep,
            "keep_rate": keep_rate,
            "ethical_pass_rate": ethical_pass_rate,
        }
        for axis in SCORE_AXES:
            srow[f"mean_{axis}"] = _mean([float(r[axis]) for r in valid_i if r[axis] is not None])
        srow["mean_score"] = mean_score
        for elem in CONFIDENCE_ELEMENTS:
            srow[f"mean_conf_{elem}"] = _mean(
                [float(r[f"conf_{elem}"]) for r in valid_i if r[f"conf_{elem}"] is not None]
            )
        srow["final_decision"] = "keep" if accepted else "reject"
        summary_rows.append(srow)

    summary_rows.sort(
        key=lambda x: (x["final_decision"] == "keep", x["keep_rate"], x["mean_score"] or -1.0),
        reverse=True,
    )

    if summary_rows:
        with (rdir / "idea_summary.csv").open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(summary_rows[0].keys()))
            writer.writeheader()
            writer.writerows(summary_rows)

    dossiers = build_idea_dossiers(
        rdir,
        ideas_path=ideas_path,
        include_reviewer_labels=include_reviewer_labels,
    )
    if dossiers:
        (rdir / "combined_ideas.json").write_text(
            json.dumps(dossiers, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        with (rdir / "combined_ideas.jsonl").open("w", encoding="utf-8") as f:
            for d in dossiers:
                f.write(json.dumps(d, ensure_ascii=False) + "\n")

    _write_markdown_report(rdir / "report.md", rdir.name, summary_rows, by_idea)

    return {
        "run_dir": str(rdir),
        "n_ideas": len(summary_rows),
        "n_models": len({str(r["model_key"]) for r in csv_rows}),
        "n_reviews": len(csv_rows),
        "n_comparisons": len(comparison_rows),
        "n_dossiers": len(dossiers),
        "n_keep_ideas": sum(1 for r in summary_rows if r["final_decision"] == "keep"),
    }


def _write_markdown_report(
    out_path: Path,
    run_name: str,
    summary_rows: List[Dict[str, Any]],
    by_idea: Dict[str, List[Dict[str, Any]]],
) -> None:
    lines: List[str] = [
        f"# Ideas Review Report (`{run_name}`)",
        "",
        "| Rank | Idea ID | Title | Final Decision | Keep | Mean Score | Theory | Method | Logic | Ethical Pass |",
        "|---:|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for idx, r in enumerate(summary_rows, start=1):
        lines.append(
            f"| {idx} | `{r['idea_id']}` | {(r['idea_title'] or '')[:60]} | `{r['final_decision']}` | "
            f"{r['n_keep']}/{r['n_valid']} | {r['mean_score']} | {r['mean_theoretical_grounding']} | "
            f"{r['mean_methodology']} | {r['mean_logical_consistency']} | {r['ethical_pass_rate']} |"
        )
    lines.append("")
    lines.append("## Per-Idea Strengths & Weaknesses")
    lines.append("")
    for r in summary_rows:
        iid = r["idea_id"]
        lines.append(f"### `{iid}` — {r['idea_title']} (`{r['final_decision']}`, mean={r['mean_score']})")
        for m in by_idea.get(iid, []):
            pair_tag = f", vs `{m['compared_to_id']}`" if m.get("compared_to_id") else ""
            if not m["schema_valid"]:
                lines.append(f"- **`{m['model_key']}`** (rep {m['repeat_idx']}{pair_tag}): ERROR — {m['error']}")
                continue
            lines.append(
                f"- **`{m['model_key']}`** (rep {m['repeat_idx']}{pair_tag}, `{m['decision']}`, "
                f"theory={m['theoretical_grounding']}, method={m['methodology']}, "
                f"logic={m['logical_consistency']}, ethical={m['ethical_compliance']})"
            )
            lines.append(f"  - *Strengths:* {m['strengths']}")
            lines.append(f"  - *Weaknesses:* {m['weaknesses']}")
            for c in m.get("comparisons") or []:
                lines.append(
                    f"  - *vs `{c.get('compared_to_id')}` — {c.get('compared_to_title')}:*"
                )
                c_str = _as_point_list(c.get("strengths"))
                c_weak = _as_point_list(c.get("weaknesses"))
                if c_str:
                    lines.append("    - *Strengths:*")
                    for pt in c_str:
                        lines.append(f"      - {pt}")
                if c_weak:
                    lines.append("    - *Weaknesses:*")
                    for pt in c_weak:
                        lines.append(f"      - {pt}")
        lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Aggregate ideas_review outputs from a run directory.")
    parser.add_argument("--run-dir", required=True, help="Directory containing reviews_raw.jsonl")
    parser.add_argument("--ideas-path", default=None, help="Optional fallback ideas CSV path for older runs.")
    parser.add_argument(
        "--include-reviewer-labels",
        action="store_true",
        help="Include model/replicate labels inside combined_text (omitted by default to avoid pairwise anchoring).",
    )
    args = parser.parse_args()

    res = analyze_run(
        args.run_dir,
        ideas_path=args.ideas_path,
        include_reviewer_labels=args.include_reviewer_labels,
    )
    print(
        f"Analyzed {res['n_ideas']} ideas ({res['n_keep_ideas']} keep) across {res['n_models']} model(s) "
        f"({res['n_comparisons']} comparisons, {res['n_dossiers']} combined dossiers) -> {args.run_dir}"
    )


if __name__ == "__main__":
    main()
