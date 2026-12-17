"""Post-blind-run: score the ideas missing from the canonical v2.1 report,
then rank ALL ideas by novelty and re-present the neighbours in that order.

Steps:
1. SELF-TEST (hard abort on any mismatch): re-derive the canonical T01-T10
   scores with the exact v2.1 pipeline — ONE embed call over the same
   20-row query the validated blind run used (10 full texts + 10
   mechanism-only texts) — and compare EVERY reported column of
   reports/novelty_scores.csv at its stored 6-digit precision. Any drift in
   the frozen anchors, the model, or the text handling fails here.
2. SCORE the ideas present in the ideas CSV but absent from the canonical
   report (currently T11-T17) with the SAME working v2.1 score: whole-text
   identification, HARD novelty, frozen anchors (index/anchors.json), the
   same single-embed-call structure (one fixed 14-row pass: 7 full + 7
   mechanism-only texts).

   This is a NEW experiment, not a refresh of the canonical results: the
   canonical reports are not touched, the method and thresholds are
   unchanged, and the one blind rerun of the validated set stays unspent.
   T11-T17 were added after the blind run; their mechanisms are known to
   this project, so their value as blind material is reduced. Identification
   is the known weak point of the method (see AGENTS.md, Method v2.2) —
   read the identified mechanisms as indicative. intended_quality is a
   validation label, shown for context only, NEVER a scoring input.
3. RANK all 17 ideas by novelty (descending, ties by idea_id) and re-present
   the per-idea neighbours of reports/idea_neighbors_all.csv in that order
   (same articles — the retrieval is unchanged — plus novelty/verdict).

NOT the live score_ideas.py path: that file currently runs the GATED-OFF
v2.2 code (field-wise identification + soft novelty; its identification
gate failed 0.31 vs >= 0.80). The v2.1 computation below is the pre-patch
`novelty_score_texts` verbatim (see
reports/archive/v2.2-gate-fail/patch_v21_to_v22.py, region C, 'old' side);
the verdict ladder reuses score_ideas._novelty_verdict, which that patch
leaves unchanged.

Outputs:
  reports/novelty_scores_unscored.{csv,md}   — the newly scored ideas,
      canonical v2.1 column schema
  reports/novelty_ranking_all_ideas.{csv,md} — all 17 ideas, novelty
      descending, with a score_source column
  reports/idea_neighbors_by_novelty.{csv,md} — neighbours per idea in
      ranking order (reorder of idea_neighbors_all.csv)

Determinism: two fixed-shape embed passes (20-row self-test = the
validated blind-run shape; 14-row new-ideas pass), pinned threads (via
importing score_ideas), fixed input order, no timestamps. Double-runs must
be byte-identical.

Run from this folder:   ../.venv/bin/python score_unscored.py
"""
from __future__ import annotations

import csv
import io
import os
import re
import sys

import numpy as np

import score_ideas as si  # thread pinning + config + anchors + helpers

CANONICAL_CSV = os.path.join(si.REP_DIR, "novelty_scores.csv")
NEIGHBORS_MD = os.path.join(si.REP_DIR, "idea_neighbors_t11_t17.md")
NEIGHBORS_ALL = os.path.join(si.REP_DIR, "idea_neighbors_all.csv")
OUT_SCORES_CSV = os.path.join(si.REP_DIR, "novelty_scores_unscored.csv")
OUT_SCORES_MD = os.path.join(si.REP_DIR, "novelty_scores_unscored.md")
OUT_RANK_CSV = os.path.join(si.REP_DIR, "novelty_ranking_all_ideas.csv")
OUT_RANK_MD = os.path.join(si.REP_DIR, "novelty_ranking_all_ideas.md")
OUT_NEIGH_CSV = os.path.join(si.REP_DIR, "idea_neighbors_by_novelty.csv")
OUT_NEIGH_MD = os.path.join(si.REP_DIR, "idea_neighbors_by_novelty.md")

CANON_COLS = ["idea_id", "idea", "mechanism", "z_mech", "z_mech_margin",
              "z_outcome", "top_mass_mech", "bestmin", "novelty", "verdict",
              "direction_ok", "mech_only_mechanism", "mech_only_match",
              "intended_quality", "nearest_combination_works"]


def read_rows(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        lines = [l for l in f if not l.startswith("#")]
    return list(csv.DictReader(io.StringIO("".join(lines))))


def idea_text(row: dict) -> str:
    return " | ".join((row[c] or "").strip() for c in si.IDEA_TEXT_COLUMNS)


def _direction_ok(predicted: str, study_goal: str) -> str:
    # verbatim logic of score_ideas.cmd_score_ideas_novelty (unchanged by
    # the v2.1->v2.2 patch)
    return ("yes" if predicted == study_goal
            else ("n/a" if not predicted or not study_goal else "no"))


def v21_score(texts: list[str]) -> tuple[dict, list[dict]]:
    """Method v2.1 `novelty_score_texts`, VERBATIM (pre-patch; archived at
    reports/archive/v2.2-gate-fail/patch_v21_to_v22.py, region C, 'old'
    side). Whole-text identification, hard novelty. One embed call for the
    whole list — the query row shape is part of the run's identity."""
    meta, V, P = si.load_anchors()
    gates = meta["gates"]
    cal = meta["calibration"]
    z_hi = float(cal["z_hi"])
    z_lo = float(cal["z_lo"])
    Q = np.asarray(si.embed(texts), dtype=np.float64)
    cos_true = Q @ V.T                                    # (n, C)
    pb = np.einsum("cbd,qd->qcb", P, Q)                   # (n, C, B)
    z = (cos_true - pb.mean(axis=2)) / (pb.std(axis=2) + 1e-12)

    rows = []
    for qi in range(len(texts)):
        zmech = z[qi, 1:]
        order = np.argsort(-zmech, kind="stable")
        mi = int(order[0]) + 1                            # card index of m*
        m2 = int(order[1]) + 1
        z_max = float(z[qi, mi])
        z_out = float(z[qi, 0])
        st = meta["mechs"][mi - 1]
        bestmin = float(st["bestmin"])
        novelty = float(np.clip((z_hi - bestmin) / (z_hi - z_lo), 0.0, 1.0))
        verdict = si._novelty_verdict(z_max, z_out, bestmin,
                                      int(st["top_mass"]), novelty, cal, gates)
        rows.append({
            "mechanism": st["concept"],
            "mechanism_display": st["display_name"],
            "z_mech": z_max,
            "z_mech_margin": float(z[qi, mi] - z[qi, m2]),
            "z_outcome": z_out,
            "top_mass_mech": int(st["top_mass"]),
            "bestmin": bestmin,
            "novelty": novelty,
            "verdict": verdict,
            "nearest_works": st["nearest_works"][:3],
        })
    return meta, rows


def _nearest_works_str(nw: list[dict]) -> str:
    return " ; ".join(f"{n['paper']}({n['min_t']:.1f})" for n in nw)


def selftest_canonical(meta: dict, rows_in: list[dict],
                       canon: list[dict]) -> None:
    """Re-derive the canonical T01-T10 scores with the validated run's
    exact query shape and compare every column at stored precision."""
    by_id = {r[si.IDEA_ID_COLUMN]: r for r in rows_in}
    study_goal = (meta.get("study", {}).get("goal") or "").strip().lower()
    texts = ([idea_text(by_id[r["idea_id"]]) for r in canon]
             + [(by_id[r["idea_id"]].get("mechanism") or "").strip()
                for r in canon])
    _, scored = v21_score(texts)      # 20 rows, the blind run's shape
    full_rows, mech_rows = scored[:len(canon)], scored[len(canon):]
    for c, r, rm in zip(canon, full_rows, mech_rows):
        iid = c["idea_id"]
        src = by_id[iid]
        if idea_text(src)[:120] != c["idea"]:
            sys.exit(f"[score] self-test FAIL {iid}: rebuilt text differs "
                     f"from the canonical report's idea column — aborting")
        checks = [
            ("mechanism", r["mechanism"], c["mechanism"]),
            ("z_mech", si.fmt(r["z_mech"]), c["z_mech"]),
            ("z_mech_margin", si.fmt(r["z_mech_margin"]), c["z_mech_margin"]),
            ("z_outcome", si.fmt(r["z_outcome"]), c["z_outcome"]),
            ("top_mass_mech", str(r["top_mass_mech"]), c["top_mass_mech"]),
            ("bestmin", si.fmt(r["bestmin"]), c["bestmin"]),
            ("novelty", si.fmt(r["novelty"]), c["novelty"]),
            ("verdict", r["verdict"], c["verdict"]),
            ("direction_ok",
             _direction_ok((src.get("predicted_direction") or "").strip()
                           .lower(), study_goal), c["direction_ok"]),
            ("mech_only_mechanism", rm["mechanism"], c["mech_only_mechanism"]),
            ("mech_only_match",
             "yes" if rm["mechanism"] == r["mechanism"] else "no",
             c["mech_only_match"]),
            ("intended_quality", src.get("intended_quality", ""),
             c["intended_quality"]),
            ("nearest_combination_works", _nearest_works_str(r["nearest_works"]),
             c["nearest_combination_works"]),
        ]
        for name, got, want in checks:
            if got != want:
                sys.exit(f"[score] self-test FAIL {iid}: {name} = {got!r}, "
                         f"canonical report has {want!r} — aborting")
    print(f"[score] self-test PASS: v2.1 pipeline (20-row blind-run shape) "
          f"reproduces the canonical {len(canon)}-idea report, all columns, "
          f"6-digit precision")


def _neighbor_md_zs() -> dict[str, dict[str, str]]:
    """Parse the committed idea_neighbors_t11_t17.md: per idea the 3-digit
    (mechanism, z_mech, margin, z_outcome) from the earlier 7-row
    identification pass — an independent cross-check of this run's z's."""
    pat = re.compile(
        r"^identified mechanism `([^`]+)` \(z_mech ([0-9.]+), margin "
        r"([0-9.]+), z_outcome ([0-9.]+)\)")
    cur = None
    out: dict[str, dict[str, str]] = {}
    with open(NEIGHBORS_MD, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^## (T\d+) — ", line)
            if m:
                cur = m.group(1)
                continue
            m = pat.match(line)
            if m and cur:
                out[cur] = {"mechanism": m.group(1), "z_mech": m.group(2),
                            "z_mech_margin": m.group(3),
                            "z_outcome": m.group(4)}
    return out


def main() -> int:
    si.load_cfg()
    meta, _, _ = si.load_anchors()
    study_goal = (meta.get("study", {}).get("goal") or "").strip().lower()
    canon = read_rows(CANONICAL_CSV)
    canon_ids = [r["idea_id"] for r in canon]
    with open(si.DEFAULT_IDEAS_CSV, newline="", encoding="utf-8") as f:
        rows_in = list(csv.DictReader(f))
    all_ids = [r[si.IDEA_ID_COLUMN] for r in rows_in]
    titles = {r[si.IDEA_ID_COLUMN]: (r.get("title") or "").strip()
              for r in rows_in}
    new_ids = [i for i in all_ids if i not in set(canon_ids)]

    # ---- 1. self-test: the v2.1 pipeline must reproduce the canonical ----
    selftest_canonical(meta, rows_in, canon)

    # ---- 2. score the ideas missing from the canonical report ------------
    new_rows: list[dict] = []
    if new_ids:
        texts = ([idea_text(r) for r in rows_in
                  if r[si.IDEA_ID_COLUMN] in set(new_ids)]
                 + [(r.get("mechanism") or "").strip() for r in rows_in
                    if r[si.IDEA_ID_COLUMN] in set(new_ids)])
        print(f"[score] scoring {len(new_ids)} post-blind-run ideas with the "
              f"working v2.1 score (single {len(texts)}-row pass: "
              f"{len(new_ids)} full + {len(new_ids)} mechanism-only)")
        _, scored = v21_score(texts)
        full_rows, mech_rows = scored[:len(new_ids)], scored[len(new_ids):]
        prev_zs = _neighbor_md_zs()
        new_srcs = [r for r in rows_in if r[si.IDEA_ID_COLUMN] in set(new_ids)]
        for iid, r, rm, src in zip(new_ids, full_rows, mech_rows, new_srcs):
            r = dict(r)
            r["idea_id"] = iid
            r["idea"] = idea_text(src)[:120]
            r["direction_ok"] = _direction_ok(
                (src.get("predicted_direction") or "").strip().lower(),
                study_goal)
            r["mech_only_mechanism"] = rm["mechanism"]
            r["mech_only_match"] = ("yes" if rm["mechanism"] == r["mechanism"]
                                    else "no")
            r["intended_quality"] = src.get("intended_quality", "")
            # cross-check against the committed 7-row identification pass
            prev = prev_zs.get(iid)
            if prev is None:
                sys.exit(f"[score] {iid}: not in the committed "
                         f"idea_neighbors_t11_t17.md — aborting")
            if r["mechanism"] != prev["mechanism"]:
                sys.exit(f"[score] cross-check FAIL {iid}: mechanism "
                         f"{r['mechanism']!r} vs committed "
                         f"{prev['mechanism']!r} — aborting")
            for got, want in ((f"{r['z_mech']:.3f}", prev["z_mech"]),
                              (f"{r['z_mech_margin']:.3f}",
                               prev["z_mech_margin"]),
                              (f"{r['z_outcome']:.3f}",
                               prev["z_outcome"])):
                if got != want:
                    sys.exit(f"[score] cross-check FAIL {iid}: 3-digit "
                             f"{got!r} vs committed {want!r} — aborting")
            new_rows.append(r)
            print(f"  {iid}  mech={r['mechanism']} z_mech={r['z_mech']:.2f} "
                  f"z_out={r['z_outcome']:.2f} bestmin={r['bestmin']:.2f} "
                  f"novelty={r['novelty']:.4f}  {r['verdict']}  "
                  f"dir_ok={r['direction_ok']} "
                  f"mech_only={r['mech_only_mechanism']}({r['mech_only_match']})")
        print(f"[score] cross-check PASS: z's agree with the committed "
              f"idea_neighbors_t11_t17.md to 3 digits")
    else:
        print("[score] every idea is already in the canonical report; "
              "nothing to score")

    # ---- 3. rank all ideas (novelty descending, ties by idea_id) ----------
    ranked = []
    for c in canon:
        ranked.append({**c,
                       "novelty_f": float(c["novelty"]),
                       "title": titles.get(c["idea_id"], ""),
                       "score_source": "canonical_v2.1"})
    for r in new_rows:
        ranked.append({
            "idea_id": r["idea_id"], "idea": r["idea"],
            "mechanism": r["mechanism"], "z_mech": si.fmt(r["z_mech"]),
            "z_mech_margin": si.fmt(r["z_mech_margin"]),
            "z_outcome": si.fmt(r["z_outcome"]),
            "top_mass_mech": str(r["top_mass_mech"]),
            "bestmin": si.fmt(r["bestmin"]), "novelty": si.fmt(r["novelty"]),
            "novelty_f": r["novelty"], "verdict": r["verdict"],
            "direction_ok": r["direction_ok"],
            "mech_only_mechanism": r["mech_only_mechanism"],
            "mech_only_match": r["mech_only_match"],
            "intended_quality": r["intended_quality"],
            "nearest_combination_works": _nearest_works_str(r["nearest_works"]),
            "title": titles.get(r["idea_id"], ""),
            "score_source": "v2.1_scored_posthoc"})
    ranked.sort(key=lambda r: (-r["novelty_f"], r["idea_id"]))
    order = [r["idea_id"] for r in ranked]

    def _w_csv(path: str, method: str, cols: list[str],
               rows: list[list], plain: bool = False) -> None:
        """plain=True: header row + data rows only — directly readable
        with pd.read_csv(path) (EMBEDDER tag + method notes then live in
        the .md counterpart). plain=False keeps the # comment lines
        (used for novelty_scores_unscored.csv, which holds the canonical
        v2.1 report schema for parity with the frozen novelty_scores.csv)."""
        with open(path, "w", newline="", encoding="utf-8") as f:
            if not plain:
                f.write(f"# EMBEDDER={si.embedder_tag()}\n")
                f.write(f"# {method}\n")
            w = csv.writer(f)
            w.writerow(cols)
            w.writerows(rows)

    # ---- report: the newly scored ideas (canonical v2.1 schema) -----------
    if new_rows:
        _w_csv(OUT_SCORES_CSV,
               "method=combination-novelty v2.1 (post-blind-run scoring of "
               f"{'/'.join(new_ids)}; NEW experiment, not part of the "
               "canonical validated reports; see AGENTS.md)",
               CANON_COLS,
               [[r["idea_id"], r["idea"], r["mechanism"], si.fmt(r["z_mech"]),
                 si.fmt(r["z_mech_margin"]), si.fmt(r["z_outcome"]),
                 r["top_mass_mech"], si.fmt(r["bestmin"]), si.fmt(r["novelty"]),
                 r["verdict"], r["direction_ok"], r["mech_only_mechanism"],
                 r["mech_only_match"], r["intended_quality"],
                 _nearest_works_str(r["nearest_works"])] for r in new_rows])
        print(f"[score] wrote {OUT_SCORES_CSV}")

    with open(OUT_SCORES_MD, "w", encoding="utf-8") as f:
        f.write("# v2.1 scoring of the post-blind-run ideas "
                f"({'/'.join(new_ids) if new_ids else 'none'}) — NEW "
                "experiment\n\n")
        f.write(f"EMBEDDER={si.embedder_tag()}\n\n")
        f.write("- method: v2.1 combination novelty, the working score "
                "(whole-text identification, HARD novelty, frozen anchors "
                "`index/anchors.json` unchanged). The canonical reports are "
                "NOT touched and the one blind rerun of the validated set "
                "stays unspent.\n"
                "- self-test (this run): the v2.1 pipeline, one embed call "
                "in the validated blind run's exact 20-row query shape, "
                f"reproduced the canonical {len(canon)}-idea report in "
                "every column at 6-digit precision before any new score was "
                "produced.\n"
                "- the identified mechanisms are INDICATIVE: identification "
                "on full proposal text is the known weak point of the method "
                "(see AGENTS.md, Method v2.2); these ideas were also "
                "identified during the post-hoc neighbour retrieval.\n"
                "- `intended_quality` is a validation label (0–10), shown "
                "for context only — never a scoring input.\n\n")
        if new_rows:
            f.write("| idea | title | mechanism | z_mech | margin | z_out | "
                    "bestmin | top-mass | novelty | verdict | dir_ok | "
                    "mech-only (match) | intended_quality |\n")
            f.write("|---|---|---|---|---|---|---|---|---|---|---|---|---|\n")
            for r in new_rows:
                f.write(f"| {r['idea_id']} | {titles[r['idea_id']]} | "
                        f"`{r['mechanism']}` | "
                        f"{si.fmt(r['z_mech'])} | {si.fmt(r['z_mech_margin'])} "
                        f"| {si.fmt(r['z_outcome'])} | {si.fmt(r['bestmin'])} "
                        f"| {r['top_mass_mech']} | {si.fmt(r['novelty'])} | "
                        f"**{r['verdict']}** | {r['direction_ok']} | "
                        f"{r['mech_only_mechanism']} ({r['mech_only_match']}) "
                        f"| {r['intended_quality']} |\n")
            f.write("\n")
    print(f"[score] wrote {OUT_SCORES_MD}")

    # ---- report: all-idea ranking (novelty descending) ---------------------
    # semantic_nearest_top per idea = the rank-1 semantic-nearest row's
    # cosine in idea_neighbors_all.csv (per-idea granularity; the
    # neighbour CSVs carry the per-row semantic_cosine instead).
    neigh = read_rows(NEIGHBORS_ALL)
    sem_top = {n["idea_id"]: n["score"]
               for n in neigh
               if n["list"] == "semantic_nearest" and n["rank"] == "1"}
    # PRELIMINARY RUN (2026-12-17, Yujin): two problems surfaced when the
    # pairwise-BT stage read this file.
    # (1) It carried intended_quality, the test set's answer key. This file is
    #     the deliverable other tracks read, so the key could leak into a
    #     score by accident (the BT code had to drop it explicitly). It is no
    #     longer written here; the validation reports (novelty_scores*.csv,
    #     novelty_summary.md) keep it.
    # (2) novelty is computed per identified mechanism, not per idea: every
    #     idea with the same mechanism gets the same novelty (T05/T06/T17 =
    #     0.575, T09/T16 = 0.158, 9 of 17 ideas = 0.000), so within a mechanism
    #     the score cannot rank ideas. ideas_sharing_mechanism makes such ties
    #     visible to readers. The mechanism was also wrong for several ideas
    #     (e.g. T08, a meta-perception correction, -> perspective_taking;
    #     T09/T16 -> impression_management), which then pulls off-topic
    #     combination_evidence papers; see README "Known issues".
    mech_count: dict[str, int] = {}
    for r in ranked:
        mech_count[r["mechanism"]] = mech_count.get(r["mechanism"], 0) + 1
    rank_cols = ["rank", "idea_id", "title", "novelty", "verdict",
                 "mechanism", "ideas_sharing_mechanism", "z_mech",
                 "z_mech_margin", "z_outcome", "bestmin",
                 "semantic_nearest_top", "top_mass_mech", "score_source"]
    _w_csv(OUT_RANK_CSV,
           "method=novelty ranking of all ideas (T01-T10 canonical v2.1 "
           "values; T11-T17 scored post-hoc with the same working v2.1 "
           "score; descending, ties by idea_id; bestmin = rank-1 "
           "combination-evidence score, semantic_nearest_top = rank-1 "
           "semantic cosine; see score_unscored.py)",
           rank_cols,
           [[i, r["idea_id"], r["title"], si.fmt(r["novelty_f"]),
             r["verdict"], r["mechanism"], mech_count[r["mechanism"]],
             r["z_mech"], r["z_mech_margin"],
             r["z_outcome"], r["bestmin"], sem_top.get(r["idea_id"], ""),
             r["top_mass_mech"], r["score_source"]]
            for i, r in enumerate(ranked, 1)], plain=True)
    print(f"[score] wrote {OUT_RANK_CSV}")

    with open(OUT_RANK_MD, "w", encoding="utf-8") as f:
        f.write("# Novelty ranking — all 17 ideas (descending)\n\n")
        f.write(f"EMBEDDER={si.embedder_tag()}\n\n")
        f.write(f"T01–T10: the canonical v2.1 blind-run values "
                f"(`novelty_scores.csv`, untouched). "
                f"{'/'.join(new_ids) if new_ids else ''}: scored post-hoc "
                "with the same working v2.1 score (NEW experiment; see "
                "`novelty_scores_unscored.md`). Ties broken by idea_id.\n\n")
        f.write("Novelty is computed per identified mechanism: ideas with the "
                "same mechanism get the same novelty (column 'same mech.'). "
                "intended_quality (the answer key) is not in this file; see "
                "`novelty_scores*.md` for the validation.\n\n")
        f.write("| # | idea | novelty | verdict | mechanism | same mech. | "
                "z_mech | bestmin | top-mass | score source |\n")
        f.write("|---|---|---|---|---|---|---|---|---|---|\n")
        for i, r in enumerate(ranked, 1):
            f.write(f"| {i} | {r['idea_id']} | {si.fmt(r['novelty_f'])} | "
                    f"{r['verdict']} | `{r['mechanism']}` | "
                    f"{mech_count[r['mechanism']]} | "
                    f"{r['z_mech']} | {r['bestmin']} | "
                    f"{r['top_mass_mech']} | "
                    f"{r['score_source']} |\n")
        f.write("\n")
    print(f"[score] wrote {OUT_RANK_MD}")

    # ---- neighbours per idea, in ranking order -----------------------------
    info = {r["idea_id"]: r for r in ranked}
    neigh_rows = sorted(neigh, key=lambda r: (order.index(r["idea_id"]),
                                              0 if r["list"] == "combination_evidence" else 1,
                                              int(r["rank"])))
    neigh_cols = ["idea_id", "list", "rank", "arxiv_id", "title", "score",
                  "semantic_cosine", "identified_mechanism",
                  "mechanism_source", "novelty", "verdict", "score_source",
                  "bestmin"]
    _w_csv(OUT_NEIGH_CSV,
           "method=per-idea neighbours (retrieval of "
           "idea_neighbors_all.csv, unchanged) re-presented in novelty-"
           "descending idea order; per-row semantic_cosine = the paper's "
           "raw cosine to the idea text, per-idea bestmin = rank-1 "
           "combination-evidence score; see score_unscored.py",
           neigh_cols,
           [[r["idea_id"], r["list"], r["rank"], r["arxiv_id"], r["title"],
             r["score"], r["semantic_cosine"], r["identified_mechanism"],
             r["mechanism_source"],
             si.fmt(info[r["idea_id"]]["novelty_f"]), info[r["idea_id"]]["verdict"],
             info[r["idea_id"]]["score_source"],
             info[r["idea_id"]]["bestmin"]] for r in neigh_rows], plain=True)
    print(f"[score] wrote {OUT_NEIGH_CSV}")

    with open(OUT_NEIGH_MD, "w", encoding="utf-8") as f:
        f.write("# Neighbour articles per idea — novelty ranking "
                "(descending)\n\n")
        f.write(f"EMBEDDER={si.embedder_tag()}\n\n")
        f.write("The same two lists per idea as `idea_neighbors.md` / "
                "`idea_neighbors_t11_t17.md` (retrieval unchanged), "
                "presented in the novelty ranking's order. "
                f"T01–T10: canonical v2.1 blind-run scores; "
                f"{'/'.join(new_ids) if new_ids else ''}: post-hoc v2.1 "
                "scoring (NEW experiment; see `novelty_scores_unscored.md`).\n\n")
        for i, iid in enumerate(order, 1):
            r = info[iid]
            f.write(f"## {i}. {iid} — {r['title']}  ·  novelty "
                    f"{si.fmt(r['novelty_f'])} · verdict **{r['verdict']}**\n\n")
            f.write(f"mechanism `{r['mechanism']}` · z_mech {r['z_mech']} · "
                    f"bestmin {r['bestmin']} · {r['score_source']}\n\n")
            for lst, label in (("combination_evidence",
                                "### combination evidence (score = min corpus-z)"),
                               ("semantic_nearest",
                                "### semantic nearest (score = raw cosine)")):
                part = [n for n in neigh_rows if n["idea_id"] == iid
                        and n["list"] == lst]
                f.write(label + "\n\n")
                f.write("| # | arXiv | title | score |\n|---|---|---|---|\n")
                for n in part:
                    t = n["title"].replace("|", "\\|")
                    f.write(f"| {n['rank']} | {n['arxiv_id']} | {t} | "
                            f"{n['score']} |\n")
                f.write("\n")
    print(f"[score] wrote {OUT_NEIGH_MD}")
    print(f"[score] ranking: {' > '.join(order)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
