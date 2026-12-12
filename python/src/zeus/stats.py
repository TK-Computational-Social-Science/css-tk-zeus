"""Step 6: each arm against the control, per respondent model. Writes arm_summary.csv, analysis.csv.

Same formulas as the R version (computed by hand, so both give identical numbers):
- design "within": paired t-test on the personas that answered in both arms; Cohen's d_z.
- design "between": Welch t-test; Cohen's d with the average of the two variances.
- Holm correction across the arms of one model.
effect_toward_goal = difference (arm - control) signed so that positive = moved toward the goal.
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


def analyze(run, alpha: float = 0.05) -> pd.DataFrame:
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
            rows.append(dict(model=model, arm_id=arm, role=roles[arm], test=test, n_arm=n_a,
                             n_control=n_c, mean_arm=ma, mean_control=mc, **res,
                             effect_toward_goal=sign * res["diff"],
                             review_score=float(review_score.get(arm, NAN))))
    out = pd.DataFrame(rows)
    if len(out):
        out["p_holm"] = np.nan
        for model, idx in out.groupby("model").groups.items():
            out.loc[idx, "p_holm"] = holm(out.loc[idx, "p"].tolist())
        out["significant"] = out["p_holm"] < alpha
        cols = ["model", "arm_id", "role", "test", "n_arm", "n_control", "mean_arm", "mean_control",
                "diff", "effect_toward_goal", "ci_low", "ci_high", "se", "t", "df", "p", "p_holm",
                "significant", "cohens_d", "review_score"]
        out = out[cols]
    run.write("analysis.csv", out)
    best = out[out["role"] == "best"]
    if best["review_score"].notna().sum() >= 3:
        rr = best[["review_score", "effect_toward_goal"]].dropna()
        if rr["effect_toward_goal"].std() > 0 and rr["review_score"].std() > 0:
            print(f"correlation review score vs effect (best arms): {rr.corr().iloc[0, 1]:.2f}")
    print(f"analysis: {len(out)} comparisons with control -> analysis.csv, arm_summary.csv")
    return out
