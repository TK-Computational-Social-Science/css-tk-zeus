#!/usr/bin/env python3
"""Bring every paper that names the concept into the map: the papers of <map>/pool.csv that the map has no record of are read, filed and written into the wiki.

    python3 search_service.py <map> --fill && python3 rebuild.py <map> [--batch 40] [--limit n]

The most cited come first, in batches; after each batch the map is whole, and a run that stops goes on where it was. Read from the abstract. A paper without a
passage about dislike between people of different politics stays out (it is listed in <map>/private/left_out.json). Afterwards: explain.py code, explain.py write, dream.py.
"""
import argparse, csv, json, re
from pathlib import Path

import derive_structure as DS
import workflow_dirs as WD
import wiki as W


def waiting(w, full):
    names = json.loads((WD.folder(w.map) / "generated.json").read_text(encoding="utf-8")); names = [names["based_on"]["concept"], *names["generated"]["synonyms"]]
    rx = re.compile("|".join(re.sub(r"i[sz](ation|e|ed|ing)\b", r"i[sz]\1", re.sub(r"[ -]+", r"[\\W_]+", n.lower())) for n in names)); seen, out = set(), []
    for r in csv.DictReader(open(w.map / "pool.csv", encoding="utf-8")):
        p = full.get(r["paperId"]) or {}; text = " ".join(str(p.get("abstract") or "").split()); t = re.sub(r"\W", "", r["title"].lower())
        if len(text) > 400 and t not in seen and rx.search(f"{r['title']} {text}".lower()) and not re.match(r"(author |publisher )?(correction|corrigendum|erratum)", r["title"], re.I):
            seen.add(t); a = [x for x in r["authors"].split("; ") if x]; last = [x.split()[-1] for x in a[:2]]
            q = {"title": r["title"], "year": int(r["year"]) if r["year"] else None, "venue": r["venue"], "doi": r["doi"], "citations": int(r["citations"] or 0), "abstract": text,
                 "short": f"{last[0] + ' et al.' if len(a) > 2 else ' & '.join(last) or 'Unknown'} ({r['year'] or 'n.d.'})"}
            if not w.known(q):
                out.append(q)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("map"); ap.add_argument("--batch", type=int, default=400); ap.add_argument("--limit", type=int, default=0); ap.add_argument("--together", type=int, default=5); a = ap.parse_args()
    DS.full_text = lambda p: (None, None)
    full = json.loads(Path("cache/pool_papers.json").read_text(encoding="utf-8")); f = Path(a.map) / "private" / "left_out.json"; f.parent.mkdir(exist_ok=True)
    out = set(json.loads(f.read_text(encoding="utf-8"))) if f.exists() else set(); w = W.Wiki(a.map); todo = [p for p in waiting(w, full) if p["title"] not in out][:a.limit or None]
    print(len(todo), "papers to take in", flush=True); n = 0
    for i in range(0, len(todo), a.batch):
        part = todo[i:i + a.batch]; got = W.take_in(w, part, "take in", found=True, together=a.together); n += len(got)
        out |= {p["title"] for p in part} - {g["title"] for g in got}; f.write_text(json.dumps(sorted(out), ensure_ascii=False, indent=0), encoding="utf-8")
        print(i + len(part), "read |", n, "taken in |", sum(len(d["made"]) for g in got for d in g["done"]), "changes in", len({d["page"] for g in got for d in g["done"] if d["made"]}), "pages | map:", len(w.studies), "studies", flush=True)
    W.map_search.build_index(w.map); c = w.check(); print("TAKEN IN", n, "|", c["cited"], "of", c["studies"], "studies cited on a page |", len(c["long pages"]), "long pages")
