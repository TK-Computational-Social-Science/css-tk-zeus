"""Canonical v2.1 scoring from ideas_review, preserved in the v2.2 reverse patch."""
import numpy as np


def _novelty_verdict(z_mech: float, z_out: float, bestmin: float,
                     top_mass: int, novelty: float, cal: dict,
                     gates: dict) -> str:
    if z_mech < gates.get("z_mech_min", 2.0):
        return "OFF-MANIFOLD"
    if z_out < gates.get("z_outcome_min", 1.0):
        return "OFF-TOPIC"
    if bestmin >= float(cal.get("z_hi", 1e9)):
        return "INCREMENTAL"
    if top_mass < gates.get("focus_min_topmass", 500):
        return "FOCUSED"
    if novelty >= gates.get("novelty_bridging", 0.5):
        return "BRIDGING"
    return "MILD-BRIDGING"


def score_texts(texts, embed, meta, V, P):
    """Score texts with the combination-novelty method. All numbers here."""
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
    return rows
