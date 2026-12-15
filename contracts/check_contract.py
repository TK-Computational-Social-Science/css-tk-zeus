"""Check the output files of a run folder against a contract (columns, types, keys, references).

    python check_contract.py examples/idea_review.contract.yaml example_run/

This checks the parts of a contract that can be checked generically. The "rules" of a contract
(R1, R2, ...) are step-specific: they belong in the step's tests. Needs pandas and pyyaml.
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


def check_file(spec: dict, run: Path, problems: list[str]) -> None:
    name = spec["file"]
    path = run / name
    if not name.endswith(".csv"):
        return
    if not path.exists():
        problems.append(f"{name}: missing")
        return
    df = pd.read_csv(path)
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
            rfile, rcol = ref.split("/")
            if rfile.endswith(".jsonl"):
                known = {json.loads(x)[rcol] for x in (run / rfile).read_text().splitlines() if x.strip()}
            else:
                known = set(pd.read_csv(run / rfile)[rcol].astype(str))
            missing = set(s.astype(str)) - known
            if missing:
                problems.append(f"{name}.{col}: {len(missing)} value(s) not found in {ref}")
    key = spec.get("key")
    if key and all(k in df.columns for k in key) and df.duplicated(key).any():
        problems.append(f"{name}: key {key} is not unique ({int(df.duplicated(key).sum())} duplicates)")


def main() -> int:
    contract = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))
    run = Path(sys.argv[2])
    problems: list[str] = []
    for spec in contract.get("inputs", []) + contract.get("outputs", []):
        check_file(spec, run, problems)
    head = f"{contract['contract']} v{contract['version']} on {run}"
    if problems:
        print(f"FAIL {head}\n  " + "\n  ".join(problems))
        return 1
    print(f"OK   {head}: inputs and outputs match the contract")
    return 0


if __name__ == "__main__":
    sys.exit(main())
