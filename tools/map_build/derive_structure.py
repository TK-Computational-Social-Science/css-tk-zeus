#!/usr/bin/env python3
"""The structure of a literature memory map, derived from the literature (not from claims written beforehand).

Runs in the work folder of a map build, beside lit_search.py, and reuses its search, cache, model calls and quote
check. It needs out/gathered.json (the whole candidate pool of the search, before any ranking) and study.yaml (the
Zeus study file: dependent variable and its definition). Nothing here reads the scope's CLAIMS.

Stages (each cached; run again to continue):
  reviews   the field's own syntheses (reviews, meta-analyses, megastudies, handbooks and their chapters, evidence maps,
            theory syntheses) are FOUND: in the pool, by searches for review-type works, in the review journals of the
            social sciences, among book chapters, and by snowballing (the reference lists of the syntheses found and the
            works that cite them, two rounds). Every candidate is screened on the study's concept definition.
            Output: review_set.json and review_flow.json (how many each source brought, how many passed).
  read      each synthesis is READ, in full where a text can be had (a PDF at hand, a text fetched with a publisher
            key into texts_extra/, an open-access copy), else from its abstract. From each one: the typologies it sorts
            the literature by (its own categories), the propositions it calls established, contested or open, and the
            gaps it names. Every item needs a quote found in the text. Output: reviews.json and review_wanted.json
            (the most cited syntheses of which no full text could be had).
  opencode  every paper of the pool with an abstract, coded openly from the abstract: is it on the concept, what is
            varied or used to explain, which outcomes, the mechanism, the design. No category list is given.
  induce    the open codes are grouped (embeddings, clustering) and set beside the reviews' typologies: a taxonomy in
            which every category names the reviews it comes from and the number of papers behind it.
  page      out/structure/structure.md, the page to read.

    python3 derive_structure.py --stage reviews|read|opencode|induce|page|all
"""
import argparse, concurrent.futures as cf, json, re, sys, unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import yaml

import lit_search as LS

OUT = LS.OUT / "structure"; OUT.mkdir(parents=True, exist_ok=True)
STUDY = yaml.safe_load((LS.WS / "study.yaml").read_text())


def short_definition(study):
    """One sentence for the prompts: the first of concept_definition, without its sources and without the name of the concept, which stands before it in every prompt."""
    t = re.sub(r"\s*\([^()]*\b(?:19|20)\d\d[a-z]?\b[^()]*\)", "", " ".join(str(study["concept_definition"]).split()))
    t = re.split(r"(?<=[a-z)]\.)\s+(?=[A-Z])", t)[0]
    return re.sub(rf"^(?:the )?{re.escape(study['dv_name'])} (?:is|means|refers to) ", "", t, flags=re.I)


def read_inputs():
    """What the map is about, in the input file of the literature-review workflow (concept, definition, desired_direction, survey_item). With the same file on both sides, its
    steps and the map work on one concept. Without concept.json it is made from study.yaml."""
    f = LS.WS / "concept.json"
    if f.exists():
        return json.loads(f.read_text(encoding="utf-8"))
    ask, opts = STUDY.get("survey_question"), STUDY.get("response_options") or []
    return {"concept": STUDY["dv_name"], "definition": short_definition(STUDY), "desired_direction": STUDY.get("goal") or "decrease",
            "survey_item": {"question": " ".join(str(ask or "").split()), "response_options": [{"label": o, "score": n} for n, o in enumerate(opts, 1)]}}


def read_names():
    """The other names of the concept that a language model gave (concept_names.py), or none when it has not been asked for these inputs."""
    f = LS.WS / "concept_names.json"; old = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    return old["generated"]["synonyms"] if old.get("based_on") == {k: v for k, v in INPUTS.items() if k != "desired_direction"} else []


INPUTS = read_inputs()
CONCEPT, DEFINITION, OTHER_NAMES = INPUTS["concept"], INPUTS["definition"], read_names()
DV = CONCEPT + (f" (also called: {', '.join(OTHER_NAMES)})" if OTHER_NAMES else "")          # how every prompt names it
DESIGNS = ["survey experiment", "field or lab experiment", "natural or quasi-experiment", "panel", "cross-sectional survey",
           "cross-national comparison", "measurement validation", "meta-analysis", "review or theory", "text or behavioural data",
           "qualitative", "other"]
REVIEW_TITLE = re.compile(r"\b(review|meta-?analy|handbook|systematic|synthesis|state of the (art|field)|research agenda|what (do )?we know|"
                          r"progress and challenges|origins and consequences|overview|stocktaking|taking stock|megastudy)", re.I)
REVIEW_TYPES = {"Review", "MetaAnalysis"}
REVIEW_WORDS = ["review", "meta-analysis", "systematic review", "megastudy", "handbook", "evidence gap map", "evidence map",
                "scoping review", "research agenda", "synthesis"]
# Review journals of the social sciences. A search device only (where syntheses are published): no category of a map
# comes from this list, and every hit is screened like any other candidate.
REVIEW_VENUES = ["Annual Review of Political Science", "Annual Review of Psychology", "Annual Review of Sociology",
                 "Annual Review of Economics", "Annual Review of Law and Social Science", "Psychological Bulletin",
                 "Personality and Social Psychology Review", "Perspectives on Psychological Science",
                 "Psychological Science in the Public Interest", "Current Opinion in Psychology",
                 "Current Opinion in Behavioral Sciences", "Trends in Cognitive Sciences", "Behavioral and Brain Sciences",
                 "Nature Human Behaviour", "Nature Reviews Psychology", "European Review of Social Psychology",
                 "Social Issues and Policy Review", "Advances in Experimental Social Psychology", "Sociology Compass",
                 "Political Studies Review", "Journal of Economic Literature", "Journal of Economic Perspectives",
                 "Journal of Economic Surveys", "Review of Educational Research", "Educational Research Review",
                 "Campbell Systematic Reviews", "Annals of the American Academy of Political and Social Science"]
_RV = {v.lower() for v in REVIEW_VENUES}
BATCH = 10
LS.LOG = LS.WS / "derive_structure.log"          # this stage keeps its own log
log = LS.log


def key_of(r):
    return (r.get("doi") or "").lower() or "t:" + LS.tkey(r)


def load(name, default=None):
    p = OUT / name
    return json.loads(p.read_text()) if p.exists() else default


def save(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1))


def ask_list(system, prompt, tag, max_tokens=40000):
    """A JSON list from the model, asked once more when the answer cannot be read, with more room when the thinking had used it all up."""
    for extra, t in (("", tag), ("\n\nReturn ONLY valid JSON.", tag + "1")):
        ans, model, _cut = LS.ask(system, prompt + extra, t, max_tokens)
        got = LS.parse_json_list(ans)
        if got:
            return got, model
        max_tokens = max_tokens if ans else max_tokens * 3 // 2
    return [], None


def parse_object(t):
    """The JSON object in an answer: bare, in a code block, or as the only item of a list."""
    if not t:
        return None
    m = re.search(r"```(?:json)?\s*(.*?)```", t, flags=re.S)
    blob = (m.group(1) if m else t).strip()
    dec = json.JSONDecoder()
    for start in sorted({blob.find("{"), blob.find("[")} - {-1}):
        try:
            obj, _ = dec.raw_decode(blob, start)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, list):
            obj = next((o for o in obj if isinstance(o, dict)), None)
        if isinstance(obj, dict):
            return obj
    return None


def ask_obj(system, prompt, tag, max_tokens=40000):
    """One JSON object from the model, asked once more when the answer cannot be read."""
    for extra, t in (("", tag), ("\n\nReturn ONLY valid JSON.", tag + "1")):
        ans, model, _cut = LS.ask(system, prompt + extra, t, max_tokens)
        o = parse_object(ans)
        if o:
            return o, model
    return None, None


def pool():
    g = json.loads((LS.OUT / "gathered.json").read_text())
    return g if isinstance(g, list) else list(g.values())


# ------------------------------------------------------------------ stage: reviews
def search_terms():
    """Phrases the literature uses for the concept, asked from the definition (cached); the name of the variable first."""
    got, _ = ask_list("You help search the scholarly literature. Output only a JSON list.",
                      f"Concept: {DV}.\nDefinition: {DEFINITION}\n\nList 8 short search phrases (2 to 4 words) under which reviews and "
                      "meta-analyses of research on this concept are indexed, including the common synonyms and the neighbouring "
                      "terms the definition itself names. Return a JSON list of objects {\"phrase\": \"...\"}.", "terms", 6000)
    out = [CONCEPT.lower(), *OTHER_NAMES] + [str(o.get("phrase", "")).strip().lower() for o in got]
    return list(dict.fromkeys(p for p in out if 3 < len(p) < 60))[:9]


def typed(p, via):
    """A Semantic Scholar record as a row that keeps the publication types."""
    r = LS.row_s2(p or {}, via)
    if r:
        r["types"] = (p or {}).get("publicationTypes") or []
    return r


def reviewish(r):
    """Could this work be a synthesis? By its type in Semantic Scholar, its title or its venue. The screen decides."""
    v = (r.get("venue") or "").lower()
    return bool(set(r.get("types") or []) & REVIEW_TYPES or REVIEW_TITLE.search(r.get("title") or "") or v in _RV
                or any(w in v for w in ("annual review", "current opinion", "handbook", "systematic reviews")))


def s2_bulk(query, pages=2, **flt):
    """Semantic Scholar's bulk search (title and abstract; up to 1,000 works a page, most cited first)."""
    out, token = [], None
    for _ in range(pages):
        params = {"query": query, "fields": LS.S2F_NB, "year": "1995-2026", "sort": "citationCount:desc", **flt}
        if token:
            params["token"] = token
        d = LS.s2("paper/search/bulk", params)
        out += (d or {}).get("data") or []
        token = (d or {}).get("token")
        if not token:
            break
    return out


CR_SEL = "DOI,title,container-title,issued,published-print,published-online,author,is-referenced-by-count,abstract,ISBN,type"


def crossref_search(q, flt, rows=100):
    d = LS.cget("https://api.crossref.org/works", {"query.bibliographic": q, "filter": flt, "rows": rows, "select": CR_SEL}, None, "crossref")
    return ((d or {}).get("message") or {}).get("items") or []


class Candidates(dict):
    """Candidate syntheses by DOI or title; each remembers every way it was found."""

    def add(self, r, why):
        if not r or not r.get("title"):
            return None
        k = key_of(r)
        if k in self:
            c = self[k]
            c["why"] = sorted(set(c["why"]) | {why})
            for f in ("abstract", "oa_pdf", "s2", "doi", "venue", "year", "isbn"):
                c[f] = c.get(f) or r.get(f)
            c["types"] = sorted(set(c.get("types") or []) | set(r.get("types") or []))
            c["citations"] = max(c.get("citations") or 0, r.get("citations") or 0)
        else:
            self[k] = dict(r, why=[why])
        return self[k]


def harvest(cand, terms):
    """Every search for syntheses that needs no earlier result."""
    named = lambda t: any(LS.norm(q) in LS.norm(t or "") for q in terms)          # noqa: E731
    for r in pool():
        if REVIEW_TITLE.search(r.get("title") or "") or "annual review" in (r.get("venue") or "").lower():
            cand.add(r, "pool: title or venue")
    ev = LS.WS / "memory_map" / "evidence.json"
    if ev.exists():
        by = {key_of(r): r for r in pool()}
        for e in json.loads(ev.read_text())["evidence"]:
            if e.get("design") in ("review or theory", "meta-analysis"):
                cand.add(by.get((e.get("doi") or "").lower()) or {"title": e["title"], "doi": e.get("doi"), "year": e.get("year"),
                                                                   "venue": e.get("venue"), "citations": e.get("citations"), "abstract": ""},
                         "earlier map: coded as review or meta-analysis")
    seeds = LS.WS / "review_seeds.json"            # optional: syntheses named by hand, each {"title": ..., "source": who named it}
    if seeds.exists():
        for sd in json.loads(seeds.read_text()):
            c = cand.add(LS.s2_match(sd["title"]) or {"title": sd["title"], "doi": (sd.get("doi") or "").lower() or None, "abstract": ""}, "named by hand")
            if c:
                c["named"] = sd.get("source") or "by hand"
    for q in terms:                                # review-type works, by relevance
        d = LS.s2("paper/search", {"query": q, "limit": 60, "fields": LS.S2F, "year": "2000-2026", "publicationTypes": "Review,MetaAnalysis"})
        for p in (d or {}).get("data", []) or []:
            cand.add(typed(p, f"s2review:{q}"), "search: review-type works")
        d = LS.cget(LS.OAW, {"filter": f"title_and_abstract.search:{q},type:review,publication_year:2000-2026", "per-page": 50,
                             "select": LS.OA_SEL, "sort": "cited_by_count:desc"}, None, "openalex")
        for w in (d or {}).get("results", []) or []:
            cand.add(LS.row_oa(w, f"oareview:{q}"), "search: review-type works")
    anyterm = "(" + " | ".join(f'"{q}"' for q in terms) + ")"
    for p in s2_bulk(anyterm, pages=3, publicationTypes="Review,MetaAnalysis"):    # review-type works, all of them
        cand.add(typed(p, "s2bulk:typed"), "search: review-type works")
    words = "(" + " | ".join(f'"{w}"' for w in REVIEW_WORDS) + ")"
    for p in s2_bulk(f"{anyterm} + {words}", pages=2):                             # works that call themselves a review
        r = typed(p, "s2bulk:worded")
        if r and reviewish(r):
            cand.add(r, "search: review words in the title")
    for i in range(0, len(REVIEW_VENUES), 9):                                      # the review journals
        for p in s2_bulk(anyterm, pages=1, venue=",".join(REVIEW_VENUES[i:i + 9])):
            cand.add(typed(p, "s2bulk:venue"), "search: review journals")
    books = {}
    for q in terms:                                                                # handbooks and their chapters
        for it in crossref_search(q, "type:book-chapter,from-pub-date:2005", 100):
            r = LS.row_cr(it, f"cr:chapter:{q}")
            if r and (named(r["title"]) or named(r.get("venue"))):
                r["types"] = ["BookSection"]
                cand.add(r, "search: book chapters")
        for typ in ("edited-book", "book", "monograph", "reference-book"):
            for it in crossref_search(q, f"type:{typ},from-pub-date:2005", 30):
                r = LS.row_cr(it, f"cr:book:{q}")
                if r and named(r["title"]):
                    r["types"] = ["Book"]; r["isbn"] = (it.get("ISBN") or [None])[0]
                    cand.add(r, "search: books")
                    if r["isbn"] and typ in ("edited-book", "reference-book") or (r["isbn"] and "handbook" in r["title"].lower()):
                        books[r["isbn"]] = r["title"]
        for w in ("review", "meta-analysis", "systematic review"):
            for it in crossref_search(f"{q} {w}", "type:journal-article,from-pub-date:2000", 60):
                r = LS.row_cr(it, f"cr:{w}:{q}")
                if r and named(r["title"]) and REVIEW_TITLE.search(r["title"]):
                    cand.add(r, "search: review words in the title")
    for isbn, title in books.items():                                              # every chapter of a handbook on the concept
        for it in crossref_search(title, f"isbn:{isbn},type:book-chapter", 200):
            r = LS.row_cr(it, f"cr:book:{isbn}")
            if r:
                r["types"] = ["BookSection"]; r["venue"] = r.get("venue") or title
                cand.add(r, "chapter of a handbook on the concept")
    log(f"review harvest: {len(cand)} candidates ({Counter(w for r in cand.values() for w in r['why']).most_common()}); handbooks opened: {len(books)}")


def s2id(r):
    if not r.get("s2") and r.get("doi"):
        d = LS.s2(f"paper/DOI:{r['doi']}", {"fields": "title"})
        r["s2"] = (d or {}).get("paperId")
    return r.get("s2")


def snowball(sources, cand, tag):
    """From each synthesis found: the review-like works in its reference list and, for those on the concept itself, the
    review-like works that cite it (the newer syntheses). Returns the candidates that are new."""
    before = set(cand)
    for r in sources:
        pid = s2id(r)
        if not pid:
            continue
        d = LS.s2(f"paper/{pid}/references", {"fields": LS.S2F_NB, "limit": 1000})
        for e in (d or {}).get("data") or []:
            x = typed(e.get("citedPaper") or {}, f"ref:{pid}")
            if x and reviewish(x) and (x.get("year") or 0) >= 1990:
                cand.add(x, f"{tag}: reference list of a synthesis")
        if r.get("on_topic") == 3:
            for off in range(0, min(r.get("citations") or 0, 5000), 1000):
                d = LS.s2(f"paper/{pid}/citations", {"fields": LS.S2F_NB, "limit": 1000, "offset": off})
                for e in (d or {}).get("data") or []:
                    x = typed(e.get("citingPaper") or {}, f"cites:{pid}")
                    if x and reviewish(x):
                        cand.add(x, f"{tag}: cites a synthesis")
        r["snowballed"] = True
    new = [cand[k] for k in cand if k not in before]
    log(f"{tag}: {len(sources)} syntheses followed, {len(new)} new candidates")
    return new


SCREEN_SYS = "You screen works for a map of a research literature. Use ONLY the title and abstract given. Output only a JSON list." + LS.THINK_BRIEF


def screen_reviews(rows):
    """Judges the works not yet judged (the verdicts are kept in review_screen.json) and returns those that pass."""
    store = load("review_screen.json", {})
    for r in rows:
        if key_of(r) in store:
            r.update(store[key_of(r)])
    todo = [r for r in rows if "synthesis" not in r]
    todo.sort(key=lambda r: -(r.get("citations") or 0))
    _screen(todo)
    for r in todo:
        if "synthesis" in r:
            store[key_of(r)] = {k: r[k] for k in ("synthesis", "on_topic", "covers", "screen_model")}
    save("review_screen.json", store)
    kept = [r for r in rows if r.get("synthesis") and r.get("on_topic", 0) >= 2]
    log(f"review screen: {len(kept)} syntheses on the concept of {len(rows)} candidates ({len(todo)} judged now, "
        f"{sum(1 for r in rows if 'synthesis' not in r)} not judged)")
    return kept


def _screen(rows):
    def run(i0):
        b = rows[i0:i0 + 12]
        papers = "\n\n".join(f"[{i}] {r['title']} ({r.get('year')}; {r.get('venue') or 'no venue'})\nABSTRACT: {(r.get('abstract') or '(no abstract)')[:1500]}"
                             for i, r in enumerate(b))
        got, model = ask_list(SCREEN_SYS, f"""The concept: {DV}.
Definition: {DEFINITION}

For EACH work below return {{"i": <index>, "synthesis": true|false, "on_topic": 0-3, "covers": "<what literature it brings together, at most 15 words>"}}.
synthesis = true when the work brings a literature together: a narrative or systematic review, a meta-analysis, a megastudy comparing many treatments, a handbook or its chapter, or a theory article that organises earlier findings. A single empirical study is false.
on_topic: 3 = the literature it brings together is about this concept; 2 = about a directly neighbouring concept that the definition names, or about causes, consequences or treatments of this concept among other things; 1 = loosely related; 0 = unrelated.
With no abstract, judge from the title and venue.
Return a JSON list with exactly {len(b)} objects.

WORKS:
{papers}""", "revscreen")
        for o in got:
            try:
                r = b[int(o["i"])]
            except Exception:  # noqa: BLE001
                continue
            r.update(synthesis=bool(o.get("synthesis")), on_topic=int(o.get("on_topic") or 0), covers=str(o.get("covers") or "")[:160], screen_model=model)
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        list(ex.map(run, range(0, len(rows), 12)))


EXTRA = LS.WS / "texts_extra"       # full texts fetched elsewhere (publisher keys live on another machine): index.json + files


def _extra_text(doi):
    idx = EXTRA / "index.json"
    if not doi or not idx.exists():
        return None
    e = json.loads(idx.read_text()).get(doi)
    f = EXTRA / e["file"] if e else None
    if not f or not f.exists():
        return None
    return LS.local_pdf_text(str(f)) if f.suffix == ".pdf" else f.read_text(errors="replace")


def _open_copies(r):
    """Addresses of open copies beyond the one Semantic Scholar names: OpenAlex locations, preprint servers, Europe PMC."""
    doi, urls = (r.get("doi") or "").lower(), []
    m = re.match(r"10\.(31234|31235|31219|35542)/osf\.io/([a-z0-9]+)", doi)
    if m:
        urls.append(f"https://osf.io/{m.group(2)}/download")
    if doi and not LS.OA_DEAD[0]:
        d = LS.cget(f"{LS.OAW}/doi:{doi}", {"select": "best_oa_location,locations"}, None, "openalex")
        for loc in [(d or {}).get("best_oa_location") or {}] + ((d or {}).get("locations") or []):
            if loc.get("pdf_url"):
                urls.append(loc["pdf_url"])
    return list(dict.fromkeys(urls))


def _europe_pmc(doi):
    """The full text of an open-access article held by Europe PMC (XML, tags taken out)."""
    import requests
    try:
        d = requests.get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", headers=LS.UA, timeout=40,
                         params={"query": f'DOI:"{doi}"', "format": "json", "resultType": "lite"}).json()
        hit = next((x for x in (d.get("resultList") or {}).get("result") or [] if x.get("pmcid") and x.get("isOpenAccess") == "Y"), None)
        if not hit:
            return None
        x = requests.get(f"https://www.ebi.ac.uk/europepmc/webservices/rest/{hit['pmcid']}/fullTextXML", headers=LS.UA, timeout=60)
        if x.status_code != 200:
            return None
        body = re.search(r"<body.*?</body>", x.text, flags=re.S)
        t = re.sub(r"</(p|title|sec|caption)>", "\n", body.group(0) if body else "")
        return re.sub(r"[ \t]+", " ", re.sub(r"<[^>]+>", "", t))
    except Exception:  # noqa: BLE001
        return None


def letters(t):
    t = unicodedata.normalize("NFKD", unicodedata.normalize("NFKC", str(t or ""))).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"\[\[page \d+\]\]", " ", t))


def same_work(text, r):
    """The text is this work and not another one: its title stands near the top, or most words of the title and the first author do
    (a preprint often has another title). On 16 December 2026 two studies turned out to have been read from another paper's PDF: one was
    matched by the beginning of its title, for the other the address given for its open copy led to a different paper."""
    head, title = letters(text[:15000]), letters(r.get("title"))
    if re.match(r"(online)?(appendix|supplementa|supportinginformation)", head):
        return False
    if title[:50] in head:
        return True
    words = {w for w in re.findall(r"[a-z]{4,}", LS.norm(r.get("title") or ""))}
    first = str((r.get("authors") or [""])[0]).split(",")[0].split()
    who = letters(first[-1]) if first else ""
    return bool(words and who) and who in head[:4000] and sum(w in head for w in words) / len(words) >= 0.6


def whole(text):
    """More than a first page: a PDF of one page is the preview a publisher shows."""
    return bool(text) and len(text) > 4000 and not ("[[PAGE 1]]" in text and "[[PAGE 2]]" not in text)


def full_text(r):
    """The text of a work and where it came from, or (None, None). What is fetched by DOI is taken as it is; a PDF found by an address or a title has to be this work."""
    doi = (r.get("doi") or "").lower()
    path = LS.USER_PDF.get(doi) or LS.HARVEST_PDF.get(doi) or next(
        (str(LS.WS / "pdfs_user" / u["file"]) for u in LS._UP if LS.norm(u["title"]) == LS.norm(r["title"])), None)
    if path and Path(path).exists():
        t = LS.local_pdf_text(path)
        if whole(t):
            return t, "pdf at hand"
    t = _extra_text(doi)
    if whole(t):
        return t, "publisher text (fetched with a key)"
    t, _url = LS.pdf_text(r)
    if whole(t) and same_work(t, r):
        return t, "open-access pdf"
    for url in _open_copies(r):
        t, _url = LS.pdf_text({"oa_pdf": url})
        if whole(t) and same_work(t, r):
            return t, "open-access pdf"
    t = _europe_pmc(doi) if doi else None
    if t and len(t) > 4000:
        return t, "open-access text (Europe PMC)"
    return None, None


SCHEME_SYS = ("You read a work that brings a research literature together and report how IT organises that literature. "
              "Use ONLY the text given. Never add knowledge of your own. Output only a JSON list with one object." + LS.THINK_ONE)


def read_review(r):
    text, how = full_text(r)
    r["read"] = how or ("abstract" if len(r.get("abstract") or "") > 300 else None)
    body = text[:110000] if text else (r.get("abstract") or "")
    if not r["read"]:
        return r
    where = "the full text below (pages marked [[PAGE n]])" if text else "the abstract below (the full text is not at hand, so report only what the abstract itself states)"
    o, model = ask_obj(SCHEME_SYS, f"""The concept we map: {DV}.

From {where}, report as one JSON object:
{{"kind": "narrative review"|"systematic review"|"meta-analysis"|"megastudy"|"handbook"|"theory",
 "covers": "<the literature it brings together, one sentence>",
 "typologies": [{{"of": "causes"|"consequences"|"treatments"|"measures"|"dimensions of the concept"|"moderators and contexts"|"other",
                 "name": "<the work's own name for this scheme, or ''>",
                 "categories": [{{"label": "<the work's own label>", "meaning": "<one sentence, in the work's terms>", "quote": "<EXACT copy of 8 to 40 consecutive words where the work names or defines this category>", "page": <page or null>}}]}}],
 "propositions": [{{"statement": "<one plain sentence>", "status": "established"|"contested"|"open",
                   "basis": "<what the work rests it on: a meta-analytic estimate, many studies, a few studies, argument>",
                   "quote": "<EXACT copy of 8 to 40 consecutive words>", "page": <page or null>}}],
 "gaps": [{{"gap": "<what the work says is missing or should be studied next>", "quote": "<EXACT copy of 8 to 40 consecutive words>", "page": <page or null>}}]}}
typologies: every scheme by which the work sorts the literature (for example kinds of causes, kinds of treatments, kinds of consequences, components of the concept), with ALL categories of each scheme. Section headings count when they sort the literature.
propositions: up to 15, the statements the work itself makes about what the literature shows; "established" only where the work says the evidence is consistent, "contested" where it reports conflicting findings, "open" where it says it is not known.
gaps: up to 10. Leave a list empty when the text has nothing of the kind.

TEXT:
{body}""", "scheme", 48000)
    got, o = bool(o), o or {}
    dropped = 0
    for part, inner in (("typologies", "categories"), ("propositions", None), ("gaps", None)):
        items = o.get(part) if isinstance(o.get(part), list) else []
        for it in items:
            if not isinstance(it, dict):
                continue
            leaves = it.get(inner) if inner else [it]
            good = [x for x in (leaves or []) if isinstance(x, dict) and LS.quote_in(str(x.get("quote") or ""), body)]
            dropped += len(leaves or []) - len(good)
            if inner:
                it[inner] = good
        o[part] = [it for it in items if isinstance(it, dict) and ((it.get(inner) if inner else LS.quote_in(str(it.get("quote") or ""), body)))]
    r.update(scheme=o if got else None, scheme_model=model, quotes_dropped=dropped)
    log(f"review read ({r['read']}): {r['title'][:60]}: {sum(len(t.get('categories') or []) for t in o.get('typologies') or [])} categories, "
        f"{len(o.get('propositions') or [])} propositions, {len(o.get('gaps') or [])} gaps; {dropped} dropped (quote not found)")
    return r


KEEP_SET = ("key", "title", "year", "venue", "authors", "doi", "s2", "isbn", "types", "citations", "why", "named", "on_topic", "covers",
            "screen_model", "abstract", "oa_pdf")


def stage_reviews():
    """Find the syntheses: every search, the screen, then two rounds of snowballing from what passed."""
    terms = search_terms()
    log("review search terms:", "; ".join(terms))
    cand = Candidates()
    harvest(cand, terms)
    flow = {"terms": terms, "rounds": [{"round": "searches", "candidates": len(cand)}]}
    not_judged = lambda: sum(1 for r in cand.values() if "synthesis" not in r)        # noqa: E731
    kept = screen_reviews(list(cand.values()))
    flow["rounds"][0].update(passed=len(kept), not_judged=not_judged())
    for rnd in (1, 2):
        if not_judged():                 # the screen did not finish: nothing may be concluded from it, and nothing follows it
            break
        new = snowball([r for r in kept if not r.get("snowballed")], cand, f"snowball {rnd}")
        n0 = len(kept)
        kept = screen_reviews(list(cand.values()))
        flow["rounds"].append({"round": f"snowball {rnd}", "new_candidates": len(new), "candidates": len(cand), "passed": len(kept),
                               "new_passed": len(kept) - n0, "not_judged": not_judged()})
        if len(kept) == n0:
            break
    prev = {key_of(r): r["key"] for r in (load("review_set.json") or load("reviews.json") or []) if r.get("key")}
    nxt = max([int(k[1:]) for k in prev.values()] or [0])
    kept.sort(key=lambda r: (-r.get("on_topic", 0), -(r.get("citations") or 0)))
    for r in kept:
        if key_of(r) in prev:
            r["key"] = prev[key_of(r)]
        else:
            nxt += 1; r["key"] = f"R{nxt:02d}"
    save("review_set.json", [{k: r.get(k) for k in KEEP_SET} for r in kept])
    flow.update(candidates=len(cand), judged_a_synthesis=sum(1 for r in cand.values() if r.get("synthesis")),
                syntheses_on_the_concept=len(kept), on_the_concept_itself=sum(1 for r in kept if r.get("on_topic") == 3),
                by_route=dict(Counter(w.split(": ")[-1] if w.startswith("snowball") else w for r in kept for w in r["why"]).most_common()),
                candidates_by_route=dict(Counter(w.split(": ")[-1] if w.startswith("snowball") else w for r in cand.values() for w in r["why"]).most_common()),
                named_by_hand_not_passed=[r["title"] for r in cand.values() if r.get("named") and r not in kept])
    flow.update(not_judged=not_judged(), complete=not not_judged())
    save("review_flow.json", flow)
    log(f"reviews: {len(kept)} syntheses on the concept ({flow['on_the_concept_itself']} on the concept itself) of {len(cand)} candidates; "
        f"by route {flow['by_route']}")
    if not_judged():
        log(f"=== reviews NOT FINISHED: {not_judged()} candidates were not judged (the text model did not answer); "
            "what is judged is kept, rerun the stage to go on")
        sys.exit(3)


def stage_read():
    """Read every synthesis of review_set.json: in full where a text can be had, else from the abstract."""
    kept = load("review_set.json") or []
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        kept = list(ex.map(read_review, kept))
    keep = tuple(k for k in KEEP_SET if k not in ("abstract", "oa_pdf")) + ("read", "scheme", "scheme_model", "quotes_dropped")
    save("reviews.json", [{k: r.get(k) for k in keep} for r in kept])
    full = lambda r: r.get("read") not in (None, "abstract")                       # noqa: E731
    save("review_wanted.json", [{k: r.get(k) for k in ("key", "title", "year", "venue", "doi", "citations", "on_topic", "read")}
                                for r in sorted(kept, key=lambda r: (-r.get("on_topic", 0), -(r.get("citations") or 0))) if not full(r)])
    n = Counter(r.get("read") or "nothing to read" for r in kept)
    items = Counter()
    for r in kept:
        sc = r.get("scheme") or {}
        items["categories"] += sum(len(t.get("categories") or []) for t in sc.get("typologies") or [])
        items["propositions"] += len(sc.get("propositions") or []); items["gaps"] += len(sc.get("gaps") or [])
        items["quotes not found"] += r.get("quotes_dropped") or 0
    log(f"read: {len(kept)} syntheses; how read: {dict(n)}; in full {sum(1 for r in kept if full(r))}; "
        f"with something extracted: {sum(1 for r in kept if any((r.get('scheme') or {}).get(k) for k in ('typologies', 'propositions', 'gaps')))}; items {dict(items)}")


# ------------------------------------------------------------------ stage: opencode
CODE_SYS = "You code abstracts for a map of a research literature. Use ONLY the abstract given. Output only a JSON list." + LS.THINK_BRIEF


def stage_opencode():
    rows = [r for r in pool() if len(r.get("abstract") or "") >= 200]
    store = load("opencodes.json", {})

    def run(i0):
        b = [r for r in rows[i0:i0 + BATCH]]
        if all(key_of(r) in store for r in b):
            return 0
        papers = "\n\n".join(f"[{i}] {r['title']} ({r.get('year')}; {r.get('venue') or 'no venue'})\nABSTRACT: {r['abstract'][:1700]}" for i, r in enumerate(b))
        got, model = ask_list(CODE_SYS, f"""The concept: {DV}.
Definition: {DEFINITION}

For EACH paper below return one JSON object:
{{"i": <index>, "on_topic": 0-3, "kind": "empirical"|"synthesis"|"theory"|"method"|"other",
 "role_of_concept": "outcome"|"explanatory"|"both"|"context"|"none",
 "explains": [<what the paper varies, manipulates, compares or uses to explain; 2 to 6 words each, in plain general terms; at most 4>],
 "outcomes": [<what is explained or measured as a result; 2 to 6 words each; at most 4>],
 "treatment": <true when the paper tests something meant to change the outcome (a message, an intervention, a programme, an experience); else false>,
 "mechanism": "<the process proposed or tested, at most 10 words, or null>",
 "design": <one of {DESIGNS}>, "where": "<countries or 'not stated'>"}}
on_topic: 3 = the concept as defined is the outcome or the explanatory factor of the paper; 2 = a directly neighbouring concept that the definition names is; 1 = loosely related; 0 = unrelated.
role_of_concept: the place the concept has in the paper.
Write "explains" and "outcomes" as a reader would index them (for example "cross-party contact", "elite cues", "social media use", "support for democratic norms"), not as full sentences and not with the paper's sample or country.
Return a JSON list with exactly {len(b)} objects.

PAPERS:
{papers}""", "opencode")
        n = 0
        for o in got:
            try:
                r = b[int(o["i"])]
            except Exception:  # noqa: BLE001
                continue
            store[key_of(r)] = {"title": r["title"], "year": r.get("year"), "venue": r.get("venue"), "doi": r.get("doi"), "citations": r.get("citations"),
                                "on_topic": int(o.get("on_topic") or 0), "kind": o.get("kind"), "role_of_concept": o.get("role_of_concept"),
                                "explains": [str(x).strip().lower() for x in (o.get("explains") or []) if str(x).strip()][:4],
                                "outcomes": [str(x).strip().lower() for x in (o.get("outcomes") or []) if str(x).strip()][:4],
                                "treatment": bool(o.get("treatment")), "mechanism": o.get("mechanism"),
                                "design": o.get("design") if o.get("design") in DESIGNS else "other", "where": o.get("where"), "model": model}
            n += 1
        return n
    done = 0
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        for j, n in enumerate(ex.map(run, range(0, len(rows), BATCH))):
            done += n
            if j % 20 == 19:
                save("opencodes.json", store); log(f"opencode: {len(store)} of {len(rows)} papers coded")
            if LS._ABORT[0]:
                break
    save("opencodes.json", store)
    c = Counter(v["on_topic"] for v in store.values())
    log(f"opencode: {len(store)} of {len(rows)} papers coded; on_topic {dict(sorted(c.items()))}; models {Counter(v['model'] for v in store.values()).most_common()}")


# ------------------------------------------------------------------ stage: induce
def centered(X):
    """Embeddings with their common part taken out: short phrases of one field all lie close together, so raw cosines hardly differ."""
    import numpy as np
    X = np.asarray(X, dtype=float); X = X - X.mean(axis=0, keepdims=True)
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)


def clusters(texts, per_group, floor):
    """Cluster numbers for texts grouped by meaning (embeddings, average linkage on cosine distance; about per_group a cluster)."""
    from sklearn.cluster import AgglomerativeClustering
    if len(texts) < 3:
        return list(range(len(texts)))
    n = min(len(texts) - 1, max(floor, len(texts) // per_group))
    return [int(c) for c in AgglomerativeClustering(n_clusters=max(2, n), metric="cosine", linkage="average").fit_predict(centered(LS.embed(texts)))]


def cluster_labels(counts, per_group=7):
    """Index terms grouped by meaning. counts: term -> set of papers."""
    labels = sorted(counts)
    groups = defaultdict(list)
    for l, c in zip(labels, clusters(labels, per_group, 20)):
        groups[c].append(l)
    out = []
    for members in groups.values():
        papers = set().union(*(counts[m] for m in members))
        members.sort(key=lambda m: -len(counts[m]))
        out.append({"labels": members, "papers": sorted(papers)})
    out.sort(key=lambda g: -len(g["papers"]))
    for i, g in enumerate(out, 1):
        g["id"] = f"G{i:03d}"
    return out


SIDES = {"treatments": ("T", ("treatments",), "what is done to change the outcome: interventions, messages, programmes and experiences that studies test"),
         "causes": ("X", ("causes", "moderators and contexts"), "what studies use to explain the outcome without testing a treatment: causes, correlates, conditions and contexts"),
         "outcomes": ("Y", ("consequences", "measures", "dimensions of the concept"), "what is explained or measured as a result: the concept itself in its forms and measures, and what follows from it")}
NAME_SYS = ("You name the categories of a map of a research literature. Each bundle below was put together by similarity of meaning. "
            "Use ONLY the items given; add nothing of your own. Output only a JSON list." + LS.THINK_BRIEF)


def name_bundles(side, items, per_bundle, tag, source):
    """Items (each with id and text) bundled by meaning; a model names each bundle and takes out what does not belong.
    Returns (bundles as {label, meaning, items}, items left out, models)."""
    what = SIDES[side][2]
    bundles = defaultdict(list)
    for it, c in zip(items, clusters([it["text"] for it in items], per_bundle, 6)):
        bundles[c].append(it)
    bundles = sorted(bundles.values(), key=lambda b: -len(b))
    named, left, models = [], [], Counter()

    def run(i0):
        part = bundles[i0:i0 + 6]
        body = "\n\n".join(f"BUNDLE {k}\n" + "\n".join(f"- {it['id']} {it['text'][:280]}" for it in b) for k, b in enumerate(part))
        got, model = ask_list(NAME_SYS, f"""The concept we map: {DV}. This side of the map: {what}.
The items are {source}.

For EACH bundle return {{"bundle": <number>, "label": "<a few plain words; where the items share a label, that label>",
"meaning": "<one sentence>", "misfits": [<ids of items that do not belong with the rest of the bundle>], "off_side": true|false}}
off_side = true when the bundle is not about this side of the map at all (method terms, sample descriptions, or another side).
Return a JSON list with exactly {len(part)} objects.

{body}""", tag, 24000)
        return part, got, model
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        for part, got, model in ex.map(run, range(0, len(bundles), 6)):
            models[model] += 1
            seen = set()
            for o in got:
                try:
                    k = int(o["bundle"]); b = part[k]
                except Exception:  # noqa: BLE001
                    continue
                if k in seen:
                    continue
                seen.add(k)
                bad = {x for x in (o.get("misfits") or []) if isinstance(x, str)}
                keep = [it for it in b if it["id"] not in bad]
                left += [it for it in b if it["id"] in bad]
                if o.get("off_side") or not keep:
                    left += keep
                else:
                    named.append({"label": str(o.get("label") or "").strip(), "meaning": str(o.get("meaning") or "").strip(), "items": keep})
            left += [it for k, b in enumerate(part) if k not in seen for it in b]          # bundles the answer skipped
    return named, left, models


def attach(side, cats, groups, tag):
    """Each group of index terms goes to the ONE category of the reviews that covers it, or to none. Returns group id -> category id."""
    listing = "\n".join(f"{c['id']} {c['label']}: {c['meaning']}" for c in cats)
    ids = {c["id"] for c in cats}
    out, models = {}, Counter()

    def run(i0):
        part = groups[i0:i0 + 30]
        body = "\n".join(f"{g['id']} ({len(g['papers'])} papers): {'; '.join(g['labels'][:6])}" for g in part)
        return ask_list("You place groups of papers into the categories of a map of a research literature. Output only a JSON list." + LS.THINK_BRIEF,
                        f"""The concept we map: {DV}. This side of the map: {SIDES[side][2]}.

CATEGORIES (taken from the field's own reviews):
{listing}

GROUPS (index terms taken from papers, grouped by meaning):
{body}

For EACH group return {{"group": "<group id>", "category": "<id of the ONE category that covers it, or null>", "off_side": true|false}}
category = null when no category covers the group: do not force a fit.
off_side = true when the group is not about this side of the map at all (method terms, sample descriptions, or another side).
Return a JSON list with exactly {len(part)} objects.""", tag, 24000)
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        for got, model in ex.map(run, range(0, len(groups), 30)):
            models[model] += 1
            for o in got:
                g = str(o.get("group") or "")
                out[g] = "off" if o.get("off_side") else (o.get("category") if o.get("category") in ids else None)
    return out, models


def backbone(side, cats, reviews):
    """Which published scheme can carry the families of this side? Every scheme of this side taken from a synthesis on the
    concept itself that was read in full is tried: the categories are sorted into the scheme's own categories or left outside,
    and the scheme that holds the largest share of the papers is the one adopted. All the trials are kept."""
    kinds = SIDES[side][1]
    cand = [(r, t) for r in reviews if r.get("on_topic") == 3 and r.get("read") not in (None, "abstract")
            for t in ((r.get("scheme") or {}).get("typologies") or []) if t.get("of") in kinds and 3 <= len(t.get("categories") or []) <= 15]
    listing = "\n".join(f"{c['id']} {c['label']}: {c['meaning']}" for c in cats)
    total = len(set().union(*(set(c["papers"]) for c in cats))) if cats else 0

    def run(rt):
        r, t = rt
        scheme = "\n".join(f"{k}. {c['label']}: {c.get('meaning') or ''}" for k, c in enumerate(t["categories"], 1))
        got, model = ask_list("You sort the categories of a map of a research literature into a published scheme. Output only a JSON list." + LS.THINK_BRIEF,
                              f"""The concept we map: {DV}. This side of the map: {SIDES[side][2]}.

SCHEME (the categories of one published review, in its own words):
{scheme}

CATEGORIES of the map:
{listing}

For EACH category of the map return {{"id": "<category id>", "place": <the number of the ONE scheme category it falls under, or null>}}
place = null when the scheme has no category for it: do not force a fit.
Return a JSON list with exactly {len(cats)} objects.""", f"backbone_{side}", 24000)
        place = {}
        for o in got:
            try:
                k = int(o["place"])
            except Exception:  # noqa: BLE001
                continue
            if 1 <= k <= len(t["categories"]):
                place[str(o.get("id"))] = k
        held = set().union(*[set(c["papers"]) for c in cats if c["id"] in place]) if place else set()
        return {"review": r["key"], "scheme_of": t.get("of"), "name": t.get("name") or "", "labels": [c["label"] for c in t["categories"]],
                "categories_placed": len(place), "papers_held": len(held), "share_of_papers": round(len(held) / total, 3) if total else 0.0,
                "citations": r.get("citations") or 0, "place": place}
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        trials = list(ex.map(run, cand))
    trials.sort(key=lambda b: (-b["share_of_papers"], -b["categories_placed"], -b["citations"]))
    return trials


def build_side(side, reviews, counts):
    """One side of the map. First the categories the field's reviews use (their own categories, bundled by meaning and named);
    then every group of papers is placed in one of them or in none; the groups no review category covers are named apart;
    last, the families are those of the published scheme that holds the most papers."""
    prefix, kinds, _what = SIDES[side]
    groups = cluster_labels(counts) if counts else []
    ritems = [{"id": f"R{i:03d}", "text": f"{c['label']}: {c.get('meaning') or ''} (review {r['key']})", "review": r["key"], "of": t.get("of"),
               "label": c["label"], "quote": c.get("quote"), "page": c.get("page")}
              for i, (r, t, c) in enumerate(((r, t, c) for r in reviews for t in ((r.get("scheme") or {}).get("typologies") or []) if t.get("of") in kinds
                                             for c in (t.get("categories") or []) if c.get("label")), 1)]
    models = Counter()
    named, rleft, m = name_bundles(side, ritems, 5, f"revcats_{side}", "categories that the field's own reviews use, each with the review that uses it") if ritems else ([], [], Counter())
    models += m
    cats = [{"id": f"c{i}", "label": b["label"], "meaning": b["meaning"], "named_by_reviews": True,
             "review_categories": [{k: it.get(k) for k in ("review", "label", "of", "quote", "page")} for it in b["items"]],
             "reviews": sorted({it["review"] for it in b["items"]}), "groups": [], "terms": [], "papers": []} for i, b in enumerate(named, 1)]
    where, m = attach(side, cats, groups, f"attach_{side}") if cats and groups else ({}, Counter())
    models += m
    by = {c["id"]: c for c in cats}
    for g in groups:
        c = by.get(where.get(g["id"]))
        if c:
            c["groups"].append(g["id"]); c["terms"] += g["labels"][:4]; c["papers"] = sorted(set(c["papers"]) | set(g["papers"]))
    rest = [g for g in groups if where.get(g["id"]) is None and len(g["papers"]) >= 3]
    gitems = [{"id": g["id"], "text": f"({len(g['papers'])} papers) " + "; ".join(g["labels"][:6]), "group": g} for g in rest]
    extra, gleft, m = name_bundles(side, gitems, 4, f"restcats_{side}", "groups of index terms taken from papers that no category of the field's reviews covers") if len(gitems) >= 2 else ([], gitems, Counter())
    models += m
    for b in extra:
        gs = [it["group"] for it in b["items"]]
        cats.append({"id": "n", "label": b["label"], "meaning": b["meaning"], "named_by_reviews": False, "review_categories": [], "reviews": [],
                     "groups": [g["id"] for g in gs], "terms": [l for g in gs for l in g["labels"][:4]], "papers": sorted(set().union(*(set(g["papers"]) for g in gs)))})
    cats.sort(key=lambda c: (-len(c["papers"]), -len(c["reviews"])))
    for i, c in enumerate(cats, 1):
        c["id"] = f"{prefix}{i:02d}"; c["terms"] = c["terms"][:14]
    trials = backbone(side, cats, reviews) if cats else []
    best = trials[0] if trials and trials[0]["share_of_papers"] > 0 else None
    for c in cats:
        k = (best or {}).get("place", {}).get(c["id"])
        c["family"] = best["labels"][k - 1] if k else ("outside the adopted scheme" if best else "no scheme adopted")
    placed = set().union(*(set(c["papers"]) for c in cats)) if cats else set()
    allp = set().union(*counts.values()) if counts else set()
    info = {"categories": cats, "index_terms": len(counts), "groups": len(groups), "review_categories": len(ritems),
            "review_categories_left_out": [{k: it.get(k) for k in ("review", "label", "of")} for it in rleft],
            "groups_off_side": sum(1 for g in groups if where.get(g["id"]) == "off"),
            "groups_not_placed": [{"id": it["id"], "papers": len(it["group"]["papers"]), "terms": it["group"]["labels"][:6]} for it in gleft] +
                                 [{"id": g["id"], "papers": len(g["papers"]), "terms": g["labels"][:6]} for g in groups if where.get(g["id"]) is None and len(g["papers"]) < 3],
            "papers": len(allp), "papers_in_a_category": len(placed & allp),
            "papers_in_a_review_category": len(set().union(*[set(c["papers"]) for c in cats if c["named_by_reviews"]]) if cats else set()),
            "adopted_scheme": ({k: best[k] for k in ("review", "scheme_of", "name", "labels", "categories_placed", "papers_held", "share_of_papers")} if best else None),
            "schemes_tried": [{k: b[k] for k in ("review", "scheme_of", "name", "labels", "categories_placed", "papers_held", "share_of_papers", "citations")} for b in trials],
            "model": ", ".join(sorted(x for x in models if x))}
    log(f"side {side}: {len(cats)} categories ({sum(1 for c in cats if c['named_by_reviews'])} from {len(ritems)} review categories, "
        f"{sum(1 for c in cats if not c['named_by_reviews'])} that no review names); {len(counts)} index terms in {len(groups)} groups; "
        f"papers in a category {info['papers_in_a_category']} of {info['papers']} ({info['papers_in_a_review_category']} in a category the reviews name); "
        f"schemes tried {len(trials)}, adopted: {(best or {}).get('review')} {(best or {}).get('labels')} holding {(best or {}).get('share_of_papers')}")
    return info


def merged_propositions(reviews):
    """The reviews' propositions, those of like wording put together (complete linkage, so every pair in a group is close);
    no model: the wording shown is that of the most cited review, and each review's own sentence and quote are kept."""
    from sklearn.cluster import AgglomerativeClustering
    props = [dict(p, review=r["key"], cites=r.get("citations") or 0) for r in reviews for p in ((r.get("scheme") or {}).get("propositions") or [])
             if isinstance(p, dict) and p.get("statement")]
    if len(props) < 3:
        return [dict(p, reviews=[p["review"]], statuses={p.get("status"): 1}, said=[p]) for p in props]
    X = centered(LS.embed([p["statement"] for p in props]))
    lab = AgglomerativeClustering(n_clusters=max(3, int(len(props) * 0.7)), metric="cosine", linkage="complete").fit_predict(X)
    groups = defaultdict(list)
    for p, c in zip(props, lab):
        groups[int(c)].append(p)
    out = []
    for g in groups.values():
        g.sort(key=lambda p: -p["cites"])
        st = Counter(p.get("status") for p in g)
        status = "contested" if (st.get("contested") or (st.get("established") and st.get("open"))) and len(st) > 1 else st.most_common(1)[0][0]
        out.append({"statement": g[0]["statement"], "status": status, "statuses": dict(st), "reviews": sorted({p["review"] for p in g}),
                    "said": [{k: p.get(k) for k in ("review", "statement", "status", "basis", "quote", "page")} for p in g]})
    out.sort(key=lambda o: (-len(o["reviews"]), o["statement"]))
    return out


def stage_induce():
    reviews = load("reviews.json", []); codes = load("opencodes.json", {})
    on = {k: v for k, v in codes.items() if v["on_topic"] >= 2}
    counts = {side: defaultdict(set) for side in SIDES}
    for k, v in on.items():
        for l in v["explains"]:
            if 2 < len(l) < 70:
                counts["treatments" if v["treatment"] else "causes"][l].add(k)
        for l in v["outcomes"]:
            if 2 < len(l) < 70:
                counts["outcomes"][l].add(k)
    sides = {side: build_side(side, reviews, counts[side]) for side in SIDES}
    has = {side: defaultdict(set) for side in SIDES}
    for side in SIDES:
        for c in sides[side]["categories"]:
            for pp in c["papers"]:
                has[side][pp].add(c["id"])
    cell = defaultdict(lambda: {"papers": [], "experiments": 0})
    for k, v in on.items():
        for x in has["treatments"][k] | has["causes"][k]:
            for y in has["outcomes"][k]:
                c = cell[f"{x}|{y}"]; c["papers"].append(k)
                c["experiments"] += v["design"] in ("survey experiment", "field or lab experiment", "natural or quasi-experiment")
    other = Counter(t.get("of") for r in reviews for t in ((r.get("scheme") or {}).get("typologies") or []))
    rows = len(sides["treatments"]["categories"]) + len(sides["causes"]["categories"])
    save("structure.json", {"concept": CONCEPT, "definition": DEFINITION, "papers_coded": len(codes), "papers_on_concept": len(on),
                            "reviews": len(reviews), "reviews_read_in_full": sum(1 for r in reviews if r.get("read") not in (None, "abstract")),
                            "reviews_how_read": dict(Counter(r.get("read") or "nothing to read" for r in reviews)),
                            "review_schemes_by_kind": dict(other), "sides": sides, "cells": cell, "propositions": merged_propositions(reviews),
                            "gaps_named_by_reviews": [dict(g, review=r["key"]) for r in reviews for g in ((r.get("scheme") or {}).get("gaps") or [])]})
    log(f"induce: structure.json written; {len(cell)} cells hold papers of {rows * len(sides['outcomes']['categories'])} possible")


# ------------------------------------------------------------------ stage: page
def stage_page():
    S = load("structure.json"); reviews = load("reviews.json", []); flow = load("review_flow.json", {})
    R = {r["key"]: r for r in reviews}
    cite = lambda k: f"{(R[k].get('authors') or ['?'])[0].split()[-1]}{' et al.' if len(R[k].get('authors') or []) > 2 else ''} {R[k].get('year')} [{k}]"      # noqa: E731
    L = [f"# Structure of the literature on {S['concept'].lower()}, derived from the literature", "",
         f"Derived from {S['reviews']} reviews, meta-analyses and other syntheses of the field ({S['reviews_read_in_full']} read in full, the rest from "
         f"their abstracts) and from {S['papers_coded']} papers coded openly from their abstracts, {S['papers_on_concept']} of them on the concept. "
         "No category here was written beforehand. A category is first of all one that the field's reviews use (named with each review that "
         "uses it); the papers are then placed in those categories; what the papers study and no review names is listed apart. The families "
         "are those of one published scheme: the one that holds the largest share of the papers.", ""]
    if flow:
        L += ["## How the syntheses were found", "", f"Search terms, taken from the definition: {'; '.join(flow.get('terms') or [])}.", ""] + \
             [f"- {x['round']}: {x.get('candidates')} candidates in all, {x.get('passed')} passed the screen" for x in flow.get("rounds") or []] + \
             ["", "Syntheses that passed, by the route that found them (a work can have several): " +
              "; ".join(f"{k} {v}" for k, v in (flow.get("by_route") or {}).items()) + ".",
              "How they were read: " + "; ".join(f"{k} {v}" for k, v in (S.get("reviews_how_read") or {}).items()) + ".", ""]
    titles = {"treatments": "Rows, part 1: what is done to change it (treatments)", "causes": "Rows, part 2: what is used to explain it (causes, correlates, contexts)",
              "outcomes": "Columns: what is explained or measured"}
    for side in SIDES:
        I = S["sides"][side]; cats = I["categories"]
        L += [f"## {titles[side]}", "",
              f"{len(cats)} categories: {sum(1 for c in cats if c['named_by_reviews'])} that the reviews use (from {I['review_categories']} categories in their own "
              f"schemes) and {sum(1 for c in cats if not c['named_by_reviews'])} that the papers study and no review names. Papers with an index term on this side: "
              f"{I['papers']}; in a category: {I['papers_in_a_category']}; in a category the reviews name: {I['papers_in_a_review_category']}. Model: {I['model']}.", ""]
        if I.get("adopted_scheme"):
            a = I["adopted_scheme"]
            L += [f"Families: the scheme of {cite(a['review']) if a['review'] in R else a['review']} ({'; '.join(a['labels'])}), which holds "
                  f"{round(100 * a['share_of_papers'])}% of the papers that have a category. Other published schemes tried:", ""] + \
                 [f"- {cite(b['review']) if b['review'] in R else b['review']} ({b['scheme_of']}): {'; '.join(b['labels'])[:230]}: {round(100 * b['share_of_papers'])}% of the papers"
                  for b in I["schemes_tried"][1:9]] + [""]
        fam = defaultdict(list)
        for c in cats:
            fam[c["family"]].append(c)
        for f, cs in sorted(fam.items(), key=lambda kv: (kv[0].startswith(("outside", "no scheme")), -sum(len(c["papers"]) for c in kv[1]))):
            L += [f"### {f}", ""]
            for c in sorted(cs, key=lambda c: -len(c["papers"])):
                src = "; ".join(sorted({f"{cite(x['review'])}: \"{x['label']}\"" for x in c["review_categories"] if x["review"] in R}))
                L.append(f"- **{c['id']} {c['label']}** ({len(c['papers'])} papers; {len(c['reviews'])} reviews). {c['meaning']} " +
                         (f"Reviews: {src}." if src else "NO REVIEW NAMES IT: the category comes from the papers alone.") +
                         (f" Terms in the papers: {', '.join(c['terms'][:8])}." if c["terms"] else " No paper of the pool falls here."))
            L.append("")
    X = [c for side in ("treatments", "causes") for c in S["sides"][side]["categories"]]; Y = S["sides"]["outcomes"]["categories"]
    lab = {c["id"]: c["label"] for c in X + Y}
    full = sorted(((k, v) for k, v in S["cells"].items()), key=lambda kv: -len(kv[1]["papers"]))
    L += ["## The cells", "", f"{len(full)} of {len(X) * len(Y)} cells hold at least one paper. The fullest:", ""] + \
         [f"- {lab.get(k.split('|')[0])} x {lab.get(k.split('|')[1])}: {len(v['papers'])} papers, {v['experiments']} of them experiments" for k, v in full[:25]] + [""]
    thin = [(c, sum(len(v["papers"]) for k, v in S["cells"].items() if k.split("|")[0] == c["id"])) for c in X if c["named_by_reviews"]]
    L += ["Rows that the reviews name and few papers of the pool study (candidate gaps): " +
          "; ".join(f"{c['label']} ({len(c['papers'])} papers, {len(c['reviews'])} reviews)" for c, _n in sorted(thin, key=lambda t: len(t[0]["papers"]))[:20]) + ".", ""]
    L += ["## What the reviews say is established, contested and open", "",
          "Statements of the reviews, grouped where several say the same; the wording is that of the most cited review.", ""]
    for st in ("established", "contested", "open"):
        ps = [pp for pp in S["propositions"] if pp["status"] == st]
        L += [f"### {st.capitalize()} ({len(ps)})", ""] + [f"- {pp['statement']} ({', '.join(cite(k) for k in pp['reviews'] if k in R)})" for pp in ps[:60]] + [""]
    L += [f"## Gaps the reviews name ({len(S['gaps_named_by_reviews'])})", ""] + [f"- {g['gap']} ({cite(g['review'])})" for g in S["gaps_named_by_reviews"] if g["review"] in R][:80] + [""]
    L += ["## The reviews", ""] + [f"- [{r['key']}] {', '.join((r.get('authors') or [])[:3])}{' et al.' if len(r.get('authors') or []) > 3 else ''} ({r.get('year')}) "
                                   f"{r['title']}. {r.get('venue') or ''}. Read: {r.get('read') or 'nothing to read'}; "
                                   f"{sum(len(t.get('categories') or []) for t in ((r.get('scheme') or {}).get('typologies') or []))} categories, "
                                   f"{len((r.get('scheme') or {}).get('propositions') or [])} propositions." for r in reviews] + [""]
    (OUT / "structure.md").write_text("\n".join(L))
    log(f"page: {OUT / 'structure.md'} ({len(L)} lines)")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--stage", default="all"); a = ap.parse_args()
    if a.stage in ("reviews", "all"):
        stage_reviews()
    if a.stage in ("read", "all"):
        stage_read()
    if a.stage in ("opencode", "all"):
        stage_opencode()
    if a.stage in ("induce", "all"):
        stage_induce()
    if a.stage in ("page", "all"):
        stage_page()
    log("derive_structure", a.stage, "done; calls", json.dumps(LS.CALLS))


if __name__ == "__main__":
    main()
