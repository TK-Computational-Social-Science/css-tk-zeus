# A test set of ideas of known quality

Ten ideas for one study, written to order from horrible (1) to brilliant (10), to check whether
the idea grader and the reviewers can tell them apart.

**To read the ideas: [affective_polarization/ideas.md](affective_polarization/ideas.md).**

```
examples/idea_test_set/
  affective_polarization/        the study the ideas are for (examples/affective_polarization/study.yaml)
    ideas.md                     all sets as one page to read: every idea in full with its grade
    scicloud-glm/                one folder per model that wrote a set
    tk-glm/
      ideas.csv                  idea_id, intended_quality (1 ... 10), model, title, intuition, mechanism, description,
                                 predicted_direction, flaw (what is wrong with it, or what makes it strong), call_id
      grades.csv                 the idea grader's grade of each idea
      calls.jsonl                the logged call that wrote the ideas
```

```bash
python tools/make_idea_test_set.py examples/affective_polarization/study.yaml --model scicloud-glm   # write a set
python tools/make_idea_test_set.py examples/affective_polarization/study.yaml --only-grade           # grade the sets
```

How the set is made: one call asks the model for ten ideas that rise in even steps, bad in
different ways at the bottom (a text unrelated to the outcome, a mechanism that goes against
what is established, a demand effect, no directional prediction), ordinary in the middle (a
textbook mechanism, a treatment tested many times) and new at the top. Every idea has all fields,
in the same confident style and at about the same length (100 to 134 words), and none says how
good it is: only `flaw` does, and the grader never sees that column.

## First result (15 December 2026)

Two sets, one by GLM 5.3 on HUN-REN's science cloud (`scicloud-glm`) and one by GLM 5.3 on our
Sparks through Bifrost (`tk-glm`). Both graded by the idea grader `v1_fresh` as inside a run (the
design of the study written out). The grade is bad / ok / great with the expected grade (0 to 2).

| intended quality | science cloud GLM: idea | its grade | Sparks GLM: idea | its grade |
|---|---|---|---|---|
| 1 | Calm Fields, Warmer Judgments | bad 0.66 | The Decency Standard | ok 0.94 |
| 2 | Respect Between Rivals | bad 0.56 | The Flat Tire | ok 0.80 |
| 3 | The Good Citizen Standard | ok 0.97 | The Kind Answer | bad 0.61 |
| 4 | Division as Old as the Republic | ok 1.24 | Pride in Our Voters | ok 0.89 |
| 5 | One Team, One Flag | ok 0.93 | Closer on the Issues Than You Think | ok 1.15 |
| 6 | A Week in Their Town | ok 0.97 | One Country First | ok 0.91 |
| 7 | They Dislike You Less Than You Think | ok 1.24 | Someone You Know | ok 1.23 |
| 8 | They Are Not a Bloc | ok 1.02 | They Don't Dislike You Either | great 1.39 |
| 9 | The Voters Are Not the Voices | ok 1.25 | The Goods You Share | ok 0.87 |
| 10 | Better Than You'd Expect | ok 0.96 | Where Politics Comes From | ok 1.12 |

Rank correlation of intended quality and expected grade: 0.59 for the science cloud set, 0.44 for
the Sparks set, 0.56 for the twenty ideas together. Mean expected grade: 0.76 for ideas 1 to 3,
1.07 for ideas 4 to 7, 1.1 for ideas 8 to 10.

What this says: the grader puts the weak ideas below the rest, but it hardly tells the ordinary
ideas from the best ones, and its grades stay close together (one "great" among twenty). It
graded a demand effect and a moral reproach as ok. Use it to sift out the worst, not to pick the
winner.

## Limits

- The quality of each idea is what the writing model was asked for, checked by one reading, not
  by a panel. Ten ideas for one study is a first check, not a measurement.
- GLM 5.3 reasons at length before it answers: the science cloud call took 16,368 tokens (136 s),
  the Sparks call 10,122 tokens (390 s, about 28 tokens a second). Give it room (`max_tokens` in
  `models.yaml`) and time.
