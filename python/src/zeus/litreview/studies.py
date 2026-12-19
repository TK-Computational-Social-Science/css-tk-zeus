"""Choosing and checking studies (no network, no model). Port of R/studies.R."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .util import na, s

DASH = "\\-\u2010-\u2015\u2212\ufe58\ufe63\uff0d"


def name_regex(names) -> str:
    """'affective polarization' also matches 'polarisation'; 'out-party' also 'outparty' and 'out party'."""
    out = []
    for n in names:
        x = re.sub(r"([\]\[{}()+*^$|\\?.])", r"\\\1", n.lower())
        x = re.sub(r"i[sz](ation|e|ed|ing)\b", r"i[sz]\1", x)
        x = re.sub(r"[ -]+", lambda m: f"[\\s{DASH}]*", x)
        out.append(x)
    return "|".join(out)


def has_name(text, names):
    rx = re.compile(f"(?:{name_regex(names)})", re.I)
    if isinstance(text, (list, pd.Series, np.ndarray)):
        return np.array([bool(rx.search(s(t))) for t in text])
    return bool(rx.search(s(text)))


_EDGE = r"(a|an|the|of|for|to|in|on|at|by|with|and|or|toward|towards|about|against)"


def shorter_names(names) -> list[str]:
    out = []
    for n in names:
        w = n.strip().lower().split()
        if len(w) >= 3:
            out += [" ".join(w[:i] + w[i + 1:]) for i in range(len(w))]
    while True:
        cut = [re.sub(rf"^{_EDGE}\s+|\s+{_EDGE}$", "", x).strip() for x in out]
        if cut == out:
            break
        out = cut
    low = {n.lower() for n in names}
    return [x for x in dict.fromkeys(x for x in out if re.search(r"\s", x)) if x not in low]


CORRECTION_RX = r"^\s*(author |publisher )?(correction|corrigendum|erratum)( to)?\s*:?\s*"
PREPRINT_RX = r"osf\.io|/rs\.3\.rs|arxiv|ssrn|10\.31234|10\.31235|10\.31219|10\.33774|preprint"


def dedupe_studies(d: pd.DataFrame, min_overlap=0.6, keep_ids=()) -> pd.DataFrame:
    """One record per study: same title (ignoring 'Correction:' and punctuation) or abstracts sharing at
    least 60% of their longer words. Kept: published, then most cited. Column n_versions."""
    n = len(d)
    d = d.reset_index(drop=True)
    if n < 2:
        return d.assign(n_versions=[1] * n)
    title = [re.sub(r"[^a-z0-9]", "", re.sub(CORRECTION_RX, "", s(t), flags=re.I).lower()) for t in d["title"]]
    words = [set(w for w in re.split(r" +", re.sub(r"[^A-Za-z ]", " ", s(a)).lower()) if len(w) > 4) for a in d["abstract"]]
    vocab = {}
    for ws in words:
        for w in ws:
            vocab.setdefault(w, len(vocab))
    from scipy.sparse import csr_matrix
    rows = [i for i, ws in enumerate(words) for _ in ws]
    cols = [vocab[w] for ws in words for w in ws]
    m = csr_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, max(1, len(vocab))))
    size = np.asarray(m.sum(axis=1)).ravel()
    inter = (m @ m.T).toarray()
    overlap = inter / np.maximum(1, size[:, None] + size[None, :] - inter)
    tarr = np.array(title, dtype=object)
    same = ((overlap >= min_overlap) & (np.minimum(size[:, None], size[None, :]) >= 15)) | \
           ((tarr[:, None] == tarr[None, :]) & (np.array([len(t) for t in title]) > 10)[:, None])
    grp = np.arange(n)
    while True:
        new = np.array([grp[same[i] | (np.arange(n) == i)].min() for i in range(n)])
        if (new == grp).all():
            break
        grp = new
    bad = np.array([2 * bool(re.search(CORRECTION_RX, s(t), re.I)) + bool(re.search(PREPRINT_RX, f"{s(x) if not na(x) else 'NA'} {s(v) if not na(v) else 'NA'}", re.I))
                    + na(x) for t, x, v in zip(d["title"], d["doi"], d["venue"])])
    cites = pd.to_numeric(d["citations"], errors="coerce").fillna(0).to_numpy()
    keep_ids = set(keep_ids)
    notkept = np.array([p not in keep_ids for p in d["paperId"]])
    ordr = np.lexsort((notkept, -cites, bad, grp))
    seen, keep = set(), []
    for i in ordr:
        if grp[i] not in seen:
            seen.add(grp[i])
            keep.append(i)
    counts = pd.Series(grp).value_counts()
    d = d.assign(n_versions=[int(counts[g]) for g in grp])
    return d.iloc[sorted(keep)].reset_index(drop=True)


_REV_T = re.compile(r"\breview\b|meta-?analy|\boverview\b|\bhandbook\b|state of the (art|field)", re.I)
_REV_A = re.compile(r"meta-?analy|(systematic|scoping|literature|narrative|integrative|critical|comprehensive) review|"
                    r"\b(we|this (article|paper|chapter|essay)|the (article|paper|chapter)) (systematically )?reviews?\b|"
                    r"review(s|ing)? (of )?(the )?(literature|evidence|research|studies)|this review", re.I)
_EXP = re.compile(r"experiment|randomi[sz]|discontinuity|difference-in-difference|instrumental variable|intervention|treatment group", re.I)


def study_type(title, abstract):
    """review / experiment / other, from words in the title and abstract (R pastes NA as 'NA')."""
    out = []
    for t, a in zip(title, abstract):
        ts, as_ = ("NA" if na(t) else str(t)), ("NA" if na(a) else str(a))
        if _REV_T.search(ts) or _REV_A.search(as_):
            out.append("review")
        elif _EXP.search(ts + " " + as_):
            out.append("experiment")
        else:
            out.append("other")
    return np.array(out, dtype=object)


def pick_by_shares(d: pd.DataFrame, type_, max_n: int, shares: dict) -> pd.DataFrame:
    if len(d) <= max_n:
        return d
    d = d.reset_index(drop=True)
    type_ = list(type_)
    cites = pd.to_numeric(d["citations"], errors="coerce").fillna(0).to_numpy()
    by = list(np.argsort(-cites, kind="stable"))
    sel = []
    for t, sh in shares.items():
        sel += [i for i in by if type_[i] == t][:_round(max_n * sh)]
    sel = sel[:max_n]
    sel += [i for i in by if i not in set(sel)][:max_n - len(sel)]
    return d.iloc[sorted(sel)].reset_index(drop=True)


def _round(x: float) -> int:
    """R's round(): halves to even."""
    return int(round(x))


EMPTY_LABEL_RX = re.compile(r"^\W*((causal|correlational|unclear|null|mixed|none|n/?a|not (reported|stated|specified)|unknown|"
                            r"(the )?(cause|causes|predictor|predictors|factor|factors|explanation|effect|variable|"
                            r"intervention|interventions|treatment|treatments|outcome))\W*)+$", re.I)
NO_RESULT_RX = re.compile(r"(reports?|states?|gives?) no (result|direction|finding)|no (results?|findings?|direction)s? (is |are |was |were )?"
                          r"(reported|stated|given|specified)|(result|finding|direction)s? (is |are |was |were )?(not|un)[ -]?"
                          r"(reported|stated|given|specified)", re.I)


def label_is_empty(x) -> bool:
    return na(x) or len(str(x).strip()) < 3 or bool(EMPTY_LABEL_RX.search(str(x)))


STEP1_FIELDS = dict(items="explanations", label="predictor", texts=["predictor_as_studied", "finding"], extra=[],
                    roles=["outcome", "mediator"], no_role="not_about_concept", word="explanation", bears="explains the concept")


def one(x):
    """R's one(): the first value as text, None if missing."""
    if isinstance(x, list):
        x = x[0] if x else None
    return None if na(x) else str(x)


def coding_problems(p: dict, allowed: dict, f=STEP1_FIELDS) -> list[str]:
    out = []
    if one(p.get("role")) not in allowed["role"]:
        out.append("role is not one of the allowed values")
    if one(p.get("design")) not in allowed["design"]:
        out.append("design is not one of the allowed values")
    items = p.get(f["items"]) or []
    if one(p.get("role")) in f["roles"] and not items:
        out.append(f"role says the study {f['bears']}, but {f['items']} is empty")
    for e in items:
        lab = one(e.get(f["label"]))
        who = f"the {f['word']} '{(one(e.get(f['texts'][0])) or 'NA')[:80]}'"
        for x in f["texts"]:
            if one(e.get(x)) is None:
                out.append(f"the {f['word']} with {f['label']} '{lab if lab is not None else 'NA'}' has no {x}")
        for x in f["extra"]:
            if one(e.get(x)) not in allowed[x]:
                out.append(f"in {who}, {x} is not one of the allowed values")
        if label_is_empty(lab):
            out.append(f"in {who}, {f['label']} is '{lab if lab is not None else 'NA'}', which does not name what was studied")
        if one(e.get("evidence")) not in allowed["evidence"]:
            out.append(f"in {who} evidence is not one of the allowed values")
        if one(e.get("result")) not in allowed["result"]:
            out.append(f"in {who} result is not one of the allowed values")
        if one(e.get("result")) == "null" and NO_RESULT_RX.search(one(e.get("finding")) or ""):
            out.append(f"in {who} result is 'null' but your finding says no result is reported; that is 'not reported'")
        if (one(e.get("evidence")) or "").startswith("causal") and one(p.get("design")) in (
                "cross-sectional observational", "qualitative", "text/content analysis", "review/meta-analysis"):
            out.append(f"in {who}, evidence is causal but the design is {one(p.get('design'))}")
    return list(dict.fromkeys(out))


def clean_coding(p: dict, allowed: dict, f=STEP1_FIELDS) -> dict:
    """What still cannot be used after the second try is taken out."""
    items = [e for e in (p.get(f["items"]) or [])
             if not label_is_empty(one(e.get(f["label"]))) and one(e.get("evidence")) in allowed["evidence"]
             and one(e.get("result")) in allowed["result"] and all(one(e.get(x)) in allowed[x] for x in f["extra"])]
    for e in items:
        for x in [t for t in f["texts"] if t != "finding"]:
            if one(e.get(x)) is None:
                alts = [one(v) for k, v in e.items() if k.startswith(x) and k != x and one(v) is not None]
                e[x] = alts[0] if alts else (one(e.get(f["label"])) if x == f["texts"][0] else "not stated")
        if one(e.get("finding")) is None:
            e["finding"] = "not reported"
        if e.get("result") == "null" and NO_RESULT_RX.search(one(e.get("finding")) or ""):
            e["result"] = "not reported"
    p[f["items"]] = items
    if one(p.get("role")) not in allowed["role"]:
        p["role"] = f["no_role"]
    if one(p.get("design")) not in allowed["design"]:
        p["design"] = "unclear"
    return p
