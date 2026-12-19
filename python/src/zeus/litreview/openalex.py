"""OpenAlex client, shared by all steps. Port of R/openalex.R.

Every OpenAlex call is optional: if OpenAlex fails or the budget runs out, the functions return
nothing, STATUS records why, and the steps carry on with Semantic Scholar alone. The key is read from
.openalex_key in the work folder, else OPENALEX_API_KEY.
"""
from __future__ import annotations

import time

import pandas as pd
import requests

from . import s2, util
from .util import message

BASE = "https://api.openalex.org"
SELECT = "id,doi,display_name,publication_year,cited_by_count,authorships,primary_location,type,language,abstract_inverted_index"
STATUS = dict(n_requests=0, cost=0.0, problem=None)


def api_key() -> str:
    return util.key(".openalex_key", "OPENALEX_API_KEY", s2.FOLDER)


def reset() -> None:
    STATUS.update(n_requests=0, cost=0.0, problem=None)


def available() -> bool:
    return STATUS["problem"] is None


def request(path: str, query: dict | None = None, tries: int = 6) -> dict:
    if util.offline():
        raise RuntimeError("OFFLINE=1: no network requests")
    if not available():
        raise RuntimeError("OpenAlex unavailable: " + str(STATUS["problem"]))
    k = api_key()
    headers = {"Authorization": f"Bearer {k}"} if k else {}
    cache = util.env("ZEUS_HTTP_CACHE").rstrip("/")
    url = (cache + "/openalex" if cache else BASE) + path
    for i in range(1, tries + 1):
        util.rate_gate("openalex")
        r = requests.get(url, headers=headers, params={a: b for a, b in (query or {}).items() if b is not None}, timeout=60)
        if r.status_code == 200:
            d = r.json()
            STATUS["n_requests"] += 1
            STATUS["cost"] += float((d.get("meta") or {}).get("cost_usd") or 0)
            return d
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(min(2 ** i, 20))
            continue
        msg = r.text[:200]
        if k:
            msg = msg.replace(k, "[key]")
        raise RuntimeError(f"OpenAlex HTTP {r.status_code}: {msg}")
    raise RuntimeError("OpenAlex: gave up after repeated rate limiting")


def oa_try(fn, default=None):
    """Run an OpenAlex step; on failure, record the problem once, warn and return `default`."""
    try:
        return fn()
    except Exception as e:                  # noqa: BLE001
        if STATUS["problem"] is None:
            STATUS["problem"] = str(e)
            message("  OpenAlex unavailable, continuing with Semantic Scholar only: ", e)
        return default


def note() -> str:
    if available():
        return f"OpenAlex: {STATUS['n_requests']} requests, about ${STATUS['cost']:.3f} of the daily budget."
    return "OpenAlex was unavailable in this run, so these results use Semantic Scholar only: " + str(STATUS["problem"])


def norm_doi(x: str) -> str:
    import re
    return re.sub(r"^https?://(dx\.)?doi\.org/", "", x or "").lower()


def short_id(x: str) -> str:
    return (x or "").replace("https://openalex.org/", "").replace("http://openalex.org/", "")


def works(filter, select, max=1000, sort=None) -> list:
    out, cursor = [], "*"
    while cursor is not None and len(out) < max:
        d = request("/works", {"filter": filter, "select": select, "sort": sort, "per-page": 200, "cursor": cursor})
        out += d.get("results") or []
        cursor = (d.get("meta") or {}).get("next_cursor") if d.get("results") else None
    return out[:max]


def lookup(ids, select, key="doi") -> list:
    ids = [i for i in dict.fromkeys(i for i in ids if not util.na(i) and str(i))]
    ids = [norm_doi(i) if key == "doi" else short_id(i) for i in ids]
    ids = [i for i in ids if "|" not in i and "," not in i]
    out = []
    for k in range(0, len(ids), 50):
        out += request("/works", {"filter": f"{key}:" + "|".join(ids[k:k + 50]), "select": select, "per-page": 50}).get("results") or []
    return out


def reference_lists(dois) -> dict:
    """DOI -> OpenAlex ids of the works it cites; only the DOIs asked for, the longest list each."""
    asked = {norm_doi(d) for d in dois}
    out = {}
    for x in lookup(dois, "doi,referenced_works"):
        d = norm_doi(x.get("doi") or "")
        refs = [short_id(r) for r in x.get("referenced_works") or []]
        if refs and d in asked and len(refs) > len(out.get(d, [])):
            out[d] = refs
    return dict(sorted(out.items(), key=lambda kv: -len(kv[1])))


def abstract(inv) -> str | None:
    if not inv:
        return None
    pos = sorted((p, w) for w, ps in inv.items() for p in ps)
    return " ".join(w for _, w in pos)


def to_df(w) -> pd.DataFrame:
    if not w:
        return s2.empty()
    rows = [dict(paperId="OpenAlex:" + short_id(x.get("id")), title=x.get("display_name"), year=x.get("publication_year"),
                 venue=((x.get("primary_location") or {}).get("source") or {}).get("display_name"),
                 citations=x.get("cited_by_count"),
                 authors="; ".join(((a or {}).get("author") or {}).get("display_name") or "" for a in x.get("authorships") or []),
                 doi=norm_doi(x["doi"]) if x.get("doi") else None, abstract=abstract(x.get("abstract_inverted_index")),
                 pdf=None, fields=None, url=x.get("id"), oa_type=x.get("type"), language=x.get("language")) for x in w]
    return s2.typed(pd.DataFrame(rows))


def to_s2(oa_ids, keep_unmatched=False) -> pd.DataFrame:
    """OpenAlex ids mapped to Semantic Scholar rows by DOI (with an oa_id column); the rest as OpenAlex rows
    if keep_unmatched."""
    w = lookup(oa_ids, SELECT if keep_unmatched else "id,doi", key="openalex")
    if not w:
        return s2.empty()
    ids = pd.DataFrame(dict(oa_id=[short_id(x.get("id")) for x in w],
                            doi=[norm_doi(x["doi"]) if x.get("doi") else None for x in w]))
    dois = [d for d in ids["doi"] if d]
    found = s2.get_papers(["DOI:" + d for d in dois]) if dois else s2.empty()
    if len(found):
        found = found.assign(doi_key=found["doi"].astype("string").str.lower()).dropna(subset=["doi_key"])
        found = found.merge(ids, left_on="doi_key", right_on="doi", suffixes=("", "_oa")).drop(columns=["doi_key", "doi_oa"])
        found = found.drop_duplicates("paperId")
    else:
        found = s2.empty().assign(oa_id=pd.Series(dtype="object"))
    if keep_unmatched:
        left = set(ids["oa_id"]) - set(found["oa_id"])
        rest = to_df([x for x in w if short_id(x.get("id")) in left])
        if len(rest):
            rest["oa_id"] = rest["paperId"].astype(str).str.replace("OpenAlex:", "", regex=False)
        found = pd.concat([found, rest], ignore_index=True)
    return s2.typed(found)


def ids_for_dois(dois) -> dict:
    return {norm_doi(x.get("doi") or ""): short_id(x.get("id")) for x in lookup(dois, "id,doi")}


def cited_by(oa_ids, max=1000) -> list:
    oa_ids = list(dict.fromkeys(short_id(i) for i in oa_ids))
    out = []
    for k in range(0, len(oa_ids), 50):
        out += [short_id(x.get("id")) for x in works("cites:" + "|".join(oa_ids[k:k + 50]), "id", max=max, sort="cited_by_count:desc")]
    return list(dict.fromkeys(out))
