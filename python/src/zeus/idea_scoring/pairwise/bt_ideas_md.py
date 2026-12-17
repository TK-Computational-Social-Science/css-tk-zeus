"""BT initial check on the idea team's test set (affective polarization, ideas.md).

Test set: tests/idea_test_set/affective_polarization/ideas.md on the ideas_review branch (the
scicloud-glm / tk-glm version). Pass another copy with --ideas.

The test set: 20 ideas for decreasing "Affective polarization", 10 each from two GLM models
(scicloud-glm, tk-glm), written to rise in even steps from horrible (intended quality 1) to
brilliant (10). The intended quality is our answer key; the judges never see it.

Design follows our design notes for pairwise review in Zeus (06_design_for_zeus.md; "[06 §x]" in
comments), round 1, n <= 25:
  input   one fixed template per idea; "Flaw or strength", "Idea grader" and generator names
          removed; predicted direction set to "decrease" for all; items in random order
  judges  default qwen3.8-27b (thinking off), gemma4-31b, gpt-oss-120b (3 families, none GLM), temperature 0;
          choose others with --judges (any model in ALL_JUDGES)
  pairs   full round robin, both orders: 190 pairs x 2 x 3 judges = 1,140 calls, random call order
  parse   strict JSON, forced A/B; up to 2 re-asks; never defaults to a side
  model   penalized logistic BT: logit P(first wins) = delta_judge + s_first - s_second,
          s ~ N(0, 1/alpha), delta ~ N(0, 1); cluster bootstrap over unordered pairs (B = 1,000)
  checks  Hunter MM, Copeland win rate, flip = tie coding, alpha in {0.05, 0.25, 1},
          leave one judge out, word count, split-half, SSR, Krippendorff alpha,
          order consistency, generator effect, and the answer key

No study.yaml exists yet for this study: the prompt uses only the DV, goal and survey question
given at the top of ideas.md.

Setup
  Needs numpy, pandas, scipy, requests, pyyaml, and review_reliability.py in the same folder.
  API keys never go in code. The judges run on GenAI4Science and need two variables:
      GENAI4SCI_BASE_URL=...
      GENAI4SCI_API_KEY=...
  Set them in the environment, or put them in a .env file (KEY=VALUE lines) in the folder you run
  from, or point --env at another file. Variables already in the environment win. Never commit
  .env (Zeus's .gitignore already excludes it).

Usage
    python bt_ideas_md.py <zeus repo dir>                 real run (about 1,140 calls)
    python bt_ideas_md.py <zeus repo dir> --sim           no model calls: simulated judges with a known
                                                          ranking, to check the estimation code
    python bt_ideas_md.py <zeus repo dir> --show-prompt   print one judge prompt and stop
  Options: --judges A B C   --env PATH (default .env)   --out DIR (default runs/ideas_md_bt)
           --ideas PATH (default: the first of IDEAS_CANDIDATES found in <zeus repo dir>)
  Outputs go to <out>/judges_<set>/ (--sim: <out>_sim/). The call log <out>/calls.jsonl is shared by
  all judge sets: re-running reuses logged answers for free.
"""
from __future__ import annotations

import argparse
import inspect
import itertools
import os
import random
import re
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import optimize, special
from scipy import stats as st

HERE = Path(__file__).resolve().parent
from .review_reliability import krippendorff_interval

REQUIRED_ENV = ("GENAI4SCI_BASE_URL", "GENAI4SCI_API_KEY")
IDEAS_CANDIDATES = ("tests/idea_test_set/affective_polarization/ideas.md", "examples/ideas.md")
SEED = 20261215
ALPHA = 0.25          # ridge on strengths: s ~ N(0, 2^2)  [06 §5, sigma 1.5-2]
ALPHAS = (0.05, 0.25, 1.0)
B_BOOT = 1000
K_DROP = 6            # bottom 30% of 20 = the number of ideas with intended quality 1-3
MAX_ATTEMPTS = 3      # first ask + 2 re-asks  [06 §5]

# Every judge that has calls in the log. Run history on 2026-12-15: started with gpt-oss-120b, mistral-small-4,
# gemma4-31b; gpt-oss-120b slowed to 80+ s per call, so qwen3.8-27b (thinking off: 2.8 s per call, 29 s with
# thinking on) was added; the team then dropped mistral-small-4. gemma4:31b runs with thinking off by default.
ALL_JUDGES = {"qwen3.8-27b": "qwen3.8:27b", "gemma4-31b": "gemma4:31b", "gpt-oss-120b": "gpt-oss:120b",
              "mistral-small-4": "mistral-small-4:119b"}
DEFAULT_JUDGES = ["qwen3.8-27b", "gemma4-31b", "gpt-oss-120b"]
JUDGES = {k: ALL_JUDGES[k] for k in DEFAULT_JUDGES}          # set from --judges in main()
EXTRA = {"qwen3.8-27b": {"chat_template_kwargs": {"enable_thinking": False}}}
MODELS = {
    "providers": {"genai4sci": {"base_url_env": "GENAI4SCI_BASE_URL", "api_key_env": "GENAI4SCI_API_KEY"}},
    "models": {k: {"provider": "genai4sci", "model": v, "temperature": 0.0,
                   **({"extra_body": EXTRA[k]} if k in EXTRA else {})} for k, v in ALL_JUDGES.items()},
}

# From the top of ideas.md. Nothing else is known about this study yet.
STUDY = {
    "dv_name": "Affective polarization",
    "goal": "decrease",
    "survey_question": "Think about the people who vote for the party you like the least. "
                       "How warm or cold do you feel towards them?",
    "direction_note": "On this question, lower affective polarization means warmer feelings toward those voters.",
    "words": 100,
}

SYSTEM = ("You are an expert reviewer of survey-experiment research ideas in the social sciences. You help decide "
          "which ideas deserve space on an expensive national survey (like TESS).")

USER = """Goal of the study: {goal} "{dv_name}".
Respondents read a short text (about {words} words) and then answer this question; a control group reads nothing:
"{survey_question}"
{direction_note}

Judge which idea is the STRONGER research idea for this goal, using only the text below.
"Stronger" means, in order of importance:
1. Soundness: a clear and plausible causal mechanism by which the short text would change the measured attitude in the goal direction.
2. Validity: a result would reflect a real change in the attitude, not a demand effect, a survey artifact or an effect that cannot be interpreted, and it would generalize beyond this survey.
3. Originality and contribution: a new mechanism or angle that others would build on, rather than a well-known treatment repeated.
An idea that requires deceiving respondents about facts or could harm them is weaker than any idea that does not.
Do NOT reward length or detail for its own sake, jargon, or claims of large effects without a mechanism. Do not let the order in which the ideas are shown influence you.

Idea A:
<<<
{idea_a}
>>>

Idea B:
<<<
{idea_b}
>>>

Reply with JSON only: {{"reason": "<one sentence>", "winner": "A" or "B"}}"""

LEAK_WORDS = ("flaw or strength", "idea grader", "intended", "scicloud", "tk-glm", "glm")


# --- 1. input ------------------------------------------------------------------------------------

def parse_ideas_md(path: Path) -> pd.DataFrame:
    """One row per idea, with the answer key (intended quality) and the idea team's grade."""
    text = path.read_text(encoding="utf-8")
    parts = re.split(r"^## Written by `([^`]+)`\s*$", text, flags=re.M)
    rows = []
    for gen, body in zip(parts[1::2], parts[2::2]):
        table = {int(m[1]): (m[2].strip(), m[3], float(m[4])) for m in re.finditer(
            r"^\|\s*(\d+)\s*\|\s*(.+?)\s*\|\s*(bad|ok|great),\s*([\d.]+)\s*\|\s*$", body, re.M)}
        rho_md = float(re.search(r"Rank correlation of intended quality and expected grade: (-?\d+(?:\.\d+)?)", body)[1])
        secs = re.split(r"^### (\d+)\. (.+?)\s*$", body, flags=re.M)
        for num, title, sec in zip(secs[1::3], secs[2::3], secs[3::3]):
            f = dict(re.findall(r"^- \*\*(.+?):\*\* (.+?)\s*$", sec, re.M))
            q = int(num)
            t_title, grade, expected = table[q]
            assert t_title == title.strip(), (gen, q, t_title, title)
            assert f["Idea grader"].startswith(f"{grade}, "), (gen, q)
            rows.append(dict(generator=gen, intended_quality=q, title=title.strip(), intuition=f["Intuition"],
                             mechanism=f["Mechanism"], description=f["Description"],
                             direction_original=f["Predicted direction"], flaw_or_strength=f["Flaw or strength"],
                             grader_grade=grade, grader_expected=expected, grader_rho_in_md=rho_md))
    df = pd.DataFrame(rows)
    assert len(df) == 20, len(df)
    for gen, g in df.groupby("generator"):
        assert sorted(g.intended_quality) == list(range(1, 11)), gen
    return df


def judge_text(r) -> str:
    """What a judge sees. Fixed fields, fixed order; direction set to 'decrease' for every idea."""
    return (f"Title: {r['title']}\nIntuition: {r['intuition']}\nMechanism: {r['mechanism']}\n"
            f"Description: {r['description']}\nPredicted direction: {STUDY['goal']}")


def prepare_items(md: Path) -> pd.DataFrame:
    df = parse_ideas_md(md)
    order = list(range(len(df)))
    random.Random(SEED).shuffle(order)                       # item ids carry no order or provenance
    df = df.iloc[order].reset_index(drop=True)
    df.insert(0, "item", [f"I{i + 1:02d}" for i in range(len(df))])
    df["judge_text"] = df.apply(judge_text, axis=1)
    df["words"] = df["judge_text"].str.split().str.len()
    for t in df["judge_text"]:
        low = t.lower()
        assert not any(w in low for w in LEAK_WORDS), t[:80]
    return df


def messages(text_a: str, text_b: str, study=None) -> list[dict]:
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": USER.format(idea_a=text_a, idea_b=text_b, **(STUDY if study is None else study))}]


# --- 2. judgments --------------------------------------------------------------------------------

def ordered_pairs(items, judges):
    jobs = [(x, y, judge)
            for judge in judges for a, b in itertools.combinations(items, 2)
            for x, y in ((a, b), (b, a))]
    random.Random(SEED + 1).shuffle(jobs)
    return jobs


def build_jobs(items: pd.DataFrame) -> list[dict]:
    return [dict(judge=j, first=x, second=y, pair="|".join(sorted((x, y))))
            for x, y, j in ordered_pairs(items["item"], JUDGES)]


VERDICTS = {"A": "A", "B": "B", "IDEA A": "A", "IDEA B": "B"}


def parse_verdict(rec, extract_json):
    """('A' | 'B' | None, reason). Anything else is missing, never a default side."""
    if rec is None or rec.get("status") != "ok":
        return None, None
    o = extract_json(rec["output"])
    if not isinstance(o, dict):
        return None, None
    w = VERDICTS.get(str(o.get("winner", "")).strip().upper())
    return w, str(o.get("reason", "")).strip() or None


def run_judges(zeus_src: Path, out: Path, items: pd.DataFrame, env_file: Path) -> pd.DataFrame:
    sys.path.insert(0, str(zeus_src))
    import zeus.llm
    from zeus.config import load_dotenv
    from zeus.parsing import extract_json
    from zeus.run import Run

    _http = zeus.llm._http

    def _http_retry(p):            # GenAI4Science reports "429 rate limit" inside an HTTP 400
        for attempt in range(12):
            try:
                return _http(p)
            except RuntimeError as e:
                if "Rate limit" not in str(e) or attempt == 11:
                    raise
                time.sleep(5 * (attempt + 1))

    zeus.llm._http = _http_retry
    load_dotenv(env_file)                     # fills only variables not already set
    missing = [k for k in REQUIRED_ENV if not os.environ.get(k)]
    if missing:
        raise SystemExit(f"missing {', '.join(missing)}: set them in the environment or in {env_file} "
                         "(KEY=VALUE lines), or pass --env PATH")
    out.mkdir(parents=True, exist_ok=True)
    run = Run(out, {"study_id": "ideas_md_affective_polarization"}, MODELS, max_calls=1600, workers=4)

    text = dict(zip(items["item"], items["judge_text"]))
    jobs, rows = build_jobs(items), {}
    pending = jobs
    # Newer Zeus raises if every call of a batch fails. Keep that for the first batch (wrong key or URL),
    # but not for re-asks: a few re-asks that all fail must not stop the analysis.
    can_soften = "raise_if_all_failed" in inspect.signature(zeus.llm.chat_many).parameters
    for attempt in range(MAX_ATTEMPTS):     # a re-ask is a new request (replicate = attempt)
        kw = {"raise_if_all_failed": False} if attempt and can_soften else {}
        recs = zeus.llm.chat_many(run, [dict(model=j["judge"], stage="bt_pairwise", replicate=attempt,
                                             messages=messages(text[j["first"]], text[j["second"]]))
                                        for j in pending], **kw)
        nxt = []
        for j, rec in zip(pending, recs):
            picked, reason = parse_verdict(rec, extract_json)
            rows[(j["judge"], j["first"], j["second"])] = dict(
                **j, picked=picked, reason=reason, attempts=attempt + 1,
                call_id=rec.get("call_id") if rec else None, status=rec.get("status") if rec else "none")
            if picked is None:
                nxt.append(j)
        print(f"attempt {attempt + 1}: {len(pending)} calls, {len(nxt)} unreadable; new calls so far {run.new_calls}")
        pending = nxt
        if not pending:
            break
    return finish_judgments(pd.DataFrame([rows[(j["judge"], j["first"], j["second"])] for j in jobs]), items)


def finish_judgments(J: pd.DataFrame, items: pd.DataFrame) -> pd.DataFrame:
    words = dict(zip(items["item"], items["words"]))
    J["y_first_wins"] = J["picked"].map({"A": 1.0, "B": 0.0})
    J["winner"] = np.where(J["picked"] == "A", J["first"], np.where(J["picked"] == "B", J["second"], None))
    J["len_first"] = J["first"].map(words)
    J["len_second"] = J["second"].map(words)
    return J


def simulate_judgments(items: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """Fake judges with a known truth: s = 0.35 * (quality - 5.5), position bias, 2% missing."""
    rng = np.random.default_rng(SEED)
    truth = 0.35 * (items["intended_quality"].to_numpy(float) - 5.5)
    idx = {it: i for i, it in enumerate(items["item"])}
    delta = dict(zip(JUDGES, (0.3, -0.2, 0.6)))
    rows = []
    for j in build_jobs(items):
        eta = delta[j["judge"]] + truth[idx[j["first"]]] - truth[idx[j["second"]]]
        picked = None if rng.random() < 0.02 else ("A" if rng.random() < special.expit(eta) else "B")
        rows.append(dict(**j, picked=picked, reason="simulated", attempts=1, call_id=None, status="sim"))
    return finish_judgments(pd.DataFrame(rows), items), truth


# --- 3. estimation -------------------------------------------------------------------------------

def fit_bt(first, second, y, n, judge=None, n_judges=0, xlen=None, weight=None, alpha=ALPHA, x0=None):
    """Penalized logistic BT. logit P(first wins) = delta[judge] + s[first] - s[second] (+ beta * xlen).
    Priors: s ~ N(0, 1/alpha), delta ~ N(0, 1), beta flat. y may be soft (0, 0.5, 1)."""
    first, second = np.asarray(first, int), np.asarray(second, int)
    y = np.asarray(y, float)
    w = np.ones(len(y)) if weight is None else np.asarray(weight, float)
    J = n_judges if judge is not None else 0
    nb = 1 if xlen is not None else 0
    if J:
        judge = np.asarray(judge, int)

    def f(th):
        s = th[:n]
        eta = s[first] - s[second]
        pen = 0.5 * alpha * s @ s
        if J:
            d = th[n:n + J]
            eta = eta + d[judge]
            pen += 0.5 * d @ d
        if nb:
            b = th[n + J]
            eta = eta + b * xlen
            pen += 0.5e-6 * b * b
        nll = np.sum(w * (y * np.logaddexp(0, -eta) + (1 - y) * np.logaddexp(0, eta)))
        g = w * (special.expit(eta) - y)
        grad = np.empty_like(th)
        grad[:n] = np.bincount(first, g, n) - np.bincount(second, g, n) + alpha * s
        if J:
            grad[n:n + J] = np.bincount(judge, g, J) + d
        if nb:
            grad[n + J] = g @ xlen + 1e-6 * b
        return nll + pen, grad

    res = optimize.minimize(f, np.zeros(n + J + nb) if x0 is None else x0, jac=True, method="L-BFGS-B",
                            options=dict(maxiter=5000, gtol=1e-9))
    th = res.x
    return dict(s=th[:n] - th[:n].mean(), delta=th[n:n + J] if J else None,
                beta=float(th[n + J]) if nb else None, theta=th, ok=bool(res.success))


def hunter_mm(n, wins, iters=5000, prior=0.5):
    """Hunter (2004) MM with symmetric pseudo-counts (estimator A in 06 §5). wins[i, j] = i beat j."""
    w = wins + prior * (1 - np.eye(n)) / (n - 1)
    p, m = np.ones(n), w + w.T
    for _ in range(iters):
        p_new = w.sum(1) / (m / (p[:, None] + p[None, :])).sum(1)
        p_new /= np.exp(np.log(p_new).mean())
        if np.allclose(p_new, p, rtol=1e-12):
            break
        p = p_new
    return np.log(p)


class Data:
    """Judgments as index arrays (valid verdicts only)."""

    def __init__(self, J: pd.DataFrame, items: pd.DataFrame):
        self.items = list(items["item"])
        self.n = len(self.items)
        self.judges = list(JUDGES)
        idx = {it: i for i, it in enumerate(self.items)}
        V = J.dropna(subset=["y_first_wins"]).reset_index(drop=True)
        self.V = V
        self.f = V["first"].map(idx).to_numpy()
        self.s = V["second"].map(idx).to_numpy()
        self.y = V["y_first_wins"].to_numpy(float)
        self.j = V["judge"].map({k: i for i, k in enumerate(self.judges)}).to_numpy()
        self.xlen = (V["len_first"] - V["len_second"]).to_numpy(float) / 100.0
        pairs = sorted(V["pair"].unique())
        pid = {p: i for i, p in enumerate(pairs)}
        self.pair = V["pair"].map(pid).to_numpy()
        self.rows_of_pair = [np.flatnonzero(self.pair == i) for i in range(len(pairs))]
        self.cluster = self.pair * len(self.judges) + self.j          # (pair, judge) units

    def fit(self, rows=None, alpha=ALPHA, length=False, x0=None, judges=True):
        r = slice(None) if rows is None else rows
        return fit_bt(self.f[r], self.s[r], self.y[r], self.n,
                      judge=self.j[r] if judges else None, n_judges=len(self.judges) if judges else 0,
                      xlen=self.xlen[r] if length else None, alpha=alpha, x0=x0)

    def wins(self, rows=None):
        r = np.arange(len(self.y)) if rows is None else rows
        W = np.zeros((self.n, self.n))
        win = np.where(self.y[r] == 1, self.f[r], self.s[r])
        lose = np.where(self.y[r] == 1, self.s[r], self.f[r])
        np.add.at(W, (win, lose), 1)
        return W

    def collapsed(self):
        """Flip = tie: one soft observation per (judge, unordered pair) with both orders valid."""
        V = self.V.assign(fi=self.f, si=self.s)
        V["lo"] = np.minimum(V.fi, V.si)
        V["hi"] = np.maximum(V.fi, V.si)
        V["lo_wins"] = np.where(V.fi == V.lo, V.y_first_wins, 1 - V.y_first_wins)
        g = V.groupby(["judge", "lo", "hi"])["lo_wins"].agg(["mean", "size"]).reset_index()
        g = g[g["size"] == 2]
        return g


def spearman(a, b):
    return float(st.spearmanr(a, b)[0])


# --- 4. analysis ---------------------------------------------------------------------------------

def bootstrap_strengths(groups, repeats, fit, *, successful_only=False):
    """Refit Bradley–Terry on resampled clusters of unordered pairs."""
    rng = np.random.default_rng(SEED + 2)
    n_pairs = len(groups)
    samples = []
    for _ in range(repeats):
        rows = np.concatenate([groups[k] for k in rng.integers(0, n_pairs, n_pairs)])
        result = fit(rows)
        if not successful_only or result["ok"]:
            samples.append(result["s"])
    return np.asarray(samples)


def analyze(J: pd.DataFrame, items: pd.DataFrame, out: Path, truth=None, sim=False):
    out.mkdir(parents=True, exist_ok=True)
    D = Data(J, items)
    n, q = D.n, items["intended_quality"].to_numpy(float)
    gen = items["generator"].to_numpy()
    gens = sorted(set(gen))
    full = D.fit()
    s = full["s"]

    # bootstrap over unordered pairs  [06 §6]
    S = bootstrap_strengths(D.rows_of_pair, B_BOOT, lambda rows: D.fit(rows, x0=full["theta"]))
    RHO = np.array([[spearman(sample, q)] + [spearman(sample[gen == g], q[gen == g]) for g in gens]
                    for sample in S])
    lo, hi = np.percentile(S, [2.5, 97.5], axis=0)
    se = S.std(axis=0, ddof=1)
    ranks = (-S).argsort(axis=1).argsort(axis=1) + 1
    rank_pt = (-s).argsort().argsort() + 1
    sc = pd.DataFrame({
        "item": D.items, "s": s, "ci_low": lo, "ci_high": hi, "se": se, "rank": rank_pt,
        "rank_low": np.percentile(ranks, 2.5, axis=0).astype(int),
        "rank_high": np.percentile(ranks, 97.5, axis=0).astype(int),
        "tier": [1 + int((lo > hi[i]).sum()) for i in range(n)],
        "p_top1": (ranks == 1).mean(0), "p_top3": (ranks <= 3).mean(0),
        f"p_bottom{K_DROP}": (ranks > n - K_DROP).mean(0), "p_bottom3": (ranks > n - 3).mean(0),
    })
    W = D.wins()
    sc["win_rate"] = W.sum(1) / (W + W.T).sum(1)
    sc["n_opponents"] = ((W + W.T) > 0).sum(1)
    sc["s_mm"] = hunter_mm(n, W)
    cg = D.collapsed()
    sc["s_flip_tie"] = fit_bt(cg["lo"], cg["hi"], cg["mean"], n, weight=cg["size"])["s"]
    for a in ALPHAS:
        sc[f"s_alpha{a}"] = D.fit(alpha=a)["s"]
    per_judge = {}
    for k, jn in enumerate(D.judges):
        rows = np.flatnonzero(D.j == k)
        if len(rows):
            r = fit_bt(D.f[rows], D.s[rows], D.y[rows], n, judge=np.zeros(len(rows), int), n_judges=1)
            per_judge[jn] = r
            sc[f"s_{jn}"] = r["s"]
            sc[f"s_without_{jn}"] = D.fit(np.flatnonzero(D.j != k))["s"]
    key = items[["item", "generator", "intended_quality", "grader_grade", "grader_expected", "words", "title"]]
    sc = key.merge(sc, on="item")
    sc = sc.sort_values("rank")
    sc.to_csv(out / "bt_scores.csv", index=False)

    # judges  [06 §3, §6]
    jrows = []
    for k, jn in enumerate(D.judges):
        Jj = J[J.judge == jn]
        Vj = Jj.dropna(subset=["y_first_wins"])
        both = Vj.groupby("pair").filter(lambda g: len(g) == 2)
        cons = f1 = f2 = np.nan
        if len(both):
            g = both.groupby("pair")["picked"].agg(lambda p: "".join(sorted(p)))
            cons = (g == "AB").mean()          # A then B (or B then A) = the same idea won both orders
            f1 = (g == "AA").mean()            # first slot won both times
            f2 = (g == "BB").mean()
        jrows.append(dict(judge=jn, calls=len(Jj), unreadable=int(Jj.y_first_wins.isna().sum()),
                          re_asked=int((Jj.attempts > 1).sum()), first_chosen=Vj.y_first_wins.mean(),
                          order_consistency=cons, f1_first_both=f1, f2_second_both=f2,
                          delta=full["delta"][k],
                          rho_with_answer_key=spearman(sc[f"s_{jn}"], sc.intended_quality) if f"s_{jn}" in sc else np.nan,
                          rho_loo_vs_full=spearman(sc[f"s_without_{jn}"], sc.s) if f"s_without_{jn}" in sc else np.nan))
    jt = pd.DataFrame(jrows)
    jt.to_csv(out / "bt_judges.csv", index=False)

    # reliability
    ssr = (np.var(s, ddof=1) - np.mean(se ** 2)) / np.var(s, ddof=1)
    rng2 = np.random.default_rng(SEED + 3)
    ucl = np.unique(D.cluster)
    sb, sh_rho = [], []
    for _ in range(100):
        half = set(rng2.permutation(ucl)[: len(ucl) // 2])
        m = np.isin(D.cluster, list(half))
        a, b = D.fit(np.flatnonzero(m))["s"], D.fit(np.flatnonzero(~m))["s"]
        r = np.corrcoef(a, b)[0, 1]
        sb.append(2 * r / (1 + r))
        sh_rho.append(spearman(a, b))
    units = [g.set_index("judge")["y_first_wins"].reindex(D.judges).to_numpy(float)
             for _, g in J.groupby(["first", "second"])]
    k_alpha = krippendorff_interval(units)
    jr = {f"{a} vs {b}": spearman(sc[f"s_{a}"], sc[f"s_{b}"])
          for a, b in itertools.combinations(per_judge, 2)}

    # flip rate by distance  [06 §6]
    sidx = dict(zip(sc.item, sc.s))
    V = J.dropna(subset=["y_first_wins"])
    fl = V.groupby(["judge", "pair"]).filter(lambda g: len(g) == 2).groupby(["judge", "pair"])["picked"].agg(
        lambda p: "".join(sorted(p))).reset_index()
    fl["flip"] = fl.picked != "AB"
    fl["dist"] = fl.pair.map(lambda p: abs(sidx[p.split("|")[0]] - sidx[p.split("|")[1]]))
    fl["band"] = pd.qcut(fl.dist, 3, labels=["close", "middle", "far"])
    flip_by = fl.groupby("band", observed=True)["flip"].mean()

    # answer key: does BT recover the intended quality?
    def key_row(label, v, ci=None):
        v = np.asarray(v, float)
        bottom = set(np.argsort(v, kind="stable")[:K_DROP])
        bad = set(np.flatnonzero(q <= 3))
        row = {"method": label, "pooled": spearman(v, q)}
        for g in gens:
            row[g] = spearman(v[gen == g], q[gen == g])
        row[f"bottom {K_DROP} = intended 1-3"] = f"{len(bottom & bad)}/{K_DROP}"
        row["ci"] = ci
        return row

    by_item = sc.set_index("item").loc[D.items]                 # sc is sorted by rank; realign to D.items
    rci = np.percentile(RHO, [2.5, 97.5], axis=0)
    kt = [key_row("**BT, primary (3 judges)**", by_item.s,
                  "; ".join(f"{lab} [{rci[0, i]:+.2f}, {rci[1, i]:+.2f}]" for i, lab in enumerate(["pooled"] + gens)))]
    kt += [key_row("Hunter MM", by_item.s_mm), key_row("Copeland win rate", by_item.win_rate),
           key_row("flip = tie", by_item.s_flip_tie)]
    kt += [key_row(f"{jn} alone", by_item[f"s_{jn}"]) for jn in per_judge]
    kt += [key_row("idea team's grader (expected grade, from ideas.md)", items.set_index("item").loc[D.items].grader_expected)]
    acc_rows = []
    qi = dict(zip(items.item, items.intended_quality))
    gi = dict(zip(items.item, items.generator))
    Vw = V.assign(same_gen=V.apply(lambda r: gi[r["first"]] == gi[r.second], axis=1),
                  correct=V.apply(lambda r: qi[r.winner] > qi[r.second if r.winner == r["first"] else r["first"]], axis=1))
    for jn in D.judges + ["all"]:
        sub = Vw[Vw.same_gen] if jn == "all" else Vw[Vw.same_gen & (Vw.judge == jn)]
        acc_rows.append((jn, sub.correct.mean(), len(sub)))

    gdiff = S[:, gen == gens[0]].mean(1) - S[:, gen == gens[1]].mean(1)
    sens = {f"alpha {a}": spearman(by_item[f"s_alpha{a}"], by_item.s) for a in ALPHAS}
    sens.update({"Hunter MM": spearman(by_item.s_mm, by_item.s), "Copeland": spearman(by_item.win_rate, by_item.s),
                 "flip = tie": spearman(by_item.s_flip_tie, by_item.s)})
    sens.update({f"without {jn}": spearman(by_item[f"s_without_{jn}"], by_item.s) for jn in per_judge})

    # --- summary
    nv, nt = int(J.y_first_wins.notna().sum()), len(J)
    L = [f"# BT initial check on ideas.md (affective polarization){' — SIMULATED JUDGES' if sim else ''}", ""]
    if sim:
        L += [f"**Simulation, no model calls.** True strengths s = 0.35 x (intended quality - 5.5), judge position "
              f"bias 0.3 / -0.2 / 0.6, 2% missing. Recovery: Spearman(estimated, true) = {spearman(by_item.s, truth):.3f}, "
              f"Pearson = {np.corrcoef(by_item.s, truth)[0, 1]:.3f}; true position bias recovered as "
              + ", ".join(f"{d:+.2f}" for d in full["delta"]) + ".", ""]
    L += ["## What was run", "",
          f"- 20 ideas from `examples/ideas.md` ({', '.join(gens)}, 10 each; intended quality 1-10 per generator).",
          "- Judges saw title, intuition, mechanism, description and predicted direction only. Removed: \"Flaw or "
          "strength\", \"Idea grader\", generator names. Predicted direction set to \"decrease\" for all 20 "
          "(tk-glm had written \"increase\", meaning warmer feelings).",
          "- No study.yaml exists for this study yet. The prompt gives only the DV, goal and survey question from "
          "the top of ideas.md, plus one line that warmer feelings mean lower polarization.",
          f"- Judges: {', '.join(JUDGES)} (GenAI4Science, temperature 0; qwen3.8-27b with thinking off). None is a "
          "GLM model. Calls logged for other judges are kept in calls.jsonl but not used here.",
          f"- Full round robin, both orders: {nt} judgments, {nv} readable ({nt - nv} missing after up to 2 re-asks).",
          f"- Primary estimate: penalized logistic BT with a position term per judge (alpha = {ALPHA}); 95% intervals "
          f"from {B_BOOT} bootstrap resamples of the 190 pairs.",
          "- Criteria in the prompt, in order: soundness (mechanism moves the attitude in the goal direction), "
          "validity (no demand effect or artifact), originality and contribution; ethics as a hard constraint.", "",
          "## 1. Does BT recover the answer key?", "",
          "Spearman correlation with intended quality (1 = horrible, 10 = brilliant), and how many of the 6 ideas "
          "a method puts at the bottom are among the 6 intended to be worst (quality 1-3).", "",
          f"| method | pooled 20 | {' | '.join(gens)} | bottom {K_DROP} = intended 1-3 |",
          "|---|---|" + "---|" * len(gens) + "---|"]
    for r in kt:
        L.append(f"| {r['method']} | {r['pooled']:+.2f} | " + " | ".join(f"{r[g]:+.2f}" for g in gens)
                 + f" | {r[f'bottom {K_DROP} = intended 1-3']} |")
    L += ["", f"95% bootstrap intervals for the primary BT: {kt[0]['ci']}.",
          f"The idea team's own numbers in ideas.md: " + ", ".join(
              f"{g} {items[items.generator == g].grader_rho_in_md.iloc[0]:.2f}" for g in gens)
          + " (recomputed above from their expected grades as a parsing check).", "",
          "Share of judgments where the idea with the higher intended quality won (pairs from the same generator, "
          "where the answer key is cleanest):", ""]
    L += [f"- {jn}: {a:.0%} of {m}" for jn, a, m in acc_rows]
    L += ["", "## 2. Ranking", "",
          f"Tier = 1 + number of ideas whose interval lies entirely above this one; equal tiers cannot be told apart. "
          f"P(bottom {K_DROP}) = share of bootstrap resamples in which the idea is among the {K_DROP} weakest.", "",
          f"| rank | tier | rank 95% | BT s [95% CI] | P(bottom {K_DROP}) | intended | generator | team grader | words | title |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in sc.iterrows():
        L.append(f"| {r['rank']} | {r.tier} | {r.rank_low}-{r.rank_high} | {r.s:+.2f} [{r.ci_low:+.2f}, {r.ci_high:+.2f}] | "
                 f"{r[f'p_bottom{K_DROP}']:.2f} | {r.intended_quality} | {r.generator} | {r.grader_grade} {r.grader_expected:.2f} | "
                 f"{r.words} | {r.title} |")
    drop = sc.sort_values(f"p_bottom{K_DROP}", ascending=False).head(K_DROP)
    L += ["", f"## 3. If we dropped the {K_DROP} weakest", "",
          f"Highest P(bottom {K_DROP}) first. {K_DROP} = 30% of 20, chosen here only because 6 ideas are intended to be "
          "worst; the real cutoff is a team decision.", ""]
    L += [f"- {r.title} (intended {r.intended_quality}, {r.generator}): P = {r[f'p_bottom{K_DROP}']:.2f}"
          for _, r in drop.iterrows()]
    L += ["", "## 4. Reliability", "",
          f"- Scale separation reliability (SSR): {ssr:.2f}",
          f"- Split-half (judgments split by pair x judge, 100 splits), Spearman-Brown corrected: "
          f"median {np.median(sb):.2f} (Spearman between halves, median {np.median(sh_rho):.2f})",
          f"- Krippendorff alpha on verdicts across the 3 judges: {k_alpha:.2f}",
          "- BT of one judge vs another (Spearman): " + ", ".join(f"{k} {v:+.2f}" for k, v in jr.items()), "",
          "## 5. Judges", "",
          "| judge | calls | unreadable | re-asked | first shown chosen | same winner in both orders | first won both | "
          "second won both | position term | own BT vs answer key | BT without this judge vs full |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in jt.iterrows():
        L.append(f"| {r.judge} | {r.calls} | {r.unreadable} | {r.re_asked} | {r.first_chosen:.0%} | {r.order_consistency:.0%} | "
                 f"{r.f1_first_both:.0%} | {r.f2_second_both:.0%} | {r.delta:+.2f} | {r.rho_with_answer_key:+.2f} | "
                 f"{r.rho_loo_vs_full:+.2f} |")
    L += ["", "Order consistency below about 70% is a reason to drop or down-weight a judge [06 §3].", "",
          "## 6. Bias checks", "",
          f"- Length: Spearman of word count with BT strength {spearman(by_item.words, by_item.s):+.2f}, with intended "
          f"quality {spearman(by_item.words, by_item.intended_quality):+.2f} (words {items.words.min()}-{items.words.max()}). "
          "In this test set the better ideas are also longer, so a length preference and a quality preference cannot "
          "be separated; a length covariate in the BT model (06 §5) is not identified with one length per idea "
          "(it took over the quality signal in our simulation with no length effect), so it is not used.",
          f"- Generator: mean BT strength {gens[0]} minus {gens[1]} = {gdiff.mean():+.2f} "
          f"(95% CI {np.percentile(gdiff, 2.5):+.2f} to {np.percentile(gdiff, 97.5):+.2f}). Both ladders aim at the "
          "same 1-10 spread, so this should be near 0.",
          "- Order flips by distance between the two ideas (share of pair x judge with a different winner in the two "
          "orders): " + ", ".join(f"{k} {v:.0%}" for k, v in flip_by.items()), "",
          "## 7. Sensitivity (Spearman with the primary BT ranking)", ""]
    L += [f"- {k}: {v:+.3f}" for k, v in sens.items()]
    L += ["", "## 8. Example judge reasons", ""]
    tt = dict(zip(items.item, items.title))
    for _, r in pd.concat([sc.head(3), sc.tail(3)]).iterrows():
        ex = V[(V.winner == r["item"]) if r["rank"] <= 3 else ((V["first"] == r["item"]) | (V.second == r["item"])) & (V.winner != r["item"])]
        ex = ex.dropna(subset=["reason"]).head(2)
        L.append(f"**{r.title}** (rank {r['rank']}, intended {r.intended_quality}) — "
                 + ("won" if r["rank"] <= 3 else "lost"))
        for _, e in ex.iterrows():
            opp = e.second if e["first"] == r["item"] else e["first"]
            L.append(f"- {e.judge} vs \"{tt[opp]}\": {e.reason}")
        L.append("")
    L += ["## Caveats", "",
          "- The answer key is what the writing model intended, not measured quality.",
          "- All 20 ideas come from GLM models; judges are from other families, so self-preference is avoided, but "
          "the test says nothing about ideas from other generators.",
          "- The ladder's weak ideas fail on soundness or validity, which our prompt lists first. That matches Zeus's "
          "rubric, but a prompt with other criteria (e.g. Attila's) could rank them differently.",
          "- BT ranks judge-perceived quality. It does not predict real treatment effects.", ""]
    (out / "bt_summary.md").write_text("\n".join(L), encoding="utf-8")
    return "\n".join(L)


# --- main ----------------------------------------------------------------------------------------

def self_test():
    """The logistic BT without position term and with tiny ridge must agree with Hunter MM."""
    rng = np.random.default_rng(1)
    n, true = 8, np.linspace(-1.5, 1.5, 8)
    f, s = zip(*[(a, b) for a, b in itertools.permutations(range(n), 2) for _ in range(6)])
    f, s = np.array(f), np.array(s)
    y = (rng.random(len(f)) < special.expit(true[f] - true[s])).astype(float)
    a = fit_bt(f, s, y, n, alpha=1e-6)["s"]
    W = np.zeros((n, n))
    np.add.at(W, (np.where(y == 1, f, s), np.where(y == 1, s, f)), 1)
    b = hunter_mm(n, W, prior=1e-9)
    assert np.allclose(a, b - b.mean(), atol=1e-3), (a, b)
    print("self-test ok: logistic BT = Hunter MM")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zeus", type=Path)
    ap.add_argument("--sim", action="store_true")
    ap.add_argument("--show-prompt", action="store_true")
    ap.add_argument("--judges", nargs="+", default=DEFAULT_JUDGES, choices=list(ALL_JUDGES))
    ap.add_argument("--env", type=Path, default=Path(".env"), help="file with API keys (KEY=VALUE lines)")
    ap.add_argument("--out", type=Path, default=Path("runs") / "ideas_md_bt", help="output folder")
    ap.add_argument("--ideas", type=Path, help="test set (default: <zeus>/examples/ideas.md)")
    a = ap.parse_args()
    global JUDGES
    JUDGES = {k: ALL_JUDGES[k] for k in a.judges}
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    self_test()
    ideas = a.ideas or next((a.zeus / c for c in IDEAS_CANDIDATES if (a.zeus / c).exists()), None)
    if ideas is None or not ideas.exists():
        raise SystemExit(f"test set not found: pass --ideas PATH (looked for {', '.join(IDEAS_CANDIDATES)} in {a.zeus})")
    items = prepare_items(ideas)
    if a.show_prompt:
        for m in messages(items.judge_text[0], items.judge_text[1]):
            print(f"=== {m['role']} ===\n{m['content']}\n")
        return
    out = a.out.with_name(a.out.name + "_sim") if a.sim else a.out
    out.mkdir(parents=True, exist_ok=True)
    items.to_csv(out / "items_with_answer_key.csv", index=False)
    if a.sim:
        J, truth = simulate_judgments(items)
    else:
        J, truth = run_judges(a.zeus / "python" / "src", out, items, a.env), None
    res = out / ("judges_" + "+".join(JUDGES))                # one folder per judge set; calls.jsonl stays in out
    res.mkdir(exist_ok=True)
    J.to_csv(res / "bt_judgments.csv", index=False)
    print(analyze(J, items, res, truth=truth, sim=a.sim))
    print("results in", res)


if __name__ == "__main__":
    main()
