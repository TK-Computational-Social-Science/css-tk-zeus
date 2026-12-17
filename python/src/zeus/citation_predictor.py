"""Citation predictor: our trained paper model says how well cited a paper is likely to be.

A separate module for the later stages (after a paper is written, and when it is reviewed). The
predictor is a classifier trained on the full texts of published papers; it is served by our own
scorer service (see zeus/served_scorer.py). This module sends the papers there and returns one
row per paper.

    predict_citations("runs/my_run/paper.md")          # a text file, a text, or several of either
    predict_citations([{"id": "draft 1", "text": "..."}, {"id": "draft 2", "text": "..."}])

The classes come from the service (for the current model: citation counts 0, 1, 2, ... one year
after publication). No step of the pipeline calls this module (a test keeps it that way).
From the command line:  python -m zeus.citation_predictor paper.md [--model tk-paper-scorer]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

from .served_scorer import score_texts

MOCK_CLASSES = [str(i) for i in range(30)] + ["30+"]
COLUMNS = ["paper_id", "status", "predicted", "p_predicted", "expected", "p_cited", "words", "scorer", "error",
           "classes", "p", "call_id"]
PAPER_FILES = ("paper.md", "report.md", "paper.tex", "report.tex", "paper.txt", "report.txt")
_TEXT_FILES = (".md", ".txt", ".tex", ".markdown")


def _txt(x) -> str:
    return "" if x is None or (isinstance(x, float) and x != x) else str(x)


def _papers(papers) -> list[dict]:
    if isinstance(papers, pd.DataFrame):
        papers = papers.to_dict("records")
    elif isinstance(papers, (str, Path, dict)):
        papers = [papers]
    out = []
    for n, paper in enumerate(papers, 1):
        if isinstance(paper, dict):
            pid, text = _txt(paper.get("paper_id") or paper.get("id")).strip() or f"P{n}", _txt(paper.get("text"))
        elif isinstance(paper, Path) or (isinstance(paper, str) and "\n" not in paper and paper.endswith(_TEXT_FILES)):
            f = Path(paper)                      # a path: a missing file is an error, not a text to score
            pid, text = f.stem, f.read_text(encoding="utf-8")
        else:
            pid, text = f"P{n}", _txt(paper)
        if not text.strip():
            raise ValueError(f"paper {pid} has no text")
        out.append({"paper_id": pid, "text": text})
    if not out:
        raise ValueError("no papers to score")
    return out


def predict_citations(papers, model: str = "tk-paper-scorer", out_dir=None, models=None, env_file=".env",
                      run=None) -> pd.DataFrame:
    """Predict how well cited papers will be. One row per paper.

    papers   a text file (.md, .txt, .tex), a text, a list of either, a list of {"id", "text"},
             or a table with those columns. The full text of the paper, not its abstract
    model    the predictor's name in models.yaml; "mock" gives made-up predictions offline
    out_dir  where to write citation_predictions.csv and calls.jsonl
    run      a Zeus run: the calls are logged in its calls.jsonl (see predict_run_citations)

    Columns: paper_id, status (ok / failed), predicted (the most likely class), p_predicted,
    expected (the mean of the classes' numbers, when they are numbers), p_cited (the chance of at
    least one citation, when the first class is 0), words, scorer, error, classes and p (the whole
    distribution, as JSON), call_id (the call in calls.jsonl). A failed call is never guessed."""
    items = _papers(papers)
    scores = score_texts(model, [x["text"] for x in items], "citation_prediction", MOCK_CLASSES, out_dir, models,
                         env_file, run)
    rows = []
    for item, s in zip(items, scores):
        row = {"paper_id": item["paper_id"], "words": len(item["text"].split()), "scorer": s["scorer"],
               "error": s["error"], "status": "failed" if s["p"] is None else "ok", "call_id": s.get("call_id")}
        if s["p"] is not None:
            p, classes = s["p"], s["classes"]
            top = max(range(len(p)), key=lambda i: p[i])
            numbers = [_number(c) for c in classes]
            row.update(predicted=classes[top], p_predicted=round(p[top], 4),
                       expected=None if None in numbers else round(sum(x * q for x, q in zip(numbers, p)), 3),
                       p_cited=round(1 - p[0], 4) if numbers[0] == 0 else None,
                       classes=json.dumps(classes), p=json.dumps([round(q, 4) for q in p]))
        rows.append(row)
    table = pd.DataFrame(rows, columns=COLUMNS)
    if out_dir:
        Path(out_dir).mkdir(parents=True, exist_ok=True)
        table.to_csv(Path(out_dir) / "citation_predictions.csv", index=False)
    return table


def predict_run_citations(run, paper=None, model: str = "tk-paper-scorer") -> pd.DataFrame:
    """The citation predictor as a step on a run folder, for the stages that write the paper. Reads
    the paper of the run (`paper`: a file name in the run folder or a path; by default the first of
    paper.md, report.md, paper.tex, report.tex, paper.txt, report.txt that exists) and writes
    citation_predictions.csv: one row per paper file, the columns of predict_citations(). A paper
    that is scored again (a new draft under the same name) replaces its row. The calls are logged
    in the run's calls.jsonl."""
    if paper is None:
        found = [run.path(n) for n in PAPER_FILES if run.path(n).exists()]
        if not found:
            raise RuntimeError(f"no paper in {run.dir}: looked for {', '.join(PAPER_FILES)}")
        file = found[0]
    else:
        file = run.path(str(paper)) if run.path(str(paper)).exists() else Path(paper)
        if not file.exists():
            raise RuntimeError(f"no such paper: {paper}")
    table = predict_citations(file, model=model, run=run)
    table["paper_id"] = file.name
    out = run.add("citation_predictions.csv", table, key=["paper_id"])
    r = table.iloc[0]
    print(f"citation predictor: {file.name}: " + (f"expected {r['expected']} citations in 12 months, "
          f"cited at all {r['p_cited']}" if r["status"] == "ok" else f"failed: {r['error']}"))
    return out


def _number(label: str):
    """The number a class label stands for ("3" is 3, "30+" is 30); None if it is not a number."""
    try:
        return float(label.rstrip("+"))
    except ValueError:
        return None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m zeus.citation_predictor",
                                 description="Predict how well cited a paper will be with our paper model.")
    ap.add_argument("papers", nargs="+", help="text files with the papers' full texts (.md, .txt, .tex)")
    ap.add_argument("--model", default="tk-paper-scorer", help='the predictor in models.yaml, or "mock"')
    ap.add_argument("--out", help="folder for citation_predictions.csv")
    ap.add_argument("--models", help="a models.yaml other than the default")
    a = ap.parse_args(argv)
    table = predict_citations([Path(p) for p in a.papers], model=a.model, out_dir=a.out, models=a.models)
    print(table[["paper_id", "status", "predicted", "p_predicted", "expected", "p_cited", "words"]].to_string(index=False))
    return 0 if (table["status"] == "ok").any() else 1


if __name__ == "__main__":
    sys.exit(main())
