import json
import os
import re
import shutil
import subprocess

import pytest

from zeus import llm
from zeus.literature import WORKFLOW_ENV, Literature, _literature_provider_env
from zeus.unified import EXPERIMENT, STAGES, run_unified

PIPELINE = STAGES[:STAGES.index("reports") + 1]   # without a population the run ends with the reports


def manifest(run):
    return json.loads(run.path("manifest.json").read_text())


def test_progress_reports_stages_and_output_paths(tmp_path, capsys):
    run = run_unified(root=tmp_path, run_id="progress", n_ideas=1,
                      iteration_rounds=0, top_k=1, n_per_idea=1, pair_bootstrap=0)
    output = capsys.readouterr().out
    lines = output.splitlines()
    assert re.fullmatch(r"\[\d{2}:\d{2}:\d{2}\] Run directory: " + re.escape(str(run.dir)), lines[0])
    assert all(re.match(r"^\[\d{2}:\d{2}:\d{2}\] ", line) for line in lines)
    for stage in PIPELINE:
        assert f"[{stage}]" in output
    assert "[model]" in output
    assert str(run.path("ideas.parquet")) in output
    assert str(run.path("manifest.json")) in output
    assert all(str(run.path(report["tex"])) in output for report in manifest(run)["reports"].values())
    assert "step3_link/report.md" in output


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
    assert re.findall(r"@\w+\{([^,]+),", (concept / "step1_concept/key_papers.bib").read_text()) == ["provided_001"]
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
    assert result["stages"] == {stage: "complete" for stage in PIPELINE}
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


@pytest.mark.parametrize("ethics_reply", [None, '{"ethics_concern": true}'])
def test_treatment_review_and_design(tmp_path, monkeypatch, ethics_reply):
    """Michelle's treatment review (zeus.steps.review_treatments): ethics check, then pairwise."""
    original = llm.mock_answer

    def review(stage, key, hint):
        if stage == "treatment_ethics" and ethics_reply is not None:
            return ethics_reply
        return original(stage, key, hint)

    monkeypatch.setattr(llm, "mock_answer", review)
    run = run_unified(root=tmp_path, run_id="treatments", iteration_rounds=0, top_k=1, n_per_idea=2,
                      pair_bootstrap=0)
    result = manifest(run)
    pairs = run.read("treatment_reviews")
    ranking = run.read("treatment_ranking")
    design = run.read("design")
    report, = result["reports"].values()
    if ethics_reply is None:
        assert result["stages"]["reports"] == "complete"
        assert len(pairs) == 2
        first, second = pairs.itertuples(index=False)
        assert (first.arm_a, first.arm_b) == (second.arm_b, second.arm_a)
        assert ranking["ethics_flags"].eq(0).all() and (ranking["status"] == "accepted").sum() == 1
        assert set(design["role"]) == {"best", "worst", "placebo", "control"}
        assert report["status"] == "complete" and run.path(report["tex"]).is_file()
    else:
        assert result["stages"]["reports"] == "partial"
        assert pairs.empty
        assert ranking["ethics_flags"].eq(1).all() and set(ranking["status"]) == {"rejected"}
        assert set(design["role"]) == {"placebo", "control"}
        assert report["status"] == "missing_design" and "tex" not in report


def test_rejected_ideas_and_unreadable_pairs(tmp_path, monkeypatch):
    original = llm.mock_answer

    def review(stage, key, hint):
        if stage == "pairwise_idea_review":
            return '{"winner": "tie"}'
        if stage == "evidence_review":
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


def _workflow_interface():
    from zeus.literature import workflow_dir, workflow_interface
    try:
        return workflow_interface(workflow_dir())
    except ValueError:
        return None


# Ricsi's fork of the first workflow (v1) speaks the ZEUS_LITERATURE_* variables; the pinned v2 does not
# (its adapter is tested without R in test_literature_workflow.py, and its own offline test below).
needs_workflow = pytest.mark.skipif(
    not shutil.which("Rscript") or _workflow_interface() != "v1",
    reason=f"{WORKFLOW_ENV} (a checkout of the v1 literature workflow) and Rscript are required",
)
needs_workflow_v2 = pytest.mark.skipif(
    not shutil.which("Rscript") or _workflow_interface() != "v2",
    reason="Rscript and Levente's workflow v2 (python tools/fetch_literature_workflow.py) are required",
)


@needs_workflow_v2
def test_the_pinned_workflow_passes_its_own_offline_test(tmp_path):
    """Levente's tests/test_offline.R: unit checks and a whole step 1 with mock answers and no network."""
    from zeus.literature import workflow_dir
    root = workflow_dir()
    packages = subprocess.run(
        ["Rscript", "-e", 'p <- c("httr","jsonlite","dplyr","purrr","tibble","tidyr","xml2","Matrix","curl","pdftools"); '
         'quit(status=as.integer(!all(vapply(p, requireNamespace, logical(1), quietly=TRUE))))'],
        capture_output=True, check=False,
    )
    if packages.returncode:
        pytest.skip("the workflow's R packages are required (its README.md lists them)")
    copy = tmp_path / "workflow"                                     # a copy: the checkout stays as it is
    shutil.copytree(root, copy, ignore=shutil.ignore_patterns("output", ".key", ".env", "*_key"))
    (copy / ".key").write_text("offline-test\n")                    # any key: OFFLINE=1 sends nothing
    result = subprocess.run(["Rscript", "tests/test_offline.R"], cwd=copy, capture_output=True, text=True,
                            timeout=600, env=dict(os.environ, LLM_MOCK="1", OFFLINE="1"))
    assert result.returncode == 0 and "FAIL" not in result.stdout, result.stdout[-3000:] + result.stderr[-3000:]


@needs_workflow
def test_r_literature_uses_gateway_auth_header():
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
        cwd=os.environ[WORKFLOW_ENV], env=env, capture_output=True, check=False,
    )
    if result.returncode == 77:
        pytest.skip("R HTTP and JSON packages are required")
    assert result.returncode == 0, result.stderr


@needs_workflow
@pytest.mark.parametrize("empty", [False, True])
def test_r_literature_handoff(tmp_path, monkeypatch, empty, capsys):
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


def test_the_silicon_experiment_runs_after_the_reports(tmp_path, population_path):
    """Step 1.9: with a population, zeus-run goes on from the registered report to the sample, the room
    check, the respondents and the analysis, each a stage with its checkpoint and its handoff checks."""
    settings = dict(root=tmp_path, run_id="experiment", n_ideas=1, iteration_rounds=0, top_k=1, n_per_idea=2,
                    pair_bootstrap=0, max_calls=400, population=str(population_path), n_personas=12, room_pilot=5)
    sampled = run_unified(through="sample", **settings)
    assert manifest(sampled)["stages"] == {**{s: "complete" for s in PIPELINE}, "sample": "complete"}
    personas = sampled.read("personas")
    assert len(personas) == 12 and personas["persona_id"].is_unique and personas.shape[1] > 2

    run = run_unified(**settings)                                            # resumes; through = analysis
    result = manifest(run)
    assert result["stages"] == {stage: "complete" for stage in STAGES}
    assert set(result["room_flags"]) == {"floor", "exceeds_room"}
    design, responses = run.read("design"), run.read("responses")
    assert set(responses["arm_id"]) == set(design["arm_id"]) and len(responses) == 12 * len(design)
    assert set(responses["status"]) == {"ok"} and responses["code"].between(1, len(run.study["response_options"])).all()
    room = run.read("room_check")
    assert set(room["arm_id"]) == set(design["arm_id"]) - {"control"} and (room["n_pilot"] == 5).all()
    analysis = run.read("analysis")
    assert set(analysis["arm_id"]) == set(design["arm_id"]) - {"control"}
    assert {"bf", "bf_conclusion", "p_holm", "effect_toward_goal"} <= set(analysis.columns)
    assert len(run.read("arm_summary")) == len(design)
    assert list(run.dir.glob("plots/*.png"))
    assert not list(run.dir.rglob("*.csv"))                                  # typed Parquet only

    calls = manifest(run)["model_calls"]
    again = run_unified(**settings)                                          # replay: nothing new is sent
    assert manifest(again)["model_calls"] == calls
    assert again.read("analysis").equals(analysis)


def test_the_experiment_needs_a_population(tmp_path, population_path):
    with pytest.raises(ValueError, match="need population"):
        run_unified(root=tmp_path, run_id="a", respondents=["mock-a"])
    with pytest.raises(ValueError, match="needs population"):
        run_unified(root=tmp_path, run_id="b", through="analysis")
    with pytest.raises(ValueError, match="respondent_design"):
        run_unified(root=tmp_path, run_id="c", population=str(population_path), respondent_design="mixed")


def test_a_module_test_reruns_only_its_stage_on_a_copy(tmp_path):
    from zeus.unified import fork_run
    source = run_unified(root=tmp_path, run_id="source", n_ideas=1, iteration_rounds=0, top_k=1,
                         n_per_idea=1, pair_bootstrap=0)
    ideas_before = source.read("ideas")
    copied = fork_run(source.dir, tmp_path / "test", "treatments")
    assert copied == len(source.path("calls.jsonl").read_text().splitlines())
    fork = manifest_of(tmp_path / "test")
    assert list(fork["stages"]) == ["setup", "concept", "ideas", "review"]
    assert not (tmp_path / "test" / "treatments.parquet").exists()
    assert not (tmp_path / "test" / "reports").exists()
    # Another generator for the treatments only: earlier stages replay, the treatments are new.
    run = run_unified(root=tmp_path, run_id="test", n_ideas=1, iteration_rounds=0, top_k=1, n_per_idea=1,
                      pair_bootstrap=0, generators=["mock-b"], report_model="mock-a", through="treatments")
    result = manifest(run)
    assert result["stages"]["treatments"] == "complete" and "reports" not in result["stages"]
    assert result["fork"]["sealed"] and result["fork"]["stage"] == "treatments"
    assert run.read("ideas").equals(ideas_before)
    calls = [json.loads(line) for line in run.path("calls.jsonl").read_text().splitlines()]
    new = calls[copied:]
    assert new and all(call["stage"].startswith(("treatment", "placebo")) for call in new)
    assert {call["model"] for call in new if call["stage"] in {"treatments", "placebo"}} == {"mock-b"}
    # The source run is untouched.
    assert manifest(source)["stages"]["reports"] == "complete"


def test_a_module_test_needs_the_earlier_stages(tmp_path):
    from zeus.unified import fork_run
    source = run_unified(root=tmp_path, run_id="half", n_ideas=1, iteration_rounds=0, top_k=1,
                         n_per_idea=1, pair_bootstrap=0, through="ideas")
    with pytest.raises(ValueError, match="has not completed review"):
        fork_run(source.dir, tmp_path / "t", "treatments")
    with pytest.raises(ValueError, match="cannot be tested on its own"):
        fork_run(source.dir, tmp_path / "t", "concept")


def manifest_of(path):
    return json.loads((path / "manifest.json").read_text())


def test_prior_free_and_literature_based_ideas(tmp_path):
    """The idea diagram: ideas from the literature and prior-free ideas (no literature in the prompt), side by side;
    every idea then gets its own literature review."""
    run = run_unified(root=tmp_path, n_ideas=1, iteration_rounds=0, top_k=1, pair_bootstrap=0, through="review",
                      idea_sources=["literature", "prior_free"])
    ideas = run.read("ideas")
    ids = list(ideas["idea_id"])
    assert any("_r0_" in i for i in ids) and any("_pf_" in i for i in ids)
    assert manifest(run)["stages"]["ideas"] == "complete"
    assert len(run.read("evidence")) == 1 + len(ids)                     # the concept, and one review per idea
    calls = [json.loads(line) for line in run.path("calls.jsonl").read_text().splitlines()]
    texts = [json.dumps(c.get("messages") or c.get("input") or c, ensure_ascii=False) for c in calls if str(c.get("stage", "")).startswith("ideas")]
    assert any("prior-free" in t for t in texts) and any("prior-free" not in t for t in texts)
    again = run_unified(root=tmp_path, run_id=run.dir.name, n_ideas=1, iteration_rounds=0, top_k=1, pair_bootstrap=0, through="review",
                        idea_sources=["literature", "prior_free"])
    assert list(again.read("ideas")["idea_id"]) == ids                    # a resumed run keeps both sets


def test_unknown_idea_source_is_refused(tmp_path):
    with pytest.raises(ValueError, match="idea_sources"):
        run_unified(root=tmp_path, n_ideas=1, iteration_rounds=0, top_k=1, pair_bootstrap=0, through="ideas", idea_sources=["dreams"])
