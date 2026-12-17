#!/usr/bin/env python3
"""One-shot patch: method v2.1 -> v2.2 in score_ideas.py.

v2.2 = (a) field-wise mechanism identification (per card, max placebo-z over
the four idea text fields, embedded separately) + (b) soft novelty assignment
(expected novelty under a temperature-softmax over the 18 mechanism cards;
T calibrated on the identification probes, never the test set). Verdicts stay
on the HARD best-guess mechanism so they remain comparable to v2.1.
"""

PATH = "/home/bvaradi/heckathon/css-tk-zeus/python/src/zeus/idea_scoring/score_ideas.py"

PAIRS = []


def rep(old, new):
    PAIRS.append((old, new))


# ---------------------------------------------------------------- A: docstring
rep(r'''Method v2.1 (combination novelty, concept cards; supplements/corrects the
LLM idea grader — no LLM is used here):
  anchor             embed the concept cards, gate them against placebos,
                     blend the outcome card with a seed-field contrast,
                     project the corpus, precompute per-mechanism joint
                     evidence -> index/anchors.json
  score-novelty      score CSV texts with method v2.1 (--file, optional --out)
  score-ideas-novelty  score the test set with method v2.1
                     -> reports/novelty_scores.csv, reports/novelty_summary.md''',
    r'''Method v2.2 (combination novelty, concept cards; supplements/corrects the
LLM idea grader — no LLM is used here):
  anchor             embed the concept cards, gate them against placebos,
                     blend the outcome card with a seed-field contrast,
                     project the corpus, precompute per-mechanism joint
                     evidence -> index/anchors.json (unchanged from v2.1)
  score-novelty      score CSV texts with method v2.2 (--file, optional --out)
  score-ideas-novelty  score the test set with method v2.2 (field-wise
                     mechanism identification + soft novelty assignment)
                     -> reports/novelty_scores.csv, reports/novelty_summary.md
  (eval_ident_probes.py: identification-probe gate + temperature calibration)''')

# --------------------------------------------------- B: method comment block
rep(r'''# `score-novelty` (ideas/probes; the corpus is NOT re-touched):
#   * embeds the text, z-scores every card activation against that card's
#     placebo directions:  z_c(q) = (cos(q, v_c) - mean_b cos(q, placebo_b))
#                                      / sd_b
#     (per-text standardization -> genre-robust: only the SPECIFICITY of the
#     text's alignment to the concept matters, not its absolute cosine),
#   * m* = argmax z over mechanism cards (the idea's dominant mechanism),
#   * novelty  = clip( (z_hi - bestmin(m*)) / (z_hi - z_lo), 0, 1 )
#     (0 = the corpus already combines m* with the outcome at the incremental
#      probe's level of evidence; 1 = the best joint evidence is as weak as
#      the bridge probe's),
#   * verdict order (fixed):''',
    r'''# `score-novelty` (ideas/probes; the corpus is NOT re-touched):
#   * embeds the text, z-scores every card activation against that card's
#     placebo directions:  z_c(q) = (cos(q, v_c) - mean_b cos(q, placebo_b))
#                                      / sd_b
#     (per-text standardization -> genre-robust: only the SPECIFICITY of the
#     text's alignment to the concept matters, not its absolute cosine),
#   * v2.2 IDENTIFICATION (field-wise): idea cards arrive as four text fields
#     (title, intuition, mechanism, description); each field is embedded
#     SEPARATELY and a card's identification z is the MAX over fields (late
#     interaction). Rationale: a long proposal blends several mechanisms and
#     whole-text averaging dilutes the argmax (v2.1 blind run: 1/10 strict
#     matches, margins 0.09-0.26). Single texts (probes) are one field, so
#     v2.1 behavior is the special case.
#   * m* = argmax identification z over mechanism cards,
#   * v2.2 SOFT ASSIGNMENT: p(m) = softmax(z_m / T) over the 18 mechanism
#     cards, with T calibrated on the identification probes
#     (eval_ident_probes.py: mean p_top = probe top-1 accuracy; never on the
#     test set):
#       novelty       = sum_m p(m) * novelty_hard(m)    (primary scalar)
#       novelty_hard  = clip( (z_hi - bestmin(m*)) / (z_hi - z_lo), 0, 1 )
#     (0 = the corpus already combines m* with the outcome at the incremental
#      probe's level of evidence; 1 = the best joint evidence is as weak as
#      the bridge probe's),
#   * verdict order (fixed; evaluated on the HARD best-guess mechanism m*,
#     with novelty_hard for the BRIDGING threshold, so verdicts stay directly
#     comparable to v2.1):''')

# ------------------------------------------- C: novelty_score_texts -> items
rep(r'''def novelty_score_texts(texts: list[str]) -> list[dict]:
    """Score texts with the combination-novelty method. All numbers here."""
    meta, V, P = load_anchors()
    gates = meta["gates"]
    cal = meta["calibration"]
    z_hi = float(cal["z_hi"])
    z_lo = float(cal["z_lo"])
    Q = np.asarray(embed(texts), dtype=np.float64)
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
        verdict = _novelty_verdict(z_max, z_out, bestmin, int(st["top_mass"]),
                                   novelty, cal, gates)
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
            "z_profile": {meta["mechs"][j]["concept"]: float(z[qi, j + 1])
                          for j in range(len(meta["mechs"]))},
        })
    return rows''',
    r'''def novelty_score_items(items: list[dict]) -> list[dict]:
    """Score idea-card items with method v2.2. All numbers here.

    Each item is {"fields": [str, ...], "full": str}: the card's text fields
    are embedded SEPARATELY for mechanism identification (per card, the max
    placebo-z over fields — late interaction; whole-text averaging dilutes
    the mechanism signal in long multi-mechanism proposals); `full` is the
    whole text, used for outcome grounding. Single texts pass
    fields=[text], full=text (v2.1 as the special case).
    """
    meta, V, P = load_anchors()
    gates = meta["gates"]
    cal = meta["calibration"]
    z_hi = float(cal["z_hi"])
    z_lo = float(cal["z_lo"])
    temp = float((CFG.get("cards") or {}).get("soft_temperature", 1.0))
    novs = np.array([float(np.clip((z_hi - st["bestmin"]) / (z_hi - z_lo),
                                   0.0, 1.0)) for st in meta["mechs"]])

    def z_of(texts):
        Q = np.asarray(embed(texts), dtype=np.float64)
        cos_true = Q @ V.T                                # (n, C)
        pb = np.einsum("cbd,qd->qcb", P, Q)               # (n, C, B)
        return (cos_true - pb.mean(axis=2)) / (pb.std(axis=2) + 1e-12)

    field_texts = [t for it in items for t in it["fields"]]
    Zf = z_of(field_texts)                                # (F, C)
    Zg = z_of([it["full"] for it in items])               # (n, C)

    rows = []
    off = 0
    for qi, it in enumerate(items):
        k = len(it["fields"])
        zf = Zf[off:off + k]                              # (k, C)
        off += k
        zid = zf.max(axis=0)                              # (C,) identification z
        zmech = zid[1:]
        order = np.argsort(-zmech, kind="stable")
        mi = int(order[0]) + 1                            # card index of m*
        m2 = int(order[1]) + 1
        z_max = float(zid[mi])
        z_out = float(Zg[qi, 0])
        e = np.exp((zmech - zmech.max()) / temp)
        p = e / e.sum()
        st = meta["mechs"][mi - 1]
        bestmin = float(st["bestmin"])
        novelty_hard = float(novs[mi - 1])
        novelty = float((p * novs).sum())
        verdict = _novelty_verdict(z_max, z_out, bestmin, int(st["top_mass"]),
                                   novelty_hard, cal, gates)
        rows.append({
            "mechanism": st["concept"],
            "mechanism_display": st["display_name"],
            "mechanism_2": meta["mechs"][m2 - 1]["concept"],
            "p_mech": float(p[mi - 1]),
            "z_mech": z_max,
            "z_mech_margin": float(zid[mi] - zid[m2]),
            "z_outcome": z_out,
            "top_mass_mech": int(st["top_mass"]),
            "bestmin": bestmin,
            "novelty": novelty,
            "novelty_hard": novelty_hard,
            "verdict": verdict,
            "nearest_works": st["nearest_works"][:3],
            "z_profile": {meta["mechs"][j]["concept"]: float(zid[j + 1])
                          for j in range(len(meta["mechs"]))},
        })
    return rows


def novelty_score_texts(texts: list[str]) -> list[dict]:
    """Score single texts (one field): v2.1-style items under the v2.2 rule."""
    return novelty_score_items([{"fields": [t], "full": t} for t in texts])''')

# ------------------------------------------- D: cmd_score_novelty print + tag
rep(r'''        print(f"  {r['idea_id']}  mech={r['mechanism']} z_mech={r['z_mech']:.2f} "
              f"z_out={r['z_outcome']:.2f} bestmin={r['bestmin']:.2f} "
              f"novelty={r['novelty']:.4f}  {r['verdict']}  "
              f"nearest: {r['nearest_works'][0]['paper'] if r['nearest_works'] else '-'}")''',
    r'''        print(f"  {r['idea_id']}  mech={r['mechanism']} z_mech={r['z_mech']:.2f} "
              f"z_out={r['z_outcome']:.2f} bestmin={r['bestmin']:.2f} "
              f"novelty={r['novelty']:.4f} (hard {r['novelty_hard']:.4f})  "
              f"{r['verdict']}  "
              f"nearest: {r['nearest_works'][0]['paper'] if r['nearest_works'] else '-'}")''')

rep(r'''            json.dump({"embedder": embedder_tag(),
                       "ref_source": CFG.get("ref_source"),
                       "method": "combination-novelty-v2.1",''',
    r'''            json.dump({"embedder": embedder_tag(),
                       "ref_source": CFG.get("ref_source"),
                       "method": "combination-novelty-v2.2",''')

# --------------------------------------------- E: cmd_score_ideas_novelty items
rep(r'''    prep = []
    for row in rows_in:
        full = " | ".join((row[c] or "").strip() for c in IDEA_TEXT_COLUMNS)
        mech_only = (row.get("mechanism") or "").strip()
        prep.append({
            "idea_id": row[IDEA_ID_COLUMN],
            "text": full,
            "mech_only": mech_only,
            "idea": full[:120],
            "n_chars": len(full),
            "predicted_direction": (row.get("predicted_direction") or "").strip().lower(),
            "intended_quality": row.get("intended_quality", ""),
        })
    print(f"[score-ideas-novelty] scoring {len(prep)} ideas "
          f"(text = {' + '.join(IDEA_TEXT_COLUMNS)}, full length) "
          f"+ mechanism-only re-score")

    texts = [p["text"] for p in prep] + [p["mech_only"] for p in prep]
    scored = novelty_score_texts(texts)
    full_rows = scored[:len(prep)]
    mech_rows = scored[len(prep):]''',
    r'''    prep = []
    for row in rows_in:
        full = " | ".join((row[c] or "").strip() for c in IDEA_TEXT_COLUMNS)
        fields = [(row[c] or "").strip() for c in IDEA_TEXT_COLUMNS
                  if (row[c] or "").strip()]
        mech_only = (row.get("mechanism") or "").strip()
        prep.append({
            "idea_id": row[IDEA_ID_COLUMN],
            "text": full,
            "fields": fields,
            "mech_only": mech_only,
            "idea": full[:120],
            "n_chars": len(full),
            "predicted_direction": (row.get("predicted_direction") or "").strip().lower(),
            "intended_quality": row.get("intended_quality", ""),
        })
    print(f"[score-ideas-novelty] scoring {len(prep)} ideas "
          f"(fields = {' + '.join(IDEA_TEXT_COLUMNS)}; identification = "
          f"per-card max over fields; full text for the outcome) "
          f"+ mechanism-only re-score")

    items = ([{"fields": p["fields"], "full": p["text"]} for p in prep]
             + [{"fields": [p["mech_only"]], "full": p["mech_only"]}
                for p in prep])
    scored = novelty_score_items(items)
    full_rows = scored[:len(prep)]
    mech_rows = scored[len(prep):]''')

# ------------------------------------------------------ F: per-idea print line
rep(r'''        print(f"  {r['idea_id']}  mech={r['mechanism']} "
              f"z_mech={r['z_mech']:.2f} z_out={r['z_outcome']:.2f} "
              f"bestmin={r['bestmin']:.2f} novelty={r['novelty']:.4f}  "
              f"{r['verdict']}  "
              f"dir_ok={r['direction_ok']} mech_only={r['mech_only_mechanism']}"
              f"({r['mech_only_match']})")''',
    r'''        print(f"  {r['idea_id']}  mech={r['mechanism']} "
              f"z_mech={r['z_mech']:.2f} (p={r['p_mech']:.2f}) "
              f"z_out={r['z_outcome']:.2f} "
              f"bestmin={r['bestmin']:.2f} novelty={r['novelty']:.4f} "
              f"(hard {r['novelty_hard']:.4f})  {r['verdict']}  "
              f"dir_ok={r['direction_ok']} mech_only={r['mech_only_mechanism']}"
              f"({r['mech_only_match']})")''')

# ------------------------------------------------------- G: CSV cols + writerow
rep(r'''    cols = ["idea_id", "idea", "mechanism", "z_mech", "z_mech_margin", "z_outcome",
            "top_mass_mech", "bestmin", "novelty",
            "verdict", "direction_ok", "mech_only_mechanism", "mech_only_match",
            "intended_quality", "nearest_combination_works"]''',
    r'''    cols = ["idea_id", "idea", "mechanism", "mechanism_2", "p_mech", "z_mech",
            "z_mech_margin", "z_outcome", "top_mass_mech", "bestmin",
            "novelty", "novelty_hard",
            "verdict", "direction_ok", "mech_only_mechanism", "mech_only_match",
            "intended_quality", "nearest_combination_works"]''')

rep(r'''        f.write("# method=combination-novelty v2.1 (concept cards; see AGENTS.md)\n")''',
    r'''        f.write("# method=combination-novelty v2.2 (concept cards; field-wise "
                "identification + soft assignment; see AGENTS.md)\n")''')

rep(r'''        for r in results:
            nw = " ; ".join(f"{n['paper']}({n['min_t']:.1f})"
                            for n in r["nearest_works"])
            w.writerow([r["idea_id"], r["idea"], r["mechanism"],
                        fmt(r["z_mech"]), fmt(r["z_mech_margin"]), fmt(r["z_outcome"]),
                        r["top_mass_mech"], fmt(r["bestmin"]), fmt(r["novelty"]),
                        r["verdict"], r["direction_ok"], r["mech_only_mechanism"],
                        r["mech_only_match"], r["intended_quality"], nw])''',
    r'''        for r in results:
            nw = " ; ".join(f"{n['paper']}({n['min_t']:.1f})"
                            for n in r["nearest_works"])
            w.writerow([r["idea_id"], r["idea"], r["mechanism"], r["mechanism_2"],
                        fmt(r["p_mech"]), fmt(r["z_mech"]), fmt(r["z_mech_margin"]),
                        fmt(r["z_outcome"]),
                        r["top_mass_mech"], fmt(r["bestmin"]), fmt(r["novelty"]),
                        fmt(r["novelty_hard"]),
                        r["verdict"], r["direction_ok"], r["mech_only_mechanism"],
                        r["mech_only_match"], r["intended_quality"], nw])''')

# ------------------------------------------------------------- H1: summary title
rep(r'''        "# Combination-novelty scoring — summary (method v2.1, concept cards)",''',
    r'''        "# Combination-novelty scoring — summary (method v2.2, concept cards)",''')

# -------------------------------------------------- H2: temp var + method bullets
rep(r'''    ranked = sorted(results, key=lambda r: (-r["novelty"], r["idea_id"]))
    g = meta["gates"]
    cal = meta["calibration"]''',
    r'''    ranked = sorted(results, key=lambda r: (-r["novelty"], r["idea_id"]))
    g = meta["gates"]
    cal = meta["calibration"]
    temp = float((cfg.get("cards") or {}).get("soft_temperature", 1.0))''')

rep(r'''        f"- novelty = clip((z_hi - bestmin(m*)) / (z_hi - z_lo), 0, 1), "
        f"calibrated by probes: z_hi = bestmin({cal['incremental_mech']}) = "
        f"{cal['z_hi']:.2f} (incremental probe), z_lo = bestmin({cal['bridge_mech']}) "
        f"= {cal['z_lo']:.2f} (bridge probe)",''',
    r'''        "- identification (v2.2): the four idea fields (title, intuition, "
        "mechanism, description) are embedded separately; a card's "
        "identification z = max over fields (late interaction)",
        f"- soft assignment (v2.2): p(m) = softmax(z_m/T), T = {temp:.3f} "
        "calibrated on the identification probes (mean p_top = probe top-1 "
        "accuracy; never on the test set); novelty (primary) = "
        "sum_m p(m) * novelty_hard(m)",
        f"- novelty_hard(m) = clip((z_hi - bestmin(m)) / (z_hi - z_lo), 0, 1), "
        f"calibrated by probes: z_hi = bestmin({cal['incremental_mech']}) = "
        f"{cal['z_hi']:.2f} (incremental probe), z_lo = bestmin({cal['bridge_mech']}) "
        f"= {cal['z_lo']:.2f} (bridge probe)",''')

rep(r'''        f"- verdicts: OFF-MANIFOLD (z_mech<{g.get('z_mech_min', 2.0)}) -> "
        f"OFF-TOPIC (z_outcome<{g.get('z_outcome_min', 1.0)}) -> "
        f"INCREMENTAL (bestmin>=z_hi) -> "
        f"FOCUSED (top-mass<{g.get('focus_min_topmass', 500)}) -> "
        f"BRIDGING (novelty>={g.get('novelty_bridging', 0.5)}) -> MILD-BRIDGING",''',
    r'''        f"- verdicts (on the hard best-guess mechanism, novelty_hard for the "
        f"BRIDGING threshold): OFF-MANIFOLD (z_mech<{g.get('z_mech_min', 2.0)}) -> "
        f"OFF-TOPIC (z_outcome<{g.get('z_outcome_min', 1.0)}) -> "
        f"INCREMENTAL (bestmin>=z_hi) -> "
        f"FOCUSED (top-mass<{g.get('focus_min_topmass', 500)}) -> "
        f"BRIDGING (novelty_hard>={g.get('novelty_bridging', 0.5)}) -> MILD-BRIDGING",''')

# ------------------------------------------------------------- H4: probes listing
rep(r'''            lines.append(f"- {r['idea_id']}: mech={r['mechanism']} "
                         f"z_mech={r['z_mech']:.2f} z_out={r['z_outcome']:.2f} "
                         f"bestmin={r['bestmin']:.2f} novelty={r['novelty']:.4f} "
                         f"-> **{r['verdict']}**")''',
    r'''            lines.append(f"- {r['idea_id']}: mech={r['mechanism']} "
                         f"z_mech={r['z_mech']:.2f} z_out={r['z_outcome']:.2f} "
                         f"bestmin={r['bestmin']:.2f} "
                         f"novelty={r['novelty']:.4f} "
                         f"(hard {r.get('novelty_hard', r['novelty']):.4f}) "
                         f"-> **{r['verdict']}**")''')

# ------------------------------------------------------------ H5: ranking table
rep(r'''    lines += [
        "## Novelty ranking (descending)",
        "",
        "| # | idea_id | novelty | verdict | mechanism | z_mech | bestmin | top-mass | nearest combination work (min corpus-z) |",
        "|---|---------|---------|---------|-----------|--------|---------|----------|-----------------------------------------|",
    ]
    for i, r in enumerate(ranked, 1):
        nw = (f"{r['nearest_works'][0]['paper']} ({r['nearest_works'][0]['min_t']:.1f})"
              if r["nearest_works"] else "-")
        lines.append(
            f"| {i} | {r['idea_id']} | {fmt(r['novelty'])} | {r['verdict']} "
            f"| {r['mechanism']} | {fmt(r['z_mech'])} | {fmt(r['bestmin'])} "
            f"| {r['top_mass_mech']} | {nw} |")''',
    r'''    lines += [
        "## Novelty ranking (descending; primary = soft novelty)",
        "",
        "| # | idea_id | novelty | novelty_hard | verdict | mechanism | z_mech | p_mech | bestmin | top-mass | nearest combination work (min corpus-z) |",
        "|---|---------|---------|--------------|---------|-----------|--------|--------|---------|----------|-----------------------------------------|",
    ]
    for i, r in enumerate(ranked, 1):
        nw = (f"{r['nearest_works'][0]['paper']} ({r['nearest_works'][0]['min_t']:.1f})"
              if r["nearest_works"] else "-")
        lines.append(
            f"| {i} | {r['idea_id']} | {fmt(r['novelty'])} | {fmt(r['novelty_hard'])} "
            f"| {r['verdict']} "
            f"| {r['mechanism']} | {fmt(r['z_mech'])} | {fmt(r['p_mech'])} "
            f"| {fmt(r['bestmin'])} "
            f"| {r['top_mass_mech']} | {nw} |")''')

# --------------------------------------------------------- H6: validation block
rep(r'''    lines += ["", "## Validation against the test set's quality ladder", "",
              "External ground truth (`intended_quality`, 1-10; the set was written "
              "to rise from horrible to brilliant, with 4-7 'textbook / tested many "
              "times' and 8-10 'new'). Never a scoring input — `flaw` and "
              "`intended_quality` are excluded from every scored text.", ""]
    if len(q) >= 3:
        qs = [int(x[0]) for x in q]
        nov = [x[1]["novelty"] for x in q]
        rho = _spearman([float(x) for x in qs], nov)
        mid = [r["novelty"] for iq, r in q if 5 <= int(iq) <= 7]
        top = [r["novelty"] for iq, r in q if 8 <= int(iq) <= 10]
        lines.append(f"- Spearman(novelty, intended_quality) = {rho:.3f} (n={len(q)})")
        if mid and top:
            lines.append(f"- mean novelty, 'textbook/tested' ideas (intended 5-7): "
                         f"{sum(mid)/len(mid):.4f} (n={len(mid)})")
            lines.append(f"- mean novelty, 'new' ideas (intended 8-10): "
                         f"{sum(top)/len(top):.4f} (n={len(top)})")
            lines.append("- pass criterion: the 'new' band above the 'textbook' band"
                         + ("  **PASS**" if sum(top)/len(top) > sum(mid)/len(mid)
                            else "  **FAIL**"))
        matches = [r for r in results if r["mech_only_match"] == "yes"]''',
    r'''    lines += ["", "## Validation against the test set's quality ladder", "",
              "External ground truth (`intended_quality`, 1-10; the set was written "
              "to rise from horrible to brilliant, with 4-7 'textbook / tested many "
              "times' and 8-10 'new'). Never a scoring input — `flaw` and "
              "`intended_quality` are excluded from every scored text. "
              "v2.2 was designed after the v2.1 run on this same set: this is a "
              "RERUN, not a fresh blind validation (see AGENTS.md).", ""]
    if len(q) >= 3:
        for key, label in (("novelty", "soft (primary)"),
                           ("novelty_hard", "hard (v2.1 rule)")):
            qs = [int(x[0]) for x in q]
            nov = [x[1][key] for x in q]
            rho = _spearman([float(x) for x in qs], nov)
            mid = [r[key] for iq, r in q if 5 <= int(iq) <= 7]
            top = [r[key] for iq, r in q if 8 <= int(iq) <= 10]
            lines.append(f"- Spearman({label} novelty, intended_quality) = "
                         f"{rho:.3f} (n={len(q)})")
            if mid and top:
                lines.append(f"- mean {label} novelty, 'textbook/tested' ideas "
                             f"(intended 5-7): {sum(mid)/len(mid):.4f} (n={len(mid)})")
                lines.append(f"- mean {label} novelty, 'new' ideas (intended 8-10): "
                             f"{sum(top)/len(top):.4f} (n={len(top)})")
                lines.append(f"- pass criterion ({label}): the 'new' band above the "
                             f"'textbook' band"
                             + ("  **PASS**" if sum(top)/len(top) > sum(mid)/len(mid)
                                else "  **FAIL**"))
        matches = [r for r in results if r["mech_only_match"] == "yes"]''')

# -------------------------------------------------------------- H7: limitations
rep(r'''        "- The ladder's bottom ideas (1-4) fail on validity, not novelty; a pure "
        "novelty score is not expected to sink them (see the validity columns).",''',
    r'''        "- Soft assignment compresses novelty toward the catalog mean when the "
        "identification posterior is flat; the hard columns keep the v2.1 "
        "semantics visible.",
        "- v2.2 was designed after the v2.1 blind run on this same test set; "
        "these numbers are a rerun, not a fresh blind validation.",
        "- The ladder's bottom ideas (1-4) fail on validity, not novelty; a pure "
        "novelty score is not expected to sink them (see the validity columns).",''')

# ------------------------------------------------------------------ I: CLI help
rep(r'''    p_sn = sub.add_parser("score-novelty", help="score CSV texts with the "
                                                "combination-novelty method (v2.1)")''',
    r'''    p_sn = sub.add_parser("score-novelty", help="score CSV texts with the "
                                                "combination-novelty method (v2.2)")''')

rep(r'''    p_sin = sub.add_parser("score-ideas-novelty",
                           help="score the test set with method v2.1 and write reports")''',
    r'''    p_sin = sub.add_parser("score-ideas-novelty",
                           help="score the test set with method v2.2 and write reports")''')


src = open(PATH, encoding="utf-8").read()
for i, (old, new) in enumerate(PAIRS):
    n = src.count(old)
    assert n == 1, f"pair {i}: found {n} occurrences of {old[:70]!r}"
    src = src.replace(old, new)
open(PATH, "w", encoding="utf-8").write(src)
print(f"patched {len(PAIRS)} regions OK")
