import json
import os
import re
import shutil
import subprocess

import pytest

from zeus import llm
from zeus.config import PACKAGE_DIR
from zeus.literature import _literature_provider_env
from zeus.unified import STAGES, run_unified


def manifest(run):
    return json.loads(run.path("manifest.json").read_text())


def test_progress_reports_stages_and_output_paths(tmp_path, capsys):
    run = run_unified(root=tmp_path, run_id="progress", n_ideas=1,
                      iteration_rounds=0, top_k=1, n_per_idea=1, pair_bootstrap=0)
    output = capsys.readouterr().out
    assert output.startswith(f"Run directory: {run.dir}\n")
    for stage in STAGES:
        assert f"[{stage}]" in output
    assert "[model]" in output
    assert str(run.path("ideas.parquet")) in output
    assert str(run.path("manifest.json")) in output
    assert all(str(run.path(report["tex"])) in output and str(run.path(report["bib"])) in output
               for report in manifest(run)["reports"].values())
    assert "step3_link/report.md" in output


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
        bib = run.path(report["bib"]).read_text()
        keys = re.findall(r"\\parencite\{([^}]+)\}", tex)
        assert keys and all(re.search(r"\{" + re.escape(key) + ",", bib) for key in keys)
        assert set(re.findall(r"@\w+\{([^,]+),", bib)) == set(keys)
        prompt = calls[report["call_id"]]["messages"][0]["content"]
        assert ideas.set_index("idea_id").loc[idea_id, "title"] in prompt
        assert "Arm 'control'" in prompt and "Arm 'best'" in prompt
        assert "Mock step3_link" in prompt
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
        cwd=PACKAGE_DIR / "literature_r", env=env, capture_output=True, check=False,
    )
    if result.returncode == 77:
        pytest.skip("R HTTP and JSON packages are required")
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("empty", [False, True])
def test_r_literature_handoff(tmp_path, monkeypatch, empty):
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
