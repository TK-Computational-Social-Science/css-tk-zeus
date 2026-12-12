#!/usr/bin/env python3
"""Steps 1-6 end to end with the reference pipeline, then ``zeus validate``.

    python examples/run_pipeline.py --mock                       # offline, fake answers (plumbing test)
    python examples/run_pipeline.py --generator gemini-flash --reviewers gpt-oss-120b \
        --respondents gemini-flash --personas 20                 # real calls (costs money)

Every stage reads from and writes to one run directory; any stage can be replaced by a
team's own code as long as ``zeus validate`` still passes.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import yaml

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
from zeus.validate import validate_run

HERE = Path(__file__).parent


def mock_responder(messages, rng: random.Random) -> str:
    """Scripted fake answers so the plumbing can be tested offline. NOT model output."""
    text = messages[-1]["content"]
    words = " ".join(["word"] * 100)
    if '{"ideas"' in text:
        return json.dumps({"ideas": [{"title": f"Idea {i}", "mechanism": f"Mechanism {i}", "description": f"Description {i}",
                                      "predicted_direction": "increase"} for i in range(1, 6)]})
    if '"alignment"' in text or '"originality"' in text:
        o = rng.randint(3, 9)
        return json.dumps({"summary": "s", "strengths": ["a"], "weaknesses": ["b"], "originality": rng.randint(1, 4),
                           "quality": 2, "promise": 3, "soundness": 3, "contribution": 2, "alignment": 3,
                           "external_validity": 2, "internal_validity": 3, "overall": o, "confidence": 4,
                           "ethics_concern": False, "ethics_notes": "", "decision": "accept" if o >= 6 else "reject"})
    if '{"treatments"' in text:
        return json.dumps({"treatments": [{"text": f"Treatment {k}. " + words} for k in range(1, 4)]})
    if '{"text"' in text:
        return json.dumps({"text": "A neutral text about gardening. " + words})
    if '"answer"' in text:
        base = 2.6 - (0.8 if "Treatment 1." in text else 0.0)  # fake effect for treatment 1 only
        return json.dumps({"answer": int(min(4, max(1, round(rng.gauss(base, 0.9)))))})
    return "?"


def personas(n: int, seed: int = 0) -> list[Persona]:
    rng = random.Random(seed)
    return [Persona(persona_id=f"p{i:03d}", source="toy_random",
                    attributes={"age": rng.randint(18, 85), "gender": rng.choice(["female", "male"]),
                                "party": rng.choice(["Democrat", "Republican", "Independent"])})
            for i in range(n)]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--study", default=str(HERE / "phoneless_schools" / "study.yaml"))
    ap.add_argument("--root", default="runs")
    ap.add_argument("--run-dir", help="continue an existing run (finished calls and records are reused)")
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--generator", default="gemini-flash")
    ap.add_argument("--reviewers", nargs="+", default=["gpt-oss-120b"])
    ap.add_argument("--respondents", nargs="+", default=["gemini-flash"])
    ap.add_argument("--n-ideas", type=int, default=5)
    ap.add_argument("--top-ideas", type=int, default=2)
    ap.add_argument("--replicates", type=int, default=3)
    ap.add_argument("--personas", type=int, default=30)
    ap.add_argument("--max-calls", type=int, default=600)
    args = ap.parse_args()

    study = StudySpec.model_validate(yaml.safe_load(Path(args.study).read_text()))
    if args.run_dir:
        run = Run.open(args.run_dir)
    else:
        run = Run.create(study, root=args.root, description="reference pipeline" + (" (MOCK)" if args.mock else ""))
    backend = MockBackend(mock_responder) if args.mock else None
    client = LLMClient(run, backend=backend, max_calls=args.max_calls)
    print("run:", run.path)

    ideas = generate_ideas(run, client, args.generator, n=args.n_ideas)                       # step 1
    print(f"1 ideas: {len(ideas)}")
    review(run, client, "idea", args.reviewers, replicates=args.replicates)                   # step 2
    top = [r.target_id for r in rank(run.read("idea_reviews.jsonl"))[: args.top_ideas]]
    print(f"2 top ideas: {top}")
    generate_treatments(run, client, args.generator, top)                                     # step 3
    generate_placebo(run, client, args.generator)
    add_control(run)
    review(run, client, "treatment", args.reviewers, replicates=args.replicates)              # step 4
    ranked = rank(run.read("treatment_reviews.jsonl"))
    clean = [r for r in ranked if r.ethics_flags == 0]
    if len(clean) < 2:
        n_treat = sum(a.arm_type == "treatment" for a in run.read("arms.jsonl"))
        print(f"only {len(clean)} of {n_treat} treatments have usable reviews (see `zeus validate {run.path}`); "
              f"re-run with --run-dir {run.path} to retry failed calls")
        return 1
    best, worst = clean[0].target_id, clean[-1].target_id
    print(f"4 best treatment: {best}, worst: {worst}")
    preregister(run, [PreregArm(arm_id="control", role="control", predicted_effect="none"),
                      PreregArm(arm_id="placebo", role="placebo", predicted_effect="none"),
                      PreregArm(arm_id=best, role="best", predicted_effect="toward_goal"),
                      PreregArm(arm_id=worst, role="worst", predicted_effect="none")],
                respondent_models=args.respondents, n_personas=args.personas, design="within",
                selection_rule="highest / lowest accept share then mean overall among treatments without ethics flags",
                hypotheses=[f"{best} moves the DV toward the goal relative to control"])
    simulate(run, client, personas(args.personas))                                           # step 5
    result = analyze(run)                                                                     # step 6
    for c in result.comparisons:
        print(f"6 {c.arm_id:28} effect_toward_goal={c.effect_toward_goal:+.3f}  p_adj={c.p_adjusted}")

    report = validate_run(run.path)
    print(report.text())
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
