"""Check the novelty filter on hand-labeled cases. This sends one model call."""
from argparse import ArgumentParser
from tempfile import mkdtemp

import zeus
from zeus.steps import _novel_mechanisms


KNOWN = [
    "Parents support a phone-free policy because they expect fewer interruptions during lessons.",
    "Parents support the policy because they expect less pressure on children to reply to friends immediately.",
]
CASES = [
    (False, "Parents are more in favor if they think lessons will go uninterrupted more often."),
    (True, "Parents favor the policy when seeing teachers have a say in how classroom rules are set increases trust in the school."),
    (True, "Parents favor the policy if they expect teachers to spend less time settling disputes over phone confiscation."),
    (False, "Parents support the policy because students would feel less obliged to answer their peers' messages right away."),
    (True, "Parents support the policy because reduced exposure to classmates' social media posts eases pressure to compare themselves."),
    (True, "Parents favor the policy if they believe children will have more face-to-face conversations during lunch."),
]


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("model", help="model alias from models.yaml, e.g. tk-qwen")
    args = parser.parse_args()
    run = zeus.start_run("phoneless_schools", root=mkdtemp(prefix="zeus-novelty-"), max_calls=1)
    print(f"run folder: {run.dir}", flush=True)
    kept, _ = _novel_mechanisms(run, args.model, [text for _, text in CASES], KNOWN, 0, None)
    score = 0
    for i, (expected, text) in enumerate(CASES):
        actual = i in kept
        score += actual == expected
        print(f"{'PASS' if actual == expected else 'FAIL'}: expected {'keep' if expected else 'skip'}, "
              f"got {'keep' if actual else 'skip'} — {text}")
    print(f"{score}/{len(CASES)} cases matched")
    return int(score != len(CASES))


if __name__ == "__main__":
    raise SystemExit(main())
