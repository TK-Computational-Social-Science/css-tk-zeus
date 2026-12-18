# Input templates

Copy the two files into a folder of your own (for example `inputs/my_topic/`), replace every `<...>`, and run:

```
LIT_INPUT=inputs/my_topic/step1_concept.json LIT_INPUT2=inputs/my_topic/step3_mechanism.json \
  LIT_OUTPUT=output/my_topic Rscript run_workflow.R --tier fast
```

Without these settings the workflow reads `inputs/step1_concept.json` and `inputs/step3_mechanism.json` and writes
to `output/`.

## The one rule: everything runs the same way

**The name of the concept, its definition, the survey scores and the desired direction must all point the same
way: a higher score means MORE of the concept as you named it.**

Reviews report findings as "increases" or "decreases" the concept. If the item is scored the other way round,
every such statement has to be read backwards, and it is easy to get wrong.

How to check your inputs:

1. Read the concept's name aloud: "more *support for phone-free schools*".
2. Look at the response option with the highest score. Does a person who picks it have more of the concept? If yes,
   you are done.
3. If no, reverse the scores, not the wording. Keep the labels in the order of your questionnaire and give them
   the scores 4, 3, 2, 1 instead of 1, 2, 3, 4.
4. `desired_direction` is about the concept as named: `increase` if you want more of it. If you had to reverse the
   scores in step 3, a goal you had written as "lower scores" is now `increase`.

Example. The questionnaire lists "1. I strongly support a phone-free school ... 4. I strongly support letting
students keep their phones", and the concept is "support for phone-free schools". The highest score shows the least
support, so the item runs against the concept. Corrected:

```json
"response_options": [
  { "label": "I strongly support a phone-free school", "score": 4 },
  { "label": "I somewhat support a phone-free school", "score": 3 },
  { "label": "I somewhat support letting students keep their phones in school", "score": 2 },
  { "label": "I strongly support letting students keep their phones in school", "score": 1 }
]
```

and `"desired_direction": "increase"` (the aim was more support).

**The workflow checks this itself.** Step 1 asks the language model whether a higher score means more or less of
the concept. If less, it turns the scores and the desired direction round for the run, says so at the top of step
1's report, and writes the corrected input to `aligned_input.json` in step 1's output folder. Your file is not
changed. If the model cannot tell, the report asks you to check.

## Other advice

- **Name the concept the way studies name it, where they do.** If nobody uses your phrase, the workflow asks the
  model for the names the field uses, and falls back to the papers closest to your definition.
- **Define by contrast.** Say what the concept is not (the rule itself, its effects, a neighbouring attitude):
  the model uses this to decide which studies count.
- **In the mechanism, name one predictor.** Something that can be present or absent, stronger or weaker. The
  workflow reviews what that predictor affects, and what its absence or opposite does.
- **A narrow predictor will have few studies.** The review then shows variants of it (marked as such) and says
  plainly when nobody has tested the question.
