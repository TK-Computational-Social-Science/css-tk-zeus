"""Check the output files of a run folder against a contract (columns, types, keys, references).

    python check_contract.py examples/idea_review.contract.yaml example_run/

This checks the parts of a contract that can be checked generically. The "rules" of a contract
(R1, R2, ...) are step-specific and belong in the step's tests. Requires pandas,
pyyaml and, for Parquet files, pyarrow.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pandas as pd
import yaml

TYPES = {
    "string": lambda s: s.map(lambda v: isinstance(v, str)).all(),
    "number": lambda s: pd.api.types.is_numeric_dtype(s),
    "integer": lambda s: pd.api.types.is_integer_dtype(s) or (s % 1 == 0).all(),
    "boolean": lambda s: s.map(lambda v: str(v) in {"True", "False", "true", "false"}).all(),
}


def read_table(path: Path, strings=()) -> pd.DataFrame:
    """A table; in a CSV the columns the contract declares as strings are read as text (a class label
    such as "3" is text, though CSV cannot say so)."""
    if path.suffix == ".parquet":
        return pd.read_parquet(path, engine="pyarrow")
    return pd.read_csv(path, dtype={col: str for col in strings})


def check_file(spec: dict, run: Path, problems: list[str]) -> None:
    name = spec.get("file")
    if name is None:
        return
    if "<" in name:                      # a placeholder such as reports/<idea_id>.tex: every match is checked
        matches = sorted(run.glob(re.sub(r"<[^>]+>", "*", name)))
        if not matches and not spec.get("optional"):
            problems.append(f"{name}: missing")
        for match in matches:
            check_file({**spec, "file": str(match.relative_to(run))}, run, problems)
        return
    path = run / name
    if not path.exists():
        if not spec.get("optional"):
            problems.append(f"{name}: missing")
        return
    if path.suffix in {".yaml", ".yml", ".json"}:
        loader = json.loads if path.suffix == ".json" else yaml.safe_load
        data = loader(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            problems.append(f"{name}: expected an object")
            return
        for field, declaration in spec.get("fields", {}).items():
            if declaration.get("required") and field not in data:
                problems.append(f"{name}: required field '{field}' is missing")
        return
    if path.suffix not in {".csv", ".parquet"}:
        return
    columns = spec.get("columns") or {}
    df = read_table(path, [col for col, c in columns.items() if c.get("type") == "string"])
    for col, c in columns.items():
        if col not in df.columns:
            if c.get("required"):
                problems.append(f"{name}: required column '{col}' is missing")
            continue
        s = df[col].dropna()
        if df[col].isna().any() and c.get("required") and not c.get("nullable"):
            problems.append(f"{name}.{col}: {int(df[col].isna().sum())} empty value(s)")
        if len(s) and c.get("type") in TYPES and not TYPES[c["type"]](s):
            problems.append(f"{name}.{col}: not all values are {c['type']}")
        if "allowed" in c and not s.astype(str).isin([str(a) for a in c["allowed"]]).all():
            bad = sorted(set(s.astype(str)) - {str(a) for a in c["allowed"]})
            problems.append(f"{name}.{col}: values outside {c['allowed']}: {bad[:5]}")
        lo, hi = c.get("range", [c.get("min"), None])
        if lo is not None and len(s) and (pd.to_numeric(s) < lo).any():
            problems.append(f"{name}.{col}: values below {lo}")
        if hi is not None and len(s) and (pd.to_numeric(s) > hi).any():
            problems.append(f"{name}.{col}: values above {hi}")
        ref = c.get("references")
        if ref:
            rfile, rcol = ref.rsplit("/", 1)
            if not (run / rfile).is_file():
                problems.append(f"{name}.{col}: referenced file {rfile} is missing")
                continue
            if rfile.endswith(".jsonl"):
                known = {str(json.loads(x)[rcol]) for x in (run / rfile).read_text().splitlines() if x.strip()}
            else:
                known = set(read_table(run / rfile, [rcol])[rcol].astype(str))
            missing = set(s.astype(str)) - known
            if missing:
                problems.append(f"{name}.{col}: {len(missing)} value(s) not found in {ref}")
    key = spec.get("key")
    if key:
        if any(k not in df for k in key):
            problems.append(f"{name}: key {key} has missing columns")
        elif df[key].isna().any().any():
            problems.append(f"{name}: key {key} contains null values")
        elif df.duplicated(key).any():
            problems.append(f"{name}: key {key} is not unique ({int(df.duplicated(key).sum())} duplicates)")


def check(contract_path, run) -> tuple[dict, list[str], list[str]]:
    """The contract, the problems found in the run folder and the sources that need stage checks."""
    contract = yaml.safe_load(Path(contract_path).read_text(encoding="utf-8"))
    run = Path(run)
    problems: list[str] = []
    skipped = []
    for spec in contract.get("inputs", []) + contract.get("outputs", []):
        if "file" not in spec:
            skipped.append(spec.get("source", "unnamed source"))
        try:
            check_file(spec, run, problems)
        except (KeyError, OSError, ValueError, TypeError, yaml.YAMLError) as exc:
            problems.append(f"{spec.get('file', 'source')}: {exc}")
    return contract, problems, skipped


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    run = Path(sys.argv[2])
    contract, problems, skipped = check(sys.argv[1], run)
    head = f"{contract['contract']} v{contract['version']} on {run}"
    if problems:
        print(f"FAIL {head}\n  " + "\n  ".join(problems))
        return 1
    print(f"OK   {head}: declared file checks passed")
    if skipped:
        print("External sources require stage checks: " + ", ".join(skipped))
    return 0


if __name__ == "__main__":
    sys.exit(main())
