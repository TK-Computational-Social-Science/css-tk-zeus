from __future__ import annotations

import json
import random
import re
import shutil
from pathlib import Path

import pytest

from zeus.contracts import Persona, PreregArm, StudySpec
from zeus.llm import LLMClient, MockBackend
from zeus.pipeline import (
    add_control,
    analyze,
    generate_ideas,
    generate_placebo,
    generate_treatments,
    preregister,
    rank,
    review,
    simulate,
)
from zeus.store import Run

WORDS = " ".join(["word"] * 95)


def responder(messages, rng: random.Random) -> str:
    text = messages[-1]["content"]
    if '{"ideas"' in text:
        return json.dumps({"ideas": [{"title": f"Idea {i}", "mechanism": f"Mechanism {i}", "description": f"Description {i}",
                                      "predicted_direction": "increase"} for i in range(1, 4)]})
    if '"alignment"' in text or '"originality"' in text:
        o = rng.randint(3, 9)
        return json.dumps({"summary": "s", "strengths": ["a"], "weaknesses": ["b"], "originality": 3, "quality": 2,
                           "promise": 3, "soundness": 3, "contribution": 2, "alignment": 3, "external_validity": 2,
                           "internal_validity": 3, "overall": o, "confidence": 4, "ethics_concern": False,
                           "ethics_notes": "", "decision": "accept" if o >= 6 else "reject"})
    if '{"treatments"' in text:
        idea = re.search(r"Idea (\d+)", text).group(1)
        return json.dumps({"treatments": [{"text": f"Idea {idea} treatment {k}. {WORDS}"} for k in range(1, 4)]})
    if '{"text"' in text:
        return json.dumps({"text": "A neutral text about gardening. " + WORDS})
    if '"answer"' in text:
        # Fake effect: every "treatment 1" text lowers the code (= more support = toward goal).
        base = 1.6 if "treatment 1." in text else 2.8
        return json.dumps({"answer": int(min(4, max(1, round(rng.gauss(base, 0.7)))))})
    return "?"


def make_study() -> StudySpec:
    return StudySpec(
        study_id="toy", dv_name="Support for phoneless schools", concept_definition="Support for keeping phones out of school.",
        survey_question="Which of the following best reflects your view?",
        response_options=[{"code": 1, "label": "Strongly support a phone-free school"},
                          {"code": 2, "label": "Somewhat support a phone-free school"},
                          {"code": 3, "label": "Somewhat support keeping phones"},
                          {"code": 4, "label": "Strongly support keeping phones"}],
        higher_is_more=False, direction="increase",
    )


def build_run(root: Path, n_personas: int = 16) -> Run:
    run = Run.create(make_study(), root=root, run_id="toy-run")
    client = LLMClient(run, backend=MockBackend(responder), max_calls=1000)
    generate_ideas(run, client, "gen-model", n=3)
    review(run, client, "idea", ["rev-model"], replicates=2, workers=1)
    top = [r.target_id for r in rank(run.read("idea_reviews.jsonl"))[:2]]
    generate_treatments(run, client, "gen-model", top)
    generate_placebo(run, client, "gen-model")
    add_control(run)
    review(run, client, "treatment", ["rev-model"], replicates=2, workers=1)
    arms = [a.arm_id for a in run.read("arms.jsonl") if a.arm_type == "treatment"]
    best = next(a for a in arms if a.endswith("-t-1"))
    worst = next(a for a in arms if a.endswith("-t-2"))
    preregister(run, [PreregArm(arm_id="control", role="control", predicted_effect="none"),
                      PreregArm(arm_id="placebo", role="placebo", predicted_effect="none"),
                      PreregArm(arm_id=best, role="best", predicted_effect="toward_goal"),
                      PreregArm(arm_id=worst, role="worst", predicted_effect="none")],
                respondent_models=["resp-model"], n_personas=n_personas, design="within", selection_rule="test")
    rng = random.Random(1)
    personas = [Persona(persona_id=f"p{i:02d}", source="toy", attributes={"age": rng.randint(18, 80)}) for i in range(n_personas)]
    simulate(run, client, personas, workers=1)
    analyze(run)
    return run


@pytest.fixture(scope="session")
def golden_run(tmp_path_factory) -> Path:
    return build_run(tmp_path_factory.mktemp("golden")).path


@pytest.fixture
def run_copy(golden_run, tmp_path) -> Path:
    dst = tmp_path / "run"
    shutil.copytree(golden_run, dst)
    return dst


def rewrite_jsonl(path: Path, fn) -> None:
    """Apply fn(record) -> record | None to every line (None drops the line)."""
    out = []
    for line in path.read_text().splitlines():
        if line.strip():
            rec = fn(json.loads(line))
            if rec is not None:
                out.append(json.dumps(rec))
    path.write_text("\n".join(out) + "\n")


def rewrite_json(path: Path, fn) -> None:
    path.write_text(json.dumps(fn(json.loads(path.read_text())), indent=2))
