"""Step 6b: figures in <run>/plots/ (same three figures as the R version)."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from .config import goal_sign  # noqa: E402

ROLE_COLORS = {"control": "#555555", "placebo": "#9e9e9e", "best": "#1f77b4", "worst": "#d62728"}


def plot_results(run) -> list[str]:
    summ, an, resp = run.read("arm_summary.csv"), run.read("analysis.csv"), run.read("responses.csv")
    if not len(summ):
        raise RuntimeError("run analyze first")
    out = run.path("plots")
    out.mkdir(exist_ok=True)
    models = list(dict.fromkeys(summ["model"]))
    files = []

    fig, axes = plt.subplots(len(models), 1, figsize=(9, 3.2 * len(models)), squeeze=False)
    for ax, m in zip(axes[:, 0], models):
        s = summ[summ["model"] == m].reset_index(drop=True)
        y = np.arange(len(s))
        for i, r in s.iterrows():
            ax.errorbar(r["mean"], i, xerr=[[r["mean"] - r["ci_low"]], [r["ci_high"] - r["mean"]]],
                        fmt="o", color=ROLE_COLORS.get(r["role"], "k"), capsize=3)
        ax.set_yticks(y, [f"{a} ({ro})" for a, ro in zip(s["arm_id"], s["role"])], fontsize=8)
        ax.invert_yaxis()
        ax.set_title(f"Mean answer by arm, 95% CI  [{m}]", fontsize=10)
        ax.set_xlabel("answer code")
    fig.tight_layout()
    files.append(str(out / "means_by_arm.png"))
    fig.savefig(files[-1], dpi=150)
    plt.close(fig)

    if len(an):
        fig, axes = plt.subplots(len(models), 1, figsize=(9, 3.2 * len(models)), squeeze=False)
        sg = goal_sign(run.study)
        for ax, m in zip(axes[:, 0], models):
            a = an[an["model"] == m].reset_index(drop=True)
            for i, r in a.iterrows():
                e = r["effect_toward_goal"]
                c1, c2 = sorted([sg * r["ci_low"], sg * r["ci_high"]])
                ax.barh(i, e, color=ROLE_COLORS.get(r["role"], "k"), alpha=0.8)
                ax.plot([c1, c2], [i, i], color="k", lw=1)
                if r.get("significant") is True or str(r.get("significant")) == "True":
                    ax.text(c2, i, " *", va="center")
            ax.axvline(0, color="k", lw=0.8)
            ax.set_yticks(range(len(a)), [f"{x} ({ro})" for x, ro in zip(a["arm_id"], a["role"])], fontsize=8)
            ax.invert_yaxis()
            ax.set_title(f"Effect vs control toward the goal, 95% CI (* Holm p < .05)  [{m}]", fontsize=10)
            ax.set_xlabel(f"difference in answer code, signed so that > 0 = toward '{run.study['goal']}'")
        fig.tight_layout()
        files.append(str(out / "effects_vs_control.png"))
        fig.savefig(files[-1], dpi=150)
        plt.close(fig)

    ok = resp[resp["status"] == "ok"]
    k = len(run.study["response_options"])
    fig, axes = plt.subplots(len(models), 1, figsize=(9, 3.2 * len(models)), squeeze=False)
    cmap = plt.get_cmap("RdBu", k)
    for ax, m in zip(axes[:, 0], models):
        g = ok[ok["model"] == m]
        arms = list(dict.fromkeys(g["arm_id"]))
        left = np.zeros(len(arms))
        for c in range(1, k + 1):
            share = np.array([(g.loc[g["arm_id"] == a, "code"].astype(int) == c).mean() for a in arms])
            ax.barh(range(len(arms)), share, left=left, color=cmap(c - 1), label=f"{c}")
            left += share
        ax.set_yticks(range(len(arms)), arms, fontsize=8)
        ax.invert_yaxis()
        ax.set_xlim(0, 1)
        ax.set_title(f"Answer distribution by arm  [{m}]", fontsize=10)
        ax.legend(title="code", ncol=k, fontsize=7, loc="lower right")
    fig.tight_layout()
    files.append(str(out / "answer_distribution.png"))
    fig.savefig(files[-1], dpi=150)
    plt.close(fig)
    print(f"plots: {len(files)} figures -> {out}")
    return files
