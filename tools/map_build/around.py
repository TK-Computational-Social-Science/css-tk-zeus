#!/usr/bin/env python3
"""The map beyond its concept: a neighbouring topic (negative campaigning, intergroup contact, ...) and what it does to ANY outcome. This is the question of step 2 of the
literature-review workflow, with the coding of its step 1: every effect a study tests, causal or correlational, and the result. Each effect keeps the outcome that was measured,
so that a fall in turnout is never counted as a fall in hostility.

    python3 around.py <map> "negative campaigning"        # search, code, sort the outcomes, write; can be stopped and started again
    python3 around.py <map> "perspective taking" --within "outgroup*,intergroup,partisan*" --design "experiment*,randomized"
                          # for a name that other fields use too: a paper has to have one of the words of each list

writes <map>/around/<topic>/: topic.json (definition and search terms, by the model; edit them), coded.json, effects.csv (one row per study and effect), outcomes.csv (counts and
verdicts per outcome), report.md. Abstracts stay in <map>/private/.
"""
import argparse, csv, json, os, re, time
from collections import Counter, defaultdict
from pathlib import Path

import derive_structure as DS
import explain as X
import lit_search as LS
import wiki as W

ROLES = ("tests effects", "explains the topic", "describes or measures", "not empirical", "not about the topic")
CODING = 3             # raise it when the question of coding() changes: the studies are then coded again
CAUSE = ("the topic", "its absence or opposite", "one kind of it against another", "something else")
NEAR = ("the concept itself", "close to it", "another outcome")
one, batches = X.one, X.batches
flat = lambda t: re.sub(r"\W", "", str(t or "").lower())                                        # noqa: E731


def topic(where, name, within=(), design=()):
    """Definition and search terms, taken from what the literature itself writes: the papers that use the topic's name are looked up first, and a term stays only when one of them uses it."""
    f = where / "topic.json"
    if not f.exists():
        first = search({"terms": [name.lower()], "domain_words": list(within), "design_words": list(design)}, 200); first.sort(key=lambda r: -r["citations"]); told = [r for r in first if len(r["abstract"]) > 200][:45]
        if len(told) < 5:
            raise SystemExit(f"only {len(told)} papers with an abstract use the name '{name}': try the name that the literature uses")
        o, model = DS.ask_obj("You are an expert research librarian and methodologist in the social and behavioral sciences. Use ONLY the papers given. Output only valid JSON." + LS.THINK_ONE, f"""A literature review asks what the following does to ANY outcome: {name}.
Below are the most cited papers that use this name. Return one object:
{{"definition": "<one or two sentences: what it is in this literature, as broadly as these papers use it, with what counts>",
 "terms": ["<8 to 14 phrases of 2 to 4 words that these papers use for it or for close variants of it, copied as they stand, to be searched as exact phrases>"],
 "domain_words": ["<8 to 12 single words, word* for all its forms, at least one of which must appear in such papers, to exclude other fields that use the same phrases>"]}}
All terms lowercase. No phrase so generic that it matches unrelated research, and none that names only an outcome or a method.

""" + "\n\n".join(f"{r['title']} ({r['year']}). {r['abstract'][:700]}" for r in told), "around_topic", 9000)
        seen = " ".join(f"{r['title']} {r['abstract']}" for r in first).lower(); plain = lambda x: re.sub(r"[^a-z0-9 ]+", " ", x.lower())      # noqa: E731
        terms = [x for x in dict.fromkeys(one(x).lower() for x in (o or {}).get("terms") or []) if plain(x) in plain(seen)]
        if not terms:
            raise SystemExit("no search terms: the model gave no usable answer")
        X.write_json(f, {"topic": name, "model": model, "read_first": len(told), "definition": one(o["definition"]), "terms": list(dict.fromkeys([name.lower(), *terms])), "domain_words": list(within) or [w for w in o.get("domain_words") or [] if not any(one(w).lower().rstrip("*")[:6] in x for x in terms)], "design_words": list(design),
                         "terms_no_paper_uses": [x for x in o["terms"] if one(x).lower() not in terms]})
    return X.read_json(f)


def words(index):
    """An abstract as OpenAlex keeps it: each word with its places."""
    return " ".join(w for _, w in sorted((n, w) for w, ns in (index or {}).items() for n in ns))


def search(t, most, also=()):
    """Semantic Scholar by exact phrase, most cited first, and OpenAlex by title and abstract. One record per work; an abstract from whichever has it. also = DOIs of papers that a
    look through full texts found: they name the topic, but perhaps not in the abstract."""
    q = "(" + " | ".join(f'"{x}"' for x in t["terms"]) + ")" + "".join(" + (" + " | ".join(g) + ")" for g in (t["domain_words"], t.get("design_words")) if g); head = {"X-API-KEY": os.environ["S2_API_KEY"]} if os.environ.get("S2_API_KEY") else {}
    d = LS.cget("https://api.semanticscholar.org/graph/v1/paper/search/bulk", {"query": q, "fields": "paperId,title,abstract,year,venue,authors,citationCount,externalIds", "sort": "citationCount:desc"}, head, "s2") or {}
    rows, at = [], {}

    def add(r, source):
        r = {**r, "doi": (r["doi"] or "").lower().replace("https://doi.org/", "")}; old = at.get(r["doi"]) if r["doi"] else None; old = old or at.get(flat(r["title"]))
        if old:
            old["abstract"] = old["abstract"] if len(old["abstract"]) > 200 else r["abstract"]; old["doi"] = old["doi"] or r["doi"]
        elif r["title"]:
            r["found_by"] = source; rows.append(r); old = r
        for k in filter(None, (r["doi"], flat(r["title"]))):
            at.setdefault(k, old)
    for p in (d.get("data") or [])[:most]:
        add({"paperId": p["paperId"], "doi": (p.get("externalIds") or {}).get("DOI"), "title": one(p.get("title")), "year": p.get("year"), "venue": p.get("venue") or "", "citations": p.get("citationCount") or 0,
             "authors": "; ".join(a.get("name", "") for a in p.get("authors") or []), "abstract": one(p.get("abstract"))}, "Semantic Scholar")
    fields = "id,doi,title,publication_year,cited_by_count,authorships,primary_location,abstract_inverted_index"

    def take(got, source):
        for p in got:
            add({"paperId": "OpenAlex:" + p["id"].split("/")[-1], "doi": p.get("doi"), "title": one(p.get("title")), "year": p.get("publication_year"), "venue": ((p.get("primary_location") or {}).get("source") or {}).get("display_name") or "",
                 "citations": p.get("cited_by_count") or 0, "authors": "; ".join(a["author"]["display_name"] or "" for a in (p.get("authorships") or [])[:12]), "abstract": one(words(p.get("abstract_inverted_index")))}, source)
    for b in batches([d for d in also if "," not in d and "|" not in d], 50):
        take((LS.cget(LS.OAW, {"filter": "doi:" + "|".join(b), "select": fields, "per-page": 50}, None, "openalex") or {}).get("results") or [], "full texts")
    cursor, n = "*", 0
    while cursor and n < most:
        o = LS.cget(LS.OAW, {"filter": "title_and_abstract.search:" + "|".join(f'"{x}"' for x in t["terms"]), "select": fields, "per-page": 200, "cursor": cursor, "sort": "cited_by_count:desc"}, None, "openalex") or {}
        take(o.get("results") or [], "OpenAlex"); n += len(o.get("results") or [])
        cursor = (o.get("meta") or {}).get("next_cursor") if o.get("results") else None
    need = [r for r in rows if len(r["abstract"]) <= 200 and r["doi"] and "," not in r["doi"] and "|" not in r["doi"]]
    for b in batches(need, 50):
        o = LS.cget(LS.OAW, {"filter": "doi:" + "|".join(r["doi"] for r in b), "select": "doi,abstract_inverted_index", "per-page": 50}, None, "openalex") or {}
        for p in o.get("results") or []:
            r = at.get((p.get("doi") or "").lower().replace("https://doi.org/", "")); text = one(words(p.get("abstract_inverted_index")))
            if r and len(text) > len(r["abstract"]):
                r["abstract"] = text
    rx = [re.compile(r"\b(?:" + "|".join(re.escape(w.lower()).replace(r"\*", r"\w*") for w in g) + r")\b") for g in (t["domain_words"], t.get("design_words")) if g]      # OpenAlex was asked for the phrases only
    return [r for r in rows if r["found_by"] != "OpenAlex" or len(r["abstract"]) <= 200 or all(x.search(f"{r['title']} {r['abstract']}".lower()) for x in rx)]


def coding(t, part, extra=""):
    items = "\n\n---\n\n".join(f"paperId: {r['key']}\nTitle: {r['title']} ({r['year']}). {r['venue']}\nAbstract: {r['abstract'][:3000]}" for r in part)
    got = W.ask_list(X.CODER, f"""The topic: {t['topic']}.
What counts: {t['definition']}

For each study set role: "tests effects" if it reports the effect or association of the topic, its amount, kind or opposite, on anything; "explains the topic" if the topic is only the outcome; "describes or measures" if it only describes or measures it; "not empirical"; "not about the topic".
For "tests effects" list in effects EVERY outcome whose relation to the topic the study reports, one entry each. For other roles, effects is empty.
Write outcome_as_measured and finding first, then choose the labels so that they agree with what you wrote. Be brief.
evidence is 'causal' only when the design identifies a causal effect (random assignment, or a natural or quasi-experiment); panel or other observational data are 'correlational'; 'review of other studies' when the finding summarizes earlier research.
result is what MORE of the topic does to the OUTCOME as you named it: 'increases', 'decreases', 'null' only if the text reports no effect or association; 'not reported' when a test is mentioned without its result. Only outcomes of the topic, never its causes: what makes the topic more frequent or stronger is not an effect.
cause_is says what was compared: "the topic" = it is there or more of it, against none or less; "its absence or opposite"; "one kind of it against another" = both groups got it, in two forms, or with another sponsor, source or answer; also a contrary form of it that works the other way, such as hostile contact when the topic is contact; "something else" = the cause is not the topic.
near says how the outcome relates to {DS.DV}. Definition: {DS.DEFINITION} "the concept itself" = the outcome is this concept or a measure of it; "close to it" = another feeling, belief or conduct towards political opponents or another social group, or another form of polarization; else "another outcome".

Return a JSON list, one object per study, with its paperId exactly as given:
{{"paperId": "...", "role": "...", "effects": [{{"cause_as_studied": "<what was varied or measured, at most 15 words>", "outcome_as_measured": "<at most 15 words>", "cause_is": "<{' | '.join(CAUSE)}>", "finding": "<at most 25 words; only what the text supports>", "outcome": "<a short general label, 1 to 5 words, lowercase>", "evidence": "<{' | '.join(X.EVIDENCE)}>", "result": "<{' | '.join(X.RESULTS)}>", "near": "<{' | '.join(NEAR)}>"}}], "design": "<{' | '.join(X.DESIGNS)}>", "context": "<only country, population, sample size and period; empty if not stated>", "future_directions": ["<what the abstract itself asks of future research; usually none>"]}}

{items}{extra}""", "around_code", X.ROOM * 1500 * len(part) + 3000)
    keys, out = {r["key"] for r in part}, {}
    for o in got:
        if isinstance(o, dict) and o.get("paperId") in keys and o.get("role") in ROLES:
            fx = [{k: one(e.get(k)) for k in ("cause_as_studied", "cause_is", "outcome_as_measured", "finding", "outcome", "evidence", "result", "near")} for e in o.get("effects") or [] if isinstance(e, dict)]
            good = [e for e in fx if len(e["outcome"]) > 2 and e["evidence"] in X.EVIDENCE and e["result"] in X.RESULTS and e["near"] in NEAR and e["cause_is"] in CAUSE[:3] and not (e["evidence"].startswith("causal") and o.get("design") in ("cross-sectional observational", "qualitative", "text/content analysis"))]
            out[o["paperId"]] = {"role": o["role"], "design": o["design"] if o.get("design") in X.DESIGNS else "unclear", "context": one(o.get("context")), "effects": good if o["role"] == "tests effects" else [], "left_out": len(fx) - len(good),
                                 "future_directions": [one(x) for x in o.get("future_directions") or [] if one(x)], "model": LS.TEXT_MODEL}
    return out


TWO_WAYS = re.compile(r"\b(attitudes?|evaluations?|perceptions?|opinions?|views?|responses?|reactions?|outcomes?|conduct|relations|judge?ments?|beliefs?|preferences?|behaviou?rs?)$", re.I)      # "more attitudes" has no meaning


def one_way(K):
    """Every outcome gets a name that can go up or down in one sense only: "prejudice", not "intergroup attitudes", under which warmth and dislike were counted together."""
    for _ in range(2):
        bad = [k for k in K if TWO_WAYS.search(one(k["name"])) and not re.search(r"\b(positive|negative|favou?rable|hostile|prosocial|antisocial|undemocratic|helping|violent|aggressive|risky|healthy)\b", k["name"], re.I)]
        if not bad:
            break
        new = W.ask_list(X.BOOKER, "More of each outcome below can mean two opposite things. Rename it after ONE side of it, so that 'more of it' has one meaning: 'intergroup attitudes' becomes 'prejudice'; 'candidate evaluation' becomes 'favorable view of the candidate'; "
                         "'policy preferences' becomes 'support for the policy'. The other side of it then counts as less. Keep what belongs to it.\nReturn a JSON list, one object per outcome: "
                         '{"old": "<as given>", "name": "<plain lowercase words, at most 6>", "definition": "<one sentence: what belongs here and what does not>", "more_means": "<what is the case when there is more of it>"}\n\n'
                         + "\n".join(f"- {k['name']}: {k.get('definition')}" for k in bad), "around_one_way", 6000)
        by = {one(o.get("old")).lower(): o for o in new if isinstance(o, dict) and one(o.get("name"))}
        K = [{**k, **{x: one(by[one(k["name"]).lower()].get(x)) for x in ("name", "definition", "more_means")}} if k in bad and one(k["name"]).lower() in by else k for k in K]
    return list({one(k["name"]).lower(): k for k in K}.values())


def outcomes(t, where, labels):
    """The outcomes, as the studies name them, sorted under kinds that the model derives from these labels; what fits none stays apart."""
    f = where / "outcomes.json"; old = X.read_json(f, {})
    if old.get("based_on") == sorted(labels) and old.get("version") == 2:
        return old["place"], old["kinds"]
    seen = "\n".join(f"- {x} ({n})" for x, n in labels.most_common(260))
    K = [k for k in W.ask_list(X.BOOKER, f"""Studies have tested what {t['topic']} does to many outcomes. Below are the outcomes as the studies name them, with the number of effects.
Write the list of outcomes for sorting them: 10 to 25, each ONE thing that can be higher or lower, so that 'increases' has one meaning: name the side of it that can grow, such as 'prejudice' or 'trust in government', never only 'attitudes', 'evaluation', 'behavior' or 'response'. Keep opposites under one name. Keep apart what differs in kind: votes for the side that does it, votes for its target, turnout, trust, feelings. No catch-alls. If labels name {t['topic']} itself or how much of it there is, put them under one entry named exactly "the topic itself".
Return a JSON list: {{"name": "<plain lowercase words, at most 6>", "definition": "<one sentence: what belongs here and what does not>", "more_means": "<what is the case when there is more of it>"}}

{seen}""", "around_outcomes", 12000) if isinstance(k, dict) and one(k.get("name")) and not X.CATCH_ALL.search(one(k["name"])) and not re.match(r"(other|various|miscellaneous|general)\b", one(k["name"]), re.I)]
    K = one_way(K); book, place = {f"C{n}": k for n, k in enumerate(K, 1)}, {}

    def put(part):
        return part, W.ask_list(X.SORTER, "Outcomes (code = name: definition):\n" + "\n".join(f"{c} = {k['name']}: {k.get('definition')}" for c, k in book.items()) + '\n\nSort each label below into the one outcome whose DEFINITION it meets, or "none". A wrong fit is worse than none. Opposites belong together. Answer for every number.\n'
                                'Return a JSON list: {"no": 1, "code": "<code or none>"}\n\n' + "\n".join(f"{n}. {x}" for n, x in enumerate(part, 1)), "around_sort", 6000)
    for size in (40, 12):
        for part, got in W.each(put, batches([x for x in labels if x not in place], size)):
            for o in got:
                if isinstance(o, dict) and type(o.get("no")) is int and 0 < o["no"] <= len(part) and (o.get("code") in book or str(o.get("code")).lower() == "none"):
                    place[part[o["no"] - 1]] = [book[o["code"]]["name"] if o["code"] in book else ""]
    X.write_json(f, {"version": 2, "based_on": sorted(labels), "kinds": K, "place": place})
    return place, K


def directions(F, kinds):
    """For each effect: what happened to the outcome it is sorted under. Asked of the finding itself, twice, because "attitudes improved" under "prejudice" means less of it; two
    answers that differ leave the effect out of the counts."""
    of, todo = {k["name"]: k for k in kinds}, [e for e in F if e["kind"] in {k["name"] for k in kinds} and e["result"] in ("increases", "decreases")]

    def ask(part, order):
        rows = [part[i] for i in order]
        got = W.ask_list(X.SORTER, """For each finding: what happened to the OUTCOME named in capitals, as it is defined? "more", "less", or "unclear" when the finding does not say or the outcome does not fit.
Mind the wording: warmer attitudes towards a group are LESS prejudice; fewer voters are LESS turnout; a worse image is a LOWER evaluation. Judge only what the finding says happened when the cause was there. Answer for every number.
Return a JSON list: {"no": 1, "outcome": "more" | "less" | "unclear"}

""" + "\n".join(f"{n}. {e['kind'].upper()} ({of[e['kind']].get('definition')} More of it means: {of[e['kind']].get('more_means') or 'more of what the name says'}) Cause: {e['cause_as_studied']}. Measured: {e['outcome_as_measured']}. Finding: {e['finding']}" for n, e in enumerate(rows, 1)), "around_direction", 6000)
        return {order[o["no"] - 1]: o.get("outcome") for o in got if isinstance(o, dict) and type(o.get("no")) is int and 0 < o["no"] <= len(rows)}

    def both(part):
        n = list(range(len(part))); a, b = ask(part, n), ask(part, n[::-1])
        return [(part[i], a.get(i), b.get(i)) for i in n]
    for got in W.each(both, batches(todo, 25)):
        for e, a, b in got:
            e["kind_result"] = {"more": "increases", "less": "decreases"}[a] if a == b and a in ("more", "less") else "not reported"
            if e["cause_is"] == CAUSE[1] and e["kind_result"] != "not reported":                       # its absence: turned round
                e["kind_result"] = {"increases": "decreases", "decreases": "increases"}[e["kind_result"]]
    print("DIRECTIONS", len(todo), "asked twice,", sum(e["kind_result"] == "not reported" for e in todo), "without one clear answer", flush=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("map"); ap.add_argument("topic"); ap.add_argument("--most", type=int, default=1000); ap.add_argument("--within", default=""); ap.add_argument("--design", default=""); a = ap.parse_args()
    where = Path(a.map) / "around" / re.sub(r"[^a-z0-9]+", "-", a.topic.lower()).strip("-"); where.mkdir(parents=True, exist_ok=True); private = Path(a.map) / "private"; private.mkdir(exist_ok=True)
    t = topic(where, a.topic, *([w.strip() for w in x.split(",") if w.strip()] for x in (a.within, a.design))); print(t, flush=True)
    known = {(e.get("doi") or "").lower(): e["ref"] for e in X.read_json(Path(a.map) / "evidence.json")["evidence"] if e.get("doi")}
    seen = X.read_json(private / "found_in_texts.json", []); rows = search(t, a.most, [p["doi"] for p in seen if a.topic in p["topics"]]); rows.sort(key=lambda r: -r["citations"])
    f = where / "coded.json"; old = X.read_json(f, {}); basis = {**t, "concept": DS.DV, "coding": CODING}; same = old.get("based_on") == basis; coded = old.get("coded", {}) if same else {}
    for r in rows:
        r["key"] = r["paperId"]; r["in_map"] = known.get(r["doi"], "") if r["doi"] else ""
    readable = [r for r in rows if len(r["abstract"]) > 200]
    X.write_json(private / f"around_{where.name}.json", {r["key"]: r["abstract"] for r in readable})
    print("SEARCH", len(rows), "papers |", Counter(r["found_by"] for r in rows), "|", len(readable), "with an abstract |", sum(bool(r["in_map"]) for r in rows), "already studies of the map", flush=True)
    for size in (5, 2):
        for part in batches(batches([r for r in readable if r["key"] not in coded], size), 24):
            for got in W.each(lambda b: coding(t, b), part):
                coded.update(got)
            X.write_json(f, {"based_on": basis, "coded": coded}); print(len(coded), "of", len(readable), "coded", flush=True)
    F = [{"key": r["key"], "ref_in_map": r["in_map"], **e, "causal": e["evidence"].startswith("causal"), "design": coded[r["key"]]["design"], "context": coded[r["key"]]["context"], **{k: r[k] for k in ("title", "year", "authors", "venue", "citations", "doi")}}
         for r in readable if r["key"] in coded for e in coded[r["key"]]["effects"]]
    place, kinds = outcomes(t, where, Counter(e["outcome"].lower() for e in F))
    for e in F:
        e["kind"] = place.get(e["outcome"].lower(), [""])[0] or X.NO_FIT; e["kind_result"] = e["result"]; e["counted"] = e["cause_is"] in CAUSE[:2]
    F = [e for e in F if e["kind"] != "the topic itself"]                                            # a cause of the topic that was taken for an effect
    directions(F, kinds)
    X.write_csv(where / "effects.csv", F); rowsum = []
    for k in dict.fromkeys(e["kind"] for e in F if e["counted"]):
        row = {"outcome": k}
        for pre, keep in (("", lambda e: True), ("c_", lambda e: e["causal"])):
            per = defaultdict(set)
            for e in F:
                if e["kind"] == k and e["counted"] and e["kind_result"] != "not reported" and e["evidence"] != "review of other studies" and keep(e):
                    per[e["key"]].add(e["kind_result"])
            n = Counter(next(iter(v)) if len(v) == 1 else "mixed/conditional" for v in per.values())
            row.update({pre + "studies": len(per), pre + "inc": n["increases"], pre + "dec": n["decreases"], pre + "nul": n["null"], pre + "mix": n["mixed/conditional"]})
            row[pre + "verdict"] = "no verdict" if k == X.NO_FIT else X.verdict(*(row[pre + x] for x in ("inc", "dec", "nul", "mix")))
        row["near"] = Counter(e["near"] for e in F if e["kind"] == k).most_common(1)[0][0]; rowsum.append(row)
    rowsum.sort(key=lambda r: (r["outcome"] == X.NO_FIT, -r["studies"])); X.write_csv(where / "outcomes.csv", rowsum)
    cite = lambda e: f"{(e['authors'].split('; ')[0] or 'Unknown').split()[-1] if e['authors'] else 'Unknown'}{' et al.' if e['authors'].count(';') > 1 else ''} ({e['year']})"      # noqa: E731
    cell = lambda x: one(x).replace("|", "/")                                                     # noqa: E731
    L = [f"# {t['topic'].capitalize()}: what it does, to any outcome\n", f"_Made {time.strftime('%Y-%m-%d')}. {len(rows)} papers found in Semantic Scholar and OpenAlex, {len(readable)} with an abstract; {len({e['key'] for e in F})} test effects. Coded from abstracts by a language model ({LS.TEXT_MODEL.split('/')[-1]}); verdicts by fixed rules._\n",
         f"**What counts:** {t['definition']}\n", f"**Searched:** {'; '.join(t['terms'])}\n", "## Outcomes\n", "_↑ = more of it goes with more of the outcome. Confident = at least 70% of the studies agree and at most 10% find the opposite. Studies that only compare one kind of it with another are in effects.csv but not counted here._\n", "| Outcome | Studies | All evidence | Verdict | Causal evidence | Verdict (causal) | Relation to the concept |", "|---|---|---|---|---|---|---|"]
    L += [f"| {r['outcome']} | {r['studies']} | {X.arrows(r)} | {r['verdict']} | {X.arrows(r, 'c_')} | {r['c_verdict']} | {r['near']} |" for r in rowsum]
    for head, keep in ((f"Effects on {DS.CONCEPT} itself", NEAR[0]), ("Effects on outcomes close to it", NEAR[1])):
        part = sorted((e for e in F if e["near"] == keep), key=lambda e: (not e["causal"], -e["citations"]))
        L += [f"\n## {head} ({len({e['key'] for e in part})} studies)\n", "| Study | In the map | Cause as studied | Outcome | Evidence | Result | Finding |", "|---|---|---|---|---|---|---|"] + [f"| {cite(e)} | {e['ref_in_map'] or 'no'} | {cell(e['cause_as_studied'])} | {cell(e['outcome_as_measured'])} | {e['evidence']} | {e['result']} | {cell(e['finding'])} |" for e in part[:80]]
    miss = [r for r in rows if len(r["abstract"]) <= 200][:25]
    L += [f"\n## Not read: no abstract to be had ({len(rows) - len(readable)} papers; the most cited)\n"] + [f"- {cite(r)}. {r['title']}. Cited {r['citations']} times." for r in miss]
    (where / "report.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print("ROLES", Counter(p["role"] for p in coded.values()), "| effects", len(F), "| near", Counter(e["near"] for e in F), "| left out by the checks", sum(p["left_out"] for p in coded.values())); print("AROUND_END", where)


if __name__ == "__main__":
    main()
