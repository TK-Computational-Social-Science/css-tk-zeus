"""Steps 1-5 of the Zeus Protocol. Each step writes a CSV in the run folder (see README)."""
from __future__ import annotations

import hashlib
import json
import math
import random
import re
import shutil
import unicodedata
import warnings
from collections.abc import Sequence
from itertools import permutations, product
from pathlib import Path

import pandas as pd

from . import trace
from .config import LITERATURE_FILE, NO_LITERATURE, fill, goal_sign, read_prompt, study_block
from .llm import AllCallsFailed, chat_many, model_config
from .parsing import as_bool, extract_json, num, parse_answer
from .population import render_persona
from .progress import log as _log_progress


def _step_log(run, message, **kwargs):
    if getattr(run, "log_progress", False):
        _log_progress(message)
    else:
        print(message, **kwargs)

IDEA_SCORES = ["originality", "quality", "promise", "soundness", "contribution", "testability"]


def _messages(run, prompt: str, **values) -> list[dict]:
    sys_t, user_t = read_prompt(prompt, run.prompts_dir)
    return [{"role": "system", "content": fill(sys_t, **values)},
            {"role": "user", "content": fill(user_t, **values)}]


def _base(run) -> dict:
    s = run.study
    lo, hi = s["treatment_words"]
    return dict(study_block=study_block(s), dv_name=s["dv_name"], goal=s["goal"],
                concept_definition=s["concept_definition"], survey_question=s["survey_question"],
                words=round((lo + hi) / 2), min_words=lo, max_words=hi)


def literature_review(run) -> str:
    """The run's literature summary (literature_review.md in the run folder), or a placeholder."""
    p = run.dir / LITERATURE_FILE
    text = p.read_text(encoding="utf-8").strip() if p.exists() else ""
    if not text:
        warnings.warn(f"no {LITERATURE_FILE} in the run folder: the idea prompt says no summary is available")
    return text or NO_LITERATURE


def _fmt(x) -> str:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return ""
    return "" if math.isnan(x) else f"{x:g}"


def idea_text(row) -> str:
    """The idea as reviewers and later steps see it. The prediction lines appear only if the idea
    has them (ideas from older runs do not)."""
    txt = (f"Title: {row['title']}\nMechanism: {row['mechanism']}\n{row['description']}\n"
           f"Predicted direction: {row['predicted_direction']}")
    eff, mx = _fmt(row.get("predicted_effect")), _fmt(row.get("max_effect"))
    if eff or mx:
        txt += (f"\nPredicted effect: {eff or '?'} answer-scale points toward the goal"
                f" (at most {mx or '?'})")
        why = row.get("effect_reasoning")
        if isinstance(why, str) and why.strip():
            txt += f"\nWhy: {why.strip()}"
    return txt


def _idea_row(obj: dict, idea_id: str, rnd: int, model: str, call_id: str) -> dict:
    return {"idea_id": idea_id, "round": rnd, "model": model,
            "title": str(obj.get("title", "")).strip(),
            "mechanism": str(obj.get("mechanism", "")).strip(),
            "description": str(obj.get("description", "")).strip(),
            "predicted_direction": str(obj.get("predicted_direction", "")).strip().lower(),
            "predicted_effect": abs(num(obj.get("predicted_effect"))),
            "max_effect": abs(num(obj.get("max_effect"))),
            "effect_reasoning": str(obj.get("effect_reasoning", "") or "").strip(),
            "call_id": call_id}


# --- 0. literature review ---------------------------------------------------------------------

def run_literature_review_dependent_variable(run, source: str | Path | None = None) -> Path:
    """Copy a literature review into the run folder (by default the affective polarization review at
    the repository root). Writes literature_review_dependent_variable.md and returns its path."""
    if source is None:
        source = Path(__file__).resolve().parents[3] / "literature_review_affective_polarization.md"
    destination = run.path("literature_review_dependent_variable.md")
    shutil.copyfile(source, destination)
    return destination


# --- 1. ideas ---------------------------------------------------------------------------------

def _novel_mechanisms(run, model, mechanisms, known, attempt, temperature):
    """Return indexes of distinct proposals, with feedback for rejected proposals."""
    def fingerprint(text):
        return tuple(re.findall(r"\w+", unicodedata.normalize("NFKC", text).casefold()))

    kept = {f"k{i}": text for i, text in enumerate(known, 1)}
    seen = {fingerprint(text): label for label, text in kept.items()}
    pending, notes = {}, []
    for i, text in enumerate(mechanisms):
        label = f"p{i + 1}"
        key = fingerprint(text)
        if key in seen:
            match = kept.get(seen[key]) or pending[seen[key]]
            notes.append(f"Exact repeat: {text[:160]} matches {match[:160]}")
        else:
            pending[label] = text
            seen[key] = label
    exact = len(mechanisms) - len(pending)

    def finish(rejected=(), *, check_skipped=False):
        keep = {int(label[1:]) - 1 for label in pending if label not in rejected}
        near = len(rejected)
        fallback = "; model check skipped, exact matches only" if check_skipped else ""
        _step_log(run, f"idea novelty: {len(mechanisms)} screened, {len(keep)} passed, "
              f"{exact + near} duplicates skipped ({exact} exact, {near} near){fallback}", flush=True)
        return keep, notes

    if not pending or len(kept) + len(pending) < 2:
        return finish()

    messages = _messages(run, "idea_novelty", **_base(run), kept=json.dumps(kept, ensure_ascii=False),
                         proposals=json.dumps(pending, ensure_ascii=False))
    try:
        rec = chat_many(run, [dict(model=model, stage="idea_novelty", replicate=attempt,
                                   temperature=temperature, messages=messages,
                                   agent=dict(role="novelty_checker", round=attempt))],
                        raise_if_all_failed=False)[0]
    except (AllCallsFailed, ConnectionError) as exc:
        warnings.warn(f"idea novelty model check unavailable: {exc}")
        return finish(check_skipped=True)
    reply = extract_json(rec["output"]) if rec["status"] == "ok" else None
    duplicates = reply.get("duplicates") if isinstance(reply, dict) else None
    mechanisms_by_id = {**kept, **pending}
    order = {label: i for i, label in enumerate(mechanisms_by_id)}
    rejected = {}
    if isinstance(duplicates, list):
        for item in duplicates:
            if not isinstance(item, dict) or not _text_fields(item, "candidate_id", "duplicate_of", "reason"):
                break
            label, match = item["candidate_id"], item["duplicate_of"]
            if label not in pending or label in rejected or match not in order or order[match] >= order[label]:
                break
            rejected[label] = item
        else:
            if all(item["duplicate_of"] not in rejected for item in rejected.values()):
                notes.extend(f"Repeat: {pending[label][:160]} matches "
                             f"{mechanisms_by_id[item['duplicate_of']][:160]} — {item['reason'][:160]}"
                             for label, item in rejected.items())
                return finish(rejected)
    warnings.warn(f"unusable idea novelty model check; see calls.jsonl {rec['call_id']}")
    return finish(check_skipped=True)


def _named_idea_replies(run, names, jobs, values, *, known=None, notes=None, attempt=0):
    """Run each prompt for every active batch, then pass its JSON to later prompts."""
    templates = [read_prompt(name, run.prompts_dir) for name in names]
    available = values.copy()
    for name, (system, user) in zip(names, templates):
        # Catch bad or forward references before paying for any model calls.
        fill(system, **available)
        fill(user, **available)
        available[f"result_{name}"] = ""

    active = [(job, {}) for job in jobs]
    for i, (name, (system, user)) in enumerate(zip(names, templates)):
        final = i == len(names) - 1
        requests = []
        for job, results in active:
            hint = job["hint"]
            context = {**values, "n": hint["n"], **{f"result_{key}": json.dumps(obj, ensure_ascii=False)
                                                   for key, obj in results.items()}}
            prompt = f"Idea step: {name}\n\n" + fill(user, **context)
            if name == "propose_mechanisms" and attempt:
                prompt += ("\n\nExplore a different causal explanation rather than rephrasing a mechanism already covered."
                           f"\nMechanisms already kept: {json.dumps(known, ensure_ascii=False)}"
                           f"\nFeedback from earlier attempts: {json.dumps(notes, ensure_ascii=False)}")
            proposals = results.get("propose_mechanisms")
            if proposals:
                hint = dict(hint, candidate_typicalities={c["candidate_id"]: c["typicality_prob"]
                                                          for c in proposals["candidates"]})
            draft = f"idea_draft:{job['model']}:{job['replicate']}"
            agent = dict(role="ideator", name=f"ideator:{name}", group_key=draft,
                         reads=[{"entity": f"{draft}:{key}", "role": "context"} for key in results],
                         produces=[] if final else [f"{draft}:{name}"])
            requests.append(dict(job, stage=f"ideas:{name}", hint=hint, agent=agent,
                                 messages=[{"role": "system", "content": fill(system, **context)},
                                           {"role": "user", "content": prompt}]))
        next_active = []
        records = chat_many(run, requests, raise_if_all_failed=known is None)
        for (job, results), rec in zip(active, records):
            obj = extract_json(rec["output"]) if rec["status"] == "ok" else None
            where = f"{name} from {job['model']} (batch {job['replicate']}); see calls.jsonl {rec['call_id']}"
            if not isinstance(obj, dict) or not obj:
                warnings.warn(f"unusable reply for {where}")
                continue
            if final:
                yield job, rec, obj, results.get("propose_mechanisms")
                continue
            if name == "propose_mechanisms":
                candidates = obj.get("candidates")
                candidates = candidates if isinstance(candidates, list) else []
                target = job["hint"]["n"]
                valid = {}
                for item in candidates:
                    k = item.get("candidate_id") if isinstance(item, dict) else None
                    if (type(k) is int and 1 <= k <= target and k not in valid
                            and _text_fields(item, "title", "mechanism", "intuition")
                            and _valid_typicality(item.get("typicality_prob"))):
                        valid[k] = item
                if len(valid) != target or len(valid) != len(candidates):
                    warnings.warn(f"kept {len(valid)}/{target} mechanism proposals for {where}")
                if not valid:
                    continue
                obj = {"candidates": list(valid.values())}
            results[name] = obj
            next_active.append((job, results))
        if name == "propose_mechanisms" and known is not None and next_active:
            groups = [results[name]["candidates"] for _, results in next_active]
            candidates = [(i, c) for i, group in enumerate(groups) for c in group]
            keep, feedback = _novel_mechanisms(run, jobs[0]["model"], [c["mechanism"] for _, c in candidates],
                                              known, attempt, jobs[0]["temperature"])
            notes.extend(feedback)
            for group in groups:
                group.clear()
            for index, (i, candidate) in enumerate(candidates):
                if index in keep:
                    groups[i].append(candidate)
            next_active = [entry for entry, group in zip(next_active, groups) if group]
        active = next_active
        if not active:
            break


def _text_fields(obj, *fields):
    return all(isinstance(obj.get(field), str) and obj[field].strip() for field in fields)


def _valid_typicality(value):
    return type(value) in (int, float) and 0.01 <= value < 0.15


def _valid_idea_description(text):
    parts = re.split(r"\b(Intuition:|Plan:|Ideal outcome:|Design\s*:)", text.strip(), flags=re.I)
    return (not parts[0] and parts[1::2] == ["Intuition:", "Plan:", "Ideal outcome:"]
            and all(part.strip() for part in parts[2::2]))


def _generated_idea_rows(replies, n, batches, counts=None, tag="r0"):
    for job, rec, obj, proposals in replies:
        model, b, call_id = job["model"], job["replicate"] % batches, rec["call_id"]
        target = job["hint"]["n"]
        ideas = obj.get("ideas") if isinstance(obj, dict) else None
        if not isinstance(ideas, list):
            warnings.warn(f"ideas from {model} (batch {b}) could not be read; see calls.jsonl {call_id}")
            continue
        kept = set()
        by_id = {item["candidate_id"]: item for item in proposals["candidates"]} if proposals else {}
        for i, it in enumerate(ideas, 1):
            if not isinstance(it, dict):
                continue
            k = it.get("candidate_id") if proposals else i
            score = it.get("typicality_prob")
            if type(k) is not int or not 1 <= k <= target or k in kept or not _valid_typicality(score):
                continue
            if proposals:
                candidate = by_id.get(k)
                if candidate is None or score != candidate["typicality_prob"]:
                    continue
                it = dict(it, title=candidate["title"], mechanism=candidate["mechanism"])
            if (not _text_fields(it, "title", "mechanism", "description", "predicted_direction")
                    or it["predicted_direction"].strip().lower() not in {"increase", "decrease"}
                    or not _valid_idea_description(it["description"])):
                continue
            kept.add(k)
            if counts is not None:
                counts[model, b] += 1
                k = counts[model, b]
            yield _idea_row(it, f"{model}_{tag}_{b * n + k}", 0, model, call_id)
        expected = len(by_id) if counts is not None else target
        if len(kept) != expected or len(kept) != len(ideas):
            warnings.warn(f"kept {len(kept)}/{expected} ideas from {model} (batch {b}); see calls.jsonl {call_id}")


def _same_origin(ids, tag):
    """Initial ideas of one origin: literature-based ids carry _r0_, prior-free ids _pf_."""
    return ids.astype(str).str.contains(f"_{tag}_", regex=False)


def _restore_initial_ideas(run, saved, tag="r0"):
    """Finish writing a committed selection, without replacing previously saved rows."""
    old = run.read("ideas.csv")
    missing = saved
    if not old.empty:
        columns = ["idea_id", "call_id"]
        initial = old.loc[((old["round"] == 0) & _same_origin(old["idea_id"], tag)) | old["idea_id"].isin(saved["idea_id"])]
        if not set(initial[columns].itertuples(index=False, name=None)).issubset(
                saved[columns].itertuples(index=False, name=None)):
            raise ValueError("ideas.csv conflicts with the saved initial selection; refusing to replace existing ideas")
        missing = saved[~saved["idea_id"].isin(initial["idea_id"])]
    if not missing.empty:
        old = pd.concat([old, missing], ignore_index=True)
        run.write("ideas.csv", old)
    return old.set_index("idea_id", drop=False).loc[saved["idea_id"]].reset_index(drop=True)


PRIOR_FREE = ("No literature summary is given, on purpose: these ideas are generated prior-free. Reason from first principles about "
              "why people hold the attitude and what could move it, without relying on what you remember of published studies.")
IDEA_ORIGINS = ("literature", "prior_free")


def generate_ideas(run, models: list[str], n: int = 10, batches: int = 1,
                   temperature: float | None = None, *,
                   idea_prompts: Sequence[str] | None = None,
                   idea_novelty_attempts: int = 0, origin: str = "literature") -> pd.DataFrame:
    """Ask for n ideas per model and batch. Optional novelty screening runs before design.
    origin "literature" puts the run's literature summary in the prompt; "prior_free" withholds it (the left branch of
    the idea diagram) and gives the ideas ids <model>_pf_<k>, so both kinds can be generated in one run."""
    if origin not in IDEA_ORIGINS:
        raise ValueError(f"origin must be one of {', '.join(IDEA_ORIGINS)}")
    tag = "r0" if origin == "literature" else "pf"
    models = [models] if isinstance(models, str) else list(models)
    staged = idea_prompts is not None
    if type(idea_novelty_attempts) is not int or idea_novelty_attempts < 0:
        raise ValueError("idea_novelty_attempts must be a non-negative integer")
    names = ()
    if staged:
        if not isinstance(idea_prompts, Sequence) or isinstance(idea_prompts, str):
            raise ValueError("idea_prompts must be an ordered sequence of prompt names")
        names = tuple(idea_prompts)
        if (not names or not all(isinstance(name, str) and name.isidentifier() for name in names)
                or len(set(names)) != len(names)):
            raise ValueError("idea_prompts must contain non-empty, unique template names (e.g. 'propose_mechanisms')")
        if n < 1:
            raise ValueError("staged idea generation needs n >= 1")
    if idea_novelty_attempts:
        if "propose_mechanisms" not in names[:-1]:
            raise ValueError("idea novelty requires 'propose_mechanisms' before the final prompt")
        if len(set(models)) != len(models):
            raise ValueError("idea novelty requires distinct generator names")
        _messages(run, "idea_novelty", **_base(run), kept="{}", proposals="{}")

    values = dict(_base(run), n=n, literature_review=literature_review(run) if origin == "literature" else PRIOR_FREE)
    checkpoint = run.path("initial_ideas.json" if origin == "literature" else "initial_ideas_prior_free.json")
    key = None
    if idea_novelty_attempts:
        templates = [(name, read_prompt(name, run.prompts_dir)) for name in (*names, "idea_novelty")]
        settings = (values, models, [model_config(run, model) for model in models], templates,
                    batches, temperature, idea_novelty_attempts)
        key = hashlib.sha256(json.dumps(settings, sort_keys=True).encode("utf-8")).hexdigest()
    if checkpoint.exists():
        saved = json.loads(checkpoint.read_text(encoding="utf-8"))
        if key is None or saved["key"] != key:
            raise ValueError("idea generation settings differ from the saved initial selection; start a new run")
        ideas = _restore_initial_ideas(run, pd.DataFrame(saved["ideas"]), tag)
        _step_log(run, f"ideas: {len(ideas)}/{len(models) * batches * n} ideas kept; reused saved selection -> {run.path('ideas.csv').name}")
        return ideas

    groups = list(product(models, range(batches)))
    counts = dict.fromkeys(groups, 0) if idea_novelty_attempts else None
    rows, notes, used = [], [], 0
    for attempt in range(max(1, idea_novelty_attempts)):
        jobs = [dict(model=model, replicate=attempt * batches + b, temperature=temperature,
                     hint={"n": n - counts[model, b] if counts is not None else n,
                           "words": run.study["treatment_words"], "goal": run.study["goal"]})
                for model, b in groups if counts is None or counts[model, b] < n]
        if not jobs:
            break
        used += 1
        if idea_novelty_attempts:
            requested = sum(job["hint"]["n"] for job in jobs)
            _step_log(run, f"idea novelty: attempt {used}/{idea_novelty_attempts}, requesting {requested} proposal(s)", flush=True)
        if staged:
            known = [row["mechanism"] for row in rows] if counts is not None else None
            replies = _named_idea_replies(run, names, jobs, values, known=known, notes=notes, attempt=attempt)
        else:
            legacy = [dict(job, stage="ideas", messages=_messages(run, "idea_generation", **values),
                           agent=dict(role="ideator", group_key=f"idea_draft:{job['model']}:{job['replicate']}"))
                      for job in jobs]
            replies = ((job, rec, extract_json(rec["output"]) if rec["status"] == "ok" else None, None)
                       for job, rec in zip(jobs, chat_many(run, legacy)))
        rows.extend(_generated_idea_rows(replies, n, batches, counts, tag=tag))
    trace.link_rows(run, rows, "idea", "idea_id")
    if groups and not rows:
        if idea_novelty_attempts:
            raise RuntimeError(f"no complete ideas after {used} novelty attempt(s); see calls.jsonl")
        raise RuntimeError("no complete ideas from idea generation; see calls.jsonl")
    new = pd.DataFrame(rows)
    if len(new):
        old = run.read("ideas.csv")
        if len(old):
            if idea_novelty_attempts:
                # Rebuild from cached calls rather than seeding retries with already-saved results.
                columns = ["idea_id", "call_id", "mechanism"]
                initial = old.loc[(old["round"] == 0) & _same_origin(old["idea_id"], tag), columns].itertuples(index=False, name=None)
                if not set(initial).issubset(new[columns].itertuples(index=False, name=None)):
                    raise ValueError("novelty screening would change existing ideas; start a new run "
                                     "or resume with the original settings")
            prior = old.set_index("idea_id").get("call_id", pd.Series(dtype=str)).to_dict()
            conflicts = {prior[row["idea_id"]] for row in rows
                         if row["idea_id"] in prior and prior[row["idea_id"]] != row["call_id"]}
            if conflicts and (staged or any(rec["call_id"] in conflicts and rec["stage"].startswith("ideas:")
                                            for rec in run.cache.values())):
                raise ValueError("the idea prompt sequence would replace existing ideas; start a new run "
                                 "or resume with the original settings")
        if key is not None:
            # Commit the selection before copying it to ideas.csv, so resume can finish an interrupted write.
            tmp = checkpoint.with_suffix(".tmp")
            tmp.write_text(json.dumps({"key": key, "ideas": rows}, ensure_ascii=False), encoding="utf-8")
            tmp.replace(checkpoint)
            new = _restore_initial_ideas(run, new, tag)
        else:
            run.add("ideas.csv", new, ["idea_id"])
    if idea_novelty_attempts:
        target = len(groups) * n
        _step_log(run, f"ideas: {len(new)}/{target} ideas kept after {used} attempt(s) ({len(names)} prompts) -> {run.path('ideas.csv').name}")
        if len(new) < target:
            warnings.warn(f"idea novelty shortfall: {target - len(new)} idea(s) missing; see calls.jsonl")
    else:
        prompt_summary = f" ({len(names)} prompts)" if staged else ""
        _step_log(run, f"ideas: {len(new)} new ideas from {len(models)} model(s){prompt_summary} -> {run.path('ideas.csv').name}")
    return new


# --- 2. reviews + ranking ---------------------------------------------------------------------

def _review_row(rec, target_col, target_id, reviewer, rep, fields) -> dict:
    obj = extract_json(rec["output"]) if rec["status"] == "ok" else None
    ok = isinstance(obj, dict) and "overall" in obj and "decision" in obj
    obj = obj if ok else {}
    row = {target_col: target_id, "reviewer": reviewer, "replicate": rep}
    for f in fields + ["overall", "confidence"]:
        row[f] = num(obj.get(f))
    row["score"] = row["overall"] * row["confidence"]
    row["ethics_concern"] = as_bool(obj.get("ethics_concern", False))
    row["ethics_notes"] = str(obj.get("ethics_notes", "") or "")
    row["decision"] = str(obj.get("decision", "")).strip().lower() if ok else "unreadable"
    for f in ("summary", "strengths", "weaknesses"):
        v = obj.get(f, "")
        row[f] = " ".join(map(str, v)) if isinstance(v, list) else str(v or "")
    row["call_id"] = rec["call_id"]
    return row


def rank_reviews(reviews: pd.DataFrame, target_col: str, accept_share: float = 0.5) -> pd.DataFrame:
    """Aggregate repeated reviews as in the R script: accept count, then mean overall x confidence.

    accepted = more than `accept_share` of the readable reviews say accept, and no ethics flag.
    """
    r = reviews[reviews["decision"] != "unreadable"]
    g = r.groupby(target_col)
    out = pd.DataFrame({
        "n_reviews": g.size(),
        "n_accept": g["decision"].apply(lambda d: int((d == "accept").sum())),
        "mean_score": g["score"].mean(),
        "mean_overall": g["overall"].mean(),
        "ethics_flags": g["ethics_concern"].apply(lambda e: int(e.map(as_bool).sum())),
    }).reset_index()
    out["accepted"] = (out["n_accept"] > accept_share * out["n_reviews"]) & (out["ethics_flags"] == 0)
    out = out.sort_values(["accepted", "n_accept", "mean_score"], ascending=False).reset_index(drop=True)
    out["rank"] = range(1, len(out) + 1)
    out["status"] = out["accepted"].map({True: "accepted", False: "rejected"})
    return out.drop(columns="accepted")


def review_ideas(run, reviewers: list[str], replicates: int = 5, ideas: list[str] | None = None,
                 temperature: float | None = None, skip_self: bool = False,
                 accept_share: float = 0.5) -> pd.DataFrame:
    """Every reviewer reviews every idea `replicates` times. Writes idea_reviews.csv, idea_ranking.csv."""
    reviewers = [reviewers] if isinstance(reviewers, str) else list(reviewers)
    df = run.read("ideas.csv")
    if not len(df):
        raise RuntimeError("no ideas.csv yet: run generate_ideas first")
    if ideas is not None:
        df = df[df["idea_id"].isin(ideas)]
    base = _base(run)
    jobs, meta = [], []
    for _, row in df.iterrows():
        for rv, rep in product(reviewers, range(1, replicates + 1)):
            if skip_self and rv == row["model"]:
                continue
            jobs.append(dict(model=rv, stage="idea_review", replicate=rep, temperature=temperature,
                             messages=_messages(run, "idea_review", proposal=idea_text(row), **base),
                             agent=dict(role="reviewer", group_key=f"idea:{row['idea_id']}",
                                        reads=[{"entity": f"idea:{row['idea_id']}", "role": "subject"}],
                                        produces=[f"review:{row['idea_id']}:{rv}:{rep}"])))
            meta.append((row["idea_id"], rv, rep))
    rows = [_review_row(rec, "idea_id", i, rv, rep, IDEA_SCORES)
            for (i, rv, rep), rec in zip(meta, chat_many(run, jobs))]
    new = pd.DataFrame(rows)
    allr = run.add("idea_reviews.csv", new, ["idea_id", "reviewer", "replicate"])
    ranking = rank_reviews(allr, "idea_id", accept_share)
    run.write("idea_ranking.csv", ranking)
    bad = int((new["decision"] == "unreadable").sum())
    _step_log(run, f"idea reviews: {len(new)} reviews ({bad} unreadable); "
          f"{int((ranking['status'] == 'accepted').sum())}/{len(ranking)} ideas accepted -> idea_ranking.csv")
    return ranking


def _feedback(run, ranking: pd.DataFrame) -> tuple[str, str]:
    ideas = run.read("ideas.csv").set_index("idea_id")
    reviews = run.read("idea_reviews.csv")
    acc, rej = [], []
    for _, r in ranking.iterrows():
        if r["idea_id"] not in ideas.index:
            continue
        txt = idea_text(ideas.loc[r["idea_id"]])
        if r["status"] == "accepted":
            acc.append(f"{len(acc) + 1}. {txt}")
        else:
            w = reviews.loc[(reviews["idea_id"] == r["idea_id"]) & reviews["weaknesses"].notna(), "weaknesses"]
            crit = " | ".join(str(x)[:300] for x in w.head(2)) or "no comments"
            rej.append(f"{len(rej) + 1}. {txt}\nReviewers' criticism: {crit}")
    return ("\n\n".join(acc) or "THERE WERE NO GOOD IDEAS"), ("\n\n".join(rej) or "NONE")


def iterate_ideas(run, model: str, reviewers: list[str], replicates: int = 5,
                  max_attempts: int = 3, n_accepted: int = 1, temperature: float | None = None,
                  accept_share: float = 0.5, *, check_novelty: bool = False) -> pd.DataFrame:
    """Generate one new idea at a time, showing the model the accepted and the rejected ideas
    (with the reviewers' criticism), review it, and repeat until `n_accepted` new ideas are
    accepted or `max_attempts` is reached (the loop of S00 - Hackathon - 2025.R)."""
    base = _base(run)
    got, new_ids, novelty_feedback = 0, [], []
    for attempt in range(1, max_attempts + 1):
        ranking = run.read("idea_ranking.csv")
        if not len(ranking):
            raise RuntimeError("no idea_ranking.csv yet: run review_ideas first")
        accepted, rejected = _feedback(run, ranking)
        ideas = run.read("ideas.csv")
        rnd = int(ideas["round"].max()) + 1
        messages = _messages(run, "idea_iteration", accepted_ideas=accepted, rejected_ideas=rejected, **base)
        if novelty_feedback:
            messages[-1]["content"] += "\n\nAvoid these earlier rejected proposals:\n" + "\n".join(novelty_feedback)
        feedback = [{"entity": f"review:{r.idea_id}:{r.reviewer}:{r.replicate}", "role": "feedback"}
                    for r in run.read("idea_reviews.csv").itertuples()] if run.path("idea_reviews.csv").exists() else []
        rec = chat_many(run, [dict(model=model, stage="idea_iteration", replicate=attempt - 1,
                                   temperature=temperature, hint={"words": run.study["treatment_words"]},
                                   messages=messages,
                                   agent=dict(role="iterator", round=rnd, reads=feedback))],
                        raise_if_all_failed=False)[0]
        obj = extract_json(rec["output"]) if rec["status"] == "ok" else None
        if not isinstance(obj, dict):
            warnings.warn(f"attempt {attempt}: the new idea could not be read ({rec['call_id']})")
            continue
        if check_novelty:
            if not _text_fields(obj, "mechanism"):
                warnings.warn(f"attempt {attempt}: no mechanism to check ({rec['call_id']})")
                continue
            keep, feedback = _novel_mechanisms(run, model, [obj["mechanism"]],
                                              ideas["mechanism"].dropna().tolist(), attempt - 1, temperature)
            if not keep:
                novelty_feedback.extend(feedback)
                _step_log(run, f"iteration {attempt}/{max_attempts}: not added ({feedback[-1]})")
                continue
        row = _idea_row(obj, f"{model}_r{rnd}_1", rnd, model, rec["call_id"])
        run.add("ideas.csv", pd.DataFrame([row]), ["idea_id"])
        trace.link(run, rec["call_id"], f"idea:{row['idea_id']}")
        new_ids.append(row["idea_id"])
        ranking = review_ideas(run, reviewers, replicates, ideas=[row["idea_id"]],
                               temperature=temperature, accept_share=accept_share)
        status = ranking.set_index("idea_id").loc[row["idea_id"], "status"]
        _step_log(run, f"iteration {attempt}/{max_attempts}: {row['idea_id']} {status}")
        if status == "accepted":
            got += 1
            if got >= n_accepted:
                break
    if got < n_accepted:
        warnings.warn(f"reached {max_attempts} attempts with {got} accepted new idea(s)")
    ranking = run.read("idea_ranking.csv")
    return ranking[ranking["idea_id"].isin(new_ids)]


# --- 3. treatments ----------------------------------------------------------------------------

def generate_treatments(run, model: str, top_k: int = 3, n_per_idea: int = 3,
                        ideas: list[str] | None = None, placebo: bool = True,
                        temperature: float | None = None) -> pd.DataFrame:
    """n_per_idea treatment texts for each of the top_k ideas, a placebo and a true control.
    Writes treatments.csv."""
    all_ideas = run.read("ideas.csv").set_index("idea_id")
    if ideas is None:
        ranking = run.read("idea_ranking.csv")
        if not len(ranking):
            raise RuntimeError("no idea_ranking.csv yet: run review_ideas first")
        chosen = ranking.head(top_k)
        if (chosen["status"] != "accepted").any():
            warnings.warn("fewer accepted ideas than top_k: also using the best rejected ideas")
        ideas = list(chosen["idea_id"])
    base = _base(run)
    jobs = [dict(model=model, stage="treatments", replicate=0, temperature=temperature,
                 hint={"n": n_per_idea, "words": run.study["treatment_words"]},
                 messages=_messages(run, "treatment_generation", idea=idea_text(all_ideas.loc[i]),
                                    n=n_per_idea, **base),
                 agent=dict(role="treatment_writer", group_key=f"idea:{i}",
                            reads=[{"entity": f"idea:{i}", "role": "subject"}])) for i in ideas]
    if placebo:
        jobs.append(dict(model=model, stage="placebo", replicate=0, temperature=temperature,
                         hint={"words": run.study["treatment_words"]},
                         messages=_messages(run, "placebo_generation", **base),
                         agent=dict(role="placebo_writer")))
    recs = chat_many(run, jobs)
    rows = []
    for i, rec in zip(ideas, recs):
        obj = extract_json(rec["output"]) if rec["status"] == "ok" and rec.get("json_valid", True) else None
        ts = obj.get("treatments") if isinstance(obj, dict) else None
        if not isinstance(ts, list):
            warnings.warn(f"treatments for {i} could not be read ({rec['call_id']})")
            continue
        for k, t in enumerate(ts, 1):
            value = t.get("text") if isinstance(t, dict) else t
            if not isinstance(value, str) or not value.strip():
                continue
            text = value.strip()
            rows.append({"arm_id": f"{i}_t{k}", "arm_type": "treatment", "idea_id": i, "text": text,
                         "n_words": len(text.split()), "model": model, "call_id": rec["call_id"]})
    if placebo:
        rec = recs[-1]
        obj = extract_json(rec["output"]) if rec["status"] == "ok" and rec.get("json_valid", True) else None
        if isinstance(obj, dict) and obj.get("text"):
            text = str(obj["text"]).strip()
            rows.append({"arm_id": "placebo", "arm_type": "placebo", "idea_id": None, "text": text,
                         "n_words": len(text.split()), "model": model, "call_id": rec["call_id"]})
        else:
            warnings.warn("placebo could not be read")
    rows.append({"arm_id": "control", "arm_type": "control", "idea_id": None, "text": "",
                 "n_words": 0, "model": None, "call_id": None})
    new = pd.DataFrame(rows)
    run.add("treatments.csv", new, ["arm_id"])
    trace.link_rows(run, new, "treatment", "arm_id")
    lo, hi = run.study["treatment_words"]
    off = new[(new["arm_type"] != "control") & ((new["n_words"] < lo) | (new["n_words"] > hi))]
    if len(off):
        warnings.warn(f"{len(off)} text(s) outside {lo}-{hi} words: {', '.join(off['arm_id'])}")
    _step_log(run, f"treatments: {int((new['arm_type'] == 'treatment').sum())} treatments for {len(ideas)} idea(s)"
          f"{' + placebo' if placebo else ''} + control -> {run.path('treatments.csv').name}")
    return new


ETHICS_SYSTEM = ("You are a research ethics reviewer. Flag texts that use deception, fear-mongering/harm, "
                 "or invent facts, statistics, studies, named people, or quotes.")


def _chr(x) -> str:
    """A JSON value as text, as R's chr() does it: None is "", a list is its items joined by spaces."""
    if x is None:
        return ""
    if isinstance(x, dict):
        x = list(x.values())
    if isinstance(x, list):
        return " ".join(_chr(v) for v in x)
    if isinstance(x, bool):
        return "TRUE" if x else "FALSE"
    return str(x)


def _ok_json(rec):
    """The answer's JSON, or None if the call failed or broke its structured-output schema."""
    return extract_json(rec["output"]) if rec["status"] == "ok" and rec.get("json_valid", True) else None


def review_treatments(run, reviewers: list[str], replicates: int = 2, arms: list[str] | None = None,
                      temperature: float | None = None, accept_share: float = 0.5) -> pd.DataFrame:
    """Second review round, of the treatment texts (Michelle's design, ported from R's review_treatments).

    1. Ethics check: every reviewer reads every text (stage treatment_ethics); a text flagged by any
       reviewer is excluded and ranked last.
    2. Pairwise comparison with prompts/treatment_review.txt: for each idea, every ordered pair of its
       remaining texts, for every reviewer and replicate (stage treatment_review). The answer names the
       winner on mechanism activation and on purity; `winner` is A, B or TIE.
    3. Ranking per idea by win share (a tie counts half); only the first text of each idea is accepted.

    Writes treatment_reviews.csv (one row per comparison) and treatment_ranking.csv. The messages are
    the same as R's, so R and Python share each other's cached calls. `accept_share` is kept for
    compatibility and not used, as in R.
    """
    reviewers = [reviewers] if isinstance(reviewers, str) else list(reviewers)
    t = run.read("treatments.csv")
    t = t[t["arm_type"] == "treatment"] if len(t) else t
    if arms is not None and len(t):
        t = t[t["arm_id"].isin(arms)]
    if not len(t):
        raise RuntimeError("no treatment texts found in treatments.csv")
    t = t.reset_index(drop=True)
    ideas = run.read("ideas.csv")
    base = _base(run)

    eth_jobs, eth_arms = [], []
    for _, row in t.iterrows():
        for rv in reviewers:
            eth_jobs.append(dict(model=rv, stage="treatment_ethics", replicate=1, temperature=temperature,
                                 messages=[{"role": "system", "content": ETHICS_SYSTEM},
                                           {"role": "user", "content": f"Text:\n{row['text']}\n\n"
                                            'Reply with only JSON: {"ethics_concern": false}'}],
                                 agent=dict(role="ethics_reviewer", group_key=f"treatment:{row['arm_id']}",
                                            reads=[{"entity": f"treatment:{row['arm_id']}", "role": "subject"}],
                                            produces=[f"ethics:{row['arm_id']}:{rv}"])))
            eth_arms.append(row["arm_id"])
    bad_arms = []
    for arm, rec in zip(eth_arms, chat_many(run, eth_jobs)):
        obj = _ok_json(rec)
        if isinstance(obj, dict) and as_bool(obj.get("ethics_concern", False)) and arm not in bad_arms:
            bad_arms.append(arm)
    t["ethics_flags"] = t["arm_id"].isin(bad_arms).astype(int)

    clean = t[t["ethics_flags"] == 0]
    jobs, meta = [], []
    for idea_id in clean["idea_id"].unique():
        sub = clean[clean["idea_id"] == idea_id]
        if len(sub) < 2:
            continue
        idea_str = idea_text(ideas[ideas["idea_id"] == idea_id].iloc[0])
        texts, arm_ids = list(sub["text"]), list(sub["arm_id"])
        for a, b in permutations(range(len(sub)), 2):
            for rv, rep in product(reviewers, range(1, replicates + 1)):
                jobs.append(dict(model=rv, stage="treatment_review", replicate=rep, temperature=temperature,
                                 messages=_messages(run, "treatment_review", idea=idea_str,
                                                    treatment_a=texts[a], treatment_b=texts[b], **base),
                                 agent=dict(role="judge", group_key=f"idea:{idea_id}", reads=[
                                     {"entity": f"idea:{idea_id}", "role": "context"},
                                     {"entity": f"treatment:{arm_ids[a]}", "role": "opponent", "position": 0},
                                     {"entity": f"treatment:{arm_ids[b]}", "role": "opponent", "position": 1}],
                                     produces=[f"judgment:{arm_ids[a]}:{arm_ids[b]}:{rv}:{rep}"])))
                meta.append((idea_id, arm_ids[a], arm_ids[b], rv, rep))

    rows = []
    for (idea_id, arm_a, arm_b, rv, rep), rec in zip(meta, chat_many(run, jobs) if jobs else []):
        obj = _ok_json(rec)
        is_obj = isinstance(obj, dict)
        w = _chr(obj["winner"]).strip().upper() if is_obj and obj.get("winner") is not None else "UNREADABLE"
        rows.append({"idea_id": idea_id, "arm_a": arm_a, "arm_b": arm_b, "reviewer": rv, "replicate": rep,
                     "winner_mechanism": _chr(obj.get("winner_mechanism")).strip().upper() if is_obj else "",
                     "winner_purity": _chr(obj.get("winner_purity")).strip().upper() if is_obj else "",
                     "winner": w if w in ("A", "B", "TIE") else "UNREADABLE",
                     "reason": _chr(obj.get("reason")) if is_obj else "",
                     "call_id": rec["call_id"]})

    allr = (run.add("treatment_reviews.csv", pd.DataFrame(rows), ["arm_a", "arm_b", "reviewer", "replicate"])
            if rows else pd.DataFrame())
    valid = allr[allr["winner"] != "UNREADABLE"] if len(allr) else allr

    parts = []
    for idea_id in t["idea_id"].unique():
        sub = t[t["idea_id"] == idea_id]
        g = valid[valid["idea_id"] == idea_id] if len(valid) else None
        res = []
        for arm, eth in zip(sub["arm_id"], sub["ethics_flags"]):
            if eth > 0:
                res.append(dict(arm_id=arm, idea_id=idea_id, n_matches=0, wins=0.0, mean_score=0.0,
                                ethics_flags=int(eth)))
                continue
            as_a = g[g["arm_a"] == arm]["winner"] if g is not None else pd.Series(dtype=str)
            as_b = g[g["arm_b"] == arm]["winner"] if g is not None else pd.Series(dtype=str)
            n_m = len(as_a) + len(as_b)
            wins = float((as_a == "A").sum() + (as_b == "B").sum()
                         + 0.5 * ((as_a == "TIE").sum() + (as_b == "TIE").sum()))
            res.append(dict(arm_id=arm, idea_id=idea_id, n_matches=n_m, wins=wins,
                            mean_score=round(wins / n_m, 4) if n_m > 0 else 1.0, ethics_flags=0))
        res = pd.DataFrame(res).sort_values(["ethics_flags", "mean_score", "wins"],
                                            ascending=[True, False, False], kind="stable")
        res["rank"] = range(1, len(res) + 1)
        res["status"] = ["accepted" if e == 0 and r == 1 else "rejected"
                         for e, r in zip(res["ethics_flags"], res["rank"])]
        parts.append(res)
    ranking = pd.concat(parts, ignore_index=True)
    run.write("treatment_ranking.csv", ranking)
    _step_log(run, f"treatment review: {len(bad_arms)} ethics-flagged excluded; {len(rows)} pairwise matches "
                   f"-> {run.path('treatment_ranking.csv').name}")
    return ranking


def select_design(run, worst: bool = True, placebo: bool = True) -> pd.DataFrame:
    """Arms for the silicon experiment: per idea the best treatment and (optionally) the worst one,
    a placebo and the true control. Ethics-flagged texts are never used. Writes design.csv,
    which you may also edit by hand before simulate_responses()."""
    ranking = run.read("treatment_ranking.csv")
    if not len(ranking):
        raise RuntimeError("no treatment_ranking.csv yet: run review_treatments first")
    t = run.read("treatments.csv").set_index("arm_id")
    rows = []
    usable = ranking[ranking["ethics_flags"] == 0]
    for idea_id, g in usable.groupby("idea_id", sort=False):
        g = g.sort_values("rank")
        rows.append({"arm_id": g.iloc[0]["arm_id"], "role": "best", "idea_id": idea_id})
        if worst and len(g) > 1:
            rows.append({"arm_id": g.iloc[-1]["arm_id"], "role": "worst", "idea_id": idea_id})
    if placebo and "placebo" in t.index:
        rows.append({"arm_id": "placebo", "role": "placebo", "idea_id": None})
    rows.append({"arm_id": "control", "role": "control", "idea_id": None})
    d = pd.DataFrame(rows)
    d["text"] = [t.loc[a, "text"] if a in t.index else "" for a in d["arm_id"]]
    d["text"] = d["text"].fillna("")
    run.write("design.csv", d)
    _step_log(run, f"design: {len(d)} arms ({', '.join(d['role'].value_counts().index)}) -> {run.path('design.csv').name}")
    return d


# --- 5. silicon sample ------------------------------------------------------------------------

def stimulus_block(text) -> str:
    if text is None or (isinstance(text, float) and math.isnan(text)) or not str(text).strip():
        return ""
    return f"Please read the following text carefully.\n\n{str(text).strip()}\n\n"


def respondent_messages(run, persona_text: str, text) -> list[dict]:
    s = run.study
    opts = "\n".join(f"{i + 1}. {o}" for i, o in enumerate(s["response_options"]))
    return _messages(run, "respondent", persona=persona_text, stimulus=stimulus_block(text),
                     survey_question=s["survey_question"], options=opts)


def simulate_responses(run, models: list[str], design: str = "within", seed: int = 1,
             temperature: float | None = None) -> pd.DataFrame:
    """Silicon respondents answer the survey question in each arm of design.csv.

    design="within": every persona answers in every arm (as in the 2025 R script; analysed with
    paired t-tests). design="between": each persona is randomly assigned to one arm.
    Writes responses.csv.

    Each persona gets its own model call (replicate = row number in personas.csv), so two
    personas with the same attributes answer independently instead of sharing one cached answer.
    """
    models = [models] if isinstance(models, str) else list(models)
    if design not in ("within", "between"):
        raise ValueError("design must be 'within' or 'between'")
    personas = run.read("personas.csv")
    arms = run.read("design.csv")
    if not len(personas) or not len(arms):
        raise RuntimeError("need personas.csv (sample_personas) and design.csv (select_design)")
    arms["text"] = arms["text"].fillna("")
    pairs = []
    if design == "within":
        pairs = [(p, a) for p in range(len(personas)) for a in range(len(arms))]
    else:
        order = [a for a in range(len(arms)) for _ in range(math.ceil(len(personas) / len(arms)))]
        random.Random(seed).shuffle(order)
        pairs = [(p, order[p]) for p in range(len(personas))]
    texts = [render_persona(personas.iloc[p], run.study) for p in range(len(personas))]
    jobs, meta = [], []
    for model in models:
        for p, a in pairs:
            # replicate = persona row (1-based, as in R): identical persona texts must not share
            # one cached answer, or the t-tests count copies as independent respondents.
            pid, arm = personas.iloc[p]["persona_id"], arms.iloc[a]["arm_id"]
            jobs.append(dict(model=model, stage="respondent", replicate=p + 1, temperature=temperature,
                             hint={"n_options": len(run.study["response_options"])},
                             messages=respondent_messages(run, texts[p], arms.iloc[a]["text"]),
                             agent=dict(role="respondent", persona_template="render_persona", group_key=f"persona:{pid}",
                                        reads=[{"entity": f"persona:{pid}", "role": "context"},
                                               {"entity": f"treatment:{arm}", "role": "subject"}],
                                        produces=[f"response:{pid}:{arm}:{model}"])))
            meta.append((model, p, a))
    _step_log(run, f"simulate: {len(jobs)} respondent calls ({len(personas)} personas x "
          f"{len(arms) if design == 'within' else 1} arm(s) x {len(models)} model(s))")
    rows = []
    for (model, p, a), rec in zip(meta, chat_many(run, jobs)):
        code = parse_answer(rec["output"], run.study["response_options"]) if rec["status"] == "ok" else None
        rows.append({"persona_id": personas.iloc[p]["persona_id"], "arm_id": arms.iloc[a]["arm_id"],
                     "role": arms.iloc[a]["role"], "model": model, "design": design,
                     "code": code, "status": "ok" if code is not None else "failed",
                     "raw": rec["output"], "call_id": rec["call_id"]})
    new = pd.DataFrame(rows)
    new["code"] = new["code"].astype("Int64")
    run.add("responses.csv", new, ["persona_id", "arm_id", "model"])
    _step_log(run, f"responses: {int((new['status'] == 'ok').sum())} ok, {int((new['status'] == 'failed').sum())} failed -> responses.csv")
    return new


# --- 5a. room to move: is the experiment able to show anything? -------------------------------

def check_room(run, models: list[str], n: int = 50, design: str = "within",
               temperature: float | None = None) -> pd.DataFrame:
    """Before the full silicon sample: ask the first `n` personas the survey question without a
    stimulus (the control arm), and check whether the treatments have room to move the answers.

    Dienes (2019): the control group's mean can move at most to the end of the scale in the
    direction of the goal ("room to move"). If the expected standard error of an arm-vs-control
    difference is about as large as half that room, no result can be evidence either way (a floor
    or ceiling effect), so the experiment is not worth running in this form.

    The calls are the same ones simulate_responses() makes for the control arm, so they are
    reused for free later. Writes room_check.csv (one row per model and arm) and returns it.
    Flags: "floor" = expected SE >= room_to_move / 2; "exceeds_room" = the idea predicts a
    larger shift (predicted_effect or max_effect) than the room left.
    """
    from .stats import _sd, room_to_move
    models = [models] if isinstance(models, str) else list(models)
    personas, arms = run.read("personas.csv"), run.read("design.csv")
    if not len(personas) or not len(arms):
        raise RuntimeError("need personas.csv (sample_personas) and design.csv (select_design)")
    n = min(n, len(personas))
    texts = [render_persona(personas.iloc[p], run.study) for p in range(n)]
    k = len(run.study["response_options"])
    jobs = [dict(model=m, stage="respondent", replicate=p + 1, temperature=temperature,
                 hint={"n_options": k}, messages=respondent_messages(run, texts[p], ""),
                 agent=dict(role="respondent", name="respondent:room", persona_template="render_persona",
                            group_key=f"persona:{personas.iloc[p]['persona_id']}",
                            reads=[{"entity": f"persona:{personas.iloc[p]['persona_id']}", "role": "context"}]))
            for m in models for p in range(n)]
    recs = chat_many(run, jobs)
    sign = goal_sign(run.study)
    ideas = run.read("ideas.csv")
    ideas = ideas.set_index("idea_id") if len(ideas) else ideas
    n_total, n_arms = len(personas), len(arms)
    rows = []
    for j, m in enumerate(models):
        codes = [parse_answer(r["output"], run.study["response_options"]) if r["status"] == "ok" else None
                 for r in recs[j * n:(j + 1) * n]]
        x = [float(c) for c in codes if c is not None]
        mean = sum(x) / len(x) if x else float("nan")
        sd = _sd(x)
        room = room_to_move(mean, sign, k)
        # SE of an arm-vs-control difference in the full sample. "within": assumes no correlation
        # between a persona's two answers (conservative); "between": n_total / n_arms per arm.
        per_arm = n_total if design == "within" else max(1, n_total // n_arms)
        se = sd * math.sqrt(2 / per_arm) if not math.isnan(sd) else float("nan")
        for _, a in arms.iterrows():
            if a["role"] == "control":
                continue
            idea = a.get("idea_id")
            has = isinstance(idea, str) and len(ideas) and idea in ideas.index
            pe = float(ideas.loc[idea].get("predicted_effect", float("nan"))) if has else float("nan")
            mx = float(ideas.loc[idea].get("max_effect", float("nan"))) if has else float("nan")
            flags = []
            if not math.isnan(se) and not math.isnan(room) and se >= room / 2:
                flags.append("floor")
            if not math.isnan(room) and any(v > room for v in (pe, mx) if not math.isnan(v)):
                flags.append("exceeds_room")
            rows.append({"model": m, "arm_id": a["arm_id"], "role": a["role"], "idea_id": idea,
                         "n_pilot": len(x), "mean_control": mean, "sd_control": sd,
                         "room_to_move": room, "n_per_arm": per_arm, "expected_se": se,
                         "predicted_effect": pe, "max_effect": mx, "flags": " ".join(flags)})
    out = pd.DataFrame(rows)
    run.write("room_check.csv", out)
    for m, g in out.groupby("model", sort=False):
        r0 = g.iloc[0]
        print(f"room check {m}: control mean {r0['mean_control']:.2f} on 1-{k} (n={r0['n_pilot']}), "
              f"room to move {r0['room_to_move']:.2f}, expected SE {r0['expected_se']:.3f}; "
              f"{int(g['flags'].str.contains('floor').sum())} arm(s) floor, "
              f"{int(g['flags'].str.contains('exceeds_room').sum())} predict more than the room")
    return out
