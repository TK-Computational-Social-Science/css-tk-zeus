"""Sort predictors into explanations (step 3) and outcomes into kinds of outcome (step 6).
Port of R/codebook.R; the wording comes from a frame (CAUSES or OUTCOMES).

    1. tight_groups()      small groups of near-identical labels (cutoff from the data)
    2. make_codebook()     the model writes families and their explanations with definitions
    3. codebook_problems() rules every explanation must meet; one chance to fix them
    4. sort_predictors()   each label into one explanation, or none; add_missing() adds what was missed
    5. check_sorting()     a sample is sorted again; unclear explanations are redefined or dissolved
    6. drop_single()       an explanation rests on at least 2 studies
build_clusters() runs all of it. Requests go through `ask` (llm.llm_json) and each answer is saved in
`parts` under the md5 of system, prompt and effort, as in R, so a rerun continues.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import clustering, llm
from .llm import obj_schema
from .studies import has_name
from .util import message

CODEBOOK_VERSION = 4
NO_FIT = "ungrouped"
BOOK_EFFORT = "always_high"
MAX_FAMILIES = 14
CATCH_ALL_RX = (r"\b(other|various|miscellaneous|general|mixed) (\w+ )?(factors?|causes?|conditions?|influences?|explanations?|variables?)\b|"
                r"^(\w+ ){0,2}(factors|drivers|determinants|predictors|causes|conditions|influences|perceptions)$")


def _causes_rules(concept):
    return ("Rules for every explanation:\n"
            f"- It names a possible CAUSE of {concept} that can be higher or lower (or present or absent), so that "
            "'more of it' has one clear meaning. Name it as that variable, in plain lowercase words, at most 6 words.\n"
            f"- It does not restate {concept} or a component of it, and is not a study method, a type of evidence, a measure, "
            "or 'attempts/interventions to change' the concept: name what an intervention changes instead.\n"
            "- It is specific enough that a reader knows what was varied. No catch-alls ('other factors', 'social factors', "
            "'perceptions', 'conditions').\n"
            "- A characteristic of people, places or periods that studies tested (such as sex, ethnic minority status, religion, "
            "occupation, region) is an explanation too: one explanation per characteristic, named so that 'more' is clear.\n"
            "- Its definition says what belongs and what does not, so that someone else would sort the same way. "
            "No two explanations overlap.\n")


def _outcomes_rules(concept):
    return ("Rules for every outcome:\n"
            f"- It names something that {concept} may AFFECT and that can be higher or lower (or present or absent), so that "
            "'more of it' has one clear meaning. Name it as that variable, in plain lowercase words, at most 6 words.\n"
            f"- It does not restate {concept} or a component of it, and is not a study method, a type of evidence or a measure.\n"
            "- It is specific enough that a reader knows what was affected. No catch-alls ('attitudes', 'behavior', 'outcomes', "
            "'effects', 'perceptions').\n"
            "- Opposite ends of one variable are one outcome (distrust belongs under trust), named by the end studied most.\n"
            "- Its definition says what belongs and what does not, so that someone else would sort the same way. "
            "No two outcomes overlap.\n")


CAUSES = dict(
    item="predictor", items="predictors", cat="explanation", cats="explanations",
    intro=lambda c, d: f"Studies have tried to explain {c}.\nDefinition: {d}\n\nBelow is every kind of predictor they tested, ",
    sorts=lambda c: f"predictors of {c}", missing="one for each cause or characteristic that ", vague="mix several causes",
    common="cause", catch_all=CATCH_ALL_RX, restates="restates the concept instead of naming a cause",
    attempt="names a method or an attempt to change the concept, not what varies", rules=_causes_rules)
OUTCOMES = dict(
    item="measured outcome", items="measured outcomes", cat="outcome", cats="outcomes",
    intro=lambda c, d: f"Studies have tested what {c} (or its opposite) affects.\nDefinition: {d}\n\nBelow is every outcome they measured, ",
    sorts=lambda c: f"outcomes that {c} may affect", missing="one for each thing affected that ", vague="mix several things",
    common="meaning",
    catch_all=(r"\b(other|various|miscellaneous|general|mixed) (\w+ )?(outcomes?|effects?|attitudes?|behaviou?rs?|reactions?|responses?|consequences?|variables?)\b|"
               r"^((social|political|public|individual|voter|citizen|group|individual-level) )?(attitudes|behaviou?rs?|outcomes?|effects?|reactions|responses|consequences|perceptions|evaluations)$"),
    restates="restates the predictor instead of naming what it affects", attempt="names a method or an attempt, not what was affected",
    rules=_outcomes_rules)


def tight_groups(texts, max_groups=150) -> dict:
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform
    n = len(texts)
    if n < 3:
        return dict(group=list(range(1, n + 1)), method="none", show=4)
    m = clustering.embed_texts(texts)
    method = "text similarity (TF-IDF)" if m is None else "embeddings: " + llm.ep().embed["model"]
    if m is None:
        m = clustering.tfidf_vectors(texts)
    nrm = np.sqrt((m ** 2).sum(axis=1))
    nrm[nrm == 0] = 1
    mn = m / nrm[:, None]
    d = 1 - mn @ mn.T
    d[d < 0] = 0
    np.fill_diagonal(d, 0)
    nn = d.copy()
    np.fill_diagonal(nn, np.inf)
    h = float(np.median(nn.min(axis=1)))
    g = fcluster(linkage(squareform(d, checks=False), method="average"), h, criterion="distance")
    capped = len(set(g)) > max_groups
    if capped:
        g = fcluster(linkage(mn, method="ward"), max_groups, criterion="maxclust")
    order = {}
    return dict(group=[order.setdefault(x, len(order) + 1) for x in g], method=method, show=8 if capped else 4)


def expl_item() -> dict:
    return obj_schema(dict(
        definition=dict(type="string", description="One sentence: what varies, and what belongs here"),
        excludes=dict(type="string", description="What looks similar but belongs elsewhere; empty if nothing"),
        name=dict(type="string", description="The variable, plain lowercase words, at most 6")))


def codebook_schema(frame=CAUSES) -> dict:
    return obj_schema(dict(families=dict(type="array", items=obj_schema({
        "family": dict(type="string", description="Broad family, plain lowercase words, at most 5"),
        frame["cats"]: dict(type="array", items=expl_item())}))))


def one_chr(x) -> str:
    if isinstance(x, list):
        x = x[0] if x else None
    return "" if x is None else str(x).strip().replace("_", " ")


CB_COLS = ["family", "name", "definition", "excludes"]


def read_codebook(res) -> pd.DataFrame:
    rows = []
    for f in (res or {}).get("families") or []:
        for e in f.get("explanations") or f.get("outcomes") or []:
            rows.append(dict(family=one_chr(f.get("family")).lower(), name=one_chr(e.get("name")).lower(),
                             definition=one_chr(e.get("definition")), excludes=one_chr(e.get("excludes"))))
    cb = pd.DataFrame(rows, columns=CB_COLS)
    cb = cb[cb["name"].fillna("").astype(str).str.len() > 0].reset_index(drop=True)
    cb["family"] = [f if f else n for f, n in zip(cb["family"], cb["name"])]
    return cb


METHOD_RX = (r"^(attempts?|efforts?|interventions?|treatments?|strateg(y|ies)|programs?|measures?) (to|for|that|aimed|against)\b|"
             r"\b(experiment(al)?|survey|correlational|causal|longitudinal|meta-analy\w*) (evidence|design|stud(y|ies)|effects?)\b")


def codebook_problems(cb: pd.DataFrame, concept_names, frame=CAUSES) -> list[str]:
    why = [""] * len(cb)
    names = list(cb["name"])

    def add(flags, txt):
        for i, f in enumerate(flags):
            if f and not why[i]:
                why[i] = txt
    add(has_name(names, concept_names) if names else [], frame["restates"])
    add([bool(re.search(METHOD_RX, n)) for n in names], frame["attempt"])
    add([bool(re.search(frame["catch_all"], n)) for n in names], "is a catch-all")
    add([len(n.split()) > 8 for n in names], "has a name that is too long")
    add(list(pd.Series(names, dtype="object").duplicated()), f"has the same name as another {frame['cat']}")
    add([len(d) < 15 for d in cb["definition"]], "has no usable definition")
    return why


def codebook_text(cb: pd.DataFrame, with_family=True) -> str:
    return "\n".join(f"{r.code} = {r.name}{' [' + r.family + ']' if with_family else ''}: {r.definition}"
                     f"{' Not: ' + r.excludes if r.excludes else ''}" for r in cb.itertuples())


def cap(x: str) -> str:
    return x[:1].upper() + x[1:]


def add_codes(cb: pd.DataFrame) -> pd.DataFrame:
    cb = cb.reset_index(drop=True).copy()
    cb["code"] = [f"C{i + 1}" for i in range(len(cb))]
    return cb


SORT_SYS = "You are a careful coder applying a codebook for a systematic review. Use only the definitions given."
BOOK_SYS = "You are an expert in the social and behavioral sciences writing the codebook of a literature review."


def ask_once(ask, parts, prompt, schema, system, effort="medium"):
    f = None
    if parts is not None:
        lines = [system, prompt] + ([effort] if effort.startswith("always_") else [])
        f = Path(parts) / (hashlib.md5(("\n".join(lines) + "\n").encode("utf-8")).hexdigest() + ".json")
        if f.exists():
            return json.loads(f.read_text(encoding="utf-8"))
    res = ask(prompt=prompt, schema=schema, system=system, effort=effort)
    if f is not None:
        f.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    return res


def make_codebook(items: pd.DataFrame, group, concept, definition, concept_names, ask, parts, show=4, frame=CAUSES):
    target = max(6, min(45, round(len(items) / 8)))
    group = list(group)
    sizes = pd.Series(group).value_counts(sort=True)
    lines = []
    for g in sizes.index:
        x = [t for t, gg in zip(items["text"], group) if gg == g]
        lines.append(f"- {' | '.join(x[:show])}{f' (+{len(x) - show} more)' if len(x) > show else ''}")
    Items, a = cap(frame["items"]), "an " + frame["cat"]
    base = (frame["intro"](concept, definition) + "one group of near-identical " + frame["items"] + " per line (label: what was studied). "
            "Write the codebook for sorting them: families of " + frame["cat"] + ", and within each family the specific " + frame["cats"] + ".\n\n"
            + frame["rules"](concept) + f"- Sizes: about 6-14 families; {a} should normally cover {frame['items']} from several studies, so about "
            f"{target} {frame['cats']} in total.\n- {Items} that fit nothing will be left out later. Do not invent {a} for leftovers.\n\n"
            f"{Items}:\n" + "\n".join(lines))
    cb = read_codebook(ask_once(ask, parts, base, codebook_schema(frame), BOOK_SYS, BOOK_EFFORT))
    if len(cb) < 2:
        raise RuntimeError("the model returned no usable codebook")
    why = codebook_problems(cb, concept_names, frame)
    too_big = lambda x: len(x) > 1.3 * target or x["family"].nunique() > MAX_FAMILIES      # noqa: E731
    n_why = sum(1 for w in why if w)
    if n_why or too_big(cb):
        message(f"  {n_why} of {len(cb)} {frame['cats']} break the rules"
                f"{f' and there are too many ({cb.family.nunique()} families)' if too_big(cb) else ''}; asking for a corrected codebook")
        fixes = [f"- '{n}' {w}" for n, w in zip(cb["name"], why) if w]
        if too_big(cb):
            fixes.append(f"- There are {len(cb)} {frame['cats']} in {cb.family.nunique()} families. Merge those that are close in meaning or "
                         f"cover few {frame['items']}, down to about {target} {frame['cats']} in at most {MAX_FAMILIES} families.")
        try:
            again = read_codebook(ask_once(ask, parts, base + "\n\nYour first version was:\n" + codebook_text(add_codes(cb)) +
                                           "\n\nFix these and return the whole codebook again:\n" + "\n".join(fixes),
                                           codebook_schema(frame), BOOK_SYS, BOOK_EFFORT))
        except Exception:                   # noqa: BLE001
            again = cb
        n_bad = sum(1 for w in codebook_problems(again, concept_names, frame) if w)
        if len(again) >= 2 and (n_bad <= n_why or (too_big(cb) and not too_big(again) and n_bad < len(again) / 4)):
            cb = again
    bad = [bool(w) for w in codebook_problems(cb, concept_names, frame)]
    return add_codes(cb[[not b for b in bad]])


def sort_predictors(items: pd.DataFrame, cb: pd.DataFrame, ask, parts, map_f=None, batch=60, with_family=True, shuffle=False,
                    frame=CAUSES) -> pd.DataFrame:
    map_f = map_f or (lambda xs, f: [f(x) for x in xs])
    schema = obj_schema(dict(sorted=dict(type="array", items=obj_schema(dict(
        no=dict(type="integer"), code=dict(type="string", description="A code from the codebook, or 'none'"),
        reversed=dict(type="boolean", description=f"true if MORE of the {frame['item']} means LESS of the named {frame['cat']} "
                                                  "(e.g. 'lack of X' under 'X')"))))))
    n = len(items)
    texts = list(items["text"])
    out = pd.DataFrame(dict(no=range(1, n + 1), code=[None] * n, reversed=[False] * n))
    book = cb.iloc[::-1] if shuffle else cb
    codes = set(cb["code"])
    for p in (1, 2):
        todo = [no for no, c in zip(out["no"], out["code"]) if c is None]
        if not todo:
            break
        if p == 2:
            batch = max(5, batch // 2)
        chunks = [todo[k:k + batch] for k in range(0, len(todo), batch)]

        def one(nos):
            r = ask_once(ask, parts, "Codebook (code = name: definition):\n" + codebook_text(book, with_family) +
                         f"\n\nSort each {frame['item']} below into the one {frame['cat']} whose DEFINITION it meets. Judge what was studied, not "
                         "shared words. If it meets no definition, answer 'none': a wrong fit is worse than none. Answer for every number.\n\n"
                         f"{cap(frame['items'])}:\n" + "\n".join(f"{no}. {texts[no - 1]}" for no in nos), schema, SORT_SYS, "medium")
            r = (r or {}).get("sorted")
            if not isinstance(r, list):
                return None
            got, seen = [], set()
            for x in r:
                if not isinstance(x, dict) or "no" not in x or "code" not in x:
                    return None
                try:
                    no = int(x["no"])
                except (TypeError, ValueError):
                    continue
                code = str(x["code"]).strip().upper()
                if no in nos and (code in codes or code == "NONE") and no not in seen:
                    seen.add(no)
                    got.append((no, code, x.get("reversed") is True))
            return got
        for res in map_f(chunks, one):
            for no, code, rev in res or []:
                out.at[no - 1, "code"] = "" if code == "NONE" else code
                out.at[no - 1, "reversed"] = rev
    out["missing"] = out["code"].isna()
    out["code"] = out["code"].fillna("")
    return out


def add_missing(items, s, cb, concept, concept_names, ask, parts, map_f, frame=CAUSES, rounds=5):
    added = 0
    for _ in range(rounds):
        before = int((s["code"] == "").sum())
        am = add_missing_once(items, s, cb, concept, concept_names, ask, parts, map_f, frame=frame)
        s, cb, added = am["s"], am["cb"], added + am["added"]
        now = int((s["code"] == "").sum())
        if not am["added"] or now <= len(items) / 4 or before - now < 0.02 * len(items):
            break
    return dict(s=s, cb=cb, added=added)


def add_missing_once(items, s, cb, concept, concept_names, ask, parts, map_f, max_left=0.1, frame=CAUSES):
    left = [i for i in range(len(s)) if s.at[i, "code"] == "" and not s.at[i, "missing"]]
    same = dict(s=s, cb=cb, added=0)
    if len(left) < max(5, max_left * len(items)):
        return same
    try:
        add = read_codebook(ask_once(ask, parts, f"This codebook sorts {frame['sorts'](concept)}:\n{codebook_text(cb)}\n\nThe {frame['items']} "
                                     f"below fit none of its {frame['cats']}. Add the {frame['cats']} it misses: {frame['missing']}at least 3 of these "
                                     f"{frame['items']} share. Return ONLY the additions, at most 12; they must not overlap with the codebook or each "
                                     "other. Put them in the codebook's own families, by the same name, wherever one fits. Leave out "
                                     f"{frame['items']} that are vague, {frame['vague']}, or share nothing with others.\n\n{frame['rules'](concept)}"
                                     f"\n{cap(frame['items'])}:\n" + "\n".join("- " + items["text"].iloc[i] for i in left),
                                     codebook_schema(frame), BOOK_SYS, BOOK_EFFORT))
    except Exception:                       # noqa: BLE001
        return same
    if not len(add):
        return same
    probs = codebook_problems(add, concept_names, frame)
    add = add[[not p and n not in set(cb["name"]) for p, n in zip(probs, add["name"])]].reset_index(drop=True)
    if not len(add):
        return same
    last = max([0] + [int(c[1:]) for c in cb["code"] if re.match(r"^A[0-9]+$", c)])
    add["code"] = [f"A{last + i + 1}" for i in range(len(add))]
    both = pd.concat([cb, add], ignore_index=True)
    s2 = sort_predictors(items.iloc[left].reset_index(drop=True), both, ask, parts, map_f, frame=frame)
    counts = s2["code"].value_counts()
    few = [c for c in add["code"] if counts.get(c, 0) < 2]
    s2.loc[s2["code"].isin(few), "code"] = ""
    s = s.copy()
    for j, i in enumerate(left):
        if not s2.at[j, "missing"]:
            s.at[i, "code"], s.at[i, "reversed"] = s2.at[j, "code"], s2.at[j, "reversed"]
    message(f"  {len(left)} {frame['items']} fit none; {len(add) - len(few)} {frame['cats']} added, {int((s['code'] == '').sum())} still fit none")
    return dict(s=s, cb=both[~both["code"].isin(few)].reset_index(drop=True), added=len(add) - len(few))


def check_sorting(items, sorted_, cb, ask, parts, map_f, codes=None, per=5, frame=CAUSES) -> pd.DataFrame:
    codes = list(cb["code"]) if codes is None else list(codes)
    pick = []
    for cd in codes:
        w = [i for i, c in enumerate(sorted_["code"]) if c == cd]
        if w:
            k = min(per, len(w))
            pos = np.unique(np.round(np.linspace(1, len(w), k) if k > 1 else np.array([1.0])).astype(int))
            pick += [w[p - 1] for p in pos]
    if not pick:
        return pd.DataFrame(dict(code=pd.Series(dtype="object"), n=pd.Series(dtype="int64"), agree=pd.Series(dtype="float")))
    pick = sorted(pick, key=lambda i: items["text"].iloc[i])
    s2 = sort_predictors(items.iloc[pick].reset_index(drop=True), cb, ask, parts, map_f, with_family=False, shuffle=True, frame=frame)
    d = pd.DataFrame(dict(code=[sorted_["code"].iloc[i] for i in pick],
                          same=[a == sorted_["code"].iloc[i] for a, i in zip(s2["code"], pick)], missing=list(s2["missing"])))
    d = d[~d["missing"]]
    return d.groupby("code", sort=True).agg(n=("same", "size"), agree=("same", "mean")).reset_index()


def drop_single(items, s, cb, ask, parts, map_f, frame=CAUSES):
    studies = list(items["studies"]) if "studies" in items else [[x] for x in items["label"]]
    n = {cd: len({x for st, c in zip(studies, s["code"]) if c == cd for x in (st if isinstance(st, list) else [st])}) for cd in cb["code"]}
    single = [cd for cd in cb["code"] if n[cd] < 2]
    if not single or len(single) == len(cb):
        return dict(s=s, cb=cb, dropped=0)
    redo = [i for i, c in enumerate(s["code"]) if c in single]
    cb = cb[~cb["code"].isin(single)].reset_index(drop=True)
    s2 = sort_predictors(items.iloc[redo].reset_index(drop=True), cb, ask, parts, map_f, frame=frame)
    s = s.copy()
    for j, i in enumerate(redo):
        s.at[i, "code"], s.at[i, "reversed"] = s2.at[j, "code"], s2.at[j, "reversed"]
    message(f"  {len(single)} {frame['cats']} rested on one study; {int((s2['code'] != '').sum())} of their {len(redo)} {frame['items']} sorted elsewhere")
    return dict(s=s, cb=cb, dropped=len(single))


def _wmean(chk):
    return float(np.average(chk["agree"], weights=chk["n"])) if len(chk) else float("nan")


def build_clusters(items: pd.DataFrame, concept, definition, concept_names, ask, parts=None, map_f=None, min_agree=0.6, frame=CAUSES) -> dict:
    items = items.reset_index(drop=True)
    grp = tight_groups(list(items["text"]))
    message(f"  {len(items)} {frame['items']} in {len(set(grp['group']))} tight groups by {grp['method']}; writing the codebook")
    cb = make_codebook(items, grp["group"], concept, definition, concept_names, ask, parts, grp["show"], frame)
    message(f"  codebook: {len(cb)} {frame['cats']} in {cb.family.nunique()} families; sorting the {frame['items']}")
    s = sort_predictors(items, cb, ask, parts, map_f, frame=frame)
    am = add_missing(items, s, cb, concept, concept_names, ask, parts, map_f, frame=frame)
    s, cb = am["s"], am["cb"]
    chk = check_sorting(items, s, cb, ask, parts, map_f, frame=frame)
    first_agree = _wmean(chk)
    weak = [c for c, n, a in zip(chk["code"], chk["n"], chk["agree"]) if n >= 2 and a < min_agree]
    n_weak, n_dissolved = len(weak), 0
    if n_weak:
        message(f"  second sorting agrees for {100 * first_agree:.0f}%; redefining {n_weak} unclear {frame['cats']}")
        mem = [f"{cd}: " + " | ".join([t for t, c in zip(items["text"], s["code"]) if c == cd][:12]) for cd in weak]
        try:
            fix = read_codebook(ask_once(ask, parts, f"This codebook sorts {frame['sorts'](concept)}:\n{codebook_text(cb)}\n\n{frame['rules'](concept)}"
                                         f"\nTwo coders sorted {frame['items']} differently for the {frame['cats']} below. Replace them: sharpen the "
                                         f"definition, split one into clearer ones, or leave it out if its {frame['items']} share no common "
                                         f"{frame['common']}. Return ONLY the replacements, not the rest of the codebook; they must not overlap with it, "
                                         f"belong in its existing families, and each must cover several of these {frame['items']}.\n\nUnclear "
                                         f"{frame['cats']} and their {frame['items']}:\n" + "\n".join(mem),
                                         codebook_schema(frame), BOOK_SYS, BOOK_EFFORT))
        except Exception:                   # noqa: BLE001
            fix = None
        if fix is not None:
            keep_names = set(cb.loc[~cb["code"].isin(weak), "name"])
            probs = codebook_problems(fix, concept_names, frame)
            fix = fix[[not p and n not in keep_names for p, n in zip(probs, fix["name"])]].reset_index(drop=True)
            redo = [i for i, c in enumerate(s["code"]) if c in weak]
            fix["code"] = [f"R{i + 1}" for i in range(len(fix))]
            cb = pd.concat([cb[~cb["code"].isin(weak)], fix], ignore_index=True)
            s2 = sort_predictors(items.iloc[redo].reset_index(drop=True), cb, ask, parts, map_f, frame=frame)
            s = s.copy()
            for j, i in enumerate(redo):
                s.at[i, "code"], s.at[i, "reversed"], s.at[i, "missing"] = s2.at[j, "code"], s2.at[j, "reversed"], s2.at[j, "missing"]
            chk2 = check_sorting(items, s, cb, ask, parts, map_f, codes=list(fix["code"]), frame=frame)
            chk = pd.concat([chk[~chk["code"].isin(weak)], chk2], ignore_index=True)
            still = [c for c, n, a in zip(chk2["code"], chk2["n"], chk2["agree"]) if n >= 2 and a < min_agree]
        else:
            still = weak
        n_dissolved = len(still) + (0 if fix is None else max(0, n_weak - len(fix)))
        s.loc[s["code"].isin(still), "code"] = ""
        cb = cb[~cb["code"].isin(still)].reset_index(drop=True)
        chk = chk[~chk["code"].isin(still)]
    ds = drop_single(items, s, cb, ask, parts, map_f, frame)
    s = ds["s"]
    cb = ds["cb"][ds["cb"]["code"].isin(set(s["code"]))].reset_index(drop=True)
    chk = chk[chk["code"].isin(set(cb["code"]))]
    pos = {c: i for i, c in enumerate(cb["code"])}
    agree = dict(zip(chk["code"], chk["agree"]))
    fa = round(first_agree, 2) if not math.isnan(first_agree) else None
    wa = _wmean(chk)
    return dict(
        method=f"meaning ({grp['method']}) and a codebook",
        quality=dict(predictors=len(items), tight_groups=len(set(grp["group"])), explanations=len(cb), families=int(cb["family"].nunique()),
                     ungrouped=int(sum(c not in pos for c in s["code"])), unanswered=int(s["missing"].sum()), first_agreement=fa,
                     agreement=None if math.isnan(wa) else round(wa, 2), added=am["added"], redefined=n_weak, dissolved=n_dissolved,
                     one_study=ds["dropped"]),
        clusters=[dict(family=r.family, name=r.name, description=r.definition, excludes=r.excludes,
                       agreement=None if r.code not in agree else round(float(agree[r.code]), 2)) for r in cb.itertuples()],
        assignments=[dict(label=lab, cluster=cb["name"].iloc[pos[c]] if c in pos else NO_FIT,
                          polarity="reversed" if rev and c in pos else "same")
                     for lab, c, rev in zip(items["label"], s["code"], s["reversed"])])
