import csv
import json
import os

import pytest

import zeus
from zeus.idea_scoring.evidence_based.analyze_idea_reviews import analyze_run
from zeus.idea_scoring.evidence_based.io_utils import (
    MOCK_LITERATURE_REVIEW,
    load_ideas,
    prepare_ideas_for_run,
)
from zeus.idea_scoring.evidence_based.parsing_and_scoring import (
    build_idea_prompts,
    load_prompt_pair,
    parse_llm_json_robust,
    validate_review,
)
from zeus.idea_scoring.evidence_based.run_idea_review import (
    DEFAULT_SYSTEM_PROMPT_PATH,
    DEFAULT_USER_PROMPT_PATH,
    _parse_api_key_args,
    main as cli_main,
    register_remote_model,
    review_ideas,
)
from zeus.llm import resolve_model

from .conftest import ROOT


TK_GLM_CSV = ROOT / "tests" / "idea_test_set" / "affective_polarization" / "tk-glm" / "ideas.csv"
SCICLOUD_GLM_CSV = ROOT / "tests" / "idea_test_set" / "affective_polarization" / "scicloud-glm" / "ideas.csv"


def test_load_ideas_csv_ignores_extra_columns():
    sys_t, usr_t = load_prompt_pair(DEFAULT_SYSTEM_PROMPT_PATH, DEFAULT_USER_PROMPT_PATH)
    for csv_path in (TK_GLM_CSV, SCICLOUD_GLM_CSV):
        ideas = load_ideas(csv_path)
        assert len(ideas) == 17
        with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
            raw_rows = list(csv.DictReader(f))
        for idea, raw in zip(ideas, raw_rows):
            assert idea["idea_id"] == raw["idea_id"]
            assert idea["title"] == raw["title"].strip()
            assert idea["intuition"] == raw["intuition"].strip()
            assert idea["mechanism"] == raw["mechanism"].strip()
            assert idea["description"] == raw["description"].strip()
            assert idea["predicted_direction"] == raw["predicted_direction"].strip()
            assert set(idea.keys()) == {
                "idea_id",
                "title",
                "intuition",
                "mechanism",
                "description",
                "predicted_direction",
            }
            _, user_prompt = build_idea_prompts(sys_t, usr_t, idea)
            assert "None provided." in user_prompt
            assert "Intuition:" in user_prompt
            assert "Mechanism:" in user_prompt
            assert "Description:" in user_prompt
            assert "Predicted Direction:" in user_prompt
            assert raw["flaw"].strip() not in user_prompt
            assert raw["call_id"].strip() not in user_prompt


def test_literature_review_is_opt_in(tmp_path, models_path):
    # Without --mock-literature or --literature-review, literature is NOT injected
    cli_main([
        "--input", str(TK_GLM_CSV),
        "--output-dir", str(tmp_path),
        "--run-id", "no_lit",
        "--models-yaml", models_path,
        "--model", "mock-a",
        "--dry-run",
    ])
    preview_no_lit = (tmp_path / "no_lit" / "dry_run_prompt_preview.txt").read_text(encoding="utf-8")
    assert "None provided." in preview_no_lit
    assert MOCK_LITERATURE_REVIEW[:40] not in preview_no_lit

    # With --mock-literature switch, mock literature IS injected
    cli_main([
        "--input", str(TK_GLM_CSV),
        "--output-dir", str(tmp_path),
        "--run-id", "with_mock_lit",
        "--models-yaml", models_path,
        "--model", "mock-a",
        "--mock-literature",
        "--dry-run",
    ])
    preview_mock_lit = (tmp_path / "with_mock_lit" / "dry_run_prompt_preview.txt").read_text(encoding="utf-8")
    assert MOCK_LITERATURE_REVIEW in preview_mock_lit


def test_blinding_and_validate_review():
    ideas = load_ideas(TK_GLM_CSV)
    blinded = prepare_ideas_for_run(ideas, blind_ids=True, seed=123)
    assert len(blinded) == 17
    assert all(x["idea_id"].startswith("BLIND_") for x in blinded)
    assert {x["original_idea_id"] for x in blinded} == {f"T{i:02d}" for i in range(1, 18)}

    raw = (
        "<think>Checking idea</think>\n"
        "```json\n"
        '{"strengths": "Clear hypothesis", "weaknesses": "Small sample", '
        '"theoretical_grounding": 4, "methodology": 3, "logical_consistency": 5, '
        '"ethical_compliance": true, "decision": "keep", '
        '"confidence": {"theoretical_grounding": 4, "methodology": 3, '
        '"logical_consistency": 5, "ethical_compliance": 5, "decision": 4}}\n'
        "```"
    )
    parsed = parse_llm_json_robust(raw)
    res = validate_review(parsed)
    assert res["schema_valid"]
    assert res["mean_score"] == pytest.approx(4.0, abs=1e-4)
    assert res["normalized_review"]["ethical_compliance"] is True
    assert res["normalized_review"]["decision"] == "keep"


def test_review_ideas_end_to_end_mock(tmp_path, study_path, models_path):
    run = zeus.start_run(study_path, root=tmp_path, run_id="e2e", models=models_path)
    summary = review_ideas(
        run,
        models=["mock-a", "mock-b"],
        ideas_path=TK_GLM_CSV,
        mock_literature=True,
        replicates=2,
        verbose=False,
    )
    out_dir = run.dir / "ideas_review"
    assert summary["n_ideas"] == 17
    assert summary["n_models"] == 2
    assert summary["n_reviews"] == 68
    assert (run.dir / "calls.jsonl").exists()

    calls = [json.loads(line) for line in (run.dir / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert all(c["stage"] == "ideas_review" for c in calls)

    for fname in ("reviews_raw.jsonl", "reviews.csv", "idea_summary.csv", "report.md", "run_meta.json"):
        assert (out_dir / fname).exists(), f"Missing {fname}"

    with (out_dir / "reviews.csv").open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 68
    assert all(r["schema_valid"] == "True" for r in rows)
    for col in (
        "theoretical_grounding",
        "methodology",
        "logical_consistency",
        "ethical_compliance",
        "decision",
        "conf_theoretical_grounding",
        "conf_methodology",
        "conf_logical_consistency",
        "conf_ethical_compliance",
        "conf_decision",
        "strengths",
        "weaknesses",
    ):
        assert col in rows[0]

    summary2 = analyze_run(out_dir)
    assert summary2["n_ideas"] == 17


def test_cli_run_and_remote_model_api_key(tmp_path, models_path):
    cli_main([
        "--input", str(SCICLOUD_GLM_CSV),
        "--output-dir", str(tmp_path),
        "--run-id", "cli_run",
        "--models-yaml", models_path,
        "--model", "mock-a",
        "--model", "mock-b",
        "--literature-review", "Custom short literature background.",
        "--blind-ids",
    ])
    with (tmp_path / "cli_run" / "idea_summary.csv").open("r", encoding="utf-8", newline="") as f:
        srows = list(csv.DictReader(f))
    assert len(srows) == 17

    models_cfg = {
        "providers": {"openai": {"base_url": "https://api.openai.com/v1", "api_key_env": "OPENAI_API_KEY"}},
        "models": {},
    }
    key = register_remote_model(
        models_cfg,
        "deepseek-chat",
        base_url="https://api.deepseek.com/v1/",
        api_key="sk-secret-deepseek-123",
    )
    m, p = resolve_model(models_cfg, key)
    assert m["model"] == "deepseek-chat"
    assert p["base_url"] == "https://api.deepseek.com/v1"
    assert os.environ[p["api_key_env"]] == "sk-secret-deepseek-123"

    default_k, per_k = _parse_api_key_args(
        ["deepseek-chat=k1=eq", "tok-default=="],
        ["deepseek-chat", "meta-llama/Llama-3.3-70B@https://api.together.xyz/v1"],
    )
    assert default_k == "tok-default=="
    assert per_k == {"deepseek-chat": "k1=eq"}

    cli_main([
        "--input", str(TK_GLM_CSV),
        "--output-dir", str(tmp_path),
        "--run-id", "remote_dry",
        "--model", "custom-model",
        "--base-url", "https://remote.example.com/v1",
        "--api-key", "super-secret-value-999",
        "--dry-run",
    ])
    meta_txt = (tmp_path / "remote_dry" / "run_meta.json").read_text(encoding="utf-8")
    assert "super-secret-value-999" not in meta_txt
