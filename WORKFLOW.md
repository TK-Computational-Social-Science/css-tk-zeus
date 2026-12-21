# What the workflow does, step by step

Seven steps review the literature for a research idea. The running example: can visible warmth
between opposing political leaders reduce affective polarization?

You write two short input files (templates: `inputs/templates/`). Everything else is generated, saved and reused.

Both sides of the idea, the outcome and the predictor, go the same way in three steps:

1. **Topic:** explore the literature broadly, including theoretical and qualitative work and every level it is
   studied at (persons, groups, institutions, societies).
2. **Concept:** narrow down to the concept as a property of individual persons, which is what a survey item
   measures and what the coded studies test.
3. **Coded studies:** the language model codes the quantitative studies and the evidence is judged by rule.

| Step | Question | You provide |
|---|---|---|
| 1 OUTCOME TOPIC | How does the literature understand the concept, across approaches and levels? | Concept, definition, survey item, desired direction |
| 2 OUTCOME CONCEPT | What exactly is the concept in an individual person, and what is not? | Nothing more |
| 3 EXPLANATIONS | What explains the concept? | Nothing more |
| 4 PREDICTOR TOPIC | How does the literature understand the predictor in your mechanism? | The mechanism, in plain words |
| 5 PREDICTOR CONCEPT | What exactly is the predictor in an individual person, and which forms are only variants? | Nothing more |
| 6 EFFECTS | What does the predictor affect? | Nothing more |
| 7 LINK | Has anyone tested the predictor's effect on the concept? | Nothing |

**One rule for the inputs:** a higher score on the survey item must mean more of the concept as you named it. Step 2
checks this with the model, turns the scores round for the run when they disagree, and says so at the top of the report.

**Your definition stays in charge.** Steps 2 and 5 do not replace it. They state it at the level of the individual
person, list what counts, what does not and which neighbouring forms are variants, and say where this departs from
your wording. That scope is added to the coding instructions of steps 3 and 6. You can edit it (`concept_focus.json`).

**Nobody needs to watch a run.** A step that fails is started again up to three times and continues where it stopped;
`run_status.json` in the output folder says how each step went. When the literature is thin the reports say so instead
of stopping: no paper naming the concept, no study explaining it, nobody having tested the question.

## Steps 1-3: the outcome

**Input:** `inputs/outcome.json` with the concept, a short definition, a survey item with scored
answers, and whether you want the concept to go up or down.

**Step 1, the topic**

1. A language model generates other names for the concept, such as "partisan animosity", and checks them against
   what they find.
2. Semantic Scholar and OpenAlex are searched for all the names, in US and British spelling.
3. The report lists the most-cited and foundational works, reviews, recent work, and growth over time.
4. The model reads a sample of the papers: a quarter each of reviews, theoretical papers, qualitative papers and
   others, the most cited first. For each it notes the approach, the level at which the paper locates the concept,
   how it understands the concept, and its main claim.
5. From these readings the model writes a map of the field: the ways of defining the concept, the theoretical
   traditions, what qualitative work adds, the levels, and neighbouring subjects.

**Step 2, the concept**

1. From your definition, your survey item and the map, the model states the concept as a property of individual
   persons, with what counts, what does not, and the variants.
2. It checks that the survey item and the concept run the same way.
3. The report lists the papers closest to your definition, the measurement literature, and the same idea under
   other names.

**Step 3, explanations (what explains the concept)**

- The model codes each selected study: which predictors it tests, whether the evidence is causal or
  correlational, and the result. What the concept itself *causes* is left out, and so are studies in which the
  concept is only a property of groups, institutions or societies.
- Codings are checked by rule. Those that fail are asked again once, then corrected or dropped.
- The model writes a codebook for your concept: families of explanation, and within them specific
  explanations with definitions. Rules reject vague names and names that restate the concept.
- Each predictor is sorted by definition, and may fit none. If many fit none, missing explanations are
  added. A second sorting of a sample checks that the definitions are clear. A further request asks, for each
  predictor on its own, whether more of it means less of the explanation it was sorted under (a lack, an absence,
  the opposite end); those are counted the other way round.
- Fixed rules, not the model, label the evidence for each explanation: confident, mixed, mostly null, or
  too few studies.
- The model writes a discussion and groups the future directions the authors suggest.

Three tiers set how much is read:

| Tier | Step 1: papers read for the map | Step 3: studies coded | What is read |
|---|---|---|---|
| Fast | up to 120 | up to 600 | Abstracts |
| Middle | up to 360 | up to 2,400 | Abstracts, plus full texts available in the databases for future directions |
| Slow | up to 720 | All | Also downloaded open-access PDFs; explanatory studies are coded again from the full text where there is one |

When step 3 has more studies than the limit, fixed shares are coded: 1/7 reviews, 3/7 experiments and
3/7 other studies, the most cited of each first. The mix of designs in the report therefore describes
the selection, not the field. The same holds for step 1's sample.

## Steps 4-6: the predictor

**Input:** `inputs/mechanism.json` with the mechanism in plain words.

**Step 4, the topic**

1. The model turns the mechanism into a predictor, a definition and search terms, and checks the terms against
   what they find.
2. Semantic Scholar is searched for the predictor, its opposite (such as elite incivility) and the
   theory behind the mechanism.
3. Studies that name the concept from steps 1-3 are left out. Linking the two is step 7.
4. The report lists study designs, the most-cited studies, the theory behind the mechanism and foundational works.
5. The model reads a sample and writes a map of the field, as in step 1. The searches above stay inside the
   outcome's field; for the map one more search looks for theoretical, qualitative and review work on the
   predictor in any field. These papers are read for the map only; step 6 does not code them.

**Step 5, the concept**

1. From the predictor's definition, your mechanism and the map, the model states the predictor as something an
   individual does, experiences or is exposed to, with what counts, what does not, and the variants. It also says
   which search phrases name exactly this predictor.
2. The report lists the studies closest to the predictor, experiments, null findings and the opposite. Keyword rules
   tag these.

**Step 6, effects (what the predictor affects)**

- The model codes the studies on the predictor or its opposite: which outcomes they test, whether the
  evidence is causal or correlational, and the result. Studies only about the mechanism are not coded.
- Each finding is marked as on the predictor, its opposite or a variant, using step 5's list of variants.
- Outcomes are sorted with a codebook and judged by fixed rules, as in step 3.
- Every result is counted as the effect of *more* of the predictor. If incivility lowers trust, that
  counts as civility raising trust. The tables show which results were turned round.
- The model writes a discussion and groups the future directions.

The tiers are the same as in steps 1-3. Many predictors have fewer than 600 studies: then every tier codes
the same ones, and only the text read differs.

## Step 7: predictor → concept

**Input:** none. It uses the results of steps 1-6.

1. It takes the steps 1-3 studies closest in meaning to the predictor. Where steps 1-3 or steps 4-6 have coded a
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
| Fast | up to 180 (120 from steps 1-3) | Abstracts and short passages |
| Middle | up to 600 (420 from steps 1-3) | Relevant studies also in shortened full texts available in the databases |
| Slow | All | Relevant studies also in full text, including downloaded open-access PDFs |

For studies steps 1-6 have coded, the full text only improves the comparison; the findings stay theirs. All
seven steps of a run use one tier. A tier is a choice of cost and waiting time: runs in different tiers are
independent, each in its own output folder, and take nothing from each other.

## Who does what

| Task | Done by |
|---|---|
| Finding papers | Semantic Scholar and OpenAlex; CORE, Europe PMC and open-access PDFs for full texts |
| Search terms, coding, comparing, writing the codebooks, sorting predictors and outcomes, discussions | A language model |
| Choosing studies, merging duplicates, checks, verdicts | Fixed rules and text similarity |

## Finding papers that use other words (since version 0.4.0)

A search by name only finds papers that contain the name. Two things are added to every step:

- **Tags.** The model writes titles of papers that could exist: on the outcome and on the predictor, each
  broadly and for individual persons, and on the relationship between them. OpenAlex gives each title its
  keywords and topics. Keywords that several titles share are kept. Papers carrying them rank higher when
  another search found them too; papers found by tags alone are not added, since most were off the subject. The
  keywords are offered as search names, which the usual checks accept or drop (for the predictor only when its
  phrases find too few papers, and only in addition to them).
- **Meaning.** For each made-up title OpenAlex returns the 50 papers closest in meaning. These are added.

Datasets, replication files, registrations and pre-analysis plans are not coded: they report no results.

Papers found this way that use none of the names are marked in the tables (‡). When a tier cannot code all
studies, the most important come first: found both ways, close to your definition, and cited often per year.

## The run's memory (since version 0.5.0)

Every step saves its own files, so nothing showed everything known about one paper or one concept. After steps 1-3,
4-6 and 7 the code now gathers the steps' work into a memory of the run (`memory/` in the output folder), after an
idea for keeping knowledge in a wiki that a language model maintains. Here the code keeps it, not the model:

- **Records:** every paper a step read, each reading of it (abstract and full text apart), every finding, and every
  concept (the outcome, the predictor, each explanation and each group of effects), as tables.
- **Pages:** a wiki made from the records, one page per concept and per paper read on the subject, linked to each
  other. Start at `memory/wiki/index.md`; Obsidian shows the folder as a graph.
- **Flags:** rules look for opposite findings on one link, evidence resting on one or two papers, confident
  verdicts without a causal study, two readings of a paper that disagree, and direct tests read only as abstracts.
  Step 7's report counts them.
- **Summaries:** for the most studied explanations and effects the model writes a short summary of their findings.
  Every study it cites must be among those findings; otherwise a summary by rule is used.

Since version 0.6.1 the memory is laid out for the three things a review is used for:

- **Overview:** `overview.md` (the run on one page), `map.md` (the concepts and their links as a diagram) and
  `evidence.md` (every explanation and effect in one table: studies, causal studies, years, countries, verdict).
  The research traditions the readers of step 1 named are grouped here too; this is a grouping for orientation.
- **Gaps:** `gaps.md` lists, by rule, where evidence is missing (the link itself, paths no study tested in one
  piece, possible mediators), contested (opposite findings), weak (no causal test, one or two studies) or one-sided
  (nearly all studies from one country), and what the authors themselves call for.
- **Research leads:** `ideas.md` turns each gap worth a study into a lead: what is known, what is missing, a
  design that would fill it, and the studies to start from. For some of them (5, 12 or 30 by tier, spread over the kinds of lead) the model
  writes a short proposal; it may cite only the lead's own studies. A lead is a starting point, not a finding.

Every page carries tags from a fixed list (`tags.md`), so the wiki can be filtered: all contested explanations,
all concepts without a causal test, all papers read in full text, all studies from one country.

The memory changes no search and no coding. It belongs to one run: runs in other tiers have their own.

## Dreams (since version 0.6.0)

Between steps the model also looks back over the memory, without new sources, and proposes what the steps alone
would miss. It only proposes: a check by code decides, and what fails it is kept with the reason.

- **Step 1 has no dream.** In version 0.6.0 the grouping of research traditions was one, but its check passed
  nearly every time and so decided nothing. The grouping is now part of the memory (see above).
- **After step 3:** where studies of one explanation find opposite effects, it proposes a question about the studies
  (the design, the population, the measure) that might separate them. A second request answers the question for each
  study without seeing its result. The question is kept only when the yes and the no studies point different ways.
- **Step 4:** it checks whether step 3 has already met the predictor under another name. Those studies stay with
  steps 1-3, but their wordings are tried as search phrases when the model's own find too few papers, and step 7
  compares them first.
- **Step 6:** studies not yet selected that are worded most like the coded studies of the predictor are coded too, and
  effects that are the same variable as an explanation of the outcome are matched (twice, blind).
- **Step 7:** from those matches it builds indirect paths, for example: the predictor lowers M, and M raises the
  outcome. A path is a lead for a study of mediation, not evidence for the link. It also proposes possible
  mediators: explanations of the outcome that no study of the predictor measured. The model says, twice and without
  seeing its first answer, what more of the predictor would do to each; those it agrees on become gaps and leads.

## Known limits

1. **Steps 4-6 depend on their search terms.** A predictor without an established name is hard to search for, and
   its opposite is often studied more. In a test on the running example, 8 of the 10 studies that looked most
   relevant turned out not to be about the predictor; the model sets such studies aside. Turning those results round assumes that the two mirror each other,
   which need not be true.
2. **The fast tier takes future directions from abstracts only,** and few abstracts state any.
3. **Most coding is from abstracts,** which often leave out null results. Steps 1-6 code from full texts only in
   the slow tier; step 7 does so in middle (shortened) and slow.
4. **Some predictors and outcomes fit no group.** The report lists them instead of forcing them into a group. Some
   explanations rest on one or two predictors; the report gives the number of studies behind each.
5. **The desired direction is not used here.** It is passed on for other workflows.
6. **The maps in steps 1 and 4 rest on abstracts of a sample.** Theoretical books and chapters often have no abstract
   and are then not read.
7. **Steps 2 and 5 narrow, they do not decide.** If the scope they write is not what you mean, edit
   `concept_focus.json` and run again.
8. **The model can be wrong.** Check important claims against the papers.

## Running it

```
Rscript run_workflow.R                    # all seven steps
Rscript run_workflow.R 1 --tier middle    # one step, with a tier
```

Each step writes a readable `report.md` to its own folder in `output/`. Setup and API keys are
described in `README.md`.
