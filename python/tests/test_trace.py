"""Agent-level tracing (zeus.trace): spans.jsonl, the llm spans of zeus.llm, the stage spans of zeus-run."""
import json

import pytest

import zeus
from zeus import llm, trace
from zeus.unified import run_unified


def spans(run_or_dir):
    d = getattr(run_or_dir, "dir", run_or_dir)
    return [json.loads(line) for line in (d / trace.SPANS_FILE).read_text().splitlines()]


def calls(run):
    return [json.loads(line) for line in run.path("calls.jsonl").read_text().splitlines()]


class Folder:
    def __init__(self, d):
        self.dir = d


def test_nested_spans_share_one_trace_and_name_their_parent(tmp_path):
    run = Folder(tmp_path)
    with trace.stage(run, "review"):
        with trace.agent(run, "reviewer", name="reviewer#2", model="mock-b", prompt="Rate {idea}",
                         reads=["idea:7"]) as a:
            with trace.tool(run, "novelty_index", reads=["idea:7"]):
                pass
            a.produces("review:7:r2")
    tool, agent, stage = spans(tmp_path)
    assert {s["trace_id"] for s in (tool, agent, stage)} == {stage["trace_id"]}
    assert len(stage["trace_id"]) == 32 and len(stage["span_id"]) == 16
    assert stage["parent_span_id"] is None
    assert agent["parent_span_id"] == stage["span_id"] and tool["parent_span_id"] == agent["span_id"]
    assert agent["kind"] == "agent" and agent["name"] == "reviewer#2"
    assert agent["attributes"]["gen_ai.operation.name"] == "invoke_agent"
    assert agent["attributes"]["zeus.agent.role"] == "reviewer"
    assert agent["attributes"]["zeus.agent.prompt_sha"] == trace.prompt_sha("Rate {idea}")
    assert agent["reads"] == ["idea:7"] and agent["produces"] == ["review:7:r2"]
    assert tool["attributes"]["gen_ai.tool.name"] == "novelty_index"
    assert all(s["status"] == "ok" and s["start"] <= s["end"] for s in (tool, agent, stage))


def test_a_failing_block_ends_its_span_with_the_error(tmp_path):
    run = Folder(tmp_path)
    with pytest.raises(ValueError):
        with trace.step(run, "sample"):
            raise ValueError("no population")
    span, = spans(tmp_path)
    assert span["status"] == "error" and span["error"] == "ValueError: no population"


def test_the_trace_id_survives_a_resume(tmp_path):
    with trace.step(Folder(tmp_path), "first"):
        pass
    with trace.step(Folder(tmp_path), "second"):          # a new process: a new Run object, same folder
        pass
    first, second = spans(tmp_path)
    assert first["trace_id"] == second["trace_id"]
    assert first["span_id"] != second["span_id"]
    assert trace.current() is None


def test_tracing_can_be_turned_off(tmp_path, monkeypatch):
    monkeypatch.setenv("ZEUS_TRACE", "0")
    with trace.agent(Folder(tmp_path), "reviewer") as a:
        a.produces("review:1")
    assert not (tmp_path / trace.SPANS_FILE).exists()


def test_model_calls_in_worker_threads_hang_under_the_calling_agent(tmp_path, study_path, models_path):
    run = zeus.start_run(study_path, root=tmp_path, run_id="t", models=models_path)
    msg = lambda i: [{"role": "user", "content": f"Arm {i}: any ethical concern?"}]
    jobs = [dict(model="mock-b", messages=msg(i), stage="treatment_ethics") for i in range(4)]
    jobs.append(dict(jobs[0]))                               # the same request twice in one batch
    with trace.agent(run, "ethics_reviewer", model="mock-b") as a:
        llm.chat_many(run, jobs, workers=4)
    with trace.agent(run, "ethics_reviewer", model="mock-b") as again:
        llm.chat_many(run, jobs[:2])                         # answered from calls.jsonl
    by_id = {s["span_id"]: s for s in spans(run)}
    first = [s for s in by_id.values() if s["kind"] == "llm" and s["parent_span_id"] == a.span_id]
    second = [s for s in by_id.values() if s["kind"] == "llm" and s["parent_span_id"] == again.span_id]
    assert len(first) == 5 and len(second) == 2
    assert sum(s["attributes"]["zeus.cache_hit"] for s in first) == 1
    assert all(s["attributes"]["zeus.cache_hit"] for s in second)
    logged = calls(run)
    assert len(logged) == 4
    for rec in logged:                                       # every logged call points to its span
        span = by_id[rec["span_id"]]
        assert span["parent_span_id"] == a.span_id == rec["parent_span_id"]
        assert span["attributes"]["zeus.call_id"] == rec["call_id"]
        assert span["attributes"]["gen_ai.request.model"] == rec["model_id"]
        assert rec["trace_id"] == span["trace_id"]
    assert {s["attributes"]["zeus.call_id"] for s in second} <= {r["call_id"] for r in logged}


def test_zeus_run_writes_one_stage_span_per_stage_under_its_invocation(tmp_path):
    run = run_unified(root=tmp_path, run_id="traced", n_ideas=1, iteration_rounds=0, top_k=1,
                      n_per_idea=1, pair_bootstrap=0)
    stages = json.loads(run.path("manifest.json").read_text())["stages"]
    all_spans = spans(run)
    root, = (s for s in all_spans if s["kind"] == "invocation")
    assert root["name"] == "zeus-run" and root["status"] == "ok"
    assert root["attributes"]["zeus.run_id"] == "traced"
    stage_spans = [s for s in all_spans if s["kind"] == "stage"]
    assert [s["name"] for s in stage_spans] == list(stages)
    assert all(s["parent_span_id"] == root["span_id"] for s in stage_spans)
    assert {s["name"]: s["attributes"]["zeus.stage_status"] for s in stage_spans} == stages
    stage_ids = {s["span_id"]: s["name"] for s in stage_spans}
    by_id = {s["span_id"]: s for s in all_spans if "span_id" in s}

    def stage_of(span):
        while span is not None and span["kind"] != "stage":
            span = by_id.get(span["parent_span_id"])
        return span and span["name"]

    llm_spans = [s for s in all_spans if s["kind"] == "llm"]
    assert llm_spans and all(by_id[s["parent_span_id"]]["kind"] in ("agent", "stage") for s in llm_spans)
    report_calls = [s for s in llm_spans if s["attributes"]["zeus.call_stage"] == "report_writing"]
    assert report_calls and {stage_of(s) for s in report_calls} == {"reports"}
    assert {by_id[s["parent_span_id"]]["name"] for s in report_calls} == {"reporter"}
    ids = set(by_id)
    assert all(rec["span_id"] in ids for rec in calls(run))


def test_a_resumed_zeus_run_keeps_its_trace(tmp_path):
    settings = dict(root=tmp_path, run_id="resume", n_ideas=1, iteration_rounds=0, top_k=1,
                    n_per_idea=1, pair_bootstrap=0)
    run_unified(through="ideas", **settings)
    run = run_unified(**settings)
    all_spans = spans(run)
    assert len({s["trace_id"] for s in all_spans}) == 1
    roots = [s for s in all_spans if s["kind"] == "invocation"]
    assert len(roots) == 2                                   # one invocation span per process
    replayed = [s for s in all_spans if s["kind"] == "llm" and s["attributes"]["zeus.cache_hit"]]
    assert not replayed or all(s["parent_span_id"] for s in replayed)


def test_each_job_of_a_batch_gets_its_own_agent_span(tmp_path, study_path, models_path):
    run = zeus.start_run(study_path, root=tmp_path, run_id="t", models=models_path)
    jobs = [dict(model="mock-b", stage="treatment_ethics", messages=[{"role": "user", "content": f"Arm {i}"}],
                 agent=dict(role="ethics_reviewer", group_key=f"treatment:t{i}",
                            reads=[{"entity": f"treatment:t{i}", "role": "subject"}],
                            produces=[f"ethics:t{i}"])) for i in range(3)]
    with trace.stage(run, "treatments") as st:
        llm.chat_many(run, jobs, workers=3)
    all_spans = spans(run)
    agents = [s for s in all_spans if s["kind"] == "agent"]
    assert len(agents) == 3 and all(a["parent_span_id"] == st.span_id for a in agents)
    assert sorted(a["produces"][0] for a in agents) == ["ethics:t0", "ethics:t1", "ethics:t2"]
    assert all(a["attributes"]["zeus.agent.role"] == "ethics_reviewer" for a in agents)
    assert all(a["attributes"]["gen_ai.request.model"] == "mock-b" for a in agents)
    llm_parents = {s["parent_span_id"] for s in all_spans if s["kind"] == "llm"}
    assert llm_parents == {a["span_id"] for a in agents}
    assert {a["attributes"]["zeus.call_id"] for a in agents} == {r["call_id"] for r in calls(run)}


def test_link_names_the_entities_of_a_call(tmp_path):
    run = Folder(tmp_path)
    trace.link_rows(run, [{"idea_id": "a_r0_1", "call_id": "c1"}, {"idea_id": "a_r0_2", "call_id": "c1"},
                          {"idea_id": "x", "call_id": None}], "idea", "idea_id")
    link, = [json.loads(line) for line in (tmp_path / trace.SPANS_FILE).read_text().splitlines()]
    assert link["kind"] == "link" and link["call_id"] == "c1"
    assert link["produces"] == ["idea:a_r0_1", "idea:a_r0_2"]


def test_a_full_mock_experiment_traces_who_read_what(tmp_path, population_path):
    run = run_unified(root=tmp_path, run_id="flow", n_ideas=2, iteration_rounds=0, top_k=1, n_per_idea=2,
                      pair_bootstrap=0, population=population_path, n_personas=4, room_pilot=2)
    all_spans = spans(run)
    roles = {s["attributes"].get("zeus.agent.role") for s in all_spans if s["kind"] == "agent"}
    assert {"ideator", "evidence_reviewer", "treatment_writer", "judge", "reporter", "respondent"} <= roles
    produced = {e for s in all_spans for e in s.get("produces", [])}
    produced |= {e for s in all_spans if s.get("kind") == "link" for e in s["produces"]}
    read = {r["entity"] if isinstance(r, dict) else r for s in all_spans for r in s.get("reads", [])}
    personas = {e for e in produced if e.startswith("persona:")}
    assert len(personas) == 4 and personas <= read
    assert any(e.startswith("idea:") for e in produced & read)
    assert any(e.startswith("treatment:") for e in produced & read)
    assert sum(e.startswith("response:") for e in produced) >= 4
