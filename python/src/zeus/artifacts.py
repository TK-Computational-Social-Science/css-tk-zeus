"""Typed Parquet handoffs for the unified runner."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .run import Run


def schema(*, strings="", integers="", numbers="", booleans="", required=""):
    mandatory = set(required.split())
    return pa.schema([
        pa.field(name, dtype, nullable=name not in mandatory)
        for names, dtype in ((strings, pa.string()), (integers, pa.int64()),
                             (numbers, pa.float64()), (booleans, pa.bool_()))
        for name in names.split()
    ])


TABLES = {
    "ideas": (schema(
        strings="idea_id parent_idea_id model title mechanism description predicted_direction "
        "effect_reasoning call_id",
        integers="round revision parent_revision", numbers="predicted_effect max_effect",
        required="idea_id revision round model title mechanism description predicted_direction call_id",
    ), ("idea_id", "revision")),
    "idea_scores": (schema(
        strings="idea_id method version evaluation metric scale status provenance label",
        integers="revision review_round", numbers="value",
        required="idea_id revision review_round method version evaluation metric scale status provenance",
    ), ("idea_id", "revision", "review_round", "method", "version", "evaluation", "metric")),
    "idea_reviews": (schema(
        strings="idea_id reviewer decision strengths weaknesses call_id error",
        integers="revision replicate", booleans="valid ethical_compliance",
        required="idea_id revision reviewer replicate valid call_id",
    ), ("idea_id", "revision", "reviewer", "replicate")),
    "pairwise_judgments": (schema(
        strings="first second judge winner reason call_id status",
        integers="first_revision second_revision",
        required="first second first_revision second_revision judge call_id status",
    ), ("first", "first_revision", "second", "second_revision", "judge")),
    "selection_feedback": (schema(
        strings="idea_id status feedback policy",
        integers="revision review_round rank valid_reviews",
        required="idea_id revision review_round status policy valid_reviews",
    ), ("idea_id", "revision", "review_round")),
    "treatments": (schema(
        strings="arm_id arm_type idea_id text model call_id", integers="n_words revision",
        required="arm_id arm_type text n_words",
    ), ("arm_id",)),
    # Michelle's treatment review as zeus.steps.review_treatments() does it: one row per pairwise
    # comparison (ethics-flagged texts are not compared), and the win-share ranking per idea.
    "treatment_reviews": (schema(
        strings="idea_id arm_a arm_b reviewer winner_mechanism winner_purity winner reason call_id",
        integers="replicate",
        required="idea_id arm_a arm_b reviewer replicate winner call_id",
    ), ("arm_a", "arm_b", "reviewer", "replicate")),
    "treatment_ranking": (schema(
        strings="arm_id idea_id status", integers="n_matches ethics_flags rank revision",
        numbers="wins mean_score", required="arm_id idea_id revision n_matches ethics_flags rank status",
    ), ("arm_id",)),
    "design": (schema(
        strings="arm_id role idea_id text", integers="revision", required="arm_id role text",
    ), ("arm_id",)),
    # The silicon experiment (S9-S12, step 1.9): room check, responses, analysis. personas is not here:
    # its columns are those of the population file (see DYNAMIC_TABLES).
    "room_check": (schema(
        strings="model arm_id role idea_id flags", integers="n_pilot n_per_arm",
        numbers="mean_control sd_control room_to_move expected_se predicted_effect max_effect",
        required="model arm_id role n_pilot n_per_arm",
    ), ("model", "arm_id")),
    "responses": (schema(
        strings="persona_id arm_id role model design status raw call_id", integers="code",
        required="persona_id arm_id role model design status",
    ), ("persona_id", "arm_id", "model")),
    "arm_summary": (schema(
        strings="model arm_id role", integers="n n_failed", numbers="mean sd se ci_low ci_high",
        required="model arm_id role n n_failed",
    ), ("model", "arm_id")),
    "analysis": (schema(
        strings="model arm_id role test bf_conclusion", integers="n_arm n_control",
        numbers="mean_arm mean_control diff effect_toward_goal ci_low ci_high se t df p p_holm cohens_d "
        "room_to_move h1_scale bf log10_bf rr_low rr_high idea_max_effect bf_idea review_score",
        booleans="significant", required="model arm_id role test n_arm n_control",
    ), ("model", "arm_id")),
    "citations": (schema(
        strings="paper_id local_key bib_key doi status", required="paper_id status",
    ), ("paper_id",)),
    "evidence": (schema(
        strings="evidence_id idea_id scope status directory fingerprint",
        integers="revision papers coded", required="evidence_id scope status directory fingerprint papers",
    ), ("evidence_id",)),
}


# Tables whose columns come from the data: personas has persona_id and the population's columns. Stored
# as Parquet with the types pandas gives them; only persona_id is checked (text, unique, not empty).
DYNAMIC_TABLES = {"personas": "persona_id"}


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def write_atomic(path, write):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        write(temp)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def write_text(path, value):
    write_atomic(path, lambda p: p.write_text(value, encoding="utf-8"))


def write_json(path, value):
    write_text(path, json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def write_table(path, frame, spec, key):
    if len(frame):
        if frame.duplicated(list(key)).any():
            raise ValueError(f"{path.name}: duplicate key {key}")
        required = [field.name for field in spec if not field.nullable]
        if frame[required].isna().any().any():
            raise ValueError(f"{path.name}: null value in required column")
    aligned = frame.reindex(columns=spec.names)
    table = pa.Table.from_pandas(aligned, schema=spec, preserve_index=False).replace_schema_metadata()
    write_atomic(path, lambda p: pq.write_table(table, p, compression="zstd"))


class UnifiedRun(Run):
    """Reuse stage APIs while storing only Parquet tables at module boundaries."""

    def path(self, name):
        logical = Path(name)
        if logical.suffix == ".csv" and (logical.stem in TABLES or logical.stem in DYNAMIC_TABLES):
            return self.table_path(name)
        return super().path(name)

    def table_path(self, name):
        return self.dir / (Path(name).stem + ".parquet")

    def read(self, name):
        path = self.table_path(name)
        if path.stem in DYNAMIC_TABLES:
            return pq.read_table(path).to_pandas() if path.exists() else pd.DataFrame()
        spec, _ = TABLES[path.stem]
        if not path.exists():
            return spec.empty_table().to_pandas()
        table = pq.read_table(path)
        if table.schema != spec:
            raise ValueError(f"{path.name}: incompatible artifact schema")
        return table.to_pandas()

    def write(self, name, df):
        path = self.table_path(name)
        name = path.stem
        if name in DYNAMIC_TABLES:
            key = DYNAMIC_TABLES[name]
            df = df.copy()
            df[key] = df[key].astype(str)
            if df[key].isna().any() or df[key].str.strip().eq("").any() or df[key].duplicated().any():
                raise ValueError(f"{path.name}: {key} must be unique and not empty")
            table = pa.Table.from_pandas(df, preserve_index=False).replace_schema_metadata()
            write_atomic(path, lambda p: pq.write_table(table, p, compression="zstd"))
            return df
        spec, key = TABLES[name]
        df = df.copy()
        if name == "ideas" and len(df):
            df["revision"] = df.get("revision", pd.Series(index=df.index, dtype=float)).fillna(1).astype(int)
            if not df["predicted_direction"].isin(["increase", "decrease"]).all():
                raise ValueError("ideas must have an increase/decrease predicted_direction")
            if not df[["title", "mechanism", "description"]].apply(
                lambda column: column.str.strip().ne("") & column.notna()
            ).all().all():
                raise ValueError("ideas must have a title, mechanism and description")
        if "idea_id" in df and name in {"treatments", "treatment_ranking", "design"}:
            revisions = self.read("ideas").set_index("idea_id")["revision"]
            df["revision"] = df["idea_id"].map(revisions)
            if (df["idea_id"].notna() & df["revision"].isna()).any():
                raise ValueError(f"{name}: unknown idea_id")
        write_table(path, df, spec, key)
        return df


def _values(frame, columns):
    return set(frame.loc[:, columns].dropna().itertuples(index=False, name=None))


def _reference(child, child_columns, parent, parent_columns):
    missing = _values(child, child_columns) - _values(parent, parent_columns)
    if missing:
        raise ValueError(f"{child_columns} has unresolved references: {sorted(missing)[:3]}")


def validate_handoffs(run, stage):
    """Check cross-artifact references before marking unified stages complete."""
    ids = ["idea_id", "revision"]
    ideas = run.read("ideas")
    calls = run.path("calls.jsonl")
    records = [json.loads(line) for line in calls.read_text(encoding="utf-8").splitlines() if line.strip()]
    call_ids = pd.DataFrame([{"call_id": record["call_id"]} for record in records], columns=["call_id"])
    _reference(ideas, ["parent_idea_id", "parent_revision"], ideas, ids)
    _reference(ideas, ["call_id"], call_ids, ["call_id"])
    if stage == "ideas":
        return

    reviews = run.read("idea_reviews")
    comparisons = run.read("pairwise_judgments")
    _reference(reviews, ["call_id"], call_ids, ["call_id"])
    _reference(comparisons, ["call_id"], call_ids, ["call_id"])
    for side in ("first", "second"):
        _reference(comparisons, [side, f"{side}_revision"], ideas, ids)
    if (comparisons["first"] == comparisons["second"]).any():
        raise ValueError("pairwise review contains a self comparison")
    order = ["first", "first_revision", "second", "second_revision", "judge"]
    inverse = ["second", "second_revision", "first", "first_revision", "judge"]
    if _values(comparisons, order) != _values(comparisons, inverse):
        raise ValueError("pairwise review is missing a complementary display order")
    valid = comparisons.loc[comparisons["status"] == "ok"]
    if not ((valid["winner"] == valid["first"]) | (valid["winner"] == valid["second"])).all():
        raise ValueError("pairwise winner must be one of the displayed ideas")

    for name in ("idea_scores", "idea_reviews", "selection_feedback", "evidence"):
        _reference(run.read(name), ids, ideas, ids)
    evidence = run.read("evidence")
    _reference(ideas, ids, evidence, ids)
    for row in evidence.itertuples(index=False):
        directory = (run.dir / row.directory).resolve()
        if not directory.is_relative_to(run.dir.resolve()) or not (directory / "manifest.json").is_file():
            raise ValueError(f"unpublished evidence {row.evidence_id}")
    if stage == "review":
        return

    treatments = run.read("treatments")
    design = run.read("design")
    arms = ["arm_id"]
    ranks = run.read("treatment_ranking")
    _reference(treatments, ids, ideas, ids)
    _reference(treatments, ["call_id"], call_ids, ["call_id"])
    treatment_pairs = run.read("treatment_reviews")
    for arm in ("arm_a", "arm_b"):
        _reference(treatment_pairs, [arm, "idea_id"], treatments, ["arm_id", "idea_id"])
    _reference(treatment_pairs, ["call_id"], call_ids, ["call_id"])
    if (treatment_pairs["arm_a"] == treatment_pairs["arm_b"]).any():
        raise ValueError("pairwise treatment review contains a self comparison")
    _reference(ranks, arms, treatments, arms)
    _reference(design, arms, treatments, arms)
    _reference(design, ids, run.read("selection_feedback").query('status == "selected"'), ids)
    _reference(design[design["idea_id"].notna()], arms, ranks.query("ethics_flags == 0"), arms)
    if len(design) and len(design[design["role"] == "control"]) != 1:
        raise ValueError("a design requires one control arm")
    if stage in ("treatments", "reports"):
        return

    # The silicon experiment (step 1.9)
    personas = run.read("personas")
    if personas.empty:
        raise ValueError("no personas: the sample stage has not run")
    if stage == "sample":
        return
    if (design["arm_id"] == "control").sum() != 1:
        raise ValueError("the experiment needs the control arm of design")
    _reference(run.read("room_check"), arms, design, arms)
    if stage == "room":
        return
    responses = run.read("responses")
    _reference(responses, ["persona_id"], personas, ["persona_id"])
    _reference(responses, arms, design, arms)
    _reference(responses, ["call_id"], call_ids, ["call_id"])
    if stage == "responses":
        return
    for name in ("arm_summary", "analysis"):
        _reference(run.read(name), arms, design, arms)
        _reference(run.read(name), ["model"], responses, ["model"])
