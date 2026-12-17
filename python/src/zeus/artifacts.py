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
from .steps import TREAT_SCORES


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
        strings="idea_id parent_idea_id model title mechanism description predicted_direction call_id",
        integers="round revision parent_revision", required="idea_id revision round model title mechanism "
        "description predicted_direction call_id",
    ), ("idea_id", "revision")),
    "idea_scores": (schema(
        strings="idea_id method version evaluation metric scale status provenance label",
        integers="revision review_round", numbers="value",
        required="idea_id revision review_round method version evaluation metric scale status provenance",
    ), ("idea_id", "revision", "review_round", "method", "version", "evaluation", "metric")),
    "idea_prescreening": (schema(
        strings="idea_id model reasoning error call_id", integers="revision confidence",
        booleans="valid ethical_pass", required="idea_id revision model valid call_id",
    ), ("idea_id", "revision")),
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
    "treatment_reviews": (schema(
        strings="arm_id reviewer ethics_notes decision summary strengths weaknesses call_id",
        integers="replicate", numbers=" ".join([*TREAT_SCORES, "overall", "confidence", "score"]),
        booleans="ethics_concern", required="arm_id reviewer replicate decision call_id",
    ), ("arm_id", "reviewer", "replicate")),
    "treatment_pairwise_judgments": (schema(
        strings="idea_id arm_a arm_b reviewer winner_mechanism winner_purity winner reason call_id",
        integers="replicate",
        required="idea_id arm_a arm_b reviewer replicate winner_mechanism winner_purity winner call_id",
    ), ("arm_a", "arm_b", "reviewer", "replicate")),
    "treatment_ranking": (schema(
        strings="arm_id idea_id status", integers="n_reviews n_accept ethics_flags rank revision",
        numbers="mean_score mean_overall", required="arm_id idea_id revision n_reviews rank status",
    ), ("arm_id",)),
    "design": (schema(
        strings="arm_id role idea_id text", integers="revision", required="arm_id role text",
    ), ("arm_id",)),
    "citations": (schema(
        strings="paper_id local_key bib_key doi status", required="paper_id status",
    ), ("paper_id",)),
    "evidence": (schema(
        strings="evidence_id idea_id scope status directory fingerprint",
        integers="revision papers coded", required="evidence_id scope status directory fingerprint papers",
    ), ("evidence_id",)),
}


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
        if logical.suffix == ".csv" and logical.stem in TABLES:
            return self.table_path(name)
        return super().path(name)

    def table_path(self, name):
        return self.dir / (Path(name).stem + ".parquet")

    def read(self, name):
        path = self.table_path(name)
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
    screens = run.read("idea_prescreening")
    cleared = screens.loc[screens["valid"] & screens["ethical_pass"].eq(True)]
    _reference(screens, ["call_id"], call_ids, ["call_id"])
    _reference(ideas, ids, screens, ids)
    _reference(reviews, ids, cleared, ids)
    _reference(run.read("selection_feedback").query('status in ["eligible", "selected"]'), ids, cleared, ids)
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

    for name in ("idea_scores", "idea_reviews", "idea_prescreening", "selection_feedback", "evidence"):
        _reference(run.read(name), ids, ideas, ids)
    evidence = run.read("evidence")
    _reference(cleared, ids, evidence, ids)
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
    treatment_reviews = run.read("treatment_reviews")
    _reference(treatment_reviews, arms, treatments, arms)
    _reference(treatment_reviews, ["call_id"], call_ids, ["call_id"])
    treatment_pairs = run.read("treatment_pairwise_judgments")
    for arm in ("arm_a", "arm_b"):
        _reference(treatment_pairs, [arm, "idea_id"], treatments, ["arm_id", "idea_id"])
    _reference(treatment_pairs, ["call_id"], call_ids, ["call_id"])
    if (treatment_pairs["arm_a"] == treatment_pairs["arm_b"]).any():
        raise ValueError("pairwise treatment review contains a self comparison")
    _reference(design, arms, treatments, arms)
    _reference(design, ids, run.read("selection_feedback").query('status == "selected"'), ids)
    _reference(design[design["idea_id"].notna()], arms, ranks.query("ethics_flags == 0"), arms)
    if len(design) and len(design[design["role"] == "control"]) != 1:
        raise ValueError("a design requires one control arm")
