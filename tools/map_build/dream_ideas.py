#!/usr/bin/env python3
"""From a dream to ideas, with the prompts of Zeus's own idea step (propose_mechanisms, then design_experiments), unchanged.

    python3 dream_ideas.py <map> <dream folder name> <zeus checkout> [--topic affective_polarization] [-n 8]

The dream writes the background those prompts ask for, literature_review.md (what is over-studied, where results disagree, what
the reviews call open); this file can also be given to generate_ideas() as it is. No model writes it: it is put together from
dream.json, conclusions.json and gaps.json. Ideas go to <map>/ideas/<dream folder name>/: ideas.csv (I01, I02, ...) and IDEAS.md. They are
ideas, not evidence. The dream's own folder is never changed.
"""
import argparse, csv, json, re, sys
from collections import Counter
from pathlib import Path

import derive_structure as DS
import lit_search as LS

ap = argparse.ArgumentParser(); ap.add_argument("map"); ap.add_argument("dream"); ap.add_argument("zeus")
ap.add_argument("--topic", default="affective_polarization"); ap.add_argument("-n", type=int, default=8); a = ap.parse_args()
M = Path(a.map); D = json.loads((M / "dreams" / a.dream / "dream.json").read_text(encoding="utf-8")); OUT = M / "ideas" / a.dream; OUT.mkdir(parents=True, exist_ok=True)
E = {r["ref"]: r for r in json.loads((M / "evidence.json").read_text(encoding="utf-8"))["evidence"]}
sys.path.insert(0, str(Path(a.zeus) / "python" / "src"))
from zeus.config import fill, load_study, read_prompt, study_block  # noqa: E402

try:
    from zeus.map_search import search
except ImportError:
    from map_search import search

name = lambda t: re.sub(r"\[?\b(E\d+)\b\]?", lambda m: E[m.group(1)]["short"] if m.group(1) in E else m.group(0), str(t or ""))      # noqa: E731


def background():
    by = {}
    for r, i in D["kind_of"].items():
        by.setdefault(i, []).append(E[r])
    L = ["## Already studied: do not simply repeat or combine these\n"]
    for i in sorted(by, key=lambda i: -len(by[i])):
        c = Counter(r["direction"] for r in by[i])
        L.append(f"- {D['kinds'][i - 1]['kind']}: {len(by[i])} randomized studies ({c['reduces outcome']} lowered it, {c['null']} no effect, {c['increases outcome']} raised it).")
    L.append("\n## Puzzles: results that disagree\n")
    for i, o in D["disagreements"].items():
        for d in (o or {}).get("disagreements") or []:
            L.append(f"- {name(d.get('what'))} A guess why: {name(d.get('maybe_because'))}")
    L.append("\n## What the reviews call open\n")
    asked = ["why treatments that reduce dislike of political opponents work, fade or fail", "everyday causes of dislike of political opponents that are little studied"]
    L += list(dict.fromkeys(f"- {h['text']}" for q in asked for h in search(M, q, 9, ["gap"])))
    return "\n".join(L) + "\n"


def call(prompt, **v):
    sy, us = read_prompt(prompt, Path(a.zeus) / "prompts")
    o, model = DS.ask_obj(fill(sy, **v), f"Idea step: {prompt}\n\n" + fill(us, **v), "zeus_" + prompt, 40000)
    if not o:
        raise SystemExit(f"no usable reply to {prompt}")
    return o


bg = background(); (OUT / "literature_review.md").write_text(bg, encoding="utf-8")
st = load_study(Path(a.zeus) / "python" / "src" / "zeus" / "studies" / a.topic / "study.yaml"); lo, hi = st["treatment_words"]
V = dict(study_block=study_block(st), dv_name=st["dv_name"], goal=st["goal"], words=round((lo + hi) / 2), n=a.n, literature_review=bg)
first = call("propose_mechanisms", **V)
cand = [c for c in first["candidates"] if 0.01 <= float(c["typicality_prob"]) < 0.15]
full = {o["candidate_id"]: o for o in call("design_experiments", **V, result_propose_mechanisms=json.dumps({"candidates": cand}, ensure_ascii=False))["ideas"]}
rows = [dict(idea_id=f"I{n:02d}", round=0, model=LS.TEXT_MODEL, title=c["title"], mechanism=c["mechanism"], description=full[c["candidate_id"]]["description"],
             predicted_direction=full[c["candidate_id"]]["predicted_direction"], typicality_prob=c["typicality_prob"]) for n, c in enumerate((c for c in cand if c["candidate_id"] in full), 1)]
with open(OUT / "ideas.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, list(rows[0])); w.writeheader(); w.writerows(rows)
(OUT / "idea_audit.json").write_text(json.dumps(first, ensure_ascii=False, indent=1), encoding="utf-8")
T = ["# Ideas from the dream\n", "*Made with the prompts of the idea-generation step from the dream's [background text](literature_review.md). Ideas, not evidence; `idea_twins.py` checks whether they are new.*\n"]
for r in rows:
    near = search(M, f"{r['title']}. {r['mechanism']}", 3, ["study", "treatment"])
    T.append(f"## {r['idea_id']}. {r['title']}\n\n{r['mechanism']}\n\n" + re.sub(r"\s*(Plan:|Ideal outcome:)", r"\n\n**\1**", r["description"]).replace("Intuition:", "**Intuition:**", 1) +
             "\n\n**Closest in the map:** " + "; ".join(f"{h['cite']}" + (f" (https://doi.org/{h['doi']})" if h["doi"] else "") for h in near) + "\n")
(OUT / "IDEAS.md").write_text("\n".join(T), encoding="utf-8")
print("IDEAS", len(rows), "of", a.n, "| background", len(bg.split()), "words")
