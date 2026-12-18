"""Step 1.10: every module fixture meets its contract (contracts/fixtures.yaml, fixtures/)."""
import importlib.util

import pytest
import yaml

from .conftest import ROOT

CONTRACTS = ROOT / "contracts"
MAPPING = yaml.safe_load((CONTRACTS / "fixtures.yaml").read_text(encoding="utf-8"))
PAIRS = [(contract, fixture) for contract, fixtures in MAPPING["checked"].items() for fixture in fixtures]


def _checker():
    spec = importlib.util.spec_from_file_location("check_contract", CONTRACTS / "check_contract.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("contract,fixture", PAIRS, ids=[f"{c}-{f}" for c, f in PAIRS])
def test_the_fixture_meets_the_contract(contract, fixture):
    folder = ROOT / "fixtures" / fixture
    assert folder.is_dir(), f"missing fixture {fixture}: python tools/make_fixtures.py {fixture}"
    _, problems, _ = _checker().check(CONTRACTS / "examples" / f"{contract}.contract.yaml", folder)
    assert not problems, "\n".join(problems)


def test_every_contract_is_checked_or_says_why_not():
    names = {p.name.removesuffix(".contract.yaml") for p in (CONTRACTS / "examples").glob("*.contract.yaml")}
    checked, uncovered = set(MAPPING["checked"]), set(MAPPING["uncovered"])
    assert not checked & uncovered
    assert checked | uncovered == names, f"not in contracts/fixtures.yaml: {sorted(names - checked - uncovered)}"
    assert all(isinstance(reason, str) and reason.strip() for reason in MAPPING["uncovered"].values())


def test_a_broken_table_fails_its_contract(tmp_path):
    """The checker is not a rubber stamp: a value outside the allowed set and a dangling reference fail."""
    import shutil
    import pandas as pd
    run = tmp_path / "run"
    shutil.copytree(ROOT / "fixtures" / "run_zeus", run)
    design = pd.read_csv(run / "design.csv")
    design.loc[0, "role"] = "maybe"
    design.loc[1, "idea_id"] = "no-such-idea"
    design.to_csv(run / "design.csv", index=False)
    _, problems, _ = _checker().check(CONTRACTS / "examples" / "treatment.contract.yaml", run)
    assert any("values outside" in p for p in problems) and any("not found in ideas.csv" in p for p in problems)
    reports = sorted((run / "reports").glob("*.tex"))
    for path in reports:
        path.unlink()
    _, problems, _ = _checker().check(CONTRACTS / "examples" / "report_writing.contract.yaml", run)
    assert "reports/<idea_id>.tex: missing" in problems
