"""Have the language model code studies, and judge what they find (steps 3 and 6). Port of R/coding.R.

    select_studies()   which studies to code: one record per study, fixed shares of each type
    code_abstracts()   codes them from their abstracts, checks the codings, saves each as it arrives
    code_fulltexts()   middle and slow: gets full texts; slow: codes the studies again from them
    sort_labels()      sorts the labels with a codebook (codebook.py), saved and editable
    judge_evidence()   counts and verdict per cluster, by rule
    read_directions(), write_themes()   future research the authors suggest
    *_lines(), *_md()  text for the model's discussion and for the report

spec: a dict with version, instructions, label_rule, schema, fields, path, path_ft, parts_dir, note, note_ft, batch.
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

from . import clustering, codebook as CB, fulltext, llm, s2, util
from .cache import same_json
from .llm import obj_schema, str_array
from .studies import clean_coding, coding_problems, dedupe_studies, pick_by_shares, study_type
from .util import message, na, s

NO_FIT = CB.NO_FIT


def enum(*xs) -> dict:
    return dict(type="string", enum=list(xs))


def str_f(desc: str) -> dict:
    return dict(type="string", description=desc)


EVIDENCE_FIELD = dict(type="string", enum=["causal: randomized", "causal: quasi-experimental", "correlational: longitudinal",
                                           "correlational: cross-sectional", "review of other studies", "unclear"],
                      description="'review of other studies' when the finding summarizes earlier research (reviews, meta-analyses)")
RESULTS = ["increases", "decreases", "null", "mixed/conditional", "not reported"]
DESIGN_FIELD = dict(type="string", enum=["survey experiment", "lab experiment", "field experiment", "natural experiment", "quasi-experiment",
                                         "panel/longitudinal", "cross-sectional observational", "text/content analysis", "qualitative",
                                         "review/meta-analysis", "simulation/model", "unclear"],
                    description="The study's own design. Reviews and meta-analyses: review/meta-analysis. Observational survey data: "
                                "cross-sectional or panel/longitudinal. natural experiment only when the study exploits an event that "
                                "assigns exposure as if at random.")
CONTEXT_FIELD = str_f("Only the country, population, sample size and period, e.g. 'US adults, n = 1,200, 2020'; empty if not stated")
DIRECTIONS_FIELD = str_array("Directions for future research that the abstract itself states, at most 20 words each; usually empty")

FAST_MAX_CODE, MIDDLE_MAX_CODE = 500, 2000
CODE_SHARES = dict(review=1 / 7, experiment=3 / 7, other=3 / 7)


def fast_budget_min() -> float:
    return float(util.env("FAST_BUDGET_MIN", "30"))


def expl_limit() -> int:
    try:
        return int(util.env("EXPL_LIMIT", "0"))
    except ValueError:
        return 0


def has_abstract(d: pd.DataFrame):
    return pd.Series([not na(a) and len(str(a)) > 200 for a in d["abstract"]], index=d.index, dtype=bool)


def select_studies(d: pd.DataFrame, tier: str, keep_ids=(), rank=None) -> dict:
    ok = has_abstract(d)
    n_no_abstract = int((~ok).sum())
    d = d[ok]
    n_records = len(d)
    cols = ["paperId", "title", "year", "venue", "citations", "authors", "doi", "abstract", "pdf", "found_by", "n_versions"]
    d = dedupe_studies(d, keep_ids=keep_ids)
    d = d[[c for c in cols if c in d]]
    n_mention = len(d)
    d = d.assign(type=study_type(d["title"], d["abstract"]))
    n_by_type = [int((d["type"] == t).sum()) for t in CODE_SHARES]
    d = pick_by_shares(d, d["type"], dict(fast=FAST_MAX_CODE, middle=MIDDLE_MAX_CODE, slow=math.inf)[tier], CODE_SHARES)
    lim = expl_limit()
    if lim > 0:
        rank = rank if rank is not None else dict(zip(d["paperId"], d["citations"]))
        key = d["paperId"].map(lambda p: -1 if na(rank.get(p)) else rank.get(p))
        d = d.assign(_r=key).sort_values("_r", ascending=False, kind="stable").head(lim).drop(columns="_r")
    sel = [int((d["type"] == t).sum()) for t in CODE_SHARES]
    return dict(studies=d.reset_index(drop=True), n_no_abstract=n_no_abstract, n_merged=n_records - n_mention, n_mention=n_mention,
                shares_txt=", ".join(f"{a} of {b} {w}" for a, b, w in zip(sel, n_by_type, ["reviews", "experiments", "other studies"])))


# ---------------------------------------------------------------- coding
def allowed_values(spec) -> dict:
    p = spec["schema"]["properties"]["papers"]["items"]["properties"]
    out = dict(role=p["role"]["enum"], design=p["design"]["enum"])
    ip = p[spec["fields"]["items"]]["items"]["properties"]
    for f in ["evidence", "result", *spec["fields"]["extra"]]:
        out[f] = ip[f]["enum"]
    return out


def coding_basis(spec) -> dict:
    return dict(version=spec["version"], instructions=spec["instructions"])


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(obj, path) -> None:
    Path(path).write_text(json.dumps(obj, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def read_coded(path, basis) -> dict:
    if not Path(path).exists():
        return {}
    old = read_json(path)
    if same_json(old.get("based_on"), basis):
        return old.get("coded") or {}
    message("  The concept or the coding instructions changed; coding again")
    return {}


def _year(y):
    return "n.d." if na(y) else str(int(y))


def study_item(chunk: pd.DataFrame) -> list[str]:
    return [f"paperId: {r.paperId}\nTitle: {s(r.title) or 'NA'} ({_year(r.year)}). {s(r.venue)}\nAbstract: {s(r.abstract) or 'NA'}"
            for r in chunk.itertuples()]


def ask_coding(spec, items, ids) -> list[dict]:
    res = llm.llm_json(system="You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess.",
                       prompt=spec["instructions"] + spec["label_rule"] + "\n\nReturn one entry per study, with its paperId exactly as given.\n\n"
                       + "\n\n---\n\n".join(items if isinstance(items, list) else [items]),
                       schema=spec["schema"], effort="medium")
    model = llm.last_model()
    out = []
    for p in res.get("papers") or []:
        if isinstance(p, dict) and p.get("paperId") in set(ids):
            p[spec["fields"]["items"]] = [e for e in p.get(spec["fields"]["items"]) or [] if isinstance(e, dict)]
            p["model"] = model
            out.append(p)
    return out


def recheck(spec, p, item):
    allowed = allowed_values(spec)
    pr = coding_problems(p, allowed, spec["fields"])
    if not pr:
        return p
    try:
        again = ask_coding(spec, item + "\n\nAn earlier coding of this study had these problems; avoid them:\n- " + "\n- ".join(pr), [p["paperId"]])
    except Exception:                       # noqa: BLE001
        again = []
    if again and len(coding_problems(again[0], allowed, spec["fields"])) <= len(pr):
        p = again[0]
    p = clean_coding(p, allowed, spec["fields"])
    p["problems"] = pr
    return p


def _interleave(todo: pd.DataFrame) -> pd.DataFrame:
    """Mixed order, so that a run cut short by the time budget still covers every type."""
    pos = todo.groupby("type").cumcount() + 1
    size = todo.groupby("type")["type"].transform("size")
    return todo.assign(_pos=pos / size).sort_values("_pos", kind="stable").drop(columns="_pos")


def _chunks(d: pd.DataFrame, n: int) -> list[pd.DataFrame]:
    return [d.iloc[k:k + n] for k in range(0, len(d), n)]


def _safe_id(pid) -> str:
    return re.sub(r"[^A-Za-z0-9]", "", str(pid))


def code_abstracts(spec, studies: pd.DataFrame, tier: str) -> dict:
    basis, allowed = coding_basis(spec), allowed_values(spec)
    coded = read_coded(spec["path"], basis)
    parts = Path(spec["parts_dir"])
    save_all = lambda: write_json(dict(note=spec["note"], based_on=basis, coded=coded), spec["path"])     # noqa: E731
    parts.mkdir(parents=True, exist_ok=True)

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
        save_all()

    def save_part(papers, pid):
        write_json(dict(based_on=basis, papers=papers), parts / f"{_safe_id(pid)}.json")
    merge_parts()
    t0 = time.time()
    deadline = t0 + fast_budget_min() * 60 if tier == "fast" else math.inf
    mins = lambda: (time.time() - t0) / 60                       # noqa: E731
    for p in (1, 2):
        todo = studies[~studies["paperId"].isin(coded)]
        if not len(todo) or time.time() > deadline:
            break
        todo = _interleave(todo)
        message(f"  {'Coding' if p == 1 else 'Retrying skipped studies'}: {int(studies['paperId'].isin(coded).sum())} already coded, {len(todo)} to code")

        def one(ch):
            if time.time() > deadline:
                return None
            res = ask_coding(spec, study_item(ch), list(ch["paperId"]))
            save_part(res, ch["paperId"].iloc[0])
            message(f"  coded {len(res)} more ({mins():.1f} min)")
            return True
        llm.llm_map(_chunks(todo, spec["batch"]), one)
        merge_parts()
        message(f"  coded {int(studies['paperId'].isin(coded).sum())} / {len(studies)} ({mins():.1f} min so far)")
    flagged = [i for i in studies["paperId"] if i in coded and coded[i].get("problems") is None
               and coding_problems(coded[i], allowed, spec["fields"])]
    if flagged:
        message(f"  {len(flagged)} codings fail the checks; asking again for those")
        by_id = studies.set_index("paperId", drop=False)

        def again(pid):
            save_part([recheck(spec, coded[pid], study_item(by_id.loc[[pid]])[0])], pid)
            return True
        llm.llm_map(flagged, again)
        merge_parts()
    for i in studies["paperId"]:
        if i in coded:
            coded[i] = clean_coding(coded[i], allowed, spec["fields"])
    save_all()
    n_selected = len(studies)
    have = studies["paperId"].isin(coded)
    if not have.all():
        message(f"  reporting on the {int(have.sum())} of {n_selected} selected studies coded"
                f"{' within the time budget' if tier == 'fast' else ' (the model left out the rest)'}")
        studies = studies[have]
    return dict(coded=coded, studies=studies.reset_index(drop=True), n_selected=n_selected)


NO_FT = pd.DataFrame(dict(paperId=pd.Series(dtype="object"), ft_source=pd.Series(dtype="object"), ft_path=pd.Series(dtype="object")))


def code_fulltexts(spec, studies, coded, tier) -> dict:
    ids = [i for i in studies["paperId"] if (coded.get(i) or {}).get("role") in spec["fields"]["roles"]]
    if tier == "fast":
        return dict(coded=coded, ft=NO_FT, n_ft=0)
    ft = fulltext.get(studies[studies["paperId"].isin(ids)][["paperId", "doi", "pdf"]], pdf=tier == "slow") if ids else NO_FT
    if tier != "slow":
        return dict(coded=coded, ft=ft, n_ft=0)
    basis = dict(coding_basis(spec), source="full text", max_chars=40000)
    ft_coded = read_coded(spec["path_ft"], basis)
    save_ft = lambda: write_json(dict(note=spec["note_ft"], based_on=basis, coded=ft_coded), spec["path_ft"])    # noqa: E731
    todo = studies.merge(ft[ft["ft_path"].notna() & ~ft["paperId"].isin(ft_coded)], on="paperId")
    message(f"  coding {len(todo)} studies from their full text")
    step = 2 * llm.ep().parallel
    for k in range(0, len(todo), step):
        rows = todo.iloc[k:k + step]

        def one(i):
            r = todo.iloc[[i]]
            item = study_item(r)[0] + "\nFull text (shortened):\n" + fulltext.body(r["ft_path"].iloc[0], basis["max_chars"])
            p = ask_coding(spec, item, [r["paperId"].iloc[0]])
            return recheck(spec, p[0], item) if p else None
        for p in llm.llm_map(range(k, k + len(rows)), one):
            if p:
                ft_coded[p["paperId"]] = p
        save_ft()
        message(f"  coded {int(todo['paperId'].isin(ft_coded).sum())} / {len(todo)} from the full text")
    allowed = allowed_values(spec)
    ft_coded = {k: clean_coding(v, allowed, spec["fields"]) for k, v in ft_coded.items()}
    if ft_coded:
        save_ft()
    for i in studies["paperId"]:
        if i in ft_coded:
            fd = (coded.get(i) or {}).get("future_directions")
            coded[i] = dict(ft_coded[i], future_directions=fd)
    return dict(coded=coded, ft=ft, n_ft=int(studies["paperId"].isin(ft_coded).sum()))


def models_txt(codings) -> str:
    c = pd.Series([x.get("model") or "glm-5.3, GLM Flash or MiniMax (not recorded)" for x in codings], dtype="object").value_counts()
    return "; ".join(f"{m}: {n}" for m, n in c.items())


def relevant_studies(spec, studies, coded) -> pd.DataFrame:
    rows = [dict(paperId=v.get("paperId"), role=v.get("role"), design=v.get("design"), context=v.get("context"))
            for k, v in coded.items() if k in set(studies["paperId"])]
    x = pd.DataFrame(rows, columns=["paperId", "role", "design", "context"])
    d = studies.merge(x, on="paperId")
    return d[d["role"].isin(spec["fields"]["roles"])].reset_index(drop=True)


# ---------------------------------------------------------------- sorting
def sort_labels(labels: pd.DataFrame, freq: dict, path, parts, basis, concept, definition, concept_names, note, frame=CB.CAUSES):
    path = Path(path)
    if path.exists():
        old = read_json(path)
        if same_json(old.get("based_on"), basis) and old.get("complete") is True:
            message(f"  Using {path} (delete it to regroup)")
            return old["generated"]
    if not len(labels):
        return None
    Path(parts).mkdir(parents=True, exist_ok=True)
    cl = None
    for attempt in (1, 2):
        try:
            cl = CB.build_clusters(labels, concept, definition, concept_names, llm.llm_json, parts, llm.llm_map, frame=frame)
        except Exception as e:              # noqa: BLE001
            message(f"  no codebook ({e})" + ("; trying once more in a minute" if attempt == 1 else "; grouping by similarity only"))
            cl = None
        if cl is not None or util.mock() or util.offline():
            break
        if attempt == 1:
            time.sleep(60)
    if cl is None:
        complete = False
        grp = clustering.cluster_texts(list(labels["text"]))
        names = {}
        for lab, c in zip(labels["label"], grp["cluster"]):
            names.setdefault(c, []).append(lab)
        nm = {c: max(labs, key=lambda l: (freq.get(l, 0), -labs.index(l))) for c, labs in names.items()}
        cl = dict(method=grp["method"] + " only (the codebook could not be made)", quality=None,
                  clusters=[dict(family=f"similar {frame['items']}, not reviewed", name=nm[c], description="Grouped by similarity only")
                            for c in sorted(nm)],
                  assignments=[dict(label=lab, cluster=nm[c], polarity="same") for lab, c in zip(labels["label"], grp["cluster"])])
    else:
        q = cl["quality"]
        complete = q["unanswered"] == 0
        message(f"  {q['explanations']} {frame['cats']} in {q['families']} families; {q['ungrouped']} of {len(labels)} {frame['items']} fit none; "
                f"second sorting agreed for {100 * (q['first_agreement'] or 0):.0f}%, finally {100 * (q['agreement'] or 0):.0f}%")
    write_json(dict(note=note, complete=complete, models=llm.models_used(), generated_at=dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
                    based_on=basis, generated=cl), path)
    return cl


def sorted_assignments(cl) -> pd.DataFrame:
    if not cl or not cl.get("assignments"):
        return pd.DataFrame(columns=["label", "cluster", "polarity"])
    d = pd.DataFrame(cl["assignments"])
    return d[[c for c in ["label", "cluster", "polarity"] if c in d]]


def sorted_clusters(cl) -> pd.DataFrame:
    if not cl or not cl.get("clusters"):
        return pd.DataFrame(columns=["family", "name", "description"])
    d = pd.DataFrame(cl["clusters"])
    if "name" not in d:
        return pd.DataFrame(columns=["family", "name", "description"])
    return d[[c for c in ["family", "name", "description", "agreement"] if c in d]].drop_duplicates("name").reset_index(drop=True)


FLIP = {"increases": "decreases", "decreases": "increases"}


def flip_result(result, when):
    return [FLIP.get(r, r) if w else r for r, w in zip(result, when)]


# ---------------------------------------------------------------- evidence per cluster
def verdict(inc, dec, nul, mix) -> str:
    n = inc + dec + nul + mix
    if n < 3:
        return "too few studies"
    if nul / n >= 0.5:
        return "mostly null"
    if inc / n >= 0.7 and dec / n <= 0.1:
        return "confident: increases"
    if dec / n >= 0.7 and inc / n <= 0.1:
        return "confident: decreases"
    return "mixed"


def _tally(d: pd.DataFrame) -> pd.DataFrame:
    if not len(d):
        return pd.DataFrame(columns=["cluster", "studies", "inc", "dec", "nul", "mix"])
    ps = d.groupby(["cluster", "paperId"])["cluster_result"].agg(lambda r: r.iloc[0] if r.nunique() == 1 else "mixed/conditional").reset_index(name="res")
    return ps.groupby("cluster").agg(studies=("paperId", "nunique"), inc=("res", lambda r: int((r == "increases").sum())),
                                     dec=("res", lambda r: int((r == "decreases").sum())), nul=("res", lambda r: int((r == "null").sum())),
                                     mix=("res", lambda r: int((r == "mixed/conditional").sum()))).reset_index()


def judge_evidence(findings: pd.DataFrame, cl_desc: pd.DataFrame) -> dict:
    counted = findings[(findings["cluster_result"] != "not reported") & (findings["evidence"] != "review of other studies")]
    cl_all = _tally(counted)
    c = _tally(counted[counted["causal"].astype(bool)]).rename(columns=lambda x: x if x == "cluster" else "c_" + x)
    r = _tally(counted[~counted["causal"].astype(bool)]).rename(columns=lambda x: x if x == "cluster" else "r_" + x)
    cl = cl_all.merge(c, on="cluster", how="left").merge(r, on="cluster", how="left")
    for k in [x for x in cl.columns if x != "cluster"]:
        cl[k] = pd.to_numeric(cl[k]).fillna(0).astype(int)
    cl["verdict"] = ["no verdict" if k == NO_FIT else verdict(a, b, c_, d) for k, a, b, c_, d in zip(cl["cluster"], cl["inc"], cl["dec"], cl["nul"], cl["mix"])]
    cl["verdict_causal"] = ["no verdict" if k == NO_FIT else verdict(a, b, c_, d)
                            for k, a, b, c_, d in zip(cl["cluster"], cl["c_inc"], cl["c_dec"], cl["c_nul"], cl["c_mix"])]
    desc = cl_desc.rename(columns={"name": "cluster"})
    cl = cl.merge(desc, on="cluster", how="left")
    if "family" not in cl:
        cl["family"] = None
    cl["family"] = cl["family"].where(cl["family"].notna(), NO_FIT)
    if "description" not in cl:
        cl["description"] = None
    fam_size = cl.groupby("family")["studies"].transform("sum")
    cl = cl.assign(_nf=cl["cluster"] == NO_FIT, _fs=-fam_size, _st=-cl["studies"]).sort_values(
        ["_nf", "_fs", "family", "_st"], kind="stable").drop(columns=["_nf", "_fs", "_st"]).reset_index(drop=True)
    fam = counted.merge(cl[["cluster", "family"]], on="cluster", how="left")
    family_n = fam.groupby("family")["paperId"].nunique().rename("studies").reset_index() if len(fam) else pd.DataFrame(columns=["family", "studies"])
    return dict(clusters=cl, family_n=family_n)


# ---------------------------------------------------------------- future directions
def read_directions(papers: pd.DataFrame, coded: dict, tier: str, path, basis, about) -> dict:
    abstract_fd = pd.DataFrame([dict(paperId=coded[p]["paperId"], text=t) for p in papers["paperId"] if p in coded
                                for t in (coded[p].get("future_directions") or [])], columns=["paperId", "text"])
    fd = {}
    path = Path(path)
    if path.exists():
        old = read_json(path)
        if same_json(old.get("based_on"), basis):
            fd = old.get("papers") or {}
    save_fd = lambda: write_json(dict(note="Future research directions and limitations stated by the authors, extracted by a language model "   # noqa: E731
                                           "from full texts or full-text passages. Reused per paper.", based_on=basis, papers=fd), path)
    fd_schema = obj_schema(dict(papers=dict(type="array", items=obj_schema(dict(
        paperId=dict(type="string"),
        future_directions=str_array("Each direction for future research the authors suggest, one sentence each, in your words; empty if none"),
        limitations=str_array("Each limitation of their own study the authors acknowledge, one sentence each; empty if none"))))))
    fd_prompt = (f"Below is text from studies on {about} . For each study, list only what its AUTHORS suggest as directions for future research, "
                 "and the limitations of their own study they acknowledge. Do not add your own ideas. Return one entry per study with its "
                 "paperId exactly as given.")

    def read_texts(chunk, source_of):
        items = "\n\n=====\n\n".join(f"paperId: {r.paperId}\nTitle: {s(r.title)}\n{r.text}" for r in chunk.itertuples())
        res = llm.llm_json(system="You extract information from scientific papers accurately and only from the text given.",
                           prompt=fd_prompt + "\n\n" + items, schema=fd_schema, effort="low")
        m = llm.last_model()
        return [dict(p, source=source_of[p["paperId"]], tier=tier, model=m) for p in res.get("papers") or []
                if isinstance(p, dict) and p.get("paperId") in set(chunk["paperId"])]

    def read_in_rounds(rows, groups):
        chunks = [rows[[g == x for g in groups]] for x in dict.fromkeys(groups)]
        src = dict(zip(rows["paperId"], rows["source"]))
        step = 2 * llm.ep().parallel
        for k in range(0, len(chunks), step):
            for res in llm.llm_map(chunks[k:k + step], lambda ch: read_texts(ch, src)):
                for p in res or []:
                    fd[p["paperId"]] = p
            save_fd()
            message(f"  read {int(rows['paperId'].isin(fd).sum())} / {len(rows)}")
    if tier != "fast" and len(papers):
        def done(pid):
            x = fd.get(pid) or {}
            return (x.get("source") or "").startswith("full text") and (tier != "slow" or x.get("tier") == "slow")
        todo = papers[papers["ft_path"].notna() & ~papers["paperId"].map(done)].copy()
        if len(todo):
            per = 14000 if tier == "slow" else 6000
            todo["text"] = [fulltext.closing(p, max_chars=per) for p in todo["ft_path"]]
            todo["source"] = "full text: " + todo["ft_source"].astype(str)
            message(f"  reading {len(todo)} full texts ({'one paper per request' if tier == 'slow' else 'several papers per request'})")
            read_in_rounds(todo, list(range(len(todo))) if tier == "slow" else fulltext.group_by_size([len(t) for t in todo["text"]], 40000))
        no_ft = papers[papers["ft_path"].isna() & ~papers["paperId"].isin(fd) & ~papers["paperId"].astype(str).str.startswith("OpenAlex:")]
        message(f"  full-text passages for {len(no_ft)} papers without a full text")
        snip_q = ["directions for future research should examine", "limitations of this study and future studies"]
        rows = []
        ids_all = list(no_ft["paperId"])
        for k in range(0, len(ids_all), 25):
            ids = ids_all[k:k + 25]
            for q in snip_q:
                if not util.offline():
                    time.sleep(3)
                try:
                    res = s2.request(f"{s2.GRAPH}/snippet/search", dict(query=q, paperIds=",".join(ids), limit=100), tries=6)
                except Exception as e:      # noqa: BLE001
                    message("  skipped a passage search: ", e)
                    res = None
                for x in (res or {}).get("data") or []:
                    rows.append(dict(corpusId=str((x.get("paper") or {}).get("corpusId")), text=(x.get("snippet") or {}).get("text")))
        if rows:
            snips = pd.DataFrame(rows)
            cm = s2.get_papers(["CorpusId:" + c for c in dict.fromkeys(snips["corpusId"])], fields="corpusId", raw=True)
            cm = pd.DataFrame([dict(paperId=x.get("paperId"), corpusId=str(x.get("corpusId"))) for x in cm if x], columns=["paperId", "corpusId"])
            snips = snips.merge(cm, on="corpusId")
            snips = snips[snips["paperId"].isin(no_ft["paperId"])].drop_duplicates(["paperId", "text"])
            snips = snips.groupby("paperId", sort=True)["text"].agg(lambda t: "Passages: " + " … ".join(list(t)[:4])).reset_index()
            sn_rows = no_ft[["paperId", "title"]].merge(snips, on="paperId").assign(source="full-text passages")
            read_in_rounds(sn_rows, fulltext.group_by_size([len(t) for t in sn_rows["text"]], 40000))
    rows = []
    for pid, p in fd.items():
        if pid in set(papers["paperId"]):
            rows += [dict(paperId=p["paperId"], kind="future direction", text=t, source=p.get("source")) for t in p.get("future_directions") or []]
            rows += [dict(paperId=p["paperId"], kind="limitation", text=t, source=p.get("source")) for t in p.get("limitations") or []]
    rows += [dict(paperId=r.paperId, kind="future direction", text=r.text, source="abstract") for r in abstract_fd.itertuples() if r.paperId not in fd]
    directions = pd.DataFrame(rows, columns=["paperId", "kind", "text", "source"]).merge(papers[["paperId", "key"]], on="paperId", how="left")
    sources = [fd[p]["source"] if p in fd else ("abstract" if p in set(abstract_fd["paperId"]) else "none") for p in papers["paperId"]]
    message(f"  directions from {sum(x.startswith('full text') for x in sources)} full texts, {sources.count('full-text passages')} passage sets "
            f"and {sources.count('abstract')} abstracts; {sources.count('none')} studies with none")
    return dict(directions=directions, sources=sources)


def write_themes(directions: pd.DataFrame, path, version, about):
    d = directions[directions["kind"] == "future direction"]
    fd_lines = "\n".join(f"[{k}] {str(t)[:220]}" for k, t in zip(d["key"], d["text"]))
    if not fd_lines:
        return None
    try:
        return llm.generate_cached(path, based_on=dict(version=version, directions=fd_lines),
                                   system="You are a senior social scientist summarizing a research agenda.", effort="high",
                                   prompt=(f"Below are the directions for future research suggested by the authors of studies on {about} (study keys in "
                                           "brackets). Group them into 8-15 themes. For each theme: a short name, two or three sentences summarizing what "
                                           "the authors call for, and the keys of the studies that suggest it (every key that fits). Use only what is "
                                           "listed.\n\n" + fd_lines),
                                   schema=obj_schema(dict(themes=dict(type="array", items=obj_schema(dict(
                                       theme=dict(type="string"), summary=dict(type="string"), keys=str_array("Study keys, e.g. E12")))))))
    except Exception as e:                  # noqa: BLE001
        message("  future-direction themes could not be written: ", e)
        return None


# ---------------------------------------------------------------- text for the discussion and the report
def cite_short(d: pd.DataFrame) -> list[str]:
    return [f"{re.sub(';.*', ' et al.', s(a))} ({_year(y)})" for a, y in zip(d["authors"], d["year"])]


def cluster_lines(clusters: pd.DataFrame, word: str) -> str:
    if not len(clusters):
        return "(none)"
    return "\n".join(
        f"{word}: {r.cluster} [family: {r.family}] ({s(r.description)}). {r.studies} studies. All: {r.inc} increase, {r.dec} decrease, "
        f"{r.nul} null, {r.mix} mixed -> {r.verdict}. Causal only: {r.c_inc} increase, {r.c_dec} decrease, {r.c_nul} null, {r.c_mix} mixed -> "
        f"{r.verdict_causal}." for r in clusters.itertuples())


def example_lines(findings: pd.DataFrame) -> str:
    d = findings[findings["cluster_result"] != "not reported"]
    d = d.assign(_c=-d["causal"].astype(int), _ci=-pd.to_numeric(d["citations"], errors="coerce").fillna(-1)).sort_values(
        ["cluster", "_c", "_ci"], kind="stable").groupby("cluster", sort=False).head(12)
    return "\n".join(f"[{r.key}] ({r.cluster}; {r.evidence}) {r.what}: {r.finding} -> {r.result_shown}" for r in d.itertuples())


def arrow_md(i, d, n, m) -> str:
    return f"{i} ↑ · {d} ↓ · {n} null · {m} mixed"


def md_cell(x) -> str:
    return "–" if na(x) or x == "" else str(x).replace("|", "/")


def clusters_md(clusters, family_n, word, none):
    if not len(clusters):
        return none
    out = [f"| {word} | Studies | Causal evidence | Verdict (causal) | Correlational evidence | Verdict (all) |", "|---|---|---|---|---|---|"]
    fn = dict(zip(family_n["family"], family_n["studies"]))
    for fam in dict.fromkeys(clusters["family"]):
        d = clusters[clusters["family"] == fam]
        out.append(f"| **{str(fam).upper()}** | **{fn.get(fam, 'NA')}** | | | | |")
        if fam != NO_FIT:
            out += [f"| {r.cluster} | {r.studies} | {arrow_md(r.c_inc, r.c_dec, r.c_nul, r.c_mix)} | {r.verdict_causal} | "
                    f"{arrow_md(r.r_inc, r.r_dec, r.r_nul, r.r_mix)} | {r.verdict} |" for r in d.itertuples()]
    return out


def codebook_md(clusters, cl_desc):
    if not len(cl_desc):
        return "_None._"
    out = []
    for fam in [f for f in dict.fromkeys(clusters["family"]) if f != NO_FIT]:
        d = cl_desc[(cl_desc["family"] == fam) & cl_desc["name"].isin(clusters["cluster"])]
        out += [f"- **{fam}**"] + [f"  - _{r.name}:_ {r.description}" for r in d.itertuples()]
    return out


def highlight_md(clusters, rx):
    d = clusters[clusters["verdict"].fillna("").astype(str).str.contains(rx, regex=True) & (clusters["cluster"] != NO_FIT)]
    if not len(d):
        return "_None._"
    return [f"- **{r.cluster}** _({r.family})_ ({r.verdict}): {r.studies} studies; {arrow_md(r.inc, r.dec, r.nul, r.mix)}"
            f"{'; causal: ' + arrow_md(r.c_inc, r.c_dec, r.c_nul, r.c_mix) if r.c_inc + r.c_dec + r.c_nul + r.c_mix > 0 else '; no causal evidence'}."
            for r in d.itertuples()]


def findings_md(findings, clusters, causal_only, cols: dict, file):
    d = findings[(findings["causal"].astype(bool) == causal_only) & (findings["cluster_result"] != "not reported")]
    order = {c: i for i, c in enumerate(clusters["cluster"])}
    d = d.assign(_o=d["cluster"].map(lambda c: order.get(c, 10 ** 6)), _ci=-pd.to_numeric(d["citations"], errors="coerce").fillna(-1)).sort_values(
        ["_o", "_ci"], kind="stable")
    if not len(d):
        return "_None._"
    out = []
    for cn in dict.fromkeys(d["cluster"]):
        x = d[d["cluster"] == cn]
        shown = x.head(40 if causal_only else 15)
        more = f"; {len(shown)} most cited shown, all in {file}" if len(shown) < len(x) else ""
        out += [f"#### {cn} _({len(x)} findings{more})_", "",
                f"| Key | Study | {' | '.join(cols)} | Evidence | Result | Finding |", "|" + "---|" * (5 + len(cols))]
        cs = cite_short(shown)
        for j, (_, r) in enumerate(shown.iterrows()):
            out.append(f"| {r['key']} | {md_cell(cs[j])} | {' | '.join(md_cell(r[v]) for v in cols.values())} | {r['evidence']} | "
                       f"{r['result_shown']} | {md_cell(r['finding'])} |")
        out.append("")
    return out


def themes_md(themes):
    if not themes or not themes.get("themes"):
        return "_No future directions found._"
    out = []
    for t in themes["themes"]:
        keys = t.get("keys") or []
        out += [f"### {t.get('theme')} _({len(keys)} studies)_", t.get("summary", ""), "", "Suggested by: " + " ".join(f"[{k}]" for k in keys), ""]
    return out


def refs_md(papers):
    if not len(papers):
        return "_None._"
    return [f"[{k}] " + re.sub(r"^[0-9]+\. ", "", c) for k, c in zip(papers["key"], s2.cite_md(papers))]


def flat(*parts) -> list[str]:
    """R's c(...) of strings and character vectors, as lines."""
    out = []
    for p in parts:
        if p is None:
            continue
        if isinstance(p, (list, tuple)):
            out += flat(*p)
        else:
            out.append(str(p))
    return out
