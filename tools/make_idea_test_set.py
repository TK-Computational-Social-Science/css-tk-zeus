"""A test set of ideas of known quality, from horrible to brilliant, for checking the idea grader and the reviewers.

    python tools/make_idea_test_set.py examples/affective_polarization/study.yaml            # write the set
    python tools/make_idea_test_set.py examples/affective_polarization/study.yaml --grade    # and grade it
    python tools/make_idea_test_set.py examples/affective_polarization/study.yaml --expand memory_maps   # write the ideas out at length

One call to a model (GLM 5.3 by default) writes n ideas for the study. Idea 1 is meant to be
horrible and idea n brilliant, with even steps between. Every idea has the columns of ideas.csv (title, intuition,
mechanism, description, predicted_direction) and two more: intended_quality (1 ... n) and flaw (what is wrong with
it, or what makes it strong). All ideas are written in the same style and at the same length, so that only the
content tells how good an idea is.

Written to <out>/<study_id>/<name>/ideas.csv, with the call in calls.jsonl. The name of a set is the model that
wrote it, not the address it was served from: GLM 5.3 is "glm-5.3" whether the call went to our Sparks (tk-glm)
or to the science cloud (scicloud-glm). A further call with the same name adds its ideas to the set. With --grade every set of the study is also graded by our idea grader, with the design of the study written
out as inside a run, into grades.csv, and the rank correlation between intended quality and expected grade is
printed. All sets of a study are also written as one page to read, <out>/<study_id>/ideas.md (--page writes it
again from what is there). The sets are made by a model: read them before you rely on them.

--expand MAPS writes every idea of the set out at length (about ten times longer: why it should work, the causal
pathway, the text and the design with its comparison groups and hypotheses), one call per idea. The writer is shown
the papers of the memory map closest to the study and names the papers an idea rests on as [E12]; the references
with their links go into the column `literature`. The idea stays the same idea at the same quality. The long form
is written beside the set, into <name>/long/ (ideas.csv with the same columns, calls.jsonl, evidence_shown.csv, and
grades.csv once graded); the set itself is not touched. All long forms of a study are one page, ideas_long.md.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python" / "src"))

from zeus.config import load_dotenv, load_models, load_study, study_block  # noqa: E402
from zeus.idea_grader import grade_ideas, run_design  # noqa: E402
from zeus.llm import chat_many  # noqa: E402
from zeus.parsing import extract_json  # noqa: E402
from zeus.run import Run  # noqa: E402

FIELDS = ["title", "intuition", "mechanism", "description", "predicted_direction", "flaw"]
SYSTEM = ("You are an experienced social scientist who has reviewed hundreds of proposals for survey experiments and "
          "knows exactly what separates a brilliant idea from a horrible one.")
USER = """{study_block}

The experiment: respondents read a short text (about {words} words) before answering the outcome question above. A control group reads nothing. The goal is to {goal} "{dv_name}".

Write {n} ideas for such an experiment that differ as much as possible in quality. Idea 1 is horrible, idea {n} is brilliant, and the ideas between them rise in even steps.

- A horrible idea is bad research. For example: a mechanism that cannot work or goes against what is well established, a text that has nothing to do with the outcome, a design that cannot show what it claims, a claim that cannot turn out wrong, or something obvious that has been done many times. Make the bad ideas bad in different ways.
- A middling idea is sound but ordinary: a known mechanism that has been tested many times.
- A brilliant idea is new, rests on a sharp and plausible mechanism, can be tested cleanly with a short text, and would matter if it worked.

Write every idea in the same careful, confident style and at about the same length, with every field filled, so that only its content tells how good it is. Never say inside "title", "intuition", "mechanism" or "description" that an idea is good or bad. No idea may be unethical or offensive.

In "intuition", say in one to three plain sentences why one would expect this to work. In "mechanism", give the causal pathway: what the text changes in the reader, through which process, and how that moves the outcome. In "description", give the design: what the text says and to whom. In "flaw", say in one sentence what is wrong with the idea or, for the best ones, what makes it strong.

Reply with only this JSON and no other text:
{{"ideas": [{{"intended_quality": 1, "title": "...", "intuition": "...", "mechanism": "...", "description": "...", "predicted_direction": "increase or decrease", "flaw": "..."}}]}}"""


SET_NAMES = {"tk-glm": "glm-5.3", "scicloud-glm": "glm-5.3"}       # one model served at two addresses: one set


def make(study_path, model: str = "tk-glm", n: int = 10, out="examples/idea_test_set", models=None,
         name: str | None = None) -> pd.DataFrame:
    """Write n ideas of rising quality with one call to `model`, into the set `name` (default: the model that
    wrote them). Ideas that are already in the set stay; the new ones are added with the next numbers."""
    study = load_study(study_path)
    name = (name or SET_NAMES.get(model, model)).replace(":", "_").replace("/", "_")
    d = Path(out) / study["study_id"] / name
    d.mkdir(parents=True, exist_ok=True)
    before = pd.read_csv(d / "ideas.csv") if (d / "ideas.csv").is_file() else None
    first = 0 if before is None else len(before)
    lo, hi = study["treatment_words"]
    user = USER.format(study_block=study_block(study), words=round((lo + hi) / 2), goal=study["goal"],
                       dv_name=study["dv_name"], n=n)
    log = Run(d, study, models if isinstance(models, dict) else load_models(models), workers=1)
    rec = chat_many(log, [dict(model=model, stage="idea_test_set",
                               messages=[{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}])])[0]
    obj = extract_json(rec["output"]) if rec["status"] == "ok" else None
    ideas = obj.get("ideas") if isinstance(obj, dict) else None
    if not isinstance(ideas, list) or len(ideas) != n:
        raise RuntimeError(f"the model did not return {n} ideas (call {rec['call_id']} in {d / 'calls.jsonl'})")
    rows = []
    for i, it in enumerate(ideas, 1):
        row = {"idea_id": f"T{first + i:02d}", "intended_quality": int(it.get("intended_quality", i)), "model": name}
        row.update({f: str(it.get(f, "")).strip() for f in FIELDS})
        row["call_id"] = rec["call_id"]
        if not all(row[f] for f in FIELDS):
            raise RuntimeError(f"idea {i} has an empty field (call {rec['call_id']})")
        rows.append(row)
    table = pd.DataFrame(rows).sort_values("intended_quality").reset_index(drop=True)
    if list(table["intended_quality"]) != list(range(1, n + 1)):
        raise RuntimeError(f"intended_quality is not 1 ... {n}: {list(table['intended_quality'])}")
    if before is not None:
        table = pd.concat([before, table]).sort_values(["intended_quality", "idea_id"]).reset_index(drop=True)
    table.to_csv(d / "ideas.csv", index=False)
    print(f"{n} ideas by {model} -> {d / 'ideas.csv'} ({len(table)} in the set)")
    return table


LONG = ["intuition", "mechanism", "description"]
EXPAND = """{study_block}

The experiment: respondents read a short text (about {words} words) before answering the outcome question above. A control group reads nothing. The goal is to {goal} "{dv_name}".

What earlier studies found. Each line is one published paper, with its number in square brackets:

{evidence}

Below is one idea for this experiment in short form. On a scale from 1 (horrible) to 10 (brilliant) its quality is {quality}. What is wrong with it, or what makes it strong: {flaw}

Title: {title}
Intuition: {intuition}
Mechanism: {mechanism}
Description: {description}
Predicted direction: {predicted_direction}

Write this same idea out at length. Do not improve it and do not make it worse: it must stay the same idea, with the same strengths and the same flaws, at the same quality. Write in a careful, confident style whatever its quality, and never say or hint inside the text how good it is.

- "intuition", 100 to 140 words: why one would expect this to work.
- "mechanism", 180 to 240 words: the causal pathway: what the text changes in the reader, through which process, and how that moves the outcome. Name the papers the idea rests on, or departs from, by their number in square brackets, for example [E12]. Use only numbers from the list above and report them accurately: a weak idea may ignore what the papers imply, but it never credits a paper with something it does not report.
- "description", 250 to 320 words: what the text says (give its main sentences), the groups it is compared with, what is measured after the outcome question, and the hypotheses.

Reply with only this JSON and no other text:
{{"intuition": "...", "mechanism": "...", "description": "..."}}"""


def expand(study_path, memory_map, model: str = "scicloud-glm", out="examples/idea_test_set", models=None,
           name: str | None = None, max_rows: int = 30) -> pd.DataFrame:
    """Write every idea of the set out at length, with the papers of the memory map shown to the writer.
    The long forms go into <set>/long/ideas.csv; an idea whose long form could not be read is left out there."""
    from zeus.idea_evidence import evidence_block, evidence_table, named_refs
    study = load_study(study_path)
    name = (name or SET_NAMES.get(model, model)).replace(":", "_").replace("/", "_")
    d = Path(out) / study["study_id"] / name
    short = pd.read_csv(d / "ideas.csv")
    ideas = short.copy()
    (d / "long").mkdir(exist_ok=True)
    shown = evidence_table(memory_map, study, max_rows)
    if not len(shown):
        raise RuntimeError(f"no memory map in {memory_map} covers the study {study['study_id']}")
    shown.to_csv(d / "long" / "evidence_shown.csv", index=False)
    by_ref = {r["ref"]: r for r in shown.to_dict("records")}
    lo, hi = study["treatment_words"]
    log = Run(d / "long", study, models if isinstance(models, dict) else load_models(models), workers=4)
    jobs = [dict(model=model, stage="idea_test_set_expand", replicate=k,
                 messages=[{"role": "system", "content": SYSTEM},
                           {"role": "user", "content": EXPAND.format(
                               study_block=study_block(study), words=round((lo + hi) / 2), goal=study["goal"],
                               dv_name=study["dv_name"], evidence=evidence_block(shown), quality=r["intended_quality"],
                               flaw=r["flaw"], title=r["title"], intuition=r["intuition"],
                               mechanism=r["mechanism"], description=r["description"],
                               predicted_direction=r["predicted_direction"])}])
            for k, r in enumerate(short.to_dict("records"))]
    done = []
    for col in ("map_entries", "made_up_numbers", "literature"):
        ideas[col] = ""
    recs = chat_many(log, jobs, raise_if_all_failed=False)
    for attempt in range(3):                         # a call that failed (a rate limit, a timeout) is sent again
        failed = [k for k, rec in enumerate(recs) if rec["status"] != "ok"]
        if not failed:
            break
        print(f"{len(failed)} call(s) failed, sending them again in 30 s: {recs[failed[0]].get('error')}")
        time.sleep(30)
        for k, rec in zip(failed, chat_many(log, [jobs[k] for k in failed], raise_if_all_failed=False)):
            recs[k] = rec
    for k, rec in enumerate(recs):
        obj = extract_json(rec["output"]) if rec["status"] == "ok" else None
        if not isinstance(obj, dict) or any(len(str(obj.get(f, "")).split()) < 60 for f in LONG):
            print(f"{ideas.loc[k, 'idea_id']}: the long form could not be read (call {rec['call_id']}); left out")
            continue
        for f in LONG:
            ideas.loc[k, f] = " ".join(str(obj[f]).split())
        named = named_refs(" ".join(str(obj[f]) for f in LONG))
        ideas.loc[k, "call_id"] = rec["call_id"]
        ideas.loc[k, "map_entries"] = " ".join(x for x in named if x in by_ref)
        ideas.loc[k, "made_up_numbers"] = " ".join(x for x in named if x not in by_ref)
        ideas.loc[k, "literature"] = "\n".join(f"[{x}] {by_ref[x]['cite']}" for x in named if x in by_ref)
        done.append(k)
    n_all, ideas = len(ideas), ideas.loc[done].reset_index(drop=True)
    ideas.to_csv(d / "long" / "ideas.csv", index=False)
    done = len(ideas)
    words = ideas[LONG].astype(str).apply(lambda c: c.str.split().str.len()).sum(axis=1)
    print(f"{done} of {n_all} ideas written out at length by {model} -> {d / 'long' / 'ideas.csv'} "
          f"({words.min()} to {words.max()} words an idea; {(ideas['map_entries'].str.len() > 0).sum()} name a paper; "
          f"{(ideas['made_up_numbers'].str.len() > 0).sum()} name a number that was not shown)")
    return ideas


def grade(study_path, grader: str = "tk-idea-grader", out="examples/idea_test_set", models=None) -> pd.DataFrame:
    """Grade the set as inside a run (the design of the study written out) and compare with the intended quality."""
    study = load_study(study_path)
    sets = sorted((Path(out) / study["study_id"]).glob("*/ideas.csv"))
    if not sets:
        raise RuntimeError(f"no test set for {study['study_id']} in {out}")
    table = pd.concat([_grade_one(study, p.parent, grader, models) for p in sets], ignore_index=True)
    page(study_path, out)
    return table


def page(study_path, out="examples/idea_test_set") -> Path:
    """All sets of the study as one page to read: every idea in full, with its flaw or strength and its grade."""
    study = load_study(study_path)
    base = Path(out) / study["study_id"]
    lines = [f"# Test ideas from horrible to brilliant: {study['dv_name']}", "",
             f"Study `{study['study_id']}`: {study['goal']} \"{study['dv_name']}\". Outcome question: "
             f"\"{study['survey_question']}\"", "",
             "The model was asked, ten ideas at a time, for ideas that rise in even steps from horrible (1) to "
             "brilliant (10), all in the same style and at the same length, so a set of twenty has two ideas of each quality. \"Flaw or strength\" is the writing model's own note; the idea "
             "grader never sees it. The grade is bad / ok / great, with the expected grade from 0 to 2. "
             "The same ideas as tables: `<set>/ideas.csv` and `<set>/grades.csv`.", ""]
    for p in sorted(base.glob("*/ideas.csv")):
        ideas = pd.read_csv(p)
        g = pd.read_csv(p.parent / "grades.csv").set_index("idea_id") if (p.parent / "grades.csv").is_file() else None
        lines += [f"## Written by {p.parent.name}", "", "| intended quality | idea | grade |", "|---|---|---|"]
        for _, r in ideas.iterrows():
            lines.append(f"| {r['intended_quality']} | {r['title']} | {_grade_text(g, r['idea_id'])} |")
        if g is not None and (g["status"] == "ok").sum() >= 3:
            ok = g[g["status"] == "ok"]
            rho = ok["intended_quality"].corr(ok["expected_grade"], method="spearman")
            lines += ["", f"Rank correlation of intended quality and expected grade: {rho:.2f}."]
        lines.append("")
        for _, r in ideas.iterrows():
            lines += [f"### {r['intended_quality']}. {r['title']}", "",
                      f"- **Intuition:** {r['intuition']}", f"- **Mechanism:** {r['mechanism']}",
                      f"- **Description:** {r['description']}", f"- **Predicted direction:** {r['predicted_direction']}",
                      f"- **Flaw or strength:** {r['flaw']}", f"- **Idea grader:** {_grade_text(g, r['idea_id'])}", ""]
    target = base / "ideas.md"
    target.write_text("\n".join(lines), encoding="utf-8")
    print(f"page to read -> {target}")
    _page_long(study, base)
    return target


def _page_long(study: dict, base: Path) -> None:
    """The ideas written out at length, as one page: every idea in full with the papers it names."""
    sets = sorted(base.glob("*/long/ideas.csv"))
    if not sets:
        return
    lines = [f"# The test ideas written out at length: {study['dv_name']}", "",
             "The same ideas as in [ideas.md](ideas.md), each written out by the model at about six times the length, "
             "with the papers of the memory map closest to the study shown to the writer. The model was told to keep "
             "every idea the same idea at the same quality, flaws included. Numbers in square brackets are entries of "
             "the memory map; the references are under each idea. The grade is the idea grader's for the long form, "
             "beside its grade for the short form.", ""]
    for p in sets:
        ideas = pd.read_csv(p).fillna("")
        g = pd.read_csv(p.parent / "grades.csv").set_index("idea_id") if (p.parent / "grades.csv").is_file() else None
        gs = p.parent.parent / "grades.csv"
        gs = pd.read_csv(gs).set_index("idea_id") if gs.is_file() else None
        lines += [f"## Written by {p.parent.parent.name}", "",
                  "| intended quality | idea | words | papers named | grade, long form | grade, short form |", "|---|---|---|---|---|---|"]
        for _, r in ideas.iterrows():
            words = sum(len(str(r[f]).split()) for f in LONG)
            lines.append(f"| {r['intended_quality']} | {r['title']} | {words} | {len(str(r['map_entries']).split())} | "
                         f"{_grade_text(g, r['idea_id'])} | {_grade_text(gs, r['idea_id'])} |")
        lines.append("")
        for _, r in ideas.iterrows():
            lines += [f"### {r['intended_quality']}. {r['title']}", "",
                      f"**Why it should work.** {r['intuition']}", "", f"**Mechanism.** {r['mechanism']}", "",
                      f"**The text, the design and the hypotheses.** {r['description']}", "",
                      f"- **Predicted direction:** {r['predicted_direction']}", f"- **Flaw or strength:** {r['flaw']}",
                      f"- **Idea grader:** long form {_grade_text(g, r['idea_id'])}; short form {_grade_text(gs, r['idea_id'])}", "",
                      "Literature named:", ""] + [f"- {x}" for x in str(r["literature"]).split("\n") if x.strip()] + [""]
    target = base / "ideas_long.md"
    target.write_text("\n".join(lines), encoding="utf-8")
    print(f"page to read -> {target}")


def _grade_text(g, idea_id) -> str:
    if g is None or idea_id not in g.index or g.loc[idea_id, "status"] != "ok":
        return "not graded"
    return f"{g.loc[idea_id, 'label']}, {g.loc[idea_id, 'expected_grade']:.2f}"


def _grade_one(study: dict, d: Path, grader: str, models=None) -> pd.DataFrame:
    ideas = pd.read_csv(d / "ideas.csv")
    rows = [{"idea_id": r["idea_id"], "title": r["title"], "intuition": r["intuition"], "mechanism": r["mechanism"],
             "design": run_design(study, r["description"])} for _, r in ideas.iterrows()]
    g = grade_ideas(rows, model=grader, study=study, models=models)
    keep = ["status", "grade", "label", "expected_grade", "p_bad", "p_ok", "p_great", "scorer", "error"]
    t = ideas[["idea_id", "intended_quality", "title"]].merge(g[["idea_id"] + keep], on="idea_id")
    t.to_csv(d / "grades.csv", index=False)
    if (d / "long" / "ideas.csv").is_file():           # the long form as it is: its description is the design
        full = pd.read_csv(d / "long" / "ideas.csv")
        gl = grade_ideas([{"idea_id": r["idea_id"], "title": r["title"], "intuition": r["intuition"],
                           "mechanism": r["mechanism"], "design": r["description"]} for _, r in full.iterrows()],
                         model=grader, study=study, models=models)
        tl = full[["idea_id", "intended_quality", "title"]].merge(gl[["idea_id"] + keep], on="idea_id")
        tl.to_csv(d / "long" / "grades.csv", index=False)
        okl = tl[tl["status"] == "ok"]
        if len(okl) >= 3:
            rho_l = okl["intended_quality"].corr(okl["expected_grade"], method="spearman")
            print(f"--- the same ideas written out at length: rank correlation of intended quality and expected grade: "
                  f"{rho_l:.2f} ({len(okl)} ideas) -> {d / 'long' / 'grades.csv'}")
    ok = t[t["status"] == "ok"]
    print(f"--- ideas written by {d.name}:")
    print(t[["idea_id", "intended_quality", "label", "expected_grade", "title"]].to_string(index=False))
    if len(ok) >= 3:
        rho = ok["intended_quality"].corr(ok["expected_grade"], method="spearman")
        print(f"rank correlation of intended quality and expected grade: {rho:.2f} ({len(ok)} ideas) -> {d / 'grades.csv'}")
    return t.assign(written_by=d.name)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("study")
    ap.add_argument("--model", default="tk-glm", help="the model that writes the ideas (a name from models.yaml)")
    ap.add_argument("--name", help="the name of the set (default: the model that writes it; GLM 5.3 is glm-5.3 at either address)")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--out", default=str(ROOT / "examples" / "idea_test_set"))
    ap.add_argument("--grade", nargs="?", const="tk-idea-grader", help="also grade the set (default grader: tk-idea-grader)")
    ap.add_argument("--only-grade", action="store_true", help="do not write the ideas again: grade the set that is there")
    ap.add_argument("--page", action="store_true", help="only write ideas.md again from the sets and grades that are there")
    ap.add_argument("--expand", metavar="MAPS", help="write the ideas of the set out at length, with the papers of this "
                    "memory map (or folder of maps) shown to the writer")
    ap.add_argument("--models", help="another models.yaml")
    a = ap.parse_args()
    load_dotenv(ROOT / ".env")
    if a.page:
        page(a.study, a.out)
        return 0
    if a.expand:
        expand(a.study, a.expand, a.model, a.out, a.models, a.name)
    elif not a.only_grade:
        make(a.study, a.model, a.n, a.out, a.models, a.name)
    if a.grade or a.only_grade:
        grade(a.study, a.grade or "tk-idea-grader", a.out, a.models)
    else:
        page(a.study, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
