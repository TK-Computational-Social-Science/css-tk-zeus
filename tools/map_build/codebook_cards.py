#!/usr/bin/env python3
"""The map's categories become the codebook of the literature workflow (step 1): one card per explanation, in the fields that cards.yaml has always had.

    python3 codebook_cards.py <map> <archive folder>

Reads <map>/workflow/steps12_concept/ (predictor_clusters.json, explanation_clusters.csv, explanation_findings.csv), written by explain.py write.
Writes <map>/cards.yaml and the card column of <map>/findings.csv and the claims of <map>/evidence.json. What stood there before (the categories taken
from the field's reviews) is copied to the archive folder first, once: running it again keeps the first copy. No model.

A card is on the side "treatments" when at least half of the studies under it are randomized experiments (evidence 'causal: randomized'), else on the side "causes".
"""
import csv, json, re, shutil, sys
from collections import Counter, defaultdict
from pathlib import Path

import yaml

import workflow_dirs as WD

NO_FIT = "ungrouped"


def slug(t):
    return re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_")


def num(x):
    try:
        return int(float(x or 0))
    except ValueError:
        return 0


def cards(here):
    book = json.loads((here / "predictor_clusters.json").read_text(encoding="utf-8"))["generated"]["clusters"]
    tally = {r["cluster"]: r for r in csv.DictReader(open(here / "explanation_clusters.csv", encoding="utf-8"))}
    found = [f for f in csv.DictReader(open(here / "explanation_findings.csv", encoding="utf-8")) if f["cluster"] and f["cluster"] != NO_FIT and not f.get("flag")]
    said, randomized, result = defaultdict(Counter), defaultdict(Counter), defaultdict(lambda: defaultdict(set))
    for f in found:
        said[f["cluster"]][f["predictor_as_studied"].strip()] += 1
        if f["evidence"] == "causal: randomized":                     # explanation_clusters.csv counts causal (c_) and correlational (r_) studies, not randomized ones
            randomized[f["cluster"]][f["predictor_as_studied"].strip()] += 1; result[f["cluster"]][f["key"]].add(f.get("cluster_result") or "not reported")
    out = []
    for e in sorted((e for e in book if e["name"] != NO_FIT and e["name"] in tally), key=lambda e: (e["family"], -num(tally[e["name"]]["studies"]))):
        t, n = tally[e["name"]], len(out) + 1
        studies, rnd = num(t["studies"]), len(result[e["name"]])
        way = Counter(next(iter(v)) if len(v) == 1 else "mixed/conditional" for v in result[e["name"]].values())
        out.append({"concept": slug(e["name"]), "id": f"K{n:02d}", "side": "treatments" if studies and rnd / studies >= 0.5 else "causes",
                    "display_name": e["name"][:1].upper() + e["name"][1:], "definition": e["description"], "include": "; ".join(x for x, _ in said[e["name"]].most_common(18)),
                    "exclude": e.get("excludes") or "", "family": e["family"], "named_by_reviews": False, "source": "codebook of the literature workflow, step 1",
                    "n_papers": studies, "n_randomized": rnd, "verdict": t["verdict"], "verdict_causal": t["verdict_causal"],
                    "directions_randomized": {"increases outcome": way["increases"], "reduces outcome": way["decreases"], "null": way["null"], "mixed/conditional": way["mixed/conditional"], "not reported": way["not reported"]},
                    "agreement": e.get("agreement"), "positives": [x for x, _ in randomized[e["name"]].most_common(8)]})
    return out, found


def main(m, archive):
    here = WD.folder(m)
    C, found = cards(here)
    if not C:
        raise SystemExit("no codebook in " + str(here) + ": run explain.py <map> write first")
    archive.mkdir(parents=True, exist_ok=True)
    for f in ("cards.yaml", "findings.csv", "evidence.json"):
        if (m / f).exists() and not (archive / f).exists():
            shutil.copy(m / f, archive / f)
    if not (archive / "README.md").exists():
        (archive / "README.md").write_text("The categories of the map before the codebook of the literature workflow replaced them: cards.yaml as made from the "
                                           "field's reviews (map_records.py --stage cards), and findings.csv and evidence.json as they were filed under them.\n", encoding="utf-8")
    card = {c["display_name"].lower(): c["id"] for c in C}
    by_key, by_doi = defaultdict(set), defaultdict(set)
    for f in found:
        k = card.get(f["cluster"].lower())
        if k:
            by_key[f["key"]].add(k)
            if f.get("doi"):
                by_doi[f["doi"].lower()].add(k)
    doc = json.loads((m / "evidence.json").read_text(encoding="utf-8"))
    for e in doc["evidence"]:
        e["claims"] = sorted(by_key.get(e["ref"], set()) | by_doi.get((e.get("doi") or "").lower(), set()))
    (m / "evidence.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    rows = list(csv.DictReader(open(m / "findings.csv", encoding="utf-8"))); cols = list(rows[0]) if rows else []
    for r in rows:
        r["cards"] = ";".join(sorted(by_doi.get((r.get("doi") or "").lower(), set())))
    with open(m / "findings.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    head = "# Cards of the map: the explanations of the codebook that the literature workflow writes in step 1 (explain.py write), one card each.\n" \
           "# Made by codebook_cards.py; the categories taken from the field's reviews are kept outside git.\n"
    (m / "cards.yaml").write_text(head + yaml.safe_dump({"cards": C}, allow_unicode=True, sort_keys=False, width=120), encoding="utf-8")
    print(f"CARDS {len(C)} cards from the codebook ({Counter(c['side'] for c in C)}) | {sum(bool(e['claims']) for e in doc['evidence'])} of {len(doc['evidence'])} records "
          f"and {sum(bool(r['cards']) for r in rows)} of {len(rows)} findings filed")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
