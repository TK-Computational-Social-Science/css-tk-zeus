#!/usr/bin/env python3
"""Has somebody already done this idea? A search of Semantic Scholar for every idea, then a judgement of the nearest papers.

    python3 idea_twins.py <dream folder> old|new       # old = the ideas inside dream.json, new = ideas.csv

For each idea: the text model writes 6 searches (the cause, the treatment, the outcome, in the words a paper would use), the 14
papers nearest in meaning are kept, and the model says for each whether it is the SAME treatment on the same kind of outcome,
the same CAUSE by other means, or merely NEAR. "Same" and "cause" need a quote from the abstract, which the script looks for.
No twin found means only that this search found none. Reads and writes <map>/ideas/<dream folder name>/ (TWINS_<old|new>.md and .json);
the dream's own folder is never changed. A dream looks up its own ideas with look_up() before it writes them down.
"""
import concurrent.futures as cf, csv, json, sys, threading
from pathlib import Path

import numpy as np

import derive_structure as DS
import lit_search as LS
from map_records import quoted

SYS = "You check whether a research idea has been done before. Judge only from the texts given. Output only valid JSON." + LS.THINK_BRIEF
ONE = threading.Lock()          # the store of embeddings is one file


def look_up(k, title, text):
    """{"id", "title", "searched": papers found, "judged": papers judged, "hits": [{"verdict": "same" | "cause", ...}], the same treatment first}."""
    q, _ = DS.ask_list(SYS, f"""IDEA: {title}. {text}
Write 6 different short searches (4 to 8 words, no operators) that would find papers that already did this: use the terms researchers use for this cause and this
treatment; two of them on political opponents or partisan animosity, two on the same treatment for other outgroups or outcomes, two on the cause itself.
Return a list: {{"search": "<words>"}}""", "twin_q", 9000)
    pool = {}
    for s in [x["search"] for x in q if isinstance(x, dict) and x.get("search")][:6] + [title]:
        for r in LS.s2_search(s, 30, "1990-2026") or []:
            if r.get("abstract"):
                pool.setdefault(LS.norm(r["title"]), r)
    rows = list(pool.values())
    if not rows:
        return dict(id=k, title=title, searched=0, judged=0, hits=[])
    with ONE:
        X = np.asarray(LS.embed([f"{title}. {text}"[:1500]] + [f"{r['title']}. {r['abstract']}"[:1500] for r in rows]), dtype=float)
    X /= np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)
    top = [rows[i] for i in np.argsort(-(X[1:] @ X[0]))[:14]]
    got, _ = DS.ask_list(SYS, f"""IDEA: {title}. {text}

PAPERS
""" + "\n\n".join(f"[{n}] {r['title']} ({r.get('year')}). {r['abstract'][:1600]}" for n, r in enumerate(top, 1)) + """

For each paper: "same" = it gave people essentially this treatment and measured feelings towards an opposing or other group; "cause" = it tested or showed the same
causal idea by other means, or on another outcome; "near" = only the topic is shared. Be strict in both directions: different wording is not a difference, a shared topic is not sameness.
Return a list: {"n": 1, "verdict": "same"|"cause"|"near", "quote": "<exact words of the abstract that show it>", "differs": "<what the idea would still add, one short sentence>"}""", "twin_judge", 24000)
    hits = []
    for o in got:
        n = o.get("n") if isinstance(o, dict) else None
        if type(n) is int and 1 <= n <= len(top) and o.get("verdict") in ("same", "cause") and quoted(str(o.get("quote") or ""), top[n - 1]["abstract"]):
            r = top[n - 1]
            hits.append(dict({k: r.get(k) for k in ("title", "year", "doi", "authors", "venue", "citations", "abstract", "oa_pdf")}, verdict=o["verdict"], quote=o["quote"], differs=o.get("differs")))
    return dict(id=k, title=title, searched=len(rows), judged=len(got), hits=sorted(hits, key=lambda h: h["verdict"] != "same"))


def main():
    dream, which = Path(sys.argv[1]).resolve(), sys.argv[2]
    P = dream.parent.parent / "ideas" / dream.name; P.mkdir(parents=True, exist_ok=True)
    if which == "new":
        I = [(r["idea_id"], r["title"], f"{r['mechanism']} {r['description']}") for r in csv.DictReader(open(P / "ideas.csv", encoding="utf-8"))]
    else:
        I = [(f"I{n}", o["title"], o["idea"]) for n, o in enumerate(json.loads((dream / "dream.json").read_text(encoding="utf-8"))["ideas"], 1)]
    with cf.ThreadPoolExecutor(4) as ex:
        R = list(ex.map(lambda i: look_up(*i), I))
    (P / f"TWINS_{which}.json").write_text(json.dumps([{**r, "hits": [{k: v for k, v in h.items() if k != "abstract"} for h in r["hits"]]} for r in R], ensure_ascii=False, indent=1), encoding="utf-8")
    L = ["# Has it been done? The ideas against Semantic Scholar\n", "*Judged by a model from abstracts. Nothing found means that this search found nothing, not that nobody did it.*\n",
         "| Idea | Papers found | Same treatment | Same cause by other means |\n|---|---|---|---|"]
    L += [f"| {r['id']}. {r['title']} | {r['searched']} | {sum(h['verdict'] == 'same' for h in r['hits'])} | {sum(h['verdict'] == 'cause' for h in r['hits'])} |" for r in R]
    for r in R:
        L.append(f"\n## {r['id']}. {r['title']}\n")
        L += [f"- **{'Same treatment' if h['verdict'] == 'same' else 'Same cause'}:** " + (f"[{h['title']}](https://doi.org/{h['doi']})" if h.get("doi") else h["title"]) +
              f" ({h['year']}). \"{h['quote']}\" *Still new:* {h['differs']}" for h in r["hits"]] or ["Nothing closer than the topic among the papers found."]
    (P / f"TWINS_{which}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("TWINS", which, [(r["id"], r["searched"], r.get("judged"), [h["verdict"] for h in r["hits"]]) for r in R])


if __name__ == "__main__":
    main()
