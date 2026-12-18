"""Check every module fixture against its contract, as contracts/fixtures.yaml pairs them (step 1.10).

    python tools/check_fixtures.py                    # the committed fixtures/
    python tools/check_fixtures.py --root /tmp/fx     # fixtures made by tools/make_fixtures.py --out /tmp/fx
"""
import argparse
import importlib.util
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "contracts"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", type=Path, default=ROOT / "fixtures")
    a = ap.parse_args(argv)
    spec = importlib.util.spec_from_file_location("check_contract", CONTRACTS / "check_contract.py")
    checker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(checker)
    mapping = yaml.safe_load((CONTRACTS / "fixtures.yaml").read_text(encoding="utf-8"))
    failed = 0
    for contract, fixtures in mapping["checked"].items():
        for fixture in fixtures:
            _, problems, _ = checker.check(CONTRACTS / "examples" / f"{contract}.contract.yaml", a.root / fixture)
            print(f"{'FAIL' if problems else 'OK  '} {contract} on {fixture}")
            for p in problems:
                print(f"       {p}")
            failed += bool(problems)
    for contract, reason in mapping["uncovered"].items():
        print(f"--   {contract}: {reason}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
