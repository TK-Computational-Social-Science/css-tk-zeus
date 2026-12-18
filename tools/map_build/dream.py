#!/usr/bin/env python3
"""A dream of the map: a pass over everything that is stored. It repairs the wiki, fills gaps with new papers, and has ideas.

    python3 dream.py <map> [--after <dream folder>]       # writes <map>/dreams/<date>-<time>-<model>/DREAM.md and dream.json

A dream has the three phases of sleep that OpenClaw gives its memory (docs/concepts/dreaming.md there): light, REM, deep. Only the last one changes the wiki.
Every dream starts from the one before it (the newest, or the one named by --after), checks only pages that changed since, keeps the kinds of treatment, and has no
idea twice.

  light   what happened since the last dream, sorted and counted; nothing is judged
    1 used         how often each study has been drawn on: by questions, reviews, notes on ideas, and comparisons with a mechanism
    2 twice        studies that are stored twice (a preprint and its article), found by closeness in meaning
  REM     looking across everything; guesses, kept apart from the wiki
    3 treatments   what each was meant to do, its kind, and where the results of one kind disagree
    4 clashes      sentences on different pages that are close in meaning are laid side by side: can both be right?
    5 patterns     what holds across several questions. A pattern is on trial (dreams/patterns.json) until it has passed the gate of the deep phase
    6 ideas        findings of different kinds are joined; every idea is compared with the studies of the map that tried to lower hostility, then looked up
                   on Semantic Scholar, before it is written down
  deep    the wiki is put right, following the "lint" of Andrej Karpathy's LLM wiki (see wiki.py)
    7 pages        each page beside the records of its studies: sentences that say more than the records are corrected
    8 wiki         contradictions are settled from the records or kept as puzzles; missing links and pages are made; a page that has grown too long becomes two
    9 patterns     one that came up in two dreams, rests on enough studies and stands up to a second reading of their records goes into the wiki;
                   one that does not come back in three dreams is forgotten
   10 studies      studies that no page cites go to the pages they change, the most used first, but never back to a page that a dream took them off
   11 new papers   papers that had an idea of the last dream first, and papers on questions the wiki leaves open, are read and taken in (at most 5)
   12 rules        a fault that came up at least three times becomes a rule of the wiki (SCHEMA.md)

The ideas are thinking, NOT evidence: every thought names the records (E12) it comes from, and a script drops a thought whose records do not exist.
What the dream changes in the wiki passes the same guards as a new paper (wiki.apply). All counts are made by the script, not by the model.
"""
import concurrent.futures as cf, csv, hashlib, json, re, sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np

import derive_structure as DS
import lit_search as LS
import wiki as W
from idea_twins import SAYS, look_up
from wiki import DV, Wiki, apply, body, by_number, each, refs, slug, title

SYS = ("You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. "
       "Name records by their ref, like E12. Output only valid JSON." + LS.THINK_BRIEF)
ROOM = 1 if "gemma" in LS.TEXT_MODEL.lower() else 3          # models that think share the limit between thought and answer
model_short = lambda m: "codex" if m.startswith("codex/") else re.sub(r"[^a-z0-9.]+", "-", m.split("/")[-1].lower())          # noqa: E731
NAME = model_short(LS.TEXT_MODEL) if LS.UPPER_MODEL == LS.TEXT_MODEL else f"{model_short(LS.UPPER_MODEL)}-{model_short(LS.TEXT_MODEL)}"   # thinking model, then reading model
AIMS = ("lower", "raise", "neither")
PAPERS, UNCITED, LONG, IDEAS, NEAR = 5, 40, 1200, 8, 4       # new papers, uncited studies, words of a page that is cut in two, ideas of one dream, studies beside an idea
TWIN, PAIRS, FORGET, PATTERNS = .9, 100, 3, "what-holds-across-the-questions"    # closeness of records that may be one study, pairs of sentences read, dreams after which a pattern is forgotten, its page

mark = lambda t: hashlib.sha1(body(t).encode()).hexdigest()[:12]                                 # noqa: E731
WANTED = re.compile(r"a page is wanted: (.+)")
batches = lambda rows, n: [rows[i:i + n] for i in range(0, len(rows), n)]                         # noqa: E731
named_refs = lambda o: re.findall(r"\bE\d+\b", json.dumps(o))                                     # noqa: E731


# ------------------------------------------------------------------ light: what happened since the last dream
def used(w):
    """How often each study has been drawn on: {ref: the questions, reviews, notes and comparisons that name it}. Dreams do not count: a dream that cites itself would
    confirm itself."""
    out = defaultdict(set)
    for f in [*w.map.glob("wiki/answers/*.md"), *w.map.glob("idea_notes/*.md"), *w.map.glob("reviews/**/*.md"), *w.map.glob("workflow/step5_link/*/coded_studies.csv")]:
        if f.suffix == ".csv":
            rs = {r["step1_key"] for r in csv.DictReader(open(f, encoding="utf-8"))}
        else:
            t = f.read_text(encoding="utf-8"); rs = refs(body(t)) | {r for r, s in w.studies.items() if s.get("doi") and f"doi.org/{s['doi']})" in t}
        for r in rs & set(w.studies):
            out[r].add(str(f.relative_to(w.map)))
    f = w.map / "notes.jsonl"
    for n in map(json.loads, filter(str.strip, f.read_text(encoding="utf-8").splitlines() if f.exists() else [])):
        for r in set(map(str, n.get("refs") or [])) & set(w.studies):
            out[r].add(f"note {n.get('id')}")
    return {r: sorted(v) for r, v in out.items()}


def stored_twice(w, last):
    """Pairs of records that are one study. The search proposes pairs, the model decides; nothing is written here."""
    rs = [r for r in w.studies if r not in w.twin]; X = w.vectors([f"{w.studies[r]['title']}. {w.studies[r]['finding']}" for r in rs]); S = np.triu(X @ X.T, 1)
    seen = {tuple(p) for p in last.get("looked at twice") or []}
    near = [(rs[i], rs[j]) for i, j in zip(*np.where(S > TWIN))]; near = sorted((p for p in near if p not in seen), key=lambda p: -S[rs.index(p[0]), rs.index(p[1])])[:30]
    got = W.ask_list(SYS, "Is each pair ONE study that is stored twice (a preprint and its article, or the same article again), or two studies? The same topic, the same authors or the same finding is not enough: the people studied and what was done must be the same.\n"
                     'Return a JSON list with every pair: {"n": 1, "same": true|false, "why": "<at most 12 words>"}\n\n' + "\n\n".join(f"PAIR {n}\n{w.record(a)}\n{w.record(b)}" for n, (a, b) in enumerate(near, 1)), "dream_twice", ROOM * 5000) if near else []
    return [{"refs": list(near[o["n"] - 1]), "why": o.get("why")} for o in got if type(o.get("n")) is int and 0 < o["n"] <= len(near) and o.get("same") is True], sorted(seen | set(near))


# ------------------------------------------------------------------ REM: clashes and patterns
def clashes(w):
    """Sentences on different pages that are closest in meaning, read two by two. Reading the whole wiki at once (look_round) finds the loud contradictions; this finds
    the ones that stand far apart."""
    S = [(n, s) for n, s in w.statements() if refs(s)]; X = w.vectors([W.bare(s) for _, s in S]); C = np.triu(X @ X.T, 1); own, other = [], []
    for k in np.argsort(-C, axis=None)[:40 * PAIRS]:                       # half of the pairs tell of the same study twice, half of different studies
        i, j = divmod(int(k), len(S)); side = own if refs(S[i][1]) & refs(S[j][1]) else other
        if C[i, j] > 0 and S[i][0] != S[j][0] and S[i][1] != S[j][1] and len(side) < PAIRS // 2:
            side.append((S[i], S[j]))
    pairs = own + other
    got = each(lambda b: [(b, o) for o in W.ask_list(SYS, "Two sentences of one wiki, from different pages, in each pair. Name the pairs that cannot both be right as they stand: a reader of one would believe the opposite of the other, or one gives a study another result, size or country than the other. "
               'Not: one says less than the other, or they speak of different people, treatments or outcomes. Most pairs are fine.\nReturn a JSON list: {"n": 1, "problem": "<what a reader would believe wrongly>"}. An empty list when all are fine.\n\n' +
               "\n\n".join(f"PAIR {n}\n({a[0]}) {a[1]}\n({c[0]}) {c[1]}" for n, (a, c) in enumerate(b, 1)), "dream_clashes", ROOM * 6000)], batches(pairs, 25))
    return [{"kind": "contradiction", "pages": [a[0], c[0]], "passages": [a[1], c[1]], "problem": str(o.get("problem"))} for g in got for b, o in g if type(o.get("n")) is int and 0 < o["n"] <= len(b) for a, c in [b[o["n"] - 1]]], len(pairs)


def patterns(w, old, K, by, name):
    """What holds across several questions of the wiki. A pattern seen before is counted again, not stored again."""
    got = W.ask_list(SYS, f"""Outcome: {DV}. Further down are the pages of a wiki in short, the kinds of treatment with their results, and the patterns that earlier dreams thought they saw.
Look ACROSS the pages. Which regularities hold over several questions and are said on no single page? For example a condition under which quite different treatments work or fail, a kind of measure that always moves more than another, a group in which results turn round.
A pattern is a claim that a new study could refute; not a summary, not a gap, not advice. Give every study that bears on it, also those that speak against it.
First say for each pattern of the earlier dreams whether you see it again in these records, then add new ones, at most 6.
Return a JSON list: {{"same_as": "<P1, or null when it is new>", "pattern": "<one sentence, at most 35 words>", "for": ["E1"], "against": ["E2"]}}. Leave out an earlier pattern that you do not see.

EARLIER PATTERNS
{chr(10).join(f"{p['id']}: {p['pattern']}" for p in old) or 'none'}

THE PAGES
""" + "\n\n".join(f"{n}: {w.in_short(n)}" for n in w.pages) + "\n\nTHE TREATMENTS\n" + "\n".join(f"{K[i - 1]['kind']}:\n" + "\n".join(f"  [{r['ref']}] {r['mechanism'][:110]} | {r.get('hostility')} | {r['data'][:60]} | {r['measures'][:70]}" for r in rs[-25:]) for i, rs in by.items() if i), "dream_patterns", ROOM * 14000)
    P = {p["id"]: dict(p) for p in old}; top = max([int(i[1:]) for i in P] or [0])
    for o in got:
        fit = lambda k: [r for r in dict.fromkeys(map(str, o.get(k) or [])) if r in w.studies]                                        # noqa: E731
        yes, no = fit("for"), fit("against"); p = P.get(str(o.get("same_as")))
        if p:
            p.update({"for": list(dict.fromkeys(p["for"] + yes)), "against": list(dict.fromkeys(p["against"] + no)), "seen": list(dict.fromkeys(p["seen"] + [name]))})
        elif o.get("pattern") and len(yes) >= 3:
            top += 1; P[f"P{top}"] = {"id": f"P{top}", "pattern": " ".join(str(o["pattern"]).split()), "for": yes, "against": no, "seen": [name]}
    return list(P.values())


# ------------------------------------------------------------------ deep: patterns that have passed their trial
def gate(w, p, uses):
    """What a pattern still lacks before it may go into the wiki; empty when it has passed. The counts are the script's."""
    pages = {n for n, t in w.pages.items() if refs(body(t)) & set(p["for"])}; lacks = []
    if len(p["seen"]) < 2:
        lacks.append("seen in one dream only")
    if len(p["for"]) < 5:
        lacks.append(f"{len(p['for'])} studies, 5 are needed")
    if len(pages) < 3:
        lacks.append(f"on {len(pages)} pages, 3 are needed")
    if len(p["against"]) * 2 > len(p["for"]):
        lacks.append(f"{len(p['against'])} studies against {len(p['for'])}")
    p["score"] = round(.35 * min(len(p["for"]) / 12, 1) + .25 * min(len(p["seen"]) / 3, 1) + .2 * min(len(pages) / 6, 1) + .2 * min(sum(bool(uses.get(r)) for r in p["for"]) / 4, 1), 2)
    return lacks


def promote(w, P, uses, name):
    """Patterns that pass the gate are read once more against the records of their studies. What stands goes on one page of the wiki, with the studies against it."""
    said = []
    for p in sorted((p for p in P if not p.get("page") and not p.get("refuted")), key=lambda p: -len(p["for"])):
        p["lacks"] = gate(w, p, uses)
        if p["lacks"]:
            continue
        rs = by_number(set(p["for"] + p["against"])); known = "\n".join(map(w.record, rs))
        o, _ = DS.ask_obj(w.system, f"""A PATTERN THAT TWO DREAMS SAW: {p['pattern']}

THE RECORDS OF ITS STUDIES
{known}

Read every record and decide whether it shows the pattern by itself, speaks against it, or says nothing about it. Be strict: a study that only shares the topic says nothing. Then write the pattern as the records carry it, weaker when they carry less.
Return one JSON object: {{"for": ["E1"], "against": ["E2"], "nothing": ["E3"], "text": "<one or two sentences: the pattern with its limits, every ref in brackets like [E1, E4], then what speaks against it>"}}""", "dream_trial", ROOM * 8000)
        if not o:
            continue
        yes, no = [r for r in o.get("for") or [] if r in rs], [r for r in o.get("against") or [] if r in rs]; text = " ".join(str(o.get("text") or "").split())
        p["trial"] = {"for": len(yes), "against": len(no), "nothing": len(rs) - len(yes) - len(no), "dream": name}; p.update({"for": yes, "against": no})
        if len(yes) < 5 or len(no) * 2 > len(yes) or refs(text) - set(rs) or len(refs(text)) < 5 or W.numbers(text) - W.numbers(known):
            p["refuted"] = f"{len(yes)} studies show it by themselves, {len(no)} speak against it"
            continue
        p.update({"page": PATTERNS, "text": text}); said.append(p)
    if said:
        new = PATTERNS not in w.pages; old = body(w.pages[PATTERNS]) if not new else "# What holds across the questions?\n\n## In short\n\n\n## What the studies show\n"
        w.pages[PATTERNS] = re.sub(r"(?m)^(## What the studies show\n+)", lambda m: m[1] + "\n".join(f"- {p['text']}" for p in said) + "\n", old, count=1)
        if new:
            near = next((n for n in w.pages if n != PATTERNS and refs(body(w.pages[n])) & set(said[0]["for"])), None); near_list(w, PATTERNS, near); w.see_also(near, PATTERNS)
        W.sum_up(w, PATTERNS)
    return said


# ------------------------------------------------------------------ deep: each page beside its records
CHECK = """Check every sentence of the page against the studies it cites. Change only sentences that
- say something the study does not show, or cite a study that is about something else;
- say more than it shows: a cause where there is only a relation, everybody where it was one country, one party or some people, a lasting effect where it faded;
- set studies against each other that do not disagree, or pass over a disagreement;
- repeat an older claim that a newer, larger or randomized study on this page has overtaken;
- sum up in "In short" what the page does not show.
Leave every other sentence alone; style is no reason.
Return a JSON list: {"find": "<EXACT copy of the sentence or bullet, complete, from the page>", "replace": "<the corrected text>", "why": "<what was wrong, 3 to 12 words>", "drop": ["E12"]}
"drop": studies that leave the page because they are about something else (at most 4 in all); every other ref stays. An empty list when the page is right."""


def check_page(w, n):
    known = "\n".join(map(w.record, by_number(refs(body(w.pages[n])))))
    edits = W.ask_list(w.system, f"THE PAGE ({n})\n{body(w.pages[n])}\n\nWHAT THE MAP KNOWS ABOUT ITS STUDIES\n{known}\n\n{CHECK}", "dream_check", ROOM * 10000, must=True)
    w.pages[n], made, refused = apply(w.pages[n], edits, w.studies, known, room=140, may_drop=4)
    found = "\n".join(map(w.record, by_number(refs(" ".join(m["replace"] for m in made)))))
    made, said = W.second_look(w, n, made, found, known)
    return {"page": n, "made": made, "refused": [why for _, why in refused], "second look": said, **({"no answer": True} if edits is None else {})}


# ------------------------------------------------------------------ deep: all pages side by side
def look_round(w, last):
    """What does not fit together, what is missing, and what a search could find out: one answer about the whole wiki."""
    c = w.check(); index = (w.dir / "index.md").read_text(encoding="utf-8") if (w.dir / "index.md").exists() else ""
    old = re.search(r"(?ms)^## Where pages pull against each other\n+(.*?)(?=^## |\Z)", index); wanted = (last.get("wanted") or []) + WANTED.findall(w.since_last_dream())
    got = W.ask_list(w.system, "\n\n".join(f"=== PAGE {n}\n{body(t)}" for n, t in w.pages.items()) + f"""

=== NOTES
Pages no other page links to: {', '.join(c['pages nobody links to']) or 'none'}
Pages that new papers asked for: {'; '.join(wanted) or 'none'}
Contradictions noted the last time (some may be settled, some may never have been real):
{old.group(1).strip() if old else 'none'}

Read the wiki as somebody who has to rely on it. Return one JSON list with up to 18 points of these four kinds, the most important first:
{{"kind": "contradiction", "pages": ["<name>", "<name>"], "passages": ["<EXACT copy of the sentence on the first page>", "<EXACT copy of the sentence on the second>"], "problem": "<what a reader would believe wrongly>"}}
   Two sentences that cannot both be right as they stand. Not: results that a page already sets side by side, or answers to different questions.
{{"kind": "link", "pages": ["<from this page>", "<to that page>"], "problem": "<why a reader of the first needs the second>"}}
{{"kind": "page", "title": "<a question, 3 to 9 words>", "pages": ["<pages that touch it>"], "problem": "<what belongs on it>"}}
   At most 2: a question that several pages touch and none answers, and to which at least six studies of the wiki speak.
{{"kind": "search", "pages": ["<page>"], "problem": "<a question the wiki leaves open and somebody has probably studied>", "words": "<4 to 8 words that would find the paper>"}}
   At most 4.""", "dream_round", ROOM * 20000)
    out = defaultdict(list)
    for o in got:
        o["pages"] = [str(n).removesuffix(".md") for n in o.get("pages") or [] if str(n).removesuffix(".md") in w.pages]
        ps = [str(x) for x in o.get("passages") or []]
        if o.get("kind") == "contradiction" and not (len(o["pages"]) == 2 and len(ps) == 2 and all(W.locate(body(w.pages[n]), p) for n, p in zip(o["pages"], ps))):
            continue
        if o.get("kind") == "link" and len(o["pages"]) < 2 or o.get("kind") == "page" and not o.get("title") or o.get("kind") == "search" and not o.get("words"):
            continue
        out[o.get("kind")].append(o)
    return out


def settle(w, o):
    """One possible contradiction: the model decides from the records. The changes are made by the caller, one after another."""
    a, b = o["pages"]; rs = by_number(refs(" ".join(o["passages"]))) or by_number(refs(body(w.pages[a])) & refs(body(w.pages[b])))
    ans, _ = DS.ask_obj(w.system, f"""A POSSIBLE CONTRADICTION: {o['problem']}
On {a}: "{o['passages'][0]}"
On {b}: "{o['passages'][1]}"

=== PAGE {a}
{body(w.pages[a])}

=== PAGE {b}
{body(w.pages[b])}

=== WHAT THE MAP KNOWS ABOUT THE STUDIES
{chr(10).join(map(w.record, rs))}

Decide from what is known about the studies:
"settled" = it shows which sentence is wrong or too strong, or what explains the difference (other people, another country, another measure, a relation instead of a cause). Change the page or pages so that they say it.
"open" = both sentences are true to their studies and nothing here says why they differ. Say so on both pages under "Where they disagree", with both sides.
"nothing" = no reader would be misled.
Return one JSON object: {{"verdict": "settled"|"open"|"nothing", "why": "<one or two plain sentences with refs: what explains it, or what stays open and which study would settle it>",
"changes": [{{"page": "{a}"|"{b}", "find": "<EXACT copy of the sentence or bullet to change, from that page>", "replace": "<the new text, every ref kept>", "why": "<3 to 12 words>"}}]}}""", "dream_settle", ROOM * 8000)
    return {**o, "verdict": (ans or {}).get("verdict"), "why": (ans or {}).get("why"), "changes": (ans or {}).get("changes") or [], "known": "\n".join(map(w.record, rs))}


def carry_out(w, found):
    """The changes that settle contradictions: made one after another, a refused one tried once more with the reason; then every page that changed is looked at
    once more."""
    done, known = defaultdict(list), defaultdict(str)
    for o in found:
        o["made"] = []
        for n in o["pages"]:
            w.pages[n], made, refused = apply(w.pages[n], [c for c in o["changes"] if isinstance(c, dict) and str(c.get("page", "")).removesuffix(".md") == n], w.studies, o["known"], room=90)
            refused = [(c, why) for c, why in refused if why != "nothing changes"]
            if refused:
                again = W.ask_list(w.system, f"THE PAGE ({n})\n{body(w.pages[n])}\n\nWHAT WAS FOUND OUT\n{o['why']}\n\nWHAT THE MAP KNOWS ABOUT THE STUDIES\n{o['known']}\n\nA script refused these changes of the page. Make them so that they pass:\n" +
                                   "\n".join(f"- {json.dumps({k: c.get(k) for k in ('find', 'replace')}, ensure_ascii=False)}: {why}" for c, why in refused) +
                                   '\n\nReturn a JSON list: {"find": "<EXACT copy of the whole sentence or bullet to change, with its refs and full stop>", "replace": "<the new text in its place, every ref kept>", "why": "<3 to 12 words>"}', "dream_settle_again", ROOM * 5000)
                w.pages[n], more, refused = apply(w.pages[n], again, w.studies, o["known"], room=90)
                made += more
            done[n] += made; known[n] += o["known"] + "\n"; o["made"].append({"page": n, "made": made, "refused": [why for _, why in refused]})
        del o["changes"], o["known"]
    said = each(lambda n: W.second_look(w, n, done[n], "\n".join(map(w.record, by_number(refs(" ".join(m["replace"] for m in done[n]))))), known[n])[1], [n for n in done if done[n]])
    return found, [x for s in said for x in s]


def new_page(w, o):
    """The text of a page for a question that several pages touch: its studies are searched by meaning, chosen by the model, and written in as at the first build."""
    hits = [h["id"] for h in W.map_search.search(w.map, f"{o['title']} {o['problem']}", 48, ["study"]) if h["id"] in w.studies]
    got = W.ask_list(SYS, f"A new page of the wiki: {o['title']} ({o['problem']})\nWhich of these studies help to answer it? Return a list, the most important first, at most 30: {{\"ref\": \"E1\"}}\n\n" +
                     "\n".join(W.line(w.studies[r]) for r in hits), "dream_page_studies", ROOM * 5000)
    rs = [r for r in dict.fromkeys(str(x.get("ref")) for x in got) if r in hits][:30]
    return W.write_page(w, {"title": o["title"], "about": o["problem"], "refs": rs}, "\n".join(f"[[{n}]] {title(t)}" for n, t in w.pages.items())) if len(rs) >= 6 else ""


def put_in_place(w, o, text):
    name = slug(o["title"])
    if not text or name in w.pages:
        return None
    w.pages[name] = text; near_list(w, name, o["pages"][0] if o["pages"] else None)
    for n in o["pages"][:4]:
        w.see_also(n, name)
    return {"page": name, "studies": len(refs(text)), "from": o["pages"], "why": o["problem"]}


def near_list(w, name, beside):
    """Put a new page into the list of the index where the page beside it stands."""
    for names in w.lists.values():
        if beside in names:
            names.insert(names.index(beside) + 1, name)
            return


def split(w, n):
    """A page that has outgrown its question becomes two texts. Refused when a study would be lost or a study or a number appears that the page does not have."""
    old, why = body(w.pages[n]), ""
    for tag in ("dream_split", "dream_split_again"):
        ans = LS.ask(w.system, f"""THE PAGE ({n}), {len(old.split())} words: too long for one question
{old}

Make two pages of it. The first keeps its title and its main question, the second gets a question of its own. Move statements whole, with their refs, and change words only where a sentence needs it; where several
studies show the same, say it once with all their refs, so that each page has at most 900 words. Every ref of the page has to stand on one of the two; no other ref and no new number. Both have the usual sections
and link to each other under "See also", like [[title of the page]]. The second asks something that no page asks yet; these questions are taken: {'; '.join(title(t) for x, t in w.pages.items() if x != n)}. Return only the two pages in Markdown: the first begins with "# {title(old)}", the second with "# " and its question in 3 to 9 words.{why}""", tag, ROOM * 8000)[0] or ""
        parts = [re.sub(r"(?m)^#{3,} (?=(?:In short|What|Where|See also))", "## ", p).strip() for p in re.split(r"(?m)^(?=# )", re.sub(r"(?m)^(```\w*|-{3,})\s*$", "", ans)) if p.startswith("# ")]
        lost, alien, strange = refs(old) - refs(" ".join(parts)), refs(" ".join(parts)) - refs(old), W.numbers(" ".join(parts)) - W.numbers(old)
        if len(parts) == 2 and not (lost or alien or strange) and slug(title(parts[1])) not in {*w.pages, ""} and min(len(refs(p)) for p in parts) > 3 and all("## In short" in p for p in parts):
            return re.sub(r"(?m)^# .*$", lambda _: f"# {title(old)}", parts[0], count=1), parts[1]
        why = ("\n\nThe last try was refused: " + "; ".join(x for x in (f"{len(parts)} pages instead of 2" if len(parts) != 2 else "", f"lost: {', '.join(by_number(lost))}" if lost else "",
               f"not on the page: {', '.join(by_number(alien))}" if alien else "", f"numbers that the page does not have: {', '.join(sorted(strange))}" if strange else "") if x) + ".")
    return None


def cut(w, names):
    out = []
    for n, two in zip(names, each(lambda n: split(w, n), names)):
        if two and slug(title(two[1])) not in w.pages:
            name, words = slug(title(two[1])), len(body(w.pages[n]).split()); w.pages[n], w.pages[name] = two
            near_list(w, name, n); w.see_also(n, name); w.see_also(name, n)
            out.append({"page": n, "new": name, "words": [words] + [len(x.split()) for x in two]})
    return out


# ------------------------------------------------------------------ deep: studies that no page cites
def file_studies(w, off, uses=()):
    """Studies that no page cites are put on the page where a reader would miss them; off = {ref: pages}, what a dream has taken off a page stays off that page."""
    f = w.map / "treatments.jsonl"; full = {json.loads(x)["doi"] for x in f.read_text(encoding="utf-8").splitlines() if x} if f.exists() else set()
    rest = [r for r in w.check()["studies no page cites"] if w.studies[r].get("relevance", 3) > 1]
    rest = sorted(rest, key=lambda r: (-len(dict(uses).get(r, ())), w.studies[r].get("doi") not in full, -(w.studies[r].get("citations") or 0)))[:UNCITED]

    def place(b):
        return W.ask_list(w.system, f"THE PAGES OF THE WIKI\n{w.overview()}\n\nSTUDIES THAT NO PAGE CITES\n" + "\n".join(map(w.record, b)) + "\n\nOn which page would a reader miss something without this study? At most 2 pages; an empty list when it is "
                          'off the subject or the page says the same already from many studies.\nReturn a JSON list: {"ref": "E1", "pages": ["<name>"], "why": "<what it adds there, one short sentence>"}', "dream_file", ROOM * 5000)
    todo = defaultdict(list)
    for o in (o for got in each(place, batches(rest, 14)) for o in got):
        for n in [str(x).removesuffix(".md") for x in o.get("pages") or []][:2] if o.get("ref") in rest else []:
            if n in w.pages and n not in off.get(o["ref"], ()) and len(todo[n]) < 8:
                todo[n].append((o["ref"], str(o.get("why") or "")))

    def add(n):
        ps = [paper(w.studies[r]) for r, _ in todo[n]]
        return W.change(w, n, ps, {"how": "adds", "why": " ".join(f"{r}: {why}" for r, why in todo[n])})
    return {"looked at": len(rest), "pages": each(add, list(todo)), "filed": len(set(rest) & set().union(*(refs(body(t)) for t in w.pages.values())))}


def paper(r):
    """A study of the map in the form of a paper's notes."""
    return {**r, "answer": r["finding"], "who": r["data"], "how": r["mechanism"], "outcome": r["measures"], "randomized": r["role"] == "threat", "limits": [], "read": r.get("read") or "abstract",
            "findings": [{"finding": r["finding"], "quote": r.get("quote") or "", "main": True}], "body": " ".join(str(r.get(k) or "") for k in ("title", "finding", "quote", "data", "mechanism", "measures"))}


# ------------------------------------------------------------------ deep: new papers
def find_papers(w, searches, waiting):
    """First the papers that had an idea of the last dream before it did, then for each open question the papers that answer it best."""
    def best(s):
        rows = [r for r in LS.s2_search(s["words"], 30, "2000-2026") or [] if r.get("abstract") and not w.known(r)]
        if not rows:
            return []
        X = w.vectors([f"{r['title']}. {r['abstract']}" for r in rows]); rows = [rows[i] for i in np.argsort(-(X @ w.vectors([s["problem"]])[0]))[:12]]
        got = W.ask_list(SYS, f"QUESTION: {s['problem']}\n\n" + "\n\n".join(f"[{i}] {r['title']} ({r.get('year')}). {r['abstract'][:1500]}" for i, r in enumerate(rows, 1)) +
                         '\n\nWhich of these papers answer the question, or part of it, with data of their own and on political opponents? At most 2, the best first; an empty list when none does. Return a list: {"n": 1}', "dream_papers", ROOM * 4000)
        return [{**rows[o["n"] - 1], "question": s["problem"]} for o in got if type(o.get("n")) is int and 1 <= o["n"] <= len(rows)][:2]
    out = [p for p in waiting if p.get("abstract") and not w.known(p)][:3] + [p for ps in each(best, searches[:4]) for p in ps]
    return list({LS.norm(p["title"]): p for p in out}.values())[:PAPERS]


# ------------------------------------------------------------------ REM: the treatments
def given(r):
    return f"Treatment: {r['mechanism']}. Finding: {r['finding']} Hostility: {r.get('hostility') or r['direction']}."


def line(r):
    return f"[{r['ref']}] {r['short']}, \"{r['title']}\". {given(r)}"


def aim(b):
    return W.ask_list(SYS, f"""Outcome: {DV}.
For each randomized study say what its treatment was MEANT to do to the outcome:
"lower" = an attempt to reduce hostility; "raise" = it provokes, primes or exposes to something expected to increase it;
"neither" = it measures hostility or tests something else (a conjoint, a behavioural game, a consequence of hostility).
Judge the treatment, not the result. Return a list: {{"ref": "E1", "aim": "lower"|"raise"|"neither", "what": "<the treatment in 3 to 8 plain words>"}}

""" + "\n".join(map(line, b)), "dream_aim", ROOM * 12000)


def sort_treatments(w, last):
    """(aims, kinds, kind of each study, disagreements inside each kind). What the last dream sorted is kept; only new studies are sorted, and only
    kinds that changed are read again for disagreements."""
    E = {r: e for r, e in w.studies.items() if r not in w.twin}; rnd = [r for r in E.values() if r["role"] == "threat"]
    A = {r: a for r, a in (last.get("aims") or {}).items() if r in E}
    A.update({o["ref"]: o for got in each(aim, batches([r for r in rnd if r["ref"] not in A], 12)) for o in got if o.get("ref") in E and o.get("aim") in AIMS})
    low = [r for r in rnd if A.get(r["ref"], {}).get("aim") == "lower"]
    K = last.get("kinds") or [k for k in W.ask_list(SYS, f"""These treatments were all meant to lower {DV}. Propose 8 to 14 KINDS that sort them.
A kind says what people are made to do or see, in plain words a student understands (for example "Correct what people believe about the other side").
Kinds must not overlap, must not be mixtures, and none may be called other, mixed, general, psychological or institutional.
Return a list: {{"kind": "<name>", "means": "<one sentence>", "not": "<what belongs elsewhere>"}}

""" + "\n".join(f"- {A[r['ref']].get('what')}: {r['mechanism'][:140]}" for r in low), "dream_kinds", ROOM * 12000) if k.get("kind")]
    listing = "\n".join(f"{i}. {k['kind']}: {k.get('means')} (not: {k.get('not')})" for i, k in enumerate(K, 1))
    old = {r: i for r, i in (last.get("kind_of") or {}).items() if r in E}; where = dict(old)

    def place(b):
        return W.ask_list(SYS, f"KINDS\n{listing}\n\nPut each study into the ONE kind of its main treatment, or null when none fits.\n"
                          'Return a list: {"ref": "E1", "kind": <number or null>}\n\n' + "\n".join(map(line, b)), "dream_place", ROOM * 8000)
    for o in (o for got in each(place, batches([r for r in low if r["ref"] not in (last.get("aims") or {})], 12)) for o in got):
        if o.get("ref") in E and str(o.get("kind")).isdigit() and 1 <= int(o["kind"]) <= len(K):
            where[o["ref"]] = int(o["kind"])
    by = defaultdict(list)
    for r in low:
        by[where.get(r["ref"])].append(r)

    def clash(i):
        before = (last.get("disagreements") or {}).get(str(i))
        if len(by[i]) < 3 or (before and {r["ref"] for r in by[i]} == {r for r, k in old.items() if k == i}):
            return i, before
        o, _ = DS.ask_obj(SYS, f"""Kind of treatment: {K[i - 1]['kind']}. Outcome: {DV}.
Where do these results DISAGREE, and what difference between the studies (who, where, what exactly was done, which measure) could explain it?
Return {{"sums_up": "<one or two sentences on what the records show together, with refs>",
"disagreements": [{{"what": "<sentence with refs of both sides>", "maybe_because": "<a guess, marked as a guess>", "refs": ["E1", "E2"]}}]}}. At most 3; an empty list when they agree.

""" + "\n".join(line(r) + f" Where: {r['data']}. Measure: {r['measures']}" for r in by[i][-30:]), "dream_clash", ROOM * 10000)
        return i, o
    return rnd, A, K, where, by, dict(each(clash, range(1, len(K) + 1)))


# ------------------------------------------------------------------ REM: ideas
def tried_to_lower(w):
    """The studies of the map that tried to lower hostility, as the newest dream has sorted them."""
    done = W.dreams(w.map); D = json.loads((done[-1] / "dream.json").read_text(encoding="utf-8")) if done else {}
    return [w.studies[r] for r, a in (D.get("aims") or {}).items() if a["aim"] == "lower" and r in w.studies and r not in w.twin]


def groups(w):
    """What each group of people was given in the studies that were read in full, and what it was compared with: {ref: text}."""
    f, out = w.map / "treatments.jsonl", defaultdict(list); of = {str(s["doi"]).lower(): w.twin.get(r, r) for r, s in w.studies.items() if s.get("doi")}
    for t in map(json.loads, filter(str.strip, f.read_text(encoding="utf-8").splitlines() if f.exists() else [])):
        if str(t.get("doi")).lower() in of:
            out[of[str(t["doi"]).lower()]].append(f"- {t['name']}: {t['what_participants_did']} (compared with: {t.get('control') or 'not said'})")
    return {r: "\n".join(dict.fromkeys(v))[:2500] for r, v in out.items()}


def nearest(ideas, rows, full=()):
    """The studies of the map that come closest to each idea, as papers for look_up(), which judges them one idea at a time; full = what groups() knows about them.
    The model gets every study that tried to lower hostility, not those that a search finds, which missed two of seven in a test. Asked for a verdict on all ideas
    at once, it calls each of them done."""
    got = W.ask_list(SYS, f"""Each idea is a treatment for an experiment on {DV}. Further down are all {len(rows)} studies of the map that tried to lower it.
For each idea name the studies whose participants were given something closest to it, the closest first, at most {NEAR}. What people did or read counts, not the topic or the wording.
Return a list with every idea: {{"n": <number of the idea>, "refs": ["E1", "E9"]}}

IDEAS
""" + "\n".join(f"{n}. {o['title']}: {o['idea']}" for n, o in enumerate(ideas, 1)) + "\n\nSTUDIES\n" + "\n".join(map(line, rows)), "dream_nearest", ROOM * 12000)
    E, refs = {r["ref"]: r for r in rows}, {o.get("n"): o.get("refs") for o in got if type(o.get("n")) is int}
    return [[{"title": E[r]["title"], "year": E[r].get("year"), "doi": E[r].get("doi"), "abstract": given(E[r]), "ref": r, **({"groups": full[r]} if r in full else {})} for r in dict.fromkeys(map(str, refs.get(n) or [])) if r in E][:NEAR]
            for n in range(1, len(ideas) + 1)]


def shown(w, rs, n=9):
    """The n studies of a kind that the dream sees when it has ideas: four from the front, then those that the ideas of earlier dreams used least, the newest of the map first.
    Always the first nine meant that a study taken in later was never seen."""
    used = Counter(x for f in (w.map / "dreams").glob("*/dream.json") for o in json.loads(f.read_text(encoding="utf-8")).get("ideas") or [] for x in o.get("refs") or [])
    front, rest = rs[:4], rs[4:]
    return front + sorted(rest, key=lambda r: (used[r["ref"]], -int(re.sub(r"\D", "", r["ref"]))))[:n - len(front)]


def have_ideas(w, K, where, by):
    """Ideas that nobody is known to have tested, and those that turned out to be done: (ideas, done before, dropped). Each is compared with the closest studies
    of the map and with what Semantic Scholar finds.
    The prompt is that of the first dream and stays as it is. It shows the records themselves and asks for joins of two tested treatments. Tried with the same model
    and records on 17 December 2026: told to avoid the ideas of earlier dreams it gave contrived joins; with the prompts of the idea-generation step, which show
    counts instead of records and ask for what is untypical, it gave abstract reframings without a study behind them. What cannot be fielded is sorted out later, not here."""
    E, good, done, dropped = w.studies, [], [], 0
    table = "\n\n".join(f"KIND {K[i - 1]['kind']}\n" + "\n".join(map(line, shown(w, by[i]))) for i in range(1, len(K) + 1) if by[i])
    got = W.ask_list(SYS, f"""Outcome to lower: {DV}. Connect findings that no single study here connects. Propose up to {IDEAS} candidate ideas for a short text-based
survey experiment. Each joins records of at least TWO different kinds, and must not repeat a treatment that a record already tested.
Return a list: {{"title": "", "idea": "<what people would read, two or three sentences>", "why": "<the reasoning, with refs>", "refs": ["E1", "E9"], "closest_tested": "<ref of the most similar tested treatment>", "could_fail": "<the strongest reason it may not work>"}}

{table}""", "dream_ideas", ROOM * 14000)
    new = []
    for o in got:
        r = [x for x in dict.fromkeys(named_refs(o)) if x in E]
        if o.get("title") and len({where.get(x) for x in r} - {None}) >= 2 and not set(named_refs(o)) - set(E):
            new.append(dict(o, refs=r))
        else:
            dropped += 1
    new = new[:IDEAS]; close = nearest(new, [r for rs in by.values() for r in rs], groups(w)) if new else []
    with cf.ThreadPoolExecutor(4) as ex:
        looked = list(ex.map(lambda o, near: look_up("I", o["title"], o["idea"], near), new, close))
    for o, t in zip(new, looked):
        o["done"] = {k: t[k] for k in ("searched", "judged", "hits", "no answer") if k in t}
        (done if any(h["verdict"] == "same" for h in t["hits"]) else good).append(o)
    return good, done, dropped


# ------------------------------------------------------------------ deep: rules
def learn(w, faults):
    """A fault that came up at least three times becomes a rule; the script counts."""
    rules = w.rules; learned = re.findall(r"(?m)^- .*\(seen \d+ times", rules)
    if len(faults) < 3 or len(learned) >= 10:
        return []
    got = W.ask_list(w.system, "FAULTS FOUND IN THE WIKI SINCE THE LAST DREAM\n" + "\n".join(f"{i}. {f}" for i, f in enumerate(faults, 1)) +
                     "\n\nIs there a fault that came up at least three times and that a rule would prevent? Say the rule to the one who writes the pages, in one plain sentence that can be followed; not what the rules say already.\n"
                     'Return a JSON list of at most 2: {"rule": "<one sentence>", "faults": [<numbers of the faults it would have prevented>]}. An empty list when nothing keeps coming back.', "dream_rules", ROOM * 10000)
    out = []
    for o in got[:2]:
        n = len({x for x in o.get("faults") or [] if type(x) is int and 1 <= x <= len(faults)}); rule = " ".join(str(o.get("rule") or "").split())
        if n >= 3 and 4 < len(rule.split()) < 50:
            out.append({"rule": rule, "seen": n})
    if out:
        rules = rules.rstrip() + ("" if "## Learned while keeping it" in rules else "\n\n## Learned while keeping it")
        gap = "\n" if re.search(r"(?m)^- .*\Z", rules) else "\n\n"
        (w.dir / "SCHEMA.md").write_text(rules + gap + "\n".join(f"- {o['rule']} (seen {o['seen']} times by {datetime.now():%Y-%m-%d})" for o in out) + "\n", encoding="utf-8")
    return out


# ------------------------------------------------------------------ the dream
def page_link(w, n):
    return f"[{title(w.pages[n])}](../../wiki/{n}.md)"


def many(n, what):
    return f"{n} {what}" if n == 1 else f"{n} {what[:-1] + 'ies' if what.endswith('y') else what + 's'}"


def wording(made):
    return "; ".join(m["why"] or "a sentence" for m in made)


def below(t):
    """A page without its "In short"."""
    a, b = W.short_at(t)
    return body(t)[:a] + body(t)[b:]


def repair(w, last, rem=None):
    """The deep phase without the rules: rem = what light and REM sleep found. Returns what was done. A map without a wiki has nothing to repair: the first dream only sorts the treatments, and `wiki.py build` starts from it."""
    if not w.pages:
        return {"studies filed": {"looked at": 0, "pages": [], "filed": 0}, "pages": {}, "taken off": {}, **{k: [] for k in ("checked", "contradictions", "second look", "links", "new pages", "cut in two", "puzzles", "searches", "promoted", "merged", "taken in", "wanted")}}
    rem = {"used": {}, "twice": [], "clashes": [], "patterns": [], "name": "", **(rem or {})}; then = {n: below(t) for n, t in w.pages.items()}
    D = {"checked": each(lambda n: check_page(w, n), [n for n, t in w.pages.items() if (last.get("pages") or {}).get(n) != mark(t)])}
    silent = {c["page"] for c in D["checked"] if c.get("no answer")}
    w.save(); D["pages"] = {n: mark(t) for n, t in w.pages.items() if n not in silent}      # the next dream checks what changes after this, and what got no answer
    seen = look_round(w, last)
    spots = seen["contradiction"][:12]; told = {frozenset(o["passages"]) for o in spots}                       # a sentence that has been corrected since is no clash any more
    spots += [o for o in rem["clashes"] if frozenset(o["passages"]) not in told and all(W.locate(body(w.pages[n]), p) for n, p in zip(o["pages"], o["passages"]))][:12]
    D["contradictions"], D["second look"] = carry_out(w, each(lambda o: settle(w, o), spots))
    D["merged"] = merge(w, rem["twice"]); D["promoted"] = [p["id"] for p in promote(w, rem["patterns"], rem["used"], rem["name"])]
    D["links"] = [{"pages": o["pages"][:2], "why": o["problem"]} for o in seen["link"] if w.see_also(*o["pages"][:2])]
    D["new pages"] = [x for x in (put_in_place(w, o, text) for o, text in zip(seen["page"][:2], each(lambda o: new_page(w, o), seen["page"][:2]))) if x]
    D["cut in two"] = cut(w, [n for k, n in w.check()["long pages"] if k > LONG and "/" not in n][:3])
    then.update({n: below(w.pages[n]) for x in D["new pages"] + D["cut in two"] for n in (x["page"], x.get("new")) if n})
    D["taken off"] = {r: list(ns) for r, ns in (last.get("taken off") or {}).items()}
    for r, n in taken_off(D):
        D["taken off"][r] = sorted({n, *D["taken off"].get(r, [])})
    D["studies filed"] = file_studies(w, D["taken off"], rem["used"])
    each(lambda n: W.sum_up(w, n), [n for n, t in w.pages.items() if below(t) != then.get(n) or len(t[slice(*W.short_at(t))].split()) > W.SHORT])
    D["puzzles"] = [{"pages": o["pages"], "why": o["why"]} for o in D["contradictions"] if o["verdict"] == "open" and o["why"]]
    w.save("\n".join(f"- {' / '.join(title(w.pages[n]) for n in p['pages'])}: {p['why']}" for p in D["puzzles"]) or "No contradiction is open.")
    D["searches"] = [{k: o.get(k) for k in ("problem", "words")} for o in seen["search"][:4]]
    papers, before = find_papers(w, seen["search"], last.get("to_read") or []), len(w.since_last_dream())
    D["taken in"] = [{"ref": g["ref"], "short": g["short"], "title": g["title"], "read": g["read"], "pages": [d["page"] for d in g["done"] if d["made"]]} for g in W.take_in(w, papers, found=True)] if papers else []
    D["wanted"] = WANTED.findall(w.since_last_dream()[before:])
    for n in w.check()["pages nobody links to"]:                      # the page nearest in meaning links to it
        others = [x for x in w.pages if x != n and "/" not in x]
        if others:
            near = others[int(np.argmax(w.vectors([w.in_short(x) for x in others]) @ w.vectors([w.in_short(n)])[0]))]
            if w.see_also(near, n):
                D["links"].append({"pages": [near, n], "why": "no page linked to it"})
    return D


def merge(w, twice):
    """Two records of one study: the less cited one is marked as the same study as the other (evidence.json or added.jsonl), so that it counts once. Nothing is deleted."""
    done = []
    for o in twice:
        a, b = sorted(o["refs"], key=lambda r: (bool(re.search(r"osf|ssrn|arxiv|preprint|10\.31", f"{w.studies[r].get('doi')} {w.studies[r].get('venue')}", re.I)), -(w.studies[r].get("citations") or 0)))
        if a in w.twin or b in w.twin:
            continue
        for f in (w.map / "evidence.json", w.map / "added.jsonl"):
            t = f.read_text(encoding="utf-8") if f.exists() else ""; doc = json.loads(t) if f.suffix == ".json" else None
            rows = doc["evidence"] if doc else [json.loads(x) for x in t.splitlines() if x.strip()]; hit = [r for r in rows if r["ref"] == b]
            if hit:
                hit[0]["same_study_as"] = a
                f.write_text(json.dumps(doc, ensure_ascii=False, indent=1) if doc else "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
                w.twin[b] = a; done.append({"kept": a, "same": b, "why": o["why"]})
    return done


def taken_off(D):
    """The studies that the check of the pages took off a page in this dream, as (ref, page)."""
    return [(r, c["page"]) for c in D["checked"] for m in c["made"] for r in m.get("dropped", ())]


def faults(w, D):
    """Everything that had to be corrected since the last dream, in a few words each."""
    out = [m["why"] for c in D["checked"] for m in c["made"] if m["why"]] + [o["problem"] for o in D["contradictions"] if o["verdict"] == "settled"]
    out += re.findall(r"(?:corrected|taken back): ([^;)]+)", w.since_last_dream()) + [s.split(": ", 1)[-1] for s in D["second look"] + [s for c in D["checked"] + D["studies filed"]["pages"] for s in c["second look"]] if not s.startswith("no second")]
    return [" ".join(str(x).split())[:200] for x in out][-150:]


def study_link(w, r):
    s = w.studies[r]
    return f"[{s['short']}](https://doi.org/{s['doi']})" if s.get("doi") else s["short"]


def with_links(w, t):
    """A text in which each ref is the study's name and address. Brackets go when they hold refs alone; "(E7, and E9 for old people)" keeps them."""
    t = re.sub(r"[\[(](E\d+(?:(?:,? and|[,;])\s*E\d+)*)[\])]", r"\1", str(t or ""))
    return re.sub(r"\bE\d+\b", lambda m: study_link(w, m[0]) if m[0] in w.studies else m[0], t)


def ideas_part(w, D, tried):
    """The ideas that stay, each with what comes closest to it, and those that had been done. An idea keeps its number."""
    doi, named, L = lambda h: f"[{h['title']}](https://doi.org/{h['doi']})" if h.get("doi") else h["title"], lambda t: with_links(w, t), []
    for n, o in enumerate(D["ideas"], 1):
        t = o["done"]
        L.append(f"- **{o.get('id') or f'I{n}'}. {o.get('title')}.** {named(o.get('idea'))}\n   - Why: {named(o.get('why'))}\n   - Closest already tested: {named(o.get('closest_tested'))}\n   - Could fail because: {named(o.get('could_fail'))}\n   - Has it been done? "
                 + f"Not by the {tried} studies of the map that tried to lower hostility. " + (f"Not in the {t['searched']} papers that a search found." if t["judged"] else "The search found nothing to judge.") + (" The model gave no verdict on some of them." if t.get("no answer") else "")
                 + "".join(f" {SAYS[h['verdict']]}: {doi(h)} ({h['year']}{', in the map' if h.get('ref') else ''}), \"{h['quote']}\" Still new: {h['differs']}" for h in t["hits"][:2]))
    if D["done_before"]:
        L.append("\n### Thought of, and then found to be done\n")
        L += [f"- **{o['id'] + '. ' if o.get('id') else ''}{o['title']}.** {named(o['idea'])} Done by {doi(o['done']['hits'][0])} ({o['done']['hits'][0]['year']}{', a study of this map' if o['done']['hits'][0].get('ref') else ''}): \"{o['done']['hits'][0]['quote']}\"" for o in D["done_before"]]
    return "\n".join(L)


def report(w, D, last, when):
    """DREAM.md: what was found about the treatments, the ideas, what to read next, and what changed in the wiki."""
    E, K, by, A, rnd = w.studies, D["kinds"], D["by"], D["aims"], D["rnd"]
    link, named = lambda x: study_link(w, x), lambda t: with_links(w, t)                                              # noqa: E731
    count = lambda rows: Counter(r.get("hostility") or "unsure" for r in rows)                                        # noqa: E731
    row = lambda c: f"{c['less']} | {c['more']} | {c['none']} | {sum(c.values()) - c['less'] - c['more'] - c['none']}"   # noqa: E731
    aims = Counter(a["aim"] for r, a in A.items() if r in {x["ref"] for x in rnd})
    dreamer = LS.UPPER_MODEL.split("/")[-1] if LS.UPPER_MODEL == LS.TEXT_MODEL else f"{LS.UPPER_MODEL.split('/')[-1]} (thinking) and {LS.TEXT_MODEL.split('/')[-1]} (reading)"
    L = [f"# A dream of the map by {dreamer}, {when.day} {when:%B %Y}, {when:%H:%M}\n",
         f"*The model went over the stored records and the wiki{f', and read {many(len(D['taken in']), 'new paper')}' if D['taken in'] else ''}. This is thinking, **not evidence**: check the linked studies before using any of it.*"
         + (f" *It started from the dream [{D['after']}](../{D['after']}/DREAM.md).*" if D["after"] else "") + "\n",
         f"## What the treatments were meant to do\n\nOf {len(rnd)} randomized studies, {aims['lower']} tried to lower hostility, {aims['raise']} tried to provoke it, {aims['neither']} did neither"
         f"{f', {len(rnd) - sum(aims.values())} were not sorted' if len(rnd) > sum(aims.values()) else ''}.\n\n| Meant to | Lowered it | Raised it | No effect | Mixed, unclear or another outcome |\n|---|---|---|---|---|"]
    L += [f"| {a} | {row(count([r for r in rnd if A.get(r['ref'], {}).get('aim') == a]))} |" for a in AIMS]
    L.append("\n## What has been tried to lower it\n\n| Kind of treatment | Studies | Lowered it | Raised it | No effect | Mixed, unclear or another outcome |\n|---|---|---|---|---|---|")
    order = sorted((i for i in range(1, len(K) + 1) if by[i]), key=lambda i: -len(by[i]))
    L += [f"| **{K[i - 1]['kind']}**: {K[i - 1].get('means')} | {len(by[i])} | {row(count(by[i]))} |" for i in order]
    L.append(f"\n{len(by[None])} studies fit no kind.\n\n## Where the results disagree\n")
    for i in order:
        c = D["disagreements"].get(i)
        if c:
            L.append(f"### {K[i - 1]['kind']}\n\n{named(c.get('sums_up'))}\n")
            L += [f"- {named(d.get('what'))} *Perhaps because:* {named(d.get('maybe_because'))}" for d in c.get("disagreements") or [] if isinstance(d, dict) and len({x for x in named_refs(d) if x in E}) >= 2] + [""]
    L.append("## Connections nobody in the map has made\n\n" + ideas_part(w, D, sum(map(len, by.values()))))
    L.append(f"\n{D['dropped']} more were dropped by the script (no such record, or only one kind of treatment).\n\n## To read next\n")
    L += [f"- {p['title']} ({p.get('year')})" + (f", https://doi.org/{p['doi']}" if p.get("doi") else "") + ": had one of these ideas before; the next dream reads it" for p in D["to_read"]]
    if D["unread"]:
        L.append(f"\n{len(D['unread'])} candidate reviews had no text. The first 15, by closeness to the topic and citations:\n")
        L += [f"- {v['title']} ({v.get('year')}), {v.get('citations') or 0} citations" + (f", https://doi.org/{v['doi']}" if v.get("doi") else "") for v in D["unread"][:15]]
    L.append("\n## What this dream changed in the wiki\n")
    for c in D["checked"]:
        if c["made"]:
            L.append(f"- {page_link(w, c['page'])}: {many(len(c['made']), 'sentence')} corrected ({wording(c['made'])})")
    silent = [c["page"] for c in D["checked"] if c.get("no answer")]
    L.append(f"\n{many(len(D['checked']) - len(silent), 'page')} checked against the records of the studies cited there, {sum(not c['made'] for c in D['checked']) - len(silent)} needed nothing."
             + (f" The model gave no answer about {', '.join(page_link(w, n) for n in silent)}: the next dream checks {'it' if len(silent) == 1 else 'them'}." if silent else "") + "\n")
    for o in D["contradictions"]:
        if o["verdict"] in ("settled", "open"):
            L.append(f"- **{'Settled' if o['verdict'] == 'settled' else 'Open'}**, {' and '.join(page_link(w, n) for n in o['pages'])}: {named(o['why'])}")
    L += [f"- **New page**, {page_link(w, p['page'])}, {p['studies']} studies: {named(p['why'])}" for p in D["new pages"]]
    L += [f"- **Cut in two**, {page_link(w, p['page'])} and {page_link(w, p['new'])}: {p['words'][0]} words became {p['words'][1]} and {p['words'][2]}" for p in D["cut in two"]]
    off = defaultdict(list)
    for r, n in taken_off(D):
        off[n].append(link(r))
    L += [f"- **Taken off** {page_link(w, n)}, about something else: {', '.join(v)}" for n, v in off.items()]
    f = D["studies filed"]
    L += [f"- **{f['filed']} of {f['looked at']} studies that no page cited** were filed on {many(sum(bool(p['made']) for p in f['pages']), 'page')}."] if f["looked at"] else []
    L += [f"- **Taken in**, [{g['short']}](../../wiki/sources/{g['ref']}.md), {g['title']}: changed {', '.join(page_link(w, n) for n in g['pages']) or 'no page'}" for g in D["taken in"]]
    L += [f"- **Linked**: {many(len(D['links']), 'link')} between pages added."] if D["links"] else []
    L += [f"- **One study, stored twice**: {link(o['same'])} is {link(o['kept'])}; it counts once from now on." for o in D["merged"]]
    L += [f"- **A pattern has passed its trial** and stands on {page_link(w, PATTERNS)}: {named(p['text'])}" for p in D["patterns"] if p["id"] in D["promoted"]]
    L += [f"- **A new rule** ([the rules](../../wiki/SCHEMA.md)), after {o['seen']} faults of the same sort: {o['rule']}" for o in D["rules"]]
    trial = [p for p in D["patterns"] if not p.get("page") and not p.get("refuted")]
    L += [f"\n## Patterns on trial\n\nGuesses that hold across several questions. One goes into the wiki when two dreams saw it, five studies on three pages show it, and a second reading of their records agrees.\n"] if trial or D["forgotten"] else []
    L += [f"- **{p['id']}.** {named(p['pattern'])} For: {', '.join(map(link, p['for'][:8]))}{' and ' + str(len(p['for']) - 8) + ' more' if len(p['for']) > 8 else ''}.{' Against: ' + ', '.join(map(link, p['against'][:5])) + '.' if p['against'] else ''} *Still lacks: {'; '.join(p.get('lacks') or ['an answer of the model'])}.*" for p in trial]
    L += [f"- Given up after a second reading: {p['pattern']} ({p['refuted']})" for p in D["patterns"] if p.get("refuted") and p.get("trial", {}).get("dream") == D["name"]] + [f"- Forgotten, not seen in {FORGET} dreams: {t}" for t in D["forgotten"]]
    L.append(f"\n## The three phases\n\n- **Light**: {len(D['used'])} studies have been drawn on by questions, reviews and notes; {many(len(D['twice']), 'study')} stored twice.\n- **REM**: {D['pairs read']} pairs of sentences from different pages read side by side, {len(D['clashes'])} did not fit together; {len(D['ideas'])} ideas; {len(trial)} patterns on trial."
             f"\n- **Deep**: {sum(len(c['made']) for c in D['checked'])} sentences corrected, {sum(o['verdict'] == 'settled' for o in D['contradictions'])} contradictions settled, {len(D['promoted'])} patterns taken into the wiki.")
    return "\n".join(L) + "\n"


def one_a_line(d):
    """JSON with every item of a list on a line of its own: short enough for git, and a change stays readable."""
    row = lambda x: json.dumps(x, ensure_ascii=False)                                                # noqa: E731
    return "{\n" + ",\n".join(f"{row(k)}: " + ("[\n" + ",\n".join(map(row, v)) + "\n]" if v and isinstance(v, list) else row(v)) for k, v in d.items()) + "\n}\n"


def dream(where, after=None):
    when, w = datetime.now(), Wiki(where); before = W.dreams(where)
    start = w.map / "dreams" / after if after else before[-1] if before else None
    last = json.loads((start / "dream.json").read_text(encoding="utf-8")) if start else {}
    W.map_search.build_index(w.map)                                    # new pages look for their studies in it
    name, f = f"{when:%Y-%m-%d-%H%M}-{NAME}", w.map / "dreams" / "patterns.json"; P = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    D = {"model": LS.UPPER_MODEL, "reading_model": LS.TEXT_MODEL, "when": f"{when:%Y-%m-%d %H:%M}", "after": start.name if start else None, "name": name}
    U = used(w); D["used"] = {r: len(v) for r, v in U.items()}                                                        # light
    D["twice"], D["looked at twice"] = stored_twice(w, last); print("light:", len(U), "studies used,", len(D["twice"]), "stored twice", flush=True)
    D["rnd"], D["aims"], D["kinds"], D["kind_of"], D["by"], D["disagreements"] = sort_treatments(w, last)              # REM
    D["clashes"], D["pairs read"] = clashes(w) if w.pages else ([], 0)
    P = patterns(w, [p for p in P if not p.get("refuted")], D["kinds"], D["by"], name) + [p for p in P if p.get("refuted")] if w.pages else P
    D["ideas"], D["done_before"], D["dropped"] = have_ideas(w, D["kinds"], D["kind_of"], D["by"])
    print("REM:", len(D["clashes"]), "clashes in", D["pairs read"], "pairs,", len(P), "patterns on trial,", len(D["ideas"]), "ideas", flush=True)
    D.update(repair(w, last, {"used": U, "twice": D["twice"], "clashes": D["clashes"], "patterns": P, "name": name}))     # deep
    D["rules"] = learn(w, faults(w, D)); late = {d.name for d in before[-FORGET + 1:]} | {name}
    D["forgotten"] = [p["pattern"] for p in P if not p.get("page") and not p.get("refuted") and len(before) >= FORGET and not late & set(p["seen"])]
    D["patterns"] = [p for p in P if p["pattern"] not in D["forgotten"]]
    for n, o in enumerate(D["ideas"], 1):
        o["id"] = f"I{n}"
    D["to_read"] = [dict(p) for p in {h["title"]: h for o in D["done_before"] for h in o["done"]["hits"][:1]}.values() if not w.known(p)]
    for o in D["ideas"] + D["done_before"]:
        for h in o["done"]["hits"]:
            h.update({"ref": w.known(h)["ref"]} if w.known(h) else {})
        o["done"]["hits"] = [{k: h[k] for k in ("verdict", "title", "year", "doi", "quote", "differs", "ref") if k in h} for h in o["done"]["hits"]]
    unread = [v for p in LS.OUT.glob("records/reviews*.json") for v in json.loads(p.read_text()).values() if not v.get("read")]
    D["unread"] = sorted({v["key"]: v for v in unread}.values(), key=lambda v: (-(v.get("on_topic") or 0), -(v.get("citations") or 0)))
    if w.pages:
        w.save(re.search(r"(?ms)^## Where pages pull against each other\n+(.*?)(?=^## |\Z)", (w.dir / "index.md").read_text(encoding="utf-8")).group(1))
    out = w.map / "dreams" / name; out.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps(D["patterns"], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "DREAM.md").write_text(report(w, D, last, when), encoding="utf-8")
    (out / "dream.json").write_text(one_a_line({k: v for k, v in D.items() if k not in ("rnd", "by", "unread")}), encoding="utf-8")
    fixed = sum(len(c["made"]) for c in D["checked"])
    w.log("dream", f"[{out.name}](../dreams/{out.name}/DREAM.md)" + (f", after {start.name}" if start else ""),
          [f"{fixed} sentences corrected on {sum(bool(c['made']) for c in D['checked'])} of {len(D['checked'])} pages checked"] +
          [f"{o['pages'][0]} and {o['pages'][1]}: {o['verdict']}. {o['why']}" for o in D["contradictions"] if o["verdict"] in ("settled", "open")] +
          [f"new page: {p['page']}, {p['studies']} studies" for p in D["new pages"]] + [f"cut in two: {p['page']} and {p['new']}" for p in D["cut in two"]] +
          [f"{D['studies filed']['filed']} of {D['studies filed']['looked at']} studies that no page cited were filed", f"{len(D['taken in'])} papers taken in, {len(D['links'])} links added",
           f"{len(D['ideas'])} ideas, {len(D['done_before'])} more had been done before"] + [f"new rule: {o['rule']}" for o in D["rules"]])
    W.map_search.build_index(w.map)
    c = w.check()
    print("DREAM", out.name, "|", fixed, "sentences corrected |", Counter(o["verdict"] for o in D["contradictions"]), "|", len(D["new pages"]), "new pages,", len(D["cut in two"]), "cut in two |", D["studies filed"]["filed"], "studies filed |",
          len(D["taken in"]), "papers taken in |", len(D["ideas"]), "ideas,", len(D["done_before"]), "done before,", D["dropped"], "dropped |", len(D["rules"]), "rules | wiki:", len(w.pages), "pages,", c["cited"], "of", c["studies"], "studies cited")
    return out


if __name__ == "__main__":
    dream(sys.argv[1], sys.argv[sys.argv.index("--after") + 1] if "--after" in sys.argv else None)
