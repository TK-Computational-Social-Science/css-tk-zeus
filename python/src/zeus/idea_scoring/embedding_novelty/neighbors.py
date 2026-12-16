"""Top-5 closest reference articles per idea (v2.1 canonical mechanisms).

RETRIEVAL ONLY: no scores are computed or modified, and the canonical
reports are not touched (score_ideas.py stays byte-identical, so the
archived v2.1->v2.2 patch keeps applying). Two lists per idea:

1. combination_evidence — the strongest arXiv evidence that anyone already
   combined the idea's identified mechanism with the study outcome: top-5
   of the frozen per-mechanism nearest_works in index/anchors.json (the
   same source the canonical report prints its top-3 from).
2. semantic_nearest — top-5 reference abstracts by raw cosine to the idea's
   whole-text embedding (title | intuition | mechanism | description).
   Blatant reality check: if these are not topically related to the idea,
   the embedding space or the text handling is broken.

Modes (argument, default t01-t10):
  t01-t10 — the canonical v2.1 blind-run set. Mechanisms are taken from
            the canonical report (reports/novelty_scores.csv), NOT
            re-identified. -> reports/idea_neighbors.{csv,md}
  t11-t17 — the ideas added to the file after the blind run. Mechanisms by
            the v2.1 whole-text identification rule, self-tested first to
            reproduce the canonical T01-T10 values (mechanism, z_mech,
            margin, z_outcome) to within 1e-6. NOT part of the validated
            reports; identification is the known weak point of the method
            (see AGENTS.md, Method v2.2), so read the lists as indicative.
            -> reports/idea_neighbors_t11_t17.{csv,md}
  all     — both sets: the combined 17-idea CSV (T01-T10 rows from the
            canonical pass, T11-T17 rows from the extension pass) plus both
            per-set csv/md files regenerated.
            -> reports/idea_neighbors_all.csv (+ the two per-set files)

Cosine passes: TWO fixed-shape passes — 10 canonical texts and 7
post-blind-run texts. The canonical pass must keep the 10-row query shape
of the validated run: BLAS GEMM tiling depends on the row count, so a mixed
17-row pass shifts last-ulp cosine values and would break byte-reproducible
canonical files. Both shapes are fixed -> both passes deterministic.

Run from this folder:   ../.venv/bin/python neighbors.py [t01-t10|t11-t17|all]
Deterministic: pinned threads (inherited from score_ideas at import), fixed
input order (ideas-file order), no timestamps; double-runs must be
byte-identical.
"""
from __future__ import annotations

import csv
import io
import os
import sys

import score_ideas as si  # thread pinning + config + shared machinery
import numpy as np

TOP_K = 5
SELFTEST_TOL = 1e-6  # agreement with the canonical report (its precision: 1e-6)
CANONICAL_CSV = os.path.join(si.REP_DIR, "novelty_scores.csv")
COSINE_CHUNK = 100_000  # rows of the reference memmap per dot-product chunk


def _read_canonical() -> list[dict]:
    """Rows of the canonical v2.1 report (comment lines skipped)."""
    with open(CANONICAL_CSV, encoding="utf-8") as f:
        lines = [l for l in f if not l.startswith("#")]
    return list(csv.DictReader(io.StringIO("".join(lines))))


def _idea_text(row: dict) -> str:
    return " | ".join((row[c] or "").strip() for c in si.IDEA_TEXT_COLUMNS)


def identify_v21(texts: list[str], V: np.ndarray, P: np.ndarray) -> list[dict]:
    """v2.1 whole-text identification — the scorer's own shared z-machinery
    (score_ideas.novelty_score_items.z_of; its docstring: 'single texts pass
    ... v2.1 as the special case'). Per card:
        z = (cos(text, v_card) - mean placebo cos) / (std placebo cos + 1e-12)
    m* = argmax over the 18 mechanism cards (stable argsort); z_out = the
    outcome card's z (card 0). No scores; identification only.
    """
    Q = np.asarray(si.embed(texts), dtype=np.float64)
    cos_true = Q @ V.T                                  # (n, C)
    pb = np.einsum("cbd,qd->qcb", P, Q)                 # (n, C, B)
    Z = (cos_true - pb.mean(axis=2)) / (pb.std(axis=2) + 1e-12)
    rows = []
    for j in range(len(texts)):
        zmech = Z[j, 1:]
        order = np.argsort(-zmech, kind="stable")
        mi = int(order[0]) + 1
        m2 = int(order[1]) + 1
        rows.append({
            "z_mech": float(Z[j, mi]),
            "z_mech_margin": float(Z[j, mi] - Z[j, m2]),
            "z_outcome": float(Z[j, 0]),
            "mech_idx": mi,
        })
    return rows


def _cosine_topk(texts: list[str], k: int) -> tuple[np.ndarray, np.ndarray]:
    """(S float32 (n, n_ref), orders int (n, k)) — top-k by raw cosine,
    stable argsort, chunked over the reference memmap."""
    Q = np.asarray(si.embed(texts), dtype=np.float32)
    X = np.load(si.REF_EMB_PATH, mmap_mode="r")
    n_ref = int(X.shape[0])
    print(f"[neighbors] cosine pass: {len(texts)} texts x {n_ref:,} "
          f"reference abstracts (memmap, chunked {COSINE_CHUNK:,} rows)")
    S = np.empty((len(texts), n_ref), dtype=np.float32)
    for a in range(0, n_ref, COSINE_CHUNK):
        b = min(a + COSINE_CHUNK, n_ref)
        chunk = si._l2norm(np.asarray(X[a:b], dtype=np.float32))
        S[:, a:b] = Q @ chunk.T
        print(f"  rows {a:>9,}-{b:>9,}")
    orders = np.argsort(-S, axis=1, kind="stable")[:, :k]
    return S, orders


def _ref_index(wanted: set[str]) -> dict[str, int]:
    """arxiv id -> reference row index; one streaming pass over
    ref_meta.jsonl (same prefix convention as fetch_neighbor_abstracts).
    Aborts on a missing or duplicate id — per the rules, never guess."""
    got: dict[str, int] = {}
    n_lines = 0
    with open(si.REF_META_PATH, encoding="utf-8") as f:
        for line in f:
            n_lines += 1
            if not line.startswith('{"id": "'):
                sys.exit(f"[neighbors] ref_meta.jsonl line {n_lines} lacks "
                         f"the '{{\"id\": \"...\"}}' prefix — aborting:\n  "
                         f"{line[:80]!r}")
            aid = line[8:line.index('"', 8)]
            if aid in wanted:
                if aid in got:
                    sys.exit(f"[neighbors] duplicate reference id {aid!r} "
                             f"(lines {got[aid]} and {n_lines}) — aborting")
                got[aid] = n_lines - 1
    missing = sorted(wanted - got.keys())
    if missing:
        sys.exit(f"[neighbors] {len(missing)} combination-evidence id(s) "
                 f"not found in the reference metadata (by construction "
                 f"they all come from it) — aborting: {missing}")
    return got


def _combination_rows(p: dict, mech_name: str, mechs: dict,
                      S_row: np.ndarray,
                      ref_idx: dict[str, int]) -> list[dict]:
    rows = []
    for rank, nw in enumerate(mechs[mech_name]["nearest_works"][:TOP_K],
                              start=1):
        rows.append({
            "idea_id": p["idea_id"], "list": "combination_evidence",
            "rank": rank, "arxiv_id": nw["paper"],
            "title": si._clean_ws(nw["title"]),
            "score": f"{nw['min_t']:.6f}",
            # cross-score: this prior-art paper's raw cosine to the idea's
            # whole text (same cosine matrix the semantic list ranks by)
            "semantic_cosine": f"{S_row[ref_idx[nw['paper']]]:.6f}",
            "identified_mechanism": mech_name,
        })
    return rows


def _semantic_rows(p: dict, mech_name: str, S: np.ndarray, j: int,
                   orders: np.ndarray) -> list[dict]:
    rows = []
    for rank, idx in enumerate(orders[j], start=1):
        rows.append({
            "idea_id": p["idea_id"], "list": "semantic_nearest",
            "rank": rank, "arxiv_id": si.ref_paper(int(idx)),
            "title": si.ref_title(int(idx)),
            "score": f"{S[j, idx]:.6f}",
            # per-neighbour semantic score = this row's cosine (same value
            # as score; kept as a named column so it never depends on
            # which list the row belongs to)
            "semantic_cosine": f"{S[j, idx]:.6f}",
            "identified_mechanism": mech_name,
        })
    return rows


def _write_csv(path: str, rows: list[dict], extra_header: str,
               cols: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        f.write(f"# EMBEDDER={si.embedder_tag()}\n")
        f.write(f"# {extra_header}\n")
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def _md_table_combo(f, mechs: dict, mech_name: str) -> None:
    f.write("### combination evidence (mechanism × outcome, top 5)\n\n")
    f.write("| # | arXiv | title | min corpus-z |\n|---|---|---|---|\n")
    for rank, nw in enumerate(mechs[mech_name]["nearest_works"][:TOP_K],
                              start=1):
        t = si._clean_ws(nw["title"]).replace("|", "\\|")
        f.write(f"| {rank} | {nw['paper']} | {t} | {nw['min_t']:.2f} |\n")


def _md_table_semantic(f, S: np.ndarray, j: int, orders: np.ndarray) -> None:
    f.write("\n### semantic nearest (raw cosine, top 5)\n\n")
    f.write("| # | arXiv | title | cosine |\n|---|---|---|---|\n")
    for rank, idx in enumerate(orders[j], start=1):
        t = si.ref_title(int(idx)).replace("|", "\\|")
        f.write(f"| {rank} | {si.ref_paper(int(idx))} | {t} | "
                f"{S[j, idx]:.4f} |\n")


def _md_header(f, intro: str) -> None:
    f.write("# Top-5 closest articles per idea (v2.1 canonical mechanisms)\n\n")
    f.write(f"EMBEDDER={si.embedder_tag()}\n\n")
    f.write(intro + "\n\n")
    f.write("- **combination evidence** — strongest arXiv evidence that "
            "anyone already combined the idea's identified mechanism with "
            "the study outcome (top-5 of the frozen per-mechanism "
            "`nearest_works`; score = min corpus-z of the two card "
            "projections). These are the papers the novelty verdict "
            "weighs.\n"
            "- **semantic nearest** — top-5 reference abstracts by raw "
            "cosine to the idea's whole text (title | intuition | "
            "mechanism | description). Reality check: these must be "
            "topically related to the idea.\n\n")


def main(argv: list[str]) -> int:
    mode = argv[0] if argv else "t01-t10"
    if mode not in ("t01-t10", "t11-t17", "all"):
        sys.exit(f"[neighbors] unknown mode {mode!r}; use "
                 f"t01-t10 | t11-t17 | all")
    si.load_cfg()  # populates the module CFG (embedder tag, model path)

    # ---- canonical v2.1 results and frozen anchors ------------------------
    canon = _read_canonical()
    by_id = {r["idea_id"]: r for r in canon}
    canonical_ids = [r["idea_id"] for r in canon]
    meta, V, P = si.load_anchors()
    mechs = {m["concept"]: m for m in meta["mechs"]}
    print(f"[neighbors] canonical v2.1 report: {len(canon)} ideas "
          f"({canonical_ids[0]}..{canonical_ids[-1]})")

    # ---- idea texts, rebuilt exactly as the scorer builds them ------------
    with open(si.DEFAULT_IDEAS_CSV, newline="", encoding="utf-8") as f:
        rows_in = list(csv.DictReader(f))
    ideas_by_id = {}
    for row in rows_in:
        iid = row[si.IDEA_ID_COLUMN]
        ideas_by_id[iid] = {
            "idea_id": iid,
            "title": (row["title"] or "").strip(),
            "text": _idea_text(row),
        }
    extended_ids = [iid for iid in (r[si.IDEA_ID_COLUMN] for r in rows_in)
                    if iid not in by_id]

    # ---- consistency checks (stop on any mismatch, per the rules) ---------
    for p in (ideas_by_id[i] for i in canonical_ids):
        r = by_id[p["idea_id"]]
        if p["text"][:120] != r["idea"]:
            sys.exit(f"[neighbors] {p['idea_id']}: rebuilt text does not "
                     f"match the canonical report's idea column — aborting")
        if r["mechanism"] not in mechs:
            sys.exit(f"[neighbors] {p['idea_id']}: mechanism "
                     f"{r['mechanism']!r} not in frozen anchors — aborting")
        top3 = " ; ".join(f"{n['paper']}({n['min_t']:.1f})"
                          for n in mechs[r["mechanism"]]["nearest_works"][:3])
        if top3 != r["nearest_combination_works"]:
            sys.exit(f"[neighbors] {p['idea_id']}: frozen anchors' top-3 "
                     f"combination works differ from the canonical report "
                     f"— aborting")
    print("[neighbors] consistency: rebuilt texts, mechanisms and frozen "
          "top-3 combination works all match the canonical report")

    # ---- self-test: v2.1 identification must reproduce the canonical -----
    st = identify_v21([ideas_by_id[i]["text"] for i in canonical_ids], V, P)
    for p, r, row in zip((ideas_by_id[i] for i in canonical_ids), canon, st):
        mech_name = meta["mechs"][row["mech_idx"] - 1]["concept"]
        checks = [
            (mech_name, r["mechanism"]),
            (f"{row['z_mech']:.6f}", r["z_mech"]),
            (f"{row['z_mech_margin']:.6f}", r["z_mech_margin"]),
            (f"{row['z_outcome']:.6f}", r["z_outcome"]),
        ]
        for got, want in checks:
            if got != want:
                sys.exit(f"[neighbors] self-test FAIL at {p['idea_id']}: "
                         f"v2.1 identification gives {got!r}, canonical "
                         f"report has {want!r} — aborting")
    print("[neighbors] self-test: v2.1 identification reproduces the "
          "canonical T01-T10 (mechanism, z_mech, margin, z_outcome)")

    # ---- per-idea mechanism for the ideas this mode covers ----------------
    ident_ext = None
    if mode in ("t11-t17", "all"):
        if not extended_ids:
            sys.exit("[neighbors] no post-blind-run ideas (T11+) found in "
                     f"{si.DEFAULT_IDEAS_CSV}")
        ident_ext = identify_v21(
            [ideas_by_id[i]["text"] for i in extended_ids], V, P)
        print(f"[neighbors] v2.1 identification for {len(extended_ids)} "
              f"post-blind-run ideas (NOT part of the validated reports)")
    mech_of = {i: by_id[i]["mechanism"] for i in canonical_ids}
    z_of_id = {}
    if ident_ext is not None:
        for k, i in enumerate(extended_ids):
            mech_of[i] = meta["mechs"][ident_ext[k]["mech_idx"] - 1]["concept"]
            z_of_id[i] = ident_ext[k]

    # ---- semantic nearest: two FIXED-SHAPE passes --------------------------
    # The canonical pass must keep the 10-row query shape of the validated
    # run (BLAS GEMM tiling depends on the row count, so a mixed 17-row pass
    # shifts last-ulp cosine values); the post-blind-run ideas get their own
    # 7-row pass. Both shapes are fixed, so both passes are deterministic.
    S_c = orders_c = None
    S_e = orders_e = None
    if mode in ("t01-t10", "all"):
        S_c, orders_c = _cosine_topk(
            [ideas_by_id[i]["text"] for i in canonical_ids], TOP_K)
    if mode in ("t11-t17", "all"):
        S_e, orders_e = _cosine_topk(
            [ideas_by_id[i]["text"] for i in extended_ids], TOP_K)

    # ---- assemble + write ---------------------------------------------------
    base_cols = ["idea_id", "list", "rank", "arxiv_id", "title", "score",
                 "semantic_cosine", "identified_mechanism"]
    idea_score_cols = ["bestmin"]

    # per-row semantic cosine of the combination-evidence papers: their
    # reference indices (one streaming pass over the reference metadata)
    wanted = {nw["paper"] for m in mechs.values()
              for nw in m["nearest_works"][:TOP_K]}
    ref_idx = _ref_index(wanted)
    print(f"[neighbors] located all {len(wanted)} combination-evidence "
          f"papers in the reference (per-row semantic cosine)")

    def rows_for(iids: list[str], S: np.ndarray, orders: np.ndarray) -> list[dict]:
        out = []
        for j, i in enumerate(iids):
            p = ideas_by_id[i]
            out += _combination_rows(p, mech_of[i], mechs, S[j], ref_idx)
            out += _semantic_rows(p, mech_of[i], S, j, orders)
        return out

    rows_canon = rows_for(canonical_ids, S_c, orders_c) \
        if mode in ("t01-t10", "all") else []
    rows_ext = rows_for(extended_ids, S_e, orders_e) \
        if mode in ("t11-t17", "all") else []

    # ---- per-idea bestmin (aggregate, repeated on every row) ----------------
    # bestmin = the idea's rank-1 combination-evidence score (min corpus-z)
    # — the canonical aggregate the novelty verdict weighs. Per-neighbour
    # combination evidence is each combo row's own `score`; per-neighbour
    # semantic similarity is every row's `semantic_cosine`.
    def _inject_idea_scores(rows: list[dict]) -> None:
        tops: dict[str, str] = {}
        for r_ in rows:
            if r_["rank"] == 1 and r_["list"] == "combination_evidence":
                tops[r_["idea_id"]] = r_["score"]
        for r_ in rows:
            r_["bestmin"] = tops[r_["idea_id"]]

    if rows_canon:
        _inject_idea_scores(rows_canon)
        for i in canonical_ids:
            got = next(r_["score"] for r_ in rows_canon
                       if r_["idea_id"] == i
                       and r_["list"] == "combination_evidence"
                       and r_["rank"] == 1)
            if got != by_id[i]["bestmin"]:
                sys.exit(f"[neighbors] {i}: rank-1 combination-evidence "
                         f"score {got} differs from the canonical report's "
                         f"bestmin {by_id[i]['bestmin']} — aborting")
        print("[neighbors] per-idea bestmin matches the canonical report "
              "for all T01-T10")
    if rows_ext:
        _inject_idea_scores(rows_ext)

    if mode in ("t01-t10", "all"):
        _write_csv(os.path.join(si.REP_DIR, "idea_neighbors.csv"), rows_canon,
                   "method=neighbor-retrieval over the v2.1 canonical "
                   "results (frozen anchors; no novelty scores computed; "
                   "per-row semantic_cosine = the paper's raw cosine to "
                   "the idea text, per-idea bestmin = rank-1 "
                   "combination-evidence score; see neighbors.py)",
                   base_cols + idea_score_cols)
    if mode in ("t11-t17", "all"):
        _write_csv(os.path.join(si.REP_DIR, "idea_neighbors_t11_t17.csv"),
                   rows_ext,
                   "method=neighbor-retrieval; mechanisms = v2.1 "
                   "identification run after the blind run (NOT part of the "
                   "validated reports; per-row semantic_cosine = the "
                   "paper's raw cosine to the idea text, per-idea bestmin "
                   "= rank-1 combination-evidence score; see neighbors.py)",
                   base_cols + idea_score_cols)
    if mode == "all":
        rows_all = rows_canon + rows_ext
        for r_ in rows_all:
            r_["mechanism_source"] = ("canonical_v2.1"
                                      if r_["idea_id"] in by_id
                                      else "v2.1_identified_posthoc")
        _write_csv(os.path.join(si.REP_DIR, "idea_neighbors_all.csv"),
                   rows_all,
                   "method=neighbor-retrieval, all 17 ideas; T01-T10 "
                   "mechanisms canonical, T11-T17 identified with the v2.1 "
                   "rule after the blind run (per-row semantic_cosine = "
                   "the paper's raw cosine to the idea text, per-idea "
                   "bestmin = rank-1 combination-evidence score; see "
                   "neighbors.py)",
                   base_cols + ["mechanism_source"] + idea_score_cols)

    # ---- Markdown for the two per-idea sets --------------------------------
    if mode in ("t01-t10", "all"):
        with open(os.path.join(si.REP_DIR, "idea_neighbors.md"), "w",
                  encoding="utf-8") as f:
            _md_header(f,
                       "Retrieval only — mechanisms, verdicts and novelty "
                       "are the canonical v2.1 blind-run values "
                       "(`novelty_scores.csv`); nothing here was re-scored. "
                       "Ideas: T01–T10, the canonical blind-run set. "
                       "T11–T17 were added to the ideas file after that "
                       "run; they have since been scored post-hoc with the "
                       "working v2.1 score (`novelty_scores_unscored.md`; "
                       "a NEW experiment, canonical reports untouched) and "
                       "are not part of this file. Two lists per idea:")
            for j, i in enumerate(canonical_ids):
                p = ideas_by_id[i]
                r = by_id[i]
                f.write(f"## {p['idea_id']} — {p['title']}\n\n")
                f.write(f"mechanism `{r['mechanism']}` · verdict "
                        f"**{r['verdict']}** · novelty {r['novelty']} · "
                        f"bestmin {r['bestmin']}\n\n")
                _md_table_combo(f, mechs, r["mechanism"])
                _md_table_semantic(f, S_c, j, orders_c)
                f.write("\n")
    if mode in ("t11-t17", "all"):
        with open(os.path.join(si.REP_DIR, "idea_neighbors_t11_t17.md"), "w",
                  encoding="utf-8") as f:
            _md_header(f,
                       "Retrieval only — nothing here was re-scored. "
                       "Ideas: T11–T17, added to the file after the blind "
                       "run. They were scored post-hoc with the working "
                       "v2.1 score (`novelty_scores_unscored.md` — a NEW "
                       "experiment, canonical reports untouched); the "
                       "scores/verdicts there are the post-hoc values. "
                       "Mechanisms by the v2.1 whole-text identification "
                       "rule (self-tested to reproduce the canonical T01–T10 "
                       "values to within 1e-6). Nothing here is part of the "
                       "canonical reports; identification is the known weak "
                       "point of the method (see AGENTS.md, Method v2.2), so "
                       "read the lists as indicative. intended_quality is "
                       "shown for context only (a validation label, never a "
                       "scoring input). Two lists per idea:")
            with open(si.DEFAULT_IDEAS_CSV, newline="", encoding="utf-8") as f2:
                iq = {r_[si.IDEA_ID_COLUMN]: r_.get("intended_quality", "")
                      for r_ in csv.DictReader(f2)}
            for j, i in enumerate(extended_ids):
                p = ideas_by_id[i]
                row = z_of_id[i]
                f.write(f"## {p['idea_id']} — {p['title']}\n\n")
                f.write(f"identified mechanism `{mech_of[i]}` (z_mech "
                        f"{row['z_mech']:.3f}, margin "
                        f"{row['z_mech_margin']:.3f}, z_outcome "
                        f"{row['z_outcome']:.3f}) · intended_quality "
                        f"{iq.get(i, '')}\n\n")
                _md_table_combo(f, mechs, mech_of[i])
                _md_table_semantic(f, S_e, j, orders_e)
                f.write("\n")

    for name in (["idea_neighbors.csv", "idea_neighbors.md"]
                 if mode in ("t01-t10", "all") else []) + (
            ["idea_neighbors_t11_t17.csv", "idea_neighbors_t11_t17.md"]
            if mode in ("t11-t17", "all") else []) + (
            ["idea_neighbors_all.csv"] if mode == "all" else []):
        print(f"[neighbors] wrote {os.path.join(si.REP_DIR, name)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
