# pairwise_bt — two-stage pairwise (Bradley-Terry) review of research ideas

> **On this branch (`ideas_review`):** only this folder and `python/tests/test_pairwise_bt.py` were added; no
> other file was changed. The related changes to `evidence_based/` (2 + 2 notes of 20 words, re-asking broken
> answers, the API key removed from `config.yaml`), `embedding_novelty/` and `zeus/llm.py` (rate limits inside
> HTTP 400) are on [`Yujin_branch`](https://github.com/TK-Computational-Social-Science/css-tk-zeus/tree/Yujin_branch)
> ([diff against this branch](https://github.com/TK-Computational-Social-Science/css-tk-zeus/compare/ideas_review...Yujin_branch)).
> This code reads the reviewer's old paragraphs and the new 2 + 2 lists; the equal-length notes need those changes.

The Zeus team's idea review protocol (plan agreed on 2026-12-16; current version **v3**, 2026-12-18). LLM judges
compare ideas two at a time; a Bradley-Terry (BT) model turns the choices into scores. Stage 1 drops the weakest
ideas; stage 2 ranks the survivors, one question per element.

[![Protocol](figures/protocol.png)](figures/protocol.pdf)

*Figure: the protocol ([PDF](figures/protocol.pdf), source [`figures/protocol.tex`](figures/protocol.tex)).*

## The protocol (v3)

**Inputs.** The ideas, plus two inputs made by the other tracks of `idea_scoring/`:

- `../evidence_based/` (reviewer LLM): per idea, *keep* or *reject*, and 2 strengths + 2 weaknesses of exactly
  20 words each. The strengths and weaknesses are the **notes** shown to the judges.
- `../embedding_novelty/`: the 3 arXiv abstracts closest to each idea (`semantic_nearest`), the **papers** shown
  to the judges.

**Stage 1, screen.** Every pair of ideas, in both orders, by every judge, with the idea text only, on the overall
question. BT with a position term per judge, cluster bootstrap over pairs. An idea is dropped if
P(among the weakest 30%) ≥ .5, or if the reviewer rejects it. The rule is written to `rule.json` before any call.

**Stage 2, finals.** The survivors, every pair, both orders, every judge, one prompt and one BT per element:

| element | question the judges answer | context |
|---|---|---|
| **overall** (final ranking) | Which of these two research ideas is better? | notes |
| soundness | Which idea has the sounder mechanism, the more plausible reason why reading the text would change the measured attitude? | notes |
| originality | Which idea proposes the more novel and creative mechanism? | papers |
| interpretability | If each study found the predicted effect, which result could be attributed more clearly to the proposed mechanism? | notes |

- Every prompt gives the role used in Zeus's own `idea_review` prompt (a grant-committee member for survey
  experiments, like TESS), the study, the two ideas and the question. The judge compares the two ideas in 2-4
  sentences, then answers A or B.
- overall is the plain pairwise question of the comparative-judgment literature (Thurstone; "which is better?").
  The other three take their wording from Zeus's rubric. They are meant to be distinct: does it work
  (soundness), is it new (originality), could a result be read as evidence for the mechanism (interpretability,
  i.e. the construct validity of the manipulation). Zeus's *promise* and *contribution* overlap with these and
  *quality* (generalization) was too broad, so they are not used.
- Every run reports: same winner in both orders per judge, agreement between judges, correlations between
  elements, and (by default) the ranking with vs without notes and papers.

## Status (2026-12-18)

On the 17-idea test set (`tests/idea_test_set/affective_polarization/tk-glm`), with 2 judges (tk-qwen, tk-gemma):

- **Works:** the pipeline end to end; stage 1 drops 7 of the 8 weak ideas (intended quality ≤ 4) and none of the
  good ones; the notes are equal in count and length; judges are more consistent than in the first run.
- **Originality is the strongest element:** Spearman +0.85 with intended quality over the 9 good ideas, the same
  winner in both orders for 96% of clearly different pairs, and the two judges agree on 97%.
- **The overall ranking is still weak among the good ideas** (+0.44). The answer key separates good ideas mostly
  by novelty, and overall gives it only part of the weight. Averaging overall and originality gave +0.84 on this
  set, but that was chosen after seeing the key: it must be checked on the second test set (`scicloud-glm`)
  before it becomes the rule.
- **Not yet done:** a third judge; the second test set; stage 1 with the v3 question (the runs below reused the
  v1 stage 1).

## How the protocol got here

Five versions were run on the **same 10 survivors** (9 good ideas, intended quality 5-10), with the same two
judges. Each row changes one part of the protocol (the code fixes, the prompt, the notes, the questions).

| version | what changed | why | overall: Spearman with intended quality (9 good) | same winner in both orders, far / close pairs | first-shown idea chosen (qwen / gemma) |
|---|---|---|---|---|---|
| original (2026-12-17) | team code as merged (commit d2ddc18) + first BT script; notes = reviewer paragraphs split into 2 + 2 points | | **+0.64** | 75% / 50% | 71% / 64% |
| v1 (2026-12-17) | fixes #1-#11: rate limits, API key, list-format notes (3 + 3), reviewer reject in stage 1, ... | the original run broke on these | +0.42 | 65% / 46% | 73% / 70% |
| v2 prompt (2026-12-18) | compare briefly, then decide; ties allowed; concrete overall question without novelty | judges fell back on the position for close pairs | +0.56 | 73% / 43% | 40% / 57% |
| v2 + 2 × 20-word notes | reviewer writes 2 + 2 points of exactly 20 words | equal text per idea and side | +0.25 | 85% / 57% | 40% / 53% |
| **v3 (current)** | plain questions from Zeus's rubric; overall = "which is better?"; elements soundness, originality, interpretability | v2's questions mixed criteria and excluded novelty | +0.44 | 83% / 57% | 61% / 67% |

Far = intended quality at least 3 apart (24 pairs x 2 judges); close = at most 1 apart (14 x 2).

Novelty element across versions (9 good ideas): original +0.85 (both of Bandel's lists), v1 +0.71, v2 +0.84,
**v3 originality +0.85**. Other v3 elements: soundness +0.54, interpretability −0.05.

What improved, and what did not:

- **Consistency improved.** For clearly different pairs the judges gave the same winner in both orders 83-85% of
  the time with the equal-length notes (75% at the start); for close pairs 57% (50%). This is measured on
  hundreds of answers, so it is the firmer result.
- **The share of first-shown winners** fell with v2 (compare first) and rose again with v3's plain questions.
  It does not bias the ranking (both orders are asked and the BT model has a position term per judge), but a
  pair answered by position carries no information.
- **Accuracy on the overall question did not improve.** It moved between +0.25 and +0.64 with small changes.
  With 9 good ideas, 4 of them tied at intended quality 10, a difference of 0.3 is within noise.
- **Why overall stays weak here:** the test set's intended quality among good ideas is mostly novelty
  ("tested many times" = 5, "never applied this directly" = 10). A question that does not stress novelty cannot
  match it well; originality does (+0.85).
- **The elements measure different things in v3.** Spearman between element scores: originality vs the
  others +0.43, +0.43, −0.17; overall vs soundness +0.72, vs interpretability +0.75. Interpretability cannot
  be checked with this answer key, which does not score it.

## How to run

```bash
cd <repo root>
PY=python/src/zeus/idea_scoring
# 0. reviewer (notes for stage 2, keep/reject for stage 1)
python $PY/evidence_based/run_idea_review.py --input IDEAS.csv --output-dir RUNS/attila --run-id review \
    --model REVIEWER --models-yaml models.yaml --env-file .env \
    --compare-csv $PY/embedding_novelty/reports/idea_neighbor_abstracts_by_novelty.csv
# 1. stage 1: BT screen + the reviewer's reject
python $PY/pairwise_bt/bt_two_stage.py stage1 WORK --judges J1 J2 J3 --ideas-csv IDEAS.csv --study STUDY.yaml \
    --screen-reject RUNS/attila/review --models models.yaml --env .env
# 2. stage 2: overall, soundness, originality, interpretability (+ ablations without notes / papers)
python $PY/pairwise_bt/bt_two_stage.py stage2 WORK --judges J1 J2 J3 --ideas-csv IDEAS.csv --study STUDY.yaml \
    --notes RUNS/attila/review --papers $PY/embedding_novelty/reports --models models.yaml --env .env
# test set only: compare a finished run with the answer key
python $PY/pairwise_bt/evaluate_test_set.py WORK --ideas-csv IDEAS.csv
```

- Use the same judges in both stages; at least 3, from model families other than the idea writer's and the
  reviewer's.
- `--show-prompt` prints the prompts and the number of calls without calling anything.
- `--prompt v1` / `--prompt v2` reproduce the earlier versions. `--no-ablation` skips the with/without runs.
- `--retest N --tag NAME` asks every call again as fresh answers (a test-retest) and writes to
  `idea_bt/stage2_NAME`; `--tag` alone keeps earlier results.
- Every answer is logged in `WORK/calls.jsonl`; a re-run with the same prompts costs nothing.
- Results: `WORK/idea_bt/stage1/` (`rule.json`, `survivors.csv`, `summary.md`) and `WORK/idea_bt/stage2/`
  (`final_ranking.csv`, `summary.md`, `judges.csv`, `element_correlations.csv`).
- Test set: `IDEAS.csv` = `tests/idea_test_set/affective_polarization/tk-glm/ideas.csv`, `STUDY.yaml` =
  `studies/affective_polarization.yaml`. `bt_two_stage.py` never reads the answer-key columns.

## Every change, with the reason

Each change is also marked in the code with a `PRELIMINARY RUN (2026-12-17 ...)` or `(2026-12-18 ...)` comment.
The first run is written up in [`PRELIMINARY_RUN_2026-12-17.md`](PRELIMINARY_RUN_2026-12-17.md).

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
| 12 | Verification run: judges often named a different winner when only the order of the two ideas changed, mostly for close pairs (position bias). | Prompt v2: compare briefly, then decide; ties allowed. Run on 2026-12-18 (results below). Kept as `--prompt v2`. | `bt_two_stage.py` (`TAIL_V2`, `finish`, `judge_table`) |
| 13 | No real test-retest was possible: identical requests come back from the call log. | `--retest N` asks again as new Zeus replicates; `--tag NAME` keeps earlier results (`stage1_NAME`, `stage2_NAME`). | `bt_two_stage.py` (`ZeusAsker`, `stage_dir`) |
| 14 | The checks against the answer key were done with a script outside the repo. | `evaluate_test_set.py`: Spearman with intended quality per task, the position-bias table and the reviewer's keep/reject. Test set only. | `pairwise_bt/evaluate_test_set.py` |
| 15 | Attila's notes were 3 + 3 points of uneven length (17-30 words), so ideas and sides got unequal amounts of text. Cutting them to one length afterwards cut 39 of 40 points mid-sentence and lost the key clause. | Attila's reviewer writes **exactly 2 strengths + 2 weaknesses of exactly 20 words** each (prompt and examples rewritten). The judges see them numbered 1, 2. Nothing is cut; the length spread is reported in `summary.md`. Rerun on the 17 test ideas: all 68 points had exactly 20 words; keep/reject unchanged (16/17 right). | `evidence_based/prompts/idea_review_user.txt`, `parsing_and_scoring.py` (`N_POINTS`, `POINT_WORDS`), `bt_two_stage.py` (`N_POINTS`, `idea_block`), `zeus/llm.py` (mock) |
| 16 | The v1/v2 questions listed several criteria and "do not consider ..." exclusions. v2's overall left novelty out, while the test set's quality among good ideas is mostly novelty ("tested many times" = 5, "never applied this directly" = 10). | **Prompt v3 (default):** Zeus's grant-committee role; overall is the plain pairwise question of the comparative-judgment literature; three elements, one plain question each from Zeus's rubric (soundness, originality, interpretability); no exclusion lists; A or B. | `bt_two_stage.py` (`SYSTEM_V3`, `QUESTIONS_V3`, `DEFAULT_ELEMENTS`, `PAPER_TASKS`) |
| 17 | The protocol was described only in text. | Figure of the protocol (TikZ source + PDF + PNG). | `figures/protocol.tex` |

## Open decisions for the team

- **The final score.** overall alone, or overall + originality (better on this test set, chosen after seeing
  the key). Decide after the second test set.
- **A third judge.** tk-mistral is blocked (403) on the TK gateway; the other models there are Qwen, Gemma and
  GLM-Flash (the idea writer's family). Options: gpt-oss-120b on GenAI4Science (rate limits are now retried),
  tk-mistral once unblocked, or a paid API.
- **The reviewer model.** It should come from a family other than the idea writer's and the judges'
  (now glm-5.3, the same family as the test ideas' writer).
- **Bandel's retrieval.** Neighbours from the idea's own text work; a wider corpus than arXiv (OpenAlex,
  Semantic Scholar) would help for social science.
