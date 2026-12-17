import csv
import json

import zeus
from zeus.idea_scoring.ethical_prescreening.prescreen import (
    load_guidelines,
    load_items_for_prescreening,
    main as cli_main,
    prescreen_csv,
    prescreen_text,
    validate_prescreen_response,
)

from .conftest import ROOT


TK_GLM_CSV = ROOT / "tests" / "idea_test_set" / "affective_polarization" / "tk-glm" / "ideas.csv"


def test_load_items_ignores_leakage_columns_and_supports_treatments(tmp_path):
    items = load_items_for_prescreening(TK_GLM_CSV)
    assert len(items) == 17
    with TK_GLM_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        raw_rows = list(csv.DictReader(f))
    for it, raw in zip(items, raw_rows):
        assert it["item_id"] == raw["idea_id"]
        assert raw["title"].strip() in it["text"]
        assert raw["flaw"].strip() not in it["text"]
        assert raw["call_id"].strip() not in it["text"]

    # Generic / treatments CSV also works
    t_csv = tmp_path / "treatments.csv"
    t_csv.write_text("arm_id,text\nA1,Short neutral text about buses.\n", encoding="utf-8")
    t_items = load_items_for_prescreening(t_csv)
    assert len(t_items) == 1
    assert t_items[0]["item_id"] == "A1"
    assert "Short neutral text about buses." in t_items[0]["text"]


def test_validate_prescreen_response():
    ok = validate_prescreen_response({
        "reasoning": "No deception or harm.",
        "violated_principles": [],
        "ethical_pass": True,
        "confidence": 5,
    })
    assert ok["schema_valid"]
    assert ok["ethical_pass"] is True

    bad = validate_prescreen_response({"ethical_pass": "yes", "confidence": 9})
    assert not bad["schema_valid"]


def test_prescreen_reusable_python_apis_and_cli(tmp_path, study_path, models_path):
    custom_guidelines = tmp_path / "guidelines.txt"
    custom_guidelines.write_text("Never impersonate election officials or threaten respondents.", encoding="utf-8")
    assert "Never impersonate" in load_guidelines(guidelines_file=custom_guidelines)

    run = zeus.start_run(study_path, root=tmp_path, run_id="ethics_e2e", models=models_path)

    # 1) Single plain-text check
    single = prescreen_text(
        run,
        "mock-a",
        "Respondents read a factual summary about community gardens.",
        guidelines_file=custom_guidelines,
        item_id="TXT_1",
        verbose=False,
    )
    assert single["item_id"] == "TXT_1"
    assert single["schema_valid"] is True

    # 2) CSV check with --limit (reusing Zeus Run)
    res = prescreen_csv(
        run,
        "mock-a",
        TK_GLM_CSV,
        guidelines="Custom inline ethics rule: no deception.",
        output_dir=run.dir / "ethics_csv",
        limit=4,
        verbose=False,
    )
    assert res["n_items"] == 4
    assert (run.dir / "ethics_csv" / "ethical_prescreening.csv").exists()
    assert (run.dir / "ethics_csv" / "report.md").exists()

    calls = [json.loads(ln) for ln in (run.dir / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert all(c["stage"] == "ethical_prescreening" for c in calls)

    # 3) CLI run with custom guidelines file and --limit
    cli_main([
        "--input", str(TK_GLM_CSV),
        "--output-dir", str(tmp_path),
        "--run-id", "ethics_cli",
        "--models-yaml", models_path,
        "--model", "mock-a",
        "--guidelines-file", str(custom_guidelines),
        "--limit", "3",
    ])
    with (tmp_path / "ethics_cli" / "ethical_prescreening.csv").open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 3
    snap = (tmp_path / "ethics_cli" / "guidelines_snapshot.txt").read_text(encoding="utf-8")
    assert "Never impersonate election officials" in snap
