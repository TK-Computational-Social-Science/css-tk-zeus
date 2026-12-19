"""Semantic Scholar client and review helpers, shared by all steps.

Port of R/semantic_scholar_lit_review.R. Papers are pandas DataFrames with the columns of the R
workflow's papers_to_df(): paperId, title, year, venue, citations, authors, doi, abstract, pdf,
fields, url. The key is read from .key in the work folder, else from S2_API_KEY.
"""
from __future__ import annotations

import math
import re
import time

import numpy as np
import pandas as pd
import requests

from . import util
from .util import message

GRAPH = "https://api.semanticscholar.org/graph/v1"
REC = "https://api.semanticscholar.org/recommendations/v1"
FIELDS = "paperId,title,abstract,year,venue,citationCount,authors,externalIds,url,openAccessPdf,s2FieldsOfStudy"
COLS = ["paperId", "title", "year", "venue", "citations", "authors", "doi", "abstract", "pdf", "fields", "url"]
FOLDER = "."                      # the work folder, where .key is looked for; set by the workflow


def api_key() -> str:
    return util.key(".key", "S2_API_KEY", FOLDER)


def base(url: str) -> str:
    """The Semantic Scholar base, or the Zeus Lab scholarly cache when ZEUS_HTTP_CACHE names one."""
    cache = util.env("ZEUS_HTTP_CACHE").rstrip("/")
    return url.replace("https://api.semanticscholar.org", cache + "/s2") if cache else url


def request(url: str, query: dict | None = None, body=None, tries: int = 9):
    """One request, about 1 per second, retrying on 429/5xx and failed connections: after the server's
    Retry-After, or 2, 4, 8 ... 120 s. Returns the parsed JSON, None for 404."""
    if util.offline():
        raise RuntimeError("OFFLINE=1: no network requests")
    k = api_key()
    headers = {"x-api-key": k} if k else {}
    query = {a: b for a, b in (query or {}).items() if b is not None}
    for i in range(1, tries + 1):
        util.rate_gate("semanticscholar", 1.05)
        try:
            r = (requests.get(base(url), headers=headers, params=query, timeout=60) if body is None else
                 requests.post(base(url), headers=headers, params=query, json=body, timeout=60))
            st = r.status_code
        except requests.RequestException:
            r, st = None, 503
        if st == 200:
            return r.json()
        if st in (429, 500, 502, 503, 504):
            if i == tries:
                break
            ra = None
            if r is not None:
                try:
                    ra = float(r.headers.get("retry-after"))
                except (TypeError, ValueError):
                    ra = None
            w = ra if ra is not None else min(2 ** i, 120)
            if w > 20:
                message(f"  (Semantic Scholar is busy; waiting {w:.0f} s)")
            time.sleep(w)
            continue
        if st == 404:
            return None
        raise RuntimeError(f"Semantic Scholar HTTP {st}: {r.text[:200]}")
    raise RuntimeError(f"Semantic Scholar is busy or unreachable: gave up after {tries} tries. Run the same command "
                       "again later; finished work is reused.")


def empty() -> pd.DataFrame:
    return pd.DataFrame({c: pd.Series(dtype="object") for c in COLS})


def papers_to_df(papers) -> pd.DataFrame:
    papers = [p for p in (papers or []) if p]
    if not papers:
        return empty()
    rows = []
    for p in papers:
        fields = []
        for f in p.get("s2FieldsOfStudy") or []:
            c = (f or {}).get("category") or ""
            if c not in fields:
                fields.append(c)
        rows.append(dict(
            paperId=p.get("paperId"), title=p.get("title"), year=p.get("year"), venue=p.get("venue"),
            citations=p.get("citationCount"), authors="; ".join((a or {}).get("name") or "" for a in p.get("authors") or []),
            doi=(p.get("externalIds") or {}).get("DOI"), abstract=p.get("abstract"),
            pdf=(p.get("openAccessPdf") or {}).get("url"), fields="; ".join(fields), url=p.get("url")))
    return typed(pd.DataFrame(rows, columns=COLS))


def typed(d: pd.DataFrame) -> pd.DataFrame:
    """year, citations and cited_by_n as nullable integers, as R's as.integer."""
    for c in ("year", "citations", "cited_by_n"):
        if c in d:
            d[c] = pd.to_numeric(d[c], errors="coerce").astype("Int64")
    return d


# ---------------------------------------------------------------- searching
def search_bulk(query, year=None, fields=None, min_citations=None, sort="citationCount:desc", max_results=1000):
    """Bulk search, boolean syntax (+must -exclude a | b "phrase" word*), up to thousands of results."""
    q = dict(query=query, fields=FIELDS, year=year, fieldsOfStudy=fields, minCitationCount=min_citations, sort=sort)
    out, token = [], None
    while True:
        res = request(f"{GRAPH}/paper/search/bulk", dict(q, token=token)) or {}
        out += res.get("data") or []
        message(f"  {len(out)} / {res.get('total')} papers")
        token = res.get("token")
        if token is None or len(out) >= max_results:
            break
    return papers_to_df(out).head(max_results)


def search_count(query) -> int:
    return int((request(f"{GRAPH}/paper/search/bulk", dict(query=query, fields="paperId")) or {}).get("total") or 0)


def search_titles(query, n=6) -> dict:
    r = request(f"{GRAPH}/paper/search/bulk", dict(query=query, fields="title", sort="citationCount:desc")) or {}
    return dict(total=int(r.get("total") or 0), titles=[x.get("title") for x in (r.get("data") or [])[:n] if x.get("title")])


def search_relevant(query, year=None, max_results=100) -> pd.DataFrame:
    """Relevance-ranked search (at most 1000 results)."""
    out = []
    for off in range(0, max_results, 100):
        res = request(f"{GRAPH}/paper/search", dict(query=query, fields=FIELDS, year=year, offset=off,
                                                   limit=min(100, max_results - off))) or {}
        out += res.get("data") or []
        if res.get("next") is None:
            break
    return papers_to_df(out)


def get_paper(pid: str) -> pd.DataFrame:
    """One paper by S2 id, 'DOI:10.x', 'ARXIV:...', or a title."""
    if not re.match(r"^(DOI|ARXIV|PMID|CorpusId|ACL|MAG|URL):|^[0-9a-f]{40}$", pid):
        res = request(f"{GRAPH}/paper/search/match", dict(query=pid, fields=FIELDS)) or {}
        return papers_to_df(res.get("data"))
    return papers_to_df([request(f"{GRAPH}/paper/{pid}", dict(fields=FIELDS))])


def snowball(pid, direction="citations", max_results=1000) -> pd.DataFrame:
    key = "citingPaper" if direction == "citations" else "citedPaper"
    out, off = [], 0
    while True:
        res = request(f"{GRAPH}/paper/{pid}/{direction}", dict(fields=FIELDS, offset=off,
                                                              limit=min(1000, max_results - len(out)))) or {}
        out += [x.get(key) for x in res.get("data") or []]
        if res.get("next") is None or len(out) >= max_results:
            break
        off = res["next"]
    return papers_to_df(out[:max_results])


def get_papers(ids, fields=FIELDS, raw=False):
    """Details for many papers (500 ids per request). OpenAlex-only ids are skipped."""
    seen, keep = set(), []
    for i in ids:
        if util.na(i) or i in seen or str(i).startswith("OpenAlex:"):
            continue
        seen.add(i)
        keep.append(i)
    if not keep:
        return [] if raw else empty()
    res = []
    for k in range(0, len(keep), 500):
        res += request(f"{GRAPH}/paper/batch", dict(fields=fields), body=dict(ids=keep[k:k + 500])) or []
    return res if raw else papers_to_df(res)


def search_snippets(query, limit=20) -> pd.DataFrame:
    res = request(f"{GRAPH}/snippet/search", dict(query=query, limit=limit), tries=6)
    cols = ["corpusId", "title", "section", "snippet", "score", "query"]
    if not res or not res.get("data"):
        return pd.DataFrame(columns=cols)
    return pd.DataFrame([dict(corpusId=str((x.get("paper") or {}).get("corpusId")), title=(x.get("paper") or {}).get("title"),
                              section=(x.get("snippet") or {}).get("section"),
                              snippet=util.squash((x.get("snippet") or {}).get("text") or ""),
                              score=x.get("score"), query=query) for x in res["data"]], columns=cols)


def recommend(positive_ids, negative_ids=(), limit=100) -> pd.DataFrame:
    res = request(f"{REC}/papers", dict(fields=FIELDS, limit=limit),
                  body=dict(positivePaperIds=list(positive_ids), negativePaperIds=list(negative_ids))) or {}
    return papers_to_df(res.get("recommendedPapers"))


# ---------------------------------------------------------------- similarity
_SIM_STOP = {"the", "and", "for", "with", "that", "this", "are", "from", "was", "were", "our", "which", "their",
             "these", "using", "has", "have", "been"}


def _tok(x: str) -> list[str]:
    w = re.split(r"\s+", re.sub(r"[^A-Za-z ]", " ", x).lower())
    return [t for t in w if len(t) > 2 and t not in _SIM_STOP]


def text_similarity(text: str, docs) -> np.ndarray:
    """TF-IDF cosine similarity between `text` and each doc, as the R workflow computes it."""
    docs = ["" if util.na(d) else str(d) for d in docs]
    toks = [_tok(t) for t in [text, *docs]]
    vocab = {}
    for t in toks:
        for w in t:
            vocab.setdefault(w, len(vocab))
    if not vocab:
        return np.zeros(len(docs))
    m = np.zeros((len(toks), len(vocab)))
    for i, t in enumerate(toks):
        for w in t:
            m[i, vocab[w]] += 1
    idf = np.log(m.shape[0] / np.maximum(1, (m > 0).sum(axis=0)))
    m = m * idf
    nrm = np.sqrt((m ** 2).sum(axis=1))
    nrm[nrm == 0] = 1
    return (m[1:] @ m[0]) / (nrm[1:] * nrm[0])


# ---------------------------------------------------------------- review helpers
def phrase_query(terms) -> str:
    return "(" + " | ".join(f'"{t}"' for t in terms) + ")"


STOP_WORDS = set("""a an the is are was were be been of to in on for and or that this these those who whom which one ones i me my
we our you they their it its as by with towards toward at from believe think feel people development so very really much more
most some any all about into than s could would can may might thing things eg e g example like each other such also there here
what how when where not no do does between among""".split())


def keywords(x: str, drop=(), n=8, drop_names=True) -> list[str]:
    """Up to n keywords: no stop words, no `drop`, and (by default) no proper names (capitalized words
    not at the start of a sentence)."""
    if drop_names:
        x = re.sub(r"(?<![.!?]\s)(?<!^)\b[A-Z][a-z]+\b", " ", x)
    w = re.split(r"\s+", re.sub(r"[^A-Za-z' -]", " ", x).lower())
    bad = STOP_WORDS | {d.lower() for d in drop}
    out = []
    for t in w:
        if len(t) > 1 and t not in bad and t not in out:
            out.append(t)
    return out[:n]


def search_keywords(words, label, year=None, max_results=100, min_hits=10) -> pd.DataFrame:
    """Relevance search returns little for long queries: drop words from the end until it returns at
    least `min_hits` (keeping the best attempt)."""
    best, best_q = empty(), ""
    words = list(words)
    while len(words) >= 2:
        q = " ".join(words)
        res = search_relevant(q, year=year, max_results=max_results)
        if len(res) > len(best):
            best, best_q = res, q
        if len(res) >= min_hits:
            break
        words = words[:-1]
    message(f"  {label}: '{best_q}' -> {len(best)}")
    return best.assign(src=label) if len(best) else best


def merge_found(*frames) -> pd.DataFrame:
    """One row per paper, recording which searches found it (found_by)."""
    frames = [f for f in frames if f is not None and len(f)]
    if not frames:
        return empty().assign(found_by=pd.Series(dtype="object"))
    d = pd.concat(frames, ignore_index=True)
    d = d[d["paperId"].notna()]
    found = d.groupby("paperId", sort=True)["src"].agg(lambda s: "+".join(sorted(set(s))))
    rest = d.drop(columns="src").groupby("paperId", sort=True).first().reset_index()
    rest.insert(1, "found_by", rest["paperId"].map(found))
    return typed(rest)


def foundational_works(seed_ids, top=100, seed_dois=None) -> pd.DataFrame:
    """Papers most often cited by the seed papers (by at least 10% of the reference lists, and twice).
    OpenAlex's reference lists are used where it has them. Attributes: n_lists, n_lists_by_source."""
    from . import openalex as oa
    raw = [x for x in get_papers(list(seed_ids), fields="references.paperId", raw=True) if x]
    rl = {}
    for x in raw:
        refs = []
        for r in x.get("references") or []:
            pid = (r or {}).get("paperId")
            if pid and pid not in refs:
                refs.append(pid)
        if refs and x.get("paperId"):
            rl[x["paperId"]] = refs
    oa_rl = {}
    if seed_dois is not None:
        doi_of = {sid: str(d).lower() for sid, d in zip(seed_ids, seed_dois) if not util.na(d) and str(d)}
        oa_rl = oa.oa_try(lambda: oa.reference_lists(list(doi_of.values())), {})
        covered = {sid for sid, d in doi_of.items() if d in oa_rl}
        rl = {k: v for k, v in rl.items() if k not in covered}
    n = len(rl) + len(oa_rl)
    message(f"  {n} of {len(list(seed_ids))} reference lists available ({len(oa_rl)} from OpenAlex, {len(rl)} from Semantic Scholar)")
    th = max(2, math.ceil(n / 10))
    counts = pd.Series([p for v in rl.values() for p in v], dtype="object").value_counts()
    counts = counts.rename_axis("paperId").reset_index(name="n")
    extra = empty()
    if oa_rl:
        oc = pd.Series([p for v in oa_rl.values() for p in v], dtype="object").value_counts()
        oc = oc[oc >= 2].head(5 * top).rename_axis("oa_id").reset_index(name="n")
        mapped = oa.oa_try(lambda: oa.to_s2(list(oc["oa_id"]), keep_unmatched=True), empty())
        if len(mapped):
            mapped = mapped.merge(oc, on="oa_id")
            for i in mapped.index[mapped["paperId"].astype(str).str.startswith("OpenAlex:") & (mapped["n"] >= th)]:
                try:
                    m = get_paper(str(mapped.at[i, "title"]))
                except Exception:          # noqa: BLE001
                    m = empty()
                if len(m) and not util.na(m["paperId"].iloc[0]) and \
                        re.sub("[^a-z]", "", str(m["title"].iloc[0]).lower()) == re.sub("[^a-z]", "", str(mapped.at[i, "title"]).lower()):
                    for c in set(m.columns) & set(mapped.columns):
                        mapped.at[i, c] = m[c].iloc[0]
            counts = pd.concat([counts, mapped[["paperId", "n"]]], ignore_index=True)
            extra = mapped.drop(columns=["n", "oa_id"]).drop_duplicates("paperId")
    f = counts.groupby("paperId")["n"].sum().rename("cited_by_n").reset_index()
    f = f[f["cited_by_n"] >= th].sort_values("cited_by_n", ascending=False, kind="stable").head(top)
    if len(f):
        have = extra[extra["paperId"].isin(f["paperId"])]
        details = pd.concat([have, get_papers([p for p in f["paperId"] if p not in set(extra["paperId"])])], ignore_index=True)
        f = f.merge(details.drop_duplicates("paperId"), on="paperId")
        f = f.sort_values(["cited_by_n", "citations"], ascending=False, kind="stable").reset_index(drop=True)
    else:
        f = pd.DataFrame(columns=["paperId", "cited_by_n"])
    f = typed(f)
    f.attrs["n_lists"] = n
    f.attrs["n_lists_by_source"] = dict(openalex=len(oa_rl), semantic_scholar=len(rl))
    return f


def cite_md(d: pd.DataFrame, extra=None):
    """Numbered markdown reference list (a list of lines); `extra` adds a line under each entry."""
    if not len(d):
        return "_None found._"
    out = []
    for i, (_, r) in enumerate(d.iterrows()):
        cit = "NA" if util.na(r.get("citations")) else f"{int(r['citations']):,}"
        e = (f"{i + 1}. {re.sub(';.*', ' et al.', util.s(r.get('authors')))} ({'n.d.' if util.na(r.get('year')) else int(r['year'])}). "
             f"**{util.s(r.get('title'))}**. _{util.s(r.get('venue')) or '-'}_. {cit} citations"
             f"{'' if util.na(r.get('doi')) else '. https://doi.org/' + str(r['doi'])}"
             f"{'' if not util.s(r.get('pdf')) else ' [PDF](' + str(r['pdf']) + ')'}")
        if extra is not None:
            x = re.sub(r"\s*\bNA$", "", util.s(extra[i]))
            if x:
                e += "\n   " + x
        out.append(e)
    return out


def year_bars(years) -> str:
    ys = pd.Series([int(y) for y in years if not util.na(y)], dtype="int64").value_counts().sort_index()
    if not len(ys):
        return "(none)"
    mx = ys.max()
    return "\n".join(f"{y}: {'#' * math.ceil(50 * n / mx)} {n}" for y, n in ys.items())


def save_csv(d: pd.DataFrame, file) -> None:
    d.to_csv(file, index=False, na_rep="NA")


def save_bibtex(d: pd.DataFrame, file) -> None:
    """BibTeX from Semantic Scholar; an extra: if the service is busy, the run goes on without it."""
    if util.offline() or util.mock() and not api_key():
        open(file, "w").write("% offline test run: no BibTeX\n")
        return
    ids = [i for i in dict.fromkeys(d["paperId"].dropna()) if not str(i).startswith("OpenAlex:")]
    try:
        bibs = []
        for k in range(0, len(ids), 500):
            res = request(f"{GRAPH}/paper/batch", dict(fields="citationStyles"), body=dict(ids=ids[k:k + 500]), tries=6) or []
            bibs += [(x.get("citationStyles") or {}).get("bibtex") for x in res if x]
    except Exception:                       # noqa: BLE001
        message(f"  {file} could not be updated (Semantic Scholar is busy or down); a rerun tries again")
        return
    open(file, "w", encoding="utf-8").write("\n".join(b for b in bibs if b) + "\n")
