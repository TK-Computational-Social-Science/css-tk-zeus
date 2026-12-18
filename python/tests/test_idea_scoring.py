import csv
import json
import os
from pathlib import Path

import pytest

import zeus
from zeus.idea_scoring.evidence_based.analyze_idea_reviews import analyze_run, build_idea_dossiers
from zeus.idea_scoring.evidence_based.io_utils import (
    MOCK_THEORETICAL_CONTEXT,
    load_comparison_neighbors,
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
    load_run_config,
    main as cli_main,
    register_remote_model,
    review_ideas,
    run_sanity_checks,
)
from zeus.llm import resolve_model

from .conftest import ROOT


TK_GLM_CSV = ROOT / "tests" / "idea_test_set" / "affective_polarization" / "tk-glm" / "ideas.csv"
SCICLOUD_GLM_CSV = ROOT / "tests" / "idea_test_set" / "affective_polarization" / "scicloud-glm" / "ideas.csv"
NEIGHBORS_ALL_CSV = (
    ROOT / "python" / "src" / "zeus" / "idea_scoring" / "embedding_novelty" / "reports" / "idea_neighbors_all.csv"
)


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


def test_theoretical_context_is_opt_in(tmp_path, models_path):
    # Without --mock-theoretical-context or --theoretical-context, theoretical context is NOT injected
    cli_main([
        "--input", str(TK_GLM_CSV),
        "--output-dir", str(tmp_path),
        "--run-id", "no_ctx",
        "--models-yaml", models_path,
        "--model", "mock-a",
        "--dry-run",
    ])
    preview_no_ctx = (tmp_path / "no_ctx" / "dry_run_prompt_preview.txt").read_text(encoding="utf-8")
    assert "None provided." in preview_no_ctx
    assert MOCK_THEORETICAL_CONTEXT[:40] not in preview_no_ctx

    # With --mock-theoretical-context switch, mock theoretical context IS injected
    cli_main([
        "--input", str(TK_GLM_CSV),
        "--output-dir", str(tmp_path),
        "--run-id", "with_mock_ctx",
        "--models-yaml", models_path,
        "--model", "mock-a",
        "--mock-theoretical-context",
        "--dry-run",
    ])
    preview_mock_ctx = (tmp_path / "with_mock_ctx" / "dry_run_prompt_preview.txt").read_text(encoding="utf-8")
    assert MOCK_THEORETICAL_CONTEXT in preview_mock_ctx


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
        mock_theoretical_context=True,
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
        "--theoretical-context", "Custom short theoretical context.",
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


def test_comparative_neighbors_csv_batch_one_by_one_and_limit(tmp_path, models_path):
    # Verify real idea_neighbors_all.csv parses cleanly (skips # comments, groups by idea_id)
    real_grouped = load_comparison_neighbors(NEIGHBORS_ALL_CSV)
    assert "T01" in real_grouped and "T17" in real_grouped

    # Build a synthetic neighbors CSV with # comments, `abstract` column, and duplicate arxiv_id
    cmp_csv = tmp_path / "idea_neighbors_with_abstracts.csv"
    cmp_csv.write_text(
        "# EMBEDDER=gte-base-en-v1.5:cpu:st6.3.0\n"
        "# comment line\n"
        "idea_id,list,rank,arxiv_id,title,score,identified_mechanism,mechanism_source,abstract\n"
        "T01,combination_evidence,1,2110.05596,Paper One,6.15,perspective_taking,canonical_v2.1,Abstract one about perspective taking.\n"
        "T01,semantic_nearest,1,2403.08372,Paper Two,0.58,perspective_taking,canonical_v2.1,Abstract two about online incivility.\n"
        "T01,semantic_nearest,2,2110.05596,Paper One,0.52,perspective_taking,canonical_v2.1,Abstract one about perspective taking.\n"
        "T02,combination_evidence,1,2205.12652,Paper Three,6.00,warmth_spread,canonical_v2.1,Abstract three about group reciprocity.\n",
        encoding="utf-8",
    )

    grouped = load_comparison_neighbors(cmp_csv)
    # T01 deduplicates 2110.05596 -> 2 unique papers; T02 -> 1 unique paper
    assert len(grouped["T01"]) == 2
    assert grouped["T01"][0]["ref_id"] == "2110.05596"
    assert "combination_evidence" in grouped["T01"][0]["list"]
    assert "semantic_nearest" in grouped["T01"][0]["list"]
    assert grouped["T01"][0]["abstract"] == "Abstract one about perspective taking."
    assert len(grouped["T02"]) == 1

    # Missing compare-csv fails fast at sanity check, unless --skip-sanity-check is passed
    with pytest.raises(FileNotFoundError, match="compare_csv file not found"):
        cli_main([
            "--input", str(TK_GLM_CSV),
            "--output-dir", str(tmp_path),
            "--run-id", "missing_cmp_fail",
            "--models-yaml", models_path,
            "--model", "mock-a",
            "--compare-csv", str(tmp_path / "does_not_exist.csv"),
            "--limit", "2",
        ])

    cli_main([
        "--input", str(TK_GLM_CSV),
        "--output-dir", str(tmp_path),
        "--run-id", "missing_cmp",
        "--models-yaml", models_path,
        "--model", "mock-a",
        "--compare-csv", str(tmp_path / "does_not_exist.csv"),
        "--limit", "2",
        "--skip-sanity-check",
    ])
    with (tmp_path / "missing_cmp" / "reviews.csv").open("r", encoding="utf-8", newline="") as f:
        m_rows = list(csv.DictReader(f))
    assert len(m_rows) == 2
    assert not (tmp_path / "missing_cmp" / "comparisons.csv").exists()

    # Batch mode (default) + --blind-ids still resolves original T01/T02 neighbors -> 2 calls, 3 comparison rows
    cli_main([
        "--input", str(TK_GLM_CSV),
        "--output-dir", str(tmp_path),
        "--run-id", "cmp_batch",
        "--models-yaml", models_path,
        "--model", "mock-a",
        "--compare-csv", str(cmp_csv),
        "--limit", "2",
        "--blind-ids",
    ])
    batch_calls = [
        json.loads(line)
        for line in (tmp_path / "cmp_batch" / "calls.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(batch_calls) == 2
    user_prompts = "\n".join(c["messages"][1]["content"] for c in batch_calls)
    assert "Abstract one about perspective taking." in user_prompts
    assert "Abstract three about group reciprocity." in user_prompts
    with (tmp_path / "cmp_batch" / "comparisons.csv").open("r", encoding="utf-8", newline="") as f:
        cmp_rows = list(csv.DictReader(f))
    assert len(cmp_rows) == 3
    assert isinstance(json.loads(cmp_rows[0]["strengths"]), list)
    assert isinstance(json.loads(cmp_rows[0]["weaknesses"]), list)

    cmp_json = json.loads((tmp_path / "cmp_batch" / "comparisons.json").read_text(encoding="utf-8"))
    assert len(cmp_json) == 3
    assert list(cmp_json[0].keys()) == [
        "idea_id",
        "idea_title",
        "model_key",
        "repeat_idx",
        "compared_to_title",
        "compared_to_id",
        "strengths",
        "weaknesses",
    ]
    assert isinstance(cmp_json[0]["strengths"], list) and len(cmp_json[0]["strengths"]) == 2
    assert isinstance(cmp_json[0]["weaknesses"], list) and len(cmp_json[0]["weaknesses"]) == 2
    report_txt = (tmp_path / "cmp_batch" / "report.md").read_text(encoding="utf-8")
    assert "**+**" not in report_txt
    assert "    - *Strengths:*" in report_txt
    assert "    - *Weaknesses:*" in report_txt

    # Validate_review strips accidental '+' / '-' markers and preserves lists
    v_cmp = validate_review(
        {
            "comparisons": [
                {
                    "compared_to_title": "Paper X",
                    "compared_to_id": "2110.05596",
                    "strengths": ["+ Point A", "- Point B"],
                    "weaknesses": ["- Flaw 1"],
                }
            ],
            "strengths": "Solid idea",
            "weaknesses": "Minor caveat",
            "theoretical_grounding": 4,
            "methodology": 4,
            "logical_consistency": 4,
            "ethical_compliance": True,
            "decision": "keep",
            "confidence": {
                "theoretical_grounding": 4,
                "methodology": 4,
                "logical_consistency": 4,
                "ethical_compliance": 5,
                "decision": 4,
            },
        },
        expected_ref_ids=["2110.05596"],
    )
    assert v_cmp["schema_valid"]
    assert v_cmp["normalized_review"]["comparisons"][0]["strengths"] == ["Point A", "Point B"]
    assert v_cmp["normalized_review"]["comparisons"][0]["weaknesses"] == ["Flaw 1"]

    # One-by-one mode: 1 separate LLM call per neighbor paper (2 + 1 = 3 calls)
    cli_main([
        "--input", str(TK_GLM_CSV),
        "--output-dir", str(tmp_path),
        "--run-id", "cmp_one_by_one",
        "--models-yaml", models_path,
        "--model", "mock-a",
        "--compare-csv", str(cmp_csv),
        "--compare-one-by-one",
        "--limit", "2",
    ])
    obo_calls = [
        json.loads(line)
        for line in (tmp_path / "cmp_one_by_one" / "calls.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(obo_calls) == 3
    with (tmp_path / "cmp_one_by_one" / "comparisons.csv").open("r", encoding="utf-8", newline="") as f:
        obo_cmp_rows = list(csv.DictReader(f))
    assert len(obo_cmp_rows) == 3
    with (tmp_path / "cmp_one_by_one" / "idea_summary.csv").open("r", encoding="utf-8", newline="") as f:
        obo_sum = list(csv.DictReader(f))
    assert len(obo_sum) == 2

    # Combined pairwise-ready dossiers are created automatically in both batch and one-by-one modes
    for rdir in (tmp_path / "cmp_batch", tmp_path / "cmp_one_by_one"):
        dossiers = json.loads((rdir / "combined_ideas.json").read_text(encoding="utf-8"))
        jsonl_lines = [
            json.loads(line)
            for line in (rdir / "combined_ideas.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert len(dossiers) == 2
        assert len(jsonl_lines) == 2
        assert sum(d["n_comparisons"] for d in dossiers) == 3
        for d in dossiers:
            txt = d["combined_text"]
            assert "[ORIGINAL RESEARCH IDEA]" in txt
            assert "Intuition:" in txt
            assert "Mechanism:" in txt
            assert "Description:" in txt
            assert "Predicted Direction:" in txt
            assert "[STANDALONE STRENGTHS & WEAKNESSES]" in txt
            assert "[COMPARATIVE STRENGTHS & WEAKNESSES VS. RELATED LITERATURE]" in txt
            assert "arXiv:" in txt
            # Pairwise judge should not see reviewer model names by default
            assert "mock-a" not in txt

    # Optional include_reviewer_labels=True works via build_idea_dossiers
    multi_dossiers = build_idea_dossiers(tmp_path / "cmp_batch", include_reviewer_labels=True)
    assert len(multi_dossiers) == 2


def test_config_yaml_loading_cli_overrides_and_example_config(tmp_path, models_path):
    # Unknown keys fail loudly
    bad_cfg = tmp_path / "bad_config.yaml"
    bad_cfg.write_text("unknown_flag: 123\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Unknown key"):
        load_run_config(bad_cfg)

    # Valid YAML config with # comments, model list, extra_body, api_key
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        "# YAML comment should be ignored\n"
        f"input: {TK_GLM_CSV}\n"
        f"output_dir: {tmp_path}\n"
        "run_id: from_cfg\n"
        f"models_yaml: {models_path}\n"
        "models:\n"
        "  - mock-a\n"
        "  - mock-b\n"
        "limit: 2\n"
        "blind_ids: true\n"
        "api_key: cfg-secret-key-do-not-save\n"
        "extra_body:\n"
        "  chat_template_kwargs:\n"
        "    enable_thinking: false\n",
        encoding="utf-8",
    )
    loaded = load_run_config(cfg_path)
    assert loaded["models"] == ["mock-a", "mock-b"]
    assert loaded["extra_body"] == {"chat_template_kwargs": {"enable_thinking": False}}

    # CLI flags override config.yaml (--model replaces config models, --no-blind-ids overrides true, --limit 1 overrides 2)
    cli_main([
        "--config", str(cfg_path),
        "--model", "mock-a",
        "--no-blind-ids",
        "--limit", "1",
        "--run-id", "cfg_override",
    ])
    meta_txt = (tmp_path / "cfg_override" / "run_meta.json").read_text(encoding="utf-8")
    meta = json.loads(meta_txt)
    assert meta["models"] == ["mock-a"]
    assert meta["limit"] == 1
    assert meta["blind_ids"] is False
    assert "cfg-secret-key-do-not-save" not in meta_txt

    with (tmp_path / "cfg_override" / "reviews.csv").open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1
    assert rows[0]["idea_id"] == "T01"

    # Built-in example_config.yaml loads cleanly (including config-dir-relative compare_csv) and runs with mock overrides
    example_cfg = ROOT / "python" / "src" / "zeus" / "idea_scoring" / "evidence_based" / "example_config.yaml"
    ex_loaded = load_run_config(example_cfg)
    assert ex_loaded.get("models")
    assert Path(ex_loaded["compare_csv"]).name == "idea_neighbor_abstracts_by_novelty.csv"
    cli_main([
        "--config", str(example_cfg),
        "--input", str(TK_GLM_CSV),
        "--compare-csv", str(
            ROOT / "python" / "src" / "zeus" / "idea_scoring" / "embedding_novelty" / "reports" / "idea_neighbor_abstracts_by_novelty.csv"
        ),
        "--output-dir", str(tmp_path),
        "--run-id", "ex_run",
        "--models-yaml", models_path,
        "--model", "mock-a",
        "--model", "mock-b",
        "--limit", "2",
    ])
    with (tmp_path / "ex_run" / "comparisons.csv").open("r", encoding="utf-8", newline="") as f:
        ex_cmps = list(csv.DictReader(f))
    # T01 (10 unique) + T02 (10 unique) = 20 rows across 2 models = 40 comparison rows
    assert len(ex_cmps) == 40

    # Verify --limit 3 writes all 3 ideas into every output file
    cli_main([
        "--config", str(example_cfg),
        "--input", str(TK_GLM_CSV),
        "--compare-csv", str(
            ROOT / "python" / "src" / "zeus" / "idea_scoring" / "embedding_novelty" / "reports" / "idea_neighbor_abstracts_by_novelty.csv"
        ),
        "--output-dir", str(tmp_path),
        "--run-id", "limit3_run",
        "--models-yaml", models_path,
        "--model", "mock-a",
        "--limit", "3",
    ])
    with (tmp_path / "limit3_run" / "reviews.csv").open("r", encoding="utf-8", newline="") as f:
        l3_rev = list(csv.DictReader(f))
    with (tmp_path / "limit3_run" / "idea_summary.csv").open("r", encoding="utf-8", newline="") as f:
        l3_sum = list(csv.DictReader(f))
    assert {r["idea_id"] for r in l3_rev} == {"T01", "T02", "T03"}
    assert {r["idea_id"] for r in l3_sum} == {"T01", "T02", "T03"}


def test_sanity_checks_missing_files_and_endpoint_ping(tmp_path, study_path, models_path, monkeypatch):
    import copy
    import requests as req_lib
    from zeus.idea_scoring.evidence_based.io_utils import load_ideas

    # Missing CLI files fail before creating output directories
    with pytest.raises(SystemExit) as exc:
        cli_main([
            "--input", str(tmp_path / "missing_ideas.csv"),
            "--output-dir", str(tmp_path),
            "--run-id", "should_not_exist",
            "--models-yaml", models_path,
            "--model", "mock-a",
        ])
    assert exc.value.code == 1
    assert not (tmp_path / "should_not_exist").exists()

    with pytest.raises(SystemExit) as exc2:
        cli_main([
            "--input", str(TK_GLM_CSV),
            "--output-dir", str(tmp_path),
            "--run-id", "bad_models_yaml",
            "--models-yaml", str(tmp_path / "no_models.yaml"),
            "--model", "mock-a",
        ])
    assert exc2.value.code == 1
    assert not (tmp_path / "bad_models_yaml").exists()

    # Missing system prompt fails cleanly in Python API before running LLM calls
    run = zeus.start_run(study_path, root=tmp_path, run_id="sanity_api", models=models_path)
    with pytest.raises(FileNotFoundError, match="System prompt template"):
        review_ideas(
            run,
            models=["mock-a"],
            ideas_path=TK_GLM_CSV,
            system_prompt_path=tmp_path / "no_prompt.txt",
            verbose=False,
        )

    # Mocked endpoint ping cases (sandbox-independent)
    ping_state = {"mode": "conn_err"}

    class _FakeResp:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    def _fake_get(url, headers=None, timeout=None):
        assert url == "http://remote.local/v1/models"
        if ping_state["mode"] == "conn_err":
            raise req_lib.ConnectionError("connection refused")
        if ping_state["mode"] == "401":
            return _FakeResp(401, {})
        if ping_state["mode"] == "503":
            return _FakeResp(503, {})
        return _FakeResp(200, {"data": [{"id": "remote-test"}]})

    monkeypatch.setattr("zeus.idea_scoring.evidence_based.run_idea_review.requests.get", _fake_get)

    with pytest.raises(ConnectionError, match="cannot reach LLM endpoint"):
        review_ideas(
            run,
            models=["remote-test"],
            ideas_path=TK_GLM_CSV,
            limit=1,
            base_url="http://remote.local/v1",
            api_key="test-key",
            verbose=False,
        )

    ping_state["mode"] = "401"
    with pytest.raises(RuntimeError, match="authentication rejected"):
        review_ideas(
            run,
            models=["remote-test"],
            ideas_path=TK_GLM_CSV,
            limit=1,
            base_url="http://remote.local/v1",
            api_key="bad-key",
            verbose=False,
        )

    ping_state["mode"] = "503"
    with pytest.raises(ConnectionError, match="HTTP 503"):
        review_ideas(
            run,
            models=["remote-test"],
            ideas_path=TK_GLM_CSV,
            limit=1,
            base_url="http://remote.local/v1",
            api_key="ok-key",
            verbose=False,
        )

    ping_state["mode"] = "200"
    probe_run = copy.copy(run)
    probe_run.models = {"providers": dict(run.models["providers"]), "models": dict(run.models["models"])}
    reg_name = register_remote_model(
        probe_run.models,
        "remote-test",
        base_url="http://remote.local/v1",
        api_key="ok-key",
    )
    sc = run_sanity_checks(
        probe_run,
        in_path=TK_GLM_CSV,
        sys_prompt_path=DEFAULT_SYSTEM_PROMPT_PATH,
        usr_prompt_path=DEFAULT_USER_PROMPT_PATH,
        ideas=load_ideas(TK_GLM_CSV)[:1],
        model_names=[reg_name],
        dry_run=False,
        ping_endpoints=True,
    )
    assert sc["ok"] is True
    assert sc["models"][0]["status"] == "http_200"

    dry = review_ideas(
        run,
        models=["remote-test"],
        ideas_path=TK_GLM_CSV,
        limit=1,
        base_url="http://remote.local/v1",
        api_key="ok-key",
        dry_run=True,
        verbose=False,
    )
    assert dry["dry_run"] is True



def test_list_format_points_and_severity():
    """Preliminary run 2026-12-17: paragraphs with inline 'FATAL FLAW' / 'Minor notes:' labels had to be split by
    regex downstream. Lists of 3 points + a separate severity list are now kept as lists."""
    base = {"theoretical_grounding": 4, "methodology": 4, "logical_consistency": 4, "ethical_compliance": True,
            "decision": "keep", "confidence": {k: 4 for k in ("theoretical_grounding", "methodology",
                                                                "logical_consistency", "ethical_compliance", "decision")}}
    # 2026-12-18: exactly 2 + 2 points of 20 words each
    w20 = lambda t: " ".join([t] + ["word"] * 19)  # noqa: E731
    S, W = [w20("S1"), w20("S2")], [w20("W1"), "- " + w20("W2")]
    v = validate_review({**base, "strengths": S, "weaknesses": W, "weakness_severity": ["Fatal", "minor"]})
    r = v["normalized_review"]
    assert v["schema_valid"] and r["format_warnings"] == []
    assert r["strength_points"] == S and r["weakness_points"] == [w20("W1"), w20("W2")]
    assert r["weakness_severity"] == ["fatal", "minor"]
    assert r["strengths"] == " | ".join(S)                     # joined text kept for reviews.csv / report.md
    v = validate_review({**base, "strengths": [w20("S1")], "weaknesses": [w20("W1"), "Too short."]})
    assert v["schema_valid"]                                    # wrong count or length: a warning, not a re-ask
    fw = v["normalized_review"]["format_warnings"]
    assert any("asked for 2" in w for w in fw) and any("not about 20 words" in w for w in fw)
    assert v["normalized_review"]["weakness_severity"] == [None, None]
    v = validate_review({**base, "strengths": "Old paragraph.", "weaknesses": "FATAL FLAW: old paragraph."})
    assert v["schema_valid"] and v["normalized_review"]["strength_points"] == ["Old paragraph."]


def test_retry_errors_reasks_unparseable_answers(tmp_path):
    """Preliminary run 2026-12-17: T15's answer was broken JSON (error=None, schema_valid=False). --retry-errors
    skipped it, and a re-sent identical request would return the cached broken answer anyway."""
    from zeus.idea_scoring.evidence_based.io_utils import count_invalid_answers, load_completed_keys
    raw = tmp_path / "reviews_raw.jsonl"
    rows = [dict(idea_id="T15", model_key="m", repeat_idx=0, compared_to_id="", error=None, schema_valid=False),
            dict(idea_id="T14", model_key="m", repeat_idx=0, compared_to_id="", error="HTTP 400", schema_valid=False),
            dict(idea_id="T13", model_key="m", repeat_idx=0, compared_to_id="", error=None, schema_valid=True)]
    raw.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert load_completed_keys(raw, retry_errors=True) == {("T13", "m", 0, "")}
    assert load_completed_keys(raw, retry_errors=False) == {("T15", "m", 0, ""), ("T14", "m", 0, ""), ("T13", "m", 0, "")}
    assert count_invalid_answers(raw) == {("T15", "m", 0, ""): 1}
