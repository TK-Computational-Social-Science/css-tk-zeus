"""Idea grader: our trained idea model grades research ideas bad / ok / great (a separate module).

The grader is a classifier trained on the ideas of published papers, written in the Zeus format
(intuition, mechanism, design), to say how well cited the paper behind an idea became: bad, ok or
great. It is served by our own scorer service (see zeus/served_scorer.py); this module sends the
ideas there and returns one row per idea.

    grade_ideas("runs/my_run/ideas.csv")                       # a table of ideas, a list, or one idea
    grade_ideas(ideas, memory_map="memory_maps", study="study.yaml", remember=True)

With a memory map, each idea also gets the closest papers of the map and the earlier ideas that
resemble it, and with remember=True the graded ideas are written into the map as notes, so that
later runs know what was tried and how it was graded (bad ideas included).

No step calls this module on its own: run_zeus(..., idea_grader="tk-idea-grader") grades the ideas of
steps 1 and 2b (grade_run_ideas) and lets the grades count in their order (rank_with_grades); without
that option nothing changes. From the command line:
    python -m zeus.idea_grader ideas.csv [--model tk-idea-grader] [--map memory_maps] [--study study.yaml]
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import pandas as pd

from .served_scorer import score_texts

CLASSES = ["bad", "ok", "great"]
COLUMNS = ["idea_id", "title", "status", "grade", "label", "expected_grade", "p_bad", "p_ok", "p_great",
           "complete", "closest", "earlier", "scorer", "error", "call_id"]
_PARTS = (("Intuition", ("intuition",)), ("Mechanism", ("mechanism",)), ("Design", ("design", "description")))


def _txt(x) -> str:
    """Any field of a row or a study as text; nothing and NaN are empty."""
    if x is None or (isinstance(x, float) and x != x):
        return ""
    if isinstance(x, (list, tuple)):
        return " ".join(_txt(v) for v in x)
    return str(x)


def idea_text(idea) -> tuple[str, bool]:
    """An idea in the format the grader was trained on ("Intuition: ... Mechanism: ... Design: ..."),
    and whether all three parts were there. A plain text is taken as it is."""
    if not isinstance(idea, dict):
        text = _txt(idea).strip()
        return text, all(re.search(rf"(?im)^{label}:", text) for label, _ in _PARTS)
    lines = []
    for label, keys in _PARTS:
        value = next((_txt(idea.get(k)).strip() for k in keys if _txt(idea.get(k)).strip()), "")
        if value:
            lines.append(f"{label}: {value}")
    return "\n".join(lines), len(lines) == len(_PARTS)


def _ideas(ideas) -> list:
    if isinstance(ideas, pd.DataFrame):
        return ideas.to_dict("records")
    if isinstance(ideas, (str, Path)) and str(ideas).endswith(".csv"):
        return pd.read_csv(ideas).to_dict("records")
    if isinstance(ideas, (dict, str)):
        return [ideas]
    return list(ideas)


def grade_ideas(ideas, model: str = "tk-idea-grader", study=None, memory_map=None, remember: bool = False,
                max_rows: int = 3, out_dir=None, models=None, env_file=".env", run=None) -> pd.DataFrame:
    """Grade ideas with our idea grader. One row per idea.

    ideas       a table of ideas (ideas.csv of a run, or its path), a list of ideas, or one idea.
                An idea is a row with intuition, mechanism and design (description counts as
                design), or a text
    model       the grader's name in models.yaml; "mock" gives made-up grades offline
    study       the study the ideas belong to (a study file or dict), for the memory map
    memory_map  a map or a folder of maps: adds the closest papers and the earlier ideas alike
    remember    write the graded ideas into that map as notes of kind "idea"
    out_dir     where to write idea_grades.csv and calls.jsonl
    run         a Zeus run: the calls are logged in its calls.jsonl (see grade_run_ideas)

    Columns: idea_id, title, status (ok / failed), grade (0 bad, 1 ok, 2 great), label,
    expected_grade (P(ok) + 2 P(great), 0 to 2), p_bad, p_ok, p_great, complete (the idea had all
    three parts: a grade of an incomplete idea is less reliable), closest (papers of the map),
    earlier (notes of earlier ideas alike), scorer, error, call_id (the call in calls.jsonl).
    A failed call is never guessed."""
    items = _ideas(ideas)
    if not items:
        raise ValueError("no ideas to grade")
    rows = []
    for n, idea in enumerate(items, 1):
        text, complete = idea_text(idea)
        d = idea if isinstance(idea, dict) else {}
        if not text:
            raise ValueError(f"idea {n} has no text (give intuition, mechanism and design)")
        rows.append({"idea_id": _txt(d.get("idea_id") or d.get("id")).strip() or f"I{n}",
                     "title": _txt(d.get("title")).strip() or text.split("\n")[0][:80], "text": text,
                     "complete": complete, "closest": "", "earlier": ""})
    where = None
    if memory_map is not None:                   # zeus.memory_map comes from the branch Gena_memory_maps
        from .memory_map import find_evidence, recall, remember as remember_note, which_map
        where = which_map(memory_map, study=study, idea="\n".join(r["text"] for r in rows))["path"]
        for r in rows:                           # before anything is remembered: what was there already
            r["closest"] = " ".join(find_evidence(where, study=study, idea=r["text"], max_rows=max_rows)["ref"])
            r["earlier"] = " ".join(recall(where, r["text"], kind="idea", max_rows=max_rows)["id"])
    scores = score_texts(model, [r["text"] for r in rows], "idea_grade", CLASSES, out_dir, models, env_file, run)
    for r, s in zip(rows, scores):
        p = s["p"]
        if p is not None and len(p) != len(CLASSES):
            s = {"p": None, "scorer": s["scorer"], "call_id": s.get("call_id"),
                 "error": f"the scorer returned {len(p)} classes, not bad / ok / great"}
            p = None
        r["call_id"] = s.get("call_id")
        if p is None:
            r.update(status="failed", grade=None, label=None, expected_grade=None, p_bad=None, p_ok=None,
                     p_great=None, scorer=s["scorer"], error=s["error"])
            continue
        grade = max(range(len(p)), key=lambda i: p[i])
        r.update(status="ok", grade=grade, label=CLASSES[grade], expected_grade=round(p[1] + 2 * p[2], 4),
                 p_bad=p[0], p_ok=p[1], p_great=p[2], scorer=s["scorer"], error=None)
    if remember and where is None:
        raise ValueError("remember=True needs a memory_map to write to")
    if remember:
        study_id = _study_id(study)
        for r in rows:
            if r["status"] == "ok":
                remember_note(where, "idea", r["text"], source="idea_grader", idea_id=r["idea_id"], title=r["title"],
                              study_id=study_id, grade=r["grade"], label=r["label"],
                              expected_grade=r["expected_grade"], scorer=r["scorer"], refs=r["closest"].split())
    table = pd.DataFrame(rows, columns=COLUMNS)
    table["grade"] = table["grade"].astype("Int64")
    if out_dir:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        table.to_csv(Path(out_dir) / "idea_grades.csv", index=False)
    return table


def run_design(study: dict, description) -> str:
    """The design of an idea of a run, in the terms the grader was trained on. Its training designs
    name the manipulation, the control group and the outcome measure. An idea of a run describes
    only its text; the rest is the same for every idea and is known from the study: a survey
    experiment, a short text, a control group that reads nothing, the outcome question."""
    lo, hi = study.get("treatment_words") or (80, 120)
    text = _txt(description).strip().rstrip(".").strip()
    return (f"A survey experiment. The treatment group reads a short text of about {round((lo + hi) / 2)} words"
            + (f": {text}. " if text else ". ") + "The control group reads nothing. "
            f"The outcome is {_txt(study.get('dv_name')).strip().lower()}, measured with the question: "
            f"{_txt(study.get('survey_question')).strip()}")


_LABELS = re.compile(r"(?i)\b(intuition|plan|ideal outcome)\s*:")


def split_description(description) -> tuple[str, str]:
    """(intuition, plan) of an idea's description. The idea prompts of this repository ask for a
    description in three labelled parts, "Intuition: ... Plan: ... Ideal outcome: ...", and ideas.csv
    has no column of its own for the intuition. The grader reads the intuition as its own part and
    the plan (what the short text conveys) as the design. A description without the labels is all
    plan and has no intuition."""
    text = _txt(description).strip()
    marks = list(_LABELS.finditer(text))
    if not marks:
        return "", text
    parts = {m.group(1).lower(): text[m.end():(marks[i + 1].start() if i + 1 < len(marks) else len(text))].strip()
             for i, m in reversed(list(enumerate(marks)))}             # the first of a repeated label wins
    plan = parts.get("plan") or text[:marks[0].start()].strip()
    return parts.get("intuition", ""), plan


def grade_run_ideas(run, model: str = "tk-idea-grader", memory_map=None, remember: bool = False,
                    max_rows: int = 3) -> pd.DataFrame:
    """The idea grader as a step on a run folder. Reads ideas.csv, grades the ideas that have no
    readable grade yet (after step 1 all of them, after step 2b the new ones) and writes
    idea_grades.csv: one row per idea, the columns of grade_ideas(). The grader reads each idea as
    intuition, mechanism and design: the intuition and the plan come from the labelled description
    (split_description; an `intuition` column wins), and the design is the plan written out in full
    (run_design). The calls are
    logged in the run's calls.jsonl. If the scorer cannot be reached the ideas get status "failed"
    and the run goes on. rank_with_grades() then lets the grades count in the order of the ideas."""
    ideas = run.read("ideas.csv")
    if not len(ideas):
        raise RuntimeError("no ideas.csv yet: run generate_ideas first")
    old = run.read("idea_grades.csv")
    done = set(old.loc[old["status"] == "ok", "idea_id"].astype(str)) if len(old) else set()
    new = ideas[~ideas["idea_id"].astype(str).isin(done)]
    if not len(new):
        return old
    rows = []
    for _, r in new.iterrows():
        intuition, plan = split_description(r["description"])
        intuition = _txt(r.get("intuition")).strip() or intuition
        rows.append({"idea_id": r["idea_id"], "title": r["title"], "intuition": intuition,
                     "mechanism": r["mechanism"], "design": run_design(run.study, plan)})
    table = grade_ideas(rows, model=model, study=run.study, memory_map=memory_map, remember=remember,
                        max_rows=max_rows, run=run)
    out = run.add("idea_grades.csv", table, key=["idea_id"])
    ok = table[table["status"] == "ok"]
    print(f"idea grader: {len(ok)} of {len(table)} ideas graded"
          + (f" (bad {int((ok['grade'] == 0).sum())}, ok {int((ok['grade'] == 1).sum())}, "
             f"great {int((ok['grade'] == 2).sum())})" if len(ok) else f": {table['error'].iloc[0]}"))
    return out


def rank_with_grades(run, weight: float = 0.5) -> pd.DataFrame:
    """Let the grades count in the order of idea_ranking.csv, which decides the ideas that go on.

    Whether an idea is accepted stays with the reviewers (their votes and their ethics flags), and
    accepted ideas stay ahead of rejected ones. Among the accepted ideas, and among the rejected
    ones, the order becomes the weighted mean of two positions: the reviewers' and the grader's
    (by expected grade, the higher the better). `weight` is the grader's share: 0.5 gives both the
    same say, 0 leaves the reviewers' order. Equal means keep the reviewers' order.

    The file gets three more columns: rank_reviewers (the rank the reviewers gave), grade and
    expected_grade. If any idea of the ranking has no readable grade, nothing is changed: a grade
    is never guessed, and half a ranking is not mixed with a whole one."""
    if not 0 <= weight <= 1:
        raise ValueError("weight is the grader's share of the order: between 0 and 1")
    ranking = run.read("idea_ranking.csv")
    if not len(ranking):
        raise RuntimeError("no idea_ranking.csv yet: run review_ideas first")
    grades = run.read("idea_grades.csv")
    ok = grades[grades["status"] == "ok"].set_index("idea_id") if len(grades) else pd.DataFrame()
    missing = [i for i in ranking["idea_id"] if i not in ok.index]
    if missing:
        print(f"ranking: {len(missing)} of {len(ranking)} ideas have no grade, so the order stays the reviewers'")
        return ranking
    r = ranking.copy()
    theirs = "rank_reviewers" if "rank_reviewers" in r.columns else "rank"      # called twice: still the reviewers' rank
    r = r.sort_values(theirs, kind="stable").reset_index(drop=True)
    r["rank_reviewers"] = r[theirs].astype(int)
    r["grade"] = [int(ok.loc[i, "grade"]) for i in r["idea_id"]]
    r["expected_grade"] = [float(ok.loc[i, "expected_grade"]) for i in r["idea_id"]]
    accepted = (r["status"] == "accepted")
    r["_reviewers"] = r.groupby(accepted)["rank_reviewers"].rank(method="first")
    r["_grader"] = r.groupby(accepted)["expected_grade"].rank(method="average", ascending=False)
    r["_both"] = (1 - weight) * r["_reviewers"] + weight * r["_grader"]
    r["_rejected"] = ~accepted
    r = r.sort_values(["_rejected", "_both", "_reviewers"], kind="stable").reset_index(drop=True)
    r["rank"] = range(1, len(r) + 1)
    moved = int((r["rank"] != r["rank_reviewers"]).sum())
    out = run.write("idea_ranking.csv", r.drop(columns=["_reviewers", "_grader", "_both", "_rejected"]))
    print(f"ranking: the grades count for {weight:.0%} of the order; {moved} of {len(r)} ideas changed place "
          f"-> idea_ranking.csv")
    return out


def _study_id(study) -> str:
    if study is None:
        return ""
    if isinstance(study, dict):
        return _txt(study.get("study_id") or study.get("dv_name"))
    import yaml
    with open(study, encoding="utf-8") as f:
        s = yaml.safe_load(f) or {}
    return _txt(s.get("study_id") or s.get("dv_name"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m zeus.idea_grader",
                                 description="Grade research ideas bad / ok / great with our idea grader.")
    ap.add_argument("ideas", help="a CSV of ideas (columns intuition, mechanism, design or description)")
    ap.add_argument("--model", default="tk-idea-grader", help='the grader in models.yaml, or "mock"')
    ap.add_argument("--study", help="the study file the ideas belong to")
    ap.add_argument("--map", help="a memory map or a folder of maps: adds the closest papers and earlier ideas")
    ap.add_argument("--remember", action="store_true", help="write the graded ideas into the map")
    ap.add_argument("--out", help="folder for idea_grades.csv")
    ap.add_argument("--models", help="a models.yaml other than the default")
    a = ap.parse_args(argv)
    table = grade_ideas(a.ideas, model=a.model, study=a.study, memory_map=a.map, remember=a.remember,
                        out_dir=a.out, models=a.models)
    print(table[["idea_id", "status", "label", "expected_grade", "closest", "earlier", "title"]].to_string(index=False))
    return 0 if (table["status"] == "ok").any() else 1


if __name__ == "__main__":
    sys.exit(main())
