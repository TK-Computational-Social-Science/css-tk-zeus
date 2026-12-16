#!/usr/bin/env python3
"""A dream of the map: a pass over what is already stored, with no new papers.

    python3 dream.py memory_maps/polarization_affect        # writes <map>/dreams/<date>-<model>/

It (1) asks of every randomized study whether its treatment was meant to lower or to raise the outcome, (2) sorts the
treatments meant to lower it into plain, specific kinds, (3) looks for results that disagree within a kind, (4) connects
findings of different kinds into candidate ideas, (5) lists reviews still to be read. A dream is thinking, NOT evidence: it is
kept apart from the map, the map's files are not changed, every thought names the records (E12) it comes from, and a script
drops a thought whose records do not exist. All counts are made by the script, not by the model.
"""
import concurrent.futures as cf, csv, json, re, sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import derive_structure as DS
import lit_search as LS

SYS = ("You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. "
       "Name records by their ref, like E12. Output only valid JSON." + LS.THINK_BRIEF)
ROOM = 1 if "gemma" in LS.TEXT_MODEL.lower() else 3          # models that think share the limit between thought and answer
AIMS = ["lower", "raise", "neither"]
M = Path(sys.argv[1]); NAME = "codex" if LS.TEXT_MODEL.startswith("codex/") else re.sub(r"[^a-z0-9.]+", "-", LS.TEXT_MODEL.split("/")[-1].lower())
OUT = M / "dreams" / f"{date.today().isoformat()}-{NAME}"; OUT.mkdir(parents=True, exist_ok=True)
doc = json.loads((M / "evidence.json").read_text(encoding="utf-8")); E = {r["ref"]: r for r in doc["evidence"]}
DV = "affective polarization (dislike and distrust of political opponents)"
rnd = [r for r in doc["evidence"] if r["role"] == "threat"]          # randomized, on this outcome


def line(r):
    return f"[{r['ref']}] {r['short']}, \"{r['title']}\". Treatment: {r['mechanism']}. Finding: {r['finding']} Direction: {r['direction']}."


def refs(o, allowed):
    return [x for x in dict.fromkeys(re.findall(r"E\d+", json.dumps(o))) if x in allowed]


def batches(rows, n):
    return [rows[i:i + n] for i in range(0, len(rows), n)]


def each(fn, parts):
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        return list(ex.map(fn, parts))


# 1 what was the treatment meant to do
def aim(b):
    got, _ = DS.ask_list(SYS, f"""Outcome: {DV}.
For each randomized study say what its treatment was MEANT to do to the outcome:
"lower" = an attempt to reduce hostility; "raise" = it provokes, primes or exposes to something expected to increase it;
"neither" = it measures hostility or tests something else (a conjoint, a behavioural game, a consequence of hostility).
Judge the treatment, not the result. Return a list: {{"ref": "E1", "aim": "lower"|"raise"|"neither", "what": "<the treatment in 3 to 8 plain words>"}}

""" + "\n".join(map(line, b)), "dream_aim", ROOM * 12000)
    return got


A = {o["ref"]: o for got in each(aim, batches(rnd, 12)) for o in got if isinstance(o, dict) and o.get("ref") in E and o.get("aim") in AIMS}
low = [r for r in rnd if A.get(r["ref"], {}).get("aim") == "lower"]

# 2 plain kinds of treatment
got, _ = DS.ask_list(SYS, f"""These treatments were all meant to lower {DV}. Propose 8 to 14 KINDS that sort them.
A kind says what people are made to do or see, in plain words a student understands (for example "Correct what people believe about the other side").
Kinds must not overlap, must not be mixtures, and none may be called other, mixed, general, psychological or institutional.
Return a list: {{"kind": "<name>", "means": "<one sentence>", "not": "<what belongs elsewhere>"}}

""" + "\n".join(f"- {A[r['ref']].get('what')}: {r['mechanism'][:140]}" for r in low), "dream_kinds", ROOM * 12000)
K = [k for k in got if isinstance(k, dict) and k.get("kind")]
listing = "\n".join(f"{i}. {k['kind']}: {k.get('means')} (not: {k.get('not')})" for i, k in enumerate(K, 1))


def place(b):
    got, _ = DS.ask_list(SYS, f"KINDS\n{listing}\n\nPut each study into the ONE kind of its main treatment, or null when none fits.\n"
                         'Return a list: {"ref": "E1", "kind": <number or null>}\n\n' + "\n".join(map(line, b)), "dream_place", ROOM * 8000)
    return got


where = {}
for o in (o for got in each(place, batches(low, 12)) for o in got if isinstance(o, dict)):
    if o.get("ref") in E and str(o.get("kind")).isdigit() and 1 <= int(o["kind"]) <= len(K):
        where[o["ref"]] = int(o["kind"])
by = defaultdict(list)
for r in low:
    by[where.get(r["ref"])].append(r)


# 3 disagreements inside a kind
def clash(i):
    if len(by[i]) < 3:
        return i, None
    o, _ = DS.ask_obj(SYS, f"""Kind of treatment: {K[i - 1]['kind']}. Outcome: {DV}.
Where do these results DISAGREE, and what difference between the studies (who, where, what exactly was done, which measure) could explain it?
Return {{"sums_up": "<one or two sentences on what the records show together, with refs>",
"disagreements": [{{"what": "<sentence with refs of both sides>", "maybe_because": "<a guess, marked as a guess>", "refs": ["E1", "E2"]}}]}}. At most 3; an empty list when they agree.

""" + "\n".join(line(r) + f" Where: {r['data']}. Measure: {r['measures']}" for r in by[i][:30]), "dream_clash", ROOM * 10000)
    return i, o


C = dict(each(clash, range(1, len(K) + 1)))

# 4 connections
table = "\n\n".join(f"KIND {K[i - 1]['kind']}\n" + "\n".join(line(r) for r in by[i][:9]) for i in range(1, len(K) + 1) if by[i])
got, _ = DS.ask_list(SYS, f"""Outcome to lower: {DV}. Connect findings that no single study here connects. Propose up to 8 candidate ideas for a short text-based
survey experiment. Each joins records of at least TWO different kinds, and must not repeat a treatment that a record already tested.
Return a list: {{"title": "", "idea": "<what people would read, two or three sentences>", "why": "<the reasoning, with refs>", "refs": ["E1", "E9"], "closest_tested": "<ref of the most similar tested treatment>", "could_fail": "<the strongest reason it may not work>"}}

{table}""", "dream_ideas", ROOM * 14000)
ideas, dropped = [], 0
for o in got:
    r = refs(o, E) if isinstance(o, dict) else []
    if len({where.get(x) for x in r} - {None}) >= 2 and not set(re.findall(r"E\d+", json.dumps(o))) - set(E):
        ideas.append(dict(o, refs=r))
    else:
        dropped += 1

# 5 reading list
unread = []
for p in DS.LS.OUT.glob("records/reviews*.json"):
    unread += [v for v in json.loads(p.read_text()).values() if not v.get("read")]
unread = sorted({v["key"]: v for v in unread}.values(), key=lambda v: (-(v.get("on_topic") or 0), -(v.get("citations") or 0)))

link = lambda x: f"[{E[x]['short']}](https://doi.org/{E[x]['doi']})" if E[x].get("doi") else E[x]["short"]       # noqa: E731
named = lambda t: re.sub(r"\[?\(?\b(E\d+)\b\)?\]?", lambda m: link(m.group(1)) if m.group(1) in E else m.group(0), str(t or ""))      # noqa: E731
count = lambda rows: Counter(r["direction"] for r in rows)                                                           # noqa: E731
aims = Counter(a["aim"] for a in A.values())
L = [f"# A dream of the map by {NAME}, {date.today().day} {date.today():%B %Y}\n",
     "*The model went over the stored records; no new paper was read. This is thinking, **not evidence**: check the linked studies before using any of it.*\n",
     f"## What the treatments were meant to do\n\nOf {len(rnd)} randomized studies, {aims['lower']} tried to lower hostility, {aims['raise']} tried to provoke it, {aims['neither']} did neither"
     f"{f', {len(rnd) - len(A)} were not sorted' if len(rnd) > len(A) else ''}. The map had mixed these.\n\n| Meant to | Lowered it | Raised it | No effect | Mixed or unclear |\n|---|---|---|---|---|"]
row = lambda c: f"{c['reduces outcome']} | {c['increases outcome']} | {c['null']} | {sum(c.values()) - c['reduces outcome'] - c['increases outcome'] - c['null']}"   # noqa: E731
for a in AIMS:
    L.append(f"| {a} | {row(count([r for r in rnd if A.get(r['ref'], {}).get('aim') == a]))} |")
L.append("\n## What has been tried to lower it\n\n| Kind of treatment | Studies | Lowered it | Raised it | No effect | Mixed or unclear |\n|---|---|---|---|---|---|")
order = sorted((i for i in range(1, len(K) + 1) if by[i]), key=lambda i: -len(by[i]))
L += [f"| **{K[i - 1]['kind']}**: {K[i - 1].get('means')} | {len(by[i])} | {row(count(by[i]))} |" for i in order]
L.append(f"\n{len(by[None])} studies fit no kind.\n\n## Where the results disagree\n")
for i in order:
    if C.get(i):
        L.append(f"### {K[i - 1]['kind']}\n\n{named(C[i].get('sums_up'))}\n")
        for d in C[i].get("disagreements") or []:
            if isinstance(d, dict) and len(refs(d, E)) >= 2:
                L.append(f"- {named(d.get('what'))} *Perhaps because:* {named(d.get('maybe_because'))}")
        L.append("")
L.append("## Connections nobody in the map has made\n")
for n, o in enumerate(ideas, 1):
    L.append(f"- **I{n}. {o.get('title')}.** {named(o.get('idea'))}\n   - Why: {named(o.get('why'))}\n   - Closest already tested: {named(o.get('closest_tested'))}\n   - Could fail because: {named(o.get('could_fail'))}")
L.append(f"\n{dropped} more were dropped by the script (no such record, or only one kind of treatment).\n\n## To read next\n\n{len(unread)} candidate reviews had no text. The first 15, by closeness to the topic and citations:\n")
L += [f"- {v['title']} ({v.get('year')}), {v.get('citations') or 0} citations" + (f", https://doi.org/{v['doi']}" if v.get("doi") else "") for v in unread[:15]]
(OUT / "DREAM.md").write_text("\n".join(L) + "\n", encoding="utf-8")
(OUT / "dream.json").write_text(json.dumps({"model": LS.TEXT_MODEL, "aims": A, "kinds": K, "kind_of": where, "disagreements": C, "ideas": ideas}, ensure_ascii=False, indent=1), encoding="utf-8")
print("DREAM", len(A), "of", len(rnd), dict(aims), "| kinds", len(K), "placed", len(where), "of", len(low), "| ideas", len(ideas), "dropped", dropped, "| unread", len(unread))
