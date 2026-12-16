"""Full arXiv abstracts for every neighbour listed in idea_neighbors_all.csv.

OFFLINE: no network. Every neighbour in reports/idea_neighbors_all.csv
originates from the local reference (the 2,058,751 arXiv abstracts of the
bluuebunny gte-base-en-v1.5 embedding set), and their full abstracts are
already stored in the reference metadata index/ref_meta.jsonl. This script
pulls them out of that file — it is arXiv itself, so no web fetch, no model
loaded (only config/paths/helpers from score_ideas are imported). Runs are
trivially deterministic and double-runs byte-identical.

Outputs (one row per neighbour of the input, same order — the same paper
can appear for several ideas; the input's idea order is preserved):
  default input reports/idea_neighbors_all.csv:
    reports/idea_neighbor_abstracts.{csv,md}
  with input reports/idea_neighbors_by_novelty.csv:
    reports/idea_neighbor_abstracts_by_novelty.{csv,md}
  (the CSV carries the neighbour columns plus the full `abstract`; the MD
  groups per idea with the abstracts as quoted blocks, for reading / the
  reality check)

Checks (stop on any failure, per the rules):
  - every neighbour arxiv_id is found exactly once in the reference
    metadata;
  - the reference title matches the title in the input CSV
    (whitespace-normalized);
  - every pulled abstract is non-empty.

Run from this folder:
  ../.venv/bin/python fetch_neighbor_abstracts.py            # all 17 ideas, T01->T17 order
  ../.venv/bin/python fetch_neighbor_abstracts.py reports/idea_neighbors_by_novelty.csv
"""
from __future__ import annotations

import csv
import io
import json
import os
import sys

import score_ideas as si  # config + paths + helpers (no model is loaded)

NEIGHBORS_CSV = os.path.join(si.REP_DIR, "idea_neighbors_all.csv")


def _read_neighbors(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        lines = [l for l in f if not l.startswith("#")]
    return list(csv.DictReader(io.StringIO("".join(lines))))


def _pull_abstracts(ids: set[str]) -> dict[str, dict]:
    """One streaming pass over index/ref_meta.jsonl for the wanted ids."""
    found: dict[str, dict] = {}
    n_lines = 0
    with open(si.REF_META_PATH, encoding="utf-8") as f:
        for line in f:
            n_lines += 1
            if not line.startswith('{"id": "'):
                sys.exit(f"[abstracts] ref_meta.jsonl line {n_lines} lacks "
                         f"the '{{\"id\": \"...\"}}' prefix — aborting:\n  "
                         f"{line[:80]!r}")
            aid = line[8:line.index('"', 8)]
            if aid in ids:
                if aid in found:
                    sys.exit(f"[abstracts] duplicate reference id {aid!r} "
                             f"(lines {found[aid]['_line']} and {n_lines}) "
                             f"— aborting")
                rec = json.loads(line)
                rec["_line"] = n_lines
                found[aid] = rec
    missing = sorted(ids - found.keys())
    if missing:
        sys.exit(f"[abstracts] {len(missing)} neighbour id(s) not found in "
                 f"the reference metadata (by construction they all come "
                 f"from it) — aborting: {missing}")
    return found


def _idea_titles() -> dict[str, str]:
    with open(si.DEFAULT_IDEAS_CSV, newline="", encoding="utf-8") as f:
        return {r[si.IDEA_ID_COLUMN]: (r.get("title") or "").strip()
                for r in csv.DictReader(f)}


def main(argv: list[str]) -> int:
    si.load_cfg()  # populates the module CFG (embedder tag)
    in_path = argv[0] if argv else NEIGHBORS_CSV
    stem = os.path.splitext(os.path.basename(in_path))[0]
    if not stem.startswith("idea_neighbors_"):
        sys.exit(f"[abstracts] input {in_path!r} is not an "
                 f"'idea_neighbors_*.csv' neighbours report")
    tag = stem[len("idea_neighbors_"):]
    suffix = "" if tag == "all" else f"_{tag}"
    out_csv = os.path.join(si.REP_DIR, f"idea_neighbor_abstracts{suffix}.csv")
    out_md = os.path.join(si.REP_DIR, f"idea_neighbor_abstracts{suffix}.md")

    rows = _read_neighbors(in_path)
    titles = _idea_titles()
    ids = sorted({r["arxiv_id"] for r in rows})
    n_ideas = len({r["idea_id"] for r in rows})
    print(f"[abstracts] neighbours: {len(rows)} rows, {len(ids)} distinct "
          f"arXiv ids (from {os.path.basename(in_path)})")

    refs = _pull_abstracts(set(ids))
    print(f"[abstracts] scanned index/ref_meta.jsonl — all {len(ids)} ids "
          f"found exactly once")

    # ---- consistency: reference titles must match the neighbours CSV ------
    for r in rows:
        want = r["title"]
        got = si._clean_ws(refs[r["arxiv_id"]].get("title", ""))
        if got != want:
            sys.exit(f"[abstracts] {r['idea_id']} rank {r['rank']} "
                     f"({r['arxiv_id']}): reference title {got!r} does not "
                     f"match the neighbours CSV title {want!r} — aborting")
    print("[abstracts] all neighbour titles match the reference metadata")

    # ---- assemble (input order preserved) ----------------------------------
    out_rows = []
    for r in rows:
        rec = refs[r["arxiv_id"]]
        abstract = (rec.get("text") or "").strip()
        if not abstract:
            sys.exit(f"[abstracts] {r['arxiv_id']}: empty abstract in the "
                     f"reference metadata — aborting")
        out_rows.append({**r, "abstract": abstract})

    cols = list(rows[0].keys()) + ["abstract"]
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        f.write(f"# EMBEDDER={si.embedder_tag()}\n")
        f.write("# method=abstract-pull from the local reference metadata "
                "(index/ref_meta.jsonl) for the neighbours of "
                f"{os.path.basename(in_path)}; offline, no model (see "
                "fetch_neighbor_abstracts.py); abstracts whitespace-"
                "normalized (one line per neighbour)\n")
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows([{**r, "abstract": si._clean_ws(r["abstract"])}
                     for r in out_rows])

    title_tail = (f"all {n_ideas} ideas" if tag == "all"
                  else f"idea order: {tag}")
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(f"# Neighbour abstracts — {title_tail}\n\n")
        f.write(f"EMBEDDER={si.embedder_tag()}\n\n")
        f.write(f"Full arXiv abstracts for every article listed in "
                f"`{os.path.basename(in_path)}` ({len(rows)} rows: "
                f"{n_ideas} ideas x 2 lists x top 5; {len(ids)} distinct "
                "papers). Pulled OFFLINE from the local reference metadata "
                "(`index/ref_meta.jsonl` of the bluuebunny gte-base-en-v1.5 "
                "arXiv embedding set — the same corpus the neighbours were "
                "retrieved from); no network, no model. Same order as the "
                "neighbours file; a paper can appear under several ideas."
                "\n\n")
        for idea in dict.fromkeys(r["idea_id"] for r in out_rows):
            sub = [r for r in out_rows if r["idea_id"] == idea]
            r0 = sub[0]
            f.write(f"## {idea} — {titles.get(idea, '')}\n\n")
            f.write(f"identified mechanism `{r0['identified_mechanism']}` "
                    f"({r0['mechanism_source']})\n\n")
            for lst in ("combination_evidence", "semantic_nearest"):
                part = [r for r in sub if r["list"] == lst]
                if not part:
                    continue
                label = ("combination evidence (score = min corpus-z)"
                         if lst == "combination_evidence"
                         else "semantic nearest (score = raw cosine)")
                f.write(f"### {label}\n\n")
                for r in part:
                    t = r["title"].replace("|", "\\|")
                    f.write(f"**{r['rank']}. {r['arxiv_id']}** "
                            f"[arxiv](https://arxiv.org/abs/"
                            f"{r['arxiv_id']}) — {t} (score "
                            f"{r['score']})\n\n")
                    f.write("> " + "\n> ".join(r["abstract"].splitlines())
                            + "\n\n")

    print(f"[abstracts] wrote {out_csv} ({len(out_rows)} rows)")
    print(f"[abstracts] wrote {out_md}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
