#!/usr/bin/env python3
"""Render a unified run directory as a local HTML results page."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import quote

import pyarrow.parquet as pq
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape


STAGES = {
    "setup": "Study setup",
    "concept": "Concept literature",
    "ideas": "Idea generation",
    "review": "Idea review and selection",
    "treatments": "Treatments and design",
    "reports": "Registered reports",
}
PURPOSES = {
    "setup": "Defines the research question, outcome measure, and run configuration.",
    "concept": "Gives idea generation shared research on the study outcome.",
    "ideas": "Proposes mechanisms and turns them into testable experiments.",
    "review": "Applies the evidence and ethics criteria, then ranks eligible ideas.",
    "treatments": "Drafts and reviews intervention texts, then assembles the experiment arms.",
    "reports": "Writes a registered-report draft for each usable design.",
}

TABLES = {
    "ideas": {"ideas": "Generated ideas"},
    "review": {
        "selection_feedback": "Selection feedback",
        "idea_reviews": "Idea reviews",
        "idea_scores": "Idea scores",
        "pairwise_judgments": "Pairwise judgments",
    },
    "treatments": {
        "treatments": "Treatments",
        "treatment_reviews": "Treatment reviews",
        "treatment_pairwise_judgments": "Pairwise treatment judgments",
        "treatment_ranking": "Treatment ranking",
        "design": "Design",
    },
}
EVIDENCE_STEPS = {
    "step1_concept": "Concept",
    "step2_predictor": "Predictor",
    "step3_link": "Predictor–outcome link",
}


def summarize_run(manifest, study, settings, tables, evidence, reports):
    summaries = {
        stage: {"purpose": purpose, "metrics": {}, "notes": []}
        for stage, purpose in PURPOSES.items()
    }

    def rows(stage, name):
        return tables.get(stage, {}).get(name, {}).get("rows", [])

    if study:
        summaries["setup"]["metrics"] = {
            "Outcome": study.get("dv_name"),
            "Target direction": study.get("goal"),
            "Idea generators": ", ".join(settings.get("generators", [])),
        }
        summaries["setup"]["question"] = study.get("survey_question")

    if evidence["study"]:
        concept = evidence["study"][0]
        summaries["concept"]["metrics"] = {
            "Evidence coverage": concept["status"],
            "Retrieved papers": concept["papers"],
        }
        if settings.get("literature_backend") == "provided":
            summaries["concept"]["notes"].append(
                "The run used a supplied literature review and skipped literature searches."
            )

    ideas = rows("ideas", "ideas")
    if "ideas" in tables["ideas"]:
        summaries["ideas"]["metrics"] = {
            "Idea drafts": len(ideas),
            "Generation rounds with drafts": len({row.get("round") for row in ideas}),
        }
        summaries["ideas"]["examples"] = ideas[:3]
        summaries["ideas"]["more"] = max(0, len(ideas) - 3)

    reviews = rows("review", "idea_reviews")
    if "idea_reviews" in tables["review"] or "selected_ideas" in manifest:
        pairs = rows("review", "pairwise_judgments")
        summaries["review"]["metrics"] = {
            "Valid evidence reviews": f"{sum(bool(row.get('valid')) for row in reviews)} / {len(reviews)}",
            "Valid pairwise judgments": f"{sum(row.get('status') == 'ok' for row in pairs)} / {len(pairs)}",
            "Ideas selected": len(manifest["selected_ideas"]) if "selected_ideas" in manifest else None,
        }
        failures = Counter(
            match.group(0) if (match := re.search(r"HTTP [1-5][0-9]{2}", row["error"])) else "Other errors"
            for row in reviews if row.get("error")
        )
        for reason, count in failures.items():
            summaries["review"]["notes"].append(f"{reason} · {count} failed evidence reviews")
        labels = {row["idea_id"]: row.get("title") or row["idea_id"] for row in ideas}
        selected = manifest.get("selected_ideas", [])
        if selected:
            summaries["review"]["notes"].append(
                "Selected ideas · " + ", ".join(labels.get(idea_id, idea_id) for idea_id in selected)
            )

    treatments = rows("treatments", "treatments")
    design = rows("treatments", "design")
    if tables["treatments"]:
        summaries["treatments"]["metrics"] = {
            "Candidate treatment texts": sum(row.get("arm_type") == "treatment" for row in treatments),
            "Experiment designs": len({(row.get("idea_id"), row.get("revision")) for row in design}),
            "Design arms": len(design),
        }
        if design:
            roles = Counter(row["role"].replace("_", " ") for row in design)
            summaries["treatments"]["notes"].append(
                "Design arms by role · " + ", ".join(f"{count} {role}" for role, count in roles.items())
            )
            treatment_texts = {row["arm_id"]: row.get("text") for row in treatments}
            examples = [row.get("text") or treatment_texts.get(row["arm_id"]) for row in design
                        if row["role"] == "best"]
            summaries["treatments"]["example_text"] = next((text for text in examples if text), None)

    if reports:
        counts = {"TeX drafts": sum(bool(report["draft"]) for report in reports)}
        if bib_count := sum(bool(report["bib_href"]) for report in reports):
            counts["Bibliographies"] = bib_count
        summaries["reports"]["metrics"] = counts
    return summaries


def render_run(run_dir: Path) -> Path:
    run_dir = run_dir.resolve()
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))

    def artifact(relative_path):
        if not relative_path:
            return None
        path = (run_dir / relative_path).resolve()
        return path if path.is_relative_to(run_dir) and path.is_file() else None

    def link(relative_path):
        path = artifact(relative_path)
        return quote(path.relative_to(run_dir).as_posix()) if path else None

    def document(relative_path, label):
        path = artifact(relative_path)
        if path:
            return {"label": label, "href": link(relative_path), "text": path.read_text(encoding="utf-8")}
        return None

    def table(name, label):
        path = artifact(f"{name}.parquet")
        if path:
            data = pq.read_table(path)
            return {
                "label": label, "href": link(path), "columns": data.column_names,
                "rows": data.to_pylist(),
            }
        return None

    evidence = {"study": [], "idea": []}
    evidence_table = table("evidence", "Evidence index")
    for row in evidence_table["rows"] if evidence_table else []:
        coverage = {**row, "manifest_href": link(Path(row["directory"]) / "manifest.json"), "steps": []}
        for folder, label in EVIDENCE_STEPS.items():
            path = Path(row["directory"]) / folder
            summary = document(path / "report.md", label)
            if summary:
                summary["bib_href"] = link(path / "key_papers.bib")
                coverage["steps"].append(summary)
        evidence[row["scope"]].append(coverage)

    tables = {
        stage: {name: result for name, label in entries.items() if (result := table(name, label))}
        for stage, entries in TABLES.items()
    }

    idea_titles = {
        (row.get("idea_id"), row.get("revision")): row.get("title")
        for row in tables["ideas"].get("ideas", {}).get("rows", [])
    }
    reports = []
    for idea_id, entry in manifest.get("reports", {}).items():
        title = idea_titles.get((idea_id, entry.get("revision"))) or idea_id
        reports.append({
            **entry, "title": title, "draft": document(entry.get("tex"), "TeX draft"),
            "bib_href": link(entry.get("bib")),
        })
    study = document("study.yaml", "Study definition")
    settings = document("run_settings.json", "Run settings")
    summaries = summarize_run(
        manifest,
        (yaml.safe_load(study["text"]) or {}) if study else {},
        json.loads(settings["text"]) if settings else {},
        tables, evidence, reports,
    )
    env = Environment(
        loader=FileSystemLoader(Path(__file__).parent),
        autoescape=select_autoescape(("html",)),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    html = env.get_template("zeus_run.html").render(
        manifest=manifest, stage_names=STAGES, tables=tables, evidence=evidence, reports=reports,
        setup=[item for item in (study, settings) if item],
        summaries=summaries,
        literature=document("literature_review.md", "Literature summary used by prompts"),
        original_review=link("literature_review_dependent_variable.md"),
        evidence_href=link("evidence.parquet"),
    )
    output = run_dir / "results.html"
    output.write_text(html, encoding="utf-8")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    try:
        print(render_run(args.run_dir))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{parser.prog}: {exc}\n")


if __name__ == "__main__":
    main()
