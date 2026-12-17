# pairwise_bt — two-stage pairwise (Bradley-Terry) review of research ideas

Plan agreed by the Zeus team on 2026-12-16:

1. **Stage 1 (screen).** LLM judges compare every pair of ideas on one overall question, using the idea text
   only. The clearly weakest ideas are dropped.
2. **Stage 2 (finals).** The survivors are compared again, once per element:
   - overall and soundness, with Attila's strengths/weaknesses as context (equal count and length per idea);
   - novelty, with Bandel's nearest papers as context.

   Overall is the final ranking. The other elements are diagnostics.

The method is one file, `bt_two_stage.py`, with three commands: `stage1`, `stage2` and `sim` (offline, fake
judges). It reads the output folders of `../evidence_based/` (Attila) and `../embedding_novelty/` (Bandel) as
they are. Its docstring lists every option. `evaluate_test_set.py` checks a finished run against the test set's
answer key.

## Status (2026-12-17, end of day)

- **Works.** The pipeline runs end to end on the 17 test ideas. Attila's reviewer, stage 1 and stage 2 read each
  other's outputs. The problems found in the preliminary run are fixed and tested ([changes](#preliminary-run-2026-12-17-and-what-was-changed)).
- **Stage 1 does its job.** With the reviewer's reject added, it dropped 7 of the 8 ideas with intended quality
  4 or less (not T02) and none of the good ones.
- **Stage 2 does not yet rank the good ideas well.** The final score (overall + notes) correlates +0.42 with
  intended quality over the 9 good ideas (preliminary run: +0.64). With 9 ideas and 2 judges both numbers are
  rough. Novelty without papers did best (+0.84).
- **Main problem found: position bias.** When two ideas are close, a judge often gives a different winner when
  only the order changes. In stage-2 overall this happens even for pairs far apart ([details](#position-bias-found-after-the-verification-run)).
- **Next.** Run `--prompt v2` (added, not yet run) on the same 10 survivors; add a third judge; run a real
  test-retest ([next run](#next-run-planned-2026-12-18)).

## How to run (recommended settings)

```bash
cd <repo root>
PY=python/src/zeus/idea_scoring
# 0. Attila's reviewer (gives the notes for stage 2 and keep/reject for stage 1)
python $PY/evidence_based/run_idea_review.py --input IDEAS.csv --output-dir RUNS/attila --run-id review \
    --model REVIEWER --models-yaml models.yaml --env-file .env \
    --compare-csv $PY/embedding_novelty/reports/idea_neighbor_abstracts_by_novelty.csv
# 1. Stage 1: BT screen + the reviewer's reject
python $PY/pairwise_bt/bt_two_stage.py stage1 WORK --judges J1 J2 J3 --ideas-csv IDEAS.csv --study STUDY.yaml \
    --screen-reject RUNS/attila/review --models models.yaml --env .env
# 2. Stage 2: overall, soundness, novelty (+ the two ablations)
python $PY/pairwise_bt/bt_two_stage.py stage2 WORK --judges J1 J2 J3 --ideas-csv IDEAS.csv --study STUDY.yaml \
    --notes RUNS/attila/review --papers $PY/embedding_novelty/reports --models models.yaml --env .env
```

- Use the same judges in both stages.
- Use at least 3 judges, from model families other than the idea writer's and the reviewer's.
- `--show-prompt` prints the prompts and the number of calls without calling anything.
- `--prompt v2` uses the prompts added after the verification run (not yet run; v1 is the default).
- `--retest N --tag NAME` asks every call again as fresh answers and writes to `idea_bt/stage2_NAME`.
- On the test set, `evaluate_test_set.py WORK --ideas-csv IDEAS.csv` compares a run with the answer key and
  prints the position-bias table. `bt_two_stage.py` itself never reads the answer key.
- Every answer is logged in `WORK/calls.jsonl`, so a re-run with the same prompts costs nothing.

Results:

- `WORK/idea_bt/stage1/`: `rule.json` (written before any call), `survivors.csv` (its `keep` column can be
  edited before stage 2), `summary.md`.
- `WORK/idea_bt/stage2/`: `final_ranking.csv` and `summary.md`. The summary covers the ranking, the
  correlations between elements, both ablations and the judge checks.

For the test set: `IDEAS.csv` = `tests/idea_test_set/affective_polarization/tk-glm/ideas.csv` and
`STUDY.yaml` = `studies/affective_polarization.yaml`. Answer-key columns (`intended_quality`, `flaw`) are never
read.

## Runs so far: test, fix, re-test

| | Preliminary run | Verification run |
|---|---|---|
| Code | before the fixes | with changes #1-#11 below |
| Reviewer notes (Attila, glm-5.3) | paragraphs, split by regex | 3 + 3 point lists, severity kept apart |
| Stage 1 | BT only: 5 dropped, 12 survivors | BT + reviewer reject: 7 dropped, 10 survivors |
| Stage-2 elements | overall, soundness, validity, novelty (+ no-notes ablation) | overall, soundness, novelty (+ no-notes and no-papers ablations) |
| Papers for novelty (Bandel) | both of his lists | `semantic_nearest` only |
| Stage 1 vs intended quality, all 17 ideas | +0.90 | +0.90 (same answers) |
| Final score vs intended quality, 9 good ideas | +0.64 | +0.42 |
| Novelty vs intended quality, 9 good ideas | +0.85 | +0.71 (without papers: +0.84) |

Judges in both runs: tk-qwen and tk-gemma, temperature 0, both orders of every pair. Details:
[`PRELIMINARY_RUN_2026-12-17.md`](PRELIMINARY_RUN_2026-12-17.md) and [Verification run](#verification-run-with-the-changed-code-2026-12-17).

**This was not a test-retest of the judges.** The re-test changed the code, the notes and the papers on
purpose. Identical requests are also answered from the call log (`calls.jsonl`), so stage 1 and
`overall_no_notes` reused the answers of the first run instead of asking again. What the runs do show about
reliability:

- Same pair, both orders, within a run: see the position-bias table below.
- The two judges with each other: when each judge gave the same winner in both orders, they agreed on 96% of
  pairs in stage 1, and on 76-100% in stage 2, depending on the task.
- Overall with notes vs without notes: Spearman +0.68 (preliminary run +0.70).

A real test-retest (same prompts, fresh answers) is now possible with `--retest 1 --tag retest1`. At temperature
0 the answers may come out almost the same, so this checks how stable the judges are, not whether they are right.

## Position bias (found after the verification run)

Every pair is asked in both orders. A judge that names a different winner when only the order changes could
not tell the two ideas apart and fell back on the position: both judges chose the first-shown idea more often
than half the time (stage 2: tk-qwen 59-80%, tk-gemma 53-70%, by task).

Same winner in both orders, by how far apart the two ideas are in intended quality (verification run; output of
`evaluate_test_set.py`; the answer key is used here only for this check):

| | pairs ≥ 3 apart | pairs ≤ 1 apart | judges agree (both consistent) |
|---|---|---|---|
| Stage 1 | 92% | 68% | 96% |
| Stage 2, overall + notes | **65%** | 46% | 88% |
| Stage 2, overall, no notes | 71% | 46% | 88% |
| Stage 2, soundness + notes | 71% | 64% | 76% |
| Stage 2, novelty + papers | 88% | 54% | 96% |
| Stage 2, novelty, no papers | 90% | 68% | 100% |

Counted over judge x pair. Stage 2 has 24 pairs ≥ 3 apart and 14 pairs ≤ 1 apart.

- **The bias does not move any idea up or down.** Each pair is asked in both orders and the BT model has a
  position term per judge. But a pair answered by position carries no information, so the order of close ideas
  is noisy.
- **Most of it is on close pairs, which is expected.** 4 of the 9 good ideas have intended quality 10. Stage 1
  and novelty are consistent on far pairs (about 90%), so the code is not the cause.
- **Stage-2 overall is the weak spot.** Only 65% on far pairs. Among good ideas only, the v1 question ("the
  stronger research idea", three criteria in order) seems too vague, and this is the final score.

What `--prompt v2` changes (code and tests added on 2026-12-17; **not yet run on real judges**):

1. **A concrete overall question:** "if both studies were run on a national sample exactly as described, which
   idea is more likely to produce a real change in the measured attitude in the goal direction?" Novelty is
   left out of overall, because it is its own element. So v2's overall measures something narrower than v1's.
2. **Compare first, decide after:** the judge writes 2-4 sentences comparing the two ideas, then names the
   winner (`{"comparison": ..., "winner": ...}`). In v1 it wrote one sentence.
3. **Ties allowed:** "tie" counts as half a win for each idea, so a forced guess no longer adds noise. The
   judge table now reports the share of ties; "first shown chosen" is counted over non-tie answers.

v1 stays the default until v2 has been compared on the same ideas.

## Preliminary run (2026-12-17) and what was changed

All 17 test ideas went through Attila's reviewer (glm-5.3, his settings), stage 1 and stage 2. The judges were
tk-qwen and tk-gemma. Full write-up: [`PRELIMINARY_RUN_2026-12-17.md`](PRELIMINARY_RUN_2026-12-17.md).

Each change below is marked in the code with a `PRELIMINARY RUN (2026-12-17 ...)` comment that says what happened
and what was changed.

| # | What happened | What was changed | Where |
|---|---|---|---|
| 1 | GenAI4Science (40 requests/min) reports a rate limit as HTTP 400 with "429" in the body. Zeus retried only real 429s, so all 14 of Attila's calls failed within a second and his runner stopped. | A 400 that reports a rate limit now counts as a 429. Rate limits get up to 8 retries; each waits 5-40 s, or longer if the server names a wait ("Try again in 60s"). The longer wait was added after 2 of 17 calls still failed in the verification run. A test was added. | `zeus/llm.py` (`_is_rate_limit`), `tests/test_http.py` |
| 2 | A real API key was written in a config file in this public repo. | The key line is set to `null`, with a note to use `.env`. **The key must still be revoked: it stays in the git history.** | `evidence_based/config.yaml` |
| 3 | Attila's strengths/weaknesses were one paragraph each, in a different shape per idea (62-172 words, `(1)(2)` / `;` / sentences), with labels such as `FATAL FLAW (Method):` and `Minor notes:` in the text. Stage 2 split them by regex; a `Minor notes:` label reached the judges for the two top-ranked ideas. | The reviewer prompt asks for JSON lists of exactly 3 points each, most important first, and the severity in a separate `weakness_severity` list (fatal / major / minor). There are no labels or authority words ("well-established") in the text. A wrong count is a warning, not a re-ask. Old paragraph answers still work. The BT code uses the lists as they are and keeps the regex split only for older runs. | `evidence_based/prompts/*`, `parsing_and_scoring.py` (`validate_review`), `analyze_idea_reviews.py`, `bt_two_stage.py` (`load_notes`) |
| 4 | glm-5.3 reviewed ideas written by a GLM model (self-preference risk). | Attila's runner warns when the reviewer and the idea writer are from the same model family. | `run_idea_review.py` (`_same_family_warnings`) |
| 5 | Stage 1 (BT only, K = 30%) dropped 5 ideas, all 4 smoke tests and T03. It kept T01, T02, T04 (intended quality 1, 2, 4). Attila's keep/reject matched the answer key for 16 of 17 ideas. | `--screen-reject`: an idea is also dropped if at least half of the reviewer's valid reviews say "reject". Only the decision is read, never the 1-5 scores. The rule goes into `rule.json` before any call. | `bt_two_stage.py` (`stage1`, `load_decisions`) |
| 6 | Stage-2 validity correlated .92 with overall: the judges did not separate them. | validity is no longer a default element (still available with `--elements`). The default is 3 elements, 25% fewer calls. | `bt_two_stage.py` (`DEFAULT_ELEMENTS`) |
| 7 | Novelty with Bandel's papers matched intended quality best (ρ .85 over the 9 good ideas). But many papers were off-topic, so it was unclear what drove the result. | New ablation `novelty_no_papers` (same prompt, no papers), reported next to `overall_no_notes`. | `bt_two_stage.py` (`NO_PAPERS`) |
| 8 | Bandel's `combination_evidence` papers are found through an identified mechanism that was wrong for several ideas (T09 and T16 got a statistical-physics model of opinion dynamics). His `semantic_nearest` papers (nearest to the idea's own text) were on topic. | `--paper-list` defaults to `semantic_nearest`. `all` gives the old merge. | `bt_two_stage.py` (`load_papers`) |
| 9 | Bandel's novelty is per mechanism, so ideas with the same mechanism tie (9 of 17 = 0.000). His ranking file also carried `intended_quality` (the answer key). | The answer-key column was removed from that deliverable. An `ideas_sharing_mechanism` column shows the ties. A "Known issues" section was added to his README. The method itself is unchanged: re-running it needs his model and arXiv index. | `embedding_novelty/score_unscored.py`, `reports/novelty_ranking_all_ideas.*`, `README.md` |
| 10 | tk-qwen chose the first-shown idea 65% of the time. It gave the same winner in both orders only 70% of the time. Only 2 judges were available. | Judges below 70% and runs with fewer than 3 judges are now flagged in `summary.md` (before: console only). | `bt_two_stage.py` (`md_judges`, `judge_warnings`) |
| 11 | In the verification run, glm-5.3's answer for T15 was broken JSON. `--retry-errors` did not retry it (it is not an "error", only `schema_valid: false`). A re-sent identical request would also have returned the cached broken answer. | `--retry-errors` now also re-asks unparseable answers, as a new Zeus replicate (the logical repeat stays the same). A test was added. | `evidence_based/io_utils.py` (`load_completed_keys`, `count_invalid_answers`), `run_idea_review.py` |
| 12 | After the verification run: judges often gave a different winner when only the order changed (see [Position bias](#position-bias-found-after-the-verification-run)). | `--prompt v2`: concrete overall question, compare first, ties allowed. Opt-in; not yet run. Tests added. | `bt_two_stage.py` (`OVERALL_V2`, `TAIL_V2`, `criteria`, `finish`, `judge_table`) |
| 13 | No real test-retest was possible: identical requests come back from the call log. | `--retest N` asks again as new Zeus replicates; `--tag NAME` keeps earlier results (`stage1_NAME`, `stage2_NAME`). | `bt_two_stage.py` (`ZeusAsker`, `stage_dir`) |
| 14 | The checks against the answer key were done with a script outside the repo. | `evaluate_test_set.py`: Spearman with intended quality per task, the position-bias table and the reviewer's keep/reject. Test set only. | `pairwise_bt/evaluate_test_set.py` |

## Verification run with the changed code (2026-12-17)

Same 17 test ideas, same judges (tk-qwen, tk-gemma), with every change above switched on. Stage-1 answers and
`overall_no_notes` answers were reused from the preliminary run (same prompts, so the call log returned them).
Run folder kept outside the repo (ask Yujin).

**Attila's reviewer (glm-5.3, new list format).**
- 17 of 17 answers valid, with 3 strengths, 3 weaknesses and a severity for each weakness. No format warnings, no
  labels or authority words in the text.
- 2 calls (T14, T15) first failed on the rate limit even with the short waits; this led to the "Try again in
  60s" wait in change #1. T15's answer was then broken JSON; this led to change #11. After both, all 17 were done.
- keep/reject matched the answer key (reject if intended quality ≤ 4) for 16 of 17 ideas, as before. The miss
  is T02 (intended 2), kept.

**Stage 1 (BT + `--screen-reject`).**
- 7 ideas dropped: the 4 smoke tests and T03 (BT and reviewer), T01 and T04 (reviewer only). 10 survivors.
- Spearman(stage-1 BT score, intended quality) over all 17 ideas = +0.90 (same answers as the preliminary run).

**Stage 2 (overall, soundness, novelty + 2 ablations; 900 calls, 750 new).**
- 30 calls timed out during a TK gateway slowdown (no answer within 600 s). All 30 were re-asked automatically
  and answered. Every task ended with 180 of 180 readable answers.

Spearman with intended quality:

| method | 10 survivors (this run) | 9 good ideas (this run) | 9 good ideas (preliminary run) |
|---|---|---|---|
| BT overall + Attila notes (final score) | +0.58 | +0.42 | +0.64 |
| BT overall, no notes | +0.56 | +0.39 | +0.38 |
| BT soundness + notes | +0.48 | +0.28 | +0.25 |
| BT novelty + Bandel's papers (`semantic_nearest` only) | +0.76 | +0.71 | +0.85 (both paper lists) |
| BT novelty, no papers (new ablation) | +0.86 | **+0.84** | — |
| Stage-1 BT | +0.56 | +0.39 | +0.39 |
| Attila's 1-5 mean score | +0.27 | -0.03 | 0.00 |

The "9 good ideas" column has the same 9 ideas in both runs, so it is the one to compare. The "survivors" column
is not comparable: the preliminary run had 12 survivors, including T01 and T04.

Final ranking (intended quality in brackets): T08 (8), T09 (9), T15 (10), T17 (10), T10 (10), T16 (10),
T05 (5), T07 (7), T06 (6), T02 (2).

What this shows, and what it does not:

- **The fixes did what they were for.** Rate limits, broken answers, labels in the notes, T01/T04 surviving the
  screen, and the answer key in Bandel's file are all fixed and tested.
- **The ranking did not get better.** Overall with the new notes fell from +0.64 to +0.42 over the 9 good ideas.
  With 9 ideas and 2 judges, a Spearman this small has a standard error of roughly 0.3, so the drop may be
  noise. It is not evidence that the list format helps.
- **Bandel's papers did not help novelty.** Without papers (+0.84) matched intended quality at least as well as
  with the `semantic_nearest` papers (+0.71). Spearman(with papers, without papers) = +0.94: the judges ranked
  novelty mostly from their own knowledge.
- **Notes change the overall ranking.** Spearman(with notes, without notes) = +0.68 (preliminary: +0.70).
  Notes length is not driving it: Spearman(notes word count, overall score) = -0.15.
- **The judges are weak.** Same winner in both orders: tk-qwen 53% (overall), 64% (novelty), 40% (overall, no
  notes); tk-gemma 60% (overall), 67% (soundness). Several are below the 70% flag. A third, stronger judge is
  still the most important missing piece.

## Next run (planned 2026-12-18)

Same work folder as the verification run, so stage 1 and its survivors are reused.

```bash
# 1. prompt v2 on the same 10 survivors (3 elements, no ablations: 45 pairs x 2 orders x 2 judges x 3 = 540 calls)
python $PY/pairwise_bt/bt_two_stage.py stage2 WORK --judges tk-qwen tk-gemma --ideas-csv IDEAS.csv --study STUDY.yaml \
    --notes RUNS/attila/review --papers $PY/embedding_novelty/reports --models models.yaml --env .env \
    --prompt v2 --tag promptv2 --no-ablation
python $PY/pairwise_bt/evaluate_test_set.py WORK --ideas-csv IDEAS.csv --tag promptv2
# 2. optional: test-retest of the v1 prompts (fresh answers, 900 calls)
python $PY/pairwise_bt/bt_two_stage.py stage2 WORK ... --retest 1 --tag retest1
```

- tk-gemma takes about 45-55 s per call, so 540 calls take roughly 1.5-2 hours. The verification run (750 new
  calls) took about 2.5 hours, including a 20-minute gateway stall.
- Compare v2 with v1 on: same winner in both orders (far and close pairs), share of ties, and Spearman with
  intended quality over the 9 good ideas.
- Decide the default prompt only after this. With 9 ideas, a difference in Spearman below about 0.3 is not
  evidence either way; the consistency numbers (hundreds of answers) are the firmer test.

## Open decisions for the team

- **Prompt v1 or v2.** After the next run (above).
- **A third judge.** On the TK gateway tk-mistral is blocked (403). The remaining models there are Qwen, Gemma and
  GLM-Flash, and GLM is the idea writer's family. Options: gpt-oss-120b on GenAI4Science (now that rate limits
  are retried), tk-mistral once unblocked, or a paid API.
- **The reviewer model.** It should come from a family other than the idea writer's and the judges'. More than
  one replicate would make the notes less dependent on one draw.
- **Bandel's retrieval.** Find neighbours from the idea's own text, use a wider corpus (OpenAlex / Semantic
  Scholar), and score novelty per idea. Until then, read `novelty_no_papers` next to `novelty`.
- **Severity in the notes.** Equal count and length do not make the notes equally severe. Severity is now in a
  separate field and hidden from judges by default (`--keep-labels` shows it). Whether showing it helps is
  untested.
