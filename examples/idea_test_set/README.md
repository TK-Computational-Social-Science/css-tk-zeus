# A test set of ideas of known quality

Twenty ideas for one study, written to order from horrible (1) to brilliant (10), two of each
quality, to check whether the idea grader and the reviewers can tell them apart.

**To read the ideas: [affective_polarization/ideas.md](affective_polarization/ideas.md).**

```
examples/idea_test_set/
  affective_polarization/        the study the ideas are for
    study.yaml                   the study the ideas were written for (a copy of examples/affective_polarization/study.yaml)
    ideas.md                     the set as one page to read: every idea in full with its grade
    reviewers_and_grader.csv     the reviewers' scores and the grader's grade of every idea, side by side
    reviewers_and_grader_long.csv  the same for the long forms
    glm-5.3/                     the set, named after the model that wrote it
      ideas.csv                  idea_id, intended_quality (1 ... 10), model, title, intuition, mechanism, description,
                                 predicted_direction, flaw (what is wrong with it, or what makes it strong), call_id
      grades.csv                 the idea grader's grade of each idea
      calls.jsonl                the logged calls that wrote the ideas
      long/                      the same ideas written out at length, with the papers of the memory map they name
        ideas.csv                the columns of the set, and map_entries, made_up_numbers, literature (references with links)
        grades.csv               the idea grader's grade of each long form
        evidence_shown.csv       the 30 papers of the memory map that the writer was shown
        calls.jsonl              the logged calls, one per idea
    ideas_long.md                the long forms as one page to read
```

```bash
python examples/score_idea_test_set.py --reviewers tk-gemma tk-qwen                         # put the ideas to reviewers
python tools/make_idea_test_set.py examples/affective_polarization/study.yaml               # ten more ideas into the set
python tools/make_idea_test_set.py examples/affective_polarization/study.yaml --only-grade  # grade the set
python tools/make_idea_test_set.py examples/affective_polarization/study.yaml --model scicloud-glm --expand memory_maps   # write the long forms
python examples/score_idea_test_set.py --reviewers tk-gemma tk-qwen --long                  # put the long forms to reviewers
python examples/score_idea_test_set.py --reviewers tk-gemma tk-qwen --long --run-id NAME    # the same run again: only the calls that failed are sent
```

How the set is made: one call asks GLM 5.3 for ten ideas that rise in even steps, bad in
different ways at the bottom (a text unrelated to the outcome, a mechanism that goes against
what is established, a demand effect, no directional prediction), ordinary in the middle (a
textbook mechanism, a treatment tested many times) and new at the top. Two such calls gave the
twenty ideas. Every idea has all fields, in the same confident style and at about the same
length (98 to 140 words), and none says how good it is: only `flaw` does, and the grader
never sees that column. A set is named after the model that wrote it, whichever address served
the call: GLM 5.3 is one set, `glm-5.3`.

## The idea grader on the set (15 December 2026)

Graded by the idea grader `v1_fresh` as inside a run (the design of the study written out). The
grade is bad / ok / great with the expected grade (0 to 2).

| intended quality | idea | grade | idea | grade |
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

Rank correlation of intended quality and expected grade: 0.56. Mean expected grade: 0.76 for
ideas 1 to 3, 1.07 for ideas 4 to 7, 1.10 for ideas 8 to 10.

What this says: the grader puts the weak ideas below the rest, but it hardly tells the ordinary
ideas from the best ones, and its grades stay close together (one "great" among twenty). It
graded a demand effect and a moral reproach as ok. Use it to sift out the worst, not to pick the
winner.

## The reviewers of step 2 on the same ideas (15 December 2026)

The twenty ideas were also put to the reviewers of step 2 (`tk-gemma` and `tk-qwen`, two reviews
each per idea, 80 reviews), as inside a run. `affective_polarization/reviewers_and_grader.csv` has
both judgements per idea.

| who judges | rank correlation with the intended quality |
|---|---|
| the idea grader alone | 0.56 |
| the two reviewers alone | 0.72 |
| Gemma alone | 0.55 |
| Qwen alone | 0.65 |
| reviewers and grader, the grader's share 0.25 | 0.77 |
| reviewers and grader, the grader's share 0.5 (the default of `run_zeus`) | 0.73 |
| reviewers and grader, the grader's share 0.75 | 0.67 |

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

## The same ideas written out at length (15 December 2026)

**To read them: [affective_polarization/ideas_long.md](affective_polarization/ideas_long.md).**

`glm-5.3/long/` has the twenty ideas again, each written out by GLM 5.3 at six times the length
(622 to 693 words, against 98 to 140): why it should work, the causal pathway, the text, the
comparison groups and the hypotheses. The writer was shown the 30 papers of the memory map
closest to the study and told to keep every idea the same idea at the same quality, flaws
included. The set itself is not changed by this.

- Every idea names papers of the map, 4 to 12 of them (7 on average, 24 different papers in
  all), and none names a paper that was not shown. Two ideas were checked by hand against the
  rows of the map, 18 mentions: 16 say what the row says, 2 say a little more than it does
  ("decay within weeks" for "short-lived"; "repeated treatments" for "three brief treatments").
- The weak ideas keep their flaw. The idea that pressures the answer and not the attitude still
  does so in its long form, and says so; it is now also set against eight papers.

The idea grader on both forms:

| | short form | long form |
|---|---|---|
| rank correlation with the intended quality | 0.56 | 0.35 |
| mean expected grade, intended quality 1 to 3 | 0.76 | 0.92 |
| mean expected grade, intended quality 4 to 7 | 1.07 | 1.20 |
| mean expected grade, intended quality 8 to 10 | 1.10 | 1.06 |
| graded bad / ok / great | 3 / 16 / 1 | 1 / 17 / 2 |

What this says: written out at length and set among the literature, a weak idea looks better to
the grader. Two of the three ideas it graded bad in the short form it grades ok in the long
form, the weak and middling ideas rise and the best do not, and the order it gives follows the
intended quality less well (0.35 against 0.56; the two orders agree with each other at 0.39).
The grader was trained on short ideas, so a long form is outside what it has seen: inside a run
it gets the short form, and it should stay so. Twenty ideas is a first check.

### The reviewers of step 2 on the long forms

The same two reviewers (`tk-gemma`, `tk-qwen`), two reviews each per idea, as on the short set:
80 reviews, 79 readable. `affective_polarization/reviewers_and_grader_long.csv` has every idea.

| | short form | long form |
|---|---|---|
| rank correlation with the intended quality: the two reviewers | 0.72 | 0.51 |
| Gemma alone | 0.55 | 0.39 |
| Qwen alone | 0.65 | 0.44 |
| the idea grader alone | 0.56 | 0.35 |
| reviewers and grader, the grader's share 0.25 | 0.77 | 0.48 |
| reviewers and grader, the grader's share 0.5 | 0.73 | 0.41 |
| mean score (overall 1 to 10 times confidence 1 to 5): Gemma | 10.9 | 19.6 |
| mean score: Qwen | 12.4 | 13.5 |
| accept votes: Gemma | 5 of 40 | 28 of 39 |
| accept votes: Qwen | 0 of 40 | 1 of 40 |
| the two reviewers' orders agree at | 0.33 | 0.12 |

| intended quality | reviewers' mean score, short | long | accept votes, short | long |
|---|---|---|---|---|
| 1 to 3 | 9.9 | 13.4 | 0 of 24 | 3 of 23 |
| 4 to 7 | 11.1 | 17.4 | 0 of 32 | 15 of 32 |
| 8 to 10 | 14.2 | 18.4 | 5 of 24 | 11 of 24 |

What this says: length and literature raise every judge's opinion of an idea, and they raise it
most for the ordinary ideas, so the judges tell the ideas apart less well. Gemma is moved the
most: its mean score nearly doubles, it accepts 14 of 16 reviews of the ordinary ideas (none in
the short form), and its order of the long forms hardly resembles its order of the short ones
(0.25). Qwen is moved little: its scores rise by one point, it still accepts almost nothing, and
its two orders agree at 0.71. The weakest ideas stay at the bottom for both. On the long forms
the grader adds nothing to the reviewers at any share.

Two readings are possible and twenty ideas cannot separate them: the judges reward length and
citations as such, or the writing out itself made the ideas more alike (each got a literature
paragraph and a careful design, the weak ones too). For a run this means: if ideas are to be
long, the reviewers' acceptance rule has to be set again (Gemma's accept no longer says much),
and the grader has to be trained on long ideas before it is used on them.

## Limits

- The quality of each idea is what the writing model was asked for, checked by one reading, not
  by a panel. Twenty ideas for one study is a first check, not a measurement.
- GLM 5.3 reasons at length before it answers: a call for ten ideas took 10,000 to 16,000 tokens
  and two to seven minutes. Give it room (`max_tokens` in `models.yaml`) and time.
- The study file has since got a fuller definition of the concept, three paragraphs with its sources
  cited (15 December, afternoon). The ideas were written and reviewed with the first, one-paragraph definition; the
  survey question, the answer options and the goal are the same. The grader does not read the
  definition.
