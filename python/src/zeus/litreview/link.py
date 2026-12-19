"""STEP 7 LINK: studies of the relationship between the predictor (step 6) and the outcome concept (step 3).
Port of R/step7_link.R.

    a) Has anyone tested this relationship, or adjacent ones? With attention to differences in how the
       predictor and the outcome are conceptualized.
    b) Causal-inference and experimental studies of the relationship, in detail.
    c) A discussion of similarities and differences in conceptualization, approach and design.

Step 3 has already collected every study naming the concept and coded the ones that explain it. Step 7 does
not search for or code those again: it picks the ones closest to the predictor and only compares them with
the researcher's conceptualization. Its own searches cover what step 3 cannot: adjacent outcomes and
passages inside full texts.

Tiers: fast (at most 150 candidates, 100 from step 3), middle (500, 350; relevant ones read again in
shortened full texts), slow (all; + open-access PDFs, one study per request).

Input: <output>/outcome/result.json and <output>/predictor/result.json. Output: <output>/link/ with the same
files as the R version (generated.json, coded_papers.json, compared_papers.json, synthesis.json,
searches.csv, search_meta.json, candidates.csv, coded_studies.csv, report.md, key_papers.bib, result.json).
"""
from __future__ import annotations

import datetime as dt
import json
import math
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import fulltext as FT, llm, s2
from .cache import same_json
from .clustering import embed_texts
from .coding import flat, md_cell, read_json, write_json
from .llm import obj_schema, str_array
from .studies import dedupe_studies, has_name
from .util import env, message, mock, na, offline, s

MAX_CODE = dict(fast=150, middle=500, slow=math.inf)
MAX_STEP1 = dict(fast=100, middle=350, slow=math.inf)
MAX_UNCODED = 100
FT_CHARS = dict(fast=0, middle=8000, slow=40000)
BATCH_N = 5
CODING_VERSION = 2
SEARCH_VERSION = 2

RELEVANCE = ["direct", "direct_opposite", "adjacent_outcome", "adjacent_predictor", "mechanism_only", "not_relevant"]
REL_ORDER = RELEVANCE[:-1]
RELEVANCE_DESC = " ".join([
    "direct: tests the effect of the predictor (as conceptualized here, or a close variant) on the outcome;",
    "direct_opposite: tests the effect of the predictor's opposite or absence on the outcome;",
    "adjacent_outcome: the predictor (or its opposite) on a neighbouring outcome;",
    "adjacent_predictor: a neighbouring predictor on the outcome;",
    "mechanism_only: tests the mechanism's pathway with the outcome but not via this predictor;",
    "not_relevant: none of these."])
MATCH = ["same", "close", "different", "none"]
LAB = dict(direct="Direct tests (predictor → outcome)", direct_opposite="Opposite of the predictor → outcome",
           adjacent_outcome="Predictor → adjacent outcome", adjacent_predictor="Adjacent predictor → outcome",
           mechanism_only="Mechanism → outcome (not via this predictor)")
EVIDENCE_TO_ID = {"causal: randomized": "randomized", "causal: quasi-experimental": "quasi-experimental",
                  "correlational: longitudinal": "observational", "correlational: cross-sectional": "observational"}
RESULT_TO_DIR = {"increases": "increases outcome", "decreases": "reduces outcome", "null": "null",
                 "mixed/conditional": "mixed/conditional"}
CAUSAL = ("randomized", "quasi-experimental")
EXPERIMENTAL = ("survey experiment", "lab experiment", "field experiment")
EFFECT_WORDS = re.compile(r"\b(reduc|decreas|lower|increas|rais|improv|weaken|strengthen|diminish|boost|mitigat)\w*", re.I)
NULL_WORDS = re.compile(r"\bno (significant |detectable )?(effect|evidence|difference)|did not|does not|fail|null|unaffected", re.I)

LINK_SCHEMA = obj_schema(dict(papers=dict(type="array", items=obj_schema(dict(
    paperId=dict(type="string"),
    outcome_as_studied=dict(type="string", description="How the study measures the outcome; empty if not stated"),
    finding_no=dict(type="integer", description="Number of the listed finding closest to the researcher's predictor; 0 if none is related"),
    note=dict(type="string", description="Main difference from the researcher's conceptualization, one sentence"),
    predictor_match=dict(type="string", enum=MATCH),
    outcome_match=dict(type="string", enum=MATCH),
    relevance=dict(type="string", enum=RELEVANCE, description=RELEVANCE_DESC))))))

# Field order matters: the model writes the descriptive fields first and only then sets the labels. Bump
# CODING_VERSION whenever the schema or instructions change, so cached codings are redone.
CODE_SCHEMA = obj_schema(dict(papers=dict(type="array", items=obj_schema(dict(
    paperId=dict(type="string"),
    predictor_as_studied=dict(type="string", description="How the study conceptualizes/operationalizes its predictor or treatment; empty if none"),
    outcome_as_studied=dict(type="string", description="How the study conceptualizes/measures its outcome; empty if none"),
    key_finding=dict(type="string", description="One sentence; only what the text supports"),
    context=dict(type="string", description="Country, population, sample, period, if stated"),
    note=dict(type="string", description="Main difference from the researcher's conceptualization, or caveats"),
    relevance=dict(type="string", enum=RELEVANCE, description=RELEVANCE_DESC),
    predictor_match=dict(type="string", enum=MATCH,
                         description="How predictor_as_studied compares with the researcher's predictor; none only if the study has no such predictor"),
    outcome_match=dict(type="string", enum=MATCH,
                       description="How outcome_as_studied compares with the researcher's outcome; none only if the study has no such outcome"),
    design=dict(type="string", enum=["survey experiment", "lab experiment", "field experiment", "natural experiment", "quasi-experiment",
                                     "panel/longitudinal", "cross-sectional observational", "text/content analysis", "qualitative",
                                     "review/meta-analysis", "theory", "unclear"]),
    causal_identification=dict(type="string", enum=["randomized", "quasi-experimental", "observational with controls", "descriptive", "none/unclear"],
                               description="randomized for any study that randomly assigns a treatment (including survey, lab and field experiments)"),
    direction=dict(type="string", enum=["reduces outcome", "increases outcome", "null", "mixed/conditional", "not reported", "not applicable"],
                   description="The direction of the effect stated in key_finding; null only if the text reports no effect"))))))

CODING_INSTRUCTIONS = " ".join([
    "For each study, first write predictor_as_studied, outcome_as_studied, key_finding, context and note,",
    "then choose every label so that it agrees with what you wrote: direction must match key_finding,",
    "the match labels must match predictor_as_studied and outcome_as_studied as compared with the",
    "researcher's conceptualization, and an experiment that randomly assigns a treatment is 'randomized'."])

CODED_COLS = ["paperId", "predictor_as_studied", "outcome_as_studied", "key_finding", "context", "note", "relevance",
              "predictor_match", "outcome_match", "design", "causal_identification", "direction"]


def to_rx(w) -> str:
    return r"\b(" + "|".join(x.replace("*", r"\w*") for x in w) + r")\b"


def coding_flags(d: pd.DataFrame) -> list[str]:
    """Labels that disagree with the model's own text."""
    out = []
    for r in d.itertuples(index=False):
        f, kf = [], s(getattr(r, "key_finding", ""))
        dir_, des, ci = s(r.direction), s(r.design), s(r.causal_identification)
        if dir_ in ("null", "not reported") and EFFECT_WORDS.search(kf) and not NULL_WORDS.search(kf):
            f.append("direction says no effect but the finding describes one")
        if dir_ in ("reduces outcome", "increases outcome") and NULL_WORDS.search(kf) and not EFFECT_WORDS.search(kf):
            f.append("direction says an effect but the finding says none")
        if des in EXPERIMENTAL and ci != "randomized":
            f.append("experiment not labelled randomized")
        if s(r.relevance) in ("direct", "direct_opposite") and ("none" in (s(r.predictor_match), s(r.outcome_match))):
            f.append("direct test but a match label is 'none'")
        out.append("; ".join(f))
    return out


def _as_chr(d: pd.DataFrame) -> pd.DataFrame:
    return d.astype(object).where(d.notna(), None)


def _read_csv(path) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str, keep_default_na=True)


def _num(x):
    return pd.to_numeric(x, errors="coerce")


def _cite_short(d: pd.DataFrame) -> list[str]:
    return [f"{re.sub(';.*', ' et al.', s(a))} ({'n.d.' if na(y) else int(float(y))})" for a, y in zip(d["authors"], d["year"])]


def run(output_root, tier="fast") -> dict:
    t0 = time.time()
    ROOT = Path(output_root)
    STEP1, STEP2 = ROOT / "outcome" / "result.json", ROOT / "predictor" / "result.json"
    OUT = ROOT / "link"
    OUT.mkdir(parents=True, exist_ok=True)
    for f in (STEP1, STEP2):
        if not f.exists():
            raise RuntimeError(f"Run the earlier steps first: {f} not found")
    max_code, max_step1, ft_chars = MAX_CODE[tier], MAX_STEP1[tier], FT_CHARS[tier]
    r1, r2 = read_json(STEP1), read_json(STEP2)
    g2 = r2["generated"]
    if not r1.get("explanations") or not r2.get("effects"):
        missing = [n for n, x in (("explanations", r1.get("explanations")), ("effects", r2.get("effects"))) if not x]
        raise RuntimeError(f"Step 7 needs steps 3 and 6 ({', '.join(missing)} missing): run them first.")
    outcome = r1["inputs"]["concept"]
    outcome_def = r1["inputs"]["definition"]
    item = r1["inputs"]["survey_item"]
    item_txt = f"{item['question']} (" + "; ".join(f"{o['label']} = {o['score']}" for o in item["response_options"]) + ")"
    outcome_names = r1["names_all"]
    mechanism = r2["inputs"]["mechanism"]

    yardstick = (f"OUTCOME: {outcome} (also called: {', '.join(n for n in outcome_names if n != outcome)})\n"
                 f"  Definition: {outcome_def}\n  Measured with the survey item: {item_txt}\n"
                 f"PREDICTOR: {g2['predictor']}\n  Definition: {g2['predictor_definition']}\n"
                 f"MECHANISM linking them: {mechanism}")

    # ---- 0. Generated: terms for adjacent outcomes and full-text queries
    message("\n[0/6] Generating link search terms")
    gen = llm.generate_cached(
        OUT / "generated.json",
        based_on=dict(outcome_names=outcome_names, outcome_definition=outcome_def, survey_item=item["question"], predictor=g2["predictor"],
                      predictor_definition=g2["predictor_definition"], mechanism=mechanism),
        system="You are an expert research librarian and methodologist in the social and behavioral sciences.",
        prompt=("A researcher wants every study that tested whether the predictor below affects the outcome below, and studies of adjacent "
                f"relationships.\n\n{yardstick}\n\nFields:\n"
                "- adjacent_outcome_terms: 10-16 exact search phrases (2-4 words, lowercase) for outcomes that are close to the outcome but "
                "conceptualized differently (e.g. other components, measures or neighbouring constructs of it). Do not repeat the outcome's own names.\n"
                "- snippet_queries: 8-12 natural-language queries (6-14 words) to search the FULL TEXT of papers for passages that test or "
                "discuss the effect of the predictor (or its opposite, or the mechanism) on the outcome. Vary the wording: different names for "
                "the predictor and the outcome, and different designs (experiment, panel, natural experiment)."),
        schema=obj_schema(dict(adjacent_outcome_terms=str_array("Exact search phrases for adjacent outcomes"),
                               snippet_queries=str_array("Natural-language full-text queries"))))

    # ---- 1. Own searches, reused from searches.csv while the terms are unchanged
    pred_side = list(dict.fromkeys(list(g2.get("predictor_terms") or []) + list(g2.get("opposite_terms") or [])))
    search_basis = dict(search_version=SEARCH_VERSION, predictor_terms=pred_side, adjacent=gen["adjacent_outcome_terms"],
                        snippet_queries=gen["snippet_queries"])
    meta_path, own_path = OUT / "search_meta.json", OUT / "searches.csv"
    if meta_path.exists() and own_path.exists() and same_json(read_json(meta_path).get("based_on"), search_basis):
        message(f"\n[1/6] Reusing the searches in {own_path} (delete {meta_path} to search again)")
        own = _read_csv(own_path)
    else:
        message("\n[1/6] Searching: predictor with adjacent outcomes; full-text passages")
        adj = s2.search_bulk(f"{s2.phrase_query(pred_side)} + {s2.phrase_query(gen['adjacent_outcome_terms'])}", max_results=500)
        adj["src"] = "adj_outcome"
        snips = []
        for q in gen["snippet_queries"]:      # the snippet endpoint is rate-limited more strictly
            if not (offline() or mock()):
                time.sleep(3)
            try:
                snips.append(s2.search_snippets(q, limit=20))
            except Exception as e:      # noqa: BLE001
                message(f"  skipped snippet query ({e}): {q}")
        snips = pd.concat(snips, ignore_index=True) if snips else pd.DataFrame(columns=["corpusId", "snippet", "score"])
        snips = snips[snips["corpusId"].notna() & (snips["corpusId"].astype(str) != "None")]
        snip_papers, snip_by_paper = s2.empty(), pd.DataFrame(columns=["paperId", "snippets"])
        if len(snips):
            cids = ["CorpusId:" + c for c in dict.fromkeys(snips["corpusId"].astype(str))]
            snip_papers = s2.get_papers(cids)
            snip_papers["src"] = "fulltext"
            ids = s2.get_papers(cids, fields="corpusId", raw=True)
            cmap = pd.DataFrame([dict(paperId=(x or {}).get("paperId"), corpusId=str((x or {}).get("corpusId"))) for x in ids])
            if len(cmap):
                j = snips.merge(cmap, on="corpusId").dropna(subset=["paperId"]).sort_values("score", ascending=False)
                snip_by_paper = (j.groupby("paperId", sort=False)["snippet"]
                                 .agg(lambda x: " … ".join(list(dict.fromkeys(x))[:2])).rename("snippets").reset_index())
        own = s2.merge_found(adj, snip_papers).merge(snip_by_paper, on="paperId", how="left")
        s2.save_csv(own, own_path)
        write_json(dict(note="The searches that produced searches.csv; reused until 'based_on' changes.", based_on=search_basis), meta_path)
        own = _read_csv(own_path)
    if "snippets" not in own:
        own["snippets"] = None
    if "found_by" not in own:
        own["found_by"] = own.get("src", pd.Series([None] * len(own)))

    # ---- 2. Candidates: step 3's studies closest to the predictor, plus this step's own finds
    message("\n[2/6] Selecting candidates")
    d1 = STEP1.parent
    step1_all = _read_csv(d1 / r1["files"]["papers"])
    expl_csv = d1 / "search_cache" / "explanations.csv"
    if expl_csv.exists():
        step1_all = pd.concat([step1_all, _read_csv(expl_csv)], ignore_index=True)
    step1_all = step1_all.drop_duplicates("paperId")
    step1_all = step1_all[step1_all["abstract"].notna()]
    step1_all = step1_all[has_name((step1_all["title"].fillna("") + " " + step1_all["abstract"]).tolist(), outcome_names)].copy()

    ex = r1["explanations"]["files"]
    coded1 = read_json(d1 / ex["coded"])["coded"]
    if ex.get("coded_fulltext"):
        coded1.update(read_json(d1 / ex["coded_fulltext"])["coded"])
    coded2 = {}
    efiles = r2["effects"].get("files") or {}
    if efiles.get("coded"):
        d2 = STEP2.parent
        coded2 = read_json(d2 / efiles["coded"])["coded"]
        if efiles.get("coded_fulltext"):
            coded2.update(read_json(d2 / efiles["coded_fulltext"])["coded"])
        c2 = {}
        for k, p in coded2.items():
            if k in coded1:
                continue
            p = dict(p)
            p["explanations"] = [dict(predictor_as_studied=e.get("predictor_as_studied"),
                                      finding=f"[on {e.get('outcome_as_studied')}] {e.get('finding')}",
                                      evidence=e.get("evidence"), result=e.get("result")) for e in (p.get("effects") or [])]
            c2[k] = p
        coded2 = c2
    no_effect2 = {k for k, p in coded2.items() if p.get("role") != "tests_effects"}
    coded_before = {**coded1, **coded2}
    order = ["fast", "middle", "slow"]
    tier1 = r1["explanations"].get("tier") or "not recorded"
    tier_note = None
    if tier != "fast" and not (tier1 in order and order.index(tier1) >= order.index(tier)):
        tier_note = (f"Step 3 was last run in a lower tier ({tier1}) than this step ({tier}), so it has coded fewer studies of the outcome. "
                     f"Run steps 1 and 3 with --tier {tier}, then this step again, for full coverage.")
        message("  NOTE: " + tier_note)
    keys1 = _read_csv(d1 / ex["findings"]).drop_duplicates("paperId")[["paperId", "key"]]
    key1_of = dict(zip(keys1["paperId"], keys1["key"]))
    role1 = step1_all["paperId"].map(lambda i: (coded1.get(i) or {}).get("role") or "")
    step1_all = step1_all[~role1.isin(["predictor_only", "descriptive_or_measurement", "not_empirical"])].copy()

    about = f"{g2['predictor']} {g2['predictor_definition']} {mechanism}"
    docs = [(s(t) + " " + s(a))[:2000] for t, a in zip(step1_all["title"], step1_all["abstract"])]
    emb = embed_texts([about] + docs) if docs else None
    if emb is None:
        step1_all["closeness"] = s2.text_similarity(about, docs) if docs else []
    else:
        emb = emb / np.sqrt((emb ** 2).sum(axis=1, keepdims=True))
        step1_all["closeness"] = emb[1:] @ emb[0]
    from1 = step1_all.sort_values("closeness", ascending=False, kind="stable")
    uncoded = ~from1["paperId"].isin(set(coded1))
    from1 = from1[(~uncoded) | (uncoded.cumsum() <= MAX_UNCODED)]
    from1 = from1.head(int(max_step1) if max_step1 != math.inf else len(from1)).copy()
    from1["found_by"] = "step1"

    own = own.copy()
    own_found = dict(zip(own["paperId"], own["found_by"]))
    own_snip = dict(zip(own["paperId"], own["snippets"]))
    pool = pd.concat([from1, own[~own["paperId"].isin(set(from1["paperId"]))]], ignore_index=True)
    in1, inown = set(from1["paperId"]), set(own["paperId"])
    pool["found_by"] = [f"step1+{own_found[p]}" if p in in1 and p in inown else fb for p, fb in zip(pool["paperId"], pool["found_by"])]
    pool["snippets"] = pool["paperId"].map(lambda p: own_snip.get(p) if p in own_snip and not na(own_snip.get(p)) else None)
    pool["abstract"] = pool["abstract"].map(lambda a: None if na(a) else re.sub(r"\s+", " ", str(a).strip()))
    for c in ("year", "citations", "closeness"):
        if c in pool:
            pool[c] = _num(pool[c])
    pool = pool[~(pool["paperId"].isin(no_effect2) & pool["snippets"].isna())]
    pool = dedupe_studies(pool, keep_ids=list(coded_before))
    txt = [f"{s(t)} {s(a)} {s(sn)}" for t, a, sn in zip(pool["title"], pool["abstract"], pool["snippets"])]

    def hit(w):
        w = [x for x in (w or []) if x]
        if not w:
            return np.zeros(len(txt), dtype=bool)
        rx = re.compile(to_rx(w), re.I)
        return np.array([bool(rx.search(t)) for t in txt])
    pool = pool.copy()
    pool["from_step1"] = pool["found_by"].astype(str).str.startswith("step1")
    pool["m_outcome"] = np.asarray(has_name(txt, outcome_names), dtype=bool) if len(txt) else []
    pool["m_adjacent"] = hit(gen["adjacent_outcome_terms"])
    pool["m_predictor"] = hit(list(g2.get("predictor_terms") or []) + list(g2.get("predictor_markers") or []))
    pool["m_opposite"] = hit(g2.get("opposite_terms"))
    pool["m_mechanism"] = hit(g2.get("mechanism_terms"))
    has_snip = pool["snippets"].notna()
    pool["prescore"] = (3 * pool["m_outcome"] + pool["m_adjacent"] + 2 * pool["m_predictor"] + pool["m_opposite"] + pool["m_mechanism"]
                        + 2 * has_snip + np.log1p(pool["citations"].fillna(0)) / 5)
    keep = pool["from_step1"] | has_snip | ((pool["m_outcome"] | pool["m_adjacent"]) & (pool["m_predictor"] | pool["m_opposite"] | pool["m_mechanism"]))
    pool = pool[keep].sort_values(["from_step1", "prescore"], ascending=[False, False], kind="stable").reset_index(drop=True)
    s2.save_csv(pool, OUT / "candidates.csv")
    cands = pool.head(int(max_code) if max_code != math.inf else len(pool)).copy()
    try:
        expl_limit = int(env("EXPL_LIMIT") or 0)
    except ValueError:
        expl_limit = 0
    if expl_limit > 0:      # for testing: n studies, half from step 3, those already coded first
        cands["_coded"] = cands["paperId"].isin(set(coded_before))
        cands = cands.sort_values("_coded", ascending=False, kind="stable")
        cands = (cands.groupby("from_step1", sort=False).head(math.ceil(expl_limit / 2))
                 .sort_values("from_step1", ascending=False, kind="stable").drop(columns="_coded").reset_index(drop=True))

    def usable(pid):
        p = coded_before.get(pid) or {}
        return (p.get("role") or "") in ("outcome", "mediator", "tests_effects") and len(p.get("explanations") or []) > 0
    use1 = [p for p in cands["paperId"] if usable(p)]
    use2 = [p for p in use1 if p in coded2]
    use1_set, use2_set = set(use1), set(use2)
    message(f"  {len(pool)} candidates ({int(pool['from_step1'].sum())} from step 3); using {len(cands)}: {len(use1) - len(use2)} already coded "
            f"in step 3, {len(use2)} in step 6, {len(cands) - len(use1)} to code here")

    # ---- 3a. Studies steps 3 and 6 have coded: only compare them with the researcher's conceptualization
    message("\n[3/6] Comparing studies coded in steps 3 and 6; coding the others")

    def findings1(pid):
        return [f"{e.get('predictor_as_studied')}: {e.get('finding')} [{e.get('evidence')}; {e.get('result')}]"
                for e in (coded_before[pid].get("explanations") or [])]

    link_path = OUT / "compared_papers.json"
    links: dict[str, dict] = {}
    if link_path.exists():
        old = read_json(link_path)
        if old.get("based_on") == yardstick:
            links = {p["paperId"]: p for p in old.get("papers", {}).values() if p["paperId"] in use1_set and list(p.get("findings") or []) == findings1(p["paperId"])} \
                if isinstance(old.get("papers"), dict) else \
                {p["paperId"]: p for p in old.get("papers", []) if p["paperId"] in use1_set and list(p.get("findings") or []) == findings1(p["paperId"])}

    def text_of(chunk):
        return [f"\nFull text (shortened):\n{t}" for t in chunk["text"]] if "text" in chunk else [""] * len(chunk)

    def by_step(d, size):
        """Step 3's and step 6's studies in separate requests, `size` per request."""
        out = []
        for flag in (False, True):
            x = d[d["paperId"].isin(use2_set) == flag]
            out += [x.iloc[i:i + size] for i in range(0, len(x), size)]
        return out

    def compare_batch(chunk):
        from2 = chunk["paperId"].iloc[0] in use2_set
        tx = text_of(chunk)
        items = []
        for i, r in enumerate(chunk.itertuples(index=False)):
            f = findings1(r.paperId)
            items.append(f"paperId: {r.paperId}\nTitle: {r.title}\nAbstract: {r.abstract}{tx[i]}"
                         + ("\nFindings on the effects of its predictor:\n" if from2 else "\nFindings on the outcome:\n")
                         + "\n".join(f"{k + 1}. {x}" for k, x in enumerate(f)))
        res = llm.llm_json(
            system="You are a careful methodologist comparing studies for a systematic review. Use only what the text supports.",
            prompt=(f"The researcher's conceptualization:\n{yardstick}\n\nThe studies below are already coded. For each, pick the listed finding closest "
                    f"to the researcher's {'question (both its predictor and its outcome) and ' if from2 else 'predictor and '}"
                    "compare its predictor and outcome with the researcher's. Write note first, then choose labels that agree with it. "
                    "Return one entry per study, with its paperId exactly as given.\n\n" + "\n\n---\n\n".join(items)),
            schema=LINK_SCHEMA, effort="medium")
        ids = set(chunk["paperId"])
        out = []
        for p in (res or {}).get("papers") or []:
            try:
                n = int(p.get("finding_no"))
            except (TypeError, ValueError):
                continue
            if p.get("paperId") in ids and 0 <= n <= len(findings1(p["paperId"])):
                out.append(p)
        return out

    par = llm.ep().parallel
    for _ in range(2):
        todo = cands[cands["paperId"].isin(use1_set) & ~cands["paperId"].isin(set(links))]
        if not len(todo):
            break
        message(f"  comparing {len(todo)} studies")
        chunks = by_step(todo, BATCH_N)
        for k in range(0, len(chunks), 2 * par):
            for res in llm.llm_map(chunks[k:k + 2 * par], compare_batch):
                for p in res or []:
                    links[p["paperId"]] = {**p, "findings": findings1(p["paperId"])}
            write_json(dict(note="Comparison of studies coded in steps 3 and 6 with 'based_on'. Reused while that and their coding are unchanged.",
                            based_on=yardstick, papers=list(links.values())), link_path)

    def link_rows(links):
        rows = []
        for l in links.values():
            p = coded_before[l["paperId"]]
            n = int(l["finding_no"])
            e = p["explanations"][n - 1] if n > 0 else {}
            rows.append(dict(paperId=l["paperId"], predictor_as_studied=e.get("predictor_as_studied") or "",
                             outcome_as_studied=l.get("outcome_as_studied") or "", key_finding=e.get("finding") or "",
                             context=p.get("context") or "", note=l.get("note") or "",
                             relevance=l["relevance"] if n > 0 else "not_relevant",
                             predictor_match=l.get("predictor_match"), outcome_match=l.get("outcome_match"), design=p.get("design"),
                             causal_identification=EVIDENCE_TO_ID.get(e.get("evidence") or "-", "none/unclear"),
                             direction=RESULT_TO_DIR.get(e.get("result") or "-", "not reported"),
                             coded_in="step 6" if l["paperId"] in coded2 else "step 3"))
        return pd.DataFrame(rows, columns=CODED_COLS + ["coded_in"])

    # ---- 3b. The other candidates are coded here (cached per paper)
    coded_path = OUT / "coded_papers.json"
    coding_basis = dict(coding_version=CODING_VERSION, yardstick=yardstick)
    coded = pd.DataFrame(columns=CODED_COLS)
    recheck_old = False
    if coded_path.exists():
        old = read_json(coded_path)
        ob = old.get("based_on")
        old_yard = ob.get("yardstick") if isinstance(ob, dict) else ob
        old_ver = ob.get("coding_version") if isinstance(ob, dict) else 1
        if old_yard == yardstick:
            coded = pd.DataFrame(old.get("coded") or [], columns=CODED_COLS)
            recheck_old = float(old_ver or 0) != float(CODING_VERSION)
            if recheck_old:
                message("  Coding instructions changed: keeping earlier codings, re-coding those that fail the checks")
        else:
            message("  Conceptualizations changed since the last coding; recoding")

    def code_batch(chunk):
        tx = text_of(chunk)
        items = []
        for i, r in enumerate(chunk.itertuples(index=False)):
            items.append(f"paperId: {r.paperId}\nTitle: {r.title} ({'n.d.' if na(r.year) else int(r.year)}). {s(getattr(r, 'venue', ''))}\n"
                         f"Abstract: {'(no abstract)' if na(r.abstract) else r.abstract}"
                         f"{'' if na(r.snippets) else chr(10) + 'Full-text passages: ' + str(r.snippets)}{tx[i]}")
        res = llm.llm_json(
            system="You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess.",
            prompt=(f"The researcher's conceptualization:\n{yardstick}\n\nCode each study below against it. Return one entry per study, with its "
                    f"paperId exactly as given. {CODING_INSTRUCTIONS}\n\n" + "\n\n---\n\n".join(items)),
            schema=CODE_SCHEMA, effort="medium")
        ids = set(chunk["paperId"])
        return [p for p in (res or {}).get("papers") or [] if p.get("paperId") in ids]

    def save_coded():
        write_json(dict(note="The language model's coding of each candidate study against 'based_on'. Reused per paper until 'based_on' changes.",
                        model=llm.model_name(), based_on=coding_basis, coded=coded.where(coded.notna(), None).to_dict("records")), coded_path)

    to_code = cands[~cands["paperId"].isin(use1_set)]
    if recheck_old and len(coded):
        bad = set(coded.loc[(pd.Series(coding_flags(coded), index=coded.index) != "") & (coded["relevance"] != "not_relevant")
                            & coded["paperId"].isin(set(to_code["paperId"])), "paperId"])
        message(f"  {len(bad)} earlier codings fail the checks and will be re-coded")
        coded = coded[~coded["paperId"].isin(bad)]

    deadline = time.time() + 60 * float(env("FAST_BUDGET_MIN") or 30) if tier == "fast" else math.inf
    out_of_time = False
    for pass_ in range(2):
        todo = to_code[~to_code["paperId"].isin(set(coded["paperId"]))]
        if not len(todo) or out_of_time:
            break
        message(f"  {'Coding' if pass_ == 0 else 'Retrying skipped studies'}: {int(to_code['paperId'].isin(set(coded['paperId'])).sum())} already coded, "
                f"{len(todo)} to code")
        chunks = [todo.iloc[i:i + BATCH_N] for i in range(0, len(todo), BATCH_N)]
        for k in range(0, len(chunks), 2 * par):
            if time.time() > deadline:
                out_of_time = True
                message(f"  time budget of the fast tier used up: {int(to_code['paperId'].isin(set(coded['paperId'])).sum())} of {len(to_code)} "
                        "studies coded; run again to code the rest")
                break
            new = [p for res in llm.llm_map(chunks[k:k + 2 * par], code_batch) for p in (res or [])]
            if new:
                coded = pd.concat([coded, pd.DataFrame(new, columns=CODED_COLS)], ignore_index=True).drop_duplicates("paperId")
            save_coded()
            message(f"  coded {int(to_code['paperId'].isin(set(coded['paperId'])).sum())} / {len(to_code)}")
    save_coded()

    # ---- 3c. Full texts (middle and slow)
    from_code = coded[coded["paperId"].isin(set(to_code["paperId"]))].copy()
    read_full: list[str] = []
    if tier != "fast":
        message("\n[3c/6] Reading the relevant studies in full text")
        lr = link_rows(links)
        relevant = list(lr.loc[lr["relevance"] != "not_relevant", "paperId"]) + list(from_code.loc[from_code["relevance"] != "not_relevant", "paperId"])
        ft = cands[cands["paperId"].isin(set(relevant))].copy()
        if len(ft):
            got = FT.get(ft[["paperId", "doi", "pdf"]], pdf=tier == "slow")
            ft = ft.merge(got[["paperId", "ft_path"]], on="paperId")
            ft = ft[ft["ft_path"].notna()].copy()
        else:
            ft["ft_path"] = []
        ft["text"] = [FT.body(p, max_chars=ft_chars) for p in ft["ft_path"]]
        ft["chars"] = [40000 if len(t) < ft_chars else ft_chars for t in ft["text"]]
        ft = ft[ft["text"].map(len) > 0]
        full_path = OUT / "compared_papers_fulltext.json"
        links_ft: dict[str, dict] = {}
        if full_path.exists():
            old = read_json(full_path)
            if old.get("based_on") == yardstick:
                links_ft = {p["paperId"]: p for p in old.get("papers", []) if p["paperId"] in use1_set and list(p.get("findings") or []) == findings1(p["paperId"])}
        code_full_path = OUT / "coded_papers_fulltext.json"
        coded_ft = pd.DataFrame(columns=CODED_COLS + ["chars"])
        if code_full_path.exists():
            old = read_json(code_full_path)
            if same_json(old.get("based_on"), coding_basis) and old.get("coded"):
                coded_ft = pd.DataFrame(old["coded"])

        def in_rounds(todo, f, save):
            if tier == "slow":
                groups = list(range(len(todo)))
            else:
                groups = FT.group_by_size(todo["text"].map(len).tolist(), 40000)
            chunks = [todo[np.asarray(groups) == g] for g in dict.fromkeys(groups)]
            for k in range(0, len(chunks), 2 * par):
                save(llm.llm_map(chunks[k:k + 2 * par], f))

        for _ in range(2):
            have = {k: float(v.get("chars") or 0) for k, v in links_ft.items()}
            have.update({p: float(c) for p, c in zip(coded_ft["paperId"], coded_ft["chars"])})
            todo = ft[[have.get(p, 0) < c for p, c in zip(ft["paperId"], ft["chars"])]]
            if not len(todo):
                break
            message(f"  {len(todo)} studies to read ({len(ft) - len(todo)} already read)")
            chars_of = dict(zip(todo["paperId"], todo["chars"]))
            again = todo[todo["paperId"].isin(use1_set)]
            for flag in (False, True):
                x = again[again["paperId"].isin(use2_set) == flag]
                if not len(x):
                    continue

                def save_links(res):
                    for p in (q for r in res for q in (r or [])):
                        links_ft[p["paperId"]] = {**p, "findings": findings1(p["paperId"]), "chars": chars_of[p["paperId"]]}
                    write_json(dict(note="Like compared_papers.json, but compared with the full text at hand (middle and slow tier). 'chars': most characters read.",
                                    based_on=yardstick, papers=list(links_ft.values())), full_path)
                in_rounds(x, compare_batch, save_links)
            own_again = todo[~todo["paperId"].isin(use1_set)]
            if len(own_again):
                def save_codes(res):
                    nonlocal coded_ft
                    new = pd.DataFrame([p for r in res for p in (r or [])], columns=CODED_COLS)
                    if not len(new):
                        return
                    new = new.drop_duplicates("paperId")
                    new["chars"] = new["paperId"].map(chars_of)
                    coded_ft = pd.concat([new, coded_ft[~coded_ft["paperId"].isin(set(new["paperId"]))]], ignore_index=True)
                    write_json(dict(note="Like coded_papers.json, but coded from the full text (middle and slow tier). 'chars': most characters read.",
                                    model=llm.model_name(), based_on=coding_basis, coded=coded_ft.where(coded_ft.notna(), None).to_dict("records")),
                               code_full_path)
                in_rounds(own_again, code_batch, save_codes)
        read_full = [p for p in ft["paperId"] if p in links_ft or p in set(coded_ft["paperId"])]
        for p in read_full:
            if p in links_ft:
                links[p] = links_ft[p]
        redone = coded_ft[coded_ft["paperId"].isin(set(read_full)) & coded_ft["paperId"].isin(set(from_code["paperId"]))].drop(columns="chars")
        from_code = pd.concat([from_code[~from_code["paperId"].isin(set(redone["paperId"]))], redone], ignore_index=True)
        message(f"  {len(read_full)} of {len(relevant)} relevant studies read in full text")

    from_link = link_rows(links)
    from_code = from_code.copy()
    from_code["coded_in"] = "step 7"
    from_code["flags"] = coding_flags(from_code) if len(from_code) else []
    if len(from_link):
        from_link["flags"] = np.where(from_link["relevance"].isin(["direct", "direct_opposite"])
                                      & ((from_link["predictor_match"] == "none") | (from_link["outcome_match"] == "none")),
                                      "direct test but a match label is 'none'", "")
    else:
        from_link["flags"] = []
    coded_all = pd.concat([from_link, from_code], ignore_index=True)
    coded_all["read_from"] = np.where(coded_all["paperId"].isin(set(read_full)), "full text", "abstract")
    n_coded = len(coded_all)
    if n_coded < len(cands):
        message(f"  {len(cands) - n_coded} studies could not be coded and are left out")

    base_cols = [c for c in ["paperId", "title", "year", "venue", "citations", "authors", "doi", "pdf", "found_by", "snippets"] if c in cands]
    studies = cands[base_cols].merge(coded_all, on="paperId")
    studies = studies[studies["relevance"] != "not_relevant"].copy()
    studies["causal"] = studies["causal_identification"].isin(CAUSAL)
    studies["match_score"] = ((studies["predictor_match"] == "same") * 2 + (studies["predictor_match"] == "close")
                              + (studies["outcome_match"] == "same") * 2 + (studies["outcome_match"] == "close"))
    studies["_rel"] = studies["relevance"].map(lambda r: REL_ORDER.index(r) if r in REL_ORDER else len(REL_ORDER))
    studies["_cit"] = _num(studies["citations"]).fillna(-1)
    studies = studies.sort_values(["_rel", "causal", "match_score", "_cit"], ascending=[True, False, False, False], kind="stable") \
                     .drop(columns=["_rel", "_cit"]).reset_index(drop=True)
    studies["key"] = [f"S{i + 1}" for i in range(len(studies))]
    studies["step1_key"] = studies["paperId"].map(key1_of)
    # Tables and counts use the relevance implied by the match labels: a "direct" test whose predictor (or
    # outcome) is unlike the researcher's is adjacent. Keys and the discussion keep the model's own labels.
    direct = studies["relevance"].isin(["direct", "direct_opposite"])
    studies["relevance_used"] = np.where(direct & (studies["predictor_match"] == "none"), "adjacent_predictor",
                                         np.where(direct & (studies["outcome_match"] == "none"), "adjacent_outcome", studies["relevance"]))
    s2.save_csv(studies, OUT / "coded_studies.csv")

    # ---- 4. The language model's discussion
    message("\n[4/6] Writing the discussion with the language model")

    def discuss(n):
        d = studies.head(n)
        if len(d):
            cs = _cite_short(d)
            lines = [f"[{r.key}] {cs[i]}. \"{r.title}\". Relevance: {r.relevance}. Predictor as studied: {r.predictor_as_studied} (match: {r.predictor_match}). "
                     f"Outcome as studied: {r.outcome_as_studied} (match: {r.outcome_match}). Design: {r.design}; identification: {r.causal_identification}. "
                     f"Direction: {r.direction}. Finding: {r.key_finding}. Context: {r.context}. Note: {r.note}"
                     + ("" if not r.flags else f". CODING CHECK: {r.flags}") for i, r in enumerate(d.itertuples(index=False))]
            study_lines = "\n".join(lines)
        else:
            study_lines = "(no relevant studies were found)"
        return llm.generate_cached(
            OUT / "synthesis.json", based_on=dict(yardstick=yardstick, studies=study_lines),
            system="You are a senior methodologist writing the literature section of a research proposal. Be precise, critical and concise.",
            effort="high",
            prompt=(f"The researcher's conceptualization:\n{yardstick}\n\nStudies found and coded from titles, abstracts and full-text passages (keys in brackets):\n"
                    f"{study_lines}\n\n"
                    "Write the discussion in Markdown, citing studies only by their keys, e.g. [S3]. Use only the studies listed; do not add others from memory. "
                    "Where the coding leaves something unclear, say so. Where a CODING CHECK flags a label that disagrees with the finding, rely on the finding "
                    "text. Sections (### headings):\n"
                    "1. Has this relationship been tested? Say plainly whether any study tests the predictor as conceptualized here on the outcome as "
                    "conceptualized here, and which come closest.\n"
                    "2. Adjacent relationships: what has been tested with a different predictor, a different outcome, or via the mechanism, and what that suggests.\n"
                    "3. Differences in conceptualization: how studies conceptualize and operationalize the predictor and the outcome compared with the researcher's "
                    "(e.g. what counts as the predictor; which component of the outcome and which measure), and why it matters for interpreting results.\n"
                    "4. Causal and experimental evidence: each randomized or quasi-experimental study in turn: treatment, outcome measure, sample, "
                    "identification, finding, and how close it is to the researcher's question.\n"
                    "5. Similarities and differences in approach and design across the studies, and the overall direction and consistency of findings.\n"
                    "6. Gaps: what has not been tested, and what a study of the researcher's exact question would add."),
            schema=obj_schema(dict(discussion_markdown=dict(type="string"))))

    max_discussed, syn = 200, None
    while True:
        try:
            syn = discuss(max_discussed)
        except Exception as e:      # noqa: BLE001
            message(f"  the discussion could not be written: {str(e)[:200]}")
            syn = None
        if syn is not None or max_discussed <= 50 or len(studies) <= max_discussed / 2:
            break
        max_discussed //= 2
        message(f"  trying again with the {max_discussed} closest studies")
    discussion_ok = syn is not None
    if not discussion_ok:
        syn = dict(discussion_markdown="_The discussion could not be written (the language model did not answer). Run this step again to retry; "
                                       "everything else is reused._")

    # ---- 5. Report
    message("\n[5/6] Writing report")

    def study_table(d):
        if not len(d):
            return "_None found._"
        cs = _cite_short(d)
        return ["| Key | Study | Predictor as studied (match) | Outcome as studied (match) | Design / identification | Finding |",
                "|---|---|---|---|---|---|"] + [
            f"| {r.key}{' †' if r.read_from == 'full text' else ''} | {cs[i]}, *{md_cell(r.title)}* | {md_cell(r.predictor_as_studied)} ({r.predictor_match}) | "
            f"{md_cell(r.outcome_as_studied)} ({r.outcome_match}) | {r.design} / {r.causal_identification} | {r.direction}: {md_cell(r.key_finding)} |"
            for i, r in enumerate(d.itertuples(index=False))]

    count_md = ["| Relationship | Randomized / quasi-experimental | Other designs |", "|---|---|---|"]
    for rel in REL_ORDER:
        x = studies[studies["relevance_used"] == rel]
        if len(x):
            count_md.append(f"| {LAB[rel]} | {int(x['causal'].sum())} | {int((~x['causal']).sum())} |")
    causal_d = studies[studies["causal"]]
    refs = s2.cite_md(studies)
    if isinstance(refs, list):
        refs = ["[" + k + "] " + re.sub(r"^[0-9]+\. ", "", r) + ("" if na(sk) else f" (step 3: {sk})")
                for k, r, sk in zip(studies["key"], refs, studies["step1_key"])]

    # The models that answered, over every start of this step in this folder (models_used.json)
    models_path = OUT / "models_used.json"
    models_n = dict(read_json(models_path).get("requests") or {}) if models_path.exists() else {}
    for m, n in llm.ep().used.items():
        models_n[m] = models_n.get(m, 0) + n
    if models_n:
        write_json(dict(note="Requests answered per model, over all starts of step 7 in this folder.", requests=models_n), models_path)
    models_txt7 = "; ".join(f"{m}: {n}" for m, n in sorted(models_n.items(), key=lambda kv: -kv[1])) or llm.model_name()

    n_in3 = int((from_link["coded_in"] == "step 3").sum()) if len(from_link) else 0
    n_in6 = int((from_link["coded_in"] == "step 6").sum()) if len(from_link) else 0
    tier_txt = dict(fast="at most 150 candidates, abstracts and full-text passages",
                    middle="at most 500 candidates; relevant ones also read in shortened full texts available in the databases",
                    slow="all candidates; relevant ones also read in full text, including open-access PDFs")[tier]
    flagged = studies[studies["flags"] != ""]
    with_snip = studies[studies["snippets"].notna()] if "snippets" in studies else studies.iloc[0:0]
    report = flat(
        f"# Step 7 LINK — Predictor → outcome: {g2['predictor']} → {outcome}", "",
        f"_Generated {dt.date.today()}. {len(pool)} candidate papers; the top {n_coded} were compared with your conceptualization ({n_in3} using step 3's "
        f"coding, {n_in6} using step 6's, {len(from_code)} coded here) by a language model ({models_txt7}); {len(studies)} are relevant._", "",
        f"_Tier: **{tier}** ({tier_txt}). Run with --tier fast, middle or slow._", "",
        [f"_{int((studies['read_from'] == 'full text').sum())} of the relevant studies were read in full text (marked † in the tables); the others only as "
         "abstract and passages. For studies coded in steps 3 and 6 the finding shown is theirs._", ""] if tier != "fast" else None,
        [f"**Note:** {tier_note}", ""] if tier_note else None,
        "**Outcome:** ", outcome_def, "", "**Measured with:** ", item_txt, "",
        "**Predictor:** ", g2["predictor_definition"], "", "**Mechanism:** ", mechanism, "",
        "## Overview", "", count_md, "",
        "## Discussion",
        "_Written by a language model from the coded studies below. Check claims against the studies before using them._",
        f"_It covers the {max_discussed} studies closest to your question; {len(studies) - max_discussed} more are only in the tables below._"
        if len(studies) > max_discussed else None, "",
        syn["discussion_markdown"], "",
        "## Causal and experimental studies", "", study_table(causal_d), "",
        [[f"## {LAB[r]}", "", study_table(studies[studies["relevance_used"] == r]), ""] for r in REL_ORDER],
        "## Coding checks",
        "_Relevant studies whose labels disagree with the model's own finding or design text. A 'direct test' with a match label of 'none' is listed "
        "under the adjacent relationship in the tables above; read these studies before relying on them._", "",
        [f"- **[{k}]** {c}: {f}" for k, c, f in zip(flagged["key"], _cite_short(flagged), flagged["flags"])] if len(flagged) else "_No disagreements found._", "",
        "## Full-text passages",
        "_Passages from paper bodies found by full-text search, for the relevant studies that have them._", "",
        [f"- **[{k}]** {c}: “{sn}”" for k, c, sn in zip(with_snip["key"], _cite_short(with_snip), with_snip["snippets"])] if len(with_snip) else "_None._", "",
        "## References", "", refs, "",
        "---",
        "_How this was made: studies of the outcome come from step 3 (the ones closest to the predictor), with",
        "step 3's and step 6's codings where they exist. This step searched only for the predictor with adjacent outcomes and for",
        "full-text passages. The comparisons are by a language model from titles, abstracts and passages, and from",
        "full texts for the studies marked †.",
        "Codings and the discussion can be wrong: verify against the papers._")
    (OUT / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    s2.save_bibtex(studies, OUT / "key_papers.bib")

    # ---- 6. Result for the next steps
    message("\n[6/6] Saving result")
    result = dict(step="7", created=dt.datetime.now().strftime("%Y-%m-%d %H:%M"), tier=tier, tier_step1=tier1,
                  n_full_text=int((studies["read_from"] == "full text").sum()), step1=str(STEP1), step2=str(STEP2), generated=gen,
                  n_candidates=len(pool), n_coded=n_coded, n_coded_in_step3=n_in3, n_coded_in_step6=n_in6, n_relevant=len(studies),
                  n_discussed=min(len(studies), max_discussed) if discussion_ok else 0, n_flagged=len(flagged),
                  n_by_relevance={k: int(v) for k, v in studies["relevance_used"].value_counts().items()}, n_causal=len(causal_d),
                  minutes=round((time.time() - t0) / 60, 1),
                  files=dict(report="report.md", studies="coded_studies.csv", candidates="candidates.csv", bibtex="key_papers.bib"))
    write_json(result, OUT / "result.json")
    message(f"\nStep 7 done. {len(studies)} relevant studies ({len(causal_d)} causal). Report: {OUT / 'report.md'}")
    return result
