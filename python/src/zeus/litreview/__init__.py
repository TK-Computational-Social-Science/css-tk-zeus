"""Literature review in seven steps: a Python port of Levente Littvay's workflow.

Ported from the R workflow on branch ``levente/lit-review-v2`` at 99bbf9a (version 0.3.5); the R
files each module follows are named in its docstring. Same inputs (``outcome.json``,
``mechanism.json``), same steps, same output folders and file names, so that the wiki and the
dreams of ``tools/map_build`` read a Python run like an R run.

    python -m zeus.litreview [steps] --tier fast|middle|slow --input inputs/outcome.json ...

Steps: 1 outcome topic, 2 outcome concept, 3 explanations (folder ``outcome``); 4 predictor topic,
5 predictor concept, 6 effects (folder ``predictor``); 7 link (folder ``link``). See WORKFLOW.md
of the R workflow for what each step does in plain words.
"""
VERSION = "0.3.5"          # the R version this port follows
SOURCE_COMMIT = "99bbf9a"
