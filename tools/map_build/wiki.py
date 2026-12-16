#!/usr/bin/env python3
"""A wiki compiled from the map, after Karpathy's "LLM wiki": the model keeps linked pages and REWRITES them as sources come in.

    [WIKI_DREAM=<folder of dreams/>] python3 wiki.py <map> build            # plan the pages, take in every study batch by batch, lint, write index and log
    python3 wiki.py <map> ask "question"   # answer from pages and records found by embedding search; the answer is kept as a page

Layers: sources = the map's records (never changed here); wiki/ = pages the model writes; wiki/SCHEMA.md = the rules.
A script guards every rewrite: refs must exist, and a rewrite that loses more than a quarter of the refs is refused.
"""
import concurrent.futures as cf, json, os, re, sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import derive_structure as DS
import lit_search as LS

M = Path(sys.argv[1]); W = M / "wiki"; W.mkdir(exist_ok=True)
E = {r["ref"]: r for r in json.loads((M / "evidence.json").read_text(encoding="utf-8"))["evidence"]}
D = json.loads((M / "dreams" / os.environ["WIKI_DREAM"] / "dream.json" if os.environ.get("WIKI_DREAM") else sorted((M / "dreams").glob("*/dream.json"))[-1]).read_text(encoding="utf-8"))
DV = "affective polarization (dislike and distrust of political opponents)"
slug = lambda t: re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:60]                          # noqa: E731
refs = lambda t: set(re.findall(r"\bE\d+\b", t or ""))                                          # noqa: E731
now = lambda: datetime.now().strftime("%Y-%m-%d %H:%M")                                         # noqa: E731
LOG = []
RULES = """# How this wiki is kept

- One page per question a reader would ask. Plain words, short paragraphs, at most about 700 words.
- Every statement about the literature ends with the refs it rests on, like [E12]. No ref, no statement.
- When a new study disagrees with the page, the page says so and gives both sides. Nothing is quietly averaged.
- Say who was studied and where when it matters, and whether treatment was randomized.
- Pages link to each other as [[page-name]].
- Guesses are marked as guesses. Dreams are never cited as evidence.
- Sections: In short / What the studies show / Where they disagree / What nobody has tested / See also.
"""
SYS = "You keep a wiki about a research literature. Use ONLY the page and the records given, never your memory.\n" + RULES


def line(r):
    return f"[{r['ref']}] {r['short']}: {r['finding']} (predictor: {r['mechanism']}; outcome: {r['measures']}; {r['design']}; {r['data']}; {r['direction']})"


def each(fn, xs):
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        return list(ex.map(fn, xs))


def plan():
    """Pages for the treatments (the kinds of the last dream) and for the rest of the literature (proposed from the studies)."""
    pages = [{"title": k["kind"], "about": k.get("means", ""), "refs": []} for k in D["kinds"]]
    for r, i in D["kind_of"].items():
        pages[i - 1]["refs"].append(r)
    rest = [r for x, r in E.items() if x not in D["kind_of"]]
    sample = sorted(rest, key=lambda r: -(r["citations"] or 0))[:260]
    got, _ = DS.ask_list("You plan a wiki about a research literature. Output only valid JSON." + LS.THINK_BRIEF, f"""The wiki is about {DV}.
Pages about treatments that lower it exist already. Plan 14 to 18 further pages that together hold the studies below: what raises it, who is more polarized,
how it is measured, what it leads to, how countries differ, and so on. Each page is ONE clear question in plain words; pages must not overlap; no page called other or mixed.
Return a list: {{"title": "<the question or topic, 3 to 9 words>", "about": "<one sentence: what belongs here>"}}

""" + "\n".join(f"- {r['mechanism'][:90]} -> {r['measures'][:80]}" for r in sample), "wiki_plan", 12000)
    new = [{"title": p["title"], "about": p.get("about", ""), "refs": []} for p in got if isinstance(p, dict) and p.get("title")]
    listing = "\n".join(f"{i}. {p['title']}: {p['about']}" for i, p in enumerate(new, 1))

    def place(b):
        return DS.ask_list("You file studies into the pages of a wiki. Output only valid JSON." + LS.THINK_BRIEF, f"PAGES\n{listing}\n\nFile each study under the ONE page it tells most about, or null.\n"
                           'Return a list: {"ref": "E1", "page": <number or null>}\n\n' + "\n".join(map(line, b)), "wiki_place", 9000)[0]
    for o in (o for g in each(place, [rest[i:i + 14] for i in range(0, len(rest), 14)]) for o in g if isinstance(o, dict)):
        if o.get("ref") in E and str(o.get("page")).isdigit() and 1 <= int(o["page"]) <= len(new):
            new[int(o["page"]) - 1]["refs"].append(o["ref"])
    pages = [p for p in pages + new if len(p["refs"]) >= 3]
    for p in pages:
        p["slug"], p["refs"] = slug(p["title"]), sorted(set(p["refs"]), key=lambda x: -(E[x]["citations"] or 0))
    return pages


def clean(t):
    t = re.sub(r"^```\w*\n|\n```\s*$", "", (t or "").strip())
    t = t[t.index("# "):] if "# " in t else t
    return re.sub(r"(?m)^#{3,} (?=(?:In short|What|Where|See also))", "## ", t)


def ingest(p, pages):
    """Studies come in eight at a time, most cited first; each time the whole page is rewritten with them."""
    others = "\n".join(f"[[{q['slug']}]] {q['title']}" for q in pages if q is not p)
    text, refused = "", 0
    for i in range(0, len(p["refs"]), 8):
        new = p["refs"][i:i + 8]
        ask = (f"The page: \"{p['title']}\" ({p['about']}). Other pages you may link to:\n{others}\n\n"
               f"THE PAGE AS IT STANDS\n{text or '(empty: write the first version)'}\n\nNEW STUDIES TO TAKE IN\n" + "\n".join(line(E[r]) for r in new) +
               "\n\nRewrite the whole page so that it takes these studies in: change what they change, keep what still holds with its refs, sharpen 'In short'. "
               f"Begin with '# {p['title']}'. Return only the page in Markdown.")
        for tag in ("wiki_in", "wiki_in_again"):
            ans = clean(LS.ask(SYS, ask + ("" if tag == "wiki_in" else "\nKeep every ref of the page as it stands."), tag, 9000)[0])
            old, got = refs(text), refs(ans)
            if ans and got and not got - set(E) and len(old & got) >= 0.75 * len(old):
                text = ans
                break
        else:
            refused += 1
    LOG.append(f"{now()} ingest | {p['slug']} | {len(p['refs'])} studies, {len(refs(text))} cited, {refused} rewrites refused")
    return text


def sources(text):
    rs = sorted(refs(text), key=lambda x: int(x[1:]))
    return "\n\n## Sources\n\n" + "\n".join(f"- [{r}] {E[r]['short']}. {E[r]['title']}" + (f" https://doi.org/{E[r]['doi']}" if E[r].get("doi") else "") for r in rs) + "\n"


def build():
    (W / "SCHEMA.md").write_text(RULES, encoding="utf-8")
    pages = plan(); names = {p["slug"] for p in pages}
    for p, t in zip(pages, each(lambda p: ingest(p, pages), pages)):
        p["text"] = t
    pages = [p for p in pages if p["text"]]
    # lint: links that lead nowhere, pages nobody links to, studies left out; then contradictions between pages
    names = {p["slug"] for p in pages}; dead = 0; linked = Counter()
    for p in pages:
        for l in set(re.findall(r"\[\[([^\]]+)\]\]", p["text"])):
            s = slug(l)
            if s in names and s != p["slug"]:
                linked[s] += 1; p["text"] = p["text"].replace(f"[[{l}]]", f"[{next(q['title'] for q in pages if q['slug'] == s)}]({s}.md)")
            else:
                dead += 1; p["text"] = p["text"].replace(f"[[{l}]]", l)
    shorts = "\n\n".join(f"PAGE {p['title']}\n" + p["text"].split("## Where")[0][:1500] for p in pages)
    con, _ = DS.ask_list("You check a wiki for contradictions between its pages. Output only valid JSON." + LS.THINK_BRIEF,
                         "Find up to 8 places where two pages say things that cannot both be fully true, or where one page needs the other to be understood. "
                         'Return a list: {"pages": ["<title>", "<title>"], "problem": "<one or two sentences with refs>"}\n\n' + shorts, "wiki_lint", 9000)
    con = [c for c in con if isinstance(c, dict) and c.get("problem") and not refs(c["problem"]) - set(E)]
    cited = set().union(*(refs(p["text"]) for p in pages)); orphans = [p["title"] for p in pages if not linked[p["slug"]]]
    LOG.append(f"{now()} lint | {len(pages)} pages, {len(cited)} of {len(E)} studies cited, {dead} dead links removed, {len(orphans)} pages nobody links to, {len(con)} contradictions")
    for p in pages:
        (W / f"{p['slug']}.md").write_text(p["text"].rstrip() + sources(p["text"]), encoding="utf-8")
    nt = len(D["kinds"]); tslugs = {slug(k["kind"]) for k in D["kinds"]}

    def item(p):
        m = re.search(r"## In short\s+(.+?)(?:\n\n|\n##|$)", p["text"], flags=re.S)
        return f"- **[{p['title']}]({p['slug']}.md)** ({len(refs(p['text']))} studies): {' '.join((m.group(1) if m else p['about']).split())[:330]}"
    (W / "index.md").write_text("# Affective polarization: the wiki\n\nWritten by a model from the map's records and rewritten as studies come in. Refs like [E12] lead to the sources at the foot of each page; "
                                "nobody has checked the meaning.\n\n## What lowers it\n\n" + "\n".join(item(p) for p in pages if p["slug"] in tslugs) + "\n\n## Everything else about it\n\n" +
                                "\n".join(item(p) for p in pages if p["slug"] not in tslugs) + "\n\n## Where pages pull against each other\n\n" +
                                ("\n".join(f"- {' / '.join(map(str, c.get('pages') or []))}: {c['problem']}" for c in con) or "None found.") + "\n", encoding="utf-8")
    with open(W / "log.md", "a", encoding="utf-8") as f:
        f.write("\n".join(f"- {x}" for x in LOG) + "\n")
    print("WIKI", len(pages), "pages;", len(cited), "of", len(E), "studies cited; words", sum(len(p["text"].split()) for p in pages), "; dead links", dead, "; orphans", len(orphans), "; contradictions", len(con))


def ask(q):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import map_search as S
    hits = S.search(M, q, 5, ["page"]) + S.search(M, q, 10, ["study"]) + S.search(M, q, 4, ["treatment", "conclusion"])
    ans = clean(LS.ask(SYS, f"QUESTION: {q}\n\nWHAT THE SEARCH FOUND\n" + "\n\n".join(line(E[h["id"]]) if h["kind"] == "study" else f"({h['kind']} {h['id']} {h['cite']}) {h['text']}" for h in hits) +
                       f"\n\nAnswer in at most 250 words, with refs like [E12] for every statement; say plainly what is not known. Begin with '# {q}'.", "wiki_ask", 6000)[0])
    if not ans or refs(ans) - set(E):
        raise SystemExit("no usable answer")
    (W / "answers").mkdir(exist_ok=True); f = W / "answers" / f"{slug(q)}.md"; f.write_text(ans.rstrip() + sources(ans), encoding="utf-8")
    with open(W / "log.md", "a", encoding="utf-8") as g:
        g.write(f"- {now()} ask | {q} | {len(refs(ans))} studies cited\n")
    print(f.read_text())


build() if sys.argv[2] == "build" else ask(sys.argv[3])
