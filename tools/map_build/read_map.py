#!/usr/bin/env python3
"""One page to read from the tables of a map (no model):  python3 read_map.py <folder with the tables> > MAP.md"""
import csv, json, sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

import around_index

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
E = json.loads((D / "evidence.json").read_text(encoding="utf-8"))["evidence"]
SAYS = {"less": "less in", "more": "more in", "none": "no change in", "mixed": "depends in", "unsure": "unclear in", "other": "another question in"}
names = {"glm-5.3": "GLM 5.3", "codex": "Codex"}


def ways():
    """The other ways into the map: its wiki, its dreams (newest first), its ideas, its search."""
    out = ["[the wiki](wiki/index.md) (pages to read)"] if (D / "wiki" / "index.md").exists() else []
    dreams = []
    for p in sorted((D / "dreams").glob("*/dream.json"), key=lambda p: (p.parent.name[:10], p.parent.name[11:15] if p.parent.name[11:15].isdigit() else "", p.parent.name), reverse=True):
        d = json.loads(p.read_text(encoding="utf-8")); nice = lambda x: names.get(x, "Gemma" if "gemma" in x.lower() else x)   # noqa: E731
        m = "Codex" if "codex" in p.parent.name else nice(d.get("model", "").split("/")[-1])
        m += f" + {nice(d['reading_model'].split('/')[-1])} reading" if d.get("reading_model") and d["reading_model"] != d.get("model") else ""
        dreams.append(f"[{m}, {p.parent.name[:10]}{' ' + p.parent.name[11:13] + ':' + p.parent.name[13:15] if p.parent.name[11:15].isdigit() else ''}](dreams/{p.parent.name}/DREAM.md)")
    if dreams:
        out.append(f"dreams (guesses, not evidence): {', '.join(dreams)}")
    out += ["[ideas made later from a dream, and which of them somebody has done](ideas/)"] if (D / "ideas").is_dir() else []
    out += ["[one page per idea](idea_notes/)"] if (D / "idea_notes").is_dir() else []
    out += [f"[{len(around_index.topics(D))} neighbouring topics](around/README.md) (what the causes named here do to other outcomes)"] if around_index.topics(D) else []
    return out


print("# The map of affective polarization\n")
if ways():
    print(f"**Ways in:** {'; '.join(ways())}; and search:\n`PYTHONPATH=python/src python -m zeus.map_search memory_maps/polarization_affect \"does talking to opponents help?\"`\n")
print(f"{len(syn)} reviews, {len(good)} studies coded from their abstracts ({len(rnd)} randomized, on this outcome), "
      f"{len({t['work'] for t in T})} experiments read in full with {len(T)} treatments. Every item has a sentence copied from its source, checked by script; "
      "no person has checked the meaning.\n")
twins = sum("same_study_as" in e for e in json.loads((D / "evidence.json").read_text(encoding="utf-8"))["evidence"])
if twins:
    print(f"{twins} of the {len(good)} are preprints or data deposits of another one; the wiki and the dreams count them once.\n")
new = [json.loads(x) for x in (D / "added.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()] if (D / "added.jsonl").exists() else []
if new:
    print(f"{len(new)} more papers came in one by one after the map was built; they stand in [the wiki](wiki/index.md#papers-read-one-by-one) and in `added.jsonl`, not in the tables below.\n")
by = defaultdict(list)
for f in good:
    for c in f["cards"].split(";"):
        by[c].append(f)
for side, head in (("treatments", "What has been tried to change it"), ("causes", "What is used to explain it")):
    cs = [c for c in C if c["side"] == side and c["n_papers"]]
    if cs:
        print(f"## {head}\n\n| Category | Meaning | Papers | Randomized | Hostility in the randomized studies |\n|---|---|---|---|---|")
        for c in cs:
            h = Counter(e.get("hostility", "unsure") for e in E if e["role"] == "threat" and c["id"] in e["claims"])
            print(f"| **{cell(c['display_name'])}**{'' if c['named_by_reviews'] or c.get('source') else ' (no review names it)'} | {cell(c['definition'])} | {c['n_papers']} | {c['n_randomized']} | "
                  f"{', '.join(f'{SAYS[k]} {h[k]}' for k in SAYS if h[k])} |")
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
if around_index.topics(D):
    print("\n## Neighbouring topics\n\nCauses that this literature keeps naming, each searched on its own and coded from abstracts for every outcome it was tested on "
          "(`tools/map_build/around.py`). ↑ = more of the topic goes with more affective polarization; the counts are studies. "
          "[What a reading by hand found](around/README.md#notes).\n\n" + "\n".join(around_index.table(D)))
