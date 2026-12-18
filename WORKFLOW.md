# What the workflow does, step by step

Three steps review the literature for a research idea. The running example: can visible warmth
between opposing political leaders reduce affective polarization?

You write two short input files (templates: `inputs/templates/`). Everything else is generated, saved and reused.
Steps 1 and 3 search and describe the literature; steps 2, 4 and 5 are coded by the language model and are where the tiers differ.

**One rule for the inputs:** a higher score on the survey item must mean more of the concept as you named it. Steps 1-2
checks this with the model, turns the scores and the desired direction round for the run when they disagree, and says so
at the top of its report.

**Nobody needs to watch a run.** A step that fails is started again up to three times and continues where it stopped;
`run_status.json` in the output folder says how each step went. When the literature is thin the reports say so instead
of stopping: no paper naming the concept, no study explaining it, nobody having tested the question.

| Step | Question | You provide |
|---|---|---|
| 1 CONCEPT | What is the concept: key works, definitions, measurement? | Concept, definition, survey item, desired direction |
| 2 EXPLANATIONS | What explains the concept? | Nothing more |
| 3 PREDICTOR | What is known about the predictor in your mechanism? | The mechanism, in plain words |
| 4 EFFECTS | What does the predictor affect? | Nothing more |
| 5 LINK | Has anyone tested the predictor's effect on the concept? | Nothing |

## Steps 1-2: the concept

**Input:** `inputs/step1_concept.json` with the concept, a short definition, a survey item with scored
answers, and whether you want the concept to go up or down.

1. A language model generates other names for the concept, such as "partisan animosity".
2. Semantic Scholar and OpenAlex are searched for all the names, in US and British spelling.
3. **Step 1, the concept map:** most-cited and foundational works, reviews, definitions, measurement, the
   same idea under other names, recent work, and growth over time.
4. **Step 2, explanations (what explains the concept):**
   - The model codes each selected study: which predictors it tests, whether the evidence is causal or
     correlational, and the result. What the concept itself *causes* is left out.
   - Codings are checked by rule. Those that fail are asked again once, then corrected or dropped.
   - The model writes a codebook for your concept: families of explanation, and within them specific
     explanations with definitions. Rules reject vague names and names that restate the concept.
   - Each predictor is sorted by definition, and may fit none. If many fit none, missing explanations are
     added. A second sorting of a sample checks that the definitions are clear.
   - Fixed rules, not the model, label the evidence for each explanation: confident, mixed, mostly null, or
     too few studies.
   - The model writes a discussion and groups the future directions the authors suggest.

Three tiers set how much is read:

| Tier | Studies coded | What is read |
|---|---|---|
| Fast | up to 350 | Abstracts |
| Middle | up to 1,500 | Abstracts, plus full texts available in the databases for future directions |
| Slow | All | Also downloaded open-access PDFs; explanatory studies are coded again from the full text where there is one |

When there are more studies than the limit, fixed shares are coded: 1/7 reviews, 3/7 experiments and
3/7 other studies, the most cited of each first. The mix of designs in the report therefore describes
the selection, not the field.

## Steps 3-4: the predictor

**Input:** `inputs/step2_mechanism.json` with the mechanism in plain words.

1. The model turns the mechanism into a predictor, a definition and search terms.
2. Semantic Scholar is searched for the predictor, its opposite (such as elite incivility) and the
   theory behind the mechanism.
3. Studies that name the concept from steps 1-2 are left out. Linking the two is step 5.
4. **Step 3, the predictor map:** study designs, the closest and most-cited studies, experiments, null findings,
   foundational works, and the theory behind the mechanism. Keyword rules tag these.
5. **Step 4, effects (what the predictor affects):**
   - The model codes the studies on the predictor or its opposite: which outcomes they test, whether the
     evidence is causal or correlational, and the result. Studies only about the mechanism are not coded.
   - Outcomes are sorted with a codebook and judged by fixed rules, as in steps 1-2.
   - Every result is counted as the effect of *more* of the predictor. If incivility lowers trust, that
     counts as civility raising trust. The tables show which results were turned round.
   - The model writes a discussion and groups the future directions.

The tiers are the same as in steps 1-2. Many predictors have fewer than 350 studies: then every tier codes
the same ones, and only the text read differs.

## Step 5: predictor → concept

**Input:** none. It uses the results of steps 1-4.

1. It takes the steps 1-2 studies closest in meaning to the predictor. Where steps 1-2 or steps 3-4 have coded a
   study, that coding is reused.
2. It adds two searches of its own: the predictor with neighbouring outcomes, and passages inside full
   texts.
3. The model compares each study's predictor and outcome with yours: a direct test, an adjacent
   relationship, or not relevant.
4. The report lists the causal and experimental studies separately, then discusses differences in
   conceptualization, approach and design, and the gaps.

The same three tiers set how much is read:

| Tier | Studies compared | What is read |
|---|---|---|
| Fast | up to 150 (100 from steps 1-2) | Abstracts and short passages |
| Middle | up to 500 (350 from steps 1-2) | Relevant studies also in shortened full texts available in the databases |
| Slow | All | Relevant studies also in full text, including downloaded open-access PDFs |

For studies steps 1-4 have coded, the full text only improves the comparison; the findings stay theirs. Run
them in the same tier first: otherwise the report notes that steps 1-2 have coded fewer studies.

## Who does what

| Task | Done by |
|---|---|
| Finding papers | Semantic Scholar and OpenAlex; CORE, Europe PMC and open-access PDFs for full texts |
| Search terms, coding, comparing, writing the codebooks, sorting predictors and outcomes, discussions | A language model |
| Choosing studies, merging duplicates, checks, verdicts | Fixed rules and text similarity |

## Known limits

1. **Steps 3-4 depend on its search terms.** A predictor without an established name is hard to search for, and
   its opposite is often studied more. In a test on the running example, 8 of the 10 studies that looked most
   relevant turned out not to be about the predictor; the model sets such studies aside. Turning those results round assumes that the two mirror each other,
   which need not be true.
2. **The fast tier takes future directions from abstracts only,** and few abstracts state any.
3. **Most coding is from abstracts,** which often leave out null results. Steps 1-4 code from full texts only in
   the slow tier; step 5 does so in middle (shortened) and slow.
4. **Some predictors and outcomes fit no group.** The report lists them instead of forcing them into a group. Some
   explanations rest on one or two predictors; the report gives the number of studies behind each.
5. **The desired direction is not used here.** It is passed on for other workflows.
6. **The model can be wrong.** Check important claims against the papers.

## Running it

```
Rscript run_workflow.R                    # all three steps
Rscript run_workflow.R 1 --tier middle    # one step, with a tier
```

Each step writes a readable `report.md` to its own folder in `output/`. Setup and API keys are
described in `README.md`.
