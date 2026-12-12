from __future__ import annotations

import json

import jsonschema
import pytest
from conftest import make_study
from pydantic import ValidationError

from zeus.contracts import (
    RUN_FILES,
    Arm,
    Idea,
    PreregArm,
    Preregistration,
    ProducedBy,
    Review,
    Score,
    SiliconResponse,
    StudySpec,
    export_json_schemas,
)
from zeus.store import FrozenArtifactError, Run


def study_dict(**kw):
    d = make_study().model_dump(mode="json")
    d.update(kw)
    return d


def test_concept_definition_max_100_words():
    StudySpec.model_validate(study_dict(concept_definition="w " * 100))
    with pytest.raises(ValidationError, match="at most 100"):
        StudySpec.model_validate(study_dict(concept_definition="w " * 101))


@pytest.mark.parametrize("opts,nonsub,msg", [
    ([{"code": 1, "label": "A"}, {"code": 1, "label": "B"}], [], "duplicate response option codes"),
    ([{"code": 1, "label": "A"}, {"code": 2, "label": "a"}], [], "duplicate response option labels"),
    ([{"code": 1, "label": "A"}, {"code": 2, "label": "B"}], [3], "not option codes"),
    ([{"code": 1, "label": "A"}, {"code": 9, "label": "Not sure"}], [9], "two substantive"),
])
def test_response_options(opts, nonsub, msg):
    with pytest.raises(ValidationError, match=msg):
        StudySpec.model_validate(study_dict(response_options=opts, nonsubstantive_codes=nonsub))


@pytest.mark.parametrize("higher_is_more,direction,sign", [(True, "increase", 1), (True, "decrease", -1),
                                                           (False, "increase", -1), (False, "decrease", 1)])
def test_goal_sign(higher_is_more, direction, sign):
    assert StudySpec.model_validate(study_dict(higher_is_more=higher_is_more, direction=direction)).goal_sign() == sign


def test_unknown_fields_rejected_but_meta_allowed():
    with pytest.raises(ValidationError, match="Extra inputs"):
        StudySpec.model_validate(study_dict(favourite_model="x"))
    assert StudySpec.model_validate(study_dict(meta={"favourite_model": "x"})).meta["favourite_model"] == "x"


def test_llm_provenance_needs_call_ids():
    with pytest.raises(ValidationError, match="call_id"):
        ProducedBy(kind="llm")
    ProducedBy(kind="human", author="team A")


def test_true_control_has_no_text():
    pb = ProducedBy(kind="code")
    Arm(arm_id="c", study_id="s", arm_type="control", produced_by=pb)
    with pytest.raises(ValidationError, match="true control"):
        Arm(arm_id="c", study_id="s", arm_type="control", text="hello", produced_by=pb)
    with pytest.raises(ValidationError, match="idea_id"):
        Arm(arm_id="t", study_id="s", arm_type="treatment", text="hello", produced_by=pb)


def test_score_range_and_review_ethics():
    with pytest.raises(ValidationError, match="outside its scale"):
        Score(value=11, min=1, max=10)
    assert Score(value=7, min=1, max=10).normalized == pytest.approx(2 / 3)
    with pytest.raises(ValidationError, match="ethics_notes"):
        Review(review_id="r", target_type="idea", target_id="i", rubric_id="x", reviewer="m",
               overall=Score(value=5, min=1, max=10), decision="reject", ethics_concern=True,
               produced_by=ProducedBy(kind="human"))


def test_failed_response_is_never_imputed():
    base = dict(response_id="r", study_id="s", prereg_hash="h", arm_id="a", persona_id="p", respondent_model="m",
                call_id="c", persona_block="", stimulus_block="", raw_text="??")
    SiliconResponse(**base, status="failed", value=None)
    with pytest.raises(ValidationError, match="never impute"):
        SiliconResponse(**base, status="failed", value=2)
    with pytest.raises(ValidationError, match="needs a value"):
        SiliconResponse(**base, status="ok", value=None)


def _prereg(**kw):
    d = dict(prereg_id="p", study_id="s", created_at="2026-12-15T10:00:00Z",
             arms=[PreregArm(arm_id="control", role="control", predicted_effect="none"),
                   PreregArm(arm_id="t1", role="best", predicted_effect="toward_goal")],
             control_arm_id="control", design="within", primary_test="paired", respondent_models=["m"],
             n_personas=10, outcome_frame_hash="abc", selection_rule="x")
    d.update(kw)
    return Preregistration(**d)


def test_prereg_rules_and_hash():
    p = _prereg()
    assert p.content_hash() == _prereg(meta={"note": "meta is not hashed"}).content_hash()
    assert p.content_hash() != _prereg(alpha=0.1).content_hash()
    with pytest.raises(ValidationError, match="paired test needs"):
        _prereg(design="between")
    with pytest.raises(ValidationError, match="role='control'"):
        _prereg(control_arm_id="t1")


def test_store_enforces_types_and_freezes_prereg(golden_run, tmp_path):
    run = Run.create(make_study(), root=tmp_path)
    with pytest.raises(TypeError):
        run.append("ideas.jsonl", make_study())
    frozen = Run(golden_run)
    p = frozen.read("preregistration.json")
    with pytest.raises(FrozenArtifactError):
        frozen.write("preregistration.json", p, overwrite=True)


def test_exported_json_schemas_accept_real_records(golden_run, tmp_path):
    paths = export_json_schemas(tmp_path)
    assert len(paths) == len(RUN_FILES)
    for name, spec in RUN_FILES.items():
        schema = json.loads((tmp_path / f"{name}.schema.json").read_text())
        jsonschema.Draft202012Validator.check_schema(schema)
        f = golden_run / name
        if not f.exists():
            continue
        records = [json.loads(line) for line in f.read_text().splitlines() if line.strip()] if spec.many else [json.loads(f.read_text())]
        for rec in records[:20]:
            jsonschema.validate(rec, schema)


def test_committed_schemas_are_current(tmp_path):
    """contracts/*.schema.json in the repo must equal what the code exports (run `zeus schemas`)."""
    from pathlib import Path

    committed = Path(__file__).resolve().parents[1] / "contracts"
    export_json_schemas(tmp_path)
    for p in tmp_path.glob("*.schema.json"):
        assert (committed / p.name).read_text() == p.read_text(), f"{p.name} is stale: run `zeus schemas --out contracts`"


def test_idea_requires_text():
    with pytest.raises(ValidationError):
        Idea(idea_id="i", study_id="s", title=" ", mechanism="m", description="d", predicted_direction="increase",
             produced_by=ProducedBy(kind="human"))
