#!/usr/bin/env python3
"""Put a finished map (the tables of map_records.py) into memory_maps/<name>/, in the format zeus.memory_map reads.

    python3 publish_map.py out/records/map memory_maps/polarization_affect --domain "affective polarization"

No model. The map's categories are the cards, taken from the field's own reviews; nothing is written by hand.
Only findings whose quote was found in the source and whose labels agree with it are taken over.
"""
import argparse, csv, json, shutil
from collections import Counter
from datetime import datetime
from pathlib import Path

import yaml

ROW = {"same": 3, "close": 2, "different": 1, "none": 0}
TABLES = ["findings.csv", "benchmarks.csv", "reviews.csv", "cards.yaml", "conclusions.json", "gaps.json", "treatments.jsonl", "measures.jsonl", "stats.json"]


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
    used = Counter(c for r in rows for c in r["claims"])
    doc = {"domain": a.domain, "built": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "source_table": "findings.csv",
           "claims": {c["id"]: c["definition"] for c in cards}, "claim_titles": name, "sections": [],
           "stats": json.loads((src / "stats.json").read_text(encoding="utf-8")), "evidence": rows}
    out.mkdir(parents=True, exist_ok=True)
    (out / "evidence.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    for t in TABLES:
        shutil.copy(src / t, out / t)
    print(f"{len(rows)} findings, {len(cards)} cards ({sum(1 for c in name if used[c])} with a finding) -> {out}")


if __name__ == "__main__":
    main()
