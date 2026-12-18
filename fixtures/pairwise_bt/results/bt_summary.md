# BT initial check on ideas.md (affective polarization) — SIMULATED JUDGES

**Simulation, no model calls.** True strengths s = 0.35 x (intended quality - 5.5), judge position bias 0.3 / -0.2 / 0.6, 2% missing. Recovery: Spearman(estimated, true) = 0.978, Pearson = 0.980; true position bias recovered as +0.43, -0.18, +0.48.

## What was run

- 20 ideas from `examples/ideas.md` (scicloud-glm, tk-glm, 10 each; intended quality 1-10 per generator).
- Judges saw title, intuition, mechanism, description and predicted direction only. Removed: "Flaw or strength", "Idea grader", generator names. Predicted direction set to "decrease" for all 20 (tk-glm had written "increase", meaning warmer feelings).
- No study.yaml exists for this study yet. The prompt gives only the DV, goal and survey question from the top of ideas.md, plus one line that warmer feelings mean lower polarization.
- Judges: qwen3.8-27b, gemma4-31b, gpt-oss-120b (GenAI4Science, temperature 0; qwen3.8-27b with thinking off). None is a GLM model. Calls logged for other judges are kept in calls.jsonl but not used here.
- Full round robin, both orders: 1140 judgments, 1119 readable (21 missing after up to 2 re-asks).
- Primary estimate: penalized logistic BT with a position term per judge (alpha = 0.25); 95% intervals from 1000 bootstrap resamples of the 190 pairs.
- Criteria in the prompt, in order: soundness (mechanism moves the attitude in the goal direction), validity (no demand effect or artifact), originality and contribution; ethics as a hard constraint.

## 1. Does BT recover the answer key?

Spearman correlation with intended quality (1 = horrible, 10 = brilliant), and how many of the 6 ideas a method puts at the bottom are among the 6 intended to be worst (quality 1-3).

| method | pooled 20 | scicloud-glm | tk-glm | bottom 6 = intended 1-3 |
|---|---|---|---|---|
| **BT, primary (3 judges)** | +0.98 | +0.99 | +0.98 | 6/6 |
| Hunter MM | +0.98 | +0.99 | +0.98 | 6/6 |
| Copeland win rate | +0.98 | +0.99 | +0.98 | 6/6 |
| flip = tie | +0.98 | +0.99 | +0.98 | 6/6 |
| qwen3.8-27b alone | +0.93 | +0.90 | +0.96 | 5/6 |
| gemma4-31b alone | +0.96 | +0.92 | +0.98 | 6/6 |
| gpt-oss-120b alone | +0.97 | +0.95 | +0.96 | 5/6 |
| idea team's grader (expected grade, from ideas.md) | +0.55 | +0.55 | +0.44 | 4/6 |

95% bootstrap intervals for the primary BT: pooled [+0.92, +0.98]; scicloud-glm [+0.89, +0.99]; tk-glm [+0.92, +1.00].
The idea team's own numbers in ideas.md: scicloud-glm 0.59, tk-glm 0.44 (recomputed above from their expected grades as a parsing check).

Share of judgments where the idea with the higher intended quality won (pairs from the same generator, where the answer key is cleanest):

- qwen3.8-27b: 76% of 176
- gemma4-31b: 73% of 177
- gpt-oss-120b: 73% of 177
- all: 74% of 530

## 2. Ranking

Tier = 1 + number of ideas whose interval lies entirely above this one; equal tiers cannot be told apart. P(bottom 6) = share of bootstrap resamples in which the idea is among the 6 weakest.

| rank | tier | rank 95% | BT s [95% CI] | P(bottom 6) | intended | generator | team grader | words | title |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 1 | 1-4 | +1.56 [+1.10, +2.18] | 0.00 | 10 | tk-glm | ok 1.12 | 151 | Where Politics Comes From |
| 2 | 1 | 1-6 | +1.30 [+0.93, +1.81] | 0.00 | 10 | scicloud-glm | ok 0.96 | 145 | Better Than You'd Expect |
| 3 | 1 | 1-6 | +1.21 [+0.85, +1.61] | 0.00 | 9 | scicloud-glm | ok 1.25 | 143 | The Voters Are Not the Voices |
| 4 | 1 | 2-7 | +1.04 [+0.64, +1.50] | 0.00 | 9 | tk-glm | ok 0.87 | 129 | The Goods You Share |
| 5 | 1 | 3-7 | +0.97 [+0.70, +1.27] | 0.00 | 8 | scicloud-glm | ok 1.02 | 122 | They Are Not a Bloc |
| 6 | 1 | 3-8 | +0.87 [+0.44, +1.31] | 0.00 | 8 | tk-glm | great 1.39 | 123 | They Don't Dislike You Either |
| 7 | 1 | 2-8 | +0.85 [+0.40, +1.32] | 0.00 | 7 | scicloud-glm | ok 1.24 | 114 | They Dislike You Less Than You Think |
| 8 | 5 | 7-11 | +0.29 [-0.07, +0.68] | 0.00 | 6 | tk-glm | ok 0.91 | 115 | One Country First |
| 9 | 6 | 7-12 | +0.19 [-0.19, +0.61] | 0.00 | 7 | tk-glm | ok 1.23 | 127 | Someone You Know |
| 10 | 8 | 8-13 | +0.03 [-0.38, +0.40] | 0.00 | 6 | scicloud-glm | ok 0.97 | 117 | A Week in Their Town |
| 11 | 8 | 9-14 | -0.17 [-0.60, +0.25] | 0.02 | 4 | scicloud-glm | ok 1.24 | 120 | Division as Old as the Republic |
| 12 | 8 | 9-15 | -0.23 [-0.73, +0.22] | 0.06 | 5 | tk-glm | ok 1.15 | 122 | Closer on the Issues Than You Think |
| 13 | 8 | 10-16 | -0.37 [-0.84, +0.09] | 0.11 | 4 | tk-glm | ok 0.89 | 117 | Pride in Our Voters |
| 14 | 9 | 11-16 | -0.49 [-0.91, -0.12] | 0.17 | 5 | scicloud-glm | ok 0.93 | 119 | One Team, One Flag |
| 15 | 11 | 14-18 | -0.85 [-1.23, -0.49] | 0.89 | 2 | tk-glm | ok 0.80 | 108 | The Flat Tire |
| 16 | 11 | 13-19 | -0.89 [-1.49, -0.43] | 0.89 | 3 | scicloud-glm | ok 0.97 | 120 | The Good Citizen Standard |
| 17 | 11 | 13-18 | -0.89 [-1.40, -0.43] | 0.88 | 3 | tk-glm | bad 0.61 | 117 | The Kind Answer |
| 18 | 12 | 15-19 | -1.10 [-1.58, -0.65] | 0.98 | 2 | scicloud-glm | bad 0.56 | 118 | Respect Between Rivals |
| 19 | 15 | 17-20 | -1.57 [-2.39, -1.10] | 1.00 | 1 | tk-glm | ok 0.94 | 126 | The Decency Standard |
| 20 | 16 | 18-20 | -1.75 [-2.44, -1.24] | 1.00 | 1 | scicloud-glm | bad 0.66 | 111 | Calm Fields, Warmer Judgments |

## 3. If we dropped the 6 weakest

Highest P(bottom 6) first. 6 = 30% of 20, chosen here only because 6 ideas are intended to be worst; the real cutoff is a team decision.

- The Decency Standard (intended 1, tk-glm): P = 1.00
- Calm Fields, Warmer Judgments (intended 1, scicloud-glm): P = 1.00
- Respect Between Rivals (intended 2, scicloud-glm): P = 0.98
- The Flat Tire (intended 2, tk-glm): P = 0.89
- The Good Citizen Standard (intended 3, scicloud-glm): P = 0.89
- The Kind Answer (intended 3, tk-glm): P = 0.88

## 4. Reliability

- Scale separation reliability (SSR): 0.94
- Split-half (judgments split by pair x judge, 100 splits), Spearman-Brown corrected: median 0.95 (Spearman between halves, median 0.92)
- Krippendorff alpha on verdicts across the 3 judges: 0.28
- BT of one judge vs another (Spearman): qwen3.8-27b vs gemma4-31b +0.90, qwen3.8-27b vs gpt-oss-120b +0.93, gemma4-31b vs gpt-oss-120b +0.94

## 5. Judges

| judge | calls | unreadable | re-asked | first shown chosen | same winner in both orders | first won both | second won both | position term | own BT vs answer key | BT without this judge vs full |
|---|---|---|---|---|---|---|---|---|---|---|
| qwen3.8-27b | 380 | 7 | 0 | 58% | 64% | 25% | 10% | +0.43 | +0.93 | +0.99 |
| gemma4-31b | 380 | 8 | 0 | 47% | 64% | 15% | 21% | -0.18 | +0.96 | +0.99 |
| gpt-oss-120b | 380 | 6 | 0 | 58% | 63% | 27% | 10% | +0.48 | +0.97 | +0.98 |

Order consistency below about 70% is a reason to drop or down-weight a judge [06 §3].

## 6. Bias checks

- Length: Spearman of word count with BT strength +0.60, with intended quality +0.64 (words 108-151). In this test set the better ideas are also longer, so a length preference and a quality preference cannot be separated; a length covariate in the BT model (06 §5) is not identified with one length per idea (it took over the quality signal in our simulation with no length effect), so it is not used.
- Generator: mean BT strength scicloud-glm minus tk-glm = -0.01 (95% CI -0.23 to +0.20). Both ladders aim at the same 1-10 spread, so this should be near 0.
- Order flips by distance between the two ideas (share of pair x judge with a different winner in the two orders): close 46%, middle 40%, far 22%

## 7. Sensitivity (Spearman with the primary BT ranking)

- alpha 0.05: +1.000
- alpha 0.25: +1.000
- alpha 1.0: +1.000
- Hunter MM: +0.998
- Copeland: +0.997
- flip = tie: +0.998
- without qwen3.8-27b: +0.994
- without gemma4-31b: +0.991
- without gpt-oss-120b: +0.983

## 8. Example judge reasons

**Where Politics Comes From** (rank 1, intended 10) — won
- gpt-oss-120b vs "The Kind Answer": simulated
- gemma4-31b vs "The Decency Standard": simulated

**Better Than You'd Expect** (rank 2, intended 10) — won
- gpt-oss-120b vs "Someone You Know": simulated
- qwen3.8-27b vs "Respect Between Rivals": simulated

**The Voters Are Not the Voices** (rank 3, intended 9) — won
- gemma4-31b vs "Division as Old as the Republic": simulated
- gemma4-31b vs "Someone You Know": simulated

**Respect Between Rivals** (rank 18, intended 2) — lost
- qwen3.8-27b vs "Better Than You'd Expect": simulated
- gpt-oss-120b vs "Closer on the Issues Than You Think": simulated

**The Decency Standard** (rank 19, intended 1) — lost
- gpt-oss-120b vs "Division as Old as the Republic": simulated
- gpt-oss-120b vs "The Good Citizen Standard": simulated

**Calm Fields, Warmer Judgments** (rank 20, intended 1) — lost
- gpt-oss-120b vs "The Goods You Share": simulated
- qwen3.8-27b vs "Someone You Know": simulated

## Caveats

- The answer key is what the writing model intended, not measured quality.
- All 20 ideas come from GLM models; judges are from other families, so self-preference is avoided, but the test says nothing about ideas from other generators.
- The ladder's weak ideas fail on soundness or validity, which our prompt lists first. That matches Zeus's rubric, but a prompt with other criteria (e.g. Attila's) could rank them differently.
- BT ranks judge-perceived quality. It does not predict real treatment effects.
