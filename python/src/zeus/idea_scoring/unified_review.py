"""Branch scorers adapted to the same idea IDs, evidence and output table."""
from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from ..artifacts import digest
from ..config import study_block
from ..llm import chat_many
from ..parsing import extract_json
from ..steps import idea_text
from .ethical_prescreening.prescreen import prescreen_items
from .evidence_based.analyze_idea_reviews import aggregate_reviews, review_row
from .evidence_based.parsing_and_scoring import (
    CONFIDENCE_ELEMENTS, SCORE_AXES, build_idea_prompts, load_prompt_pair,
)
from .evidence_based.run_idea_review import (
    DEFAULT_SYSTEM_PROMPT_PATH, DEFAULT_USER_PROMPT_PATH, review_units,
)
from .embedding_novelty.v21 import v21_score
from .pairwise.bt_ideas_md import bootstrap_strengths, fit_bt, messages, ordered_pairs, parse_verdict


def _score(idea, rnd, method, version, evaluation, metric, scale, provenance,
           *, value=None, label=None, status="ok"):
    return dict(idea_id=idea["idea_id"], revision=idea["revision"], review_round=rnd,
                method=method, version=version, evaluation=evaluation, metric=metric,
                scale=scale, value=value, label=label, provenance=provenance, status=status)


def idea_key(idea):
    return idea["idea_id"], idea["revision"]


def prescreen_ideas(run, ideas, model):
    items = {f"{idea['idea_id']}@{idea['revision']}": idea for idea in ideas}
    result = prescreen_items(
        run, model, [dict(idea, item_id=item_id) for item_id, idea in items.items()],
        output_dir=run.path(".ethical-prescreening"), raise_if_all_failed=False,
        write_reports=False, verbose=False,
    )
    rows = []
    records = {record["item_id"]: record for record in result["records"]}
    for item_id, idea in items.items():
        record = records[item_id]
        valid = record["schema_valid"]
        rows.append(dict(
            idea_id=idea["idea_id"], revision=idea["revision"], model=record["model"],
            valid=valid, ethical_pass=record["ethical_pass"] if valid else None,
            confidence=record["confidence"], reasoning=record["reasoning"],
            error="; ".join(record["validation_errors"]) or None, call_id=record["call_id"],
        ))
    return rows


def evidence_reviews(run, ideas, concept, evidence, models, replicates, rnd):
    system, template = load_prompt_pair(DEFAULT_SYSTEM_PROMPT_PATH, DEFAULT_USER_PROMPT_PATH)
    units = []
    for idea in ideas:
        source = evidence[idea_key(idea)]
        context = "\n\n".join([
            study_block(run.study), f"Idea revision: {idea['revision']}", concept.summary(1),
            f"Per-idea literature coverage: {source.record['status']}.",
            source.summary(2), source.summary(3),
        ])
        sp, up = build_idea_prompts(system, template, idea, theoretical_context=context)
        units.append((idea, "", [], sp, up))

    reviews, scores = [], []
    by_idea = defaultdict(list)
    valid_by_idea = defaultdict(list)
    idea_by_key = {idea_key(idea): idea for idea in ideas}
    version = "b7f03bc"
    for raw in review_units(run, models, units, ctx_mode="provided", repeats=replicates):
        idea = idea_by_key[idea_key(raw)]
        row = review_row(raw)
        by_idea[idea_key(idea)].append(row)
        reviewer, rep = raw["model_key"], raw["repeat_idx"] + 1
        valid, call_id = row["schema_valid"], raw["call_id"]
        reviews.append(dict(
            idea_id=idea["idea_id"], revision=idea["revision"], reviewer=reviewer, replicate=rep,
            call_id=call_id, valid=valid, decision=row["decision"], ethical_compliance=row["ethical_compliance"],
            strengths=row["strengths"], weaknesses=row["weaknesses"],
            error="; ".join(raw["validation_errors"]) or None,
        ))
        if valid:
            valid_by_idea[idea_key(idea)].append(reviews[-1])
        for metric in (*SCORE_AXES, *(f"conf_{dim}" for dim in CONFIDENCE_ELEMENTS), "mean_score"):
            key = metric.replace("conf_", "confidence_", 1)
            scores.append(_score(idea, rnd, "evidence", version, f"{reviewer}/{rep}", key,
                                 "1–5", call_id, value=row[metric] if valid else None,
                                 status="ok" if valid else "invalid"))

    summaries = aggregate_reviews(by_idea)
    decisions = []
    for rank, summary in enumerate(summaries, 1):
        key = summary["idea_id"]
        idea = idea_by_key[key]
        valid = valid_by_idea[key]
        provenance = ",".join(row["call_id"] for row in valid) or "idea_reviews.parquet"
        for metric in (*SCORE_AXES, *(f"confidence_{dim}" for dim in CONFIDENCE_ELEMENTS), "mean_score"):
            field = f"mean_{metric.replace('confidence_', 'conf_', 1)}" if metric != "mean_score" else metric
            scores.append(_score(idea, rnd, "evidence", version, "aggregate", metric, "1–5", provenance,
                                 value=summary[field], status="ok" if valid else "insufficient"))
        for metric in ("keep_rate", "ethical_pass_rate"):
            scores.append(_score(idea, rnd, "evidence", version, "aggregate", metric, "proportion",
                                 provenance, value=summary[metric], status="ok" if valid else "insufficient"))
        kept = summary["final_decision"] == "keep"
        feedback = " | ".join(row["weaknesses"] for row in valid if row["weaknesses"])
        if not valid:
            feedback = "No valid peer reviews."
        elif any(not row["ethical_compliance"] for row in valid):
            feedback = "Ethics concern. " + feedback
        decisions.append(dict(
            idea_id=idea["idea_id"], revision=idea["revision"], review_round=rnd,
            status="eligible" if kept else "rejected", rank=rank if kept else None,
            feedback=feedback, policy=f"ideas-review/{version}", valid_reviews=summary["n_valid"],
        ))
    return reviews, scores, decisions


def _bt_job(run, first, second, model, attempt):
    study = run.study
    order = "Higher" if not study["reverse_coded"] else "Lower"
    low, high = study["treatment_words"]
    study_fields = dict(
        dv_name=study["dv_name"], survey_question=study["survey_question"], goal=study["goal"],
        words=round((low + high) / 2),
        direction_note=f"{order} numbered response options indicate more of the outcome.",
    )
    replicate = int(digest([first["idea_id"], first["revision"], second["idea_id"], second["revision"]])[:12], 16)
    return dict(model=model, stage="pairwise_idea_review", replicate=replicate * 3 + attempt,
                temperature=0, messages=messages(idea_text(first), idea_text(second), study_fields))


def _connected(n, pairs):
    if n < 2 or not pairs:
        return False
    graph = [set() for _ in range(n)]
    for left, right in pairs:
        graph[left].add(right)
        graph[right].add(left)
    reached, stack = {0}, [0]
    while stack:
        neighbors = graph[stack.pop()] - reached
        reached.update(neighbors)
        stack.extend(neighbors)
    return len(reached) == n


def pairwise_reviews(run, ideas, judges, rnd, max_judgments, bootstrap):
    count = len(ideas) * (len(ideas) - 1) * len(judges)
    diagnostics = "pairwise_judgments.parquet"
    if count > max_judgments or count == 0:
        status = "comparison_cap" if count else "insufficient"
        return [], [_score(idea, rnd, "bradley_terry", "3a9f471", "pooled", "strength",
                           "log-odds", diagnostics, status=status) for idea in ideas]
    jobs = ordered_pairs(ideas, judges)
    judgments = {}
    pending = jobs
    for attempt in range(3):
        calls = chat_many(run, [_bt_job(run, a, b, j, attempt) for a, b, j in pending],
                          raise_if_all_failed=False)
        retry = []
        for (a, b, model), rec in zip(pending, calls):
            choice, reason = parse_verdict(rec, extract_json)
            first, second = a["idea_id"], b["idea_id"]
            judgments[first, second, model] = dict(
                first=first, second=second, first_revision=a["revision"], second_revision=b["revision"],
                judge=model, winner={"A": first, "B": second}.get(choice), reason=reason,
                call_id=rec["call_id"], status="ok" if choice else "unreadable",
            )
            if choice is None:
                retry.append((a, b, model))
        pending = retry
        if not pending:
            break

    observations = list(judgments.values())
    index = {idea["idea_id"]: idx for idx, idea in enumerate(ideas)}
    valid = [row for row in observations if row["winner"]]
    first = np.array([index[row["first"]] for row in valid], dtype=int)
    second = np.array([index[row["second"]] for row in valid], dtype=int)
    pairs = sorted(set(zip(np.minimum(first, second), np.maximum(first, second))))
    if not _connected(len(ideas), pairs):
        return observations, [_score(idea, rnd, "bradley_terry", "3a9f471", "pooled", "strength",
                                     "log-odds", diagnostics, status="disconnected") for idea in ideas]

    winners = np.array([row["winner"] == row["first"] for row in valid], dtype=int)
    judge = np.array([judges.index(row["judge"]) for row in valid], dtype=int)
    result = fit_bt(first, second, winners, len(ideas), judge=judge, n_judges=len(judges))
    if not result["ok"]:
        return observations, [_score(idea, rnd, "bradley_terry", "3a9f471", "pooled", "strength",
                                     "log-odds", diagnostics, status="fit_failed") for idea in ideas]
    strengths = result["s"]
    ranks = np.argsort(np.argsort(-strengths, kind="stable"), kind="stable") + 1
    groups = [np.flatnonzero(((first == left) & (second == right)) | ((first == right) & (second == left)))
              for left, right in pairs]
    samples = bootstrap_strengths(
        groups, bootstrap,
        lambda sample: fit_bt(first[sample], second[sample], winners[sample], len(ideas),
                              judge=judge[sample], n_judges=len(judges), x0=result["theta"]),
        successful_only=True,
    )
    scores = []
    for idx, idea in enumerate(ideas):
        metrics = {"strength": (strengths[idx], "log-odds"), "rank": (ranks[idx], "rank")}
        if len(samples):
            lo, hi = np.percentile(np.asarray(samples)[:, idx], [2.5, 97.5])
            metrics.update(ci_low=(lo, "log-odds"), ci_high=(hi, "log-odds"))
        scores.extend(_score(idea, rnd, "bradley_terry", "3a9f471", "pooled", metric, scale,
                             diagnostics, value=float(value)) for metric, (value, scale) in metrics.items())
    return observations, scores


class Novelty:
    """Load an externally supplied v2.1 instrument once for the study."""

    def __init__(self, mode, study, root=None, model=None):
        self.instrument = None
        self.provenance = "no compatible frozen v2.1 instrument configured"
        if mode == "mock":
            self.provenance = "synthetic anchors and deterministic fixture embeddings"
            meta = {
                "calibration": {"z_hi": 6.16, "z_lo": 4.32}, "gates": {},
                "mechs": [
                    dict(concept="fixture_a", display_name="Fixture A", bestmin=5.1, top_mass=80, nearest_works=[]),
                    dict(concept="fixture_b", display_name="Fixture B", bestmin=4.5, top_mass=800, nearest_works=[]),
                ],
            }
            rng = np.random.default_rng(128)
            self.instrument = self._fixture_embed, meta, np.eye(3), rng.normal(0, 0.1, size=(3, 10, 3))
        elif root and model:
            directory = Path(root)
            paths = [directory / name for name in ("anchors.json", "anchors_dir.npy", "anchors_placebo.npy")]
            if not all(path.is_file() for path in paths) or not Path(model).is_dir():
                self.provenance = "novelty instrument or local model files missing"
                return
            manifest_path = directory / "zeus_novelty.json"
            if not manifest_path.is_file():
                self.provenance = "missing zeus_novelty.json study and version declaration"
                return
            manifest = json.loads(manifest_path.read_text())
            if manifest.get("study_id") != study["study_id"] or manifest.get("version") != "2.1":
                self.provenance = "study or method differs from the v2.1 instrument declaration"
                return
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError:
                self.provenance = "install the novelty dependency group for local embeddings"
                return
            encoder = SentenceTransformer(str(model), device="cpu", local_files_only=True)
            meta = json.loads(paths[0].read_text())
            self.provenance = digest([manifest, *[hashlib.sha256(path.read_bytes()).hexdigest() for path in paths]])
            self.instrument = (
                lambda texts: encoder.encode(texts, normalize_embeddings=True, show_progress_bar=False),
                meta, np.load(paths[1]), np.load(paths[2]),
            )

    @staticmethod
    def _fixture_embed(texts):
        return np.array([[0.7, int(digest(text)[:4], 16) / 65535, 0.45] for text in texts])

    def scores(self, ideas, rnd, goal):
        if not ideas:
            return []
        attrs = ("novelty", "z_mech", "z_mech_margin", "z_outcome", "bestmin", "top_mass_mech")
        if not self.instrument:
            return [_score(idea, rnd, "embedding_novelty", "2.1", "instrument", "novelty",
                           "0–1", self.provenance, status="unavailable") for idea in ideas]
        texts = []
        for idea in ideas:
            intuition = idea["description"].partition("Plan:")[0].removeprefix("Intuition:").strip()
            texts.append(" | ".join([idea["title"], intuition, idea["mechanism"], idea["description"]]))
        scores = []
        for idea, row in zip(ideas, v21_score(texts, *self.instrument)):
            for name in attrs:
                scale = {"novelty": "0–1", "top_mass_mech": "count"}.get(name, "z-score")
                scores.append(_score(idea, rnd, "embedding_novelty", "2.1", "instrument",
                                     name, scale, self.provenance, value=row[name]))
            for name in ("mechanism", "verdict"):
                scores.append(_score(idea, rnd, "embedding_novelty", "2.1", "instrument",
                                     name, "category", self.provenance, label=row[name]))
            scores.append(_score(idea, rnd, "embedding_novelty", "2.1", "instrument", "direction_ok",
                                 "boolean", self.provenance, value=float(idea["predicted_direction"] == goal)))
        return scores
