#!/usr/bin/env python3
"""Has somebody already done this idea? The closest studies of the map and a search of Semantic Scholar for every idea, then a judgement of the nearest papers.

    python3 idea_twins.py <dream folder> old|new       # old = the ideas inside dream.json, new = ideas.csv

For each idea the text model picks the four closest of all studies of the map that tried to lower hostility, and writes 6 searches (the cause, the
treatment, the outcome, in the words a paper would use), of which the 14 papers nearest in meaning are kept. For each of these studies and papers it says
what the idea would still add, and then whether it is the SAME treatment, whether the idea is a STEP beside it, whether it shows the same CAUSE by other
means, or whether it is merely NEAR. All but the last need a quote, which the script looks for. "Same" costs an idea its place in a dream, so it counts only
when a second look at this one pair says it too.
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
VERDICTS = ("same", "step", "cause")
SAYS = {"same": "Same treatment", "step": "A step beside", "cause": "Same cause by other means"}


JUDGE = """Say for each paper first what the idea would still add to it, then the verdict:
"same" = its participants were given this treatment and their feelings towards an opposing or other group were measured; the idea adds only wording, format, length, or other people and places.
"step" = the same, and the idea puts one thing of substance on top: another message, another messenger, a second ingredient.
"cause" = the same causal idea by other means, or on another outcome.
"near" = only the topic is shared.
An example from another field. The idea: an app that reminds people to save. Text messages that reminded them = "same". Reminders, when the idea adds a prize = "step". Saving made the default = "cause".
Return a list: {"n": 1, "differs": "<what the idea would still add, one short sentence>", "verdict": "same"|"step"|"cause"|"near", "quote": "<exact words of the paper that show it>"}"""


PAIR = """A first reading, of many papers at once, says that this paper has already given people the treatment of the idea. Look at these two alone.
Write down what the paper's participants got, what the participants of the idea would get, and what the difference is. Then the verdict:
"same" = the difference is only wording, format, length, or who and where the people are. What only the comparison group got is no treatment of that paper.
"step" = the difference is one of substance: another message, another messenger, a second ingredient.
"cause" = the paper gave people something else that rests on the same causal idea, or it measured no feelings towards an opposing or other group.
An example from another field. The idea: an app that reminds people to save. Text messages that reminded them = "same". Reminders, when the idea adds a prize = "step". Saving made the default = "cause".
Return a list with one object: {"paper": "<what its participants got>", "idea": "<what its participants would get>", "differs": "<the difference, one short sentence>", "verdict": "same"|"step"|"cause"}"""


def look_up(k, title, text, known=()):
    """{"id", "title", "searched": papers found, "judged": papers judged, "hits": [{"verdict": "same" | "step" | "cause", ...}], the same treatment first}.
    `known`: papers to judge in any case, next to those the search finds, such as the closest studies of the map; their "abstract" is what can be quoted, and
    "groups" says for a study read in full what each group of its participants was given."""
    q, _ = DS.ask_list(SYS, f"""IDEA: {title}. {text}
Write 6 different short searches (4 to 8 words, no operators) that would find papers that already did this: use the terms researchers use for this cause and this
treatment; two of them on political opponents or partisan animosity, two on the same treatment for other outgroups or outcomes, two on the cause itself.
Return a list: {{"search": "<words>"}}""", "twin_q", 9000)
    pool = {}
    for s in [x["search"] for x in q if isinstance(x, dict) and x.get("search")][:6] + [title]:
        for r in LS.s2_search(s, 30, "1990-2026") or []:
            if r.get("abstract"):
                pool.setdefault(LS.norm(r["title"]), r)
    rows = [r for t, r in pool.items() if t not in {LS.norm(r["title"]) for r in known}]; top = list(known)
    if not rows and not top:
        return dict(id=k, title=title, searched=0, judged=0, hits=[])
    if rows:
        with ONE:
            X = np.asarray(LS.embed([f"{title}. {text}"[:1500]] + [f"{r['title']}. {r['abstract']}"[:1500] for r in rows]), dtype=float)
        X /= np.maximum(np.linalg.norm(X, axis=1, keepdims=True), 1e-9)
        top += [rows[i] for i in np.argsort(-(X[1:] @ X[0]))[:14]]

    def judge(papers):
        got, by = DS.ask_list(SYS, f"IDEA: {title}. {text}\n\nPAPERS\n" + "\n\n".join(f"[{n}] {r['title']} ({r.get('year')}). {r['abstract'][:1600]}" for n, r in enumerate(papers, 1)) + "\n\n" + JUDGE, "twin_judge", 36000)
        return [(papers[o["n"] - 1], o) for o in got if isinstance(o, dict) and type(o.get("n")) is int and 1 <= o["n"] <= len(papers)], bool(by)
    with cf.ThreadPoolExecutor(2) as ex:                     # the studies of the map are in the first half
        parts = list(ex.map(judge, [x for x in (top[:9], top[9:]) if x]))
    said = [x for got, _ in parts for x in got]; hits = []
    for r, o in said:
        if o.get("verdict") in VERDICTS and quoted(str(o.get("quote") or ""), r["abstract"]):
            hits.append(dict({k: r.get(k) for k in ("title", "year", "doi", "authors", "venue", "citations", "abstract", "oa_pdf") + ("ref",) * ("ref" in r)}, verdict=o["verdict"], quote=o["quote"], differs=o.get("differs")))

    full = {r["ref"]: f"\nIts groups, from the full text:\n{r['groups']}" for r in known if r.get("groups")}

    def again(h):
        got = DS.ask_list(SYS, f"THE IDEA: {title}. {text}\n\nTHE PAPER: {h['title']} ({h['year']}). {h['abstract'][:3000]}{full.get(h.get('ref'), '')}\n\n{PAIR}", "twin_pair", 12000)[0] if h["verdict"] == "same" else []
        o = next((o for o in got if isinstance(o, dict) and o.get("verdict") in VERDICTS), None)
        return dict(h, verdict=o["verdict"], differs=o.get("differs") or h["differs"]) if o else h
    with cf.ThreadPoolExecutor(3) as ex:
        hits = list(ex.map(again, hits))
    return dict(id=k, title=title, searched=len(rows), judged=len(said), hits=sorted(hits, key=lambda h: VERDICTS.index(h["verdict"])), **({} if all(ok for _, ok in parts) else {"no answer": True}))


def main():
    import dream as DR                  # which imports look_up() from here
    dream, which = Path(sys.argv[1]).resolve(), sys.argv[2]
    P = dream.parent.parent / "ideas" / dream.name; P.mkdir(parents=True, exist_ok=True)
    if which == "new":
        I = [(r["idea_id"], r["title"], f"{r['mechanism']} {r['description']}") for r in csv.DictReader(open(P / "ideas.csv", encoding="utf-8"))]
    else:
        I = [(o.get("id") or f"I{n}", o["title"], o["idea"]) for n, o in enumerate(json.loads((dream / "dream.json").read_text(encoding="utf-8"))["ideas"], 1)]
    w = DR.Wiki(dream.parent.parent); low = DR.tried_to_lower(w); near = DR.nearest([{"title": t, "idea": d} for _, t, d in I], low, DR.groups(w)) if low else [[]] * len(I)
    with cf.ThreadPoolExecutor(4) as ex:
        R = list(ex.map(lambda i, k: look_up(*i, k), I, near))
    (P / f"TWINS_{which}.json").write_text(json.dumps([{**r, "hits": [{k: v for k, v in h.items() if k != "abstract"} for h in r["hits"]]} for r in R], ensure_ascii=False, indent=1), encoding="utf-8")
    L = [f"# Has it been done? The ideas against the {len(low)} studies of the map that tried to lower hostility, and Semantic Scholar\n",
         "*Judged by a model from abstracts and from the records of the map. Nothing found means that this search found nothing, not that nobody did it.*\n",
         "| Idea | Papers found | " + " | ".join(SAYS.values()) + " |\n|---|---|---|---|---|"]
    L += [f"| {r['id']}. {r['title']} | {r['searched']} | {' | '.join(str(sum(h['verdict'] == v for h in r['hits'])) for v in VERDICTS)} |" for r in R]
    for r in R:
        L.append(f"\n## {r['id']}. {r['title']}\n")
        L += [f"- **{SAYS[h['verdict']]}:** " + (f"[{h['title']}](https://doi.org/{h['doi']})" if h.get("doi") else h["title"]) +
              f" ({h['year']}){', ' + h['ref'] + ' in the map' if h.get('ref') else ''}. \"{h['quote']}\" *Still new:* {h['differs']}" for h in r["hits"]] or ["Nothing closer than the topic among the papers found."]
    (P / f"TWINS_{which}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("TWINS", which, [(r["id"], r["searched"], r.get("judged"), [h["verdict"] for h in r["hits"]]) for r in R])


if __name__ == "__main__":
    main()
