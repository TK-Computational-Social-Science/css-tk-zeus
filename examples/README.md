# Example runs

**These are example outputs, not reviewed findings.** A language model wrote the codings and discussions, and
nobody has checked them against the papers. They are here so that colleagues can see what each tier produces,
whatever its quality.

**Step numbers:** the newest set has the seven steps of version 0.3.3 and later. The 0.3.1 set has five: its steps 1-2 are
now steps 1-3 (without the map and the scope), its steps 3-4 are steps 4-6, its step 5 is step 7. The sets of versions
0.1 and 0.2 have three: their step 1 is now steps 1-3, their step 2 is steps 4-6, their step 3 is step 7.

**Look at the two newest sets first.** `example_runs_2026-12-21_racial_prejudice_deepseek_v0.6.2.zip` is a topic with a large
literature; `example_runs_2026-12-21_phoneless_schools_deepseek_v0.6.3.zip` is a topic with almost none, and shows what a run
gives then. They are the only sets whose memory has the overview, the gaps and the research leads, and the only ones made
with one model throughout.
`example_runs_2026-12-20_polarization_memory_dreams_v0.6.0.zip` was the first with the run's memory (a wiki of linked pages)
and dreams, and the first whose three tiers are fully independent
runs. The 0.4.0 set (`example_runs_2026-12-20_polarization_tags_v0.4.0.zip`) is the same question one version earlier and was
the first with OpenAlex tags and meaning search. The 0.3.6 set (`example_runs_2026-12-19_polarization_seven_steps_v0.3.6.zip`)
is the same question one version earlier, so the two can be compared directly;
`example_runs_2026-12-19_racial_prejudice_seven_steps_v0.3.5.zip` is a second topic with the seven steps. The 0.3.1 set is
that second topic before the split into seven steps.

There are two sets on the question in `inputs/` (visible warmth between opposing leaders and affective
polarization) and one on a second topic (school phone bans). Of these, the fresh set is the newer. The first set shows the earlier
state and the problems that led to the changes.

**To open any of them:** ask Levente Littvay for the password. The zips use AES-256, which needs 7-Zip (Windows, Linux) or
Keka (Mac); the built-in unzip tools may fail. File names are visible without the password. Start with `report.md` in
each step's folder. Downloaded full texts are left out for copyright reasons.

## Fresh set: `example_runs_2026-12-18_fresh.zip`

One run per tier in the night of 2026-12-17 to 18, in the order slow, middle, fast. Each started from nothing: its
own searches, its own search terms, its own codings. Nothing was added by hand. Step 2 now codes studies with the
model (what the predictor affects), which the first set does not have.

| | `EXAMPLE_fresh_fast` | `EXAMPLE_fresh_middle` | `EXAMPLE_fresh_slow` |
|---|---|---|---|
| Time | 3 hours 7 minutes | 1 hour 8 minutes | 2 hours 25 minutes |
| Step 1: studies coded | 288 | 1,011 | 1,098 |
| Step 1: studies that explain the concept | 177 | 486 | 493 |
| Step 1: findings | 319 | 995 | 1,637 |
| Step 1: predictors that fit no explanation | no codebook (see below) | 220 of 904 | 507 of 1,400 |
| Step 1: explanatory studies coded again from full text | 0 | 0 (67 read for future directions) | 202 |
| Step 2: papers | 1,125 | 1,009 | 1,370 |
| Step 2: studies of the predictor or its opposite, coded | 37 | 0 | 134 |
| Step 2: of these, studies that test its effects (findings) | 12 (13) | 0 | 11 (17) |
| Step 3: studies compared | 150 | 443 | 828 |
| Step 3: relevant studies (causal) | 112 (48) | 268 (117) | 430 (157) |
| Step 3: relevant studies read in full text | 0 | 35 | 181 |

What to know before comparing them:

- **The three runs do not share searches or search terms,** so they differ by more than the tier. The model writes
  new terms in each run, and what step 2 finds depends heavily on them.
- **The middle run's step 2 found almost nothing.** The model's phrases for the predictor matched 2 papers after
  three rounds; the check had rejected eight others as finding other topics. No study was coded there, so sections
  11-17 of its step 2 report are empty. The code now allows five rounds; this run was made before that.
- **The fast run is not what the fast tier normally gives.** MiniMax limited requests during most of it, so Gemma 4
  26B answered much of it (79 of 288 codings in step 1, all 37 in step 2, most of step 3) and it took three hours
  instead of about half an hour. The model wrote no usable codebook in time, so step 1's predictors are grouped by
  similarity only, and 62 of the 350 selected studies were not coded within the time budget.
- **Step 3 never met a study that step 2 had coded** (0 in all three runs), so that reuse is still tested only on
  made-up data.
- **Models:** MiniMax-M3.1-Flash; Gemma 4 26B on Bifrost when MiniMax refused requests (slow: 28 requests, middle:
  none, fast: see above).
- Absolute folder paths in logs and `result.json` were shortened.

## A thin literature on one model, version 0.6.3: `example_runs_2026-12-21_phoneless_schools_deepseek_v0.6.3.zip`

Does comparing a school phone ban to past safety laws (seatbelt laws) raise support for phone-free schools? Inputs:
`inputs/phoneless_schools/`. Made on 2026-12-21 in the order fast, middle, slow, **with one model and no fallback**
(DeepSeek-V4.1-Flash on GenAI4Science). **Each is an independent run of its tier:** middle and slow started from nothing;
fast took the search names, terms and searches of a 10-study fast trial made just before (same tier). After the three runs
the changes listed under version 0.6.3 in the main README were made, and step 7 was started again in each folder: it asked
for new proposals for the leads whose wording changed and rewrote the link report and the memory.

This topic is here because almost nobody has studied it. Read the set for how a run behaves when it finds little, not
for findings.

Where to start in each folder: `memory/wiki/overview.md`, then `gaps.md` and `ideas.md`, and `link/report.md`.

| | `..._v063_fast` | `..._v063_middle` | `..._v063_slow` |
|---|---|---|---|
| Time | 16 minutes | 47 minutes | 57 minutes |
| Step 3: studies coded | 171 | 177 | 198 |
| Step 3: studies that explain the concept (findings) | 7 (18) | 8 (17) | 7 (18) |
| Step 3: explanations; predictors that fit none | 5; 3 of 18 | 4; 4 of 17 | 5; 1 of 18 |
| Step 3: explanatory studies coded again from full text | 0 | 0 (1 read for future directions) | 3 |
| Step 6: studies coded | 239 | 322 | 558 |
| Step 6: studies that test effects of the predictor or its opposite (findings) | 2 (5) | 13 (34) | 37 (80) |
| Step 6: findings on the predictor as defined | 0 | 0 | 0 |
| Step 7: studies compared | 180 | 299 | 332 |
| Step 7: relevant studies (causal) | 5 (3) | 9 (5) | 5 (3) |
| Step 7: direct tests of predictor on outcome | 0 | 0 | 0 |
| Step 7: relevant studies read in full text | 0 | 0 (none of the 9 was available) | 0 (none of the 5 was available) |
| Memory: wiki pages; gaps; research leads (with a proposal) | 60; 11; 3 (3) | 83; 26; 5 (5) | 108; 32; 7 (7) |
| Requests whose reasoning ran in circles (answered on the second try) | 1 (1) | 1 (1) | 2 (2) |
| Requests without an answer | 0 | 0 | 0 |

What to know:

- **Every step ended with a report and one start,** although only 7 or 8 studies explain the outcome and no study tests the
  link. Each run prints notes saying so ("Thin: only 7 of 198 coded studies explain the concept").
- **No finding of step 6 is on the predictor as defined.** The phrases that find papers on the predictor are general ones
  (analogical reasoning, historical analogy, lesson drawing), so the studies coded are about analogies in other fields:
  policy makers who draw lessons from history, analogies in persuasion experiments, a seatbelt campaign. All 5, 34 and 80
  findings are marked as on a variant. Since 0.6.3 a research lead that rests only on such findings says so.
- **The first research lead in all three runs is to test the link directly;** the others are replications or causal tests
  of effects found for neighbouring forms of the predictor. With so little evidence there is no indirect path.
- **The dreams had nothing to work on.** No explanation or effect had three studies on each side, so no moderator was
  proposed; the only proposal (slow, step 4: whether one of step 3's explanations is the predictor) was rejected.
- **The survey item ran against the concept** (a higher score means less support); the direction check found this in each
  run and turned the scores round for the run.
- **The fast run names the predictor differently** ("seatbelt law analogy" against "analogy to past safety laws"): the
  model writes the names anew in each independent run, and fast took its names from the trial.
- **`run_status.json` in these folders shows only the last start of step 7,** as in the 0.6.2 set: until 0.6.3 a start of one
  step replaced the file. The times of the whole runs are in the table above and in `run_log.txt`; the minutes of steps
  1-6 are in `outcome/result.json` and `predictor/result.json`.
- **The server's rate limit was not met** in these runs (they make far fewer requests). The handling added in 0.6.2 met a
  real limit in the second start of the 0.6.2 set's slow run, and held.
- **Model:** DeepSeek-V4.1-Flash-1214 answered every request. `embeddings/` (saved embeddings) and downloaded full texts are
  left out of the zip.

## Overview, gaps and leads on one model, version 0.6.2: `example_runs_2026-12-21_racial_prejudice_deepseek_v0.6.2.zip`

Does taking the perspective of a member of another racial group lower racial prejudice? Inputs: `inputs/racial_prejudice/`.
Made on 2026-12-21 in the order fast, middle, slow, **with one model and no fallback** (DeepSeek-V4.1-Flash on GenAI4Science),
so the three tiers differ by the tier and by what each run searched, not by which model answered. **Each is an independent
run of its tier:** middle and slow started from nothing; fast took the search names, terms and searches of a 10-study fast
trial made just before (same tier). After the three runs the changes listed under version 0.6.2 in the main README were
made to the memory, and step 7 was started again in each folder: it asked for nothing but some new proposals for leads,
and rewrote the link report and the memory.

**The slow run was then started again in its folder** with version 0.6.3 (44 minutes), because its first start had left 12
requests of step 3 without an answer. Finished work was reused and those requests got their answers. One of them was a
coding, so the predictors were sorted anew (75 explanations where the first start had 91) and the later steps followed
with their saved codings. The zip was replaced on 2026-12-21; the slow column below is the run after the second start.

Where to start in each folder: `memory/wiki/overview.md` (the run on one page), then `map.md` and `evidence.md` for the
overview, `gaps.md` for what is missing, `ideas.md` for research leads, and `link/report.md` for the question itself.

| | `..._v062_fast` | `..._v062_middle` | `..._v062_slow` |
|---|---|---|---|
| Time | 1 hour 13 minutes | 2 hours 17 minutes | 3 hours 33 minutes, and 44 minutes for the second start |
| Step 3: studies coded | 600 | 1,612 | 1,588 |
| Step 3: studies that explain the concept (findings) | 219 (563) | 356 (840) | 323 (1,227) |
| Step 3: explanations; predictors that fit none | 78; 130 of 532 | 81; 191 of 758 | 75; 298 of 1,075 |
| Step 3: explanatory studies coded again from full text | 0 | 0 (57 read for future directions) | 110 |
| Step 6: studies that test effects of the predictor or its opposite (findings) | 163 (429) | 121 (267) | 194 (726) |
| Step 6: of these, added by the dream reading list | 13 of 28 added | 14 of 77 added | 34 of 126 added |
| Step 7: studies compared | 180 | 600 | 697 |
| Step 7: relevant studies (causal) | 87 (32) | 247 (77) | 270 (88) |
| Step 7: direct tests of predictor on outcome | 20 | 40 | 56 |
| Step 7: relevant studies read in full text | 0 | 36 | 108 |
| Memory: wiki pages; gaps; research leads (with a proposal) | 586; 104; 25 (10) | 831; 109; 23 (16) | 1,005; 129; 28 (28) |
| Requests whose reasoning ran in circles (answered on the second try) | 10 (10) | 7 (7) | 34 (33), and 9 (9) in the second start |
| Requests without an answer | 0 | 0 | 0 after the second start (12 after the first) |

Dreams, proposed / accepted:

| Dream | Check | fast | middle | slow |
|---|---|---|---|---|
| Step 3: moderators of opposite findings | blind split | 3 / 1 | 1 / 0 | 10 / 0 |
| Step 4: explanations of step 3 that are the predictor, a variant or its opposite | same answer twice, blind | 3 / 3 | 5 / 3 | 2 / 1 |
| Step 6: moderators of mixed effects | blind split | 0 | 2 / 0 | 3 / 0 |
| Step 6: effects that are explanations of the outcome | same answer twice, blind | 7 / 6 | 4 / 4 | 7 / 7 |
| Step 7: indirect paths | both halves have a direction | 6 / 2 | 4 / 1 | 7 / 1 |
| Step 7: moderators of opposite direct tests | blind split | 1 / 0 | 0 | 1 / 1 |
| Step 7: possible mediators | same answer twice, blind | 0 | 0 | 0 |

What to know:

- **The predictor is defined narrowly, and the reports say so.** The mechanism is perspective taking toward a racial outgroup
  member; most studies of perspective taking are about other targets or neighbouring forms (imagined contact, empathy
  training, virtual embodiment). Step 6 therefore counts most findings as on a variant: only 24 of 429 (fast), 20 of 267
  (middle) and 110 of 726 (slow) are on the predictor as defined. Each run prints this as a note.
- **No study tests the exact question.** All three link reports conclude that no study read here pairs the imagined day
  in a racial outgroup member's life with a single warm-cold rating; the closest tests give mixed results.
- **Indirect paths are the first research leads** where both halves have a direction: through lower perceived threat and
  through outgroup empathy (fast), through empathy toward others (middle), through appreciation of diversity (slow). The
  slow run matched seven effects to explanations; for six of them one half had no clear direction.
- **Step 3's explanations are many and small** (75 to 81, a quarter of the predictors unsorted), so most verdicts are
  "mixed" or "too few studies". Read the families, not the single explanations.
- **Some leads ask for a causal test of something that cannot be assigned** (respondent race, gender, age). The rule
  cannot tell; the model's proposal usually turns it into a design that can be run.
- **The slow run's first start left 12 requests without an answer,** all in step 3. Eleven full texts were not read for
  future directions because the model server refused requests over its limit of 40 a minute, which the code of that moment
  read as bad requests; one full-text coding circled twice. The second start (version 0.6.3) asked them again and all got
  an answer. It met the server's limit twice, waited as the server said and lost nothing: the first real test of that
  handling. One passage search was skipped because Semantic Scholar was busy; no request to the model failed.
- **What the second start changed and what it did not.** The codings of steps 3, 6 and 7 are the saved ones, but for the one
  study now coded from full text. The explanations are a new codebook (the old one is not in the zip), so step 3's tables,
  the dreams that rest on them, step 7's discussion and the memory differ from the first start; one study of step 7 was
  compared again, and the relevant studies are 270 where they were 271.
- **Why one model:** in a first fast run of this set (not included) about ten requests reasoned in circles and each waited
  15 minutes, which cost the step 3 discussion, the step 4 map and a round of the codebook, and took 3 hours 37 minutes.
  The runs here end such requests and ask again.
- **`run_status.json` in the fast and middle folders shows only the last start of step 7,** not the whole run: until 0.6.3 a
  start of one step replaced the file. In the slow folder it is of the second start, and its minutes count only the work
  done then. The times of the whole runs are in the table above and in `run_log.txt`.
- **Model:** DeepSeek-V4.1-Flash-1214 answered every request. `embeddings/` (saved embeddings) and downloaded full texts are
  left out of the zip.

## Memory and dreams, version 0.6.0: `example_runs_2026-12-20_polarization_memory_dreams_v0.6.0.zip`

Does visible warmth between opposing political leaders lower affective polarization? Inputs are the defaults in `inputs/`,
as in the sets below. Made on 2026-12-20 in the order fast, middle, slow. **Each is an independent run of its tier:** middle
and slow started from nothing; fast took the search names, terms and searches of a 10-study fast trial made just before
(same tier). No run took anything from another tier. After the three runs, one fix (moderator questions must name one
general property) was made and each run was started again, which re-asked only the moderator dreams and the discussions
that use them.

New in this set: `memory/` in each folder. Open `memory/wiki/index.md` (or open `memory/` as an Obsidian vault): a page for
every concept and every paper read on the subject, `contradictions.md`, `questions.md`, `reading_list.md`, `dreams.md` and
tradition pages. `memory/dreams/` holds every proposal with the check's numbers and its fate, accepted or not.

| | `..._memory_dreams_fast` | `..._memory_dreams_middle` | `..._memory_dreams_slow` |
|---|---|---|---|
| Time (first run; the second took 5 to 9 minutes) | 46 minutes | 1 hour 38 minutes | 4 hours 44 minutes |
| Step 3: studies coded | 600 | 1,112 | 1,111 |
| Step 3: studies that explain the concept (findings) | 269 (569) | 413 (880) | 376 (1,269) |
| Step 6: studies that test effects of the predictor or its opposite (findings) | 30 (51) | 13 (22) | 45 (105) |
| Step 6: of these, added by the dream reading list | 6 of 30 added | 2 of 80 added | 11 of 60 added |
| Step 7: studies compared | 180 | 600 | 1,122 |
| Step 7: relevant studies (causal) | 140 (74) | 368 (156) | 513 (184) |
| Step 7: direct tests of predictor on outcome (opposite included) | 25 | 22 | 43 |
| Memory: wiki pages; rule-based flags; checked summaries | 505; 52; 10 | 768; 65; 30 | 971; 157; 56 |

Dreams, proposed / accepted:

| Dream | Check | fast | middle | slow |
|---|---|---|---|---|
| Step 1: groups of research traditions | second blind sorting | 15 / 15 | 15 / 13 | 15 / 14 |
| Step 3: moderators of opposite findings | blind split | 3 / 0 | 6 / 0 | 15 / 2 |
| Step 4: explanations of step 3 that are the predictor, a variant or its opposite | same answer twice, blind | 3 / 3 | 5 / 4 | 4 / 3 |
| Step 6: moderators of mixed effects | blind split | 1 / 0 | 0 | 0 |
| Step 6: effects that are explanations of the outcome | same answer twice, blind | 1 / 0 | 3 / 2 | 3 / 1 |
| Step 7: indirect paths | both halves have a direction | 0 | 2 / 0 | 1 / 0 |

What to know:

- **Direct tests rose** from 14 / 8 / 27 in the 0.4.0 set to 25 / 22 / 43, and step 6's studies testing effects from 14 / 8 /
  15 to 30 / 13 / 45. Part of this is the dreams (the reading list added 6, 2 and 11 such studies to step 6; step 4's
  matches put step 3's studies of the predictor first in step 7), part is that each tier now searches and
  codes on its own; the two cannot be told apart from these runs.
- **What step 4's dream found:** step 3 had already coded the predictor under other names, as a variant ("cross-partisan
  positive messaging", 12 studies in fast; "cross-party relationship building", "coalition cooperation" in middle) or its
  opposite ("partisan incivility", "elite incivility").
- **The two accepted moderators (slow) point to mixed measures, not to conditions.** In "cross-cutting ties and community
  involvement", studies of partisan homogeneity find that it raises affective polarization (7 of 9) and the others that
  cross-cutting ties lower it (8 of 10); in "openness and intellectual humility", studies of overconfidence find the
  opposite of studies of humility (3 of 3, 6 of 6). Both explanations hold a variable and its opposite; the code counts them
  as one direction. This is a lead for the coding, worth checking by hand.
- **Before the fix, moderators passed too easily** (middle 5 of 6, slow 8 of 15): their questions ran to 40 words and listed
  the studies' particulars. The saved proposals in `memory/dreams/` are those of the second start.
- **No indirect path was accepted.** Middle and slow each matched effects of step 6 to explanations of step 3 ("bipartisan
  elite cooperation", "cross-partisan social contact"), but one half of each path had no direction by the steps' rules.
- **The traditions check is weak:** at 120 to 720 readings nearly every proposed group was confirmed. It only labels
  the map and changes nothing else.
- **The middle run's reading list did little** (2 of 80 studies tested effects), the fast and slow runs' did more (6 of 30,
  11 of 60).
- **Models:** MiniMax-M3.1-Flash answered almost every request. In the middle run z.ai's GLM plan ran out and DeepSeek
  took a few requests. Steps 1-3 of the middle run took two starts: Semantic Scholar was busy; the second went through.

## Tags and meaning search, version 0.4.0: `example_runs_2026-12-20_polarization_tags_v0.4.0.zip`

Does visible warmth between opposing political leaders lower affective polarization? Inputs are the defaults in `inputs/`,
as in the 0.3.6 set below. Made on 2026-12-19 and 20 in the order slow, middle, fast. The slow run started from nothing;
middle and fast took its search names, terms, tags, searches and scope (`LIT_SHARE`). All readings and codings are their own.

New in this version: a language model writes titles of papers that could exist, OpenAlex gives them keywords and topics
(`tags.json` in each folder), and papers carrying those tags or closest in meaning to the titles join the name searches.
Limits are a fifth higher.

| | `..._tags_fast` | `..._tags_middle` | `..._tags_slow` |
|---|---|---|---|
| Time | 40 minutes | 2 hours 56 minutes | 2 hours 38 minutes |
| Step 3: studies coded | 600 | 1,244 | 1,244 |
| Step 3: of these, found without any name | 100 | 110 | 110 |
| Step 3: studies that explain the concept (findings) | 251 (536) | 412 (902) | 369 (1,215) |
| Step 3: of these, found without any name | 58 | 57 | 50 |
| Step 6: studies coded | 368 | 385 | 449 |
| Step 6: studies that test effects (findings) | 14 (20) | 8 (15) | 15 (27) |
| Step 7: studies compared | 180 | 600 | 1,761 |
| Step 7: relevant studies (causal) | 118 (60) | 134 (41) | 638 (214) |
| Step 7: direct tests of predictor on outcome (opposite included) | 14 | 8 | 27 |

The same question in the 0.3.6 set, for comparison (fast / middle / slow): step 3 coded 500 / 1,023 / 1,023 with 219 /
372 / 312 explanatory; step 6 coded 72 in every tier with 11 / 8 / 4 testing effects; step 7 compared 150 / 473 / 870 with
109 / 92 / 431 relevant and 14 / 22 / 31 direct tests with the opposite included (the 0.3.6 table below gives them
without the opposite).

What to know:

- **What the new searches added.** Outcome side: 2,100 papers, 725 of them found only by tags or meaning. Predictor side:
  2,294 papers, 749 of them found only that way. In step 7 the new searches added adjacent studies, not direct tests: of the slow
  run's 27 direct tests, 9 were found both by a name and by tags or meaning, and only 2 by meaning alone (both
  records without an abstract).
- **About half of the studies found without a name explain the concept** (50 to 58 of 100 to 110). Among the
  studies that name it the share is lower (fast 39%, middle 31%, slow 28%), because only the ones closest to the definition
  were taken. They are marked with a double dagger in the tables.
- **Step 6 still has no finding on the predictor as defined.** All findings are on variants (slow: 20) or the opposite
  (slow: 7), though five to six times as many studies were coded as in 0.3.6. Most studies that test effects were
  found by meaning or tags (slow: 11 of 15).
- **A keyword became a search phrase.** "party leaders" and its other forms passed the check and are among the
  predictor's phrases; "interparty relations", "intergroup contact" and "political leaders" were dropped as finding other topics.
- **Steps 1-3 of the slow run took two starts.** Semantic Scholar was busy during the name checks; the second start went through.
- **The middle run is mostly by a fallback model.** The main model's plan ran out a few minutes in: DeepSeek answered
  723 requests, MiniMax 311, Qwen4 38. DeepSeek judges relevance in step 7 more narrowly, as in the 0.3.6 set, so
  middle's 134 relevant studies cannot be set against slow's 638.
- **The outcome's tags were made once, in a 12-study trial just before,** and reused (same definition, so the same
  titles would be asked for); the predictor's and the relationship's tags were made in the slow run.
- **`result.json` of steps 1-3 does not yet hold the counts of studies found without a name;** that was added after these
  runs. The report and `explanation_findings.csv` (column `found_by`: `tags` or `meaning`) have them.

## Seven steps, version 0.3.6: `example_runs_2026-12-19_polarization_seven_steps_v0.3.6.zip`

Does visible warmth between opposing political leaders lower affective polarization? Inputs are the defaults in `inputs/`.
Made on 2026-12-19 in the order slow, middle, fast. The slow run started from nothing (own search names, terms and
searches); middle and fast took those and the scope of steps 2 and 5 from it (`LIT_SHARE`). All readings and codings are
their own. This set was also the test of the model endpoints that change by themselves (version 0.3.6).

| | `..._seven_steps_fast` | `..._seven_steps_middle` | `..._seven_steps_slow` |
|---|---|---|---|
| Time | 49 min, then 21 min | 2 hours 20 minutes, then 31 min | 1 hour 41 minutes |
| Minutes per step in the first start, 1 / 2 / 3 / 4 / 5 / 6 / 7 | 1.5 / 0 / 39 / 1.2 / 0 / 2.7 / 4 | 4 / 0 / 95 / 4 / 0 / 5 / 31 | 8 / 0.2 / 48 / 10 / 0.1 / 3 / 31 |
| Step 1: papers read for the map (theoretical / qualitative, as the model classed them) | 100 (6 / 11) | 300 (21 / 37) | 600 (56 / 68) |
| Step 3: studies coded | 500 | 1,023 | 1,023 |
| Step 3: studies that explain the concept (findings) | 219 (458) | 372 (832) | 312 (1,091) |
| Step 3: full texts read | 0 | 51 | 122 |
| Step 4: papers read for the map (theoretical / qualitative) | 100 (4 / 15) | 285 (5 / 17) | 285 (14 / 22) |
| Step 6: studies coded | 72 | 72 | 72 |
| Step 6: studies that test effects (findings) | 11 (12) | 8 (9) | 4 (5) |
| Step 6: findings on a variant / on the opposite | 12 / 0 | 9 / 0 | 5 / 0 |
| Step 7: studies compared | 150 | 473 | 870 |
| Step 7: relevant studies (causal) | 109 (45) | 92 (38) | 431 (147) |
| Step 7: direct tests of the predictor on the outcome | 13 | 20 | 18 |
| Step 7: relevant studies read in full text | 0 | 2 | 157 |

What to know when reading it:

- **The slow run is the clean one:** one start, every step on its first try, almost all requests answered by the main
  model (MiniMax).
- **Middle and fast were started twice.** A few minutes into the middle run the main model's plan was used up. The run
  went on by itself with the next models on the list (DeepSeek and Qwen4 on GenAI4Science), and no step stopped. But those
  models often answered for one study of a five-study request, and the code then asked again only once: middle coded 727
  of 1,023 studies in step 3 and 27 of 72 in step 6, fast 348 of 500. Version 0.3.6 asks again in smaller requests. The
  second start, with that fix and the main model back, coded the rest and redid what depends on it. `run_status.json` has
  the second start's minutes, `run_status_first_start.json` the first's; the logs hold both.
- **Middle's step 7 mixes two models' judgements.** In the first start DeepSeek judged 48 of 454 studies relevant (16% of
  those step 3 had coded as explanatory); the main model in the slow run judged 90% of such studies relevant, most as
  tests of a neighbouring predictor. The comparisons of the first start were kept, so middle's count of relevant studies
  (92) is far below slow's and fast's. Nobody has checked which model is closer to right. `link/models_used.json` counts
  the requests per model.
- **The predictor has almost no literature of its own.** Every finding in step 6 is on a variant of the predictor, in all
  three tiers; `run_status.json` notes it.
- **Model names in codings:** each coding carries the model that wrote it (`model`).

## Seven steps, version 0.3.5: `example_runs_2026-12-19_racial_prejudice_seven_steps_v0.3.5.zip`

Does taking the perspective of a member of another racial group lower racial prejudice? Inputs are in
`inputs/racial_prejudice/`. Made on 2026-12-19 in the order slow, middle, fast. The slow run took the search names, terms
and saved searches of the 0.3.1 slow run below (`LIT_SHARE`); middle and fast took them, and the scope of steps 2 and 5,
from this slow run. All readings and codings are their own. Folders: `outcome` (steps 1-3), `predictor` (steps 4-6),
`link` (step 7), and `run_status.json` with the minutes per step.

| | `..._seven_steps_fast` | `..._seven_steps_middle` | `..._seven_steps_slow` |
|---|---|---|---|
| Time | 40 min | 1 hour 57 minutes | see below |
| Minutes per step, 1 / 2 / 3 / 4 / 5 / 6 / 7 | 1.5 / 0 / 20 / 1.6 / 0 / 12 / 5 | 3 / 0 / 70 / 3 / 0 / 18 / 23 | 57 / 0.2 / 43 / 4 / 0.2 / 25 / 117 |
| Step 1: papers read for the map (theoretical / qualitative, as the model classed them) | 100 (6 / 17) | 300 (29 / 53) | 599 (50 / 138) |
| Step 3: studies coded | 500 | 1,296 | 1,296 |
| Step 3: studies that explain the concept (findings) | 140 (286) | 284 (582) | 262 (787) |
| Step 3: full texts read | 0 | 35 | 73 |
| Step 4: papers read for the map (theoretical / qualitative) | 100 (6 / 4) | 300 (21 / 26) | 600 (46 / 64) |
| Step 6: studies coded | 325 | 325 | 325 |
| Step 6: studies that test effects (findings) | 144 (249) | 137 (231) | 131 (348) |
| Step 6: findings on a variant / on the opposite | 221 / 1 | 196 / 1 | 297 / 16 |
| Step 6: full texts read | 0 | 43 | 64 |
| Step 7: studies compared | 150 | 498 | 1,032 |
| Step 7: relevant studies (causal) | 102 (31) | 269 (82) | 343 (104) |
| Step 7: direct tests of predictor on outcome (randomized or quasi-experimental) | 22 (12) | 44 (20) | 64 (34) |
| Step 7: relevant studies read in full text | 0 | 40 | 103 |

What to know:

- **Middle and fast ran once per step, without restarts, and MiniMax-M3.1-Flash answered everything.** Their steps 2
  and 5 show 0 minutes because the scope came from the slow run.
- **The slow run's times are not typical.** The main model's token plan was used up twice during it: at the start
  (step 1: 57 minutes, of which the reading itself takes about 5) and from the middle of step 7 (117 minutes, against 21
  in the 0.3.1 run). The slower fallback model, gemma-4-26b-a4b-it, then made most of step 7's codings; step 7's report
  names only the main model, because its count of requests covers the last start. Steps 1-6 took 2 hours 9 minutes.
- **The slow run was finished in three parts.** Steps 1-6 ran with the commit before 0.3.4. Step 7 stopped at its
  discussion, which the fallback model could not take (version 0.3.4 lets it shrink). Step 4's map was then redone with
  the wider search of 0.3.4 (600 papers instead of 461, 143 instead of 41 picked as qualitative), and step 7's
  discussion with the main model. The scope of step 5 and the codings of step 6 are from before the wider search.
- **The scope of step 2 changes what step 3 counts.** Against the 0.3.1 slow run with the same searches, the studies
  coded "not about the concept" rose from 302 to 601 of 1,296, and the explanatory ones fell from 348 to 262. In a
  sample of 30 that moved, most were about structural racism, colour-blind attitudes, history, or groups other than
  racial ones; a few were studies of whole populations (for example search-engine data), which the scope leaves out.
- **Most of step 6's findings are still marked "variant".** Step 5 states the predictor as perspective taking toward
  a member of another social group, and lists perspective taking in general as a variant; most coded studies are of the
  general kind. They are kept and marked.
- **In step 6 all tiers coded the same 325 studies,** fewer than the fast tier's limit of 500.

## Third topic, version 0.3.1: `example_runs_2026-12-18_racial_prejudice_v0.3.1.zip`

Does taking the perspective of a member of another racial group lower racial prejudice? Inputs are in
`inputs/racial_prejudice/`. Made on 2026-12-18 with version 0.3.1 in the order slow, middle, fast; the slow run started
from nothing, middle and fast took its search names, terms and saved searches (`LIT_SHARE`). All codings are their own.
Folders: `steps12_concept` (steps 1-2), `steps34_predictor` (steps 3-4), `step5_link` (step 5), and `run_status.json`.

| | `EXAMPLE_racial_prejudice_fast` | `EXAMPLE_racial_prejudice_middle` | `EXAMPLE_racial_prejudice_slow` |
|---|---|---|---|
| Time (steps 1-2 / 3-4 / 5, minutes) | 32 min (15 / 12 / 4) | 1 hour 14 minutes (44 / 19 / 11) | 2 hours 9 minutes (68 / 40 / 21) |
| Step 2: studies coded | 350 | 1,296 | 1,296 |
| Step 2: studies that explain the concept (findings) | 129 (271) | 372 (766) | 348 (986) |
| Step 2: predictors that fit no explanation | 22 of 265 | 170 of 720 | 227 of 874 |
| Step 2: full texts read | 0 | 49 | 103 |
| Step 4: studies coded | 325 | 325 | 325 |
| Step 4: studies that test effects (findings) | 123 (228) | 129 (228) | 113 (339) |
| Step 4: findings on the predictor itself / its opposite / a variant | 20 / 5 / 203 | 39 / 6 / 183 | 43 / 8 / 288 |
| Step 4: full texts read | 0 | 39 | 62 |
| Step 5: studies compared | 150 | 496 | 827 |
| Step 5: relevant studies (causal) | 97 (34) | 298 (95) | 384 (114) |
| Step 5: direct tests of predictor on outcome (randomized or quasi-experimental) | 19 (7) | 39 (16) | 49 (23) |
| Step 5: relevant studies read in full text | 0 | 44 | 126 |

What to know:

- **Every step ran once, without restarts,** and nobody intervened. MiniMax-M3.1-Flash answered everything;
  it refused one request in the slow run, which was repeated.
- **The three runs differ only by tier.** The times are from-scratch times for slow; middle and fast did not repeat the
  searches (a few minutes).
- **Most of step 4's findings are marked "variant".** The model named the predictor "intergroup perspective taking",
  while the search phrases are general ("perspective taking"), so most coded studies are about perspective taking
  between individuals (in therapy, school, negotiation). They are kept, marked, and not counted as the predictor's
  opposite. `run_status.json` notes this.
- **The opposite of the predictor got one search phrase** ("ingroup perspective"), and few findings are marked opposite.
  This is the first run with the change that keeps variants out of the opposite's phrases.
- **The survey item was found to run the same way as the concept** (cold = 5 = more prejudice), so nothing was reversed.
- **Step 5 reused few of step 4's codings** (4 studies in slow and middle, none in fast), because steps 3-4 leave
  studies that name the concept to steps 1-2.
- In these files `result.json` of steps 3-4 and step 5 still says `"step": 2` and `3`, and step 4's `n_full_texts`
  counts only studies coded again from full text (0 in middle). Version 0.3.2 corrects both.
- In step 4 all tiers coded the same 325 studies, fewer than the fast tier's limit of 350.

## Second topic: `example_runs_2026-12-18_phoneless_schools.zip`

The first topic other than the one the code was developed on: does comparing school phone bans to past safety rules
(such as seatbelt laws) change support for phone-free schools? Inputs are in `inputs/phoneless_schools/`. Made on
2026-12-18 in the order slow, middle, fast.

| | `EXAMPLE_phoneless_fast` | `EXAMPLE_phoneless_middle` | `EXAMPLE_phoneless_slow` |
|---|---|---|---|
| Time, first pass (and rerun of steps 2 and 3) | 31 min (12 min) | 30 min (19 min) | 27 min (34 min) |
| Step 1: studies coded | 85 | 85 | 85 |
| Step 1: studies that explain the concept (findings) | 6 (18) | 7 (23) | 5 (18) |
| Step 2: studies coded | 350 | 562 | 562 |
| Step 2: studies that test effects (findings) | 59 (94) | 78 (128) | 61 (149) |
| Step 2: findings on the predictor itself / its opposite / a variant | 3 / 15 / 76 | 0 / 48 / 80 | 2 / 48 / 99 |
| Step 2: studies coded again from full text | 0 | 0 | 41 |
| Step 3: studies compared | 150 | 214 | 222 |
| Step 3: relevant studies (causal) | 39 (14) | 39 (11) | 40 (13) |
| Step 3: relevant studies read in full text | 0 | 1 | 8 |

What to know:

- **Nobody has tested this question.** Step 3's discussion says so plainly; its "relevant" studies are about what
  phone bans do to students, or about who supports them, not about the comparison.
- **The literature on the concept is small:** 97 papers use its names, 85 could be coded, and five to seven explain
  support. All three tiers therefore coded the same studies in step 1 and differ little.
- **Middle and fast started from slow's search names, search terms and saved searches,** so the three differ only by
  tier. All codings are their own.
- **Steps 2 and 3 were run twice.** In the first pass the model marked nearly every neighbouring study (other
  analogies, framing in general) as a test of the predictor's opposite, which turned its direction round. The code got a
  third label, "variant"; the folders hold the second pass, and each log shows both.
- **Many "opposite" findings are still doubtful** (48 in slow and middle): check them before using the verdicts.
- **Step 2's search phrases are broad** ("analogical reasoning", "historical analogy"), so most coded studies are not
  about safety comparisons; the model sorted them out as not about the predictor or as variants.
- **The survey item runs against the concept:** a higher score means less support. These runs took the inputs as given.
- **Three problems had to be fixed before this topic ran at all:** the generated names of the concept ("support for
  ...") matched no paper, step 1 crashed on the empty search, and a first repair accepted a half phrase. Step 1 now
  judges every name by the titles it finds and asks for the names the field uses.
- **Models:** MiniMax-M3.1-Flash throughout; no request was refused or failed.

## First set: `example_runs_2026-12-17.zip`

It holds one complete run of all three steps per tier. All were made on 2026-12-17.

| | `EXAMPLE_fast` | `EXAMPLE_middle` | `EXAMPLE_slow` |
|---|---|---|---|
| Time | 21 minutes | 1 hour | 2 hours 20 minutes, and a 23-minute rerun |
| Step 1: studies coded | 193 | 995 | 996 |
| Step 1: studies that explain the concept | 75 | 484 | 462 |
| Step 1: findings | 184 | 1,014 | 1,594 |
| Step 1: predictors that fit no explanation | 25 of 180 | 290 of 923 | 516 of 1,357 |
| Step 2: papers | 2,032 | 1,386 | 1,361 |
| Step 3: studies compared | 150 | 433 | 693 |
| Step 3: relevant studies (causal) | 93 (35) | 276 (101) | 365 (137) |
| Step 3: relevant studies read in full text | 0 | 34 | 132 |

The folders also hold the tables, codings, saved searches and logs.

### What to know before comparing them

- **The fast run missed most of the literature.** Its search lacked the name "affective polarization", so the
  difference from middle is not only the tier's.
- **The runs build on each other.** Middle and slow share a search, and slow reused middle's codings of abstracts.
  Their times are shorter than from scratch.
- **The code changed between the runs**, to fix the problems below.
- **The slow run was repeated on its saved codings** after the last two fixes. The folder holds the repeated result
  and both logs.
- **Models:** MiniMax-M3.1-Flash. In the slow run's step 3, Gemma 4 26B answered 43 of 800 requests while MiniMax was
  limiting requests; the report of the repeated run counts only its own requests and does not show this.

## Difficulties in the first set and what was done

| Difficulty | Effect | What was done |
|---|---|---|
| glm-5.3 took 4-7 minutes per coding request | Fast tier would have coded about 80 of 350 studies in its 30 minutes | MiniMax-M3.1-Flash (7 s per request); Gemma 4 26B on Bifrost as fallback |
| A possessive in a predictor's name ("party's") | Step 1 crashed while grouping predictors | Fixed in R/clustering.R, with a test |
| The model left out "affective polarization" as a name | First fast run missed 890 of 937 papers using the term | Name added by hand for these runs; new check of shorter names for new concepts |
| Semantic Scholar refused requests for over a minute | Step 2 stopped the run | Waits up to about 6 minutes; step 2 saves its searches |
| Step 2's exact phrases for the predictor matched 0 to 261 papers, depending on the model's wording | Middle run: only 8 papers on the predictor; step 3's own search found none | Step 2 now counts the papers behind its terms and asks for more usual ones when there are few |
| Predictors grouped by shared words, very unevenly | Middle run: 290 of 923 predictors fit no explanation | Even-sized groups; embedding model on Bifrost switched on for the slow run |
| Free databases had few full texts | Middle run: 66 of 484 explanatory studies | Slow tier also downloads open-access PDFs |
| MiniMax refused requests ("too many requests") from about 20:04 to 21:19 | Step 3 of the slow run took about an hour longer | Requests went to the fallback model; nothing was lost |
| The model wrote one predictor's name under a wrong field | Slow run: 6 studies were not compared | The checks now catch it; the six were compared in the rerun |
| The codebook got only one round of additions | Slow run: 788 of 1,357 predictors fit no explanation | Up to five rounds; 516 in the rerun, partly because the new codebook itself fitted better |

## Still open (version 0.6.3)

- **Nobody has checked the codings against the papers.** Every number in these sets is what a language model read. The code
  catches answers in a broken shape, a model that disagrees with itself (second blind sorting, dreams that must give the
  same answer twice) and citations of papers that are not in the list. It does not catch a wrong reading that is consistent.
- **A narrowly defined predictor is studied mostly through neighbouring forms.** In the 0.6.2 set step 6 counts 24 of 429
  (fast), 20 of 267 (middle) and 110 of 726 (slow) findings as on the predictor as defined; in the 0.6.3 set none. The reports
  mark this and the research leads say so, but step 4's phrases still decide what is coded, and general phrases bring in
  work on the wider subject.
- **A quarter of step 3's predictors fit no explanation, and the explanations are many and small** (75 to 81 in the 0.6.2
  set), so most verdicts are "mixed" or "too few studies". Some explanations are broad.
- **The tiers of one topic are not steps of a ladder.** Each tier is a run of its own: the model writes names, phrases and
  the codebook anew, so counts differ for reasons other than the tier (in the 0.6.2 set the middle run found fewer studies
  that test effects than the fast run).
- **Dreams make runs less repeatable:** two runs of the same tier can accept different proposals; the saved proposals show
  why. A blind split can accept a chance pattern when few studies are on each side; the page shows the counts. On a thin
  literature the dreams propose nothing.
- **Some research leads cannot be run as worded:** the rule asks for a causal test also where the variable cannot be
  assigned (age, race, role).
- **Few full texts.** In the 0.6.2 set step 7 read 36 of 247 (middle) and 109 of 271 (slow) relevant studies in full text; in
  the 0.6.3 set none of them was in the free databases.
- **One model alone reasons in circles now and then** (64 requests in the runs of the two newest sets). Asking again with
  some randomness answered all but one, and that one was answered when its run was started again.
- **A second start is not a repeat.** Starting the slow run of the 0.6.2 set again changed one coding, and with it the whole
  codebook: 75 explanations where there were 91. The codings are saved, the sorting is made anew whenever its input changes.
- **`run_status.json` in the two newest sets** mostly shows only the last start of step 7 (see their sections).

The points this list had for the first sets have been dealt with since: the phrases of the old step 2 (now steps 4-6) are
checked against the titles they find, more than a third of the predictors fitting no explanation is now about a quarter,
and all tiers code studies with the model in steps 3 and 6. The sets of that time still show those problems.
