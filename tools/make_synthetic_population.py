"""Make examples/population_synthetic_us.csv: a FAKE stand-in until the real census file is chosen.

Attributes are drawn independently from rough, rounded US-adult shares (no joint structure,
no raking). Do not use it for substantive results; replace it with the real census-based file.
"""
import random
from pathlib import Path

rng = random.Random(2025)
CATS = {
    "gender": {"male": 0.49, "female": 0.51},
    "race": {"White": 0.62, "Black": 0.12, "Hispanic": 0.17, "Asian": 0.06, "Other": 0.03},
    "education": {"high school or less": 0.38, "some college": 0.27, "bachelor's degree": 0.22,
                  "graduate degree": 0.13},
    "party": {"Democrat": 0.33, "Republican": 0.31, "Independent": 0.36},
    "region": {"Northeast": 0.17, "Midwest": 0.21, "South": 0.38, "West": 0.24},
}


def pick(d):
    return rng.choices(list(d), weights=list(d.values()))[0]


rows = []
for i in range(1, 5001):
    r = {"id": f"S{i:05d}", "gender": pick(CATS["gender"]), "age": rng.randint(18, 85),
         "race": pick(CATS["race"]), "education": pick(CATS["education"]),
         "income": int(round(rng.lognormvariate(11.0, 0.7), -3)),
         "party": pick(CATS["party"]), "region": pick(CATS["region"]),
         "weight": round(rng.uniform(0.5, 1.5), 3)}
    rows.append(r)
out = Path(__file__).resolve().parent.parent / "examples" / "population_synthetic_us.csv"
with open(out, "w", encoding="utf-8") as f:
    f.write(",".join(rows[0]) + "\n")
    for r in rows:
        f.write(",".join(str(v) for v in r.values()) + "\n")
print(f"wrote {out} ({len(rows)} rows)")
