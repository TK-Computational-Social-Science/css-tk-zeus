"""Saved search results (steps 1 and 4). Port of R/cache.R.

    cached = search_cache(dir, basis)       # cleared when `basis` (whatever shapes the searches) changed
    cached("core", lambda: search_bulk(...))
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
from pathlib import Path

import pandas as pd

from . import s2, util
from .util import message

TEXT = ["paperId", "title", "venue", "authors", "doi", "abstract", "pdf", "fields", "url", "src", "found_by", "oa_type", "language"]


def same_json(a, b) -> bool:
    return json.dumps(a, sort_keys=False, default=str) == json.dumps(b, sort_keys=False, default=str)


def read_cached(f) -> pd.DataFrame:
    d = pd.read_csv(f, dtype={c: "object" for c in TEXT}, keep_default_na=False, na_values=["NA"])
    return s2.typed(d)


def now() -> str:
    return dt.datetime.now().strftime("%Y-%m-%d %H:%M")


def search_cache(folder, basis):
    folder = Path(folder)
    meta = folder / "meta.json"
    ok = util.env("REFRESH_SEARCHES") != "1" and meta.exists() and same_json(json.loads(meta.read_text())["based_on"], basis)
    if ok:
        message(f"\nReusing the searches saved since {json.loads(meta.read_text())['created']} in {folder} "
                "(delete it or set REFRESH_SEARCHES=1 to search again)")
    else:
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir(parents=True, exist_ok=True)
        meta.write_text(json.dumps(dict(note="Search results behind this step's report; reused while 'based_on' is unchanged.",
                                        created=now(), based_on=basis), indent=2))

    def cached(name, expr, complete=lambda: True):
        f = folder / f"{name}.csv"
        if f.exists():
            return read_cached(f)
        x = expr()
        if len(x) and complete():
            tmp = f.with_suffix(".csv.tmp")
            x.to_csv(tmp, index=False, na_rep="NA")
            os.replace(tmp, f)
        return x
    return cached


def archive_results(out, name) -> Path:
    """Move a step's earlier results aside (<output>/archive/<name>_<time>/<step folder>)."""
    out = Path(out)
    arch = out.parent / "archive" / (re.sub(r"[^a-z0-9]+", "_", name.lower())[:80] + "_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S"))
    arch.mkdir(parents=True, exist_ok=True)
    shutil.move(str(out), str(arch / out.name))
    out.mkdir(parents=True, exist_ok=True)
    return arch
