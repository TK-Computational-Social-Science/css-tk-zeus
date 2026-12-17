# Two-stage BT on the affective-polarization test set: preliminary run (2026-12-17)

Run with the code as it was on branch ideas_review (commit d2ddc18) plus the first version of bt_two_stage.py.
The changes made afterwards are listed in README.md ("Preliminary run ... and what was changed").

## Setup

**Ideas**
- 17 ideas from `tests/idea_test_set/affective_polarization/tk-glm/ideas.csv`.
- The answer key is `intended_quality`: 0 = smoke test, 1-10 = horrible to brilliant. Judges never saw it.

**Attila's reviews**
- Attila's `evidence_based/run_idea_review.py` was run unchanged. T04-T17 were added by resuming his T01-T03 run.
- Same settings as his run: glm-5.3, his compare CSV, batch mode.
- A local wrapper only added retries for GenAI4Science rate limits (now built into `zeus/llm.py`).

**Bandel's papers**
- Bandel's `idea_neighbor_abstracts_by_novelty.csv`: the top 3 abstracts go into the novelty prompt only.

**Judges**
- tk-qwen and tk-gemma, on the TK gateway, at temperature 0.
- **This is 2 judges; the design calls for at least 3.**
  - gpt-oss-120b (GenAI4Science) was dropped: rate limits made it too slow.
  - tk-mistral returned 403 (model blocked).

**Stage 1**
- 17 ideas, all 136 pairs, both orders.
- Rule fixed before the run: K = 5; drop an idea if P(among the 5 weakest) >= .5.

**Stage 2**
- The 12 survivors, all 66 pairs, both orders.
- 5 tasks: overall + notes, soundness + notes, validity + notes, novelty + papers, and overall without notes.
- Notes were equalized to 2 strengths + 2 weaknesses per idea, each at most 40 words. Severity labels were removed.

## Results against the answer key (Spearman with intended quality)

| method | all 12 survivors | 9 good ideas (intended 5-10) | mean rank of the 4 intended-10 ideas among the 9 (best 2.5) |
|---|---|---|---|
| BT overall + Attila notes (final score) | +0.85 | +0.64 | 3.5 |
| BT overall, no notes | +0.75 | +0.38 | 4.8 |
| BT soundness + notes | +0.69 | +0.25 | 4.5 |
| BT validity + notes | +0.72 | +0.32 | 4.2 |
| BT novelty + Bandel's papers | +0.86 | **+0.85** | 3.0 |
| Stage-1 BT | +0.75 | +0.39 | 4.8 |
| Attila's 1-5 mean score | +0.61 | 0.00 | 4.8 |
| Bandel's embedding novelty | +0.35 | +0.02 | 4.4 |

**Stage 1 on all 17 ideas**
- Spearman with intended quality: +0.90.
- Dropped T11-T14 (all 4 smoke tests) and T03 (intended 3).
- T01, T02 and T04 survived, because K = 5 allows only 5 drops. They ranked 10-12 of 12 in stage 2.

## Findings

1. **The two-stage pipeline runs end to end on Attila's and Bandel's real outputs.**
   - 1,077 of 1,078 stage-2 verdicts were readable.
   - No answer-key text reached any prompt.
2. **Stage 1 works as a screen.**
   - Every smoke test dropped.
   - The worst ideas ranked last.
3. **Attila's absolute scores do not separate the good ideas.**
   - Intended 5-10 all score 4.0-4.3, so ρ = 0.00 among them.
   - BT with his notes as context reaches ρ = .64.
4. **The notes change the ranking a lot.**
   - Spearman between with notes and without notes: .70.
   - With notes, judges often repeat the rival's displayed weakness as their reason.
   - Equalizing makes the count and length of the notes equal, but not their severity. T08's two shown weaknesses were mild; rivals' were substantive. T08 ranks first with notes, third without.
5. **Novelty BT is the best single predictor of the answer key among the good ideas (ρ .85).**
   - Likely because the test set's "brilliant" ideas were written to be original.
   - Bandel's embedding novelty number did not track it (ρ .02 among the good ideas).
6. **Overall and validity correlate .92.**
   - Judges do not separate them, so report them as one [08 §2].
7. **tk-qwen has a strong position bias.**
   - First-shown chosen: 65%. Same winner in both orders: 70%, which is at the threshold.
   - The position term absorbs part of it, but a third judge is needed.

## Caveats

- The answer key is what the generating model intended, not measured quality.
- n = 9 good ideas, and 4 of them are tied at intended 10. The correlations among the good ideas are very unstable.
- Only 2 judges were used.
- **Reality check, not validation.** In the Voelkel et al. (2024) megastudy, misperception-correction interventions were among the more effective (d -.30 to -.41). This makes T08 (a meta-perception correction, intended 8) ranking high plausible.
- A "Minor notes:" label bug (T08 and T17 only) was found and fixed. Those pairs were re-run, and win rates moved little (T08 .89 -> .84).

## Open decisions for the team

- **A third judge.** Options: gpt-oss-120b when GenAI4Science is less loaded, tk-mistral once unblocked, or a paid API.
- **Severity balance in the notes.** Either ask for the k most serious weaknesses per idea in the same format, or report with and without notes side by side.
- **Elements.** Keep overall (= validity), soundness and novelty, i.e. 3 elements.
- **Drop rule.** Is K = 30% right? Three intended-1 to 4 ideas survived stage 1.

The run folders (call logs, judgments, all 17 reviews) are kept outside the repo; ask Yujin.
