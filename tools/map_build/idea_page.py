#!/usr/bin/env python3
"""A one-page literature note for one idea, written from the map (not from a new search).

The map is the standing record of a literature (map_records.py --stage tables: cards, syntheses' conclusions and gaps,
coded findings, treatments with their wording and effects). This script relates ONE idea to it, between idea
generation and idea review:

    python3 idea_page.py --ideas ideas.csv [--only I07] [--out pages]     # one page per idea of a Zeus ideas.csv

A page has the parts the team drew on the board: the predictor (concept and definitions), from the predictor to the
outcome (mechanism and evidence), whether there are experiments, and what is open. The records are picked by
similarity of meaning (embeddings, no model); the text is then written by the text model from those records ONLY,
citing them by key. A script checks every key the text cites against the records it was given, and prints the
records under the text, so each sentence can be traced. Where the map holds little that is close to the idea the
page says so: that idea needs a search of its own.
"""
import argparse, csv, json, re
from collections import Counter

import derive_structure as DS
import lit_search as LS
import map_records as MR

MAP = MR.REC / "map"
PAGES = MR.REC / "pages"
log = LS.log
DV, DEFINITION = DS.DV, DS.DEFINITION
CLOSE, SOME = 2.5, 1.5            # how far the best records stand out from the rest of the map (standard deviations)


def jl(name):
    p = MAP / name
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def table(name):
    p = MAP / name
    return list(csv.DictReader(open(p, encoding="utf-8"))) if p.exists() else []


class Map:
    """The records of the map, each kind with a key letter and the text it is matched on."""

    def __init__(self):
        import yaml
        grid = MR.rload("grid.json", {})
        self.cards = [c for c in grid.get("cards") or []]
        self.card = {c["id"]: c for c in self.cards}
        self.findings = [f for f in table("findings.csv") if f["quote_found"] == "True" and not f["flags"]]
        self.treatments = jl("treatments.jsonl")
        self.conclusions = grid.get("conclusions") or []
        self.gaps = grid.get("gaps_named_by_reviews") or []
        self.reviews = {r["key"]: r for r in table("reviews.csv")}
        self.bench = table("benchmarks.csv")
        self.kinds = {
            "C": (self.cards, lambda c: f"{c['display_name']}: {c['definition']} {c['include'][:300]}"),
            "F": (self.findings, lambda f: f"{f['predictor_as_studied']}. {f['key_finding']}"),
            "T": (self.treatments, lambda t: f"{t['name']}: {t['what_participants_did']} {t['stimulus_text'][:300]}"),
            "S": (self.conclusions, lambda p: p["statement"]),
            "G": (self.gaps, lambda g: g["gap"]),
        }
        self.X = {k: LS.embed([fn(r)[:1000] for r in rows]) if rows else None for k, (rows, fn) in self.kinds.items()}

    def nearest(self, kind, q, n):
        """The n records of one kind closest to the query vector: (record, cosine, how many SDs above the kind's mean)."""
        import numpy as np
        rows, X = self.kinds[kind][0], self.X[kind]
        if X is None or not len(rows):
            return []
        s = X @ q
        mu, sd = float(s.mean()), float(s.std()) or 1.0
        return [(rows[int(i)], round(float(s[int(i)]), 3), round((float(s[int(i)]) - mu) / sd, 2)) for i in np.argsort(-s)[:n]]


def idea_text(idea):
    return " ".join(str(idea.get(k) or "") for k in ("title", "mechanism", "intuition", "description")).strip()


def pick(M, idea):
    q = LS.embed([idea_text(idea)[:1200]])[0]
    got = {"C": M.nearest("C", q, 2), "F": M.nearest("F", q, 14), "T": M.nearest("T", q, 6), "S": M.nearest("S", q, 6), "G": M.nearest("G", q, 4)}
    recs = {}
    for kind, rows in got.items():
        for i, (r, cos, z) in enumerate(rows, 1):
            recs[f"{kind}{i}"] = (r, cos, z)
    return recs


def line(key, r):
    k = key[0]
    if k == "C":
        return (f"[{key}] CARD {r['display_name']} ({'named by ' + str(len(r['reviews'])) + ' syntheses' if r['named_by_reviews'] else 'named by no synthesis'}; "
                f"{r['n_papers']} papers, {r['n_randomized']} randomized studies of the outcome, directions {json.dumps(r['directions_randomized'])}). "
                f"Definition: {r['definition']} Includes: {r['include'][:300]}")
    if k == "F":
        return (f"[{key}] STUDY {r['cite']}, \"{r['title']}\". Predictor as studied: {r['predictor_as_studied']}. Outcome as studied: {r['outcome_as_studied']} "
                f"(match with our outcome: {r['outcome_match']}). Design: {r['design']}; identification: {r['causal_identification']}. Direction: {r['direction']}. "
                f"Finding: {r['key_finding']} Context: {r['context']}." + (f" Effect size: {r['effect_size']}." if r["effect_size"] else ""))
    if k == "T":
        return (f"[{key}] TREATMENT {r['cite']}, \"{r['title']}\": {r['name']}. Participants: {r['what_participants_did']} Control: {r['control']}. "
                f"Outcome: {r['outcome']}. Direction: {r['direction']}." + (f" Effect: {r['estimate']} {r['metric']}." if r["estimate"] else "") +
                (f" Sample: {r['sample']}." if r.get("sample") else "") + (f" Wording: \"{r['stimulus_text'][:500]}\"" if r["stimulus_text"] else ""))
    if k == "S":
        return (f"[{key}] WHAT SYNTHESES CONCLUDE ({r['status']}; {len(r['reviews'])} synthesis/es): {r['statement']} "
                f"In their words: \"{r['said'][0].get('quote')}\"")
    return f"[{key}] GAP NAMED BY A SYNTHESIS: {r['gap']} In its words: \"{r.get('quote')}\""


PAGE_SYS = ("You write a short literature note that relates one research idea to an existing map of a literature. "
            "Use ONLY the records given. Cite every statement by the keys of its records, like [F3] or [T1][S2]. "
            "Never add a study, a number or a claim from memory. Plain, precise prose; no praise of the idea.")


def write_page(M, idea, recs):
    listing = "\n".join(line(k, r) for k, (r, _c, _z) in recs.items())
    ans, model, _cut = LS.ask(PAGE_SYS, f"""The outcome the study wants to change: {DV}.
Definition: {DEFINITION}

THE IDEA
Title: {idea.get('title')}
Mechanism: {idea.get('mechanism')}
Description: {idea.get('description')}

RECORDS OF THE MAP closest to the idea (the only material you may use):
{listing}

Write the note in Markdown with exactly these four headings:
### The predictor: concept and definitions
One or two paragraphs: what the idea manipulates, which card of the map it falls under (or that none fits), how the literature defines and operationalizes it, and how that differs from the idea.
### From the predictor to the outcome
One or two paragraphs: the mechanism by which it should change the outcome, what the syntheses conclude about it, and what the studies found (direction, consistency, size where a record gives one).
### Is there an experiment?
Say plainly whether any record tests this predictor on this outcome with random assignment, which records come closest and how they differ from the idea. If a treatment record is the same treatment in other words, say that the idea has been tested.
### What is open
Two to four sentences: what the records leave untested, including gaps the syntheses name, as far as they bear on this idea.
If the records are far from the idea, say so in the first sentence and keep the note short. At most 420 words in all.""", "ideapage", 12000)
    cited = sorted(set(re.findall(r"\[([CFTSG]\d+)\]", ans or "")), key=lambda k: (k[0], int(k[1:])))
    unknown = [k for k in cited if k not in recs]
    return ans, model, cited, unknown


def cite_line(key, r):
    k = key[0]
    if k in "FT":
        doi = r.get("doi") or ""
        return f"| {key} | {r['cite']}. {r['title']}" + (f" https://doi.org/{doi}" if doi else "") + \
               f" | {r['design'] if k == 'F' else 'treatment read in the full text'} | {r['direction']} | {(r['key_finding'] if k == 'F' else r['name'] + ': ' + (r['estimate'] + ' ' + r['metric'] if r['estimate'] else 'no estimate read'))[:220]} |"
    if k == "C":
        return f"| {key} | card: {r['display_name']} | {r['n_papers']} papers | {r['n_randomized']} randomized | {r['definition'][:220]} |"
    if k == "S":
        return f"| {key} | syntheses: {'; '.join(r['reviews'][:3])} | conclusion | {r['status']} | {r['statement'][:220]} |"
    return f"| {key} | synthesis: {r.get('review')} | gap named | | {r['gap'][:220]} |"


def page(M, idea):
    recs = pick(M, idea)
    zt = max((z for k, (_r, _c, z) in recs.items() if k[0] == "T"), default=0.0)
    zf = max((z for k, (_r, _c, z) in recs.items() if k[0] == "F"), default=0.0)
    cover = "close records" if max(zt, zf) >= CLOSE else "some related records" if max(zt, zf) >= SOME else "little that is close"
    ans, model, cited, unknown = write_page(M, idea, recs)
    rnd = [r for k, (r, _c, _z) in recs.items() if k[0] == "F" and r["causal_identification"] == "randomized" and r["outcome_match"] in ("same", "close")]
    head = (f"# {idea.get('idea_id') or ''} {idea.get('title')}\n\n"
            f"*Literature note written from the map of {DS.CONCEPT}, not from a new search. The map holds {cover} to this idea "
            f"(nearest treatment {zt} and nearest finding {zf} standard deviations above the map's average closeness). "
            f"Among the 14 nearest findings, {len(rnd)} are randomized studies of the outcome: "
            f"{dict(Counter(r['direction'] for r in rnd))}. Text by {model}; records picked by embeddings.*\n")
    if unknown:
        head += f"\n**Check failed: the text cites keys that are not among its records: {', '.join(unknown)}.**\n"
    rows = "\n".join(cite_line(k, recs[k][0]) for k in cited if k in recs)
    body = f"{head}\n{ans or '(the text model gave no answer)'}\n\n### Records cited\n\n| Key | Record | Design | Direction | Finding or effect |\n|---|---|---|---|---|\n{rows}\n"
    words = [t for k, (t, _c, _z) in recs.items() if k[0] == "T" and t["stimulus_text"]]
    if words:
        body += "\n### Wording of the nearest treatments (as printed in the papers)\n\n" + "\n".join(
            f"- **{t['cite']}, {t['name']}**" + (f" ({t['estimate']} {t['metric']}, {t['direction']})" if t["estimate"] else f" ({t['direction']})") + f": \"{t['stimulus_text'][:700]}\"" for t in words[:3]) + "\n"
    return body, {"idea_id": idea.get("idea_id"), "title": idea.get("title"), "coverage": cover, "z_treatment": zt, "z_finding": zf,
                  "nearest_treatment": next((f"{r['cite']}: {r['name']}" for k, (r, _c, _z) in recs.items() if k == "T1"), ""),
                  "nearest_finding": next((f"{r['cite']}: {r['predictor_as_studied'][:90]}" for k, (r, _c, _z) in recs.items() if k == "F1"), ""),
                  "card": next((r["display_name"] for k, (r, _c, _z) in recs.items() if k == "C1"), ""),
                  "randomized_among_nearest": len(rnd), "directions": dict(Counter(r["direction"] for r in rnd)),
                  "cited": len(cited), "unknown_keys": unknown, "model": model}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ideas", help="a Zeus ideas.csv (idea_id, title, mechanism, description)")
    ap.add_argument("--only", help="one idea_id")
    ap.add_argument("--out", default=str(PAGES))
    a = ap.parse_args()
    from pathlib import Path
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    M = Map()
    ideas = [r for r in csv.DictReader(open(a.ideas, encoding="utf-8")) if not a.only or r.get("idea_id") == a.only]
    for r in ideas:                                   # ideas are I01, I02, ...: T is a treatment of the map
        r["idea_id"] = re.sub(r"^T(?=\d)", "I", r.get("idea_id") or "")
    summary = []
    for idea in ideas:
        body, info = page(M, idea)
        (out / f"{idea.get('idea_id') or MR.slug(idea.get('title') or 'idea')}.md").write_text(body, encoding="utf-8")
        summary.append({**info, **{k: idea.get(k) for k in ("intended_quality",) if k in idea}})
        log(f"idea page {info['idea_id']}: {info['coverage']}; nearest treatment z {info['z_treatment']}, finding z {info['z_finding']}; cited {info['cited']}, unknown keys {info['unknown_keys']}")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print("IDEA_PAGES", len(summary), str(out))


if __name__ == "__main__":
    main()
