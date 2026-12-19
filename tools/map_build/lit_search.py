#!/usr/bin/env python3
"""Literature search of one memory map, one topic per folder (see README.md next to this file).

The topic lives in scope.py next to this file: queries, seed papers, the working claims, sections, the screening
relevance line and the brief's sections. Reading steps run on MAP_TEXT_MODEL (GLM-5.3 on HUN-REN's science cloud by default,
MiniMax-M3.1-Flash when it fails, in the order MAP_ENGINES gives), upper-level steps on MAP_UPPER_MODEL (upper(), GLM-5.3). Every answer is stored with the name of the model that wrote it.
The one other model is the embedding model that ranks candidates (embeddinggemma-2 through Bifrost): GLM and MiniMax
give no embeddings.
Stages (each cached, so re-runs are cheap):
  gather   Semantic Scholar keyword search (2010-2026) + OpenAlex recent search (2022-2026) + verified seeds
           + one hop of citations of key seeds
  rank     lexical pre-filter, then cosine to the claims with embeddinggemma-2; top N kept, with a quota per claim
  screen   text model on title+abstract only; every finding needs a quote found in the abstract
  verify   Crossref by DOI (title lookup when no DOI); unverifiable entries are excluded
  fulltext top entries: extraction from the open-access PDF (or a local PDF), quote checked against the text
  synth    the text model writes the brief from the verified entries, using entry keys only
No measurements, no respondent servers.
"""
import tempfile
import subprocess
import os, sys, re, json, time, hashlib, threading, argparse, unicodedata, csv, html, fcntl, random, contextlib
import concurrent.futures as cf
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
import requests

WS = Path(__file__).resolve().parent; REPO = WS.parent
sys.path.insert(0, str(WS))
import scope as SC                                    # the topic of this folder
CACHE = WS / "cache"; OUT = WS / "out"; PDF = WS / "pdfs"
for p in (CACHE, OUT, PDF):
    p.mkdir(parents=True, exist_ok=True)
LOG = WS / "lit_search.log"
TEXT_MODEL = os.environ.get("MAP_TEXT_MODEL", "scicloud/glm-5.3")
FALLBACK_MODEL = os.environ.get("MAP_FALLBACK_MODEL", "MiniMax-M3.1-Flash")     # only when GLM fails
# gena, 18 December 2026: "glm and fancy models for everything upper-level, gemma for reading so far". MAP_TEXT_MODEL reads (one paper,
# one abstract, one sentence against its source); MAP_UPPER_MODEL does the rest: categories and codebook, themes, discussions, writing
# and planning the wiki, and in a dream the clashes, patterns, ideas, settling and rules. The tag of a call decides (upper()).
UPPER_MODEL = os.environ.get("MAP_UPPER_MODEL", "scicloud/glm-5.3")
UPPER_SLOTS = int(os.environ.get("MAP_UPPER_SLOTS", 6))             # GLM on shared servers: not above 6 calls in flight (16 Dec 2026)
UPPER_PER_MIN = float(os.environ.get("MAP_UPPER_PER_MIN", 20))     # the science-cloud key allows 40 requests a minute
UPPER_TAGS = {"scheme", "synth", "terms", "ideapage",
              "explain_book", "explain_book_add", "explain_book_again", "explain_book_weak", "explain_names", "explain_predictor",
              "explain_themes", "explain_theme_name", "explain_discussion",
              "around_topic", "around_outcomes", "around_one_way",
              "wiki_plan", "wiki_change", "wiki_change_again", "wiki_sum", "wiki_sum_again", "wiki_ask", "wiki_ask_plan", "wiki_lint",
              "dream_kinds", "dream_clash", "dream_clashes", "dream_patterns", "dream_round", "dream_trial", "dream_ideas",
              "dream_settle", "dream_settle_again", "dream_rules", "dream_split", "dream_split_again"}
UPPER_PREFIXES = ("backbone_", "attach_", "taxname_", "taxfam_", "revcats_", "restcats_", "zeus_")


def upper(tag):
    """Is this call upper-level (not the reading of one paper, abstract or sentence)? A tag asked again ends in a digit."""
    t = re.sub(r"\d+$", "", tag)
    return t in UPPER_TAGS or t.startswith(UPPER_PREFIXES)


def model_for(tag):
    return UPPER_MODEL if upper(tag) else TEXT_MODEL


def room(model):
    """Models that think share the token limit between thought and answer: about three times the room of the answer."""
    return 1 if "gemma" in model.lower() else 3
FALLBACK_CAP = int(os.environ.get("MAP_FALLBACK_CAP", 30))
SCICLOUD_URL = "https://genai.science-cloud.hu/api/chat/completions"     # HUN-REN GenAI4Science, OpenAI-compatible
SCICLOUD_KEY = Path.home() / ".config" / "science_cloud" / "genai.key"   # read at call time, never printed


def scicloud_key():
    """The science-cloud key: SCICLOUD_API_KEY (as in Zeus's .env), else the key file."""
    return os.environ.get("SCICLOUD_API_KEY") or SCICLOUD_KEY.read_text().strip()


def bifrost_headers():
    """The gateway takes the key in either header; the key is BIFROST_API_KEY or, as in Zeus's .env, BIFROST_VIRTUAL_KEY."""
    key = os.environ.get("BIFROST_API_KEY") or os.environ["BIFROST_VIRTUAL_KEY"]
    return {"Authorization": "Bearer " + key, "x-bf-vk": key}


EMBED_MODEL = "vllm/google/embeddinggemma-2"
THREADS = int(os.environ.get("BI_THREADS", 3))
TOPN = int(os.environ.get("BI_TOPN", 420))
FT_MAX = int(os.environ.get("MAP_FT_MAX", 30))
TEXT_THREADS = int(os.environ.get("MAP_TEXT_THREADS", THREADS))      # parallel screening calls: they wait on the network, no CPU
SCREEN_BATCH = int(os.environ.get("MAP_SCREEN_BATCH", 12))
GLM_SLOTS = int(os.environ.get("MAP_GLM_SLOTS", 6))                  # GLM calls in flight over ALL map builders on this machine
ENGINES = [e.strip() for e in os.environ.get("MAP_ENGINES", "glm,minimax").split(",") if e.strip() in ("glm", "minimax")]
GLM_OWN = int(os.environ.get("MAP_GLM_OWN", GLM_SLOTS))             # GLM calls in flight from this process
MM_SLOTS = int(os.environ.get("MAP_MM_SLOTS", 3))                    # MiniMax calls in flight from this process
MM_CAP = int(os.environ.get("MAP_MM_CAP", 260))                      # MiniMax calls of one run of this build
MM_FLOOR_5H = int(os.environ.get("MAP_MM_FLOOR_5H", 15))             # percent left on MiniMax's plan counter (5-hour window, week)
MM_FLOOR_WEEK = int(os.environ.get("MAP_MM_FLOOR_WEEK", 25))         # at or under which the build stops using MiniMax
RETRY_PAUSE = float(os.environ.get("MAP_RETRY_PAUSE", 15))           # seconds before a failed text call is tried again (times the try's number)
GLM_FAIL_SPAN = float(os.environ.get("MAP_GLM_FAIL_SPAN", 45))       # GLM is rested only when its failures span this many seconds:
#                                                                      parallel calls that fail in the same second are one failure
GLM_REST = float(os.environ.get("MAP_GLM_REST", 600))                # seconds GLM is rested after such a run of failures
GLM_WAITS = int(os.environ.get("MAP_GLM_WAITS", 6))                  # rests one text call waits out before it gives up
GLM_PER_MIN = float(os.environ.get("MAP_GLM_PER_MIN", 20))           # the science-cloud key allows 40 requests a minute (16 Dec 2026),
#                                                                      and the map builders are not its only user
MM_REMAINS = "https://api.minimax.io/v1/api/openplatform/coding_plan/remains"
ENGINE_MODEL = {"glm": TEXT_MODEL, "minimax": FALLBACK_MODEL}
# GLM-5.3 thinks about 1,500 tokens per abstract unless told otherwise (measured 15 Dec 2026: same relevance and roles with this line,
# 3 to 9 times fewer tokens). Its front end ignores reasoning_effort and the thinking switch, so the instruction is the only lever.
THINK_BRIEF = "\n\nWork fast. Keep your private reasoning short: at most two sentences per paper, and do not draft the JSON before you write it."
THINK_ONE = "\n\nWork fast. Keep your private reasoning short: a few sentences, and do not draft the JSON before you write it."
THINK_PLAN = "\n\nKeep your private reasoning to a short outline; do not draft the text there before you write it."
CALLS = {"s2": 0, "openalex": 0, "crossref": 0, "embed": 0, "text": 0, "text_cached": 0, "fallback": 0, "text_seconds": 0, "text_upper": 0}
_clock = threading.Lock()
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) zeus-map-build/1.0"}


def log(*a):
    s = time.strftime("%F %T ") + " ".join(str(x) for x in a)
    print(s, flush=True)
    with open(LOG, "a") as f:
        f.write(s + "\n")


def bump(k, n=1):
    with _clock:
        CALLS[k] += n


# ------------------------------------------------------------------ cached HTTP
class Throttle:
    """Minimum spacing between calls; with `shared`, across all map builders on this machine (they share one API key)."""

    def __init__(self, interval, shared=None):
        self.i, self.t, self.l, self.shared = interval, 0.0, threading.Lock(), shared

    def wait(self):
        with self.l:
            if self.shared:
                with open(self.shared, "a+") as f:
                    fcntl.flock(f, fcntl.LOCK_EX)
                    f.seek(0)
                    try:
                        last = float(f.read().strip() or 0)
                    except ValueError:
                        last = 0.0
                    w = self.i - (time.time() - last)
                    if w > 0:
                        time.sleep(w)
                    f.seek(0); f.truncate(); f.write(repr(time.time())); f.flush()
                    fcntl.flock(f, fcntl.LOCK_UN)
                return
            w = self.i - (time.time() - self.t)
            if w > 0:
                time.sleep(w)
            self.t = time.time()


_SERVICE = "gateway" if TEXT_MODEL.startswith("vllm/") else "codex" if TEXT_MODEL.startswith("codex/") else "glm"      # each service has its own rate and slots
_SH = Path.home() / ".cache" / "map_builders"; _SH.mkdir(parents=True, exist_ok=True)
TH = {"s2": Throttle(1.1, _SH / "s2.lock"), "openalex": Throttle(0.6, _SH / "openalex.lock"), "crossref": Throttle(0.25),
      "text": Throttle(60.0 / GLM_PER_MIN, _SH / f"{_SERVICE}.lock")}      # GLM calls a minute from all map builders on this machine


OA_DEAD = [False]            # the daily budget of this IP is gone: no OpenAlex request for the rest of the run
OA_SEARCH_DEAD = [False]     # anonymous search stays refused: searches are skipped, DOI lookups go on
_OA_SKIPS = [0]


def _oa_search(params):
    return "search" in json.dumps(params or {})


def _oa_missing(key, url, params):
    with open(OUT / "openalex_missing.jsonl", "a") as f:      # requests OpenAlex did not serve
        f.write(json.dumps({"key": key, "url": url, "params": params}) + "\n")


def openalex_key():
    """The key of OpenAlex (free: openalex.org/settings/api), from OPENALEX_API_KEY or ~/.config/oa_fulltext/openalex.key; without one, searches share a small daily budget and are often refused."""
    f = Path.home() / ".config" / "oa_fulltext" / "openalex.key"
    return os.environ.get("OPENALEX_API_KEY") or (f.read_text().strip() if f.exists() else "")


def cget(url, params, headers, tag):
    key = hashlib.sha1(json.dumps([url, params], sort_keys=True).encode()).hexdigest()[:20]
    cp = CACHE / f"{tag}_{key}.json"
    if cp.exists():
        return json.loads(cp.read_text())
    if tag == "openalex" and (OA_DEAD[0] or (OA_SEARCH_DEAD[0] and _oa_search(params))):
        _oa_missing(key, url, params)
        return None
    for attempt in range(7):
        TH[tag].wait()
        try:
            r = requests.get(url, params={**(params or {}), **({"api_key": openalex_key()} if tag == "openalex" and openalex_key() else {})}, headers={**UA, **(headers or {})}, timeout=60)      # the key is in no log and no cache name
        except Exception:  # noqa: BLE001
            r = None
        bump(tag)
        if r is not None and r.status_code == 200:
            d = r.json()
            cp.write_text(json.dumps(d))
            if tag == "openalex":
                _OA_SKIPS[0] = 0
            return d
        if r is not None and r.status_code == 429 and tag == "openalex":
            left, ra = r.headers.get("x-ratelimit-remaining", ""), r.headers.get("retry-after", "")
            if left.isdigit() and int(left) < 10:              # the free daily budget of this IP is used up
                OA_DEAD[0] = True
                log("OpenAlex 429: the daily budget of this IP is used up; OpenAlex off for the rest of the run (S2 + Crossref instead)")
                _oa_missing(key, url, params)
                return None
            if attempt >= 3:                                   # refused four times, each after the wait the server named
                if _oa_search(params):
                    _OA_SKIPS[0] += 1
                    if _OA_SKIPS[0] >= 3 and not OA_SEARCH_DEAD[0]:
                        OA_SEARCH_DEAD[0] = True
                        log("OpenAlex keeps refusing anonymous searches; searches skipped for the rest of the run, DOI lookups go on")
                _oa_missing(key, url, params)
                return None
            time.sleep(min(90, int(ra) + 2) if ra.isdigit() else 20 * (attempt + 1))
            continue
        if r is not None and r.status_code in (400, 404):
            log("HTTP", r.status_code, tag, url[:90], json.dumps(params)[:120] if params else "")
            cp.write_text("null")
            return None
        time.sleep(min(60, 3 * 2 ** attempt))
    log("HTTP give-up", tag, url[:90])
    return None


# ------------------------------------------------------------------ sources
S2 = "https://api.semanticscholar.org/graph/v1"
S2F = "title,abstract,year,venue,authors,externalIds,citationCount,publicationTypes,openAccessPdf,journal"
S2F_NB = "title,abstract,year,venue,authors,externalIds,citationCount,publicationTypes"


def s2(path, params):
    h = {"X-API-KEY": os.environ["S2_API_KEY"]} if os.environ.get("S2_API_KEY") else {}
    return cget(f"{S2}/{path}", params, h, "s2")


def row_s2(p, via):
    if not p or not p.get("title"):
        return None
    ext = p.get("externalIds") or {}
    j = p.get("journal") if isinstance(p.get("journal"), dict) else {}
    oa = p.get("openAccessPdf") if isinstance(p.get("openAccessPdf"), dict) else {}
    return {"s2": p.get("paperId"), "oa": None, "title": " ".join(p["title"].split()), "year": p.get("year"),
            "venue": p.get("venue") or (j or {}).get("name"), "authors": [a.get("name", "") for a in (p.get("authors") or [])],
            "doi": (ext.get("DOI") or "").lower() or None, "citations": p.get("citationCount") or 0,
            "abstract": " ".join((p.get("abstract") or "").split()), "oa_pdf": (oa or {}).get("url"), "via": [via]}


def s2_search(q, limit=30, year="2010-2026"):
    d = s2("paper/search", {"query": q, "limit": limit, "fields": S2F, "year": year})
    return [r for r in (row_s2(p, f"s2:{q}") for p in (d or {}).get("data", []) or []) if r]


def s2_match(title):
    d = s2("paper/search/match", {"query": title, "fields": S2F})
    data = (d or {}).get("data") or []
    return row_s2(data[0], f"seed:{title}") if data else None


def s2_citations(pid, limit=1000):
    d = s2(f"paper/{pid}/citations", {"fields": S2F_NB, "limit": limit})
    return [r for r in (row_s2(e.get("citingPaper") or {}, f"cites:{pid}") for e in (d or {}).get("data", []) or []) if r]


OAW = "https://api.openalex.org/works"
OA_SEL = "id,doi,title,display_name,publication_year,primary_location,authorships,abstract_inverted_index,best_oa_location,cited_by_count,type"


def oa_abstract(inv):
    if not inv:
        return ""
    pos = {}
    for w, idx in inv.items():
        for i in idx:
            pos[i] = w
    return " ".join(pos[i] for i in sorted(pos))


def row_oa(w, via):
    t = w.get("title") or w.get("display_name")
    if not t:
        return None
    src = ((w.get("primary_location") or {}).get("source") or {})
    return {"s2": None, "oa": (w.get("id") or "").split("/")[-1], "title": " ".join(t.split()), "year": w.get("publication_year"),
            "venue": src.get("display_name"), "authors": [((a.get("author") or {}).get("display_name") or "") for a in (w.get("authorships") or [])],
            "doi": ((w.get("doi") or "").replace("https://doi.org/", "").lower() or None), "citations": w.get("cited_by_count") or 0,
            "abstract": " ".join(oa_abstract(w.get("abstract_inverted_index")).split()),
            "oa_pdf": (w.get("best_oa_location") or {}).get("pdf_url"), "via": [via]}


def oa_search(q, years="2022-2026", n=25):
    d = cget(OAW, {"filter": f"title_and_abstract.search:{q},publication_year:{years}", "per-page": n, "select": OA_SEL, "sort": "relevance_score:desc"}, None, "openalex")
    return [r for r in (row_oa(w, f"oa:{q}") for w in (d or {}).get("results", []) or []) if r]


def s2_by_doi(doi):
    d = s2(f"paper/DOI:{doi}", {"fields": S2F})
    return row_s2(d, "s2:doi") if d else None


def row_cr(it, via):
    t = " ".join(((it.get("title") or [""])[0] or "").split())
    if not t:
        return None
    yr = None
    for k in ("published-print", "published-online", "issued"):
        dp = (it.get(k) or {}).get("date-parts")
        if dp and dp[0] and dp[0][0]:
            yr = dp[0][0]; break
    ab = re.sub(r"<[^>]+>", " ", it.get("abstract") or "")
    return {"s2": None, "oa": None, "title": t, "year": yr, "venue": (it.get("container-title") or [None])[0] if it.get("container-title") else None,
            "authors": [f"{a.get('given', '')} {a.get('family', '')}".strip() for a in (it.get("author") or [])],
            "doi": (it.get("DOI") or "").lower() or None, "citations": it.get("is-referenced-by-count") or 0,
            "abstract": " ".join(ab.split()), "oa_pdf": None, "via": [via]}


def crossref_title(title):
    d = cget("https://api.crossref.org/works", {"query.bibliographic": title[:250], "rows": 3}, None, "crossref")
    for it in ((d or {}).get("message") or {}).get("items", []) or []:
        t = " ".join(((it.get("title") or [""])[0] or "").split())
        if t and SequenceMatcher(None, norm(t), norm(title)).ratio() > 0.9:
            return it
    return None


def title_lookup(title, year):
    """OpenAlex (if its budget is alive), else Semantic Scholar title match, else Crossref bibliographic search."""
    r = oa_title_lookup(title, year) if not OA_DEAD[0] else None
    if r:
        return r
    m = s2("paper/search/match", {"query": title[:250], "fields": S2F})
    data = (m or {}).get("data") or []
    if data:
        rr = row_s2(data[0], "s2:match")
        if rr and SequenceMatcher(None, norm(rr["title"]), norm(title)).ratio() > 0.88 and (not year or not rr["year"] or abs(rr["year"] - year) <= 1):
            return rr
    it = crossref_title(title)
    return row_cr(it, "crossref:title") if it else None


def by_dois(dois):
    out = oa_by_dois(dois) if not OA_DEAD[0] else {}
    for d in dois:
        if d in out:
            continue
        r = s2_by_doi(d)
        if not r:
            it = crossref(d)
            r = row_cr(it, "crossref:doi") if it else None
        if r:
            r["doi"] = r.get("doi") or d
            out[d] = r
    return out


def oa_by_dois(dois):
    out = {}
    for i in range(0, len(dois), 40):
        chunk = dois[i:i + 40]
        d = cget(OAW, {"filter": "doi:" + "|".join(chunk), "per-page": 50, "select": OA_SEL}, None, "openalex")
        for w in (d or {}).get("results", []) or []:
            r = row_oa(w, "oa:doi")
            if r and r["doi"]:
                out[r["doi"]] = r
    return out


# ------------------------------------------------------------------ scope: scope.py of this folder
QUERIES, OA_QUERIES, SEEDS, HOP = SC.QUERIES, SC.OA_QUERIES, SC.SEEDS, SC.HOP
QUERIES_TWO_STEP, OA_QUERIES_TWO_STEP, SEEDS_TWO_STEP = [], [], []
_HERE = WS
_REUSED = json.loads((_HERE / "reused_rows.json").read_text()) if (_HERE / "reused_rows.json").exists() else []
_HARVEST = json.loads((_HERE / "harvest_hits.json").read_text()) if (_HERE / "harvest_hits.json").exists() else []
EXTRA_DOIS = sorted({(r.get("doi") or "").lower() for r in _REUSED + _HARVEST if r.get("doi")} | {d.lower() for d in SC.EXTRA_DOIS})
HARVEST_PDF = {(r.get("doi") or "").lower(): r["pdf"] for r in _HARVEST if r.get("doi") and r.get("pdf")}
# key papers fetched by hand into pdfs_user/ (manifest user_pdfs.json); read before the other papers, no cap
_UP = json.loads((_HERE / "user_pdfs.json").read_text()) if (_HERE / "user_pdfs.json").exists() else []
USER_PDF = {u["doi"].lower(): str(_HERE / "pdfs_user" / u["file"]) for u in _UP}     # matched by DOI or by title (preprint DOIs differ)
CLAIMS, PROFILE, SECTIONS = SC.CLAIMS, SC.PROFILE, SC.SECTIONS
CORE = re.compile(SC.CORE, re.I)


def norm(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[‘’“”'\"`]", "", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def tkey(r):
    return norm(r["title"])[:120]


def merge(pool, r):
    k = r["doi"] or tkey(r)
    # dedupe on DOI first, then title
    for kk in ([r["doi"]] if r["doi"] else []) + [tkey(r)]:
        if kk in pool["_idx"]:
            old = pool[pool["_idx"][kk]]
            for f in ("s2", "oa", "doi", "venue", "oa_pdf", "year", "seed", "two_step"):
                old[f] = old.get(f) or r.get(f)
            if len(r.get("abstract") or "") > len(old.get("abstract") or ""):
                old["abstract"] = r["abstract"]
            old["citations"] = max(old.get("citations") or 0, r.get("citations") or 0)
            old["via"] = sorted(set(old["via"]) | set(r["via"]))
            if r["doi"]:
                pool["_idx"][r["doi"]] = pool["_idx"][kk]
            return
    i = len(pool) - 1
    pool[i] = r
    pool["_idx"][tkey(r)] = i
    if r["doi"]:
        pool["_idx"][r["doi"]] = i


# ------------------------------------------------------------------ stage 1: gather
def gather():
    pool = {"_idx": {}}
    seeds = {}
    for t in SEEDS:
        r = s2_match(t)
        if r and SequenceMatcher(None, norm(r["title"]), norm(t)).ratio() > 0.85:
            r["seed"] = True
            seeds[t] = r
            merge(pool, r)
        else:          # Semantic Scholar's title match missed it (subtitle, series name in the title): OpenAlex, then Crossref, by title
            alt = title_lookup(t, None)
            if alt:
                alt["seed"] = True; alt["via"] = [f"seed:{t}"]
                seeds[t] = alt
                merge(pool, alt)
                log("seed found by title lookup:", t, "->", alt["title"][:80], alt.get("doi"))
            else:
                log("seed not matched in S2:", t, "->", r["title"] if r else None)
    for doi, r in by_dois(EXTRA_DOIS).items():
        r["seed"] = True
        merge(pool, r)
    for u in USER_FT:  # the author's PDFs: those without a DOI enter as manual records
        if not u.get("doi"):
            merge(pool, {"title": u["title"], "doi": None, "s2": None, "oa": None, "venue": u["venue"], "oa_pdf": None, "year": u["year"],
                         "seed": True, "two_step": False, "abstract": u.get("abstract") or "", "citations": 0, "via": ["user_pdf"], "authors": u.get("authors") or []})
    for q in QUERIES:
        for r in s2_search(q):
            merge(pool, r)
    for t in SEEDS_TWO_STEP:
        r = s2_match(t)
        if r and SequenceMatcher(None, norm(r["title"]), norm(t)).ratio() > 0.85:
            r["seed"] = True; r["two_step"] = True; merge(pool, r)
        else:
            alt = title_lookup(t, None)
            if alt:
                alt["seed"] = True; alt["two_step"] = True; merge(pool, alt)
            else:
                log("two-step seed not found:", t)
    for q in QUERIES_TWO_STEP:
        for r in s2_search(q, year="2010-2026"):
            r["two_step"] = True; merge(pool, r)
    for q in OA_QUERIES:
        for r in oa_search(q):
            merge(pool, r)
    for q in OA_QUERIES_TWO_STEP:
        for r in oa_search(q, years="2016-2026"):
            r["two_step"] = True; merge(pool, r)
    for t in HOP:
        s = seeds.get(t)
        if s and s.get("s2"):
            cites = s2_citations(s["s2"])
            kept = [c for c in cites if (c.get("year") or 0) >= 2019]
            log(f"hop {t[:50]}: {len(cites)} citing, {len(kept)} from 2019+")
            for r in kept:
                merge(pool, r)
    rows = [v for k, v in pool.items() if k != "_idx"]
    # fill missing abstracts from OpenAlex by DOI
    need = sorted({r["doi"] for r in rows if r["doi"] and len(r.get("abstract") or "") < 200})
    filled = oa_by_dois(need)
    nfill = 0
    for r in rows:
        if r["doi"] in filled and len(filled[r["doi"]]["abstract"]) > len(r.get("abstract") or ""):
            r["abstract"] = filled[r["doi"]]["abstract"]; nfill += 1
            r["oa_pdf"] = r.get("oa_pdf") or filled[r["doi"]]["oa_pdf"]
            r["oa"] = r.get("oa") or filled[r["doi"]]["oa"]
    log(f"gather: {len(rows)} unique records; abstracts filled from OpenAlex: {nfill}; seeds matched {len(seeds)}/{len(SEEDS)}")
    (OUT / "gathered.json").write_text(json.dumps(rows))
    return rows


# ------------------------------------------------------------------ stage 2: rank
def embed(texts):
    import numpy as np
    memo_f = CACHE / "embed_memo.json"
    memo = json.loads(memo_f.read_text()) if memo_f.exists() else {}
    keys = [hashlib.sha1(t.encode()).hexdigest()[:16] for t in texts]
    todo = [(k, t) for k, t in zip(keys, texts) if k not in memo]
    for i in range(0, len(todo), 24):
        if i and i % 480 == 0:
            memo_f.write_text(json.dumps(memo)); log(f"embed: {i}/{len(todo)}")
        ch = todo[i:i + 24]
        for attempt in range(3):
            try:
                r = requests.post(os.environ["BIFROST_BASE_URL"].rstrip("/") + "/embeddings", timeout=180,
                                  headers=bifrost_headers(),
                                  json={"model": EMBED_MODEL, "input": [t[:1200] for _, t in ch]})
                r.raise_for_status(); bump("embed")
                for (k, _), d in zip(ch, r.json()["data"]):
                    memo[k] = d["embedding"]
                break
            except Exception as e:  # noqa: BLE001
                log("embed retry", type(e).__name__, str(e)[:120]); time.sleep(3)
    memo_f.write_text(json.dumps(memo))
    X = np.array([memo.get(k, [0.0] * 768) for k in keys], dtype=float)
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)


def rank(rows):
    import numpy as np
    keep = [r for r in rows if r.get("seed") or ((r.get("year") or 0) >= 2005 and (CORE.search(r["title"] + " " + (r.get("abstract") or ""))
))]
    log(f"rank: lexical/year pre-filter {len(rows)} -> {len(keep)}")
    docs = [f"title: {r['title']} | text: {(r.get('abstract') or '')[:800]}" for r in keep]
    qs = [f"task: search result | query: {c}" for c in list(CLAIMS.values()) + [PROFILE]]
    D, Q = embed(docs), embed(qs)
    S = D @ Q.T
    for r, s in zip(keep, S):
        r["sim"] = float(s.max()); r["sim_claim"] = list(CLAIMS)[int(s[:-1].argmax())]
        bonus = 0.02 if (r.get("year") or 0) >= 2022 else 0.0
        bonus += 0.01 if (r.get("citations") or 0) >= 50 else 0.0
        bonus += 0.05 if r.get("seed") else 0.0
        bonus += 0.01 if r.get("two_step") else 0.0
        bonus -= 0.03 if len(r.get("abstract") or "") < 150 else 0.0
        r["score"] = r["sim"] + bonus
    keep.sort(key=lambda r: -r["score"])
    # a quota per claim, so that a claim with a small literature is not crowded out by a large one;
    # the rest of TOPN goes by the best score over all claims
    QUOTA = int(os.environ.get("BI_CLAIM_QUOTA", 30))
    picked, seen_ = [], set()
    for j, cid in enumerate(CLAIMS):
        pool = range(len(keep))
        by_c = sorted(pool, key=lambda i: -(S[i][j] + keep[i]["score"] - keep[i]["sim"]))
        for i in by_c[:QUOTA]:
            if id(keep[i]) not in seen_:
                seen_.add(id(keep[i])); picked.append(keep[i])
    for r in keep:
        if len(picked) >= TOPN:
            break
        if id(r) not in seen_:
            seen_.add(id(r)); picked.append(r)
    top = sorted(picked, key=lambda r: -r["score"])
    nf = 0
    for r in top:
        if len(r.get("abstract") or "") < 150 and r.get("doi"):
            alt = s2_by_doi(r["doi"])
            ab = (alt or {}).get("abstract") or ""
            if len(ab) < 150:
                it = crossref(r["doi"])
                ab = " ".join(re.sub(r"<[^>]+>", " ", (it or {}).get("abstract") or "").split())
            if len(ab) > len(r.get("abstract") or ""):
                r["abstract"] = ab; nf += 1
    log(f"rank: abstracts filled for the screening set: {nf}")
    log(f"rank: kept top {len(top)}; score range {top[-1]['score']:.3f}..{top[0]['score']:.3f}; no-abstract among top: {sum(1 for r in top if len(r.get('abstract') or '') < 150)}")
    (OUT / "ranked.json").write_text(json.dumps(top))
    return top


# ------------------------------------------------------------------ text models: GLM-5.3 and MiniMax-M3.1-Flash
_fb_lock = threading.Lock()
_FB = {"calls": 0, "stopped": None, "quota": None, "quota_t": 0.0, "quota_start": None}     # MiniMax state of this run
_GLM = {"blocked_until": 0.0, "fails": 0, "why": None, "first_fail": 0.0, "refused": False, "wait_logged": 0.0}
_FAIL = {"n": 0}          # text calls in a row that brought nothing, over all threads
_ABORT = [False]           # set after 5 such calls: no text model is answering, so the run stops instead of spinning
_mm_sem = threading.BoundedSemaphore(max(1, MM_SLOTS))
_glm_own = threading.BoundedSemaphore(max(1, GLM_OWN))


def _glm_try():
    """One of the GLM slots shared by all map builders on this machine (lock files; a dead process frees its slot), or None."""
    for i in random.sample(range(GLM_SLOTS), GLM_SLOTS):
        fh = open(_SH / f"{_SERVICE}_slot_{i}.lock", "a+")
        try:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return fh
        except OSError:
            fh.close()
    return None


@contextlib.contextmanager
def glm_slot():
    f = None
    while f is None:
        f = _glm_try()
        if f is None:
            time.sleep(1.0)
    try:
        yield
    finally:
        fcntl.flock(f, fcntl.LOCK_UN)
        f.close()


def _codex(system, prompt, model=None):
    """MAP_TEXT_MODEL=codex/<model or default>: the Codex command line, without tools to speak of (empty folder, read-only)."""
    with tempfile.TemporaryDirectory() as d:
        out = Path(d) / "answer.txt"; name = (model or TEXT_MODEL).split("/", 1)[1]
        r = subprocess.run(["codex", "exec", "--skip-git-repo-check", "--ephemeral", "-s", "read-only", "-C", d, "-o", str(out),
                            "-c", f"model_reasoning_effort={os.environ.get('MAP_CODEX_EFFORT', 'high')}",
                            *([] if name == "default" else ["-m", name]), "-"],
                           input=system + "\n\nAnswer from this message alone: run no commands and open no files.\n\n" + prompt,
                           text=True, capture_output=True, timeout=1500)
        if r.returncode or not out.exists():
            raise RuntimeError("codex: " + (r.stderr or r.stdout)[-300:])
        return out.read_text(encoding="utf-8"), "stop"


def _scicloud(system, prompt, max_tokens, model=None):
    """The text model: on HUN-REN's science cloud, or, when the model is one of the gateway (vllm/...), through Bifrost."""
    model = model or TEXT_MODEL
    if model.startswith("codex/"):
        return _codex(system, prompt, model)
    gateway = model.startswith("vllm/")
    r = requests.post(os.environ["BIFROST_BASE_URL"].rstrip("/") + "/chat/completions" if gateway else SCICLOUD_URL, timeout=1500,
                      headers={**(bifrost_headers() if gateway else {"Authorization": "Bearer " + scicloud_key()}), "Content-Type": "application/json"},
                      json={"model": model if gateway else model.split("/", 1)[1], "max_tokens": max_tokens, "temperature": 0.2,
                            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]})
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:160]}")
    ch = r.json()["choices"][0]
    return (ch.get("message") or {}).get("content") or "", ch.get("finish_reason")


def mm_quota(force=False):
    """(percent left in the 5-hour window, percent left in the week) from MiniMax's plan counter; read at most every two minutes."""
    with _fb_lock:
        if not force and time.time() - _FB["quota_t"] < 120:
            return _FB["quota"]
        _FB["quota_t"] = time.time()
    try:
        b = requests.get(MM_REMAINS, timeout=20, headers={"Authorization": "Bearer " + os.environ.get("MINIMAX_API_KEY", "")}).json()
        for m in b.get("model_remains") or []:
            if m.get("model_name") == "general":
                q = [int(m["current_interval_remaining_percent"]), int(m["current_weekly_remaining_percent"])]
                with _fb_lock:
                    _FB["quota"] = q
                    if _FB["quota_start"] is None:
                        _FB["quota_start"] = q
                return q
    except Exception as e:  # noqa: BLE001
        log("MiniMax plan counter unreadable:", type(e).__name__, str(e)[:100])
    return _FB["quota"]


def _minimax(system, prompt, max_tokens, effort="low"):
    """MiniMax-M3.1-Flash through its OpenAI-compatible API (never plain MiniMax 3). reasoning_effort "low" for the reading steps:
    measured 15 Dec 2026 on a 6-paper screening batch, 7 s and 911 tokens instead of 86 s and 12,032, the same relevance and roles
    as GLM-5.3 and 6 of 6 quotes exact. The brief is written with the model's default reasoning (effort=None)."""
    with _fb_lock:
        _FB["calls"] += 1
    r = requests.post(os.environ.get("MINIMAX_BASE_URL", "https://api.minimax.io/v1").rstrip("/") + "/chat/completions", timeout=900,
                      headers={"Authorization": "Bearer " + os.environ.get("MINIMAX_API_KEY", ""), "Content-Type": "application/json"},
                      json={"model": FALLBACK_MODEL, "max_tokens": min(max_tokens, 32768), "temperature": 0.2,
                            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                            **({"reasoning_effort": effort} if effort else {})})
    d = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
    br = d.get("base_resp") or {}
    if r.status_code >= 400 or br.get("status_code") not in (None, 0):
        msg = f"HTTP {r.status_code} {br.get('status_code')} {br.get('status_msg') or r.text[:120]}"
        if re.search(r"2056|usage limit|insufficient|quota", msg, re.I):
            with _fb_lock:
                _FB["stopped"] = msg
        raise RuntimeError(msg)
    ch = d["choices"][0]
    return re.sub(r"<think>.*?</think>", "", (ch.get("message") or {}).get("content") or "", flags=re.S), ch.get("finish_reason")


def _engine_ok(e):
    if e == "glm":
        return time.time() >= _GLM["blocked_until"]
    if _FB["stopped"]:
        return False
    if _FB["calls"] >= MM_CAP:
        with _fb_lock:
            _FB["stopped"] = f"the cap of {MM_CAP} MiniMax calls for this run is reached"
        log("MiniMax off:", _FB["stopped"])
        return False
    q = mm_quota()
    if q and (q[0] <= MM_FLOOR_5H or q[1] <= MM_FLOOR_WEEK):
        with _fb_lock:
            _FB["stopped"] = f"MiniMax's plan counter is at the floor: 5-hour window {q[0]}% left (floor {MM_FLOOR_5H}), week {q[1]}% left (floor {MM_FLOOR_WEEK})"
        log("MiniMax off:", _FB["stopped"])
        return False
    return True


def _take(order):
    """Wait for a free slot of the first usable engine in `order`. Returns (engine, release) or (None, None) when no engine may be used."""
    while not _ABORT[0]:
        usable = [e for e in order if _engine_ok(e)]
        if not usable:
            return None, None
        for e in usable:
            if e == "glm":
                if _glm_own.acquire(blocking=False):
                    fh = _glm_try()
                    if fh is not None:
                        def release(fh=fh):
                            fcntl.flock(fh, fcntl.LOCK_UN); fh.close(); _glm_own.release()
                        return e, release
                    _glm_own.release()
            elif _mm_sem.acquire(blocking=False):
                return e, _mm_sem.release
        time.sleep(1.0)
    return None, None


def _glm_resting(order):
    """GLM is only resting after failed calls (the service did not refuse the model), so it will be tried again."""
    return "glm" in order and not _GLM["refused"] and time.time() < _GLM["blocked_until"] and not _ABORT[0]


def _wait_for_glm():
    left = _GLM["blocked_until"] - time.time()
    if left <= 0:
        return
    with _fb_lock:
        first = _GLM["wait_logged"] != _GLM["blocked_until"]
        _GLM["wait_logged"] = _GLM["blocked_until"]
    if first:
        log(f"no text model may be used now: waiting {int(left)} s, then GLM is tried again")
    time.sleep(left + random.random())


def cache_path(system, prompt, tag, max_tokens, model=None):
    # one file per question, whichever model answers it; the file names that model
    key = hashlib.sha1(((model or TEXT_MODEL) + "|" + system + "|" + prompt + f"|{max_tokens}").encode()).hexdigest()[:20]
    return CACHE / f"text_{tag}_{key}.json"


def ask(system, prompt, tag, max_tokens=24000, order=None, effort="low"):
    """One text call, cached. Returns (answer, model, cut_off); (None, None, cut_off) when nothing usable came back.
    cut_off = the answer ended at the token limit (the model's thinking shares it), so the caller asks for less or allows more.
    An upper-level call (upper(tag)) goes to MAP_UPPER_MODEL when that is another model than MAP_TEXT_MODEL."""
    m = model_for(tag)
    if m != TEXT_MODEL:
        return _ask_upper(system, prompt, tag, min(64000, max_tokens * room(m) // room(TEXT_MODEL)), m)      # GLM read up to 60,000 on 16 Dec
    cp = cache_path(system, prompt, tag, max_tokens)
    if cp.exists():
        d = json.loads(cp.read_text()); bump("text_cached")
        return d["text"], d["model"], d.get("cut", False)
    if _ABORT[0]:
        return None, None, False
    order = order or ENGINES
    attempt = waits = 0
    while attempt < 4:
        eng, release = _take(order)
        if eng is None:
            if waits < GLM_WAITS and _glm_resting(order):       # the service was down, not this request: wait, then its tries start afresh
                waits += 1; attempt = 0
                _wait_for_glm()
                continue
            log("text call", tag, "no engine may be used: GLM", _GLM["why"] or "ok", "| MiniMax", _FB["stopped"] or "ok")
            break
        err = None
        try:
            t0 = time.time()
            if eng == "glm":
                TH["text"].wait()
                txt, fin = _scicloud(system, prompt, max_tokens)
                _GLM.update(fails=0, refused=False)
            else:
                txt, fin = _minimax(system, prompt, max_tokens, effort)
            bump("text" if eng == "glm" else "fallback"); bump("text_seconds", int(time.time() - t0))
        except Exception as e:  # noqa: BLE001
            err = f"{type(e).__name__}: {str(e)[:160]}"
            if eng == "glm":
                now = time.time()
                if not _GLM["fails"]:
                    _GLM["first_fail"] = now
                _GLM["fails"] += 1
                if re.search(r"\b403\b|blocked|PermissionDenied", err):
                    _GLM.update(blocked_until=now + 1800, why=err[:150], refused=True)
                    log("GLM off for 30 minutes: the service refuses the model:", err[:150])
                elif _GLM["fails"] >= 3 and now - _GLM["first_fail"] >= GLM_FAIL_SPAN:
                    _GLM.update(blocked_until=now + GLM_REST, why=err[:150], fails=0, refused=False)
                    log(f"GLM rested for {int(GLM_REST)} s: no call has succeeded for {int(now - _GLM['first_fail'])} s:", err[:150])
        finally:
            release()
        if err is None:
            model = ENGINE_MODEL[eng]
            ans = txt.split("</think>")[-1].strip()
            if ans:
                cp.write_text(json.dumps({"model": model, "text": ans, "cut": fin == "length", "finish": fin}))
                _FAIL["n"] = 0
                return ans, model, fin == "length"
            if fin == "length":          # the thinking used up the whole limit: the same request would end the same way
                log("text call", tag, model, "empty answer at the token limit", max_tokens)
                return None, None, True
            err = f"empty answer (finish_reason={fin})"
        attempt += 1
        log("text call failed", tag, eng, err, f"(attempt {attempt}/4)")
        time.sleep(RETRY_PAUSE * attempt)
    _FAIL["n"] += 1
    if _FAIL["n"] >= 5 and not _ABORT[0]:
        _ABORT[0] = True
        log("ABORT: 5 text calls in a row brought nothing; GLM:", _GLM["why"] or "ok", "| MiniMax:", _FB["stopped"] or "ok")
    return None, None, False


_up_own = threading.BoundedSemaphore(max(1, UPPER_SLOTS))
_UP_TH = {}


def _service(model):
    return "gateway" if model.startswith("vllm/") else "codex" if model.startswith("codex/") else "glm"


def _ask_upper(system, prompt, tag, max_tokens, model):
    """One upper-level call to its own model: slots shared with every other user of that service on this machine, its own rate. No other
    model stands in for it: after its tries the answer is None, as for any call that brought nothing."""
    cp = cache_path(system, prompt, tag, max_tokens, model)
    if cp.exists():
        d = json.loads(cp.read_text()); bump("text_cached")
        return d["text"], d["model"], d.get("cut", False)
    svc = _service(model)
    th = _UP_TH.setdefault(svc, TH["text"] if svc == _SERVICE else Throttle(60.0 / UPPER_PER_MIN, _SH / f"{svc}.lock"))
    for attempt, pause in enumerate((15, 60, 180, 600, None), 1):
        err = None
        with _up_own:
            fh = None
            while fh is None:
                for i in random.sample(range(UPPER_SLOTS), UPPER_SLOTS):
                    f = open(_SH / f"{svc}_slot_{i}.lock", "a+")
                    try:
                        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); fh = f; break
                    except OSError:
                        f.close()
                if fh is None:
                    time.sleep(1.0)
            try:
                th.wait(); t0 = time.time()
                txt, fin = _scicloud(system, prompt, max_tokens, model)
                bump("text_upper"); bump("text_seconds", int(time.time() - t0))
            except Exception as e:  # noqa: BLE001
                err = f"{type(e).__name__}: {str(e)[:160]}"
            finally:
                fcntl.flock(fh, fcntl.LOCK_UN); fh.close()
        if err is None:
            ans = (txt or "").split("</think>")[-1].strip()
            if ans:
                cp.write_text(json.dumps({"model": model, "text": ans, "cut": fin == "length", "finish": fin}))
                return ans, model, fin == "length"
            if fin == "length":
                log("text call", tag, model, "empty answer at the token limit", max_tokens)
                return None, None, True
            err = f"empty answer (finish_reason={fin})"
        log("upper-level call failed", tag, model, err, f"(attempt {attempt}/5)")
        if pause is None or _ABORT[0]:
            break
        time.sleep(pause)
    return None, None, False


def stop_if_down(stage):
    if _ABORT[0]:
        log(f"=== stopped in {stage}: the text model is not answering; finished work is cached, rerun later")
        sys.exit(4)


def model_counts(c):
    """'scicloud/glm-5.3 (412 papers)' from a Counter of model names; empty counter -> 'no call'."""
    return ", ".join(f"{m} ({n})" for m, n in c.most_common() if m) or "no call"


def parse_json_list(t):
    """The JSON list in an answer, also when its objects stand one per line without brackets, or inside one object;
    from an answer cut off mid-list, every object that is complete."""
    if not t:
        return None
    m = re.search(r"```(?:json)?\s*(.*?)```", t, flags=re.S)
    blob = m.group(1) if m else t
    a, b = re.search(r"\[\s*[{\]]", blob), re.search(r"\{\s*\"", blob)
    if b and (not a or b.start() < a.start()):
        blob = "[" + blob[b.start():]
    elif a:
        blob = blob[a.start():]
    else:
        return None
    try:
        got = json.loads(blob[:blob.rindex("]") + 1])
        out = [o for o in got if isinstance(o, dict)]
    except ValueError:
        dec, k, out = json.JSONDecoder(), 1, []
        while True:
            while k < len(blob) and blob[k] in " \t\r\n,":
                k += 1
            try:
                obj, k = dec.raw_decode(blob, k)
            except json.JSONDecodeError:
                break
            if isinstance(obj, dict):
                out.append(obj)
        if not out:
            return None
    inner = next(iter(out[0].values())) if len(out) == 1 and len(out[0]) == 1 else None
    return [o for o in inner if isinstance(o, dict)] if isinstance(inner, list) and inner and isinstance(inner[0], dict) else out


def qnorm(t):
    t = unicodedata.normalize("NFKC", t or "")
    t = t.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", t).strip().lower()


def quote_in(quote, text):
    q, t = qnorm(quote).strip(' ."\''), qnorm(text)
    if len(q) < 12:
        return False
    if q in t:
        return True
    if "..." in q:  # ellipsis: every part must be present
        return all(p.strip() in t for p in q.split("...") if len(p.strip()) > 6)
    return False


# ------------------------------------------------------------------ stage 3: screen
SCREEN_SYS = SC.SCREEN_SYS + THINK_BRIEF


def screen_prompt(batch):
    claims = "\n".join(f"{k}: {v}" for k, v in CLAIMS.items())
    papers = "\n\n".join(f"[{i}] {r['title']} ({r.get('year')}; {r.get('venue') or 'no venue'})\nABSTRACT: {(r.get('abstract') or '(no abstract)')[:1800]}"
                         for i, r in enumerate(batch))
    return f"""Our paper's claims:
{claims}

For EACH paper below return one JSON object:
{{"i": <index>, "relevance": 0-3, "role": "threat"|"support"|"contradict"|"background"|"irrelevant",
 "claims": [claim ids it bears on], "sections": [from {SECTIONS}],
 "finding": "<one plain sentence: what the paper finds or argues, ONLY from its abstract>",
 "quote": "<an EXACT copy of 8-35 consecutive words from the abstract that supports the finding>"}}
{SC.RELEVANCE_LINE}
role "threat" = it already tests what one of our claims states (so our claim is not new); "contradict" = its findings go against one of our claims; "support" = it supports a claim; "background" = useful context.
If there is no abstract, judge from the title only, set "quote" to "" and keep relevance at most 1 unless the title alone makes it clearly central.
Return a JSON list with exactly {len(batch)} objects, nothing else.

PAPERS:
{papers}"""


STORE = OUT / "screen_store.json"
_stlock = threading.Lock()


def _apply(batch, out, store, src):
    n = 0
    for o in out or []:
        try:
            r = batch[int(o.get("i"))]
        except Exception:  # noqa: BLE001
            continue
        q = o.get("quote") or ""
        ok = quote_in(q, r["title"] + " " + (r.get("abstract") or ""))
        with _stlock:
            store[tkey(r)] = {**{k: o.get(k) for k in ("relevance", "role", "claims", "sections", "finding")}, "quote": q, "quote_ok": ok, "model": src}
        n += 1
    return n


def screen(top):
    store = json.loads(STORE.read_text()) if STORE.exists() else {}
    replayed = 0
    for size in sorted({16, SCREEN_BATCH}):      # answers already paid for (earlier run of THIS build, same scope and prompt)
        for i in range(0, len(top), size):
            g = top[i:i + size]
            cp = cache_path(SCREEN_SYS, screen_prompt(g), "screen", 40000)
            if cp.exists() and any(tkey(r) not in store for r in g):
                d = json.loads(cp.read_text())
                replayed += _apply(g, parse_json_list(d["text"]) or [], store, d["model"])
    todo = [r for r in top if tkey(r) not in store]
    log(f"screen: {len(top) - len(todo)} reused from the store ({replayed} replayed from cached answers), {len(todo)} to screen")

    def run(b):
        """One batch; papers an answer leaves out (cut off, or skipped) are asked again in halves, down to one paper."""
        got, queue = 0, [b]
        while queue and not _ABORT[0]:
            g = queue.pop(0)
            txt, model, _cut = ask(SCREEN_SYS, screen_prompt(g), "screen", 40000)
            got += _apply(g, parse_json_list(txt) or [], store, model) if model else 0
            missing = [r for r in g if tkey(r) not in store]
            if missing and len(g) > 1:
                h = (len(missing) + 1) // 2
                queue += [missing[:h], missing[h:]] if len(missing) > 1 else [missing]
            elif missing:                    # one paper alone and still no answer: a larger answer limit, once
                txt, model, _cut = ask(SCREEN_SYS, screen_prompt(g) + "\n\nReturn ONLY valid JSON.", "screen1", 60000)
                got += _apply(g, parse_json_list(txt) or [], store, model) if model else 0
                if tkey(g[0]) not in store:
                    log("screen: no answer for", g[0]["title"][:80])
        return got

    batches = [todo[i:i + SCREEN_BATCH] for i in range(0, len(todo), SCREEN_BATCH)]
    with cf.ThreadPoolExecutor(TEXT_THREADS) as ex:
        for n, _ in enumerate(ex.map(run, batches), 1):
            with _stlock:
                STORE.write_text(json.dumps(store))
            if n % 5 == 0:
                log(f"screen: {n}/{len(batches)} batches; calls {CALLS}")
    STORE.write_text(json.dumps(store))
    for r in top:
        s_ = store.get(tkey(r))
        if s_:
            r.update({"rel": s_["relevance"], "role": s_["role"], "claims": s_["claims"] or [], "sections": s_["sections"] or [],
                      "finding": s_["finding"] if s_["quote_ok"] else None, "quote": s_["quote"] if s_["quote_ok"] else None,
                      "quote_ok": s_["quote_ok"], "finding_unverified": None if s_["quote_ok"] else s_["finding"], "screen_model": s_.get("model")})
    for r in top:                       # only the claim ids and section names this map defines
        if "rel" in r:
            r["claims"], r["sections"] = claim_ids(r), sec_ids(r)
    for r in top:                       # the model sometimes writes relevance as "3"
        try:
            r["rel"] = int(r["rel"]) if r.get("rel") is not None else None
        except (TypeError, ValueError):
            r["rel"] = None
    nscr = sum(1 for r in top if r.get("rel") is not None)
    log(f"screen: {nscr}/{len(top)} screened; rel>=2: {sum(1 for r in top if (r.get('rel') or 0) >= 2)}; quotes verified: {sum(1 for r in top if r.get('quote_ok'))}; "
        f"models: {model_counts(Counter(r.get('screen_model') for r in top if r.get('screen_model')))}")
    (OUT / "screened.json").write_text(json.dumps(top))
    return top


# ------------------------------------------------------------------ stage 4: verify
def datacite(doi):
    """arXiv DOIs are registered with DataCite; returns a Crossref-shaped record (title, author, issued, container)."""
    d = cget(f"https://api.datacite.org/dois/{requests.utils.quote(doi)}", None, None, "crossref")
    a = ((d or {}).get("data") or {}).get("attributes") or {}
    if not a.get("titles"):
        return None
    return {"title": [a["titles"][0].get("title", "")], "DOI": doi, "type": "posted-content",
            "author": [{"given": c.get("givenName", ""), "family": c.get("familyName") or c.get("name", "")} for c in a.get("creators", [])],
            "issued": {"date-parts": [[a.get("publicationYear")]]}, "container-title": [a.get("publisher") or "arXiv"]}


def crossref(doi):
    d = cget(f"https://api.crossref.org/works/{requests.utils.quote(doi)}", None, None, "crossref")
    return (d or {}).get("message") if d else None


def oa_title_lookup(title, year):
    d = cget(OAW, {"filter": f"title.search:{norm(title)[:200]}", "per-page": 5, "select": OA_SEL}, None, "openalex")
    best = None
    for w in (d or {}).get("results", []) or []:
        r = row_oa(w, "oa:title")
        if r and SequenceMatcher(None, norm(r["title"]), norm(title)).ratio() > 0.9 and (not year or not r["year"] or abs(r["year"] - year) <= 1):
            best = r; break
    return best


def initials(given):
    parts = re.split(r"[\s\-]+", given or "")
    return "".join(p[0].upper() for p in parts if p and p[0].isalpha())


def cite_from_cr(m):
    au = m.get("author") or []
    names = [f"{a.get('family', '').strip()} {initials(a.get('given', ''))}".strip() for a in au if a.get("family")]
    if not names:
        names = [a.get("name", "") for a in au if a.get("name")]
    if len(names) > 6:
        astr = ", ".join(names[:1]) + " et al."
    elif len(names) > 1:
        astr = ", ".join(names[:-1]) + " and " + names[-1]
    else:
        astr = names[0] if names else "Anon."
    yr = None
    for k in ("published-print", "published-online", "issued", "created"):
        dp = (m.get(k) or {}).get("date-parts")
        if dp and dp[0] and dp[0][0]:
            yr = dp[0][0]; break
    title = html.unescape(" ".join((m.get("title") or [""])[0].split()))
    cont = (m.get("container-title") or [""])
    cont = html.unescape(cont[0]) if cont else ""
    vol, iss, pg = m.get("volume"), m.get("issue"), m.get("page") or m.get("article-number")
    typ = m.get("type")
    if typ in ("book", "monograph", "edited-book"):
        pub = m.get("publisher") or ""
        s = f"{astr} ({yr}) {title}. {pub}."
    elif typ == "book-chapter":
        s = f"{astr} ({yr}) {title}. In {cont}. {m.get('publisher') or ''}" + (f", pp. {pg}." if pg else ".")
    else:
        s = f"{astr} ({yr}) {title}. {cont}" + (f" {vol}" if vol else "") + (f", {pg}" if pg else "") + "."
    s += f" https://doi.org/{m.get('DOI')}"
    short = (au[0].get("family") if au and au[0].get("family") else (names[0] if names else "Anon.")) + \
            (" et al." if len(au) > 2 else (f" and {au[1].get('family')}" if len(au) == 2 and au[1].get("family") else "")) + f" ({yr})"
    return s, short, yr, cont, typ


def bib_from_cr(m, key):
    au = " and ".join(f"{a.get('family', '')}, {a.get('given', '')}".strip(", ") for a in (m.get("author") or []) if a.get("family"))
    yr = None
    for k in ("published-print", "published-online", "issued"):
        dp = (m.get(k) or {}).get("date-parts")
        if dp and dp[0] and dp[0][0]:
            yr = dp[0][0]; break
    typ = {"journal-article": "article", "book": "book", "book-chapter": "incollection", "monograph": "book"}.get(m.get("type"), "misc")
    f = {"author": au, "title": " ".join((m.get("title") or [""])[0].split()), "year": yr,
         ("journal" if typ == "article" else "booktitle" if typ == "incollection" else "publisher"):
             ((m.get("container-title") or [""])[0] if typ in ("article", "incollection") else m.get("publisher")),
         "volume": m.get("volume"), "number": m.get("issue"), "pages": m.get("page") or m.get("article-number"), "doi": m.get("DOI")}
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in f.items() if v)
    return f"@{typ}{{{key},\n{body}\n}}"


def verify(rows):
    cand = [r for r in rows if (r.get("rel") or 0) >= 2 or any(u["match"] in norm(r["title"]) for u in USER_FT)]
    for r in cand:
        doi = r.get("doi")
        if not doi:
            alt = title_lookup(r["title"], r.get("year"))
            if alt and alt.get("doi"):
                doi = alt["doi"]; r["doi"] = doi
        m = crossref(doi) if doi else None
        if not m and doi and doi.lower().startswith("10.48550/"):
            m = datacite(doi)
        if m:
            crt = " ".join((m.get("title") or [""])[0].split())
            sim = SequenceMatcher(None, norm(crt), norm(r["title"])).ratio()
            ok = sim > 0.8 or norm(r["title"]) in norm(crt) or norm(crt) in norm(r["title"])
            if ok:
                full, short, yr, cont, typ = cite_from_cr(m)
                r.update({"verified": "crossref", "cite": full, "short": short, "cr_year": yr, "cr_venue": cont, "cr_type": typ, "_cr": m})
                continue
            log("crossref title mismatch:", r["title"][:70], "|", crt[:70])
        u = user_entry(r)
        if u:
            r.update({"verified": "user PDF (manual citation)", "cite": u["cite"], "short": u["short"], "cr_year": u["year"], "cr_venue": u["venue"], "cr_type": "misc"})
            continue
        r["verified"] = None
    log(f"verify: {sum(1 for r in cand if r.get('verified'))}/{len(cand)} relevant entries verified via Crossref")
    return rows


# ------------------------------------------------------------------ stage 5: fulltext
FT_SYS = SC.FT_SYS + THINK_ONE


def pdf_text(r):
    url = r.get("oa_pdf")
    if not url and r.get("s2"):
        d = s2(f"paper/{r['s2']}", {"fields": "openAccessPdf"})
        url = ((d or {}).get("openAccessPdf") or {}).get("url")
    if not url:
        return None, None
    fn = PDF / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".pdf")
    if not fn.exists():
        try:
            rr = requests.get(url, headers=UA, timeout=90)
            if rr.status_code != 200 or b"%PDF" not in rr.content[:1024]:
                return None, url
            fn.write_bytes(rr.content)
        except Exception:  # noqa: BLE001
            return None, url
    try:
        import fitz
        doc = fitz.open(fn)
        return "\n".join(f"[[PAGE {i + 1}]]\n{p.get_text()}" for i, p in enumerate(doc)), url
    except Exception:  # noqa: BLE001
        return None, url


UPDF = WS / "pdfs_user"
USER_FT = []      # no author PDFs with a manual citation


def user_entry(r):
    t = norm(r["title"])
    return next((u for u in USER_FT if u["match"] in t and Path(u["pdf"]).exists()), None)


def local_pdf_text(path):
    try:
        import fitz
        doc = fitz.open(path)
        return "\n".join(f"[[PAGE {i + 1}]]\n{p.get_text()}" for i, p in enumerate(doc))
    except Exception as e:  # noqa: BLE001
        log("local pdf failed", path, type(e).__name__); return None


def claim_ids(r):
    """Claim ids a row bears on, normalized (the screen model sometimes returns 5 or '5' for 'C5'); unknown ids dropped."""
    out = []
    raw = r.get("claims") or []
    if isinstance(raw, str):
        raw = re.findall(r"[Cc]?\d+", raw)
    for k in raw:
        k = str(k).strip().upper()
        if k.isdigit():
            k = "C" + k
        if k in CLAIMS and k not in out:
            out.append(k)
    return out


def sec_ids(r):
    """Section names a row carries, normalized; names this map does not define are dropped."""
    out = []
    raw = r.get("sections") or []
    if isinstance(raw, str):
        raw = re.split(r"[,;]", raw)
    for s in raw:
        s = re.sub(r"[\s\-]+", "_", str(s).strip().lower())
        if s in SECTIONS and s not in out:
            out.append(s)
    return out


def fulltext(rows, maxn=FT_MAX):
    for r in rows:
        u = user_entry(r)
        if u:
            r["pdf_local"] = u["pdf"]; r["rel"] = max(r.get("rel") or 0, 3)
            if r.get("role") in (None, "irrelevant", "background"):
                r["role"] = "support"
    for r in rows:      # papers of the open-access harvest: their PDF is on disk
        hp = HARVEST_PDF.get((r.get("doi") or "").lower())
        if hp and Path(hp).exists() and (r.get("rel") or 0) >= 3 and r.get("verified"):
            r["pdf_local"] = hp
    user_rows = sorted([r for r in rows if r.get("pdf_local")], key=lambda r: -r.get("score", 0))
    for r in user_rows[25:]:      # at most 25 harvest papers read in full
        r.pop("pdf_local", None)
    user_rows = user_rows[:25]
    hand = []
    for r in rows:      # the hand-fetched key papers: always read
        up = USER_PDF.get((r.get("doi") or "").lower()) or next(
            (str(_HERE / "pdfs_user" / u["file"]) for u in _UP if norm(u["title"]) in norm(r["title"])), None)
        if up and r.get("verified") and r not in user_rows:
            r["pdf_local"] = up; hand.append(r)
    user_rows = hand + user_rows
    log(f"fulltext: {len(hand)} hand-fetched PDFs matched of {len(USER_PDF)}; {len(user_rows) - len(hand)} harvest PDFs")
    cand = [r for r in rows if r.get("verified") and not r.get("pdf_local") and r.get("oa_pdf") and
            (r.get("role") in ("threat", "contradict", "support") and (r.get("rel") or 0) >= 3)]
    cand.sort(key=lambda r: -r.get("score", 0))

    def read_one(r):
        if r.get("pdf_local"):
            txt, url = local_pdf_text(r["pdf_local"]), None
        else:
            txt, url = pdf_text(r)
        if not txt or len(txt) < 2000:
            r["fulltext"] = "not open access" if not url else "download failed"
            return False
        r["fulltext"] = "ok"; r["pdf_url"] = url
        ks = claim_ids(r) or list(CLAIMS)
        claims = "\n".join(f"{k}: {CLAIMS[k]}" for k in ks)
        prompt = f"""Our claims:\n{claims}\n\nFrom the full text below (pages marked [[PAGE n]]), list up to 6 findings or arguments of THIS paper that bear on our claims.
Each item: {{"claim": "<claim id>", "finding": "<plain sentence>", "direction": "same"|"opposite"|"different question",
"quote": "<EXACT copy of 10-40 consecutive words from the text>", "page": <page number>}}.
Return a JSON list only.\n\nTEXT:\n{txt[:90000]}"""
        ans, model, cut = ask(FT_SYS, prompt, "fulltext", 32000)
        out = parse_json_list(ans)
        if out is None and cut:              # the thinking ate the limit: once more with room
            ans, model, cut = ask(FT_SYS, prompt, "fulltext", 60000)
            out = parse_json_list(ans)
        out = out or []
        keep = []
        for o in out:
            q = o.get("quote") or ""
            if quote_in(q, txt):
                keep.append({k: o.get(k) for k in ("claim", "finding", "direction", "quote", "page")})
        r["ft_findings"] = keep
        r["ft_dropped"] = len(out) - len(keep)
        r["ft_model"] = model
        log(f"fulltext {r['title'][:60]}: {len(keep)} findings kept, {len(out) - len(keep)} dropped (quote not found)")
        return True

    order, limit, done, i = user_rows + cand, maxn + len(user_rows), 0, 0
    with cf.ThreadPoolExecutor(THREADS) as ex:
        while i < len(order) and done < limit:
            wave = order[i:i + max(1, min(THREADS, limit - done))]
            i += len(wave)
            done += sum(1 for ok in ex.map(read_one, wave) if ok)
    log(f"fulltext: {done} papers read in full; models: {model_counts(Counter(r.get('ft_model') for r in rows if r.get('ft_model')))}")
    return rows


# ------------------------------------------------------------------ stage 6: synthesis
SYN_SYS = SC.SYN_SYS + THINK_PLAN


def synth(rows, existing):
    ex_t = [norm(e["title"]) for e in existing]

    def already(r):
        t = norm(r["title"])
        return any(SequenceMatcher(None, t, e).ratio() > 0.88 or (len(e) > 25 and e in t) for e in ex_t)

    def pick(r):
        if not (r.get("verified") and (r.get("finding") or r.get("ft_findings"))):
            return False
        if r.get("pdf_local") or (r.get("rel") or 0) >= 3:
            return True
        return (r.get("rel") or 0) >= 2 and r.get("role") in ("threat", "contradict")
    ent = [r for r in rows if pick(r)]
    ent.sort(key=lambda r: (-(r.get("rel") or 0), {"threat": 0, "contradict": 1, "support": 2, "background": 3}.get(r.get("role"), 4), -r.get("score", 0)))
    # at least 8 entries per claim (a small literature is otherwise cut), then the best of the rest
    first = []
    for cid in CLAIMS:
        for r in [r for r in ent if cid in claim_ids(r)][:8]:
            if r not in first:
                first.append(r)
    ent = first + [r for r in ent if r not in first]      # no cap: the writer sees every verified relevant entry
    for i, r in enumerate(ent, 1):
        r["key"] = f"K{i:02d}"; r["already_cited"] = already(r)
    payload = [{"key": r["key"], "short": r["short"], "year": r.get("cr_year"), "venue": r.get("cr_venue"), "relevance": r.get("rel"), "role": r.get("role"),
                "claims": claim_ids(r), "sections": r.get("sections"), "already_cited_in_our_paper": r["already_cited"],
                "abstract_finding": r.get("finding"), "abstract_quote": r.get("quote"),
                "fulltext_findings": r.get("ft_findings") or []} for r in ent]
    claims = "\n".join(f"{k}: {v}" for k, v in CLAIMS.items())
    sections = "\n".join(f"## ({chr(97 + i)}) {h}\n{t}" for i, (h, t) in enumerate(SC.SYNTH_SECTIONS))
    prompt = f"""{SC.SYNTH_INTRO}
Our working claims:
{claims}

ENTRIES (JSON; each has a key like K07; findings come only from the paper's abstract or full text, with exact quotes):
{json.dumps(payload, ensure_ascii=False)}

Write a Markdown brief with exactly these sections:
{sections}
Rules: one line per entry, in the form "- [Kxx] what they find (from the given findings only)."; use only the keys given, never invent a paper, an author or a finding; do not cite anything that is not an entry; 60 to 120
entries in total across the sections (an entry may appear in more than one section); short, simple sentences; no em dashes."""
    md, model, cut = ask(SYN_SYS, prompt, "synth", 60000, effort=None)
    if (cut or not md) and not _ABORT[0]:          # cut off or empty: once more, asking for a shorter brief
        log("synth: the brief ended at the token limit or came back empty; asking once more for a shorter one, with light reasoning")
        md, model, cut = ask(SYN_SYS, prompt.replace("60 to 120\nentries in total", "50 to 80\nentries in total"), "synth", 60000, effort="low")
    if cut or not md:
        log("synth: the brief is incomplete (cut off at the token limit or no answer)")
        return None, ent, None
    return md, ent, model


def finalize(md, ent, rows, existing_n, brief_model):
    # some text models write bare keys (K01) instead of [K01]; bracket them so the references resolve
    md = re.sub(r"(?<![\[\w])(K\d{2,3})(?![\]\w])", r"[\1]", md or "")
    by = {r["key"]: r for r in ent}
    used = sorted(set(re.findall(r"\[(K\d{2,3})\]", md or "")))
    unknown = [k for k in used if k not in by]
    lines_out = []
    for ln in (md or "").splitlines():
        ks = re.findall(r"\[(K\d{2,3})\]", ln)
        if any(k not in by for k in ks):
            log("dropped line with unknown key:", ln[:120]); continue
        for k in ks:
            ln = ln.replace(f"[{k}]", f"{by[k]['short']} [{k}]")
        lines_out.append(ln.replace("—", ", ").replace(" – ", ", "))
    refs = [by[k] for k in used if k in by]
    refs.sort(key=lambda r: r["cite"])
    scr = Counter(r.get("screen_model") for r in rows if r.get("screen_model"))
    ftm = Counter(r.get("ft_model") for r in rows if r.get("ft_model"))
    head = f"""# Literature memory map: {SC.TITLE} ({time.strftime('%d %B %Y').lstrip('0')})

{SC.PURPOSE}
Pipeline: Semantic Scholar search ({len(QUERIES)} queries) + OpenAlex search ({len(OA_QUERIES)} queries) + {len(SEEDS)} seed papers + {len(EXTRA_DOIS)} seed DOIs + one hop of citations of {len(HOP)} key papers (citing papers from 2019 on).
Pre-filter and embedding rank ({EMBED_MODEL} via Bifrost), then screening of the top {TOPN} on title and abstract with {model_counts(scr)}; every finding needs an exact quote found in the abstract (verified for {sum(1 for r in rows if r.get('quote_ok'))}). Relevant entries verified through Crossref. Full text read for {sum(1 for r in rows if r.get('fulltext') == 'ok')} papers with {model_counts(ftm)}, quotes checked against the text. Brief written by {brief_model or 'no model (failed)'} from the verified entries, by entry key only.
Text calls: {CALLS['text']} new, {CALLS['text_cached']} from cache, {CALLS['fallback']} answered by the fallback model.
Counts: {len(rows)} ranked, {sum(1 for r in rows if (r.get('rel') or 0) >= 2)} relevant (2-3), {sum(1 for r in rows if r.get('verified'))} verified, {len(refs)} used in this brief.

"""
    qlist = ("\n\n## Queries used\n\n**Semantic Scholar (2010-2026):** " + "; ".join(QUERIES + QUERIES_TWO_STEP) +
             "\n\n**OpenAlex (title and abstract, 2022-2026):** " + "; ".join(OA_QUERIES + OA_QUERIES_TWO_STEP) +
             "\n\n**Seeds (title match):** " + "; ".join(SEEDS + SEEDS_TWO_STEP) + "\n\n**Seeds (DOI):** " + ("; ".join(EXTRA_DOIS) or "none") +
             "\n\n**Citation hop (citing papers 2019+):** " + "; ".join(HOP))
    tail = qlist + "\n\n## References (Crossref-verified)\n\n" + "\n".join(f"- [{r['key']}] {r['cite']}" for r in refs)
    return head + "\n".join(lines_out) + tail, refs, unknown


def write_table(rows, path_csv, path_json):
    cols = ["key", "rel", "role", "claims", "sections", "title", "year", "venue", "authors", "doi", "verified", "cite", "already_cited", "pdf_local",
            "finding", "quote", "quote_ok", "finding_unverified", "screen_model", "two_step", "fulltext", "ft_findings", "ft_model", "score", "sim_claim", "citations", "via"]
    with open(path_csv, "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols)
        for r in sorted(rows, key=lambda r: (-(r.get("rel") or 0), -r.get("score", 0))):
            w.writerow([json.dumps(r.get(c), ensure_ascii=False) if isinstance(r.get(c), (list, dict)) else r.get(c) for c in cols])
    path_json.write_text(json.dumps([{k: v for k, v in r.items() if k != "_cr"} for r in rows], ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--stage", default="all"); a = ap.parse_args()
    t0 = time.time(); log("=== lit_search start", SC.NAME, a.stage, "threads", THREADS, "topn", TOPN, "engines", [ENGINE_MODEL[e] for e in ENGINES],
        "screen batch", SCREEN_BATCH, "MiniMax plan counter (5h %, week %)", mm_quota(force=True) if "minimax" in ENGINES else "not used")
    rows = gather() if a.stage in ("all", "gather") or not (OUT / "gathered.json").exists() else json.loads((OUT / "gathered.json").read_text())
    if a.stage == "gather":
        return
    top = rank(rows)
    if a.stage == "rank":
        return
    top = screen(top)
    stop_if_down("screen")
    if a.stage == "screen":
        return
    top = verify(top)
    top = fulltext(top)
    stop_if_down("fulltext")
    existing = json.loads((WS / "existing_refs.json").read_text()) if (WS / "existing_refs.json").exists() else []
    md, ent, brief_model = synth(top, existing)
    stop_if_down("synth")
    if not md:
        log("=== stopped in synth: no complete brief; finished work is cached, rerun later")
        sys.exit(5)
    final, refs, unknown = finalize(md, ent, top, len(existing), brief_model)
    stem = f"LIT_SEARCH_{SC.NAME}_{time.strftime('%d%m%Y')}"
    (OUT / f"{stem}.md").write_text(final)
    (OUT / f"{stem}.bib").write_text("\n\n".join(bib_from_cr(r["_cr"], r["key"]) for r in refs if r.get("_cr")))
    for r in top:                 # BibTeX of every verified entry, for the map's references.bib (key filled in by map_evidence.py)
        if r.get("_cr"):
            r["bib"] = bib_from_cr(r["_cr"], "KEY")
    write_table(top, OUT / f"{stem}_table.csv", OUT / f"{stem}_table.json")
    models = {"ranking": EMBED_MODEL,
              "screen": model_counts(Counter(r.get("screen_model") for r in top if r.get("screen_model"))),
              "fulltext": model_counts(Counter(r.get("ft_model") for r in top if r.get("ft_model"))),
              "brief": brief_model or "failed"}
    (OUT / "models.json").write_text(json.dumps(models, indent=1))
    (OUT / "calls.json").write_text(json.dumps({**CALLS, "minimax_state": {**_FB, "quota_end": mm_quota(force=True) if "minimax" in ENGINES else None},
                                                "glm_state": _GLM}))
    log(f"=== done in {round((time.time() - t0) / 60, 1)} min; refs used {len(refs)}; unknown keys dropped {unknown}; calls {CALLS}; models {models}")


if __name__ == "__main__":
    main()
