"""Evidence from a memory map for the idea steps (step 1 and step 2b).

    evidence = evidence_for_run(run, "memory_maps")      # the papers closest to the study, as text for the prompt
    generate_ideas(run, ["tk-glm"], evidence=evidence)   # the generator reads them and cites them as [E12]
    link_idea_evidence(run)                              # idea_evidence.csv: which idea rests on which paper

run_zeus(..., memory_map="memory_maps") does the three for you. Without a memory map nothing changes: the idea
prompt is the same text as before, and no file is added to the run.

Files in the run folder:
  idea_evidence_shown.csv   the papers that were shown to the generator: ref, short, year, design, finding, effect,
                            left_open, cite (the full reference with its link), doi, score, map
  idea_evidence.csv         one row per paper named by an idea: idea_id, ref, known (the paper was among those
                            shown), short, cite, doi. A number that was not shown is kept with known = False:
                            the generator made it up, and a reader should know.
"""
from __future__ import annotations

import re
import warnings
from pathlib import Path

import pandas as pd

from .memory_map import find_evidence, which_map

SHOWN = ["ref", "short", "year", "design", "finding", "effect", "left_open", "cite", "doi", "score", "map"]
LINKED = ["idea_id", "ref", "known", "short", "cite", "doi"]
_REF = re.compile(r"\[\s*(E\d+(?:\s*[;,]\s*E\d+)*)\s*\]")


def named_refs(text: str) -> list[str]:
    """The paper numbers a text names in square brackets, once each, in order of first mention.
    One bracket may hold several: [E12] and [E12; E36] are both read."""
    found = [ref for group in _REF.findall(str(text)) for ref in re.findall(r"E\d+", group)]
    return list(dict.fromkeys(found))


def _cut(text, n: int) -> str:
    text = " ".join(str(text or "").split())
    if text in ("None", "nan"):
        return ""
    return text if len(text) <= n else text[:n].rsplit(" ", 1)[0] + " ..."


def evidence_table(memory_map, study, max_rows: int = 30) -> pd.DataFrame:
    """The papers of a memory map closest to a study, best first. `memory_map` is one map or a folder of maps
    (then the map that covers the study is taken). An empty table when no map covers the study."""
    where = which_map(memory_map, study=study)
    if where.get("covered") == "not covered":                # papers of another topic would mislead the generator
        return pd.DataFrame(columns=SHOWN)
    rows = find_evidence(where["path"], study=study, max_rows=max_rows)
    out = pd.DataFrame({"ref": rows["ref"], "short": rows["short"], "year": rows["year"], "design": rows["design"],
                        "finding": rows["finding"], "effect": rows["effect"], "left_open": rows["limitation_or_gap"],
                        "cite": rows["cite"], "doi": rows["doi"], "score": rows["score"]})
    out["map"] = where["map"]
    return out[SHOWN].reset_index(drop=True)


def evidence_block(table: pd.DataFrame) -> str:
    """The table as text for a prompt: one line per paper, with its number in square brackets."""
    lines = []
    for r in table.to_dict("records"):
        line = f"[{r['ref']}] {r['short']}, {_cut(r['design'], 40) or 'study'}. Finding: {_cut(r['finding'], 320)}"
        if _cut(r["effect"], 10):
            line += f" Effect: {_cut(r['effect'], 170)}"
        if _cut(r["left_open"], 10):
            line += f" Left open: {_cut(r['left_open'], 170)}"
        lines.append(line)
    return "\n".join(lines)


def evidence_for_run(run, memory_map, max_rows: int = 30) -> str | None:
    """The evidence block for the idea steps of a run, and idea_evidence_shown.csv in the run folder.
    None (and a warning) when no map covers the study: the idea steps then run as without a map."""
    table = evidence_table(memory_map, run.study, max_rows)
    if not len(table):
        warnings.warn(f"no memory map in {memory_map} covers this study: ideas are generated without evidence")
        return None
    run.write("idea_evidence_shown.csv", table)
    return evidence_block(table)


def link_idea_evidence(run) -> pd.DataFrame:
    """Which idea names which paper: reads the numbers in square brackets from the ideas of the run and writes
    idea_evidence.csv. A number that was not among the papers shown is kept, with known = False."""
    shown = run.read("idea_evidence_shown.csv")
    ideas = run.read("ideas.csv")
    by_ref = {r["ref"]: r for r in shown.to_dict("records")} if len(shown) else {}
    rows = []
    for idea in ideas.to_dict("records"):
        text = " ".join(str(idea.get(k) or "") for k in ("intuition", "mechanism", "description"))
        for ref in named_refs(text):
            s = by_ref.get(ref)
            rows.append({"idea_id": idea["idea_id"], "ref": ref, "known": s is not None,
                         "short": s["short"] if s else "", "cite": s["cite"] if s else "", "doi": s["doi"] if s else ""})
    table = pd.DataFrame(rows, columns=LINKED)
    run.write("idea_evidence.csv", table)
    made_up = table[~table["known"].astype(bool)] if len(table) else table
    if len(made_up):
        warnings.warn(f"{len(made_up)} paper number(s) named by ideas were not among the papers shown: "
                      f"{sorted(set(made_up['ref']))} (known = False in idea_evidence.csv)")
    return table
