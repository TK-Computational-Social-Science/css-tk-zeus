"""Steps 1-5 of the Zeus Protocol. Each step writes a CSV in the run folder (see README)."""
from __future__ import annotations

import math
import random
import warnings
from itertools import product

import pandas as pd

from .config import fill, goal_sign, read_prompt, study_block
from .llm import chat_many
from .parsing import as_bool, extract_json, num, parse_answer
from .population import render_persona

IDEA_SCORES = ["originality", "quality", "promise", "soundness", "contribution", "testability"]
TREAT_SCORES = ["alignment", "external_validity", "internal_validity", "originality",
                "contribution", "soundness"]


def _messages(run, prompt: str, **values) -> list[dict]:
    sys_t, user_t = read_prompt(prompt, run.prompts_dir)
    return [{"role": "system", "content": fill(sys_t, **values)},
            {"role": "user", "content": fill(user_t, **values)}]


def _base(run) -> dict:
    s = run.study
    lo, hi = s["treatment_words"]
    return dict(study_block=study_block(s), dv_name=s["dv_name"], goal=s["goal"],
                n_options=len(s["response_options"]),
                concept_definition=s["concept_definition"], survey_question=s["survey_question"],
                words=round((lo + hi) / 2), min_words=lo, max_words=hi)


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


# --- 1. ideas ---------------------------------------------------------------------------------

def generate_ideas(run, models: list[str], n: int = 10, batches: int = 1,
                   temperature: float | None = None) -> pd.DataFrame:
    """Each model proposes n ideas (per batch). Writes ideas.csv."""
    models = [models] if isinstance(models, str) else list(models)
    base = _base(run)
    jobs, meta = [], []
    for model, b in product(models, range(batches)):
        jobs.append(dict(model=model, stage="ideas", replicate=b, temperature=temperature,
                         messages=_messages(run, "idea_generation", n=n, **base),
                         hint={"n": n, "words": run.study["treatment_words"]}))
        meta.append((model, b))
    rows = []
    for (model, b), rec in zip(meta, chat_many(run, jobs)):
        obj = extract_json(rec["output"]) if rec["status"] == "ok" else None
        ideas = obj.get("ideas") if isinstance(obj, dict) else None
        if not isinstance(ideas, list):
            warnings.warn(f"ideas from {model} (batch {b}) could not be read; see calls.jsonl {rec['call_id']}")
            continue
        for i, it in enumerate(ideas):
            if isinstance(it, dict):
                rows.append(_idea_row(it, f"{model}_r0_{b * n + i + 1}", 0, model, rec["call_id"]))
    new = pd.DataFrame(rows)
    if len(new):
        run.add("ideas.csv", new, ["idea_id"])
    print(f"ideas: {len(new)} new ideas from {len(models)} model(s) -> ideas.csv")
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
                             messages=_messages(run, "idea_review", proposal=idea_text(row), **base)))
            meta.append((row["idea_id"], rv, rep))
    rows = [_review_row(rec, "idea_id", i, rv, rep, IDEA_SCORES)
            for (i, rv, rep), rec in zip(meta, chat_many(run, jobs))]
    new = pd.DataFrame(rows)
    allr = run.add("idea_reviews.csv", new, ["idea_id", "reviewer", "replicate"])
    ranking = rank_reviews(allr, "idea_id", accept_share)
    run.write("idea_ranking.csv", ranking)
    bad = int((new["decision"] == "unreadable").sum())
    print(f"idea reviews: {len(new)} reviews ({bad} unreadable); "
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
                  accept_share: float = 0.5) -> pd.DataFrame:
    """Generate one new idea at a time, showing the model the accepted and the rejected ideas
    (with the reviewers' criticism), review it, and repeat until `n_accepted` new ideas are
    accepted or `max_attempts` is reached (the loop of S00 - Hackathon - 2025.R)."""
    base = _base(run)
    got, new_ids = 0, []
    for attempt in range(1, max_attempts + 1):
        ranking = run.read("idea_ranking.csv")
        if not len(ranking):
            raise RuntimeError("no idea_ranking.csv yet: run review_ideas first")
        accepted, rejected = _feedback(run, ranking)
        ideas = run.read("ideas.csv")
        rnd = int(ideas["round"].max()) + 1
        rec = chat_many(run, [dict(model=model, stage="idea_iteration", replicate=attempt - 1,
                                   temperature=temperature, hint={"words": run.study["treatment_words"]},
                                   messages=_messages(run, "idea_iteration", accepted_ideas=accepted,
                                                      rejected_ideas=rejected, **base))],
                        raise_if_all_failed=False)[0]
        obj = extract_json(rec["output"]) if rec["status"] == "ok" else None
        if not isinstance(obj, dict):
            warnings.warn(f"attempt {attempt}: the new idea could not be read ({rec['call_id']})")
            continue
        row = _idea_row(obj, f"{model}_r{rnd}_1", rnd, model, rec["call_id"])
        run.add("ideas.csv", pd.DataFrame([row]), ["idea_id"])
        new_ids.append(row["idea_id"])
        ranking = review_ideas(run, reviewers, replicates, ideas=[row["idea_id"]],
                               temperature=temperature, accept_share=accept_share)
        status = ranking.set_index("idea_id").loc[row["idea_id"], "status"]
        print(f"iteration {attempt}/{max_attempts}: {row['idea_id']} {status}")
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
                                    n=n_per_idea, **base)) for i in ideas]
    if placebo:
        jobs.append(dict(model=model, stage="placebo", replicate=0, temperature=temperature,
                         hint={"words": run.study["treatment_words"]},
                         messages=_messages(run, "placebo_generation", **base)))
    recs = chat_many(run, jobs)
    rows = []
    for i, rec in zip(ideas, recs):
        obj = extract_json(rec["output"]) if rec["status"] == "ok" else None
        ts = obj.get("treatments") if isinstance(obj, dict) else None
        if not isinstance(ts, list):
            warnings.warn(f"treatments for {i} could not be read ({rec['call_id']})")
            continue
        for k, t in enumerate(ts, 1):
            text = str(t.get("text", "") if isinstance(t, dict) else t).strip()
            rows.append({"arm_id": f"{i}_t{k}", "arm_type": "treatment", "idea_id": i, "text": text,
                         "n_words": len(text.split()), "model": model, "call_id": rec["call_id"]})
    if placebo:
        obj = extract_json(recs[-1]["output"]) if recs[-1]["status"] == "ok" else None
        if isinstance(obj, dict) and obj.get("text"):
            text = str(obj["text"]).strip()
            rows.append({"arm_id": "placebo", "arm_type": "placebo", "idea_id": None, "text": text,
                         "n_words": len(text.split()), "model": model, "call_id": recs[-1]["call_id"]})
        else:
            warnings.warn("placebo could not be read")
    rows.append({"arm_id": "control", "arm_type": "control", "idea_id": None, "text": "",
                 "n_words": 0, "model": None, "call_id": None})
    new = pd.DataFrame(rows)
    run.add("treatments.csv", new, ["arm_id"])
    lo, hi = run.study["treatment_words"]
    off = new[(new["arm_type"] != "control") & ((new["n_words"] < lo) | (new["n_words"] > hi))]
    if len(off):
        warnings.warn(f"{len(off)} text(s) outside {lo}-{hi} words: {', '.join(off['arm_id'])}")
    print(f"treatments: {int((new['arm_type'] == 'treatment').sum())} treatments for {len(ideas)} idea(s)"
          f"{' + placebo' if placebo else ''} + control -> treatments.csv")
    return new


def review_treatments(run, reviewers: list[str], replicates: int = 5, arms: list[str] | None = None,
                      temperature: float | None = None, accept_share: float = 0.5) -> pd.DataFrame:
    """Second review round, of the treatment texts. Writes treatment_reviews.csv, treatment_ranking.csv."""
    reviewers = [reviewers] if isinstance(reviewers, str) else list(reviewers)
    t = run.read("treatments.csv")
    t = t[t["arm_type"] == "treatment"]
    if arms is not None:
        t = t[t["arm_id"].isin(arms)]
    ideas = run.read("ideas.csv").set_index("idea_id")
    base = _base(run)
    jobs, meta = [], []
    for _, row in t.iterrows():
        for rv, rep in product(reviewers, range(1, replicates + 1)):
            jobs.append(dict(model=rv, stage="treatment_review", replicate=rep, temperature=temperature,
                             messages=_messages(run, "treatment_review", idea=idea_text(ideas.loc[row["idea_id"]]),
                                                treatment=row["text"], **base)))
            meta.append((row["arm_id"], rv, rep))
    rows = [_review_row(rec, "arm_id", a, rv, rep, TREAT_SCORES)
            for (a, rv, rep), rec in zip(meta, chat_many(run, jobs))]
    allr = run.add("treatment_reviews.csv", pd.DataFrame(rows), ["arm_id", "reviewer", "replicate"])
    ranking = rank_reviews(allr, "arm_id", accept_share)
    ranking = ranking.merge(run.read("treatments.csv")[["arm_id", "idea_id"]], on="arm_id", how="left")
    run.write("treatment_ranking.csv", ranking)
    print(f"treatment reviews: {len(rows)} reviews; "
          f"{int((ranking['status'] == 'accepted').sum())}/{len(ranking)} treatments accepted -> treatment_ranking.csv")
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
    print(f"design: {len(d)} arms ({', '.join(d['role'].value_counts().index)}) -> design.csv")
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
            jobs.append(dict(model=model, stage="respondent", replicate=p + 1, temperature=temperature,
                             hint={"n_options": len(run.study["response_options"])},
                             messages=respondent_messages(run, texts[p], arms.iloc[a]["text"])))
            meta.append((model, p, a))
    print(f"simulate: {len(jobs)} respondent calls ({len(personas)} personas x "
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
    print(f"responses: {int((new['status'] == 'ok').sum())} ok, {int((new['status'] == 'failed').sum())} failed -> responses.csv")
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
                 hint={"n_options": k}, messages=respondent_messages(run, texts[p], ""))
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
