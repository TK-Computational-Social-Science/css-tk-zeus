"""Review reliability diagnostics for LLM reviewers (Zeus steps 2 and 4).

Is the reviewers' scoring signal or noise? Reads a Zeus review table (idea_reviews.csv or
treatment_reviews.csv: one row per target x reviewer x replicate) and reports, per score:

  1. Spread     - SD, number of distinct values used, share of the most common value
                  (ceiling / compression: "everything gets a 7").
  2. Agreement  - between reviewers: Spearman of their per-target means, Krippendorff's
                  alpha (interval) on per-target means; within reviewer: replicate SD.
  3. Variance decomposition (generalizability theory, targets x reviewers x replicates):
                  share of score variance due to the TARGET (signal) vs the REVIEWER
                  (one model is harsher), the TARGET x REVIEWER interaction (models disagree
                  about which target is better) and replicate noise; and the reliability
                  of the mean score used for ranking (G coefficient).
  4. Decisions  - accept/reject agreement between reviewers.

Usage:
    python review_reliability.py runs/<run>/idea_reviews.csv            # target column: idea_id
    python review_reliability.py runs/<run>/treatment_reviews.csv --target arm_id
Writes <input>_reliability.csv and <input>_reliability.md next to the input.
"""
from __future__ import annotations

import argparse
import warnings
import itertools
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st

warnings.filterwarnings("ignore")  # constant scores make correlations undefined; reported as nan
KNOWN_SCORES = ["originality", "quality", "promise", "soundness", "contribution", "alignment",
                "external_validity", "internal_validity", "overall", "confidence", "score"]


def krippendorff_interval(units: list[np.ndarray]) -> float:
    """Krippendorff's alpha, interval metric. units: list of value arrays (one per target)."""
    units = [u[~np.isnan(u)] for u in units]
    units = [u for u in units if len(u) >= 2]
    if not units:
        return float("nan")
    n = sum(len(u) for u in units)
    d_o = sum(((u[:, None] - u[None, :]) ** 2).sum() / (len(u) - 1) for u in units) / n
    allv = np.concatenate(units)
    d_e = ((allv[:, None] - allv[None, :]) ** 2).sum() / (n * (n - 1))
    return float(1 - d_o / d_e) if d_e > 0 else float("nan")


def g_study(df: pd.DataFrame, target: str, col: str) -> dict:
    """Variance components for a crossed targets x reviewers design with replicates.

    Uses the complete, balanced part of the data (targets rated by every reviewer the same
    number of times). Negative estimates are set to 0, as is conventional.
    """
    d = df[[target, "reviewer", "replicate", col]].dropna()
    k = d.groupby([target, "reviewer"]).size()
    n_k = int(k.min()) if len(k) else 0
    reviewers = sorted(d["reviewer"].unique())
    full = k.unstack().reindex(columns=reviewers).dropna()
    full = full[(full >= n_k).all(axis=1)]
    if n_k < 1 or len(full) < 2 or len(reviewers) < 1:
        return {}
    d = d[d[target].isin(full.index)]
    d = d.sort_values([target, "reviewer", "replicate"])
    d = d[d.groupby([target, "reviewer"]).cumcount() < n_k]
    n_p, n_r = len(full), len(reviewers)
    y = d[col].to_numpy(float)
    gm = y.mean()
    mp = d.groupby(target)[col].mean()
    mr = d.groupby("reviewer")[col].mean()
    mpr = d.groupby([target, "reviewer"])[col].mean()
    ss_p = n_r * n_k * ((mp - gm) ** 2).sum()
    ss_r = n_p * n_k * ((mr - gm) ** 2).sum()
    cell = mpr.reset_index()
    cell["fit"] = cell[target].map(mp) + cell["reviewer"].map(mr) - gm
    ss_pr = n_k * ((cell[col] - cell["fit"]) ** 2).sum()
    ss_e = ((d[col] - pd.MultiIndex.from_frame(d[[target, "reviewer"]]).map(mpr)) ** 2).sum()
    df_p, df_r, df_pr, df_e = n_p - 1, n_r - 1, (n_p - 1) * (n_r - 1), n_p * n_r * (n_k - 1)
    ms = lambda ss, dfree: ss / dfree if dfree > 0 else float("nan")
    ms_p, ms_r, ms_pr, ms_e = ms(ss_p, df_p), ms(ss_r, df_r), ms(ss_pr, df_pr), ms(ss_e, df_e)
    v_e = ms_e if n_k > 1 else 0.0
    if n_r > 1:
        v_pr = max(0.0, (ms_pr - (ms_e if n_k > 1 else 0)) / n_k)
        v_p = max(0.0, (ms_p - ms_pr) / (n_r * n_k))
        v_r = max(0.0, (ms_r - ms_pr) / (n_p * n_k))
    else:                      # one reviewer: interaction is not separable from the target
        v_pr, v_r = float("nan"), float("nan")
        v_p = max(0.0, (ms_p - v_e) / n_k)
    parts = {"target": v_p, "reviewer": v_r, "target_x_reviewer": v_pr, "replicate_noise": v_e}
    tot = sum(v for v in parts.values() if not np.isnan(v))
    out = {f"var_share_{k_}": (v / tot if tot > 0 and not np.isnan(v) else float("nan")) for k_, v in parts.items()}
    # reliability of the mean over all reviewers x replicates (relative decisions: ranking targets)
    err = (0 if np.isnan(v_pr) else v_pr) / n_r + v_e / (n_r * n_k)
    out["G_coefficient_mean_score"] = v_p / (v_p + err) if (v_p + err) > 0 else float("nan")
    out["g_targets_used"], out["g_reviewers"], out["g_replicates"] = n_p, n_r, n_k
    return out


def analyze(df: pd.DataFrame, target: str) -> pd.DataFrame:
    df = df[df.get("decision", pd.Series("x", index=df.index)) != "unreadable"].copy()
    cols = [c for c in KNOWN_SCORES if c in df.columns and pd.to_numeric(df[c], errors="coerce").notna().any()]
    for c in cols:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    reviewers = sorted(df["reviewer"].unique())
    rows = []
    for c in cols:
        x = df[c].dropna()
        r = {"score": c, "n": len(x), "mean": x.mean(), "sd": x.std(ddof=1),
             "distinct_values": x.nunique(), "share_most_common": x.value_counts(normalize=True).iloc[0],
             "most_common_value": x.value_counts().index[0]}
        means = df.groupby([target, "reviewer"])[c].mean().unstack()
        rhos = [st.spearmanr(means[a], means[b], nan_policy="omit")[0]
                for a, b in itertools.combinations(reviewers, 2)]
        r["between_reviewer_spearman_mean"] = float(np.nanmean(rhos)) if rhos else float("nan")
        r["krippendorff_alpha_reviewers"] = krippendorff_interval([row.to_numpy(float) for _, row in means.iterrows()])
        rep_sd = df.groupby([target, "reviewer"])[c].std(ddof=1)
        r["within_reviewer_replicate_sd"] = rep_sd.mean()
        r.update(g_study(df, target, c))
        rows.append(r)
    return pd.DataFrame(rows)


def decision_agreement(df: pd.DataFrame, target: str) -> dict:
    d = df[df["decision"].isin(["accept", "reject"])]
    maj = d.assign(acc=d["decision"] == "accept").groupby([target, "reviewer"])["acc"].mean().unstack() > 0.5
    reviewers = list(maj.columns)
    pairs = [((maj[a] == maj[b]).mean(), a, b) for a, b in itertools.combinations(reviewers, 2)]
    return {"accept_rate_by_reviewer": d.assign(acc=d["decision"] == "accept").groupby("reviewer")["acc"].mean().round(3).to_dict(),
            "pairwise_majority_agreement": {f"{a} vs {b}": round(float(p), 3) for p, a, b in pairs}}


def verdict(row) -> str:
    g, t = row.get("G_coefficient_mean_score", np.nan), row.get("var_share_target", np.nan)
    if np.isnan(g):
        return "not enough data"
    if g >= 0.8 and t >= 0.3:
        return "usable signal"
    if g >= 0.6:
        return "weak signal"
    return "mostly noise"


def markdown(res: pd.DataFrame, dec: dict, src: str) -> str:
    show = ["score", "sd", "distinct_values", "share_most_common", "between_reviewer_spearman_mean",
            "krippendorff_alpha_reviewers", "var_share_target", "var_share_reviewer",
            "var_share_target_x_reviewer", "var_share_replicate_noise", "G_coefficient_mean_score", "verdict"]
    t = res.assign(verdict=res.apply(verdict, axis=1))[[c for c in show if c in res.columns or c == "verdict"]]
    lines = [f"# Review reliability: {src}", "",
             "How to read: `var_share_target` is the share of score variance that comes from the targets "
             "really differing (signal). `var_share_reviewer` = one reviewer is harsher; "
             "`target_x_reviewer` = reviewers disagree about WHICH target is better; "
             "`replicate_noise` = the same reviewer gives different scores on re-asking. "
             "`G_coefficient_mean_score` is the reliability of the mean score used for ranking "
             "(>= .8 good, < .6 mostly noise).", "",
             t.round(3).to_markdown(index=False), "", "## Accept / reject", "",
             f"- Accept rate by reviewer: {dec['accept_rate_by_reviewer']}",
             f"- Agreement of reviewers' majority decisions: {dec['pairwise_majority_agreement']}"]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("reviews")
    ap.add_argument("--target", default=None, help="target column (default: idea_id or arm_id)")
    a = ap.parse_args()
    p = Path(a.reviews)
    df = pd.read_csv(p)
    target = a.target or ("idea_id" if "idea_id" in df.columns else "arm_id")
    res = analyze(df, target)
    dec = decision_agreement(df, target) if "decision" in df.columns else {"accept_rate_by_reviewer": {}, "pairwise_majority_agreement": {}}
    res.assign(verdict=res.apply(verdict, axis=1)).to_csv(p.with_name(p.stem + "_reliability.csv"), index=False)
    md = markdown(res, dec, p.name)
    p.with_name(p.stem + "_reliability.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
