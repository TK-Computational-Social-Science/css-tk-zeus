"""Branch scorers adapted to the same idea IDs, evidence and output table."""
from __future__ import annotations

import hashlib
import json
import random
from itertools import combinations, product
from pathlib import Path

import numpy as np
import pandas as pd

from ..artifacts import digest
from ..config import study_block
from ..llm import chat_many, model_config
from ..parsing import extract_json
from ..steps import idea_text
from .evidence_based.parsing_and_scoring import (
    CONFIDENCE_ELEMENTS, SCORE_AXES, build_idea_prompts, load_prompt_pair,
)
from .evidence_based.run_idea_review import (
    DEFAULT_SYSTEM_PROMPT_PATH, DEFAULT_USER_PROMPT_PATH, _build_raw_record,
)
from .novelty import score_texts
from .pairwise.bt_ideas_md import SEED, SYSTEM, USER, fit_bt, parse_verdict

# The ideas_review commit of the evidence-based reviewer (step 1.3); the method version in idea_scores.
EVIDENCE_VERSION = "d2ddc18"


def _score(idea, rnd, method, version, evaluation, metric, scale, provenance,
           *, value=None, label=None, status="ok"):
    return dict(idea_id=idea["idea_id"], revision=idea["revision"], review_round=rnd,
                method=method, version=version, evaluation=evaluation, metric=metric,
                scale=scale, value=value, label=label, provenance=provenance, status=status)


def evidence_reviews(run, ideas, concept, evidence, models, replicates, rnd, minimum):
    system, template = load_prompt_pair(DEFAULT_SYSTEM_PROMPT_PATH, DEFAULT_USER_PROMPT_PATH)
    jobs, metadata = [], []
    for idea in ideas:
        source = evidence[idea["idea_id"]]
        text = "\n\n".join([concept.summary(1),
                            f"Per-idea literature coverage: {source.record['status']}.",
                            source.summary(2), source.summary(3)])
        system_prompt, user_prompt = build_idea_prompts(
            system, template, idea, theoretical_context=text,
        )
        user_prompt = study_block(run.study) + "\n\n" + user_prompt
        for model, rep in product(models, range(1, replicates + 1)):
            metadata.append((idea, model, rep))
            iid = idea["idea_id"]
            jobs.append(dict(model=model, replicate=rep, stage="evidence_review", messages=[
                {"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt},
            ], agent=dict(role="evidence_reviewer", round=rnd, group_key=f"idea:{iid}", reads=[
                {"entity": f"idea:{iid}", "role": "subject"},
                {"entity": f"evidence:{source.record['evidence_id']}", "role": "context"}],
                produces=[f"review:{iid}:{model}:{rep}:round{rnd}"])))
    reviews, scores, decisions = [], [], []
    valid_by_id = {idea["idea_id"]: [] for idea in ideas}
    for (idea, model, rep), result in zip(metadata, chat_many(run, jobs, raise_if_all_failed=False)):
        raw = _build_raw_record(idea=idea, model_name=model, mcfg=model_config(run, model)[0],
                                repeat_idx=rep, theoretical_context_mode="provided", compared_to_id="",
                                expected_ref_ids=[], llm_rec=result)
        parsed = raw["parsed_review"] or {}
        valid = raw["schema_valid"]
        call_id = result["call_id"]
        reviews.append(dict(idea_id=idea["idea_id"], revision=idea["revision"], reviewer=model,
                            replicate=rep, call_id=call_id, valid=valid, decision=parsed.get("decision"),
                            ethical_compliance=parsed.get("ethical_compliance"), strengths=parsed.get("strengths"),
                            weaknesses=parsed.get("weaknesses"),
                            error="; ".join(raw["validation_errors"]) or None))
        metrics = {axis: parsed.get(axis) for axis in SCORE_AXES}
        metrics.update({f"confidence_{dim}": (parsed.get("confidence") or {}).get(dim)
                        for dim in CONFIDENCE_ELEMENTS})
        metrics["mean_score"] = raw["mean_score"]
        for metric, value in metrics.items():
            scores.append(_score(idea, rnd, "evidence", EVIDENCE_VERSION, f"{model}/{rep}", metric, "1–5",
                                 call_id, value=value if valid else None, status="ok" if valid else "invalid"))
        if valid:
            valid_by_id[idea["idea_id"]].append((parsed, metrics, call_id))

    eligible = []
    for idea in ideas:
        iid = idea["idea_id"]
        valid = valid_by_id[iid]
        provenance = ",".join(row[2] for row in valid) or "idea_reviews.parquet"
        for metric in [*SCORE_AXES, *(f"confidence_{name}" for name in CONFIDENCE_ELEMENTS), "mean_score"]:
            scores.append(_score(
                idea, rnd, "evidence", EVIDENCE_VERSION, "aggregate", metric, "1–5", provenance,
                value=float(np.mean([row[1][metric] for row in valid])) if valid else None,
                status="ok" if valid else "insufficient",
            ))
        count = len(valid)
        keep = sum(parsed["decision"] == "keep" for parsed, _, _ in valid)
        ethics_fail = any(not parsed["ethical_compliance"] for parsed, _, _ in valid)
        rates = {"keep_rate": keep / count if count else None,
                 "ethical_pass_rate": sum(parsed["ethical_compliance"] for parsed, _, _ in valid) / count
                 if count else None}
        for metric, value in rates.items():
            scores.append(_score(idea, rnd, "evidence", EVIDENCE_VERSION, "aggregate", metric, "proportion",
                                 provenance, value=value, status="ok" if count else "insufficient"))
        mean = float(np.mean([row[1]["mean_score"] for row in valid])) if valid else None
        status = "pending" if count < minimum else ("eligible" if keep > count / 2 and not ethics_fail else "rejected")
        reason = "Ethics concern. " if ethics_fail else ""
        feedback = reason + " | ".join(parsed["weaknesses"] for parsed, _, _ in valid)
        decision = dict(idea_id=iid, revision=idea["revision"], review_round=rnd,
                        status=status, feedback=feedback, policy=f"evidence-majority-v1/min-{minimum}",
                        rank=None, valid_reviews=count)
        decisions.append(decision)
        if status == "eligible":
            eligible.append((decision, rates["keep_rate"], mean))
    for rank, (decision, _, _) in enumerate(
        sorted(eligible, key=lambda row: (-row[1], -row[2], row[0]["idea_id"])), 1
    ):
        decision["rank"] = rank
    return reviews, scores, decisions


def _bt_job(run, first, second, model, attempt):
    study = run.study
    order = "Higher" if not study["reverse_coded"] else "Lower"
    low, high = study["treatment_words"]
    prompt = USER.format(
        idea_a=idea_text(first), idea_b=idea_text(second), dv_name=study["dv_name"],
        survey_question=study["survey_question"], goal=study["goal"], words=round((low + high) / 2),
        direction_note=f"{order} numbered response options indicate more of the outcome.",
    )
    replicate = int(digest([first["idea_id"], first["revision"], second["idea_id"], second["revision"]])[:12], 16)
    return dict(model=model, stage="pairwise_idea_review", replicate=replicate * 3 + attempt,
                temperature=0, messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
                agent=dict(role="judge", name="judge:ideas", reads=[
                    {"entity": f"idea:{first['idea_id']}", "role": "opponent", "position": 0},
                    {"entity": f"idea:{second['idea_id']}", "role": "opponent", "position": 1}],
                    produces=[f"judgment:{first['idea_id']}:{second['idea_id']}:{model}:{attempt}"]))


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
    jobs = [(a, b, j) for first, second in combinations(ideas, 2)
            for a, b in ((first, second), (second, first)) for j in judges]
    random.Random(SEED + 1).shuffle(jobs)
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
    scores, samples = [], []
    if bootstrap:
        groups = [np.flatnonzero(((first == left) & (second == right)) | ((first == right) & (second == left)))
                  for left, right in pairs]
        rng = np.random.default_rng(SEED + 2)
        for _ in range(bootstrap):
            sample = np.concatenate([groups[p] for p in rng.integers(len(groups), size=len(groups))])
            refit = fit_bt(first[sample], second[sample], winners[sample], len(ideas),
                           judge=judge[sample], n_judges=len(judges), x0=result["theta"])
            if refit["ok"]:
                samples.append(refit["s"])
    for idx, idea in enumerate(ideas):
        metrics = {"strength": (strengths[idx], "log-odds"), "rank": (ranks[idx], "rank")}
        if samples:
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
        attrs = ("novelty", "z_mech", "z_mech_margin", "z_outcome", "bestmin", "top_mass_mech")
        if not self.instrument:
            return [_score(idea, rnd, "embedding_novelty", "2.1", "instrument", "novelty",
                           "0–1", self.provenance, status="unavailable") for idea in ideas]
        texts = []
        for idea in ideas:
            intuition = idea["description"].partition("Plan:")[0].removeprefix("Intuition:").strip()
            texts.append(" | ".join([idea["title"], intuition, idea["mechanism"], idea["description"]]))
        scores = []
        for idea, row in zip(ideas, score_texts(texts, *self.instrument)):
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
