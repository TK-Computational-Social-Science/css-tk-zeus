"""Check the output files of a run folder against a contract (columns, types, keys, references).

    python check_contract.py examples/idea_review.contract.yaml example_run/

This checks the parts of a contract that can be checked generically. The "rules" of a contract
(R1, R2, ...) are step-specific and belong in the step's tests. Requires pandas,
pyyaml and, for Parquet files, pyarrow.
"""
from __future__ import annotations

import json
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


def read_table(path: Path) -> pd.DataFrame:
    if path.suffix == ".parquet":
        return pd.read_parquet(path, engine="pyarrow")
    return pd.read_csv(path)


def check_file(spec: dict, run: Path, problems: list[str]) -> None:
    name = spec.get("file")
    if name is None:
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
    df = read_table(path)
    for col, c in (spec.get("columns") or {}).items():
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
                known = set(read_table(run / rfile)[rcol].astype(str))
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


def main() -> int:
    contract = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))
    run = Path(sys.argv[2])
    problems: list[str] = []
    skipped = []
    for spec in contract.get("inputs", []) + contract.get("outputs", []):
        if "file" not in spec:
            skipped.append(spec.get("source", "unnamed source"))
        try:
            check_file(spec, run, problems)
        except (KeyError, OSError, ValueError, TypeError, yaml.YAMLError) as exc:
            problems.append(f"{spec.get('file', 'source')}: {exc}")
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
