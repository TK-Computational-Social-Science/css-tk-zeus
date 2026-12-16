"""Pages of a literature memory map, from memory_map/evidence.json and the brief (the third step of the build; the
topic comes from scope.py). No model and no network: the same evidence.json always gives the same pages.

memory_map/
  evidence.json        one row per paper (map_evidence.py)
  references.bib       one BibTeX entry per row, keyed by the row's ref (map_evidence.py)
  README.md            what is here, counts by section, design and role, the model of every step
  brief.md             the narrative brief of the literature search
  sections/<s>.md      evidence rows per section (the screening model's section tags)
  contested.md         rows whose findings go against a claim, or test it already (roles contradict / threat)
  gaps.md              limitations and open questions the papers themselves state, per claim
  designs.md           claim x design counts: where the evidence is thin (for judging whether a proposal adds something)
Every line cites its paper as [Eref] with the short citation; rows come from evidence.json only.

Usage: python3 build_map.py   (from the map folder)
"""
import glob, json, sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scope as SC
M = HERE / "memory_map"


def line(r):
    bits = [f"- [{r['ref']}] {r.get('short') or r['title'][:60]} ({r.get('year')}): {r['finding']}"]
    for k, lab in (("mechanism", "Mechanism"), ("design", "Design"), ("data", "Data"), ("measures", "Measures"), ("effect", "Effect")):
        if r.get(k):
            bits.append(f"*{lab}:* {r[k]}.")
    bits.append(f"*Role:* {r.get('role') or '-'}; claims {', '.join(r.get('claims') or []) or '-'}; relevance {r.get('relevance')}"
                f"{'; full text read' if r.get('full_text') else ''}. doi:{r.get('doi')}")
    return " ".join(bits)


def main():
    doc = json.loads((M / "evidence.json").read_text())
    rows = [r for r in doc["evidence"] if (r.get("relevance") or 0) >= 1]
    claims, sections, designs = doc["claims"], doc["sections"], doc["designs"]
    order = lambda r: (-(r.get("relevance") or 0), {"contradict": 0, "threat": 1, "support": 2}.get(r.get("role"), 3), -(r.get("year") or 0))  # noqa: E731
    pages = {}
    by_sec = defaultdict(list)
    for r in rows:
        for s in (r.get("sections") or ["other"]):
            by_sec[s if s in sections else "other"].append(r)
    for s in sections + (["other"] if by_sec.get("other") else []):
        rs = sorted(by_sec.get(s, []), key=order)
        pages[f"sections/{s}.md"] = "\n".join([f"# {s.replace('_', ' ').capitalize()}", "", f"{len(rs)} papers.", ""] + [line(r) for r in rs] + [""])
    con = sorted([r for r in rows if r.get("role") in ("contradict", "threat")], key=order)
    pages["contested.md"] = "\n".join(
        ["# Contested and already-tested claims", "", "Papers whose findings go against one of the map's claims (contradict), or that "
         "already test what a claim states (threat). A proposal restating these claims is not new; one that resolves a "
         "contradiction may be.", ""] +
        sum(([f"## {c}", "", t, ""] + [line(r) for r in con if c in (r.get("claims") or [])] + [""]
                                      for c, t in claims.items()), []))
    gl = defaultdict(list)
    for r in rows:
        if r.get("limitation_or_gap"):
            for c in (r.get("claims") or ["-"]):
                gl[c].append(r)
    pages["gaps.md"] = "\n".join(
        ["# Limitations and open questions stated by the papers", "", "Only what each paper says about itself; no gap here is "
         "inferred by a model.", ""] +
        sum(([f"## {c}", "", claims.get(c, "no claim tagged"), ""] +
             [f"- [{r['ref']}] {r.get('short') or r['title'][:60]} ({r.get('year')}, {r.get('design')}): {r['limitation_or_gap']}"
              for r in sorted(gl[c], key=order)] + [""] for c in list(claims) + (["-"] if gl.get("-") else [])), []))
    cnt = Counter((c, r.get("design")) for r in rows for c in (r.get("claims") or ["-"]))
    head = "| claim | " + " | ".join(designs) + " | all |"
    tab = [head, "|" + "---|" * (len(designs) + 2)]
    for c in claims:
        n = [cnt.get((c, d), 0) for d in designs]
        tab.append(f"| {c} | " + " | ".join(str(x) if x else "·" for x in n) + f" | {sum(n)} |")
    pages["designs.md"] = "\n".join(["# Evidence by claim and design", "", "Papers per claim and research design (a paper can bear on "
                                     "several claims). Thin cells show where a new design would add evidence.", ""] + tab + ["", "Claims:", ""] +
                                    [f"- {c}: {t}" for c, t in claims.items()] + [""])
    briefs = sorted(glob.glob(str(HERE / "out" / f"LIT_SEARCH_{SC.NAME}_*.md")))
    if briefs:
        pages["brief.md"] = Path(briefs[-1]).read_text()
    role = Counter(r.get("role") for r in rows)
    des = Counter(r.get("design") for r in rows)
    pages["README.md"] = "\n".join(
        [f"# Memory map: {SC.TITLE}", "",
         f"Built {doc['built']} from {doc['source_table']}. {len(doc['evidence'])} verified papers, "
         f"{sum(1 for r in rows if (r.get('relevance') or 0) >= 2)} with relevance 2 or 3. Harness-neutral: `evidence.json` holds every row; "
         "the pages below are views of it; `references.bib` has one BibTeX entry per row, keyed by the row's ref (E1, E2, ...). "
         "Every quote was found again in the paper's abstract or full text. A year in a row's `data` field is kept only when the "
         "paper's own text states it.", "",
         "## Models", "", "Every reading and writing step ran on the models below: GLM-5.3 (HUN-REN science-cloud) and/or "
         "MiniMax-M3.1-Flash, with the number of answers each gave. Every row of evidence.json names the model that screened the paper "
         "(screen_model) and the model that wrote its evidence fields (evidence_model). The ranking step uses an embedding model, "
         "which neither of the two offers.", ""] +
        [f"- {k}: {v}" for k, v in (doc.get("models") or {}).items()] + ["",
         "## Claims the map is organised around", ""] +
        [f"- **{c}** ({(doc.get('claim_titles') or {}).get(c, '')}) {t}" for c, t in claims.items()] +
        ["", "## Pages", "", "- [brief.md](brief.md): the narrative brief, one cited line per finding",
         "- [contested.md](contested.md): contradicted and already-tested claims",
         "- [gaps.md](gaps.md): limitations and open questions the papers state",
         "- [designs.md](designs.md): claims by research design",
         "- sections/: " + ", ".join(f"[{s}](sections/{s}.md) ({len(by_sec.get(s, []))})" for s in sections + (["other"] if by_sec.get("other") else [])),
         "", "## Counts", "",
         "Roles: " + ", ".join(f"{k} {v}" for k, v in role.most_common()) + ".",
         "", "Designs: " + ", ".join(f"{k} {v}" for k, v in des.most_common()) + ".",
         "", "Evidence row fields: id (Semantic Scholar id or doi), ref, title, year, venue, citations, doi, cite, short, finding, mechanism, design, "
         "data, measures, effect, limitation_or_gap, relevance (0-3), claims, sections, role (support / threat / contradict / background), "
         "quote (verified against the abstract or full text), full_text.", ""])
    for p, t in pages.items():
        f = M / p
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(t)
    print("MAP_PAGES", len(pages), sorted(pages))


if __name__ == "__main__":
    main()
