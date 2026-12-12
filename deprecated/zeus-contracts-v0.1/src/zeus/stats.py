"""The only statistics the protocol needs: t-tests, correlations, multiple-comparison correction.

``compare_arms`` turns responses into the step-6 ``AnalysisResult``. The validator calls the
same function to recompute any analysis a team submits, so a hand-made analysis.json must
match it (within rounding) or validation fails.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Iterable, Sequence

import numpy as np
from scipy import stats as sps

from .contracts import AnalysisResult, Comparison, CorrelationResult, Preregistration, SiliconResponse, StudySpec


def _f(x: float | np.floating | None) -> float | None:
    """JSON-safe float: NaN/inf -> None."""
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def welch_ttest(a: Sequence[float], b: Sequence[float], alpha: float = 0.05) -> dict[str, float | int | None]:
    """Two-sample Welch t-test of mean(a) - mean(b), with CI and Cohen's d (pooled SD)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    na, nb = len(a), len(b)
    out: dict[str, float | int | None] = {"n_a": na, "n_b": nb, "mean_a": None, "mean_b": None, "diff": None,
                                          "se": None, "t": None, "df": None, "p": None, "ci_low": None,
                                          "ci_high": None, "cohen_d": None}
    if na == 0 or nb == 0:
        return out
    ma, mb = a.mean(), b.mean()
    out.update(mean_a=_f(ma), mean_b=_f(mb), diff=_f(ma - mb))
    if na < 2 or nb < 2:
        return out
    va, vb = a.var(ddof=1), b.var(ddof=1)
    se = math.sqrt(va / na + vb / nb)
    pooled = math.sqrt(((na - 1) * va + (nb - 1) * vb) / (na + nb - 2))
    out["cohen_d"] = _f((ma - mb) / pooled) if pooled > 0 else None
    if se == 0:  # every answer identical in both arms: common with LLM respondents
        out["se"] = 0.0
        return out
    df = (va / na + vb / nb) ** 2 / ((va / na) ** 2 / (na - 1) + (vb / nb) ** 2 / (nb - 1))
    t = (ma - mb) / se
    q = sps.t.ppf(1 - alpha / 2, df)
    out.update(se=_f(se), t=_f(t), df=_f(df), p=_f(2 * sps.t.sf(abs(t), df)),
               ci_low=_f(ma - mb - q * se), ci_high=_f(ma - mb + q * se))
    return out


def paired_ttest(a: Sequence[float], b: Sequence[float], alpha: float = 0.05) -> dict[str, float | int | None]:
    """Paired t-test of mean(a - b) for aligned pairs (same persona in both arms). Cohen's d_z."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) != len(b):
        raise ValueError("paired test needs aligned samples of equal length")
    n = len(a)
    d = a - b
    out: dict[str, float | int | None] = {"n_a": n, "n_b": n, "mean_a": _f(a.mean()) if n else None,
                                          "mean_b": _f(b.mean()) if n else None, "diff": _f(d.mean()) if n else None,
                                          "se": None, "t": None, "df": None, "p": None, "ci_low": None,
                                          "ci_high": None, "cohen_d": None}
    if n < 2:
        return out
    sd = d.std(ddof=1)
    out["df"] = float(n - 1)
    if sd == 0:
        out["se"] = 0.0
        return out
    se = sd / math.sqrt(n)
    t = d.mean() / se
    q = sps.t.ppf(1 - alpha / 2, n - 1)
    out.update(se=_f(se), t=_f(t), p=_f(2 * sps.t.sf(abs(t), n - 1)), ci_low=_f(d.mean() - q * se),
               ci_high=_f(d.mean() + q * se), cohen_d=_f(d.mean() / sd))
    return out


def correlation(x: Sequence[float], y: Sequence[float], method: str = "pearson") -> dict[str, float | int | None]:
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = len(x)
    if n < 3 or np.std(x) == 0 or np.std(y) == 0:
        return {"n": n, "r": None, "p": None}
    res = sps.pearsonr(x, y) if method == "pearson" else sps.spearmanr(x, y)
    return {"n": n, "r": _f(res[0]), "p": _f(res[1])}


def p_adjust(ps: Sequence[float | None], method: str = "holm") -> list[float | None]:
    """Holm or Bonferroni adjustment; ``None`` p-values stay ``None`` and do not count."""
    idx = [i for i, p in enumerate(ps) if p is not None]
    m = len(idx)
    out: list[float | None] = [None] * len(ps)
    if method == "none" or m == 0:
        return list(ps)
    if method == "bonferroni":
        for i in idx:
            out[i] = min(1.0, ps[i] * m)  # type: ignore[operator]
        return out
    if method != "holm":
        raise ValueError(f"unknown correction {method!r}")
    order = sorted(idx, key=lambda i: ps[i])  # type: ignore[arg-type,return-value]
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * ps[i]))  # type: ignore[operator]
        out[i] = running
    return out


def compare_arms(
    responses: Iterable[SiliconResponse],
    prereg: Preregistration,
    study: StudySpec,
    *,
    analysis_id: str = "primary",
    by_model: bool = False,
) -> AnalysisResult:
    """Every preregistered arm vs the control, with the preregistered test and correction.

    Excludes failed parses and non-substantive answers (counted in ``excluded``).
    For repeated answers (replicates) of one persona in one arm, the persona's mean is used,
    so personas, not calls, are the unit of analysis.
    """
    phash = prereg.content_hash()
    rows = [r for r in responses if r.prereg_hash == phash]
    excluded = {"failed": 0, "nonsubstantive": 0}
    # values[(model or None, arm)][persona] -> list of codes
    values: dict[tuple[str | None, str], dict[str, list[int]]] = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r.status == "failed" or r.value is None:
            excluded["failed"] += 1
            continue
        if r.value in study.nonsubstantive_codes:
            excluded["nonsubstantive"] += 1
            continue
        values[(r.respondent_model if by_model else None, r.arm_id)][r.persona_id].append(r.value)

    models = sorted({m for m, _ in values}, key=str) or [None]
    ctrl = prereg.control_arm_id
    comps: list[Comparison] = []
    sign = study.goal_sign()
    for model in models:
        cmap = values.get((model, ctrl), {})
        for arm in prereg.arms:
            if arm.arm_id == ctrl:
                continue
            amap = values.get((model, arm.arm_id), {})
            if prereg.primary_test == "paired":
                common = sorted(set(amap) & set(cmap))
                res = paired_ttest([np.mean(amap[p]) for p in common], [np.mean(cmap[p]) for p in common], prereg.alpha)
            else:
                res = welch_ttest([np.mean(v) for v in amap.values()], [np.mean(v) for v in cmap.values()], prereg.alpha)
            comps.append(
                Comparison(
                    arm_id=arm.arm_id,
                    control_arm_id=ctrl,
                    respondent_model=model,
                    test=prereg.primary_test,
                    n_arm=int(res["n_a"]),
                    n_control=int(res["n_b"]),
                    mean_arm=res["mean_a"],
                    mean_control=res["mean_b"],
                    diff=res["diff"],
                    effect_toward_goal=None if res["diff"] is None else sign * res["diff"],
                    se=res["se"],
                    t=res["t"],
                    df=res["df"],
                    p=res["p"],
                    p_adjusted=None,
                    ci_low=res["ci_low"],
                    ci_high=res["ci_high"],
                    cohen_d=res["cohen_d"],
                )
            )
    # Correct within each respondent model (one family of tests per model).
    for model in models:
        group = [c for c in comps if c.respondent_model == model]
        for c, padj in zip(group, p_adjust([c.p for c in group], prereg.correction)):
            c.p_adjusted = padj
    return AnalysisResult(analysis_id=analysis_id, study_id=study.study_id, prereg_hash=phash, comparisons=comps,
                          excluded=excluded)


def review_effect_correlation(
    analysis: AnalysisResult, overall_by_arm: dict[str, float], *, method: str = "spearman", x_name: str = "treatment_review_overall"
) -> CorrelationResult:
    """Do reviewer scores predict silicon effects? (one point per arm; pooled comparisons only)."""
    pairs = [(overall_by_arm[c.arm_id], c.effect_toward_goal) for c in analysis.comparisons
             if c.respondent_model is None and c.arm_id in overall_by_arm and c.effect_toward_goal is not None]
    res = correlation([p[0] for p in pairs], [p[1] for p in pairs], method)
    return CorrelationResult(x=x_name, y="effect_toward_goal", method=method, n=int(res["n"]), r=res["r"], p=res["p"])  # type: ignore[arg-type]
