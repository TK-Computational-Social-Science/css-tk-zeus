#!/usr/bin/env python3
"""Read-only diagnostic on the identification probes (never the test set):

Which text field(s) carry the mechanism signal, and is max-over-fields the
right aggregator? Computes the placebo-z matrix once for every field of every
probe, then scores identification variants:

  single fields : title / intuition / mechanism / description / full text
  aggregators   : max or mean over field subsets (all 4, and no-title)

Prints top-1 accuracy + the attractor cards for each variant.
"""
import csv
import os
import sys

import numpy as np

HERE = "/home/bvaradi/heckathon/css-tk-zeus/python/src/zeus/idea_scoring"
sys.path.insert(0, HERE)
from score_ideas import IDEA_TEXT_COLUMNS, embed, load_anchors  # noqa: E402

meta, V, P = load_anchors()
concepts = [m["concept"] for m in meta["mechs"]]

with open(os.path.join(HERE, "probes", "identification_probes.csv"),
          newline="", encoding="utf-8") as f:
    rows_in = list(csv.DictReader(f))
expected = [r["expected_mechanism"].strip() for r in rows_in]


def z_of(texts):
    Q = np.asarray(embed(texts), dtype=np.float64)
    cos_true = Q @ V.T
    pb = np.einsum("cbd,qd->qcb", P, Q)
    return (cos_true - pb.mean(axis=2)) / (pb.std(axis=2) + 1e-12)


n = len(rows_in)
fields = [[(r[c] or "").strip() for c in IDEA_TEXT_COLUMNS] for r in rows_in]
fulls = [" | ".join(f_) for f_ in fields]

# z per field: list of (n, C) matrices in IDEA_TEXT_COLUMNS order
Zf = [z_of([f_[j] for f_ in fields]) for j in range(len(IDEA_TEXT_COLUMNS))]
Zfull = z_of(fulls)
mech_names = ["title", "intuition", "mechanism", "description"]


def accuracy(zmat):
    got = [concepts[int(np.argmax(zmat[i, 1:]))] for i in range(n)]
    ok = [g == e for g, e in zip(got, expected)]
    return float(np.mean(ok)), got


def report(name, zmat):
    acc, got = accuracy(zmat)
    attractors = {}
    for g, e, ok in zip(got, expected, [g == e for g, e in zip(got, expected)]):
        if not ok:
            attractors[g] = attractors.get(g, 0) + 1
    att = " ".join(f"{k}x{v}" for k, v in sorted(attractors.items(),
                                                 key=lambda x: -x[1]))
    mean_top = float(np.mean(zmat.max(axis=1)))
    print(f"{name:34s} acc={acc:.3f}  mean_top_z={mean_top:.2f}  "
          f"attractors: {att}")


for j, nm in enumerate(mech_names):
    report(f"single field: {nm}", Zf[j])
report("single: full text (v2.1)", Zfull)

Zstack = np.stack(Zf, axis=0)                     # (4, n, C)
report("max over all 4 fields (v2.2)", Zstack.max(axis=0))
report("mean over all 4 fields", Zstack.mean(axis=0))
no_title = Zstack[1:]                             # intuition, mechanism, description
report("max over intuition+mech+descr", no_title.max(axis=0))
report("mean over intuition+mech+descr", no_title.mean(axis=0))
report("max over intuition+mechanism", Zstack[1:3].max(axis=0))
report("mean over intuition+mechanism", Zstack[1:3].mean(axis=0))
report("max over mechanism+descr", Zstack[2:4].max(axis=0))
report("mean over mechanism+descr", Zstack[2:4].mean(axis=0))
report("mean over mech+descr+full", np.stack([Zstack[2], Zstack[3], Zfull])
       .mean(axis=0))
