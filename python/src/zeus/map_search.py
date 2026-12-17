"""Search over everything a memory map holds, by meaning (EmbeddingGemma through Bifrost) and by words (BM25), joined by rank.

    from zeus.map_search import build_index, search
    build_index("memory_maps/polarization_affect")                       # again when the map changes: only new texts are embedded
    search("memory_maps/polarization_affect", "does talking to opponents help?", n=8, kinds=["study", "page"])

Kinds: study (a coded finding), treatment (one condition of an experiment, with its wording), conclusion and gap (of the
reviews), page (a part of a wiki page), idea (I1, I2, ... of a dream: thinking, not evidence), around (a study of a neighbouring topic, such as negative
campaigning, with each outcome it measured and how near that is to the concept of the map; tools/map_build/around.py). The index is two files in
<map>/index/. When <map>/private/abstracts.json exists ({doi: abstract}; search_service.py --fill writes it), the abstracts are
searched too, by meaning and by words. They are publishers' texts: <map>/private/ is not in git. Needs BIFROST_BASE_URL and BIFROST_VIRTUAL_KEY. From the command line:
    python -m zeus.map_search memory_maps/polarization_affect "a question" [--kind study] [-n 8] | --build
No step of Zeus calls this module.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import re
import time
import urllib.request
import warnings
from collections import Counter
from pathlib import Path

import numpy as np

MODEL = "vllm/google/embeddinggemma-2"
KINDS = ("study", "treatment", "conclusion", "gap", "page", "idea", "around")
LOOKED = set()          # the maps whose index was compared with the map in this run


def embed(texts: list[str], batch: int = 24) -> np.ndarray:
    """Unit vectors for the texts."""
    key = os.environ.get("BIFROST_VIRTUAL_KEY") or os.environ["BIFROST_API_KEY"]
    out = []
    for i in range(0, len(texts), batch):
        req = urllib.request.Request(os.environ["BIFROST_BASE_URL"].rstrip("/") + "/embeddings",
                                     data=json.dumps({"model": MODEL, "input": [t[:1500].strip() or "-" for t in texts[i:i + batch]]}).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}", "x-bf-vk": key})
        for wait in (3, 10, 30, 60, 120, None):                                    # a gateway that is busy or restarts is asked again
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    out += [d["embedding"] for d in sorted(json.load(r)["data"], key=lambda d: d["index"])]
                break
            except OSError as e:
                if wait is None or getattr(e, "code", 500) in (400, 401, 403, 404):
                    raise
                time.sleep(wait)
    X = np.asarray(out, dtype=np.float32)
    return X / np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)


def entries(memory_map) -> list[dict]:
    """Everything searchable in a map: {"kind", "id", "cite", "doi", "text"}."""
    d, out = Path(memory_map), []

    def add(kind, ident, text, cite="", doi=""):
        if str(text).strip():
            out.append({"kind": kind, "id": ident, "cite": cite, "doi": doi or "", "text": " ".join(str(text).split())})
    f = d / "added.jsonl"                                    # papers taken in after the map was built
    for r in json.loads((d / "evidence.json").read_text(encoding="utf-8"))["evidence"] + [json.loads(x) for x in (f.read_text(encoding="utf-8").splitlines() if f.exists() else []) if x.strip()]:
        add("study", r["ref"], f"{r['title']}. {r['finding']} Predictor: {r.get('mechanism', '')}.", r.get("short", ""), r.get("doi"))
    f = d / "treatments.jsonl"
    for i, line in enumerate(f.read_text(encoding="utf-8").splitlines() if f.exists() else [], 1):
        t = json.loads(line)
        add("treatment", f"T{i}", f"{t['name']}: {t['what_participants_did']} {t['stimulus_text'][:500]} Result: {t['direction']} {t['estimate']} {t['metric']}", t["cite"], t["doi"])
    f = d / "conclusions.json"
    for i, p in enumerate(json.loads(f.read_text(encoding="utf-8")) if f.exists() else [], 1):
        add("conclusion", f"S{i}", f"{p['statement']} ({p['status']}, {len(p['reviews'])} reviews)", "", p["reviews"][0] if p["reviews"][0].startswith("10.") else "")
    f = d / "gaps.json"
    for i, g in enumerate(json.loads(f.read_text(encoding="utf-8"))["named_by_syntheses"] if f.exists() else [], 1):
        add("gap", f"G{i}", g["gap"], "", g["review"] if g["review"].startswith("10.") else "")
    for p in sorted((d / "wiki").glob("**/*.md")):
        if p.name in ("index.md", "log.md", "SCHEMA.md"):
            continue
        body = p.read_text(encoding="utf-8").split("\n## Sources")[0]
        for part in re.split(r"\n(?=## )", body):
            add("page", f"{p.relative_to(d)}", part[:1500])
    for p in sorted((d / "dreams").glob("*/dream.json")):
        for i, o in enumerate(json.loads(p.read_text(encoding="utf-8")).get("ideas") or [], 1):
            add("idea", f"{p.parent.name} {o.get('id') or f'I{i}'}", f"{o.get('title')}. {o.get('idea')} {o.get('why')}")
    for p in sorted((d / "around").glob("*/effects.csv")):
        per = {}
        with p.open(encoding="utf-8", newline="") as f:
            for e in csv.DictReader(f):
                per.setdefault(e["key"], []).append(e)
        for key, es in per.items():
            e, who = es[0], [a.split()[-1] for a in es[0]["authors"].split("; ") if a.strip()]
            says = " ".join(f"{x['cause_as_studied']} -> {x['outcome_as_measured']} ({x['near']}): {x['result']}, {x['evidence']}. {x['finding']}" for x in es)
            add("around", f"{p.parent.name}:{e['ref_in_map'] or key[:12]}", f"{e['title']}. {says}"[:1500], f"{who[0] if who else 'Unknown'}{' et al.' if len(who) > 2 else ' & ' + who[1] if len(who) == 2 else ''} ({e['year']})", e["doi"])
    return out


def build_index(memory_map) -> int:
    rows = entries(memory_map)
    d = Path(memory_map) / "index"
    d.mkdir(exist_ok=True)
    have = {}
    if (d / "entries.json").exists() and (d / "vectors.npy").exists():
        old = json.loads((d / "entries.json").read_text(encoding="utf-8"))
        if old.get("model") == MODEL:
            have = {r["text"]: v for r, v in zip(old["entries"], np.load(d / "vectors.npy").astype(np.float32))}
    new = list(dict.fromkeys(r["text"] for r in rows if r["text"] not in have))
    have.update(zip(new, embed(new) if new else []))
    X = np.array([have[r["text"]] for r in rows], dtype=np.float32)
    np.save(d / "vectors.npy", X.astype(np.float16))
    (d / "entries.json").write_text(json.dumps({"model": MODEL, "entries": rows}, ensure_ascii=False), encoding="utf-8")
    own, ab = Path(memory_map) / "private", abstracts(memory_map)
    if ab:
        have = dict(zip(json.loads((own / "keys.json").read_text(encoding="utf-8")), np.load(own / "vectors.npy").astype(np.float32))) if (own / "keys.json").exists() and (own / "vectors.npy").exists() else {}
        todo = {r["doi"].lower(): r["text"].split(". ")[0] for r in rows if r["kind"] == "study" and r["doi"].lower() in ab and r["doi"].lower() not in have}
        have.update(zip(todo, embed([f"title: {t} | text: {ab[k][:1400]}" for k, t in todo.items()]) if todo else []))
        np.save(own / "vectors.npy", np.array(list(have.values()), dtype=np.float16))
        (own / "keys.json").write_text(json.dumps(list(have)), encoding="utf-8")
    return len(rows)


def abstracts(memory_map) -> dict:
    """{doi: abstract} of the private folder of a map; empty when this copy of the map has none."""
    f = Path(memory_map) / "private" / "abstracts.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def word_scores(query: str, texts: list[str]) -> np.ndarray:
    """BM25 of the query against each text."""
    docs = [Counter(re.findall(r"[a-z]{3,}", t.lower())) for t in texts]
    size = [sum(d.values()) for d in docs]
    mean = max(sum(size) / max(len(docs), 1), 1)
    df = Counter(w for d in docs for w in d)
    words = set(re.findall(r"[a-z]{3,}", query.lower()))
    return np.array([sum(math.log(1 + (len(docs) - df[w] + .5) / (df[w] + .5)) * d[w] * 2.2 / (d[w] + 1.2 * (.25 + .75 * n / mean))
                         for w in words if w in d) for d, n in zip(docs, size)])


def missing(memory_map) -> int:
    """How many entries of the map its index does not have: more than 0 when the map has changed since the index was built."""
    f = Path(memory_map) / "index" / "entries.json"
    have = {r["text"] for r in json.loads(f.read_text(encoding="utf-8"))["entries"]}
    return sum(r["text"] not in have for r in entries(memory_map))


def search(memory_map, query: str, n: int = 8, kinds=None, vector=None) -> list[dict]:
    """The n entries closest in meaning to the query, best first, each with its closeness in meaning. Warns once when the index is older than the map."""
    d = Path(memory_map) / "index"
    rows = json.loads((d / "entries.json").read_text(encoding="utf-8"))["entries"]
    if str(d) not in LOOKED:
        LOOKED.add(str(d)); k = missing(memory_map)
        if k:
            warnings.warn(f"{k} entries of {memory_map} are not in its search index: build it again (build_index, or --build)", stacklevel=2)
    X = np.load(d / "vectors.npy").astype(np.float32)
    keep = [i for i, r in enumerate(rows) if r["kind"] in set(kinds or KINDS)]
    near = X[keep] @ (embed([query])[0] if vector is None else np.asarray(vector, dtype=np.float32))
    own, ab = Path(memory_map) / "private", abstracts(memory_map)
    of = [ab.get(rows[i]["doi"].lower(), "") if rows[i]["kind"] == "study" else "" for i in keep]
    words = word_scores(query, [f"{rows[i]['text']} {a}" for i, a in zip(keep, of)])

    def rank(x):
        return 1 / (60 + np.argsort(np.argsort(-x, kind="stable"), kind="stable"))
    both = rank(near) + (rank(words) if words.any() else 0)
    if any(of) and vector is None and (own / "vectors.npy").exists():             # the abstracts by meaning; an entry without one keeps the closeness of its own text
        at, V = {k: n for n, k in enumerate(json.loads((own / "keys.json").read_text(encoding="utf-8")))}, np.load(own / "vectors.npy").astype(np.float32)
        q = embed(["task: search result | query: " + query])[0]; far = near.copy()
        has = [j for j, i in enumerate(keep) if of[j] and rows[i]["doi"].lower() in at]
        if has:
            v = V[[at[rows[keep[j]]["doi"].lower()] for j in has]] @ q
            far[has] = v if len(has) < 10 else (v - v.mean()) / max(v.std(), 1e-6) * near[has].std() + near[has].mean()      # on the scale of the other closeness
        both = both + rank(far)
    return [{**rows[keep[j]], "score": round(float(near[j]), 3)} for j in map(int, np.argsort(-both)[:n])]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m zeus.map_search")
    ap.add_argument("map"); ap.add_argument("query", nargs="?"); ap.add_argument("--build", action="store_true")
    ap.add_argument("--kind", action="append", choices=KINDS); ap.add_argument("-n", type=int, default=8)
    a = ap.parse_args(argv)
    if a.build:
        print(build_index(a.map), "entries indexed")
    for r in search(a.map, a.query, a.n, a.kind) if a.query else []:
        print(f"{r['score']:.3f} {r['kind']:10} {r['id']:5} {r['cite']}: {r['text'][:200]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
