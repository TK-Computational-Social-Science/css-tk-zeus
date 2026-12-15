# A test set of ideas of known quality

Ten ideas for one study, written to order from horrible (1) to brilliant (10), to check whether
the idea grader and the reviewers can tell them apart.

**To read the ideas: [affective_polarization/ideas.md](affective_polarization/ideas.md).**

```
examples/idea_test_set/
  affective_polarization/        the study the ideas are for (examples/affective_polarization/study.yaml)
    study.yaml                   the study the ideas were written for (a copy of examples/affective_polarization/study.yaml)
    ideas.md                     all sets as one page to read: every idea in full with its grade
    reviewers_and_grader.csv     the reviewers' scores and the grader's grade of every idea, side by side
    scicloud-glm/                one folder per model that wrote a set
    tk-glm/
      ideas.csv                  idea_id, intended_quality (1 ... 10), model, title, intuition, mechanism, description,
                                 predicted_direction, flaw (what is wrong with it, or what makes it strong), call_id
      grades.csv                 the idea grader's grade of each idea
      calls.jsonl                the logged call that wrote the ideas
```

```bash
python examples/score_idea_test_set.py --reviewers tk-gemma tk-qwen                                 # put the ideas to reviewers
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

## The reviewers of step 2 on the same ideas (15 December 2026)

The twenty ideas were also put to the reviewers of step 2 (`tk-gemma` and `tk-qwen`, two reviews
each per idea, 80 reviews), as inside a run. `affective_polarization/reviewers_and_grader.csv` has
both judgements per idea.

Rank correlation with the intended quality:

| who judges | science cloud set | Sparks set | all twenty |
|---|---|---|---|
| the idea grader alone | 0.59 | 0.44 | 0.56 |
| the two reviewers alone | 0.76 | 0.65 | 0.72 |
| both, the grader's share 0.25 | 0.81 | 0.73 | 0.77 |
| both, the grader's share 0.5 (the default of `run_zeus`) | 0.75 | 0.64 | 0.73 |
| both, the grader's share 0.75 | 0.72 | 0.57 | 0.67 |

| intended quality | reviewers' mean score (overall 1 to 10 times confidence 1 to 5) | accept votes | grader's mean expected grade |
|---|---|---|---|
| 1 to 3 | 9.9 | 0 of 24 | 0.76 |
| 4 to 7 | 11.1 | 0 of 32 | 1.07 |
| 8 to 10 | 14.2 | 5 of 24 | 1.10 |

What this says: the reviewers follow the intended quality better than the grader, and they tell
the best ideas from the ordinary ones, which the grader does not. The grader adds a little when
its share is small and takes away when its share is large. The reviewers and the grader agree
with each other at 0.44, the two reviewers with each other at 0.33. The reviewers accepted none of
the twenty ideas, the best ones included (75 of 80 reviews say reject).

Read this with care: the ideas and their intended quality come from a language model, and the
reviewers are language models too, so part of their agreement is shared taste. The grader was
trained on what published papers were cited for, which is a different yardstick. Twenty ideas
also leave the differences between 0.72, 0.73 and 0.77 within chance.

## Limits

- The quality of each idea is what the writing model was asked for, checked by one reading, not
  by a panel. Ten ideas for one study is a first check, not a measurement.
- GLM 5.3 reasons at length before it answers: the science cloud call took 16,368 tokens (136 s),
  the Sparks call 10,122 tokens (390 s, about 28 tokens a second). Give it room (`max_tokens` in
  `models.yaml`) and time.

The study file has since got a long definition of the concept with its literature (15 December, afternoon). The
ideas above were written and reviewed with the first, one-paragraph definition; the survey question, the
answer options and the goal are the same. The grader does not read the definition.
