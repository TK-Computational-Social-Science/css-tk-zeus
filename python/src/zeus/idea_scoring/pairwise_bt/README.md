# pairwise_bt — two-stage pairwise (Bradley-Terry) review of research ideas

Plan agreed by the Zeus team on 2026-12-16:

1. **Stage 1 (screen).** LLM judges compare every pair of ideas on one overall question, using the idea text
   only. The clearly weakest ideas are dropped.
2. **Stage 2 (finals).** The survivors are compared again, once per element:
   - overall and soundness, with Attila's strengths/weaknesses as context (equal count and length per idea);
   - novelty, with Bandel's nearest papers as context.

   Overall is the final ranking. The other elements are diagnostics.

The code is one file, `bt_two_stage.py`, with three commands: `stage1`, `stage2` and `sim` (offline, fake
judges). It reads the output folders of `../evidence_based/` (Attila) and `../embedding_novelty/` (Bandel) as
they are. Its docstring lists every option.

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
- Every answer is logged in `WORK/calls.jsonl`, so a re-run with the same prompts costs nothing.

Results:

- `WORK/idea_bt/stage1/`: `rule.json` (written before any call), `survivors.csv` (its `keep` column can be
  edited before stage 2), `summary.md`.
- `WORK/idea_bt/stage2/`: `final_ranking.csv` and `summary.md`. The summary covers the ranking, the
  correlations between elements, both ablations and the judge checks.

For the test set: `IDEAS.csv` = `tests/idea_test_set/affective_polarization/tk-glm/ideas.csv` and
`STUDY.yaml` = `studies/affective_polarization.yaml`. Answer-key columns (`intended_quality`, `flaw`) are never
read.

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

## Open decisions for the team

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
