"""Concise post-hoc aggregator for ideas_review outputs.

Produces inside `--run-dir`:
- reviews.csv      : One row per review record
- comparisons.csv  : Comparative strengths/weaknesses per reference idea (when present)
- idea_summary.csv : Aggregated per-idea scores, confidences, and keep/reject decision
- report.md        : Readable summary table with per-idea strengths, weaknesses & comparisons
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if __package__ in (None, ""):
    _src_dir = str(Path(__file__).resolve().parents[3])
    if _src_dir not in sys.path:
        sys.path.insert(0, _src_dir)
    __package__ = "zeus.idea_scoring.evidence_based"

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


def analyze_run(run_dir: str | Path) -> Dict[str, Any]:
    """Aggregate reviews_raw.jsonl into reviews.csv, idea_summary.csv, report.md (and comparisons.csv)."""
    rdir = Path(run_dir)
    raw_path = rdir / "reviews_raw.jsonl"
    if not raw_path.exists():
        raise FileNotFoundError(f"Missing reviews_raw.jsonl in {rdir}")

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
    records = list(dedup.values())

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
        + ["strengths", "weaknesses", "latency_sec", "error"]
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

    _write_markdown_report(rdir / "report.md", rdir.name, summary_rows, by_idea)

    return {
        "run_dir": str(rdir),
        "n_ideas": len(summary_rows),
        "n_models": len({str(r["model_key"]) for r in csv_rows}),
        "n_reviews": len(csv_rows),
        "n_comparisons": len(comparison_rows),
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
    args = parser.parse_args()

    res = analyze_run(args.run_dir)
    print(
        f"Analyzed {res['n_ideas']} ideas ({res['n_keep_ideas']} keep) across {res['n_models']} model(s) "
        f"({res['n_comparisons']} comparisons) -> {args.run_dir}"
    )


if __name__ == "__main__":
    main()
