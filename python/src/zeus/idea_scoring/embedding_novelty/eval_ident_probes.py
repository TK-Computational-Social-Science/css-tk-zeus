#!/usr/bin/env python3
"""Identification-probe gate + soft-assignment temperature calibration (v2.2).

The probe set (probes/identification_probes.csv) holds idea-like paragraphs
written BLIND from the mechanism card definitions — two per mechanism card,
labeled with the card they were written for. They never copy card example
sentences and never echo the test set's ideas.

This script:
  1. scores every probe with the v2.2 field-wise identification
     (novelty_score_items) — exactly the pipeline the ideas go through;
  2. GATES: top-1 identification accuracy must be >=
     novelty.json:cards.ident_probe_min_accuracy. If it fails, the mechanism
     CARDS are the lever (rewrite the confused card), never the thresholds;
  3. CALIBRATES the soft-assignment temperature T by bisection so that the
     mean softmax probability of the top mechanism equals the measured
     accuracy (posterior confidence should match realized accuracy). T is
     REPORTED in reports/identification_probes.json; it is adopted into
     novelty.json:cards.soft_temperature only manually, as part of accepting
     a PASSING gate — it is never fitted on the test set.

Writes reports/identification_probes.json. Deterministic (pinned threads,
fixed order, no timestamps).
"""
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from score_ideas import (IDEA_TEXT_COLUMNS, REP_DIR, embedder_tag,  # noqa: E402
                         load_cfg, novelty_score_items)

PROBES = os.path.join(HERE, "probes", "identification_probes.csv")


def mean_p_top(Z, temp: float) -> float:
    tot = 0.0
    for z in Z:
        e = np.exp((z - z.max()) / temp)
        p = e / e.sum()
        tot += float(p.max())
    return tot / len(Z)


def calibrate_T(Z, acc: float) -> float:
    """Bisect T in [0.02, 2.0] so that mean p_top == acc (decreasing in T)."""
    if acc >= 0.999:
        return 0.05                      # perfect accuracy -> near-hard
    lo, hi = 0.02, 2.0
    for _ in range(80):
        mid = (lo + hi) / 2
        if mean_p_top(Z, mid) > acc:
            lo = mid
        else:
            hi = mid
    return round((lo + hi) / 2, 4)


def main() -> int:
    cfg = load_cfg()
    ccfg = cfg.get("cards") or {}
    gate = float(ccfg.get("ident_probe_min_accuracy", 0.8))
    with open(PROBES, newline="", encoding="utf-8") as f:
        rows_in = list(csv.DictReader(f))

    items, expected, ids = [], [], []
    for r in rows_in:
        fields = [(r[c] or "").strip() for c in IDEA_TEXT_COLUMNS
                  if (r[c] or "").strip()]
        full = " | ".join((r[c] or "").strip() for c in IDEA_TEXT_COLUMNS)
        items.append({"fields": fields, "full": full})
        expected.append(r["expected_mechanism"].strip())
        ids.append(r["probe_id"])

    rows = novelty_score_items(items)
    correct = [r["mechanism"] == e for r, e in zip(rows, expected)]
    acc = float(np.mean(correct))
    Z = [np.array(list(r["z_profile"].values())) for r in rows]
    t_cal = calibrate_T(Z, acc)

    print(f"[ident-probes] {len(rows)} probes, top-1 accuracy {acc:.3f} "
          f"(gate >= {gate:.2f})")
    for pid, r, e, ok in zip(ids, rows, expected, correct):
        if not ok:
            print(f"  MISS {pid}: expected {e}, got {r['mechanism']} "
                  f"(z={r['z_mech']:.2f}, margin={r['z_mech_margin']:.2f})")
    print(f"[ident-probes] calibrated soft temperature T = {t_cal:.4f} "
          f"(mean p_top at T = {mean_p_top(Z, t_cal):.3f}, accuracy {acc:.3f})")

    payload = {
        "embedder": embedder_tag(),
        "method": "identification-probes-v2.2",
        "n_probes": len(rows),
        "accuracy": acc,
        "gate": gate,
        "gate_pass": bool(acc >= gate),
        "soft_temperature": t_cal,
        "rows": [
            {"probe_id": pid, "expected": e, "mechanism": r["mechanism"],
             "correct": ok, "z_mech": r["z_mech"],
             "z_mech_margin": r["z_mech_margin"], "p_mech": r["p_mech"]}
            for pid, r, e, ok in zip(ids, rows, expected, correct)
        ],
    }
    os.makedirs(REP_DIR, exist_ok=True)
    out = os.path.join(REP_DIR, "identification_probes.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"[ident-probes] wrote {out}")
    return 0 if acc >= gate else 1


if __name__ == "__main__":
    raise SystemExit(main())
