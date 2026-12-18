#!/usr/bin/env python3
"""The memory map behind the address of Semantic Scholar: the literature-review workflow retrieves from the map, with its own code.

    python3 search_service.py <map> [--port 8078] [--offline]        # serve
    python3 search_service.py <map> --fill                           # bring every paper that names the concept into the map's pool

A search is answered with the map's own papers that match it, and with what Semantic Scholar returned for the same search. Semantic Scholar is asked once
per search; the answer is kept, so the pool grows with every idea that is reviewed and the next run needs no network (--offline never asks).
Answers have the form of the real service: paper/search/bulk, paper/search, paper/search/match, paper/batch, paper/<id>, snippet/search, recommendations.

In the workflow, two lines of R/semantic_scholar_lit_review.R change (without the variables everything stays as it is):
    S2_GRAPH <- Sys.getenv("S2_GRAPH", "https://api.semanticscholar.org/graph/v1")
    S2_REC   <- Sys.getenv("S2_REC", "https://api.semanticscholar.org/recommendations/v1")
and the run starts with S2_GRAPH=http://127.0.0.1:8078/graph/v1 S2_REC=http://127.0.0.1:8078/recommendations/v1

<map>/pool.csv (published) has the ids, titles and citations. Abstracts are publishers' texts: they stay in the cache folder and are fetched again by id.
"""
import argparse, csv, hashlib, json, os, re, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

import requests

import workflow_dirs as WD

API = "https://api.semanticscholar.org"
FIELDS = "paperId,corpusId,title,abstract,year,venue,citationCount,authors,externalIds,url,openAccessPdf,s2FieldsOfStudy"
COLUMNS = ("paperId", "ref", "title", "year", "venue", "citations", "authors", "doi", "found_by")
doi = lambda p: str((p.get("externalIds") or {}).get("DOI") or "").lower()                               # noqa: E731
text = lambda p: f"{p.get('title') or ''} {p.get('abstract') or ''}"                                     # noqa: E731


def matcher(query):
    """A test for the search language of paper/search/bulk: "a phrase", word*, a | b, +must, -not, (groups); words side by side must all occur."""
    tokens = re.findall(r'"[^"]*"|[()|+]|-(?=[\w("])|[^\s()|+"]+', query); at = [0]

    def term(t):
        words = [re.escape(w) for w in re.findall(r"[\w*]+", t.strip('"').lower())]
        rx = re.compile(r"\b" + r"[\W_]+".join(re.sub(r"i[sz](ation|e|ed|ing)$", r"i[sz]\1", w).replace(r"\*", r"\w*") for w in words) + r"\b") if words else None
        return lambda s: bool(rx and rx.search(s))

    def either():
        sides = [both()]
        while at[0] < len(tokens) and tokens[at[0]] == "|":
            at[0] += 1; sides.append(both())
        return lambda s: any(f(s) for f in sides)

    def both():
        parts = []
        while at[0] < len(tokens) and tokens[at[0]] not in ("|", ")"):
            t = tokens[at[0]]; at[0] += 1; no = t == "-"
            if t in "+-" and at[0] < len(tokens):
                t = tokens[at[0]]; at[0] += 1
            if t == "(":
                f = either(); at[0] += 1
            else:
                f = term(t)
            parts.append((lambda f: lambda s: not f(s))(f) if no else f)
        return lambda s: bool(parts) and all(f(s) for f in parts)
    f = either()
    return lambda s: f(s.lower())


class Pool:
    def __init__(self, where, cache="cache", offline=False, session=requests):
        self.map, self.cache, self.offline, self.http = Path(where), Path(cache), offline, session
        self.cache.mkdir(parents=True, exist_ok=True); self.lock = threading.RLock(); self.last = 0.0; self.asked = 0
        read = lambda f: json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}                  # noqa: E731
        self.papers, self.answers = read(self.cache / "pool_papers.json"), read(self.cache / "pool_answers.json")
        self.found, self.number = {}, {}                                                                  # a paper without a record in the map keeps its number: P1, P2, ...
        if (self.map / "pool.csv").exists():
            rows = list(csv.DictReader(open(self.map / "pool.csv", encoding="utf-8")))
            self.found = {r["paperId"]: r["found_by"] for r in rows}; self.number = {r["paperId"]: int(r["ref"][1:]) for r in rows if r["ref"].startswith("P")}
        self.refs = {str(e.get("doi") or "").lower(): e["ref"] for e in json.loads((self.map / "evidence.json").read_text(encoding="utf-8"))["evidence"] if e.get("doi")}

    def ask(self, path, params=None, body=None):
        """One request to Semantic Scholar, at most one a second. None when there is no such thing; an error when it cannot be asked."""
        if self.offline:
            raise LookupError("not in the map, and --offline")
        for n in range(6):
            with self.lock:
                time.sleep(max(0, self.last + 1.1 - time.time())); self.last = time.time()
            key = os.environ.get("S2_API_KEY")
            r = self.http.request("POST" if body is not None else "GET", API + path, params=params, json=body, headers={"x-api-key": key} if key else {}, timeout=90)
            if r.status_code == 200:
                self.asked += 1
                return r.json()
            if r.status_code == 404:
                return None
            if r.status_code == 400 and len((body or {}).get("ids") or []) > 1:                        # one id that the service cannot read spoils the whole request: ask for the halves
                ids = body["ids"]; half = len(ids) // 2
                return [p for part in (ids[:half], ids[half:]) for p in (self.ask(path, params, {"ids": part}) or [None] * len(part))]
            if r.status_code == 400 and body and len(body.get("ids") or []) == 1:
                return [None]
            if r.status_code not in (429, 500, 502, 503, 504):
                raise LookupError(f"Semantic Scholar HTTP {r.status_code}")
            time.sleep(min(2 ** n, 20))
        raise LookupError("Semantic Scholar did not answer")

    def keep(self, rows, why):
        with self.lock:
            for p in rows:
                if p and p.get("paperId"):
                    old = self.papers.get(p["paperId"], {}); self.papers[p["paperId"]] = {**old, **{k: v for k, v in p.items() if v is not None}}
                    self.found.setdefault(p["paperId"], why)
        return [p["paperId"] for p in rows if p and p.get("paperId")]

    def save(self):
        with self.lock:
            for f, d in (("pool_papers.json", self.papers), ("pool_answers.json", self.answers)):
                new = self.cache / (f + ".new"); new.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8"); new.replace(self.cache / f)
            rows = sorted(self.papers.values(), key=lambda p: (-(p.get("citationCount") or 0), p["paperId"]))
            with open(self.map / "pool.csv.new", "w", newline="", encoding="utf-8") as f:
                out = csv.writer(f); out.writerow(COLUMNS)
                for p in rows:
                    if doi(p) not in self.refs:
                        self.number.setdefault(p["paperId"], max(self.number.values(), default=0) + 1)
                    out.writerow([p["paperId"], self.refs.get(doi(p)) or f"P{self.number[p['paperId']]}", p.get("title"), p.get("year"), p.get("venue"), p.get("citationCount"), "; ".join(a.get("name") or "" for a in p.get("authors") or []), doi(p), self.found.get(p["paperId"], "")])
            (self.map / "pool.csv.new").replace(self.map / "pool.csv")

    def once(self, kind, what, fetch):
        """The ids that Semantic Scholar gave for this search: asked the first time, remembered afterwards."""
        k = f"{kind} {hashlib.sha256(json.dumps(what, sort_keys=True).encode()).hexdigest()[:20]}"
        if k not in self.answers:
            try:
                got = fetch()
            except LookupError as e:
                print("not asked:", e, flush=True)
                return []
            self.answers[k] = {"what": what, "ids": got}; self.save()
        return self.answers[k]["ids"]

    def by_id(self, ids, why="looked up"):
        """Records by Semantic Scholar id, DOI:... or CorpusId:...; what the pool lacks is fetched."""
        def index():
            d = {}
            for p in self.papers.values():
                d[p["paperId"]] = p; d["doi:" + doi(p)] = p; d[f"corpusid:{p.get('corpusId')}"] = p
            return d
        norm = lambda i: i if re.fullmatch(r"[0-9a-f]{40}", i) else i.lower()                             # noqa: E731
        have = index(); todo = list(dict.fromkeys(i for i in ids if norm(i) not in have))
        for n in range(0, len(todo), 400):
            part = todo[n:n + 400]
            def fetch(part=part):
                got = self.ask("/graph/v1/paper/batch", {"fields": FIELDS}, {"ids": part}) or []
                return self.keep(got, why)
            self.once("batch", part, fetch)
        have = index()
        return [have.get(norm(i)) for i in ids]

    def bulk(self, q, most=20000):
        def fetch():
            ids, token = [], None
            while len(ids) < most:
                d = self.ask("/graph/v1/paper/search/bulk", {"query": q, "fields": FIELDS, "sort": "citationCount:desc", **({"token": token} if token else {})}) or {}
                ids += self.keep(d.get("data") or [], "search"); token = d.get("token")
                if not token:
                    break
            return ids
        ids = self.once("bulk", q, fetch); ok = matcher(q); seen = set(ids)
        ids = ids + [i for i, p in self.papers.items() if i not in seen and ok(text(p))]
        return sorted((self.papers[i] for i in ids if i in self.papers), key=lambda p: -(p.get("citationCount") or 0))

    def ranked(self, q, n):
        def fetch():
            return self.keep((self.ask("/graph/v1/paper/search", {"query": q, "fields": FIELDS, "limit": 100}) or {}).get("data") or [], "relevance")
        ids = self.once("ranked", q, fetch)
        if not ids:                                                                                       # nothing from outside: the share of the words of the search that a paper has
            words = set(re.findall(r"\w{3,}", q.lower())); hits = {i: len(words & set(re.findall(r"\w{3,}", text(p).lower()))) / max(len(words), 1) for i, p in self.papers.items()}
            ids = sorted((i for i in hits if hits[i] >= .6), key=lambda i: -hits[i])
        return [self.papers[i] for i in ids if i in self.papers][:n]

    def answer(self, path, q, body):
        one = lambda k, d=None: q.get(k, [d])[0]                                                           # noqa: E731
        if path == "/graph/v1/paper/search/bulk":
            rows = self.bulk(one("query", "")); at = int(one("token") or 0); part = rows[at:at + 1000]; more = at + 1000 < len(rows)
            return {"total": len(rows), "token": str(at + 1000) if more else None, "data": part}
        if path == "/graph/v1/paper/search":
            rows, at, n = self.ranked(one("query", ""), 1000), int(one("offset") or 0), int(one("limit") or 100)
            return {"total": len(rows), "offset": at, "data": rows[at:at + n], **({"next": at + n} if at + n < len(rows) else {})}
        if path == "/graph/v1/paper/batch":
            ids = [str(i) for i in (body or {}).get("ids") or []]
            if "references" in one("fields", ""):
                for n in range(0, len(ids), 400):
                    def fetch(part=ids[n:n + 400]):
                        for p in self.ask("/graph/v1/paper/batch", {"fields": "references.paperId"}, {"ids": part}) or []:
                            if p and p["paperId"] in self.papers:
                                self.papers[p["paperId"]]["references"] = [{"paperId": r["paperId"]} for r in p.get("references") or [] if r.get("paperId")]
                        return part
                    self.once("references", ids[n:n + 400], fetch)
                return [{"paperId": i, "references": self.papers.get(i, {}).get("references", [])} for i in ids]
            return self.by_id(ids)
        if path == "/graph/v1/paper/search/match":
            title = re.sub(r"\W", "", one("query", "").lower()); hit = [p for p in self.papers.values() if re.sub(r"\W", "", (p.get("title") or "").lower()) == title]
            if not hit:
                ids = self.once("match", one("query"), lambda: self.keep((self.ask(path, {"query": one("query"), "fields": FIELDS}) or {}).get("data") or [], "title"))
                hit = [self.papers[i] for i in ids]
            return {"data": hit[:1]} if hit else None
        if path == "/graph/v1/snippet/search":                                                            # passages of full texts: kept as they came, in the cache only
            what = {"query": one("query"), "limit": int(one("limit") or 20)}
            return {"data": self.once("snippet", what, lambda: (self.ask(path, what) or {}).get("data") or [])}
        if path == "/recommendations/v1/papers":
            what = {k: sorted((body or {}).get(k) or []) for k in ("positivePaperIds", "negativePaperIds")}
            ids = self.once("recommend", what, lambda: self.keep((self.ask(path, {"fields": FIELDS.replace("corpusId,", ""), "limit": int(one("limit") or 100)}, what) or {}).get("recommendedPapers") or [], "recommended"))
            return {"recommendedPapers": [self.papers[i] for i in ids if i in self.papers]}
        if path.startswith("/graph/v1/paper/"):
            return self.by_id([unquote(path[len("/graph/v1/paper/"):])])[0]
        return None


def serve(pool, port):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, body=None):
            u = urlsplit(self.path)
            try:
                d = pool.answer(u.path, parse_qs(u.query), body); code = 404 if d is None else 200
            except Exception as e:                                                                        # noqa: BLE001
                d, code = {"error": f"{type(e).__name__}: {e}"}, 400
            out = json.dumps(d if d is not None else {"error": "not found"}, ensure_ascii=False).encode()
            try:
                self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(out))); self.end_headers(); self.wfile.write(out)
            except BrokenPipeError:                                                                       # the caller did not wait; the answer is kept for its next try
                pass

        def do_GET(self):
            self.reply()

        def do_POST(self):
            self.reply(json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}"))

        def log_message(self, *a):
            pass
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def fill(pool):
    """The map's own studies, and every paper that uses a name of the concept (the names in workflow/steps12_concept/generated.json)."""
    pool.by_id([f"DOI:{d}" for d in pool.refs], "map")
    g = json.loads((WD.folder(pool.map) / "generated.json").read_text(encoding="utf-8"))
    names = list(dict.fromkeys(n.lower() for n in [g["based_on"]["concept"], *g["generated"]["synonyms"]]))
    both = list(dict.fromkeys(x for n in names for x in (n, re.sub(r"iz(ation|e|ed|ing)\b", r"is\1", n))))
    got = pool.bulk("(" + " | ".join(f'"{n}"' for n in both) + ")"); pool.save()
    private = pool.map / "private"; private.mkdir(exist_ok=True)                                          # for zeus.map_search; the folder is not in git
    (private / "abstracts.json").write_text(json.dumps({doi(p): " ".join(p["abstract"].split()) for p in pool.papers.values() if doi(p) and p.get("abstract")}, ensure_ascii=False), encoding="utf-8")
    print("POOL", len(pool.papers), "papers |", len(got), "name the concept |", sum(doi(p) in pool.refs for p in pool.papers.values()), "are studies of the map |", sum(len(p.get("abstract") or "") > 200 for p in got), "of those named have an abstract")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("map"); ap.add_argument("--port", type=int, default=8078); ap.add_argument("--cache", default="cache")
    ap.add_argument("--offline", action="store_true"); ap.add_argument("--fill", action="store_true"); a = ap.parse_args()
    p = Pool(a.map, a.cache, a.offline)
    if a.fill:
        fill(p)
    else:
        print(f"the map answers on http://127.0.0.1:{a.port}/graph/v1 with {len(p.papers)} papers", flush=True); serve(p, a.port).serve_forever()
