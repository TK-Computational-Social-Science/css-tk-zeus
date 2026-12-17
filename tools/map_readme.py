#!/usr/bin/env python3
"""Write the README.md of a memory map from its evidence.json, so the counts are never typed by hand.

    python tools/map_readme.py memory_maps/school_funding [more map folders]

Everything under a "## Notes" heading of an existing README is kept as it is.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path


def _count(items) -> str:
    return ", ".join(f"{k} {n}" for k, n in Counter(items).most_common())


def readme(folder: Path) -> str:
    doc = json.loads((folder / "evidence.json").read_text(encoding="utf-8"))
    rows = doc["evidence"]
    years = [int(r["year"]) for r in rows if r.get("year")]
    usable = [r for r in rows if int(r.get("relevance") or 0) >= 2]
    titles = doc.get("claim_titles") or {}
    per_claim = Counter(c for r in rows for c in r.get("claims") or [])
    other_year = sum(1 for r in rows if (m := re.search(r"\((\d{4})\)", r.get("cite") or "")) and r.get("year")
                     and int(m.group(1)) != int(r["year"]))
    models = doc.get("models") or {}
    out = [f"# Memory map: {doc.get('domain', folder.name)}", "",
           f"{len(rows)} checked papers, {min(years)}-{max(years)}; {len(usable)} of them bear directly on the topic "
           f"(relevance 2 or 3) and are the ones a review uses. Built {str(doc.get('built', ''))[:10]}.", "",
           "## Claims the map is organised around", ""]
    for cid, text in (doc.get("claims") or {}).items():
        name = f" {titles[cid]}" if titles.get(cid) else ""
        out.append(f"- **{cid}{name}** ({per_claim.get(cid, 0)} papers). {text}")
    out += ["", "## Counts", "", f"Relevance: {_count(sorted((int(r.get('relevance') or 0) for r in rows), reverse=True))} "
            "(3 = on the topic, 0 = off it).", "",
            f"Roles (relevance 2 or 3): {_count(r.get('role') for r in usable)}.", "",
            f"Designs (relevance 2 or 3): {_count(r.get('design') for r in usable)}.", "",
            f"Read from the full text: {sum(bool(r.get('full_text')) for r in rows)}; from the abstract: "
            f"{sum(not r.get('full_text') for r in rows)}. With a quote found again in the paper's text: "
            f"{sum(bool(r.get('quote')) for r in rows)}.", "",
            "## How it was built", "",
            "A search of Semantic Scholar and OpenAlex plus seed papers and one hop of their citations; a ranking of the "
            "candidates with an embedding model; screening on title and abstract; a check of every reference against "
            "Crossref; reading of the open full texts; and one evidence row per paper, with a quote that was found again "
            "in the paper's abstract or text.", ""]
    if models:
        out += ["Models, with the number of answers each gave: " + "; ".join(f"{k}: {v}" for k, v in models.items())
                + ". Every row names the model that screened the paper (`screen_model`) and the model that wrote its "
                "fields (`evidence_model`).", ""]
    out += ["## Files", "", "- `evidence.json`: the header and one row per paper.",
            "- `references.bib`: one BibTeX entry per row of the build, keyed by the row's id (E1, E2, ...)." if
            (folder / "references.bib").exists() else "", "",
            "## Limits", "",
            "- The role of a paper (support, threat, contradict, background) and its relevance are the model's judgement "
            "of the abstract or text, not a human coding.",
            f"- `year` is the year the search gave (often first online); the reference in `cite` and `short` has the "
            f"publication year from Crossref. The two differ in {other_year} rows.",
            f"- {sum(not r.get('quote') for r in rows)} rows have no quote, because no quote could be found again "
            "in the paper's text; such a row stands on its finding alone."]
    old = folder / "README.md"
    if old.exists() and "\n## Notes" in old.read_text(encoding="utf-8"):
        out += ["", "## Notes" + old.read_text(encoding="utf-8").split("\n## Notes", 1)[1].rstrip()]
    return "\n".join(line for i, line in enumerate(out) if line or (i and out[i - 1])) + "\n"


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    for arg in sys.argv[1:]:
        (Path(arg) / "README.md").write_text(readme(Path(arg)), encoding="utf-8")
        print("wrote", Path(arg) / "README.md")
