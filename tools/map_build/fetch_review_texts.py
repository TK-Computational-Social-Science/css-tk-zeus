#!/usr/bin/env python3
"""Full texts of the syntheses, through the text-mining interfaces of publishers and repositories.

The map's structure is taken from the field's reviews, so the reviews have to be read in full. Open copies are found
by derive_structure.py itself; this program covers what needs a key: Elsevier's Article Retrieval API (subscribed
content, honoured only from the network of the institution that holds the key), Springer Nature's Open Access API
and CORE (repository copies). It runs on the machine where the keys are, and its output folder is copied into the
work folder of the map build as texts_extra/.

    python3 fetch_review_texts.py REVIEW_SET_JSON OUT_DIR

Keys are read from ~/.config/oa_fulltext/{elsevier,springer_oa,core}.key at call time and never printed; a missing
key switches its source off. OUT_DIR/index.json maps a DOI to {file, source, chars}. The texts are for reading by
the map builder only and are never committed to the repository.
"""
import hashlib, html, json, re, sys, time
from collections import Counter
from pathlib import Path

import requests

KEYS = Path.home() / ".config" / "oa_fulltext"
UA = {"User-Agent": "zeus-map-build/1.0 (non-commercial research; text mining)"}
MIN_CHARS = 4000


def key(name):
    p = KEYS / f"{name}.key"
    return p.read_text().strip() if p.exists() else None


def strip_xml(x, breaks):
    """Running text of an XML fragment: the named closing tags end a line, every other tag goes, words stay as printed."""
    x = re.sub(r"</(?:%s)>" % "|".join(breaks), "\n", x)
    x = html.unescape(re.sub(r"<[^>]+>", "", x))
    return re.sub(r"[ \t\r\f\v]+", " ", re.sub(r"\n\s*\n+", "\n", x)).strip()


def get(url, tries=4, **kw):
    for attempt in range(tries):
        try:
            r = requests.get(url, timeout=90, **kw)
        except requests.RequestException:
            time.sleep(8 * (attempt + 1)); continue
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(20 * (attempt + 1)); continue
        return r
    return None


def elsevier(doi, k):
    r = get(f"https://api.elsevier.com/content/article/doi/{doi}", params={"view": "FULL"},
            headers={**UA, "X-ELS-APIKey": k, "Accept": "text/xml"})
    if r is None or r.status_code != 200:
        return None, f"http {getattr(r, 'status_code', 'none')}"
    m = re.search(r"<(?:\w+:)?body[ >].*?</(?:\w+:)?body>", r.text, flags=re.S) or re.search(r"<xocs:rawtext>.*?</xocs:rawtext>", r.text, flags=re.S)
    if not m:
        return None, "no body in the answer (not entitled, or an abstract-only record)"
    return strip_xml(m.group(0), ["ce:para", "ce:simple-para", "ce:section-title", "ce:label", "ce:list-item"]), "ok"


def springer(doi, k):
    r = get("https://api.springernature.com/openaccess/jats", params={"q": f"doi:{doi}", "api_key": k}, headers=UA)
    if r is None or r.status_code != 200:
        return None, f"http {getattr(r, 'status_code', 'none')}"
    m = re.search(r"<body[ >].*?</body>", r.text, flags=re.S)
    if not m:
        return None, "not in the open-access set"
    return strip_xml(m.group(0), ["p", "title", "label", "list-item"]), "ok"


def core(doi, k, title=""):
    """A repository copy. The record can hold the appendix of a paper, so its title has to stand near the top."""
    plain = lambda x: re.sub(r"[^a-z0-9]+", "", x.lower())            # noqa: E731
    r = get("https://api.core.ac.uk/v3/search/works", params={"q": f'doi:"{doi}"', "limit": 3}, headers={**UA, "Authorization": f"Bearer {k}"})
    if r is None or r.status_code != 200:
        return None, f"http {getattr(r, 'status_code', 'none')}"
    for w in (r.json().get("results") or []):
        t = w.get("fullText") or ""
        if len(t) >= MIN_CHARS and plain(title)[:50] in plain(t[:15000]) and not re.match(r"\W*(online )?(appendix|supplement|supporting information)", t[:200], flags=re.I):
            return t, "ok"
    return None, "no repository copy with a text of this work"


def main():
    works, out = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    idx_p = out / "index.json"
    idx = json.loads(idx_p.read_text()) if idx_p.exists() else {}
    tried_p = out / "tried.json"
    tried = json.loads(tried_p.read_text()) if tried_p.exists() else {}
    k_els, k_spr, k_core = key("elsevier"), key("springer_oa"), key("core")
    print("sources on:", [n for n, k in (("elsevier", k_els), ("springer open access", k_spr), ("core", k_core)) if k], flush=True)
    n = Counter()
    for w in works:
        doi = (w.get("doi") or "").lower()
        if not doi or doi in idx:
            n["already had" if doi in idx else "no doi"] += 1
            continue
        if doi in tried:
            n["tried before, nothing"] += 1
            continue
        routes = []
        if k_els and doi.startswith("10.1016/"):
            routes.append(("elsevier", elsevier, k_els))
        if k_spr and re.match(r"10\.(1007|1038|1057|1186|1140|1245)/", doi):
            routes.append(("springer open access", springer, k_spr))
        if k_core and not w.get("oa_pdf"):
            routes.append(("core", core, k_core))
        notes = {}
        for name, fn, k in routes:
            t, note = fn(doi, k, w.get("title") or "") if name == "core" else fn(doi, k)
            notes[name] = note
            time.sleep(2.5 if name == "core" else 0.6)
            if t and len(t) >= MIN_CHARS:
                f = hashlib.sha1(doi.encode()).hexdigest()[:16] + ".txt"
                (out / f).write_text(t)
                idx[doi] = {"file": f, "source": name, "chars": len(t), "title": w.get("title")}
                n[name] += 1
                break
        else:
            tried[doi] = notes
            n["nothing"] += 1
        idx_p.write_text(json.dumps(idx, ensure_ascii=False, indent=1)); tried_p.write_text(json.dumps(tried, indent=1))
    print("works:", len(works), "|", dict(n), "| texts held:", len(idx), "by source", dict(Counter(e["source"] for e in idx.values())), flush=True)
    print("why nothing:", Counter(f"{s}: {v}" for d in tried.values() for s, v in d.items()).most_common(12), flush=True)


if __name__ == "__main__":
    main()
