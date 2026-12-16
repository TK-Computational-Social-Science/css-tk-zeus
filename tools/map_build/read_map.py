#!/usr/bin/env python3
"""One page to read from the tables of a map (no model):  python3 read_map.py <folder with the tables> > MAP.md"""
import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

D = Path(sys.argv[1])
rows = lambda f: list(csv.DictReader(open(D / f, encoding="utf-8")))      # noqa: E731
F, R, B = rows("findings.csv"), rows("reviews.csv"), rows("benchmarks.csv")
T = [json.loads(x) for x in (D / "treatments.jsonl").read_text(encoding="utf-8").splitlines() if x]
G, S = json.loads((D / "gaps.json").read_text()), json.loads((D / "conclusions.json").read_text())
C = yaml.safe_load((D / "cards.yaml").read_text(encoding="utf-8"))["cards"]
cite = {r["key"]: r["cite"] for r in R}
good = [f for f in F if f["quote_found"] == "True" and not f["flags"]]
rnd = [f for f in good if f["causal_identification"] == "randomized" and f["outcome_match"] in ("same", "close")]
syn = [r for r in R if r["is_synthesis"] == "True"]
cell = lambda t, n=240: " ".join(str(t or "").split()).replace("|", "/")[:n]       # noqa: E731
link = lambda x: f"[{x['cite']}](https://doi.org/{x['doi']})" if x.get("doi") else x["cite"]     # noqa: E731
print(f"# The map of affective polarization\n\n{len(syn)} reviews, {len(good)} studies coded from their abstracts ({len(rnd)} randomized, on this outcome), "
      f"{len({t['work'] for t in T})} experiments read in full with {len(T)} treatments. Every item has a sentence copied from its source, checked by script; "
      "no person has checked the meaning.\n")
by = defaultdict(list)
for f in good:
    for c in f["cards"].split(";"):
        by[c].append(f)
for side, head in (("treatments", "What has been tried to change it"), ("causes", "What is used to explain it")):
    cs = [c for c in C if c["side"] == side and c["n_papers"]]
    if cs:
        print(f"## {head}\n\n| Category | Meaning | Papers | Randomized | Their direction |\n|---|---|---|---|---|")
        for c in cs:
            print(f"| **{cell(c['display_name'])}**{'' if c['named_by_reviews'] else ' (no review names it)'} | {cell(c['definition'])} | {c['n_papers']} | {c['n_randomized']} | "
                  f"{', '.join(f'{k} {v}' for k, v in c['directions_randomized'].items())} |")
        print()
    for c in cs if side == "treatments" else []:
        top = [f for f in by[c["id"]] if f in rnd][:5]
        if top:
            print(f"**{c['display_name']}**: most cited randomized studies\n")
            print("\n".join(f"- {link(f)}: {cell(f['key_finding'], 300)}" for f in top) + "\n")
if not C:
    print("## The most cited randomized studies\n\n" + "\n".join(f"- {link(f)} ({f['direction']}): {cell(f['key_finding'], 300)}" for f in rnd[:30]) + "\n")
print("## Treatments whose wording is printed\n")
w = [t for t in T if t["stimulus_text"]]
for t in w[:25]:
    print(f"- **{cell(t['name'])}**, {link(t)} ({t['direction']}{', ' + cell(t['estimate'] + ' ' + t['metric'], 60) if t['estimate'] else ''}): \"{cell(t['stimulus_text'], 350)}\"")
print(f"\nAll {len(w)} are in `treatments.jsonl`.\n\n## Pooled effects the reviews print\n\n| What on what | Estimate | Studies | Review |\n|---|---|---|---|")
for b in [b for b in B if b["level"].startswith("pooled")][:40]:
    print(f"| {cell(b['what'])} | {cell(b['estimate'], 60)} {cell(b['metric'], 30) if b['metric'] not in b['estimate'] else ''} | {b['k_or_n']} | {b['cite']} |")
if S:
    for st in ("contested", "established"):
        print(f"\n## What the reviews call {st}\n")
        for p in [p for p in S if p["status"] == st][:25]:
            print(f"- {cell(p['statement'], 300)} ({'; '.join(cite.get(k, k) for k in p['reviews'][:3])})")
if G["named_by_syntheses"]:
    print("\n## Gaps the reviews name\n")
    seen = Counter()
    for g in sorted(G["named_by_syntheses"], key=lambda g: -int(next((r["citations"] or 0 for r in R if r["key"] == g["review"]), 0))):
        seen[g["review"]] += 1
        if seen[g["review"]] <= 2 and sum(min(v, 2) for v in seen.values()) <= 50:
            print(f"- {cell(g['gap'], 300)} ({cite.get(g['review'], g['review'])})")
if G["counted"]:
    print("\n## Gaps counted from the records\n\n" + "\n".join(f"- {g['label']}: {g['kind']} ({g['papers']} papers{', ' + g['country'] if g.get('country') else ''})" for g in G["counted"]))
