"""The validator must pass a clean run and catch each way a stage can break the contract."""

from __future__ import annotations

import json

from conftest import rewrite_json, rewrite_jsonl

from zeus.validate import RULES, validate_run


def rules_hit(path, level="error"):
    return {f.rule for f in validate_run(path).findings if f.level == level}


def test_golden_run_is_clean(golden_run):
    report = validate_run(golden_run)
    assert report.ok, report.text()
    assert not report.warnings, report.text()


def test_every_rule_has_a_description():
    assert all(r.description for r in RULES)
    assert len({r.id for r in RULES}) == len(RULES)


def test_prereg_edited_after_data(run_copy):
    rewrite_json(run_copy / "preregistration.json", lambda d: {**d, "alpha": 0.10})
    assert "R-FROZEN" in rules_hit(run_copy)


def test_prereg_after_data_collection(run_copy):
    """Even with consistent hashes, a preregistration dated after the data is caught."""
    from zeus.contracts import Preregistration

    rewrite_json(run_copy / "preregistration.json", lambda d: {**d, "created_at": "2100-01-01T00:00:00Z"})
    new_hash = Preregistration.model_validate_json((run_copy / "preregistration.json").read_text()).content_hash()
    rewrite_jsonl(run_copy / "responses.jsonl", lambda r: {**r, "prereg_hash": new_hash})
    rewrite_json(run_copy / "analysis.json", lambda d: {**d, "prereg_hash": new_hash})
    report = validate_run(run_copy)
    assert any(f.rule == "R-FROZEN" and "before preregistration" in f.message for f in report.errors), report.text()
    assert not any("different preregistration hash" in f.message for f in report.errors)


def test_control_prompt_differs_from_treatment_prompt(run_copy):
    """The 2025 R bug: control offered 'not sure', treatments did not."""
    control_calls = set()
    rewrite_jsonl(run_copy / "responses.jsonl",
                  lambda r: (control_calls.add(r["call_id"]) or r) if r["arm_id"] == "control" else r)

    def add_not_sure(c):
        if c["call_id"] in control_calls:
            c["messages"][-1]["content"] += "\nIf you are unsure, answer 'not sure'."
        return c

    rewrite_jsonl(run_copy / "calls.jsonl", add_not_sure)
    report = validate_run(run_copy)
    assert any(f.rule == "R-FRAME" and "different outcome frames" in f.message for f in report.errors), report.text()


def test_question_wording_missing(run_copy):
    def drop_question(c):
        if c["stage"] == "silicon":
            c["messages"][-1]["content"] = c["messages"][-1]["content"].replace("best reflects", "reflects")
        return c

    rewrite_jsonl(run_copy / "calls.jsonl", drop_question)
    assert any("survey_question" in f.message for f in validate_run(run_copy).errors)


def test_edited_raw_output(run_copy):
    rewrite_jsonl(run_copy / "responses.jsonl", lambda r: {**r, "raw_text": '{"answer": 1}', "value": 1, "status": "ok"})
    assert "R-RESP" in rules_hit(run_copy)


def test_tampered_analysis_numbers(run_copy):
    def bump(d):
        d["comparisons"][0]["p"] = 0.0001
        return d

    rewrite_json(run_copy / "analysis.json", bump)
    assert "R-ANALYSIS" in rules_hit(run_copy)


def test_dropped_arm_from_analysis(run_copy):
    rewrite_json(run_copy / "analysis.json", lambda d: {**d, "comparisons": d["comparisons"][1:]})
    report = validate_run(run_copy)
    assert any("may not be dropped" in f.message for f in report.errors)


def test_missing_call_provenance(run_copy):
    rewrite_jsonl(run_copy / "ideas.jsonl", lambda r: {**r, "produced_by": {**r["produced_by"], "call_ids": ["nope"]}})
    assert "R-PROV" in rules_hit(run_copy)


def test_secret_in_run(run_copy):
    rewrite_jsonl(run_copy / "calls.jsonl", lambda c: {**c, "params": {**c["params"], "key": "sk-proj-" + "a" * 40}})
    assert "R-SECRET" in rules_hit(run_copy)


def test_short_treatment(run_copy):
    rewrite_jsonl(run_copy / "arms.jsonl", lambda a: {**a, "text": "Too short."} if a["arm_type"] == "treatment" else a)
    assert "R-ARM" in rules_hit(run_copy)


def test_ethics_flag_blocks_selection(run_copy):
    prereg = json.loads((run_copy / "preregistration.json").read_text())
    best = next(a["arm_id"] for a in prereg["arms"] if a["role"] == "best")

    def flag(r):
        if r["target_id"] == best:
            r.update(ethics_concern=True, ethics_notes="invented statistics presented as fact")
        return r

    rewrite_jsonl(run_copy / "treatment_reviews.jsonl", flag)
    assert any("ethics" in f.message for f in validate_run(run_copy).errors)


def test_rerolled_review_replicate(run_copy):
    lines = (run_copy / "idea_reviews.jsonl").read_text().splitlines()
    dup = json.loads(lines[0])
    dup["review_id"] = dup["review_id"] + "-again"
    (run_copy / "idea_reviews.jsonl").write_text("\n".join(lines + [json.dumps(dup)]) + "\n")
    assert "R-REVIEW" in rules_hit(run_copy)


def test_truncated_line_and_unknown_field(run_copy):
    with open(run_copy / "ideas.jsonl", "a") as f:
        f.write('{"idea_id": "half')
    rewrite_jsonl(run_copy / "personas.jsonl", lambda p: {**p, "favourite_colour": "blue"})
    errors = rules_hit(run_copy)
    assert {"S-JSON", "S-SCHEMA"} <= errors


def _claim(run_dir, status, **kw):
    a = json.loads((run_dir / "analysis.json").read_text())
    c = next(c for c in a["comparisons"] if c["respondent_model"] is None and c["arm_id"].endswith("-t-1"))
    claim = {"claim_id": "c1", "study_id": "toy", "analysis_id": a["analysis_id"], "arm_id": c["arm_id"],
             "respondent_model": None, "evidence_type": "silicon", "statement": "Treatment 1 raises support.",
             "effect_toward_goal": c["effect_toward_goal"], "p_adjusted": c["p_adjusted"], "status": status,
             "produced_by": {"kind": "code"}, **kw}
    (run_dir / "claims.jsonl").write_text(json.dumps(claim) + "\n")
    return c


def test_claim_status_must_follow_numbers(run_copy):
    c = _claim(run_copy, "supported")
    assert c["p_adjusted"] < 0.05 and c["effect_toward_goal"] > 0  # the fake effect is strong
    assert validate_run(run_copy).ok
    _claim(run_copy, "not_supported")
    assert "R-CLAIM" in rules_hit(run_copy)
    _claim(run_copy, "supported", evidence_type="human")
    assert "R-CLAIM" in rules_hit(run_copy)


def test_claim_cannot_inflate_effect(run_copy):
    c = _claim(run_copy, "supported")
    _claim(run_copy, "supported", effect_toward_goal=c["effect_toward_goal"] * 2)
    assert "R-CLAIM" in rules_hit(run_copy)


def test_partial_run_validates(tmp_path):
    """A team working only on step 1 can validate ideas without the rest of the pipeline."""
    from conftest import make_study

    from zeus.contracts import Idea, ProducedBy
    from zeus.store import Run

    run = Run.create(make_study(), root=tmp_path)
    run.append("ideas.jsonl", Idea(idea_id="i1", study_id="toy", title="t", mechanism="m", description="d",
                                   predicted_direction="increase", produced_by=ProducedBy(kind="human", author="team A")))
    assert validate_run(run.path).ok
