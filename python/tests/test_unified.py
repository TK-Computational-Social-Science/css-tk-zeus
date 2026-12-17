import json
import os
import re
import shutil
import subprocess

import pytest

from zeus import llm
from zeus.config import DEFAULT_LITERATURE_REVISION, DV_LIT_REVIEW_FILE, PACKAGE_DIR
from zeus.literature import Literature, _literature_provider_env
from zeus.report_writing import _read_bibliographies
from zeus.unified import STAGES, run_unified


def manifest(run):
    return json.loads(run.path("manifest.json").read_text())


def test_progress_reports_stages_and_output_paths(tmp_path, capsys):
    run = run_unified(root=tmp_path, run_id="progress", n_ideas=1,
                      iteration_rounds=0, top_k=1, n_per_idea=1, pair_bootstrap=0)
    output = capsys.readouterr().out
    lines = output.splitlines()
    assert re.fullmatch(r"\[\d{2}:\d{2}:\d{2}\] Run directory: " + re.escape(str(run.dir)), lines[0])
    assert all(re.match(r"^\[\d{2}:\d{2}:\d{2}\] ", line) for line in lines)
    for stage in STAGES:
        assert f"[{stage}]" in output
    assert "[model]" in output
    assert str(run.path("ideas.parquet")) in output
    assert str(run.path("manifest.json")) in output
    assert all(str(run.path(report["tex"])) in output for report in manifest(run)["reports"].values())
    assert "step3_link/report.md" in output


@pytest.mark.parametrize("local_review", [False, True])
def test_live_copies_existing_literature_by_default(tmp_path, monkeypatch, local_review):
    monkeypatch.setattr(Literature, "_run_r", lambda *args: pytest.fail("unexpected literature request"))
    root = PACKAGE_DIR.parents[2]
    source = root / "literature_review_affective_polarization.md"
    study = "affective_polarization"
    if local_review:
        study = tmp_path / "study.yaml"
        study.write_bytes((root / "examples" / "phoneless_schools" / "study.yaml").read_bytes())
        source = tmp_path / "literature_review.md"
        source.write_text("# Review\nProvided background for this study.\n", encoding="utf-8")

    run = run_unified(study, mode="live", generators=["tk-qwen"], reviewers=["tk-gemma"],
                      pairwise_judges=["tk-gemma"], root=tmp_path / "runs", through="concept")
    assert run.path(DV_LIT_REVIEW_FILE).read_bytes() == source.read_bytes()
    settings = json.loads(run.path("run_settings.json").read_text())
    assert settings["literature_backend"] == "provided"
    assert manifest(run)["model_calls"] == 0
    assert not run.path("literature_search_requests.jsonl").exists()
    evidence = run.read("evidence").iloc[0]
    provenance = json.loads((run.dir / evidence["directory"] / "manifest.json").read_text())
    assert provenance["source_revision"] == (None if local_review else DEFAULT_LITERATURE_REVISION)


def test_live_search_requires_explicit_opt_in_for_study_without_review(tmp_path):
    settings = dict(mode="live", generators=["tk-qwen"], reviewers=["tk-gemma"],
                    pairwise_judges=["tk-gemma"], root=tmp_path, through="setup")
    with pytest.raises(ValueError, match="No literature Markdown.*phoneless_schools"):
        run_unified("phoneless_schools", **settings)
    run = run_unified("phoneless_schools", literature_backend="r-v2", **settings)
    assert json.loads(run.path("run_settings.json").read_text())["literature_backend"] == "r-v2"
    assert not run.path(DV_LIT_REVIEW_FILE).exists()
    assert manifest(run)["model_calls"] == 0


def test_provided_background_avoids_search_and_preserves_coverage(tmp_path, monkeypatch):
    source = tmp_path / "background.md"
    source.write_text("# Background\nUnchecked draft.\n\n## References\n\n"
                      "Example, A. 2024. A study & its limits. https://doi.org/10.1/example\n")
    monkeypatch.setattr(Literature, "_run_r", lambda *args: pytest.fail("unexpected literature request"))
    settings = dict(root=tmp_path, run_id="provided", literature_backend="provided",
                    literature_source=source, literature_source_url="https://example.test/review",
                    literature_source_revision="abc123", n_ideas=2, iteration_rounds=0,
                    top_k=1, n_per_idea=1, pair_bootstrap=0)
    run = run_unified(**settings)
    assert manifest(run)["stages"]["reports"] == "complete"
    assert run.path("literature_review_dependent_variable.md").read_bytes() == source.read_bytes()
    assert "Unchecked draft." in run.path("literature_review.md").read_text()
    report, = manifest(run)["reports"].values()
    calls = [json.loads(line) for line in run.path("calls.jsonl").read_text().splitlines()]
    report_call, = (call for call in calls if call["call_id"] == report["call_id"])
    assert source.read_text() in report_call["messages"][0]["content"]
    assert "plain author-year text" in " ".join(report_call["messages"][0]["content"].split())
    assert not run.path("literature_search_requests.jsonl").exists()
    assert not run.path("literature_llm_requests.jsonl").exists()
    assert len(run.read("pairwise_judgments")) == 2
    rows = run.read("evidence")
    assert len(rows) == 3 and set(rows["status"]) == {"partial"}
    concept = run.dir / rows.loc[rows["scope"] == "study", "directory"].iloc[0]
    record = json.loads((concept / "manifest.json").read_text())
    assert record["source_revision"] == "abc123" and record["source_url"] == "https://example.test/review"
    summary = (concept / "step1_concept/report.md").read_text()
    assert "unchecked" in summary.lower() and "[provided_001]" in summary
    assert set(_read_bibliographies([concept / "step1_concept/key_papers.bib"])) == {"provided_001"}
    for directory in rows.loc[rows["scope"] == "idea", "directory"]:
        assert "No predictor-specific literature was supplied" in (run.dir / directory / "step2_predictor/report.md").read_text()
        assert "No predictor–outcome link literature was supplied" in (run.dir / directory / "step3_link/report.md").read_text()
    source.write_text(source.read_text() + "changed\n")
    with pytest.raises(ValueError, match="run settings or study changed"):
        run_unified(**settings)


def test_complete_mock_run_and_resume(tmp_path):
    settings = dict(root=tmp_path, run_id="mock", pair_bootstrap=4)
    partial = run_unified(through="ideas", **settings)
    assert manifest(partial)["stages"] == {stage: "complete" for stage in STAGES[:3]}
    assert manifest(partial)["model_calls"] == 2

    run = run_unified(**settings)
    result = manifest(run)
    assert result["stages"] == {stage: "complete" for stage in STAGES}
    assert result["review_round"] == 1
    assert result["iteration_stop"] == "round_cap"
    assert "michelle" in result["source_revisions"]

    ideas = run.read("ideas")
    assert ideas["round"].tolist() == [0, 0, 1]
    revision = ideas[ideas["round"] == 1].iloc[0]
    assert revision["parent_idea_id"] in set(ideas["idea_id"])
    assert revision["parent_revision"] == 1
    assert set(ideas["predicted_direction"]) == {"decrease"}
    evidence = run.read("evidence")
    assert len(evidence[evidence["scope"] == "study"]) == 1
    assert set(evidence["idea_id"].dropna()) == set(ideas["idea_id"])

    scores = run.read("idea_scores")
    assert set(scores["method"]) == {"evidence", "bradley_terry", "embedding_novelty"}
    assert set(scores["review_round"]) == {0, 1}
    comparisons = run.read("pairwise_judgments")
    assert len(comparisons) == 6
    assert set(zip(comparisons["first"], comparisons["second"])) == set(zip(comparisons["second"], comparisons["first"]))
    assert comparisons["status"].eq("ok").all()

    assert len(result["reports"]) == len(result["selected_ideas"]) == 2
    assert set(run.read("design")["idea_id"].dropna()) == set(result["selected_ideas"])
    calls = {call["call_id"]: call for line in run.path("calls.jsonl").read_text().splitlines()
             if (call := json.loads(line))}
    treatments = [call["messages"][1]["content"] for call in calls.values() if call["stage"] == "treatments"]
    assert treatments and all("genuinely distinct alternative treatment texts" in prompt
                              and "campaign slogans" in prompt for prompt in treatments)
    placebo, = (call["messages"][1]["content"] for call in calls.values() if call["stage"] == "placebo")
    assert "natural, plain language that a general-population respondent understands" in placebo
    assert "invented facts, statistics, studies, named characters, quotes, or endorsements" in placebo
    report_calls = set()
    for idea_id, report in result["reports"].items():
        tex = run.path(report["tex"]).read_text()
        assert r"\begin{document}" in tex
        assert not run.path(report["tex"]).with_suffix(".bib").exists()
        assert "bib" not in report
        prompt = calls[report["call_id"]]["messages"][0]["content"]
        assert ideas.set_index("idea_id").loc[idea_id, "title"] in prompt
        assert "Arm 'control'" in prompt and "Arm 'best'" in prompt
        assert "Mock step1_concept" in prompt
        assert "Mock step3_link" not in prompt
        report_calls.add(report["call_id"])
    assert len(report_calls) == 2
    assert not list(run.dir.rglob("*.csv"))
    before = run.path("calls.jsonl").read_bytes()
    resumed = run_unified(**settings)
    assert resumed.path("calls.jsonl").read_bytes() == before
    assert manifest(resumed) == result


def test_budget_checkpoint_can_resume(tmp_path):
    settings = dict(root=tmp_path, run_id="budget", n_ideas=1, iteration_rounds=0,
                    pair_bootstrap=0, idea_novelty_attempts=1)
    interrupted = run_unified(max_calls=1, **settings)
    assert manifest(interrupted)["stages"]["ideas"] == "budget_exhausted"
    assert manifest(interrupted)["model_calls"] == 1
    resumed = run_unified(max_calls=30, **settings)
    assert manifest(resumed)["stages"]["reports"] == "complete"
    assert set(resumed.read("idea_scores").query("method == 'bradley_terry'")["status"]) == {"insufficient"}


@pytest.mark.parametrize(("ethics_reply", "pairwise_failure"), [
    (None, None),
    ("{}", None),
    ('{"ethics_concern":true}', None),
    (None, "recover"),
    (None, "exhaust"),
])
def test_r_treatment_review_and_resume(tmp_path, monkeypatch, ethics_reply, pairwise_failure):
    if not shutil.which("Rscript"):
        pytest.skip("Rscript is required")
    jsonlite = subprocess.run(
        ["Rscript", "-e", 'quit(status=as.integer(!requireNamespace("jsonlite", quietly=TRUE)))'],
        check=False,
    )
    if jsonlite.returncode:
        pytest.skip("R jsonlite is required")

    original = llm.mock_answer
    pairwise_calls = []

    def review(stage, key, hint):
        if stage == "treatment_ethics" and ethics_reply is not None:
            return ethics_reply
        if stage == "treatment_pairwise_review":
            pairwise_calls.append(key)
            if pairwise_failure == "exhaust" or (pairwise_failure == "recover" and len(pairwise_calls) <= 2):
                return '{"winner_mechanism":"A","winner_purity":"A","winner":"A","reason":"Broken")}'
        return original(stage, key, hint)

    monkeypatch.setattr(llm, "mock_answer", review)
    settings = dict(root=tmp_path, run_id="r-treatment", treatment_backend="r", structured_outputs=True,
                    iteration_rounds=0, top_k=1, n_per_idea=2, pair_bootstrap=0)
    if ethics_reply is None and pairwise_failure != "exhaust":
        initial_budget = 12 if pairwise_failure == "recover" else 10
        interrupted = run_unified(max_calls=initial_budget, **settings)
        assert manifest(interrupted)["stages"]["treatments"] == "budget_exhausted"
        assert manifest(interrupted)["model_calls"] == initial_budget
        assert not interrupted.path("treatments.parquet").exists()
    run = run_unified(max_calls=20, **settings)
    pairs = run.read("treatment_pairwise_judgments")
    design = run.read("design")
    result = manifest(run)
    if ethics_reply is None and pairwise_failure != "exhaust":
        assert result["stages"]["reports"] == "complete"
        assert result["model_calls"] == (17 if pairwise_failure == "recover" else 15)
        assert len(pairs) == 2 and set(pairs["winner"]) == {"TIE"}
        first, second = pairs.itertuples(index=False)
        assert (first.arm_a, first.arm_b) == (second.arm_b, second.arm_a)
        assert set(design["role"]) == {"best", "worst", "placebo", "control"}
        report, = result["reports"].values()
        assert report["status"] == "complete" and run.path(report["tex"]).is_file()
        calls = [json.loads(line) for line in run.path("calls.jsonl").read_text().splitlines()]
        final = next(call for call in calls if call["call_id"] == report["call_id"])
        assert final["json_valid"] is True and final["response_format"]["type"] == "json_schema"
    elif pairwise_failure == "exhaust":
        assert result["stages"]["reports"] == "partial"
        assert len(pairwise_calls) == len(set(pairwise_calls)) == 6
        assert len(pairs) == 2 and set(pairs["winner"]) == {"UNREADABLE"}
        report, = result["reports"].values()
        assert report["status"] == "missing_design" and "tex" not in report
    else:
        assert result["stages"]["reports"] == "partial"
        assert pairs.empty
        assert set(design["role"]) == {"placebo", "control"}
        assert set(run.read("treatment_reviews")["decision"]) == {
            "unreadable" if ethics_reply == "{}" else "reject"
        }


def test_rejected_ideas_and_unreadable_pairs(tmp_path, monkeypatch):
    original = llm.mock_answer

    def review(stage, key, hint):
        if stage == "pairwise_idea_review":
            return '{"winner": "tie"}'
        if stage == "ideas_review":
            rejected = json.loads(original(stage, key, hint))
            rejected.update(decision="reject", ethical_compliance=False)
            return json.dumps(rejected)
        return original(stage, key, hint)

    monkeypatch.setattr(llm, "mock_answer", review)
    run = run_unified(root=tmp_path, iteration_rounds=0)
    assert manifest(run)["stages"]["reports"] == "no_eligible_ideas"
    assert not run.path("treatments.parquet").exists()
    assert set(run.read("selection_feedback")["status"]) == {"rejected"}
    assert set(run.read("pairwise_judgments")["status"]) == {"unreadable"}
    assert set(run.read("idea_scores").query("method == 'bradley_terry'")["status"]) == {"disconnected"}


def test_r_literature_uses_gateway_auth_header():
    if not shutil.which("Rscript"):
        pytest.skip("Rscript is required")
    uri = "https://gateway.example/v1"
    env = dict(os.environ, ZEUS_LITERATURE_BASE_URL=f"{uri}/chat/completions/",
               ZEUS_LITERATURE_API_KEY="fixture-key", ZEUS_LITERATURE_MODEL="fixture-model",
               BIFROST_BASE_URL=uri, ZEUS_LITERATURE_MOCK="0", ZEUS_LLM_LOG="")
    providers = {"bifrost": {
        "base_url_env": "BIFROST_BASE_URL",
        "auth_header": "x-bf-vk",
        "auth_prefix": "",
        "headers": {"x-bf-passthrough-extra-params": "true"},
    }}
    env.update(_literature_provider_env(providers, env))
    result = subprocess.run(
        ["Rscript", "-e", '''
        if (!requireNamespace("httr", quietly = TRUE) || !requireNamespace("jsonlite", quietly = TRUE))
          quit(status = 77L)
        source("R/llm.R")
        POST <- function(url, headers, ...) {
          stopifnot(
            identical(url, "https://gateway.example/v1/chat/completions"),
            identical(headers$headers[["x-bf-vk"]], "fixture-key"),
            identical(headers$headers[["x-bf-passthrough-extra-params"]], "true"),
            !("Authorization" %in% names(headers$headers))
          )
          stop("mock endpoint reached", call. = FALSE)
        }
        tryCatch(llm_json("fixture prompt", list()), error = function(err) {
          if (!identical(conditionMessage(err), "mock endpoint reached")) stop(err)
        })
        '''],
        cwd=PACKAGE_DIR / "literature_r" / "v1", env=env, capture_output=True, check=False,
    )
    if result.returncode == 77:
        pytest.skip("R HTTP and JSON packages are required")
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("empty", [False, True])
def test_r_literature_handoff(tmp_path, monkeypatch, empty, capsys):
    if not shutil.which("Rscript"):
        pytest.skip("Rscript is required")
    packages = subprocess.run(
        ["Rscript", "-e", 'p <- c("httr","jsonlite","dplyr","purrr","tibble","tidyr"); '
         'quit(status=as.integer(!all(vapply(p, requireNamespace, logical(1), quietly=TRUE))))'],
        capture_output=True, check=False,
    )
    if packages.returncode:
        pytest.skip("R literature packages are required")
    monkeypatch.setenv("ZEUS_LITERATURE_MOCK_EMPTY", "1" if empty else "0")
    run = run_unified(root=tmp_path, literature_backend="r-mock", n_ideas=1,
                      iteration_rounds=0, top_k=1, pair_bootstrap=0)
    assert re.search(r"(?m)^\[\d{2}:\d{2}:\d{2}\] \[literature R\]", capsys.readouterr().out)
    assert manifest(run)["stages"]["reports"] == "complete"
    evidence = run.read("evidence")
    assert len(evidence) == 2
    assert set(evidence["status"]) == ({"empty"} if empty else {"complete"})
    assert len(list(run.dir.rglob("coded_studies.parquet"))) == 1
    assert (run.dir / "literature_search_requests.jsonl").is_file()
    requests = [json.loads(line) for line in run.path("literature_llm_requests.jsonl").read_text().splitlines()]
    answers = [json.loads(line) for line in run.path("literature_llm_answers.jsonl").read_text().splitlines()]
    assert len(requests) == len(answers) == (4 if empty else 5)
    assert {row["request_id"] for row in requests} == {row["request_id"] for row in answers}
    assert not list(run.dir.rglob("*.csv"))


def test_prescreen_gates_literature_and_resumes(tmp_path, monkeypatch):
    original = llm.mock_answer
    replies = iter([
        dict(ethical_pass=False, confidence=4, reasoning="Requires deception."),
        dict(ethical_pass=True, reasoning="Missing confidence."),
        dict(ethical_pass=True, confidence=4, reasoning="Meets the guidelines."),
    ])

    def respond(stage, key, hint):
        if stage == "ethical_prescreening":
            return json.dumps(next(replies))
        return original(stage, key, hint)

    monkeypatch.setattr(llm, "mock_answer", respond)
    settings = dict(root=tmp_path, run_id="screen", n_ideas=3, workers=1, iteration_rounds=0,
                    reviewers=["mock-a"], prescreen_model="mock-b")
    before = run_unified(max_calls=2, **settings)
    assert manifest(before)["stages"]["review"] == "budget_exhausted"
    assert before.read("idea_prescreening").empty

    partial = run_unified(max_calls=5, **settings)
    assert manifest(partial)["stages"]["review"] == "budget_exhausted"
    screen_bytes = partial.path(".ethical-prescreening/ethical_prescreening.jsonl").read_bytes()
    run = run_unified(max_calls=40, **settings)
    assert run.path(".ethical-prescreening/ethical_prescreening.jsonl").read_bytes() == screen_bytes
    decisions = run.read("selection_feedback").set_index("idea_id")
    assert decisions["status"].to_dict() == {
        "mock-a_r0_1": "rejected", "mock-a_r0_2": "pending", "mock-a_r0_3": "selected",
    }
    assert set(run.read("idea_prescreening")["model"]) == {"mock-b"}
    assert set(run.read("evidence")["idea_id"].dropna()) == {"mock-a_r0_3"}
    assert set(run.read("idea_reviews")["idea_id"]) == {"mock-a_r0_3"}
    assert set(manifest(run)["reports"]) == {"mock-a_r0_3"}


@pytest.mark.parametrize("empty", [False, True])
def test_r_v2_caps_and_resumes(tmp_path, monkeypatch, empty):
    if not shutil.which("Rscript"):
        pytest.skip("Rscript is required")
    ready = subprocess.run(
        ["Rscript", "-e",
         'quit(status=as.integer(!all(vapply(c("httr","jsonlite","dplyr","purrr","tibble","tidyr",'
         '"curl","pdftools","xml2"), requireNamespace, logical(1), quietly=TRUE))))'],
        check=False,
    )
    if ready.returncode:
        pytest.skip("R v2 literature dependencies are required")

    monkeypatch.setenv("ZEUS_LITERATURE_MOCK_EMPTY", "1" if empty else "0")
    settings = dict(root=tmp_path, run_id="r-v2", literature_backend="r-v2-mock", n_ideas=1,
                    iteration_rounds=0, max_code=1)
    model_stop = run_unified(through="concept", max_calls=0, max_search_requests=0, **settings)
    assert manifest(model_stop)["stages"]["concept"] == "budget_exhausted"
    assert manifest(model_stop)["model_calls"] == 0
    search_stop = run_unified(through="concept", max_calls=1, max_search_requests=0, **settings)
    assert manifest(search_stop)["stages"]["concept"] == "budget_exhausted"
    assert manifest(search_stop)["model_calls"] == 1
    assert not search_stop.path("literature_search_requests.jsonl").exists()

    run = run_unified(max_calls=100, max_search_requests=80, **settings)
    m = manifest(run)
    assert m["stages"]["reports"] == "complete"
    evidence = run.read("evidence")
    concept = run.path(evidence.loc[evidence["scope"].eq("study"), "directory"].item())
    result = json.loads((concept / "step1_concept" / "result.json").read_text())
    assert result["explanations"]["n_coded"] == (0 if empty else 1)
    if empty:
        assert set(evidence["status"]) == {"empty"}
    assert (concept / "step1_concept" / result["explanations"]["files"]["findings"]).is_file()
    assert len(run.read("idea_prescreening")) == 1
    client_logs = ["calls.jsonl", "literature_llm_requests.jsonl", "literature_search_requests.jsonl"]
    orig = {path: run.path(path).read_bytes() for path in client_logs}
    resumed = run_unified(max_calls=100, max_search_requests=80, **settings)
    assert {path: resumed.path(path).read_bytes() for path in client_logs} == orig


def test_all_prescreens_blocked_stop_before_idea_evidence(tmp_path, monkeypatch):
    original = llm.mock_answer

    def respond(stage, key, hint):
        if stage == "ethical_prescreening":
            return '{"ethical_pass": false, "confidence": 4, "reasoning": "Requires deception."}'
        return original(stage, key, hint)

    monkeypatch.setattr(llm, "mock_answer", respond)
    run = run_unified(root=tmp_path, n_ideas=1, iteration_rounds=0)
    assert manifest(run)["stages"]["reports"] == "no_eligible_ideas"
    assert run.read("evidence")["scope"].tolist() == ["study"]
    assert run.read("selection_feedback")["status"].tolist() == ["rejected"]
    assert run.read("idea_scores").empty
