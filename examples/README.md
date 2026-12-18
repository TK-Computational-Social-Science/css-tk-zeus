# Example runs

**These are example outputs, not reviewed findings.** A language model wrote the codings and discussions, and
nobody has checked them against the papers. They are here so that colleagues can see what each tier produces,
whatever its quality.

**Step numbers:** all sets but the third topic were made with versions 0.1 and 0.2, which had three steps. In version 0.3 their step 1 is
steps 1-2 (concept, explanations), their step 2 is steps 3-4 (predictor, effects) and their step 3 is step 5 (link).

**Look at the third topic first** (`example_runs_2026-12-18_racial_prejudice_v0.3.1.zip`): it is the only set made with
the five-step version, and its three tiers share their search terms.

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

## Still open

- **Many of step 2's papers are off topic.** Its phrases for the predictor also match other subjects ("elite collaboration" is an
  optimization algorithm too), so the first set's paper counts overstate what is known. The code now checks what each phrase
  finds, but as the fresh middle run shows, it can also reject too much.
- More than a third of the slow run's predictors fit no explanation. Many are tested by one study only.
- Some explanations are broad, such as "personality trait profile" in the slow run.
- In the first set step 2 did not yet code studies with the model, so its tiers do not differ. Its paper counts differ
  because the model wrote new search terms. The code does this since later the same day; these runs do not show it.
