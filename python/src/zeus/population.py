"""The population a silicon sample is drawn from: any table, e.g. a census-based raked file.

The file is not fixed: load_population reads CSV/TSV/Excel/Stata/SPSS/Parquet, or takes a
DataFrame you prepared yourself. Every column becomes a persona attribute unless the study's
`persona.columns` lists which ones to use.
"""
from __future__ import annotations

import math
from pathlib import Path

import pandas as pd


def load_population(source, **kwargs) -> pd.DataFrame:
    """Read a population table. `kwargs` go to the pandas reader (e.g. sep=";")."""
    if isinstance(source, pd.DataFrame):
        return source.copy()
    p = Path(source)
    ext = p.suffix.lower()
    if ext in (".csv", ".txt"):
        return pd.read_csv(p, **kwargs)
    if ext == ".tsv":
        return pd.read_csv(p, sep="\t", **kwargs)
    if ext in (".xlsx", ".xls"):
        return pd.read_excel(p, **kwargs)
    if ext == ".dta":
        return pd.read_stata(p, **kwargs)
    if ext == ".sav":
        return pd.read_spss(p, **kwargs)
    if ext == ".parquet":
        return pd.read_parquet(p, **kwargs)
    raise ValueError(f"unknown file type {ext}: read it yourself and pass a DataFrame")


def sample_personas(run, population, n: int = 600, seed: int = 1, weight_column: str | None = None,
                    replace: bool = False) -> pd.DataFrame:
    """Draw n people (weighted if the table has a weight column). Writes personas.csv."""
    pop = load_population(population)
    pc = run.study["persona"]
    wcol = weight_column or pc.get("weight_column")
    weights = pop[wcol] if wcol and wcol in pop.columns else None
    if n > len(pop) and not replace:
        raise ValueError(f"n={n} is larger than the population ({len(pop)} rows); use replace=True")
    s = pop.sample(n=n, weights=weights, replace=replace, random_state=seed).reset_index(drop=True)
    idc = pc.get("id_column")
    if idc and idc in s.columns and not replace:
        ids = s[idc].astype(str)
    else:
        ids = pd.Series([f"P{i:04d}" for i in range(1, n + 1)])
    s.insert(0, "persona_id", ids.values)
    run.write("personas.csv", s)
    print(f"personas: {n} drawn from {len(pop)} rows{' (weighted by ' + wcol + ')' if weights is not None else ''} -> personas.csv")
    return s


def _fmt(v) -> str | None:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def persona_columns(row_or_df, study: dict) -> list[str]:
    pc = study["persona"]
    cols = list(row_or_df.index if isinstance(row_or_df, pd.Series) else row_or_df.columns)
    if pc.get("columns"):
        return [c for c in pc["columns"] if c in cols]
    skip = {"persona_id", pc.get("id_column"), pc.get("weight_column")}
    return [c for c in cols if c not in skip]


def render_persona(row: pd.Series, study: dict) -> str:
    """How a person is described to the respondent model (persona.format in the study file)."""
    pc = study["persona"]
    lines = []
    for c in persona_columns(row, study):
        v = _fmt(row[c])
        if v is None:
            continue
        if pc.get("format") == "interview":
            q = (pc.get("questions") or {}).get(c) or f"What is your {c.replace('_', ' ')}?"
            lines.append(f"Interviewer: {q}\nYou: {v}")
        else:
            lines.append(f"- {c.replace('_', ' ')}: {v}")
    head = "" if pc.get("format") == "interview" else "Your characteristics:\n"
    return head + "\n".join(lines)
