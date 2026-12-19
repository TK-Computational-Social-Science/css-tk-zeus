"""Shared code of the two exploring steps (1 OUTCOME TOPIC, 4 PREDICTOR TOPIC) and the two narrowing steps
(2 OUTCOME CONCEPT, 5 PREDICTOR CONCEPT). Port of R/topic.R.
"""
from __future__ import annotations

import re
import time
from pathlib import Path

import pandas as pd

from . import llm, s2, util
from .cache import same_json
from .coding import enum, fast_budget_min, expl_limit, read_json, str_f, study_item, write_json
from .llm import obj_schema, str_array
from .studies import dedupe_studies, pick_by_shares, study_type
from .util import message, na, s

TOPIC_VERSION = 1
FOCUS_VERSION = 2
TOPIC_MAX = dict(fast=100, middle=300, slow=600)
TOPIC_SHARES = dict(review=1 / 4, theory=1 / 4, qualitative=1 / 4, other=1 / 4)
TOPIC_BATCH = 8
TOPIC_MAP_LINES = 300
TOPIC_WORDS = ("(theor* | concept* | framework* | qualitative | interview* | ethnograph* | discourse* | narrative* | "
               "critique | critical | meaning* | histor* | review)")
APPROACHES = ["theoretical", "qualitative", "quantitative", "mixed methods", "review", "other"]
LEVELS = ["individual", "interpersonal or group", "organization or institution", "society or system", "several levels", "unclear"]
ABOUT = ["the subject", "a neighbouring subject", "something else"]

_QUAL = re.compile(r"interview|ethnograph|qualitative|case stud|focus group|discourse analy|narrative analy|grounded theory|fieldwork|oral histor|thematic analy", re.I)
_THEO = re.compile(r"\btheor(y|ies|etical|i[sz]e|i[sz]ing)\b|conceptual|framework|\bessay\b|critique|philosoph|typolog|normative|ontolog|rethinking|toward a", re.I)
_QUANT = re.compile(r"experiment|randomi[sz]|survey data|regression|panel data|respondents", re.I)


def topic_type(title, abstract):
    abstract = ["" if na(a) else a for a in abstract]
    st = study_type(title, abstract)
    out = []
    for t, a, k in zip(title, abstract, st):
        txt = f"{'NA' if na(t) else t} {a}"
        if k == "review":
            out.append("review")
        elif _QUAL.search(txt):
            out.append("qualitative")
        elif _THEO.search(txt) and not _QUANT.search(txt):
            out.append("theory")
        else:
            out.append("other")
    return out


SAMPLE_COLS = ["paperId", "title", "year", "venue", "citations", "authors", "doi", "abstract", "pdf"]


def topic_sample(papers: pd.DataFrame, tier: str) -> pd.DataFrame:
    if "abstract" not in papers:
        return pd.DataFrame(columns=SAMPLE_COLS + ["type"], dtype=object)
    d = papers[papers["abstract"].map(lambda a: not na(a) and len(str(a)) > 200)]
    if not len(d):
        return pd.DataFrame(columns=SAMPLE_COLS + ["type"], dtype=object)
    d = dedupe_studies(d)
    d = d[[c for c in SAMPLE_COLS if c in d]]
    d = d.assign(type=topic_type(d["title"], d["abstract"]))
    d = pick_by_shares(d, d["type"], TOPIC_MAX[tier], TOPIC_SHARES)
    lim = expl_limit()
    if lim > 0:
        d = d.assign(_pos=d.groupby("type").cumcount() + 1, _c=-pd.to_numeric(d["citations"], errors="coerce").fillna(-1))
        d = d.sort_values(["_pos", "_c"], kind="stable").head(lim).drop(columns=["_pos", "_c"])
    return d.reset_index(drop=True)


def topic_schema() -> dict:
    return obj_schema(dict(papers=dict(type="array", items=obj_schema(dict(
        paperId=dict(type="string"), about=enum(*ABOUT), approach=enum(*APPROACHES), level=enum(*LEVELS),
        understanding=str_f("How the paper defines or understands the subject, in at most 25 words; empty if it does not say"),
        tradition=str_f("The theory or research tradition it works in, 1-5 words; empty if none is named"),
        claim=str_f("Its main claim or insight about the subject, at most 25 words; only what the text supports"))))))


def _one(x, allowed=None) -> str:
    x = " ".join(str(v) for v in (x if isinstance(x, list) else [x]) if v is not None)
    x = re.sub(r"\s+", " ", x.strip())
    if allowed is not None and x not in allowed:
        x = allowed[-1]
    return x


READ_COLS = ["paperId", "about", "approach", "level", "understanding", "tradition", "claim"]


def read_topic(sample: pd.DataFrame, subject: dict, out, tier: str) -> pd.DataFrame:
    out = Path(out)
    path, parts = out / "topic_coded.json", out / "topic_parts"
    basis = dict(version=TOPIC_VERSION, name=subject["name"], definition=subject["definition"])
    coded = {}
    if path.exists():
        old = read_json(path)
        if same_json(old.get("based_on"), basis):
            coded = old.get("coded") or {}
    parts.mkdir(exist_ok=True)

    def merge_parts():
        for f in sorted(parts.glob("*.json")):
            try:
                x = read_json(f)
            except ValueError:
                x = None
            if x is not None and same_json(x.get("based_on"), basis):
                for p in x.get("papers") or []:
                    coded[p["paperId"]] = p
            f.unlink()
        write_json(dict(note="The language model's reading of each sampled paper: approach, level, and how it understands the subject. "
                             "Reused per paper until 'based_on' changes.", based_on=basis, coded=coded), path)
    merge_parts()
    schema = topic_schema()
    instructions = (
        "A literature review is mapping how research understands a subject, across all approaches: theoretical, qualitative and quantitative.\n\n"
        f"The subject: {subject['name']}\nWorking definition: {subject['definition']}\n\n"
        "For each paper below say: about (is it about the subject, a neighbouring subject, or something else); approach (theoretical = argues or "
        "builds theory without own data; qualitative = interviews, observation, cases, texts read interpretively; quantitative = counts, surveys, "
        "experiments, statistics; review = summarizes other work); level (where the paper locates the subject: in individual persons, in relations "
        "between persons or within groups, in organizations or institutions, in whole societies or systems); and in a few words how it understands "
        "the subject, the tradition it works in and its main claim. Be brief and write only what the text supports.")
    deadline = time.time() + fast_budget_min() * 60 if tier == "fast" else float("inf")
    for p in (1, 2):
        todo = sample[~sample["paperId"].isin(coded)]
        if not len(todo) or time.time() > deadline:
            break
        message(f"  {'Reading' if p == 1 else 'Retrying skipped papers'}: {int(sample['paperId'].isin(coded).sum())} already read, {len(todo)} to read")

        def one(ch):
            if time.time() > deadline:
                return None
            res = llm.llm_json(system="You are a careful scholar mapping a research field. Describe only what the text supports; do not guess.",
                               prompt=instructions + "\n\nReturn one entry per paper, with its paperId exactly as given.\n\n"
                               + "\n\n---\n\n".join(study_item(ch)), schema=schema, effort="low")
            pp = [x for x in res.get("papers") or [] if isinstance(x, dict) and x.get("paperId") in set(ch["paperId"])]
            write_json(dict(based_on=basis, papers=pp), parts / (re.sub(r"[^A-Za-z0-9]", "", str(ch["paperId"].iloc[0])) + ".json"))
            return True
        llm.llm_map([todo.iloc[k:k + TOPIC_BATCH] for k in range(0, len(todo), TOPIC_BATCH)], one)
        merge_parts()
    ids = [i for i in sample["paperId"] if i in coded]
    return pd.DataFrame(dict(paperId=ids, about=[_one(coded[i].get("about"), ABOUT) for i in ids],
                             approach=[_one(coded[i].get("approach"), APPROACHES) for i in ids],
                             level=[_one(coded[i].get("level"), LEVELS) for i in ids],
                             understanding=[_one(coded[i].get("understanding")) for i in ids],
                             tradition=[_one(coded[i].get("tradition")) for i in ids],
                             claim=[_one(coded[i].get("claim")) for i in ids]), columns=READ_COLS)


NO_MAP = "_No paper on the subject could be read, so there is no map._"


def write_topic_map(read: pd.DataFrame, sample: pd.DataFrame, subject: dict, out) -> dict:
    if not len(read) or not len(sample):
        return dict(markdown=NO_MAP, understandings=[], traditions=[], ok=True, n=0, keys=None)
    d = read.merge(sample[["paperId", "title", "year", "authors", "citations"]], on="paperId")
    d = d[d["about"] != "something else"]
    if not len(d):
        return dict(markdown="_No paper on the subject could be read, so there is no map._", understandings=[], traditions=[], ok=True, n=0, keys=None)
    d = d.assign(_a=-d["approach"].isin(["theoretical", "qualitative", "review"]).astype(int),
                 _c=-pd.to_numeric(d["citations"], errors="coerce").fillna(-1)).sort_values(["_a", "_c"], kind="stable").drop(columns=["_a", "_c"])
    d = d.head(TOPIC_MAP_LINES).reset_index(drop=True)
    d["key"] = [f"T{i + 1}" for i in range(len(d))]
    dash = lambda x: x if x else "-"            # noqa: E731
    lines = [f"[{r.key}] {s(r.title)[:100]} ({'n.d.' if na(r.year) else int(r.year)}) | {r.approach} | {r.level} | understands it as: "
             f"{dash(r.understanding)} | tradition: {dash(r.tradition)} | claim: {dash(r.claim)}" for r in d.itertuples()]
    try:
        res = llm.generate_cached(
            Path(out) / "topic_map.json",
            based_on=dict(version=TOPIC_VERSION, name=subject["name"], definition=subject["definition"], papers=lines),
            system="You are a senior social scientist who knows theoretical, qualitative and quantitative research equally well. Be precise and concise.",
            effort="high",
            prompt=(f"Map how research understands this subject.\n\nThe subject: {subject['name']}\nWorking definition: {subject['definition']}\n\n"
                    "Papers read (key | approach | level | how it understands the subject | tradition | claim):\n" + "\n".join(lines) + "\n\n"
                    "The papers were sampled in fixed shares (reviews, theoretical, qualitative, other), so say nothing about how common an approach is.\n"
                    "Write map_markdown in Markdown, citing papers only by their keys, e.g. [T12], using only what is listed. Sections (### headings):\n"
                    "1. How the subject is understood: the main ways of defining it, and where they disagree.\n"
                    "2. Theoretical traditions: which theories frame it and what each says it is and does.\n"
                    "3. What qualitative work adds: meanings, processes and contexts that numbers miss.\n"
                    "4. Levels: where the subject is located (individual persons, relations and groups, institutions, societies) and what changes with the level.\n"
                    "5. Neighbouring subjects that are easily confused with it.\n"
                    "Then list in understandings the distinct ways of defining the subject (one sentence each, 3-8), and in traditions the theories or "
                    "traditions (short names, 3-10)."),
            schema=obj_schema(dict(map_markdown=dict(type="string"), understandings=str_array("Distinct ways of defining the subject, one sentence each"),
                                   traditions=str_array("Theories or research traditions, short names"))))
    except Exception as e:                  # noqa: BLE001
        message(f"  the map could not be written ({e}); a rerun tries again")
        return dict(markdown="_The map could not be written; run the step again to retry (the readings are kept)._", understandings=[],
                    traditions=[], ok=False, n=len(d), keys=d)
    return dict(markdown=_one(res.get("map_markdown")) if not isinstance(res.get("map_markdown"), str) else res["map_markdown"],
                understandings=[str(x) for x in res.get("understandings") or []], traditions=[str(x) for x in res.get("traditions") or []],
                ok=True, n=len(d), keys=d)


def topic_report(read, sample, map_, tier, first=1) -> dict:
    cols = [c for c in ["paperId", "title", "year", "authors", "venue", "citations", "doi", "pdf"] if c in sample]
    d = read.merge(sample[cols], on="paperId")
    if "pdf" not in d:
        d["pdf"] = None
    keys = dict(zip(map_["keys"]["paperId"], map_["keys"]["key"])) if map_.get("keys") is not None else {}
    on = d[d["about"] != "something else"]
    if len(on):
        t = pd.crosstab(pd.Categorical(on["approach"], APPROACHES), pd.Categorical(on["level"], LEVELS), dropna=False)
        tab = ["| Approach | " + " | ".join(LEVELS) + " |", "|---|" + "|".join(["---"] * len(LEVELS)) + "|"]
        tab += [f"| {a} | " + " | ".join(str(int(t.loc[a, l])) for l in LEVELS) + " |" for a in APPROACHES if t.loc[a].sum() > 0]
    else:
        tab = ["_No paper on the subject was read._"]

    def listing(x):
        if not len(x):
            return "_None in the sample._"
        x = x.sort_values("citations", ascending=False, kind="stable", na_position="last").head(15)
        extra = [f"{'[' + keys[p] + '] ' if p in keys else ''}_{lv}{'; ' + tr if tr else ''}._ {cl}"
                 for p, lv, tr, cl in zip(x["paperId"], x["level"], x["tradition"], x["claim"])]
        return s2.cite_md(x, extra)
    from .coding import flat
    lines = flat(
        f"## {first}. Map of the field",
        f"_Written by a language model from its reading of {len(d)} sampled papers (abstracts; {tier} tier: at most {TOPIC_MAX[tier]}), chosen in "
        "fixed shares: a quarter each of reviews, theoretical, qualitative and other papers, the most cited first. "
        f"{len(on)} were on the subject or a neighbouring one. Check claims against the papers; keys [T..] are listed in topic_papers.csv._", "",
        map_["markdown"], "",
        f"## {first + 1}. Approaches and levels in the sample",
        "_Papers read, by approach and by where they locate the subject. The sample is chosen in fixed shares, so the numbers say what was read, "
        "not what the field looks like._", "", tab, "",
        f"## {first + 2}. Theoretical and conceptual work", "", listing(on[on["approach"] == "theoretical"]), "",
        f"## {first + 3}. Qualitative work", "", listing(on[on["approach"] == "qualitative"]), "")
    return dict(lines=lines, next_section=first + 4)


def save_topic_papers(read, sample, map_, out) -> None:
    if not len(read) or not len(sample):
        s2.save_csv(pd.DataFrame(columns=["key", "title", "year", "approach", "level", "about", "paperId"]), Path(out) / "topic_papers.csv")
        return
    d = read.merge(sample[["paperId", "type", "title", "year", "authors", "venue", "citations", "doi"]], on="paperId")
    keys = dict(zip(map_["keys"]["paperId"], map_["keys"]["key"])) if map_.get("keys") is not None else {}
    d["key"] = d["paperId"].map(keys)
    front = ["key", "title", "year", "approach", "level", "about"]
    s2.save_csv(d[front + [c for c in d.columns if c not in front]], Path(out) / "topic_papers.csv")


def explore_topic(papers, subject, out, tier) -> dict:
    sample = topic_sample(papers, tier)
    message(f"  reading {len(sample)} papers: " + ", ".join(f"{int((sample['type'] == t).sum())} {t}" for t in TOPIC_SHARES))
    read = read_topic(sample, subject, out, tier) if len(sample) else pd.DataFrame(columns=READ_COLS, dtype=object)
    map_ = write_topic_map(read, sample, subject, out)
    save_topic_papers(read, sample, map_, out)
    on = read[read["about"] != "something else"]
    return dict(sample=sample, read=read, map=map_,
                summary=dict(tier=tier, n_read=len(read), n_on_subject=len(on), n_theoretical=int((on["approach"] == "theoretical").sum()),
                             n_qualitative=int((on["approach"] == "qualitative").sum()), n_individual_level=int((on["level"] == "individual").sum()),
                             map_written=bool(map_.get("ok")), files=dict(read="topic_coded.json", map="topic_map.json", papers="topic_papers.csv")))


# ---------------------------------------------------------------- narrowing (steps 2 and 5)
def narrow_subject(subject: dict, map_: dict, out) -> dict:
    kind = subject["kind"]
    props = dict(
        individual_definition=str_f(f"The {kind} as something that is true of, done by or done to an individual person, in 2-3 sentences that keep "
                                    "the meaning of the working definition"),
        includes=str_array("What counts, 3-6 short concrete entries"),
        excludes=str_array("What does not count, 3-6 short entries: the same word at another level (groups, organizations, institutions, "
                           "societies) or in another sense"),
        variants=str_array(f"Neighbouring {'concepts' if kind == 'concept' else 'forms'} that the working definition does NOT cover, 3-8 entries, "
                           f"each as 'name: how it differs'. Never a form, component, facet or measure of the {kind} itself: those belong in includes"),
        departs_from_input=str_f("In one or two sentences, where individual_definition is narrower or different from the working definition; "
                                 "'It does not.' if nowhere"))
    terms = subject.get("terms") or []
    if terms:
        props["core_terms"] = str_array("The search phrases from the list that name exactly this, not a broader or neighbouring form; exactly as listed")
    has_map = bool(map_.get("ok")) and map_.get("n", 0) > 0
    extra = subject.get("extra") or []
    focus = llm.generate_cached(
        Path(out) / "concept_focus.json",
        based_on=dict(version=FOCUS_VERSION, kind=kind, name=subject["name"], definition=subject["definition"], extra=extra,
                      terms=terms or None, with_map=has_map),
        system="You are a careful social science methodologist. Be precise and concrete.", effort="medium",
        prompt=(f"A literature review will code quantitative studies of a {kind}. Before that, the {kind} has to be pinned down at the level of the "
                f"individual person, so that coders know which studies are about it.\n\nThe {kind}: {subject['name']}\nWorking definition (the "
                f"researcher's; it stays in charge): {subject['definition']}\n" + ("\n".join(extra) + "\n" if extra else "") +
                "\nHow the literature understands the subject (from a reading of theoretical, qualitative and quantitative papers):\n" +
                (map_["markdown"] + "\n\nWays of defining it found there:\n" + "\n".join("- " + u for u in map_["understandings"])
                 if has_map else "(no map available)") + "\n\n"
                f"State the {kind} as a property of individual persons: something a person holds, feels, does, experiences or is exposed to, that can "
                "be more or less. Do not widen or replace the working definition: sharpen it. Then say what counts, what does not (the same word used "
                "for groups, institutions or societies; other senses), and which neighbours are variants: the same kind of thing, but outside what "
                f"the working definition describes. A study of a variant is not a study of the {kind}. So do not list as a variant anything the "
                "working definition covers: its own forms, components, facets and ways of measuring it count, and belong in includes."
                + (f"\n\nSearch phrases in use: {'; '.join(terms)}." if terms else "")),
        schema=obj_schema(props))
    txt = lambda x: re.sub(r"\s+", " ", " ".join(str(v) for v in (x if isinstance(x, list) else [x]) if v is not None).strip())     # noqa: E731
    arr = lambda x: [y for y in (re.sub(r"\s+", " ", str(v).strip()) for v in (x or [])) if y]                                       # noqa: E731
    low_terms = [t.lower() for t in terms]
    core = [t for t in dict.fromkeys(x.lower() for x in arr(focus.get("core_terms"))) if t in low_terms]
    return dict(individual_definition=txt(focus.get("individual_definition")), includes=arr(focus.get("includes")),
                excludes=arr(focus.get("excludes")), variants=arr(focus.get("variants")),
                departs_from_input=txt(focus.get("departs_from_input")), core_terms=core)


def focus_lines(focus, kind) -> str:
    if not focus:
        return ""
    return (f"Scope: the {kind} is studied here as a property of individual persons. {focus['individual_definition']}\n"
            + (f"Counts as the {kind}: {'; '.join(focus['includes'])}.\n" if focus["includes"] else "")
            + (f"Does not count: {'; '.join(focus['excludes'])}.\n" if focus["excludes"] else "")
            + (f"Neighbours that are not the {kind} itself (variants): {'; '.join(focus['variants'])}.\n" if focus["variants"] else ""))


def focus_report(focus, kind, section, input_definition):
    if not focus:
        return "_Not run yet._"
    from .coding import flat
    return flat(
        f"## {section}. The {kind} as used in this review",
        "_Stated by a language model from your definition and the map of the field (concept_focus.json, editable). Your definition stays in "
        "charge; this scope is added to the coding instructions of the next step, which looks at studies of individuals._", "",
        "**Your definition:** ", input_definition, "",
        "**At the level of the individual person:** ", focus["individual_definition"], "",
        "**Where this departs from your definition:** ", focus["departs_from_input"], "",
        "**Counts:**", ["- " + x for x in focus["includes"]], "",
        "**Does not count:**", ["- " + x for x in focus["excludes"]], "",
        "**Variants** _(neighbours of the same kind that your definition does not cover)_**:**", ["- " + x for x in focus["variants"]], "",
        ["**Search phrases that name exactly this:** ", "; ".join(focus["core_terms"]), ""] if focus["core_terms"] else None)
