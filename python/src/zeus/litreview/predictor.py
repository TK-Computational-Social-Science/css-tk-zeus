"""STEPS 4-6: literature review on the predictor in the mechanism. Port of R/step4_predictor_topic.R,
R/step5_predictor_concept.R and R/step6_effects.R.

    4 PREDICTOR TOPIC     searches, keyword tags, and a map of the field (topic.py)
    5 PREDICTOR CONCEPT   the predictor at the level of the individual person
    6 EFFECTS             what the predictor affects, coded by the language model

Input: mechanism.json ({"mechanism": "..."}) and <output>/outcome/result.json. Output: <output>/predictor/.
Studies that name the concept of steps 1-3 are left out (step 7 links the two).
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

from . import codebook as CB, coding as C, llm, s2, topic as T
from .cache import archive_results, same_json, search_cache
from .coding import flat, read_json, write_json
from .llm import obj_schema, str_array
from .outcome import clean, _txt
from .util import message, na, s

SEARCH_VERSION = 1
EFFECTS_VERSION = 4
MIN_PAPERS = 100
TERM_TRIES = 5
BY_MEANING = 60
LIBRARIAN = "You are an expert research librarian in the social and behavioral sciences."
STEP2_FIELDS = dict(items="effects", label="outcome", texts=["outcome_as_studied", "predictor_as_studied", "finding"], extra=["tested"],
                    roles=["tests_effects"], no_role="not_about_predictor", word="effect", bears="tests effects of the predictor")


def any_of(w) -> str:
    return "(" + " | ".join(w) + ")"


def to_rx(w) -> str:
    return r"\b(" + "|".join(x.replace("*", r"\w*") for x in w) + r")\b"


def grepl(rx, txt):
    r = re.compile(rx, re.I)
    return np.array([bool(r.search(t)) for t in txt])


def run(input_file, output_root, tier="fast", focus_step=True, coded_step=True) -> dict:
    from .studies import has_name
    t_step = dict(start=time.time())
    ROOT = Path(output_root)
    STEP1 = ROOT / "outcome" / "result.json"
    OUT = ROOT / "predictor"
    OUT.mkdir(parents=True, exist_ok=True)
    if not STEP1.exists():
        raise RuntimeError(f"Run steps 1 to 3 first: {STEP1} not found")
    inp = json.loads(Path(input_file).read_text(encoding="utf-8"))
    step1 = read_json(STEP1)
    mechanism = clean(inp["mechanism"])
    outcome = step1["inputs"]["concept"]
    names1 = step1["names_all"]
    if (OUT / "result.json").exists():
        prev = read_json(OUT / "result.json")
        if clean(prev["inputs"]["mechanism"]).lower() != mechanism.lower():
            arch = archive_results(OUT, (prev.get("generated") or {}).get("predictor") or "predictor")
            message(f"The mechanism changed: the results for '{(prev.get('generated') or {}).get('predictor')}' are now in {arch}")

    message("\n[0/5] Deciphering the mechanism into a predictor and search terms")
    gen_path = OUT / "generated.json"
    gen_basis = dict(mechanism=mechanism, outcome_names=names1)
    gen_kept = gen_path.exists() and same_json(read_json(gen_path).get("based_on"), gen_basis)
    gen = llm.generate_cached(
        gen_path, based_on=gen_basis, system="You are an expert research librarian and methodologist in the social and behavioral sciences.",
        prompt=("A researcher has a mechanistic, intuitive theory. Decipher it into the PREDICTOR it is about, and produce the search terms for a "
                f"literature review on that predictor, as the mechanism conceptualizes it.\n\nMechanism: {mechanism}\n\n"
                f"The theory's outcome is '{outcome}' (also called: {', '.join(n for n in names1 if n != outcome)}). It is reviewed separately. "
                "This review is about the predictor and its effects on ANY outcome, so do not use the outcome's names or words in any search term.\n\n"
                "Fields:\n- predictor: the predictor in 3-7 words.\n"
                "- predictor_definition: one or two sentences saying what the predictor is, as this mechanism conceptualizes it, with concrete examples of what counts.\n"
                "- predictor_terms: 10-16 phrases (2-4 words) that published studies use for this predictor or close variants of it, as exact search phrases.\n"
                "- predictor_markers: 10-16 single concrete words that signal the predictor in an abstract (e.g. specific behaviors); end a word with * to match its forms (hug*).\n"
                "- mechanism_terms: 10-14 phrases (2-4 words) naming the theoretical pathway(s) in the mechanism as the literature names them (established theories and constructs).\n"
                "- mechanism_context: 8-12 single words (with * allowed), at least one of which must appear in mechanism papers, keeping the mechanism search in the "
                "relevant kind of setting but broad enough to include evidence from neighbouring settings.\n"
                "- opposite_terms: 5-10 phrases (2-4 words) for the opposite or absence of the predictor (studies of the reverse are evidence about the predictor too).\n"
                "- domain_words: 8-14 single words (with * allowed), at least one of which must appear in predictor and opposite papers, to exclude other fields that use the same words.\n"
                "- free_text_fields: 2-5 Semantic Scholar fields of study where this research is published, chosen from: Political Science, Sociology, Psychology, "
                "Economics, Business, Education, Medicine, Philosophy, History, Law, Linguistics, Art, Computer Science, Environmental Science.\n"
                "All terms lowercase. Avoid phrases so generic they match unrelated research."),
        schema=obj_schema(dict(predictor=dict(type="string"), predictor_definition=dict(type="string"),
                               predictor_terms=str_array("Exact search phrases for the predictor"),
                               predictor_markers=str_array("Single words signalling the predictor; * allowed"),
                               mechanism_terms=str_array("Exact search phrases for the mechanism's pathway"),
                               mechanism_context=str_array("Context words for mechanism searches; * allowed"),
                               opposite_terms=str_array("Exact search phrases for the opposite of the predictor"),
                               domain_words=str_array("Domain words for predictor/opposite searches; * allowed"),
                               free_text_fields=str_array("Semantic Scholar fields of study"))))
    gen = dict(gen)

    def set_flag(name, value):
        saved = read_json(gen_path)
        if value is None:
            saved.pop(name, None)
        else:
            saved[name] = value
        write_json(saved, gen_path)
    gen_unchecked = gen_kept and read_json(gen_path).get("terms_unchecked") is True
    if not gen_kept:
        set_flag("terms_unchecked", True)
    gen0 = dict(gen)
    if not gen_kept or gen_unchecked:
        try:
            subject = f"Subject: {gen['predictor']}\nDefinition: {gen['predictor_definition']}"
            gen["predictor_terms"] = _try_terms(gen, gen["predictor_terms"], subject, outcome, names1)
            gen["opposite_terms"] = _try_terms(gen, gen["opposite_terms"], f"Subject: the opposite or absence of '{gen['predictor']}'\nDefinition of "
                                               f"'{gen['predictor']}': {gen['predictor_definition']}", outcome, names1, tries=1)
            saved = read_json(gen_path)
            saved["generated"]["predictor_terms"], saved["generated"]["opposite_terms"] = gen["predictor_terms"], gen["opposite_terms"]
            saved.pop("terms_unchecked", None)
            write_json(saved, gen_path)
        except Exception as e:              # noqa: BLE001
            message(f"  the search terms could not be checked ({e}); the next run tries again")
            gen = gen0
    predictor, pdef = gen["predictor"], gen["predictor_definition"]
    outcome_words = [w for n in names1 for w in n.lower().split()]

    cache_dir = OUT / "search_cache"
    cached = search_cache(cache_dir, dict(version=SEARCH_VERSION, mechanism=mechanism, outcome_words=outcome_words,
                                          terms={k: gen[k] for k in ["predictor_definition", "predictor_terms", "mechanism_terms", "mechanism_context",
                                                                     "opposite_terms", "domain_words"]}))
    message("\n[1/5] Predictor: " + s2.phrase_query(gen["predictor_terms"]))
    direct = cached("predictor", lambda: s2.search_bulk(s2.phrase_query(gen["predictor_terms"]) + " + " + any_of(gen["domain_words"]), max_results=1000).assign(src="predictor"))
    message("\n[2/5] Mechanism")
    mech = cached("mechanism", lambda: s2.search_bulk(s2.phrase_query(gen["mechanism_terms"]) + " + " + any_of(gen["mechanism_context"]), max_results=1000).assign(src="mechanism"))
    message("\n[3/5] Opposite of the predictor")
    oppo = cached("opposite", lambda: s2.search_bulk(s2.phrase_query(gen["opposite_terms"]) + " + " + any_of(gen["domain_words"]), max_results=1000).assign(src="opposite"))
    message("\n  Relevance searches on the predictor definition and the mechanism")
    rel_def = cached("definition", lambda: s2.search_keywords(s2.keywords(pdef, drop=outcome_words), "definition", min_hits=40))
    rel_mech = cached("mechanism_text", lambda: s2.search_keywords(s2.keywords(mechanism, drop=outcome_words), "mechanism_text"))
    pool = s2.merge_found(direct, mech, oppo, rel_def, rel_mech)
    pool["abstract"] = pool["abstract"].map(lambda a: a if na(a) else re.sub(r"\s+", " ", str(a).strip()))
    txt = _txt(pool)
    free_only = np.array([all(x in ("definition", "mechanism_text") for x in str(f).split("+")) for f in pool["found_by"]], dtype=bool)
    fields_rx = "|".join(gen["free_text_fields"]) if gen["free_text_fields"] else "$^"
    ok = ~free_only | (grepl(to_rx(gen["domain_words"]), txt) & grepl(fields_rx, [s(f) for f in pool["fields"]]))
    pool = pool[ok].reset_index(drop=True)
    in_step1 = has_name(_txt(pool), names1) if len(pool) else np.array([], dtype=bool)
    n_in_step1 = int(in_step1.sum())
    pool = pool[~in_step1].reset_index(drop=True)
    message(f"  {n_in_step1} studies naming '{outcome}' left to steps 1-3")

    message("\n[4/5] Tagging designs and findings")
    pool = _tag(pool, gen, mechanism)
    message("\n[5/5] Foundational works")
    byc = lambda d: d.sort_values("citations", ascending=False, kind="stable", na_position="last")   # noqa: E731
    seeds_pred = byc(pool[pool["group"] != "mechanism"]).head(100)
    seeds_mech = byc(pool[pool["group"] == "mechanism"]).head(100)

    def foundational(name, ids):
        lists = cache_dir / f"{name}_lists.json"

        def get():
            f = s2.foundational_works(ids, top=30)
            write_json(f.attrs.get("n_lists", 0), lists)
            return f
        d = cached(name, get)
        return d, (read_json(lists) if lists.exists() else 0)
    found_pred, nl_pred = foundational("foundational_predictor", list(seeds_pred["paperId"]))
    found_mech, nl_mech = foundational("foundational_mechanism", list(seeds_mech["paperId"]))
    not_step1 = lambda d: d[~has_name([s(t) for t in d["title"]], names1)] if len(d) else d          # noqa: E731
    found_pred, found_mech = not_step1(found_pred), not_step1(found_mech)
    pool = pool.sort_values("relevance", ascending=False, kind="stable").reset_index(drop=True)
    front = ["title", "year", "citations", "group", "found_by", "design", "null_result", "relevance", "n_markers", "sim_predictor", "sim_mechanism",
             "findings", "authors", "venue", "doi", "fields"]
    pool = pool[[c for c in front if c in pool] + [c for c in pool.columns if c not in front]]
    s2.save_csv(pool, OUT / "all_papers.csv")
    outcome_table = _outcome_table(pool)

    message(f"\n[T/5] Reading the field broadly ({tier} tier: at most {T.TOPIC_MAX[tier]} papers)")
    topic_found = cached("topic", lambda: s2.search_bulk(s2.phrase_query(gen["predictor_terms"]) + " + " + T.TOPIC_WORDS, max_results=2000).assign(found_by="topic"))
    extra = None
    if len(topic_found):
        tt = _txt(topic_found)
        extra = topic_found[~topic_found["paperId"].isin(pool["paperId"]) & has_name(tt, gen["predictor_terms"]) & ~has_name(tt, names1)]
    topic_cands = pd.concat([x for x in [pool, extra] if x is not None], ignore_index=True).drop_duplicates("paperId")
    topic = T.explore_topic(topic_cands, dict(name=predictor, definition=f"{pdef} The researcher's mechanism: {mechanism}", kind="predictor"), OUT, tier)
    t_step["4"] = time.time()

    focus = None
    if focus_step or (OUT / "concept_focus.json").exists():
        message("\n[C/5] Step 5: the predictor at the level of the individual person")
        focus = T.narrow_subject(dict(name=predictor, definition=pdef, kind="predictor",
                                      extra=[f"The researcher's mechanism: {mechanism}", f"The outcome it should change, reviewed separately: {outcome}"],
                                      terms=gen["predictor_terms"]), topic["map"], OUT)
    t_step["5"] = time.time()

    stage_file = OUT / "effects_stage.pkl"
    v = dict(OUT=OUT, tier=tier, pool=pool, gen=gen, predictor=predictor, pdef=pdef, outcome=outcome, focus=focus)
    if coded_step:
        report_effects, eff_result = effects(v)
        stage_file.write_bytes(pickle.dumps(dict(report=report_effects, result=eff_result)))
    elif stage_file.exists():
        st = pickle.loads(stage_file.read_bytes())
        report_effects, eff_result = st["report"], st["result"]
        message("\nStep 6 (effects) not asked for: its report part and result are kept from the last run")
    else:
        report_effects, eff_result = ["# Step 6 EFFECTS — What does the predictor affect?", "", "_Not run yet: `python -m zeus.litreview 6`._"], None
    t_step["6"] = time.time()

    pred, oppo_d, mech_d = (pool[pool["group"] == g] for g in ("predictor", "opposite", "mechanism"))
    exp_d = pool[(pool["group"] != "mechanism") & (pool["design"] == "experiment") & pool["findings"].notna()]
    groups = list(dict.fromkeys(sorted(pool["group"].unique())))
    designs = sorted(pool["design"].unique())
    tab = pool.groupby(["design", "group"]).size()
    design_md = ["| design | " + " | ".join(groups) + " |", "| " + " | ".join(["---"] * (len(groups) + 1)) + " |"]
    design_md += ["| " + d + " | " + " | ".join(str(int(tab.get((d, g), 0))) for g in groups) + " |" for d in designs]
    byr = lambda d: d.sort_values("relevance", ascending=False, kind="stable")      # noqa: E731
    sec = dict(
        closest=byr(pred[pred["abstract"].notna() & (pred["has_predictor_term"] | ((pred["n_markers"] >= 2) & pred["strong_domain"]))]).head(20),
        cited=byc(pred[pred["has_predictor_term"]]).head(15),
        experiments=byr(exp_d[exp_d["has_predictor_term"] | exp_d["has_opposite_term"]]).head(20),
        nulls=byr(pool[(pool["group"] != "mechanism") & pool["null_result"] & (pool["has_predictor_term"] | pool["has_opposite_term"])]).head(10),
        opposite=byc(oppo_d[oppo_d["findings"].notna() & oppo_d["has_opposite_term"]]).head(15),
        mech_cited=byc(mech_d).head(15), mech_review=byc(mech_d[mech_d["review"]]).head(10),
        mech_close=mech_d[mech_d["findings"].notna()].sort_values("sim_mechanism", ascending=False, kind="stable").head(10),
        found_pred=found_pred.head(15), found_mech=found_mech.head(15))
    fnd = lambda d: [s(x) or "NA" for x in d["findings"]]                       # noqa: E731
    dz = lambda d, extra=None: [f"[{g}]" + ("" if extra is None else " " + e) for g, e in zip(d["design"], extra or [""] * len(d))]  # noqa: E731
    report = flat(
        f"# Steps 4 to 6 — Literature review of the predictor: {predictor}", "",
        f"_Generated {dt.date.today()} from Semantic Scholar. {len(pool)} papers: {len(pred)} on the predictor, {len(oppo_d)} on its opposite, {len(mech_d)} on the mechanism._", "",
        "**Mechanism (input):** ", mechanism, "", "_Deciphered by a language model (see generated.json):_", "",
        "**Predictor:** ", predictor, "", "**As conceptualized here:** ", pdef, "",
        "**Searched as the predictor:** ", "; ".join(gen["predictor_terms"]), "", "**Searched as the mechanism:** ", "; ".join(gen["mechanism_terms"]), "",
        "**Searched as the opposite:** ", "; ".join(gen["opposite_terms"]), "",
        "# Step 4 PREDICTOR TOPIC — The literature on the predictor, broadly", "",
        f"_Every approach and level: theoretical, qualitative and quantitative work. Step 5 then narrows to the individual person. This review covers "
        f"effects on any outcome except {outcome}: {n_in_step1} studies naming it were left out here, because steps 1-3 cover them and step 7 links the two._", "",
        T.topic_report(topic["read"], topic["sample"], topic["map"], tier, first=1)["lines"],
        "## 5. Study designs", "_Classified from abstracts by keywords; check before relying on it._", "", design_md, "",
        "## 6. Most-cited studies of the predictor", s2.cite_md(sec["cited"], dz(sec["cited"])), "",
        "## 7. The mechanism", "### Most-cited", s2.cite_md(sec["mech_cited"], dz(sec["mech_cited"])), "",
        "### Reviews and meta-analyses", s2.cite_md(sec["mech_review"]), "",
        "### Closest to the mechanism as described", s2.cite_md(sec["mech_close"], fnd(sec["mech_close"])), "",
        "## 8. Foundational works", f"### Predictor and opposite _(from {nl_pred} reference lists)_",
        s2.cite_md(sec["found_pred"], [f"cited by {n}" for n in sec["found_pred"]["cited_by_n"]] if len(sec["found_pred"]) else None), "",
        f"### Mechanism _(from {nl_mech} reference lists)_",
        s2.cite_md(sec["found_mech"], [f"cited by {n}" for n in sec["found_mech"]["cited_by_n"]] if len(sec["found_mech"]) else None), "",
        "## 9. Growth of the predictor literature", "", "```", s2.year_bars(list(pred["year"]) + list(oppo_d["year"])), "```", "",
        "# Step 5 PREDICTOR CONCEPT — The predictor at the level of the individual person", "",
        ["## 10. The predictor as used in this review", "", "_Not run yet: `python -m zeus.litreview 5`._", ""] if focus is None else T.focus_report(focus, "predictor", 10, pdef),
        "## 11. Studies closest to the predictor as conceptualized",
        "_Ranked by word overlap with the predictor definition and mechanism, boosted for each predictor term mentioned. Finding sentences are quoted from the abstract._", "",
        s2.cite_md(sec["closest"], dz(sec["closest"], fnd(sec["closest"]))), "",
        "## 12. Experimental evidence (predictor and opposite)", "_Experiments give the most direct evidence on effects. Closest to the mechanism first._", "",
        s2.cite_md(sec["experiments"], fnd(sec["experiments"])), "",
        "## 13. What outcomes have been studied",
        "_Words following effect verbs (\"lowers ...\", \"effect on ...\") in the finding sentences of empirical predictor and opposite studies, counted once "
        "per paper: a rough map of what these studies report effects on. Search all_papers.csv for a term to find the papers._", "", outcome_table, "",
        "## 14. Null or negative findings", "_Studies whose abstracts report no effect. Important for judging the theory._", "", s2.cite_md(sec["nulls"], fnd(sec["nulls"])), "",
        "## 15. The opposite of the predictor", s2.cite_md(sec["opposite"], dz(sec["opposite"], fnd(sec["opposite"]))), "", "---",
        "_Caveats for steps 4 and 5: designs, findings and null results in sections 5 and 11-15 are pulled from abstracts by keyword rules, so they",
        "are leads, not coded results. Similarity is word overlap. Semantic Scholar covers books and",
        "non-English work poorly, and the searches are capped at the 1000 most-cited papers each. The map in section 1 rests on abstracts of a sample._", "",
        report_effects)
    (OUT / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    key_ids = list(dict.fromkeys(p for d in sec.values() for p in d["paperId"]))
    s2.save_bibtex(pd.DataFrame(dict(paperId=key_ids)), OUT / "key_papers.bib")
    steps = list(t_step)
    result = dict(step="4-6", created=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), inputs=inp, step1=str(STEP1), generated=gen,
                  minutes={b: round((t_step[b] - t_step[a]) / 60, 1) for a, b in zip(steps, steps[1:])}, n_papers=len(pool),
                  n_left_to_step1=n_in_step1, topic=topic["summary"], focus=focus, effects=eff_result,
                  files=dict(report="report.md", papers="all_papers.csv", bibtex="key_papers.bib"))
    write_json(result, OUT / "result.json")
    message(f"\nSteps 4-6 done. {len(pool)} papers. Report: {OUT / 'report.md'}")
    return result


def _try_terms(gen, terms, subject, outcome, names1, tries=TERM_TRIES):
    from .studies import has_name
    query = lambda x: s2.phrase_query(x) + " + " + any_of(gen["domain_words"])     # noqa: E731
    terms = list(dict.fromkeys(str(t).strip().lower() for t in terms))
    first = list(terms)
    found, off, best = {}, [], dict(terms=[], total=-1)
    for attempt in range(1, tries + 1):
        new = [x for x in terms if x not in found]
        for x in new:
            found[x] = s2.search_titles(query([x]))
        n = lambda xs: [found[x]["total"] for x in xs]          # noqa: E731
        new = [x for x in new if found[x]["total"] > 0]
        if new:
            ans = llm.llm_json(system=LIBRARIAN, effort="medium",
                               prompt=(f"A literature review needs search phrases for this subject.\n\n{subject}\n\nBelow are phrases with the most-cited papers "
                                       "each one finds. List in off_topic the phrases that mostly find papers on something else: another field, another sense "
                                       "of the words, or another kind of actor than the subject is about. Judge by the titles, not by the phrase. A phrase is "
                                       "fine when most of its papers would belong in the review, even if none is an exact match.\n\n"
                                       + "\n".join(f"PHRASE: {x}\n" + "\n".join("  - " + t for t in found[x]["titles"]) for x in new)),
                               schema=obj_schema(dict(off_topic=str_array("Phrases from the list, exactly as given; empty if all are fine"))))
            for x in (str(y).strip().lower() for y in ans.get("off_topic") or []):
                if x in new and x not in off:
                    off.append(x)
        terms = [x for x in terms if found[x]["total"] > 0 and x not in off]
        total = s2.search_count(query(terms)) if terms else 0
        if total > best["total"]:
            best = dict(terms=terms, total=total)
        if total >= MIN_PAPERS or attempt == tries:
            break
        message(f"  the terms match only {total} papers on the subject; asking for more usual ones")
        more = llm.llm_json(system=LIBRARIAN, effort="medium",
                            prompt=(f"A literature review needs search phrases for this subject.\n\n{subject}\n\nThese exact phrases were tried; the usable ones "
                                    f"together match only {total} papers:\n"
                                    + "\n".join(f"- {x} ({'finds papers on other topics' if x in off else str(found[x]['total']) + ' papers'})" for x in found) +
                                    "\n\nGive 10-16 other phrases that published studies actually use in titles and abstracts for this subject, for what it consists "
                                    "of, or for its close variants: established names of constructs and behaviors, 2 words where possible, 3 at most, lowercase. "
                                    f"They must still be about this subject. Do not use the words of this outcome, which is reviewed separately: {outcome}."),
                            schema=obj_schema(dict(terms=str_array("Exact search phrases studies use for the subject")))).get("terms") or []
        more = [x for x in dict.fromkeys(str(y).strip().lower() for y in more) if x and x not in found]
        more = [x for x in more if not has_name(x, names1)]
        if not more:
            break
        terms = terms + more
    if off:
        message("  left out, they find other topics: " + "; ".join(off))
    if not best["terms"]:
        return first
    message("  terms: " + "; ".join(best["terms"]))
    return best["terms"]


_DESIGNS = [("meta-analysis", r"meta-analy"), ("review", r"systematic review|literature review|\breview of"),
            ("experiment", r"experiment|randomi[sz]|vignette|conjoint|manipulat|treatment group|field trial"),
            ("panel", r"panel data|panel study|longitudinal|waves"),
            ("text/content", r"content analysis|text analysis|tweets|twitter|speeches|transcripts|floor debate|news coverage|machine learning"),
            ("survey", r"survey|respondents|questionnaire|cross-sectional"), ("qualitative", r"interview|ethnograph|qualitative|case study"),
            ("theory", r"theor|framework|conceptual|essay")]
_FIND = re.compile(r"\b(we find|we found|find that|found that|finds that|show that|shows that|showed|reveal|results|suggest|indicate|demonstrate|"
                   r"evidence that|increase|decrease|reduc|improv|lower|higher|no effect|null|did not|does not|fail|boost|undermin|associated with|lead to|leads to)", re.I)
_NOT_FIND = re.compile(r"^(this|the present|in this) (paper|article|study) (examines|explores|investigates)", re.I)
_NULL = re.compile(r"no (significant |detectable |discernible )?effect|null (effect|result|finding)|did not (affect|change|reduce|increase|influence)|"
                   r"does not (affect|change|reduce|increase)|fail(s|ed)? to (affect|change|reduce|find)|no evidence", re.I)


def finding_sents(a):
    if na(a):
        return None
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z])", str(a))
    out = [x for x in sents if _FIND.search(x) and not _NOT_FIND.search(x)]
    return " ".join(out[:2]) if out else None


def _tag(pool: pd.DataFrame, gen, mechanism) -> pd.DataFrame:
    txt = _txt(pool)
    pool["design"] = [next((d for d, rx in _DESIGNS if re.search(rx, t, re.I)), "unclear") for t in txt]
    pool["findings"] = [finding_sents(a) for a in pool["abstract"]]
    pool["null_result"] = [bool(_NULL.search(f)) if f else False for f in pool["findings"]]
    mrx = re.compile(to_rx(gen["predictor_terms"] + gen["predictor_markers"]), re.I)
    pool["n_markers"] = [len({m.group(0).lower() for m in mrx.finditer(t)}) for t in txt]
    pool["has_predictor_term"] = grepl(to_rx([t + "*" for t in gen["predictor_terms"]]), txt) if gen["predictor_terms"] else False
    pool["has_opposite_term"] = grepl(to_rx([t + "*" for t in gen["opposite_terms"]]), txt) if gen["opposite_terms"] else False
    pool["strong_domain"] = grepl(to_rx(gen["domain_words"]), txt) if gen["domain_words"] else False
    pool["sim_predictor"] = np.round(s2.text_similarity(gen["predictor_definition"], txt), 3)
    pool["sim_mechanism"] = np.round(s2.text_similarity(mechanism, txt), 3)
    pool["group"] = ["predictor" if set(f.split("+")) & {"predictor", "definition", "mechanism_text"} else "opposite" if "opposite" in f.split("+")
                     else "mechanism" for f in pool["found_by"].astype(str)]
    pool["review"] = pool["design"].isin(["review", "meta-analysis"])
    pool["relevance"] = np.round(pool["sim_predictor"] + pool["sim_mechanism"] + 0.05 * np.minimum(pool["n_markers"], 4), 3)
    return pool


_VERBS = (r"(?:increas|decreas|reduc|lower|rais|improv|undermin|eroded?|erod|boost|harm|damag|heighten|weaken|strengthen|diminish|foster|predict|"
          r"affect|influenc|shap|driv|fuel|exacerbat|mitigat|alleviat|depress|enhanc|amplif|polariz)\w*")
_FILLER = set("""the a an their its both levels level of in on more less this these that such subsequent overall not only also perceived significantly
substantially strongly respondents individuals people citizens voters associated increased decreased parties exposure polarized online political whether
how what them those toward towards""".split())


def extract_outcomes(sent):
    if not sent:
        return []
    bad = _FILLER | s2.STOP_WORDS
    out = []
    for m in re.finditer(rf"(?i)(?:{_VERBS}|effects? (?:on|of)|impact on)\s+((?:[a-z-]+\s+){{0,4}}[a-z-]+)", sent):
        w = m.group(0).lower().split()[1:]
        w = [x for x in w if x not in ("on", "of")]
        while w and w[0] in bad:
            w = w[1:]
        w = w[:2]
        if len(w) == 2 and w[1] in bad | {"and", "but", "by", "among", "for", "when", "with", "than"}:
            w = w[:1]
        if w and len(w[0]) >= 4:
            x = " ".join(w)
            if x not in out:
                out.append(x)
    return out


def _outcome_table(pool):
    d = pool[(pool["group"] != "mechanism") & (pool["design"] != "theory")]
    c = pd.Series([o for f in d["findings"] for o in extract_outcomes(f)], dtype="object").value_counts()
    c = c[c >= 2].head(40)
    if not len(c):
        return "_Not enough finding sentences._"
    return ["| outcome | papers |", "|---|---|"] + [f"| {k} | {v} |" for k, v in c.items()]


# ---------------------------------------------------------------- step 6
def effects(v: dict):
    OUT, tier, pool, gen, predictor, pdef, outcome, focus = (v[k] for k in ("OUT", "tier", "pool", "gen", "predictor", "pdef", "outcome", "focus"))
    message("\n[P1/6] Selecting studies of the predictor and its opposite")
    eff_path = OUT / "effects_coded.json"
    old_ids = list((read_json(eff_path).get("coded") or {}).keys()) if eff_path.exists() else []
    named = (pool["group"] != "mechanism") & (pool["has_predictor_term"] | pool["has_opposite_term"] | ((pool["n_markers"] >= 2) & pool["strong_domain"]))
    meant = (pool["group"] != "mechanism") & ~named & pool["found_by"].astype(str).str.contains("definition", regex=False)
    rk = pool.loc[meant, "sim_predictor"].rank(ascending=False, method="first")
    meant.loc[rk[rk > BY_MEANING].index] = False
    n_meant = int(meant.sum())
    sel = C.select_studies(pool[named | meant], tier, old_ids, rank=dict(zip(pool["paperId"], pool["relevance"])))
    cands = sel["studies"]
    message(f"  {sel['n_mention']} studies mention either or were found by the predictor's definition ({n_meant} of the candidates) and have an abstract "
            f"({sel['n_merged']} repeated records merged; {sel['n_no_abstract']} without an abstract left out)")
    message(f"  coding {len(cands)} of them: {sel['shares_txt']}")
    message(f"\n[P2/6] Coding the studies with the language model ({llm.model_name()}, {llm.ep().parallel} requests at a time)")
    if len(cands):
        llm.health_check()
    schema = obj_schema(dict(papers=dict(type="array", items=obj_schema(dict(
        paperId=dict(type="string"),
        role=C.enum("tests_effects", "outcome_only", "descriptive_or_measurement", "not_empirical", "not_about_predictor"),
        effects=dict(type="array", items=obj_schema(dict(
            predictor_as_studied=C.str_f("What the study varied or measured as the predictor or its opposite, as it defines it; at most 15 words"),
            tested=dict(type="string", enum=["predictor", "opposite", "variant"],
                        description="predictor: what the definition describes. opposite: its reverse or absence, so that MORE of predictor_as_studied means "
                                    "LESS of the predictor. variant: something of the same kind that the definition does not describe"),
            outcome_as_studied=C.str_f("What was affected, as the study measures it; at most 15 words"),
            finding=C.str_f("The effect of predictor_as_studied on outcome_as_studied, at most 25 words; only what the text supports"),
            outcome=C.str_f("A short general label for what was affected, 1-5 words, lowercase, e.g. 'trust in parliament'"),
            evidence=C.EVIDENCE_FIELD,
            result=dict(type="string", enum=C.RESULTS, description="What MORE of predictor_as_studied does to the outcome as labelled: increases = more of it")))),
        design=C.DESIGN_FIELD, context=C.CONTEXT_FIELD, future_directions=C.DIRECTIONS_FIELD)))))
    instructions = (
        f"The predictor: {predictor}.\nDefinition: {pdef}\n" + T.focus_lines(focus, "predictor")
        + ("A study of one of the neighbours listed is a study of a variant: tested = 'variant'.\n" if focus else "")
        + "Phrases that were searched to find studies of its opposite (they also find other things, so they say nothing about a single study): "
        + ", ".join(gen["opposite_terms"]) + ".\n\n"
        "For each study, set role: 'tests_effects' if it reports an effect or association of the predictor, a close variant of it, or its opposite or "
        "absence, on anything else. A close variant is the same kind of thing in a broader or neighbouring form; a study of something else, however "
        "similar its topic, is 'not_about_predictor'; 'outcome_only' if the predictor is only explained by other things; 'not_about_predictor' if neither "
        "the predictor nor its opposite, in the sense of the definition, is studied; otherwise one of the remaining labels.\n"
        "For 'tests_effects' studies, list in effects EVERY outcome the study reports for the predictor or its opposite, one entry each. Never list effects "
        "of other predictors, or what affects the predictor. For other roles, effects is empty.\n"
        "Write predictor_as_studied, outcome_as_studied and finding first, then choose the labels so that they agree with what you wrote. Be brief: short "
        "phrases, no repetition of the abstract. evidence is 'causal' only when the design identifies a causal effect (random assignment, or a natural or "
        "quasi-experiment such as a discontinuity, difference-in-differences or instrument); panel or other observational data are 'correlational'. result "
        "is what more of predictor_as_studied does to the outcome, as the study reports it: do not turn it round when tested is 'opposite'. Set tested to "
        "'opposite' only when the study varies or measures the reverse or the absence of the predictor itself; when it studies a close variant, set "
        "'variant', never 'opposite'. Decide this from what the study did, not from the phrase that found it: another form, framing or example of the same "
        "kind of thing is a variant, however different it looks. 'null' only if the text reports no effect or association.")
    spec = dict(version=EFFECTS_VERSION, instructions=instructions,
                label_rule=("\noutcome must name what was affected, so that it makes sense on its own ('trust in politicians', not 'trust scores', "
                            "'attitudes', 'effect' or 'outcome'). When the text says an effect was tested but not what was found, result is 'not reported', not 'null'."),
                schema=schema, fields=STEP2_FIELDS, batch=5, path=eff_path, path_ft=OUT / "effects_coded_fulltext.json", parts_dir=OUT / "coding_parts",
                note="The language model's coding of each study on the predictor or its opposite (each effect tested), with the model that made it. Reused "
                     "per paper until 'based_on' changes. 'problems': checks the first answer failed (asked again once).",
                note_ft="Like effects_coded.json, but coded from the full text (slow tier). Used instead of the abstract's coding.")
    res = C.code_abstracts(spec, cands, tier)
    coded, cands, eff_selected = res["coded"], res["studies"], res["n_selected"]
    if tier != "fast":
        message("\n[P2b/6] Full texts")
    res = C.code_fulltexts(spec, cands, coded, tier)
    coded, eff_ft, eff_n_ft = res["coded"], res["ft"], res["n_ft"]
    papers = C.relevant_studies(spec, cands, coded)
    eff = pd.DataFrame([dict(paperId=coded[p]["paperId"], outcome=str(e.get("outcome") or "").strip().lower(), outcome_as_studied=e.get("outcome_as_studied"),
                             predictor_as_studied=e.get("predictor_as_studied"), tested=e.get("tested"), finding=e.get("finding"), evidence=e.get("evidence"),
                             result=e.get("result")) for p in papers["paperId"] for e in coded[p].get("effects") or []],
                       columns=["paperId", "outcome", "outcome_as_studied", "predictor_as_studied", "tested", "finding", "evidence", "result"])
    message(f"  {len(papers)} studies test effects of the predictor or its opposite; {len(eff)} findings on {eff['outcome'].nunique()} distinct outcomes")
    message("\n[P3/6] Sorting the outcomes")
    labels = eff.groupby("outcome", sort=True).agg(as_studied=("outcome_as_studied", "first"),
                                                   studies=("paperId", lambda x: list(dict.fromkeys(x)))).reset_index().rename(columns={"outcome": "label"})
    labels["text"] = [f"{l}: {s(a)[:120]}" for l, a in zip(labels["label"], labels["as_studied"])]
    out_cl = C.sort_labels(labels, eff["outcome"].value_counts().to_dict(), OUT / "outcome_clusters.json", OUT / "cluster_parts",
                           dict(version=EFFECTS_VERSION, codebook_version=CB.CODEBOOK_VERSION, predictor=predictor, definition=pdef, labels=list(labels["text"])),
                           predictor, pdef, [predictor],
                           note="The codebook (clusters) and each measured outcome's place in it (assignments), by a language model. You may edit 'generated' "
                                "(names, descriptions, each outcome's cluster and polarity); it is reused until 'based_on' changes.", frame=CB.OUTCOMES)
    out_asg, out_desc = C.sorted_assignments(out_cl), C.sorted_clusters(out_cl)
    eff = eff.merge(out_asg, left_on="outcome", right_on="label", how="left").drop(columns="label")
    eff["cluster"] = eff["cluster"].fillna(C.NO_FIT)
    opp = eff["tested"].fillna("").eq("opposite")
    rev = eff["polarity"].fillna("").eq("reversed")
    eff["cluster_result"] = C.flip_result(list(eff["result"]), list(opp ^ rev))
    shown = []
    for r, c, o, t in zip(eff["result"], eff["cluster_result"], opp, eff["tested"]):
        x = r if r == c else (f"{r} (opposite of the predictor tested, so counted as: {c})" if o else f"{r} (opposite of the outcome, so counted as: {c})")
        shown.append(x + " [variant of the predictor]" if t == "variant" else x)
    eff["result_shown"] = shown
    eff["causal"] = eff["evidence"].fillna("").str.startswith("causal")
    message("\n[P4/6] Judging the evidence per outcome")
    ev = C.judge_evidence(eff, out_desc)
    out_clusters = ev["clusters"]
    s2.save_csv(out_clusters, OUT / "outcome_clusters.csv")
    papers = papers.sort_values("citations", ascending=False, kind="stable", na_position="last").reset_index(drop=True)
    papers["key"] = [f"P{i + 1}" for i in range(len(papers))]
    eff = eff.merge(papers[["paperId", "key", "title", "year", "authors", "venue", "citations", "doi"]], on="paperId", how="left")
    s2.save_csv(eff, OUT / "effect_findings.csv")
    message(f"\n[P5/6] Future directions ({tier} tier)")
    papers = papers.merge(eff_ft, on="paperId", how="left")
    for c in ("ft_source", "ft_path"):
        if c not in papers:
            papers[c] = None
    res = C.read_directions(papers, coded, tier, OUT / "future_directions.json", dict(version=EFFECTS_VERSION, predictor=predictor), predictor)
    dirs, src = res["directions"], res["sources"]
    themes = C.write_themes(dirs, OUT / "directions_themes.json", EFFECTS_VERSION, predictor)
    message("\n[P6/6] Writing the discussion")
    out_lines = C.cluster_lines(out_clusters, "OUTCOME")
    ex_lines = C.example_lines(eff.assign(what=[f"{s(a) or 'NA'} -> {s(b) or 'NA'}" for a, b in zip(eff["predictor_as_studied"], eff["outcome_as_studied"])]))
    if not len(eff):
        syn = dict(discussion_markdown="_No study with a coded effect was found, so there is nothing to discuss._")
    else:
        try:
            syn = llm.generate_cached(
                OUT / "effects_synthesis.json", based_on=dict(version=EFFECTS_VERSION, outcomes=out_lines, examples=ex_lines),
                system="You are a senior social scientist writing the literature section of a research proposal. Be precise, critical and concise.", effort="high",
                prompt=(f"What does {predictor} affect? Definition: {pdef}\n\nOutcomes, by family, with the coded evidence. Counts read as the effect of MORE of "
                        "the predictor: results for its opposite were turned round. 'ungrouped' outcomes have nothing in common: do not treat them as one outcome. "
                        "Verdicts are computed by rule: confident = at least 70% of studies find the same direction and at most 10% the opposite; mostly null = at "
                        f"least half find no effect.\n{out_lines}\n\nExample findings (keys in brackets):\n{ex_lines}\n\n"
                        "Write a discussion in Markdown, citing studies only by their keys, e.g. [P12]. Use only what is listed; do not add studies from memory. "
                        f"Studies that explain {outcome} are reviewed elsewhere and left out here: do not call that outcome a gap. Sections (### headings):\n"
                        "1. Overview: which outcomes have been studied, and how much.\n"
                        "2. Causal evidence: which effects have experimental or quasi-experimental support, and for which the evidence is only correlational.\n"
                        "3. Confident findings.\n4. Mixed and null findings: what the disagreement seems to depend on, where the findings suggest it.\n"
                        "5. The predictor and its opposite: whether the evidence comes from the predictor itself or from its opposite, and whether the two mirror each other.\n"
                        "6. Gaps: outcomes that are rarely tested, tested only correlationally, or only in few contexts."),
                schema=obj_schema(dict(discussion_markdown=dict(type="string"))))
        except Exception as e:              # noqa: BLE001
            syn = dict(discussion_markdown=f"_The discussion could not be written ({e}). Run step 6 again to retry; everything else is reused._")
    q = (out_cl or {}).get("quality")
    out_none = list(out_asg.loc[out_asg["cluster"] == C.NO_FIT, "label"])
    tables = lambda causal: C.findings_md(eff, out_clusters, causal, {"Predictor as studied": "predictor_as_studied", "Outcome as studied": "outcome_as_studied"},  # noqa: E731
                                          "effect_findings.csv")
    tier_txt = dict(fast="abstracts only", middle="abstracts + full texts and passages available in the databases for the future directions",
                    slow="abstracts + studies coded again from database full texts and open-access PDFs")[tier]
    n_opp, n_var = int((eff["tested"] == "opposite").sum()), int((eff["tested"] == "variant").sum())
    qline = ""
    if q:
        qline = (f" _{q['ungrouped']} of {q['predictors']} measured outcomes fit none and are left out of the verdicts. A second sorting of a sample, from the "
                 f"definitions alone, agreed for {100 * (q['first_agreement'] or 0):.0f}%"
                 + (f"; {q['redefined']} unclear outcomes were then redefined or dissolved, after which it agreed for {100 * (q['agreement'] or 0):.0f}%" if q["redefined"] > 0 else "")
                 + "._")
    n_prob = sum(1 for i in cands["paperId"] if (coded.get(i) or {}).get("problems"))
    report = flat(
        "# Step 6 EFFECTS — What does the predictor affect?", "", f"_Tier: **{tier}** ({tier_txt}). Run with --tier fast, middle or slow._", "",
        f"_{len(cands)} of the {sel['n_mention']} studies that mention the predictor or its opposite, or that a search on its definition found ({n_meant} of them; "
        f"the model says which are about the predictor), were coded by a language model from their abstracts{f' ({eff_n_ft} of them from the full text)' if eff_n_ft else ''}; "
        f"{len(papers)} test effects of either, with {len(eff)} findings ({n_opp} on the opposite, {n_var} on a variant of the predictor, marked in the tables) on "
        f"{eff['outcome'].nunique()} distinct outcomes, sorted into {int((out_clusters['cluster'] != C.NO_FIT).sum())}. Studies naming {outcome} are left to steps 3 and 7._", "",
        f"_Selection: {sel['shares_txt']}" + (f"; the {eff_selected}-study selection was cut to {len(cands)} by the time budget or skipped answers" if len(cands) < eff_selected else "")
        + ". " + ("Within each type the most cited come first. The shares are fixed, so the mix of designs below says nothing about the field. " if eff_selected < sel["n_mention"] else "")
        + f"{sel['n_merged']} repeated records were merged; {sel['n_no_abstract']} studies without an abstract could not be coded._", "",
        [f"_Coded by: {C.models_txt([coded[i] for i in cands['paperId'] if i in coded])}. {n_prob} codings failed the consistency checks and were redone or corrected._", ""] if len(cands) else None,
        "## 16. Outcomes", "",
        f"_Outcomes sorted by {(out_cl or {}).get('method') or 'a language model'}: families in capitals, specific outcomes below them. See outcome_clusters.json (editable)._" + qline, "",
        "_Verdicts per outcome, from one result per study: **confident** = at least 70% of studies find the same direction and at most 10% the opposite; **mostly "
        "null** = at least half find no effect; **mixed** = anything else; fewer than 3 studies = too few. Rules, not the model, set the verdicts; read the findings before relying on them._", "",
        f"_↑ = more of the predictor ({predictor}) goes with more of the outcome; ↓ = with less. Studies of its opposite are turned round: if leaders' hostility lowers trust, that counts as ↑ for trust._", "",
        C.clusters_md(out_clusters, ev["family_n"], "Outcome", "_No studies of effects found._"), "",
        "### Codebook", "", C.codebook_md(out_clusters, out_desc), "",
        ["### Outcomes that fit none", "", "; ".join(out_none) + ".", ""] if out_none else None,
        "## 17. Confident, mixed and mostly null effects", "", "### Confident", C.highlight_md(out_clusters, "^confident"), "",
        "### Mixed", C.highlight_md(out_clusters, "^mixed"), "", "### Mostly null", C.highlight_md(out_clusters, "^mostly null"), "",
        "## 18. Discussion", "_Written by a language model from the coded findings. Check claims against the studies before using them._", "", syn.get("discussion_markdown", ""), "",
        "## 19. Causal evidence (randomized and quasi-experimental)", "", tables(True), "",
        "## 20. Correlational evidence", "", tables(False), "",
        "## 21. Future directions suggested by the authors",
        f"_{tier.title()} tier. Directions extracted by a language model from {sum(x.startswith('full text') for x in src)} full texts, full-text passages of "
        f"{src.count('full-text passages')} papers and {src.count('abstract')} abstracts; {src.count('none')} studies had none. Limitations the authors acknowledge are in future_directions.json._", "",
        C.themes_md(themes), "", "## 22. References for step 6", "", C.refs_md(papers[papers["key"].isin(set(eff["key"]) | set(dirs["key"]))]), "")
    result = dict(tier=tier, n_coded=len(cands), n_testing=len(papers), n_findings=len(eff), n_opposite=n_opp, n_variant=n_var,
                  n_full_texts=sum(x.startswith("full text") for x in src), n_coded_fulltext=eff_n_ft,
                  clusters=out_clusters[["family", "cluster", "description", "studies", "verdict", "verdict_causal"]].to_dict("records"),
                  files={k: x for k, x in dict(findings="effect_findings.csv", clusters="outcome_clusters.csv", coded="effects_coded.json",
                                               coded_fulltext="effects_coded_fulltext.json" if eff_n_ft else None,
                                               future_directions="future_directions.json" if (OUT / "future_directions.json").exists() else None).items() if x})
    return report, result
