#!/usr/bin/env python3
"""Put a finished map (the tables of map_records.py) into memory_maps/<name>/, in the format zeus.memory_map reads.

    python3 publish_map.py out/records/map memory_maps/polarization_affect --domain "affective polarization"

No model. The map's categories are the cards, taken from the field's own reviews; nothing is written by hand.
Only findings whose quote was found in the source and whose labels agree with it are taken over.
"""
import argparse, csv, json, re, shutil, unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path

import yaml

ROW = {"same": 3, "close": 2, "different": 1, "none": 0}
TABLES = ["findings.csv", "benchmarks.csv", "reviews.csv", "cards.yaml", "conclusions.json", "gaps.json", "treatments.jsonl", "measures.jsonl", "stats.json"]

# where preprints, registrations and data deposits get their DOIs: OSF, PsyArXiv, SocArXiv, SSRN, NBER, Dataverse, Authorea, Research Square, arXiv, Zenodo, APSA
EARLIER = re.compile(r"10\.(?:31219|17605|31234|31235|2139|3386|7910|22541|21203|48550|5281|33774)/", re.I)


def mark_twins(rows):
    """A preprint or a data deposit of a paper that stands in the map too is not a second study: its row gets `same_study_as`, the ref of the paper.
    The same first author and nearly the same title. Returns the pairs."""
    plain = lambda t: " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", str(t).lower()).encode("ascii", "ignore").decode()))      # noqa: E731
    by, out = defaultdict(list), []
    for r in rows:
        by[plain(re.split(r" et al| and |\(", r["short"])[0]).replace(" ", "")].append(r)
    for same in by.values():
        for r in same:
            if EARLIER.match(r.get("doi") or ""):
                near = [(SequenceMatcher(None, plain(r["title"]), plain(p["title"])).ratio(), p["ref"]) for p in same if not EARLIER.match(p.get("doi") or "")]
                if near and max(near)[0] > 0.78:
                    r["same_study_as"] = max(near)[1]; out.append((r["ref"], max(near)[1]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tables"); ap.add_argument("out"); ap.add_argument("--domain", required=True)
    a = ap.parse_args()
    src, out = Path(a.tables), Path(a.out)
    cards = yaml.safe_load((src / "cards.yaml").read_text(encoding="utf-8"))["cards"]
    if not cards:
        raise SystemExit("the map has no cards yet: run map_records.py --stage cards first")
    name = {c["id"]: c["display_name"] for c in cards}
    rows = []
    for f in csv.DictReader(open(src / "findings.csv", encoding="utf-8")):
        if f["quote_found"] != "True" or f["flags"] or not f["key_finding"].strip():
            continue
        tests = f["causal_identification"] == "randomized" and f["outcome_match"] in ("same", "close")
        rows.append({"ref": f"E{len(rows) + 1}", "title": f["title"], "year": int(f["year"]) if f["year"].isdigit() else None, "venue": f["venue"],
                     "doi": f["doi"], "citations": int(f["citations"] or 0), "short": f["cite"],
                     "cite": f"{f['cite']} {f['title']}. {f['venue']}." + (f" https://doi.org/{f['doi']}" if f["doi"] else ""),
                     "finding": f["key_finding"], "mechanism": f["predictor_as_studied"], "measures": f["outcome_as_studied"], "design": f["design"],
                     "data": f["context"], "effect": f["effect_size"] or f["direction"], "direction": f["direction"], "quote": f["quote"],
                     "role": "threat" if tests else "background", "relevance": ROW.get(f["outcome_match"], 0),
                     "claims": [c for c in f["cards"].split(";") if c in name], "sections": [], "read": f["read"]})
    twins = mark_twins(rows); used = Counter(c for r in rows for c in r["claims"])
    doc = {"domain": a.domain, "built": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "source_table": "findings.csv",
           "claims": {c["id"]: c["definition"] for c in cards}, "claim_titles": name, "sections": [],
           "stats": json.loads((src / "stats.json").read_text(encoding="utf-8")), "evidence": rows}
    out.mkdir(parents=True, exist_ok=True)
    (out / "evidence.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    for t in TABLES:
        shutil.copy(src / t, out / t)
    print(f"{len(rows)} findings, {len(cards)} cards ({sum(1 for c in name if used[c])} with a finding), {len(twins)} are earlier versions of another one -> {out}")


if __name__ == "__main__":
    main()
