"""Step 6: each arm against the control, per respondent model. Writes arm_summary.csv, analysis.csv.

Same formulas as the R version (computed by hand, so both give identical numbers):
- design "within": paired t-test on the personas that answered in both arms; Cohen's d_z.
- design "between": Welch t-test; Cohen's d with the average of the two variances.
- Holm correction across the arms of one model.
effect_toward_goal = difference (arm - control) signed so that positive = moved toward the goal.

Bayes factors (Dienes 2019, "How do I know what my theory predicts?"): every arm also gets a
Bayes factor for "the arm moves the answers toward the goal" (H1) against "no effect" (H0).
- H1 is a half-normal distribution on effect_toward_goal, in raw answer-scale points, with mode 0.
- Its scale (standard deviation) follows the room-to-move heuristic: the control group's mean can
  move at most to the end of the scale in the direction of the goal, so scale = room_to_move / 2.
- The data enter as a normal likelihood: effect_toward_goal with its standard error.
- bf > 3: evidence for H1; bf < 1/3: evidence for H0 (the arm does nothing); otherwise the data
  are insensitive. rr_low / rr_high: the robustness region, i.e. the range of scales that lead to
  the same conclusion (0 and inf mean the region reaches the end of the range that was searched).
- bf_idea uses the idea's own prediction instead: scale = the idea's max_effect / 2.
"""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy import stats as st

from .config import goal_sign

NAN = float("nan")


def holm(p: list[float]) -> list[float]:
    idx = [i for i, x in enumerate(p) if not math.isnan(x)]
    order = sorted(idx, key=lambda i: p[i])
    m, out, run_max = len(order), [NAN] * len(p), 0.0
    for r, i in enumerate(order):
        run_max = max(run_max, min(1.0, (m - r) * p[i]))
        out[i] = run_max
    return out


def _sd(x) -> float:
    return float(np.std(x, ddof=1)) if len(x) > 1 else NAN


def welch(a, b) -> dict:
    na, nb = len(a), len(b)
    va, vb = _sd(a) ** 2, _sd(b) ** 2
    diff = float(np.mean(a) - np.mean(b)) if na and nb else NAN
    se = math.sqrt(va / na + vb / nb) if na > 1 and nb > 1 else NAN
    if not se or math.isnan(se):
        return dict(diff=diff, se=NAN, t=NAN, df=NAN, p=NAN, ci_low=NAN, ci_high=NAN, cohens_d=NAN)
    df = (va / na + vb / nb) ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
    t = diff / se
    q = st.t.ppf(0.975, df)
    pooled = math.sqrt((va + vb) / 2)
    return dict(diff=diff, se=se, t=t, df=df, p=float(2 * st.t.sf(abs(t), df)),
                ci_low=diff - q * se, ci_high=diff + q * se, cohens_d=diff / pooled if pooled else NAN)


def paired(d) -> dict:
    n = len(d)
    diff = float(np.mean(d)) if n else NAN
    sd = _sd(d)
    if n < 2 or not sd or math.isnan(sd):
        return dict(diff=diff, se=NAN, t=NAN, df=NAN, p=NAN, ci_low=NAN, ci_high=NAN, cohens_d=NAN)
    se = sd / math.sqrt(n)
    t, df = diff / se, n - 1
    q = st.t.ppf(0.975, df)
    return dict(diff=diff, se=se, t=t, df=df, p=float(2 * st.t.sf(abs(t), df)),
                ci_low=diff - q * se, ci_high=diff + q * se, cohens_d=diff / sd)


def log_bf_half_normal(obs: float, se: float, scale: float) -> float:
    """Natural log of the Bayes factor of H1: half-normal(0, scale) on the positive side, vs H0: 0.

    Normal likelihood, closed form, the same formula as in R:
    BF = 2 N(obs; 0, sqrt(scale^2 + se^2)) Phi(m / v) / N(obs; 0, se),
    with m = obs scale^2 / (scale^2 + se^2) and v = scale se / sqrt(scale^2 + se^2).
    """
    if any(math.isnan(x) for x in (obs, se, scale)) or se <= 0 or scale <= 0:
        return NAN
    tot = math.sqrt(scale ** 2 + se ** 2)
    m, v = obs * scale ** 2 / tot ** 2, scale * se / tot
    return (math.log(2) + st.norm.logpdf(obs, 0, tot) + st.norm.logcdf(m / v)
            - st.norm.logpdf(obs, 0, se))


def bf_conclusion(log_bf: float, threshold: float = 3.0) -> str:
    if math.isnan(log_bf):
        return ""
    if log_bf > math.log(threshold):
        return "H1"
    if log_bf < -math.log(threshold):
        return "H0"
    return "insensitive"


def robustness_region(obs: float, se: float, scale: float, room: float,
                      threshold: float = 3.0) -> tuple[float, float]:
    """Smallest and largest H1 scale (searched on 0.01 to 2 x room_to_move, in steps of 0.01 x room)
    that give the same conclusion as `scale`. 0 / inf: the region reaches the end of the search."""
    if any(math.isnan(x) for x in (obs, se, scale, room)) or room <= 0:
        return NAN, NAN
    target = bf_conclusion(log_bf_half_normal(obs, se, scale), threshold)
    grid = [room * k / 100 for k in range(1, 201)]
    same = [bf_conclusion(log_bf_half_normal(obs, se, g), threshold) == target for g in grid]
    i = min(range(len(grid)), key=lambda k: abs(grid[k] - scale))
    if not same[i]:
        return NAN, NAN
    lo = hi = i
    while lo > 0 and same[lo - 1]:
        lo -= 1
    while hi < len(grid) - 1 and same[hi + 1]:
        hi += 1
    return (0.0 if lo == 0 else grid[lo]), (math.inf if hi == len(grid) - 1 else grid[hi])


def room_to_move(mean_control: float, sign: int, n_options: int) -> float:
    """How far the control group's mean can move toward the goal before it hits the end of the scale."""
    if math.isnan(mean_control):
        return NAN
    return float(n_options - mean_control) if sign > 0 else float(mean_control - 1)


def _exp(x: float) -> float:
    return NAN if math.isnan(x) else (math.inf if x > 700 else math.exp(x))


def _bayes(obs: float, se: float, room: float, idea_max: float, threshold: float) -> dict:
    scale = room / 2 if not math.isnan(room) and room > 0 else NAN
    lb = log_bf_half_normal(obs, se, scale)
    lo, hi = robustness_region(obs, se, scale, room, threshold)
    lbi = log_bf_half_normal(obs, se, idea_max / 2) if not math.isnan(idea_max) else NAN
    return dict(room_to_move=room, h1_scale=scale, bf=_exp(lb),
                log10_bf=lb / math.log(10) if not math.isnan(lb) else NAN,
                bf_conclusion=bf_conclusion(lb, threshold), rr_low=lo, rr_high=hi,
                idea_max_effect=idea_max,
                bf_idea=_exp(lbi))


def _idea_max_effects(run) -> pd.Series:
    """max_effect of the idea behind each arm (NaN if the idea gave none)."""
    d, ideas = run.read("design.csv"), run.read("ideas.csv")
    if not len(d) or not len(ideas) or "max_effect" not in ideas.columns or "idea_id" not in d.columns:
        return pd.Series(dtype=float)
    mx = pd.to_numeric(ideas.set_index("idea_id")["max_effect"], errors="coerce")
    return pd.Series({a: float(mx.get(i, NAN)) if isinstance(i, str) else NAN
                      for a, i in zip(d["arm_id"], d["idea_id"])})


def analyze(run, alpha: float = 0.05, bf_threshold: float = 3.0) -> pd.DataFrame:
    r = run.read("responses.csv")
    if not len(r):
        raise RuntimeError("no responses.csv yet: run simulate_responses first")
    sign = goal_sign(run.study)
    ok = r[r["status"] == "ok"].copy()
    ok["code"] = ok["code"].astype(float)
    roles = r.drop_duplicates("arm_id").set_index("arm_id")["role"]
    arm_order = list(dict.fromkeys(r["arm_id"]))

    summ = []
    for (model, arm), g in r.groupby(["model", "arm_id"], sort=False):
        x = g.loc[g["status"] == "ok", "code"].astype(float).to_numpy()
        n = len(x)
        m, sd = (float(x.mean()) if n else NAN), _sd(x)
        se = sd / math.sqrt(n) if n > 1 else NAN
        q = st.t.ppf(0.975, n - 1) if n > 1 else NAN
        summ.append(dict(model=model, arm_id=arm, role=roles[arm], n=n, n_failed=int(len(g) - n),
                         mean=m, sd=sd, se=se, ci_low=m - q * se, ci_high=m + q * se))
    summary = pd.DataFrame(summ)
    run.write("arm_summary.csv", summary)

    tr = run.read("treatment_ranking.csv")
    review_score = tr.set_index("arm_id")["mean_score"] if len(tr) else pd.Series(dtype=float)
    idea_max = _idea_max_effects(run)
    n_options = len(run.study["response_options"])
    rows = []
    for model, g in ok.groupby("model", sort=False):
        design = str(r.loc[r["model"] == model, "design"].iloc[0])
        ctrl = g[g["arm_id"] == "control"]
        if not len(ctrl):
            raise RuntimeError(f"model {model}: no control responses")
        for arm in arm_order:
            if arm == "control":
                continue
            a = g[g["arm_id"] == arm]
            if design == "within":
                m = a.merge(ctrl, on="persona_id", suffixes=("_a", "_c"))
                res = paired((m["code_a"] - m["code_c"]).to_numpy())
                n_a = n_c = len(m)
                ma, mc = (m["code_a"].mean(), m["code_c"].mean()) if len(m) else (NAN, NAN)
                test = "paired t-test"
            else:
                res = welch(a["code"].to_numpy(), ctrl["code"].to_numpy())
                n_a, n_c = len(a), len(ctrl)
                ma, mc = a["code"].mean(), ctrl["code"].mean()
                test = "Welch t-test"
            bayes = _bayes(sign * res["diff"], res["se"], room_to_move(float(mc), sign, n_options),
                           float(idea_max.get(arm, NAN)), bf_threshold)
            rows.append(dict(model=model, arm_id=arm, role=roles[arm], test=test, n_arm=n_a,
                             n_control=n_c, mean_arm=ma, mean_control=mc, **res,
                             effect_toward_goal=sign * res["diff"],
                             review_score=float(review_score.get(arm, NAN)), **bayes))
    out = pd.DataFrame(rows)
    if len(out):
        out["p_holm"] = np.nan
        for model, idx in out.groupby("model").groups.items():
            out.loc[idx, "p_holm"] = holm(out.loc[idx, "p"].tolist())
        out["significant"] = out["p_holm"] < alpha
        cols = ["model", "arm_id", "role", "test", "n_arm", "n_control", "mean_arm", "mean_control",
                "diff", "effect_toward_goal", "ci_low", "ci_high", "se", "t", "df", "p", "p_holm",
                "significant", "cohens_d", "room_to_move", "h1_scale", "bf", "log10_bf",
                "bf_conclusion", "rr_low", "rr_high", "idea_max_effect", "bf_idea", "review_score"]
        out = out[cols]
    run.write("analysis.csv", out)
    best = out[out["role"] == "best"]
    if best["review_score"].notna().sum() >= 3:
        rr = best[["review_score", "effect_toward_goal"]].dropna()
        if rr["effect_toward_goal"].std() > 0 and rr["review_score"].std() > 0:
            print(f"correlation review score vs effect (best arms): {rr.corr().iloc[0, 1]:.2f}")
    print(f"analysis: {len(out)} comparisons with control -> analysis.csv, arm_summary.csv")
    return out
