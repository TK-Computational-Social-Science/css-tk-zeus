"""Top-5 closest reference articles per idea (v2.1 canonical mechanisms).

RETRIEVAL ONLY: no scores are computed or modified, and the canonical
reports are not touched (score_ideas.py stays byte-identical, so the
archived v2.1->v2.2 patch keeps applying). Two lists per idea:

1. combination_evidence — the strongest arXiv evidence that anyone already
   combined the idea's identified mechanism with the study outcome: top-5
   of the frozen per-mechanism nearest_works in index/anchors.json (the
   same source the canonical report prints its top-3 from). The mechanism
   per idea is taken from the canonical v2.1 report
   (reports/novelty_scores.csv), NOT re-identified, so the lists are
   exactly consistent with the validated blind run.
2. semantic_nearest — top-5 reference abstracts by raw cosine to the idea's
   whole-text embedding (title | intuition | mechanism | description).
   Blatant reality check: if these are not topically related to the idea,
   the embedding space or the text handling is broken.

Ideas: T01-T10 only (the canonical v2.1 blind-run set). T11-T17 were added
to the ideas file after that run and have never been scored; they are
deliberately excluded (blind material for any future gate).

Run from this folder:   ../.venv/bin/python neighbors.py
Outputs: reports/idea_neighbors.csv + reports/idea_neighbors.md
Deterministic: pinned threads (inherited from score_ideas at import), fixed
input order, no timestamps; double-runs must be byte-identical.
"""
from __future__ import annotations

import csv
import io
import os
import sys

import score_ideas as si  # thread pinning + config + shared machinery
import numpy as np

TOP_K = 5
CANONICAL_CSV = os.path.join(si.REP_DIR, "novelty_scores.csv")
OUT_CSV = os.path.join(si.REP_DIR, "idea_neighbors.csv")
OUT_MD = os.path.join(si.REP_DIR, "idea_neighbors.md")
COSINE_CHUNK = 100_000  # rows of the reference memmap per dot-product chunk


def _read_canonical() -> list[dict]:
    """Rows of the canonical v2.1 report (comment lines skipped)."""
    with open(CANONICAL_CSV, encoding="utf-8") as f:
        lines = [l for l in f if not l.startswith("#")]
    return list(csv.DictReader(io.StringIO("".join(lines))))


def main() -> int:
    si.load_cfg()  # populates the module CFG (embedder tag, model path, style)
    # ---- canonical v2.1 results: mechanism per idea (NOT re-identified) ----
    canon = _read_canonical()
    by_id = {r["idea_id"]: r for r in canon}
    print(f"[neighbors] canonical v2.1 report: {len(canon)} ideas "
          f"({canon[0]['idea_id']}..{canon[-1]['idea_id']})")

    # ---- frozen anchors: per-mechanism nearest combination works ----------
    meta, _, _ = si.load_anchors()
    mechs = {m["concept"]: m for m in meta["mechs"]}

    # ---- idea texts, rebuilt exactly as the scorer builds them ------------
    with open(si.DEFAULT_IDEAS_CSV, newline="", encoding="utf-8") as f:
        rows_in = list(csv.DictReader(f))
    ideas = []
    for row in rows_in:
        iid = row[si.IDEA_ID_COLUMN]
        if iid not in by_id:
            continue  # T11+ were never scored; excluded deliberately
        full = " | ".join((row[c] or "").strip() for c in si.IDEA_TEXT_COLUMNS)
        ideas.append({
            "idea_id": iid,
            "title": (row["title"] or "").strip(),
            "text": full,
        })
    if len(ideas) != len(canon):
        sys.exit(f"[neighbors] expected {len(canon)} canonical ideas in "
                 f"{si.DEFAULT_IDEAS_CSV}, found {len(ideas)} — aborting")

    # ---- consistency checks (stop on any mismatch, per the rules) ---------
    for p in ideas:
        r = by_id[p["idea_id"]]
        if p["text"][:120] != r["idea"]:
            sys.exit(f"[neighbors] {p['idea_id']}: rebuilt text does not match "
                     f"the canonical report's idea column — aborting")
        if r["mechanism"] not in mechs:
            sys.exit(f"[neighbors] {p['idea_id']}: mechanism "
                     f"{r['mechanism']!r} not in frozen anchors — aborting")
        top3 = " ; ".join(f"{n['paper']}({n['min_t']:.1f})"
                          for n in mechs[r["mechanism"]]["nearest_works"][:3])
        if top3 != r["nearest_combination_works"]:
            sys.exit(f"[neighbors] {p['idea_id']}: frozen anchors' top-3 "
                     f"combination works differ from the canonical report "
                     f"({top3!r} vs {r['nearest_combination_works']!r}) — "
                     f"aborting")
    print("[neighbors] consistency: rebuilt texts, mechanisms and frozen "
          "top-3 combination works all match the canonical report")

    # ---- semantic nearest: cosine of the whole-text embedding vs corpus ---
    texts = [p["text"] for p in ideas]
    Q = np.asarray(si.embed(texts), dtype=np.float32)
    X = np.load(si.REF_EMB_PATH, mmap_mode="r")
    n_ref = int(X.shape[0])
    print(f"[neighbors] cosine pass: {len(texts)} idea texts x "
          f"{n_ref:,} reference abstracts (memmap, chunked "
          f"{COSINE_CHUNK:,} rows)")
    S = np.empty((len(texts), n_ref), dtype=np.float32)
    for a in range(0, n_ref, COSINE_CHUNK):
        b = min(a + COSINE_CHUNK, n_ref)
        chunk = si._l2norm(np.asarray(X[a:b], dtype=np.float32))
        S[:, a:b] = Q @ chunk.T
        print(f"  rows {a:>9,}-{b:>9,}")
    orders = np.argsort(-S, axis=1, kind="stable")[:, :TOP_K]

    # ---- assemble rows -----------------------------------------------------
    out_rows = []
    for j, p in enumerate(ideas):
        r = by_id[p["idea_id"]]
        m = mechs[r["mechanism"]]
        for rank, nw in enumerate(m["nearest_works"][:TOP_K], start=1):
            out_rows.append({
                "idea_id": p["idea_id"], "list": "combination_evidence",
                "rank": rank, "arxiv_id": nw["paper"],
                "title": si._clean_ws(nw["title"]),
                "score": f"{nw['min_t']:.6f}",
                "identified_mechanism": r["mechanism"],
            })
        for rank, idx in enumerate(orders[j], start=1):
            out_rows.append({
                "idea_id": p["idea_id"], "list": "semantic_nearest",
                "rank": rank, "arxiv_id": si.ref_paper(int(idx)),
                "title": si.ref_title(int(idx)),
                "score": f"{S[j, idx]:.6f}",
                "identified_mechanism": r["mechanism"],
            })

    # ---- write CSV ---------------------------------------------------------
    cols = ["idea_id", "list", "rank", "arxiv_id", "title", "score",
            "identified_mechanism"]
    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        f.write(f"# EMBEDDER={si.embedder_tag()}\n")
        f.write("# method=neighbor-retrieval over the v2.1 canonical results "
                "(frozen anchors; no scores computed; see neighbors.py)\n")
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(out_rows)

    # ---- write Markdown ----------------------------------------------------
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("# Top-5 closest articles per idea (v2.1 canonical mechanisms)\n\n")
        f.write(f"EMBEDDER={si.embedder_tag()}\n\n")
        f.write("Retrieval only — mechanisms, verdicts and novelty are the "
                "canonical v2.1 blind-run values (`novelty_scores.csv`); "
                "nothing here was re-scored. Ideas: T01–T10, the canonical "
                "blind-run set (T11–T17 were added to the ideas file after "
                "that run, have never been scored, and are excluded as blind "
                "material). Two lists per idea:\n\n"
                "- **combination evidence** — strongest arXiv evidence that "
                "anyone already combined the idea's identified mechanism "
                "with the study outcome (top-5 of the frozen per-mechanism "
                "`nearest_works`; score = min corpus-z of the two card "
                "projections). These are the papers the novelty verdict "
                "weighs.\n"
                "- **semantic nearest** — top-5 reference abstracts by raw "
                "cosine to the idea's whole text (title | intuition | "
                "mechanism | description). Reality check: these must be "
                "topically related to the idea.\n\n")
        for j, p in enumerate(ideas):
            r = by_id[p["idea_id"]]
            m = mechs[r["mechanism"]]
            f.write(f"## {p['idea_id']} — {p['title']}\n\n")
            f.write(f"mechanism `{r['mechanism']}` · verdict "
                    f"**{r['verdict']}** · novelty {r['novelty']} · "
                    f"bestmin {r['bestmin']}\n\n")
            f.write("### combination evidence (mechanism × outcome, top 5)\n\n")
            f.write("| # | arXiv | title | min corpus-z |\n|---|---|---|---|\n")
            for rank, nw in enumerate(m["nearest_works"][:TOP_K], start=1):
                t = si._clean_ws(nw["title"]).replace("|", "\\|")
                f.write(f"| {rank} | {nw['paper']} | {t} | "
                        f"{nw['min_t']:.2f} |\n")
            f.write("\n### semantic nearest (raw cosine, top 5)\n\n")
            f.write("| # | arXiv | title | cosine |\n|---|---|---|---|\n")
            for rank, idx in enumerate(orders[j], start=1):
                t = si.ref_title(int(idx)).replace("|", "\\|")
                f.write(f"| {rank} | {si.ref_paper(int(idx))} | {t} | "
                        f"{S[j, idx]:.4f} |\n")
            f.write("\n")

    print(f"[neighbors] wrote {OUT_CSV}")
    print(f"[neighbors] wrote {OUT_MD}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
