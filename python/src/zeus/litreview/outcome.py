"""STEPS 1-3: literature review on the concept (the outcome). Port of R/step1_outcome_topic.R,
R/step2_outcome_concept.R and R/step3_explanations.R.

    1 OUTCOME TOPIC     searches, the lists of key works, and a map of the field (topic.py)
    2 OUTCOME CONCEPT   the concept at the level of the individual person
    3 EXPLANATIONS      what explains the concept, coded by the language model

Input: outcome.json (concept, definition, desired_direction, survey_item with scored options).
Output: <output>/outcome/ with the R workflow's file names (generated.json, topic_*.json, concept_focus.json,
result.json, report.md, all_papers.csv, key_papers.bib, explanations_*.json, explanation_*.csv, ...).
"""
from __future__ import annotations

import datetime as dt
import json
import pickle
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import clustering, codebook as CB, coding as C, llm, openalex as oa, s2, topic as T, util
from .cache import archive_results, read_cached, same_json, search_cache
from .coding import flat, read_json, write_json
from .llm import obj_schema, str_array
from .studies import STEP1_FIELDS, has_name, shorter_names
from .util import message, na, s

MAX_CORE = 1000
MIN_CORE = 50
SEARCH_VERSION = 2
EXPL_VERSION = 5
EXPL_BATCH = 5
LIBRARIAN = "You are an expert research librarian in the social and behavioral sciences."


def clean(x) -> str:
    return re.sub(r"\s+", " ", str(x or "").strip())


def _txt(d: pd.DataFrame) -> list[str]:
    return [f"{'NA' if na(t) else t} {'' if na(a) else a}" for t, a in zip(d["title"], d["abstract"])]


def run(input_file, output_root, tier="fast", focus_step=True, coded_step=True) -> dict:
    t_step = dict(start=time.time())
    OUT = Path(output_root) / "outcome"
    OUT.mkdir(parents=True, exist_ok=True)
    inp = json.loads(Path(input_file).read_text(encoding="utf-8"))
    concept, definition = clean(inp["concept"]), clean(inp["definition"])
    question = clean(inp["survey_item"]["question"])
    options = pd.DataFrame(inp["survey_item"]["response_options"])
    if (OUT / "result.json").exists():
        prev = clean(read_json(OUT / "result.json")["inputs"]["concept"])
        if prev and prev.lower() != concept.lower():
            arch = archive_results(OUT, prev)
            message(f"The concept changed: the results for '{prev}' are now in {arch}")
    desired = str(inp.get("desired_direction") or "").lower()
    if desired not in ("increase", "decrease"):
        raise ValueError(f'{input_file}: "desired_direction" must be "increase" or "decrease"')
    survey_item = f"{question} (" + "; ".join(f"{l} = {sc}" for l, sc in zip(options["label"], options["score"])) + ")"

    # ---- generated: other names the literature uses for the concept
    message("\n[0/6] Generating search names")
    gen_path = OUT / "generated.json"
    gen_basis = {k: v for k, v in inp.items() if k != "desired_direction"}
    gen_kept = gen_path.exists() and same_json(read_json(gen_path).get("based_on"), gen_basis)
    gen = llm.generate_cached(
        gen_path, based_on=gen_basis, system=LIBRARIAN,
        prompt=("A researcher is reviewing the literature on a concept. Give the other names that published research uses for this same concept, "
                "written exactly as they appear in titles and abstracts, so they can be searched as exact phrases.\n\n"
                f"Concept: {concept}\nDefinition: {definition}\nSurvey item used to measure it: {survey_item}"
                "\n\nRules: 3 to 8 names; only names for the same construct (true synonyms and the usual shorter or longer forms), not broader, "
                "narrower or causally related concepts; 2 to 4 words each; lowercase; do not repeat the concept's own name."),
        schema=obj_schema(dict(synonyms=str_array("Other names for the same concept, as exact search phrases"))))
    gen = dict(gen, synonyms=[str(x) for x in gen.get("synonyms") or []])
    gen_unchecked = gen_kept and read_json(gen_path).get("names_unchecked") is True

    def save_names(g, **kw):
        saved = read_json(gen_path)
        saved["generated"]["synonyms"] = g["synonyms"]
        saved.update(kw)
        write_json(saved, gen_path)

    def set_flag(name, value):
        saved = read_json(gen_path)
        if value is None:
            saved.pop(name, None)
        else:
            saved[name] = value
        write_json(saved, gen_path)
    if not gen_kept:
        set_flag("names_unchecked", True)
    gen0 = dict(gen)
    if not gen_kept or gen_unchecked:
        try:
            gen = _check_names(gen, concept, definition, save_names)
            set_flag("names_unchecked", None)
        except Exception as e:              # noqa: BLE001
            message(f"  the names could not be checked ({e}); the next run tries again")
            set_flag("names_unchecked", True)
            gen = gen0

    # ---- direction check
    dir_chk = llm.generate_cached(
        OUT / "direction_check.json",
        based_on=dict(concept=concept, definition=definition, question=question, options=options.to_dict("records")),
        system="You are a careful survey methodologist.", effort="medium",
        prompt=(f"Concept: {concept}\nDefinition: {definition}\n\nSurvey item: {question}\nResponse options and their scores:\n"
                + "\n".join(f"- {l} = {sc}" for l, sc in zip(options["label"], options["score"])) +
                "\n\nDoes a HIGHER score on this item mean MORE of the concept as it is named and defined, or LESS of it? Answer 'more' or 'less'; "
                "'unclear' only if the options are not ordered along the concept at all. Give the reason in one sentence."),
        schema=obj_schema(dict(higher_score_means=dict(type="string", enum=["more", "less", "unclear"]), reason=dict(type="string"))))
    hsm = str(dir_chk.get("higher_score_means"))
    if hsm not in ("more", "less"):
        hsm = "unclear"
    reason = str(dir_chk.get("reason") or "")
    sc = pd.to_numeric(options["score"], errors="coerce")
    plain = len(sc) >= 2 and not sc.isna().any() and not sc.duplicated().any() and len(set(np.round(np.diff(np.sort(sc.to_numpy())), 8))) == 1
    item_reversed = hsm == "less" and plain
    aim = f"The aim is to {desired} {concept}, that is, to get {dict(increase='higher', decrease='lower')[desired]} scores."
    if hsm == "more":
        direction_note = "A higher score on the survey item means more of the concept (checked by a language model)."
    elif hsm == "less":
        direction_note = (("**The survey item ran against the concept** (a higher score meant less of it: " + reason +
                           "). The scores below were turned round, so that a higher score means more of the concept. The desired direction is about the "
                           "concept as named and stays as given. The input file is unchanged; aligned_input.json holds the corrected version.")
                          if item_reversed else
                          "**Check the input:** a higher score on the survey item means LESS of the concept, and the scores are not a plain evenly "
                          "spaced scale, so they were not turned round. Reverse the response options in the input file.")
    else:
        direction_note = ("**Check the input:** the language model could not tell whether a higher score on the survey item means more or less of "
                          f"the concept ({reason or 'no reason given'}).")
    if item_reversed:
        options["score"] = (sc.max() + sc.min() - sc).tolist()
        options["score"] = [int(x) if float(x).is_integer() else x for x in options["score"]]
        inp["survey_item"]["response_options"] = options.to_dict("records")
        write_json(inp, OUT / "aligned_input.json")
        message(f"  the survey item ran against the concept: scores turned round (see aligned_input.json); the desired direction, '{desired}', "
                "is about the concept as named")
    elif hsm != "more":
        message("  " + direction_note.replace("*", ""))

    names_all = list(dict.fromkeys(x.lower() for x in [concept, *gen["synonyms"]]))
    names_search = list(dict.fromkeys(names_all + [re.sub(r"iz(ation|e|ed|ing)\b", r"is\1", n) for n in names_all]))
    phrase_q = s2.phrase_query(names_search)
    cache_dir = OUT / "search_cache"
    cached = search_cache(cache_dir, dict(version=SEARCH_VERSION, names=names_search, definition=definition, question=question, max_core=MAX_CORE))

    message("\n[1/6] Core search: " + phrase_q)
    core = cached("core", lambda: s2.search_bulk(phrase_q, max_results=MAX_CORE).assign(src="core"))
    message("\n[2/6] Measurement search")
    meas_q = phrase_q + " + (measur* | scale | survey | item* | index | thermometer | instrument | validat*)"
    meas = cached("measurement", lambda: s2.search_bulk(meas_q, max_results=500).assign(src="measurement"))
    message("\n[3/6] Relevance search on definition and survey question")
    name_words = [w for n in names_all for w in n.split()]
    rel_def = cached("definition", lambda: s2.search_keywords(s2.keywords(definition, drop=name_words), "definition"))
    rel_item = cached("item", lambda: s2.search_keywords(s2.keywords(question), "item"))
    no_core = not len(core)
    if no_core:
        message("  NO PAPER USES ANY OF THE CONCEPT'S NAMES; continuing with the papers closest to the definition. To search by name, put the "
                f"names the literature uses under 'synonyms' in {gen_path}")
        core = rel_def.assign(src="core")
        if not len(core):
            core = rel_item.assign(src="core")
        if not len(core):
            raise RuntimeError("Neither the concept's names nor its definition found any paper. Check the input file and the search service.")
    pool = s2.merge_found(core, meas, rel_def, rel_item)

    seeds = core.sort_values("citations", ascending=False, kind="stable", na_position="last").head(100)
    message(f"\n[4/6] Reading reference lists of the {len(seeds)} most-cited core papers")
    attr_file = cache_dir / "foundational_lists.json"

    def found():
        f = s2.foundational_works(list(seeds["paperId"]), seed_dois=list(seeds["doi"]))
        write_json(dict(n_lists=f.attrs.get("n_lists", 0), by_source=f.attrs.get("n_lists_by_source", {})), attr_file)
        return f
    foundational = cached("foundational", found, complete=oa.available)
    fl = read_json(attr_file) if attr_file.exists() else dict(n_lists=0, by_source=dict(openalex=0, semantic_scholar=0))
    n_reflists, n_by_src = fl["n_lists"], fl["by_source"]
    seeds = seeds.head(10)
    message("\n[5/6] Recommendations")
    recent = cached("recommended", lambda: s2.recommend(list(seeds["paperId"]), limit=100).assign(found_by="recommended"))
    message("\n[5b/6] OpenAlex search for the concept's names")
    oa_extra = cached("openalex", lambda: _openalex_extra(names_search, pool), complete=oa.available)
    if not len(oa_extra):
        oa_extra = pd.DataFrame(columns=["paperId", "title", "oa_type", "language"])
    message(f"  {len(oa_extra)} works added from OpenAlex")
    fnd = foundational[~foundational["paperId"].isin(pool["paperId"])].drop(columns=["cited_by_n"], errors="ignore").assign(found_by="foundational") \
        if len(foundational) else None
    rec = recent[~recent["paperId"].isin(pool["paperId"])] if len(recent) else None
    pool = pd.concat([x for x in [pool, oa_extra, fnd, rec] if x is not None and len(x)], ignore_index=True).drop_duplicates("paperId")
    pool = s2.typed(pool.reset_index(drop=True))

    # ---- scoring and tags
    txt = _txt(pool)
    emb = clustering.embed_texts([definition, question] + [t[:2000] for t in txt])
    sim_by = "word overlap" if emb is None else "similarity of meaning (text embeddings)"
    if emb is None:
        pool["sim_definition"] = np.round(s2.text_similarity(definition, txt), 3)
        pool["sim_item"] = np.round(s2.text_similarity(question, txt), 3)
        close_item, close_sum = 0.1, 0.1
    else:
        emb = emb / np.sqrt((emb ** 2).sum(axis=1))[:, None]
        pool["sim_definition"] = np.round(emb[2:] @ emb[0], 3)
        pool["sim_item"] = np.round(emb[2:] @ emb[1], 3)
        close_item = float(np.quantile(pool["sim_item"], 0.9))
        close_sum = float(np.quantile(pool["sim_definition"] + pool["sim_item"], 0.8))
    pool["names_concept"] = has_name(txt, names_all)
    pool["measurement"] = [bool(re.search(r"measur|scale|survey item|questionnaire|psychometric|validat|thermometer|indicator", t, re.I)) for t in txt]
    pool["review"] = [bool(re.search(r"\breview\b|meta-analy|overview|state of the", t, re.I)) for t in txt]
    pool["cited_by_n_core"] = pool["paperId"].map(dict(zip(foundational["paperId"], foundational["cited_by_n"]))) if len(foundational) else None
    pool = pool.sort_values("citations", ascending=False, kind="stable", na_position="last")
    front = ["title", "year", "citations", "found_by", "sim_definition", "sim_item", "names_concept", "measurement", "review", "cited_by_n_core",
             "authors", "venue", "doi"]
    pool = pool[[c for c in front if c in pool] + [c for c in pool.columns if c not in front]].reset_index(drop=True)
    s2.save_csv(pool, OUT / "all_papers.csv")

    message(f"\n[T/6] Reading the field broadly ({tier} tier: at most {T.TOPIC_MAX[tier]} papers)")
    topic_q = phrase_q + " + " + T.TOPIC_WORDS
    topic_found = cached("topic", lambda: s2.search_bulk(topic_q, max_results=2000).assign(found_by="topic"))
    close = pool["names_concept"] | (pool["sim_definition"] + pool["sim_item"] >= close_sum)
    extra = topic_found[~topic_found["paperId"].isin(pool["paperId"]) & has_name(_txt(topic_found), names_all)] if len(topic_found) else None
    topic_cands = pd.concat([x for x in [pool[close], extra] if x is not None], ignore_index=True).drop_duplicates("paperId")
    topic = T.explore_topic(topic_cands, dict(name=concept, definition=definition, kind="concept"), OUT, tier)
    t_step["1"] = time.time()

    focus_file = OUT / "concept_focus.json"
    focus = None
    if focus_step or focus_file.exists():
        message("\n[C/6] Step 2: the concept at the level of the individual person")
        focus = T.narrow_subject(dict(name=concept, definition=definition, kind="concept",
                                      extra=["Also called: " + ", ".join(n for n in names_all if n != concept),
                                             "Survey item that measures it: " + survey_item]), topic["map"], OUT)
    t_step["2"] = time.time()

    stage_file = OUT / "explanations_stage.pkl"
    v = dict(OUT=OUT, tier=tier, concept=concept, definition=definition, names_all=names_all, phrase_q=phrase_q, pool=pool, cached=cached, focus=focus)
    if coded_step:
        report_expl, expl_result = explanations(v)
        stage_file.write_bytes(pickle.dumps(dict(report=report_expl, result=expl_result)))
    elif stage_file.exists():
        st = pickle.loads(stage_file.read_bytes())
        report_expl, expl_result = st["report"], st["result"]
        message("\nStep 3 (explanations) not asked for: its report part and result are kept from the last run")
    else:
        report_expl, expl_result = ["# Step 3 EXPLANATIONS — What explains the concept?", "", "_Not run yet: `python -m zeus.litreview 3`._"], None
    t_step["3"] = time.time()

    # ---- report
    message("\n[6/6] Writing report")
    on_topic = pool[pool["names_concept"]]
    byc = lambda d: d.sort_values("citations", ascending=False, kind="stable", na_position="last")       # noqa: E731
    has_abs = pool["abstract"].notna()
    this_year = dt.date.today().year
    sec = dict(
        most_cited=byc(on_topic).head(25), foundational=foundational.head(20), reviews=byc(on_topic[on_topic["review"]]).head(10),
        definition=pool[has_abs].sort_values("sim_definition", ascending=False, kind="stable").head(15),
        measurement=pool[pool["measurement"] & (pool["names_concept"] | (pool["sim_item"] > close_item))].assign(
            _s=lambda d: -(d["sim_item"] + d["sim_definition"] / 2), _c=lambda d: -pd.to_numeric(d["citations"]).fillna(-1)).sort_values(
            ["_s", "_c"], kind="stable").drop(columns=["_s", "_c"]).head(20),
        openalex=byc(pool[pool["found_by"] == "openalex"]).head(15),
        item_close=pool[has_abs].sort_values("sim_item", ascending=False, kind="stable").head(10),
        recent=byc(on_topic[pd.to_numeric(on_topic["year"]).fillna(0) >= this_year - 2]).head(15),
        other_names=pool[~pool["names_concept"] & has_abs & pool["found_by"].fillna("").str.contains("definition|item")
                         & (pool["sim_definition"] + pool["sim_item"] >= close_sum)].assign(_s=lambda d: -(d["sim_definition"] + d["sim_item"])).sort_values(
            "_s", kind="stable").drop(columns="_s").head(10))
    first_use = on_topic[on_topic["year"].notna()].sort_values("year", kind="stable").head(5)
    opx = sec["openalex"]
    report = flat(
        f"# Steps 1 to 3 — Literature review: {concept}", "",
        f"_Generated {dt.date.today()} from Semantic Scholar and OpenAlex. {len(pool)} papers collected; {len(on_topic)} use the concept's name(s). {oa.note()}_", "",
        ["**No paper uses any of the names searched.** The papers below are the ones closest to the definition; none of them names the concept, so "
         "read every count as 'near the concept', not 'on it'.", ""] if no_core else None,
        "**Definition:** ", definition, "", "**Desired direction:** ", desired, "", "**Survey item:** ", question, "",
        "| Response | Score |", "|---|---|", [f"| {l} | {sc_} |" for l, sc_ in zip(options["label"], options["score"])], "",
        f"_{direction_note} {aim}_", "",
        "**Names searched** _(concept + synonyms generated by a language model, see generated.json)_: ", "; ".join(names_all), "",
        "# Step 1 OUTCOME TOPIC — The literature on the concept, broadly", "",
        "_Every approach and level: theoretical, qualitative and quantitative work; persons, groups, institutions and societies. Step 2 then narrows to the individual person._", "",
        T.topic_report(topic["read"], topic["sample"], topic["map"], tier, first=1)["lines"],
        "## 5. Most-cited papers on the concept", s2.cite_md(sec["most_cited"]), "",
        "## 6. Foundational works",
        f"_Papers most often cited by the most-cited papers on the concept (the field's classics). Based on the {n_reflists} of the top 100 papers with "
        f"a reference list available ({n_by_src.get('openalex', 0)} from OpenAlex, {n_by_src.get('semantic_scholar', 0)} from Semantic Scholar)._", "",
        s2.cite_md(sec["foundational"], [f"cited by {n} of {n_reflists}" for n in sec["foundational"]["cited_by_n"]] if len(sec["foundational"]) else None), "",
        "## 7. Reviews and overviews", s2.cite_md(sec["reviews"]), "",
        "## 8. Recent work (last 3 years), most cited", s2.cite_md(sec["recent"]), "",
        "## 9. Found through OpenAlex only",
        "_Works using the concept's name(s) that the Semantic Scholar searches missed, most cited first. Often books, chapters and non-English work; "
        "many have no abstract, so they are not scored in sections 12-14._", "",
        s2.cite_md(opx, [f"[{s(t)}{'' if na(l) or l == 'en' else ', ' + str(l)}]" for t, l in zip(opx["oa_type"], opx["language"])]) if len(opx) else "_None._", "",
        "## 10. Growth of the literature", "Papers per year using the concept's name(s) (in this sample):", "", "```", s2.year_bars(on_topic["year"]), "```", "",
        "Earliest papers in the sample using the name(s):", "", s2.cite_md(first_use), "",
        "# Step 2 OUTCOME CONCEPT — The concept at the level of the individual person", "",
        ["## 11. The concept as used in this review", "", "_Not run yet: `python -m zeus.litreview 2`._", ""] if focus is None else T.focus_report(focus, "concept", 11, definition),
        "## 12. Papers closest to your definition",
        f"_Ranked by {sim_by} between your definition and the title+abstract. Read these to see how others define it._", "", s2.cite_md(sec["definition"]), "",
        "## 13. Measurement", "_Papers on measuring the concept, closest to your survey item first. Check these for existing scales and items._", "",
        s2.cite_md(sec["measurement"]), "", "### Abstracts closest to your survey item", s2.cite_md(sec["item_close"]), "",
        "## 14. Same idea, different name", "_Close to your definition but not using the names searched. Possible synonyms or neighbouring concepts._", "",
        s2.cite_md(sec["other_names"]), "", "---",
        f"_Caveats for steps 1 and 2: closeness (sections 12-14) is {sim_by}, not a judgement of relevance. Semantic Scholar covers books and",
        "non-English work poorly; section 9 adds what OpenAlex has of them. The core search returns the most-cited papers first, so it is capped at",
        f"{MAX_CORE}; very recent or rarely cited work is under-represented in section 5. The map in section 1 rests on abstracts of a sample._",
        "", report_expl)
    (OUT / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    key_ids = list(dict.fromkeys(p for d in sec.values() for p in d["paperId"]))
    s2.save_bibtex(pd.DataFrame(dict(paperId=key_ids)), OUT / "key_papers.bib")
    steps = list(t_step)
    result = dict(step="1-3", created=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), inputs=inp, desired_direction=desired,
                  direction_check=dict(higher_score_means=hsm, reason=reason, item_reversed=item_reversed),
                  generated=gen, names_all=names_all,
                  minutes={b: round((t_step[b] - t_step[a]) / 60, 1) for a, b in zip(steps, steps[1:])},
                  n_papers=len(pool), topic=topic["summary"], focus=focus, explanations=expl_result,
                  files={k: v_ for k, v_ in dict(report="report.md", papers="all_papers.csv", bibtex="key_papers.bib",
                                                 focus="concept_focus.json" if focus else None).items() if v_})
    write_json(result, OUT / "result.json")
    message(f"\nSteps 1-3 done. {len(pool)} papers. Report: {OUT / 'report.md'}")
    return result


def _check_names(gen, concept, definition, save_names):
    """Shorter names the field uses; names that find other topics are dropped; more names when few papers match."""
    short = shorter_names([concept, *gen["synonyms"]])
    n = [s2.search_count(s2.phrase_query([x])) for x in short]
    common = [i for i in sorted(range(len(short)), key=lambda i: -n[i])[:12] if n[i] >= 50]
    if common:
        yes = llm.llm_json(system=LIBRARIAN, effort="medium", schema=obj_schema(dict(same_concept=str_array(
            "The terms that name this same concept, exactly as listed; may be empty"))),
            prompt=(f"Concept: {concept}\nDefinition: {definition}\n\nWhich of the terms below does published research use as a name for this same "
                    "concept? Leave out terms that are broader, narrower or about something else, however common they are.\n\n"
                    + "\n".join(f"- {short[i]} ({n[i]} papers)" for i in common))).get("same_concept") or []
        add = [x for x in dict.fromkeys(str(y).strip().lower() for y in yes) if x in [short[i] for i in common]]
        if add:
            gen["synonyms"] = gen["synonyms"] + add
            save_names(gen, added_shorter_names=add)
            message("  added shorter names the field uses: " + "; ".join(add))
    names_first = [x.lower() for x in gen["synonyms"]]
    dropped, found = [], {}
    for attempt in range(1, 5):
        names_now = list(dict.fromkeys(x.lower() for x in [concept, *gen["synonyms"]]))
        new = [x for x in names_now if x not in found]
        for x in new:
            found[x] = s2.search_titles(s2.phrase_query([x]))
        new = [x for x in new if found[x]["total"] > 0]
        if new:
            ok = llm.llm_json(system=LIBRARIAN, effort="medium",
                              prompt=("A literature review searches for studies of a concept by exact phrases in titles and abstracts.\n\nConcept: "
                                      f"{concept}\nDefinition: {definition}\n\nBelow are search phrases with the most-cited papers each one finds. "
                                      "List in off_topic the phrases that mostly find papers on something else: another field, another sense of the "
                                      "words, or a much wider subject. Judge by the titles, not by the phrase. A phrase is fine when most of its papers "
                                      "deal with this concept or with the thing it is about.\n\n"
                                      + "\n".join(f"PHRASE: {x} ({found[x]['total']} papers)\n" + "\n".join("  - " + t for t in found[x]["titles"]) for x in new)),
                              schema=obj_schema(dict(off_topic=str_array("Phrases from the list, exactly as given; empty if all are fine"))))
            off = [x for x in dict.fromkeys(str(y).strip().lower() for y in ok.get("off_topic") or []) if x in new and x != concept.lower()]
            if off:
                message("  left out, they find other topics: " + "; ".join(off))
                dropped += off
                gen["synonyms"] = [x for x in gen["synonyms"] if x.lower() not in off]
                names_now = [x for x in names_now if x not in off]
        n_now = [found[x]["total"] for x in names_now]
        pos = [x for x, k in zip(names_now, n_now) if k > 0]
        total = s2.search_count(s2.phrase_query(pos)) if len(pos) > 1 else sum(n_now)
        if total >= MIN_CORE or attempt == 4:
            break
        message(f"  the names match only {total} papers; asking for the names the field uses")
        listed = names_now + [x for x in found if x not in names_now]
        more = llm.llm_json(system=LIBRARIAN, effort="medium",
                            prompt=("A literature review searches for studies of a concept by exact phrases in titles and abstracts.\n\nConcept: "
                                    f"{concept}\nDefinition: {definition}\n\nThese phrases were tried; the usable ones together match only {total} papers:\n"
                                    + "\n".join(f"- {x} ({'finds papers on other topics' if x in dropped else str(found[x]['total']) + ' papers'})" for x in listed) +
                                    "\n\nStudies of this concept seldom use such phrases. Give 6-10 shorter phrases that studies of this concept do use in "
                                    "titles and abstracts: the usual names of the thing the concept is about, in their common variants and spellings (for an "
                                    "attitude toward something, the names of that something). 2 words where possible, 3 at most, lowercase. Each must be "
                                    "specific enough that most papers using it deal with this concept or its object, not a wider field."),
                            schema=obj_schema(dict(names=str_array("Exact phrases that studies of the concept use")))).get("names") or []
        more = [x for x in dict.fromkeys(str(y).strip().lower() for y in more) if x and x not in found]
        if not more:
            break
        gen["synonyms"] = gen["synonyms"] + more
    added = [x for x in [y.lower() for y in gen["synonyms"]] if x not in names_first and x not in dropped and (found.get(x) or {}).get("total", 0) > 0]
    keep = set(added) | {x for x in names_first if x not in dropped}
    gen["synonyms"] = [x for x in gen["synonyms"] if x.lower() in keep]
    if dropped:
        save_names(gen, dropped_names=dropped)
    if added:
        save_names(gen, added_field_names=added)
        message("  added names the field uses: " + "; ".join(added))
    return gen


def _openalex_extra(names_search, pool) -> pd.DataFrame:
    norm = lambda x: re.sub(r"[^a-z0-9]", "", s(x).lower())        # noqa: E731
    pool_dois = {str(x).lower() for x in pool["doi"].dropna()}
    pool_titles = {norm(t) for t in pool["title"]}

    def get():
        w = oa.works("title_and_abstract.search:" + "|".join(f'"{n}"' for n in names_search), oa.SELECT, max=400, sort="cited_by_count:desc")
        if not w:
            return s2.empty()
        d = oa.to_df(w)
        return d[[not (not na(x) and str(x).lower() in pool_dois) and norm(t) not in pool_titles for x, t in zip(d["doi"], d["title"])]]
    d = oa.oa_try(get, s2.empty())
    if not len(d):
        return d
    dois = [x for x in d["doi"] if not na(x)]
    s2all = s2.get_papers(["DOI:" + x for x in dois]) if dois else s2.empty()
    s2all = s2all[s2all["doi"].notna()].assign(doi_l=lambda x: x["doi"].astype(str).str.lower()) if len(s2all) else pd.DataFrame(columns=["doi_l", "paperId"])
    in_pool = set(s2all.loc[s2all["paperId"].isin(pool["paperId"]), "doi_l"])
    d = d[[na(x) or str(x).lower() not in in_pool for x in d["doi"]]]
    s2m = s2all[~s2all["paperId"].isin(pool["paperId"])]
    m_dois = set(s2m["doi_l"])
    low = d["doi"].map(lambda x: None if na(x) else str(x).lower())
    a = d[low.isin(m_dois)][["doi", "oa_type", "language"]].assign(doi_l=lambda x: x["doi"].astype(str).str.lower()).drop(columns="doi").merge(
        s2m, on="doi_l").drop(columns="doi_l")
    b = d[~low.isin(m_dois)]
    return s2.typed(pd.concat([a, b], ignore_index=True).drop_duplicates("paperId").assign(found_by="openalex"))


# ---------------------------------------------------------------- step 3
def explanations(v: dict):
    OUT, tier, concept, definition, names_all = v["OUT"], v["tier"], v["concept"], v["definition"], v["names_all"]
    pool, cached, focus = v["pool"], v["cached"], v["focus"]
    message("\n[E1/6] Searching for studies that explain the concept")
    expl_q = (v["phrase_q"] + " + (determinant* | predictor* | predict* | cause* | driver* | antecedent* | explain* | effect* | impact* | influenc* | "
              "increas* | reduc* | decreas* | experiment* | intervention* | correlat* | associat* | shape* | fuel* | mitigat*)")
    expl_found = cached("explanations", lambda: s2.search_bulk(expl_q, max_results=5000).assign(found_by="explanations"))
    coded_path = OUT / "explanations_coded.json"
    old_ids = list((read_json(coded_path).get("coded") or {}).keys()) if coded_path.exists() else []
    cands = pd.concat([pool] + ([expl_found[~expl_found["paperId"].isin(pool["paperId"])]] if len(expl_found) else []), ignore_index=True)
    cands = cands.drop_duplicates("paperId")
    cands = cands[has_name(_txt(cands), names_all)]
    sel = C.select_studies(cands, tier, old_ids)
    cands = sel["studies"]
    message(f"  {sel['n_mention']} studies name the concept and have an abstract ({sel['n_merged']} repeated records merged; {sel['n_no_abstract']} "
            "without an abstract left out)")
    message(f"  coding {len(cands)} of them: {sel['shares_txt']}")
    message(f"\n[E2/6] Coding the studies with the language model ({llm.model_name()}, {llm.ep().parallel} requests at a time)")
    llm.health_check()
    schema = obj_schema(dict(papers=dict(type="array", items=obj_schema(dict(
        paperId=dict(type="string"),
        role=C.enum("outcome", "mediator", "predictor_only", "descriptive_or_measurement", "not_empirical", "not_about_concept"),
        explanations=dict(type="array", items=obj_schema(dict(
            predictor_as_studied=C.str_f("What the study tested as the explanation, as it defines or manipulates it; at most 15 words"),
            finding=C.str_f("Its effect on or association with the concept, at most 25 words; only what the text supports"),
            predictor=C.str_f("A short general label for the explanation, 2-6 words, lowercase, e.g. 'exposure to partisan media'"),
            evidence=C.EVIDENCE_FIELD,
            result=dict(type="string", enum=C.RESULTS, description="Direction for the CONCEPT: increases = more of the concept")))),
        design=C.DESIGN_FIELD, context=C.CONTEXT_FIELD, future_directions=C.DIRECTIONS_FIELD)))))
    instructions = (
        f"The concept: {concept} (also called: {', '.join(n for n in names_all if n != concept)}).\nDefinition: {definition}\n"
        + T.focus_lines(focus, "concept")
        + ("A study is about the concept when it measures it in individual persons, also when their answers are averaged. A study in which it is "
           "only a property of groups, organizations or societies, or which is only about one of the neighbours listed and not about the concept, is "
           "'not_about_concept'.\n" if focus else "")
        + "\nFor each study, set role: 'outcome' if the study explains the concept (the concept is the outcome or dependent variable, including "
        "interventions meant to change it); 'mediator' if the concept is a link in a causal chain that starts with a predictor (X affects the concept, "
        "which affects something else); 'predictor_only' if the concept only predicts other things; otherwise one of the remaining labels.\n"
        "For 'outcome' and 'mediator' studies, list in explanations EVERY predictor, cause or intervention whose effect on or association with the "
        "concept the study reports, one entry each. Never list effects OF the concept on other things. For other roles, explanations is empty.\n"
        "Write predictor_as_studied and finding first, then choose the labels so that they agree with what you wrote. Be brief: short phrases, no "
        "repetition of the abstract. evidence is 'causal' only when the design identifies a causal effect (random assignment, or a natural or "
        "quasi-experiment such as a discontinuity, difference-in-differences or instrument); panel or other observational data are 'correlational'. "
        "result is the direction for the concept: 'increases' means more of the concept; 'null' only if the text reports no effect or association.")
    label_rule = ("\npredictor must name what was studied, so that it makes sense on its own ('time spent on social media', not 'time', "
                  "'intervention', 'causal' or 'correlational'). When the text says an effect was tested but not what was found, result is "
                  "'not reported', not 'null'.")
    spec = dict(version=EXPL_VERSION, instructions=instructions, label_rule=label_rule, schema=schema, fields=STEP1_FIELDS, batch=EXPL_BATCH,
                path=coded_path, path_ft=OUT / "explanations_coded_fulltext.json", parts_dir=OUT / "coding_parts",
                note="The language model's coding of each study (role of the concept; each predictor tested), with the model that made it. Reused "
                     "per paper until 'based_on' changes. 'problems': checks the first answer failed (asked again once).",
                note_ft="Like explanations_coded.json, but coded from the full text (slow tier). Used instead of the abstract's coding.")
    res = C.code_abstracts(spec, cands, tier)
    coded, cands, n_selected = res["coded"], res["studies"], res["n_selected"]
    if tier != "fast":
        message("\n[E2b/6] Full texts")
    res = C.code_fulltexts(spec, cands, coded, tier)
    coded, ft, n_ft_coded = res["coded"], res["ft"], res["n_ft"]
    models_coding = C.models_txt([coded[i] for i in cands["paperId"] if i in coded])
    papers = C.relevant_studies(spec, cands, coded)
    findings = pd.DataFrame([dict(paperId=coded[p]["paperId"], predictor=str(e.get("predictor") or "").strip().lower(),
                                  predictor_as_studied=e.get("predictor_as_studied"), finding=e.get("finding"), evidence=e.get("evidence"),
                                  result=e.get("result")) for p in papers["paperId"] for e in coded[p].get("explanations") or []],
                            columns=["paperId", "predictor", "predictor_as_studied", "finding", "evidence", "result"])
    message(f"  {len(papers)} studies explain the concept ({int((papers['role'] == 'mediator').sum())} as mediator); {len(findings)} findings on "
            f"{findings['predictor'].nunique()} distinct predictors")
    message("\n[E3/6] Sorting the predictors into explanations")
    labels = findings.groupby("predictor", sort=True).agg(as_studied=("predictor_as_studied", "first"),
                                                          studies=("paperId", lambda x: list(dict.fromkeys(x)))).reset_index().rename(columns={"predictor": "label"})
    labels["text"] = [f"{l}: {s(a)[:120]}" for l, a in zip(labels["label"], labels["as_studied"])]
    cl = C.sort_labels(labels, findings["predictor"].value_counts().to_dict(), OUT / "predictor_clusters.json", OUT / "cluster_parts",
                       dict(version=EXPL_VERSION, codebook_version=CB.CODEBOOK_VERSION, concept=concept, definition=definition, labels=list(labels["text"])),
                       concept, definition, names_all,
                       note="The codebook (clusters) and each predictor's place in it (assignments), by a language model. You may edit 'generated' "
                            "(names, descriptions, each predictor's cluster and polarity); it is reused until 'based_on' changes.")
    asg, cl_desc = C.sorted_assignments(cl), C.sorted_clusters(cl)
    findings = finish_findings(findings, asg, "predictor")
    message("\n[E4/6] Judging the evidence per cluster")
    ev = C.judge_evidence(findings, cl_desc)
    clusters, family_n = ev["clusters"], ev["family_n"]
    s2.save_csv(clusters, OUT / "explanation_clusters.csv")
    papers = papers.sort_values("citations", ascending=False, kind="stable", na_position="last").reset_index(drop=True)
    papers["key"] = [f"E{i + 1}" for i in range(len(papers))]
    findings = findings.merge(papers[["paperId", "key", "title", "year", "authors", "venue", "citations", "doi"]], on="paperId", how="left")
    s2.save_csv(findings, OUT / "explanation_findings.csv")
    message(f"\n[E5/6] Future directions ({tier} tier)")
    papers = papers.merge(ft, on="paperId", how="left")
    for c in ("ft_source", "ft_path"):
        if c not in papers:
            papers[c] = None
    res = C.read_directions(papers, coded, tier, OUT / "future_directions.json", dict(version=EXPL_VERSION), concept)
    directions, fd_sources = res["directions"], res["sources"]
    message("\n[E6/6] Writing the discussion and grouping future directions")
    cl_lines = C.cluster_lines(clusters, "EXPLANATION")
    ex_lines = C.example_lines(findings.assign(what=findings["predictor_as_studied"]))
    if not len(findings):
        syn = dict(discussion_markdown="_No study that explains the concept was found, so there is nothing to discuss._")
    else:
        try:
            syn = llm.generate_cached(
                OUT / "explanations_synthesis.json", based_on=dict(version=EXPL_VERSION, clusters=cl_lines, examples=ex_lines),
                system="You are a senior social scientist writing the literature section of a research proposal. Be precise, critical and concise.",
                effort="high",
                prompt=(f"What explains {concept}? Definition: {definition}\n\nExplanations, by family, with the coded evidence ('ungrouped' predictors have "
                        "nothing in common: do not treat them as one explanation) (verdicts are computed by rule: confident = at least 70% of studies find "
                        "the same direction and at most 10% the opposite; mostly null = at least half find no effect):\n"
                        f"{cl_lines}\n\nExample findings (keys in brackets):\n{ex_lines}\n\n"
                        "Write a discussion in Markdown, citing studies only by their keys, e.g. [E12]. Use only what is listed; do not add studies from "
                        "memory. Sections (### headings):\nThe studies were selected in fixed shares (reviews, experiments, others), so do not draw "
                        "conclusions about how common experiments or any design are in the field.\n"
                        "1. Overview: the main families of explanation and how much each has been studied.\n"
                        "2. Causal evidence: which explanations have experimental or quasi-experimental support, and for which the evidence is only correlational.\n"
                        "3. Confident findings.\n4. Mixed findings: what the disagreement seems to depend on (designs, contexts, measures), where the "
                        "findings suggest it.\n5. Mostly null findings.\n"
                        "6. Gaps: explanations that are rarely tested, tested only correlationally, or only in few contexts."),
                schema=obj_schema(dict(discussion_markdown=dict(type="string"))))
        except Exception as e:              # noqa: BLE001
            syn = dict(discussion_markdown=f"_The discussion could not be written ({e}). Run step 3 again to retry; everything else is reused._")
    themes = C.write_themes(directions, OUT / "directions_themes.json", EXPL_VERSION, concept)
    ungrouped = list(asg.loc[asg["cluster"] == C.NO_FIT, "label"])
    q = (cl or {}).get("quality")
    tables = lambda causal: C.findings_md(findings, clusters, causal, {"Predictor as studied": "predictor_as_studied"}, "explanation_findings.csv")  # noqa: E731
    e_refs = C.refs_md(papers[papers["key"].isin(set(findings["key"]) | set(directions["key"]))])
    tier_txt = dict(fast="abstracts only", middle="abstracts + full texts and passages available in the databases",
                    slow="abstracts + database full texts + open-access PDFs read paper by paper")[tier]
    n_prob = sum(1 for i in cands["paperId"] if (coded.get(i) or {}).get("problems"))
    qline = ""
    if q:
        qline = (f" _{q['ungrouped']} of {q['predictors']} predictors fit no explanation and are left out of the verdicts. A second sorting of a sample, "
                 f"from the definitions alone, agreed for {100 * (q['first_agreement'] or 0):.0f}%"
                 + (f"; {q['redefined']} unclear explanations were then redefined or dissolved, after which it agreed for {100 * (q['agreement'] or 0):.0f}%"
                    if q["redefined"] > 0 else "") + "._")
    report = flat(
        "# Step 3 EXPLANATIONS — What explains the concept?", "",
        f"_Tier: **{tier}** ({tier_txt}). Run with --tier fast, middle or slow._", "",
        f"_{len(cands)} of the {sel['n_mention']} studies that name the concept were coded by a language model from their abstracts"
        f"{f' ({n_ft_coded} of them from the full text)' if n_ft_coded else ''}; {len(papers)} explain it ({int((papers['role'] == 'mediator').sum())} with the "
        f"concept as a mediator), with {len(findings)} findings on {findings['predictor'].nunique()} distinct predictors, sorted into "
        f"{int((clusters['cluster'] != C.NO_FIT).sum())} explanations. Only studies where the concept is the outcome or a link in a causal chain are "
        "included, not what it predicts._", "",
        f"_Selection: {sel['shares_txt']}"
        + (f"; the {n_selected}-study selection was cut to {len(cands)} by the time budget or skipped answers" if len(cands) < n_selected else "") + ". "
        + ("Within each type the most cited come first. The shares are fixed, so the mix of designs below says nothing about the field. " if n_selected < sel["n_mention"] else "")
        + f"{sel['n_merged']} repeated records (preprints, corrections) were merged; {sel['n_no_abstract']} studies without an abstract could not be coded._", "",
        f"_Coded by: {models_coding}. {n_prob} codings failed the consistency checks and were redone or corrected._", "",
        "## 15. Explanations", "",
        f"_Predictors sorted by {(cl or {}).get('method') or 'a language model'}: families in capitals, specific explanations below them. See "
        "predictor_clusters.json (editable)._" + qline, "",
        "_Verdicts per explanation, from one result per study: **confident** = at least 70% of studies find the same direction and at most 10% the "
        "opposite; **mostly null** = at least half find no effect; **mixed** = anything else; fewer than 3 studies = too few. Rules, not the model, set "
        "the verdicts; read the findings before relying on them._", "",
        f"_↑ = more of the explanation goes with more {concept}; ↓ = with less._", "",
        C.clusters_md(clusters, family_n, "Explanation", "_No explanatory studies found._"), "",
        "### Codebook", "", C.codebook_md(clusters, cl_desc), "",
        ["### Predictors that fit no explanation", "", "; ".join(ungrouped) + ".", ""] if ungrouped else None,
        "## 16. Confident, mixed and mostly null explanations", "",
        "### Confident", C.highlight_md(clusters, "^confident"), "", "### Mixed", C.highlight_md(clusters, "^mixed"), "",
        "### Mostly null", C.highlight_md(clusters, "^mostly null"), "",
        "## 17. Discussion", "_Written by a language model from the coded findings. Check claims against the studies before using them._", "",
        syn.get("discussion_markdown", ""), "",
        "## 18. Causal explanations (randomized and quasi-experimental)", "", tables(True),
        "## 19. Correlational explanations", "", tables(False),
        "## 20. Future directions suggested by the authors",
        f"_{tier.title()} tier. Directions extracted by a language model from {sum(x.startswith('full text') for x in fd_sources)} full texts, full-text "
        f"passages of {fd_sources.count('full-text passages')} papers and {fd_sources.count('abstract')} abstracts; {fd_sources.count('none')} explanatory "
        "studies had none. Limitations the authors acknowledge are in future_directions.json._", "",
        C.themes_md(themes), "## 21. References for step 3", "", e_refs, "")
    result = dict(tier=tier, n_coded=len(cands), n_explanatory=len(papers), n_findings=len(findings),
                  n_full_texts=sum(x.startswith("full text") for x in fd_sources),
                  clusters=clusters[["family", "cluster", "description", "studies", "verdict", "verdict_causal"]].to_dict("records"),
                  files={k: x for k, x in dict(findings="explanation_findings.csv", clusters="explanation_clusters.csv", coded="explanations_coded.json",
                                               coded_fulltext="explanations_coded_fulltext.json" if n_ft_coded else None,
                                               future_directions="future_directions.json").items() if x})
    return report, result


def finish_findings(findings: pd.DataFrame, asg: pd.DataFrame, label_col: str) -> pd.DataFrame:
    """Clusters joined to the findings; results read as the effect of MORE of the cluster."""
    f = findings.merge(asg, left_on=label_col, right_on="label", how="left")
    if "label" in f and label_col != "label":
        f = f.drop(columns="label")
    f["cluster"] = f["cluster"].fillna(C.NO_FIT)
    rev = f["polarity"].fillna("").eq("reversed")
    f["cluster_result"] = C.flip_result(list(f["result"]), list(rev))
    f["result_shown"] = [r if r == c else f"{r} (opposite of the explanation, so counted as: {c})" for r, c in zip(f["result"], f["cluster_result"])]
    f["causal"] = f["evidence"].fillna("").str.startswith("causal")
    return f
