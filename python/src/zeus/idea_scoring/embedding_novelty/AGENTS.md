# Idea scoring — grounded combination novelty (whole-arXiv reference)

> **On `balint-integration`:** `index/`, `reports/`, `legacy/` and `draft.pdf` are not in git. Restore them,
> byte for byte, with `python tools/fetch_idea_scoring_data.py` from the repository root.

Deterministic, LLM-free scorer for research-idea cards, ranked for **novelty**
relative to a **pre-made, whole-arXiv embedding database** of paper abstracts.
It is the grounded embedding-based counterweight to the (separate) LLM idea
grader: **no GenAI API, no Ollama, no network model calls, no LLM anywhere in
this scorer.** Only idea/probe/card texts are embedded locally, on CPU.

Methods, in validation order:

- **v2.1 (primary, validated — the canonical reports)** — combination
  novelty: AnchorSAE-style concept cards identify an idea's dominant
  mechanism; novelty = how weak the best arXiv evidence is that anyone has
  already combined that mechanism with the study outcome.
- **v2.2 (implemented, GATED OFF)** — v2.1 + field-wise identification +
  soft novelty assignment. Its identification-probe gate FAILED (0.31 top-1
  vs >= 0.80 required; see Method v2.2): the code is on disk but its output
  must not be used as results, and the test set was NOT re-run. The v2.1
  reports are reproducible only after reversing
  `reports/archive/v2.2-gate-fail/patch_v21_to_v22.py` (verified
  2026-12-16: the 19 code regions reverse-apply cleanly to restore the
  pre-patch v2.1 code; the docstring region has diverged — see Method
  v2.2).
- **v1 (baseline)** — whole-text bridging (k-means concepts,
  anchor x span x mix), kept for comparison; it cannot read the test set's
  quality ladder (see Current state).

Test set (read-only): `tests/idea_test_set/affective_polarization/` — 10 ideas
T01–T10 written to rise in quality from horrible to brilliant (4–7
"textbook/tested", 8–10 "new"). `flaw` and `intended_quality` are validation
targets only, NEVER scoring inputs. After the v2.1 blind run, T11–T17 were
added to `tk-glm/ideas.csv` (T11–T14 "smoke test" ideas, intended_quality 0;
T15–T17 "brilliant_test" ideas, intended_quality 10); T01–T10 are unchanged
and every canonical report refers to them. T11–T17 were SCORED POST-HOC
(2026-12-16, on request) with the working v2.1 score — a NEW experiment, not
a refresh: the canonical reports are untouched and the one blind rerun of
the validated set stays unspent (`reports/novelty_scores_unscored.*`,
`reports/novelty_ranking_all_ideas.*`, see Current state). A post-hoc v2.1
identification + neighbour retrieval had already been run for them
(`reports/idea_neighbors_t11_t17.*`, `reports/idea_neighbors_all.csv`), so
their value as a fresh blind set was already reduced.

## Pipeline

```bash
# UNIFIED ENTRY POINT — parameters live in run_config.yaml (venv python,
# stage selection, force flags, canonical-report guard, abstracts inputs);
# CLI arguments override the file, --config selects another file:
./run_pipeline.sh                     # stages from run_config.yaml (default:
#                                     # all, in dependency order; heavy stages
#                                     # skipped when their outputs exist)
#   ./run_pipeline.sh <stage> [...]   # override the config's stages
#   ./run_pipeline.sh --config X.yaml # a different run config
#   ./run_pipeline.sh --force-ref / --force-anchors / --skip-canonical-check
#   ./run_pipeline.sh probes          # opt-in v2.2 gate — currently
#                                     # EXITS 1 by design (gate FAIL)
# The config covers EXECUTION parameters only — method parameters stay
# frozen in novelty.json + cards/*.yaml. The pipeline NEVER runs
# score-ideas-novelty / score-novelty (the live code is the gated-off
# v2.2 scorer) and verifies at the end that the canonical v2.1 reports
# are untouched (check_canonical + canonical_files in the config).
#
# one-time setup (already done): 18 year-parquets in index/ref_raw_gte/
# (bluuebunny/arxiv_embeddings_Alibaba-NLP_gte-base-en-v1.5);
# model in ../.models/gte-base-en-v1.5, venv in ../.venv (both one level up);
# commands below run from this folder; then:
../.venv/bin/python score_ideas.py ref         # parquets -> index/ref_embeddings.npy + ref_meta.jsonl
../.venv/bin/python score_ideas.py validate    # local embedding must reproduce the ref space (mean cos >= 0.99)

# primary method (v2.1; the anchors are unchanged by the v2.2 code change):
../.venv/bin/python score_ideas.py anchor      # cards -> index/anchors.json (gated + calibrated)
# CAUTION: score-novelty / score-ideas-novelty now run v2.2 code, whose
# identification gate FAILED — do not use their output as results. The
# canonical reports/ were produced by the v2.1 code; to reproduce them,
# reverse reports/archive/v2.2-gate-fail/patch_v21_to_v22.py first.
../.venv/bin/python score_ideas.py score-novelty --file probes/novelty_probes.csv --out reports/novelty_probes.json
../.venv/bin/python score_ideas.py score-ideas-novelty   # -> reports/novelty_scores.csv + novelty_summary.md

# v2.2 identification-probe gate (currently FAILING; exits 1 by design):
../.venv/bin/python eval_ident_probes.py       # -> reports/identification_probes.json

# baseline method (v1):
../.venv/bin/python score_ideas.py build       # k-means -> index/concepts.json
../.venv/bin/python score_ideas.py concepts    # print concept list (sanity check)
../.venv/bin/python score_ideas.py score --file F.csv [--id-column ID] [--text-columns a,b] [--out out.json]
../.venv/bin/python score_ideas.py score-ideas # -> reports/scores.csv + summary.md
```

Config: `novelty.json` (embedder, reference, K, thresholds, card gates).
Thread pinning (OMP/OPENBLAS/MKL = 4) happens INSIDE the script, before
numpy/torch are imported — runs are deterministic on this machine.

## Reference and embedding

- Reference: `bluuebunny/arxiv_embeddings_Alibaba-NLP_gte-base-en-v1.5` —
  precomputed arXiv abstract embeddings, **Alibaba-NLP/gte-base-en-v1.5**
  (768-dim, plain encode, no prompt), one parquet per year (2007–2024), each
  row: id (arXiv), title, abstract, categories, abstract_embedding
  (768-float list). 2,058,751 rows.
- Ideas/probes/cards are embedded LOCALLY (CPU, pinned threads) with the same
  model via plain `SentenceTransformer.encode(..., normalize_embeddings=True)`
  — exactly how the reference was built, so everything lives in one space.
- `validate` (mandatory before scoring): deterministic per-file sample check
  (one row per year-partition, offset 100) that the local embedding
  reproduces the stored vectors (mean cos >= 0.99). If it fails, STOP.
- Note: the Qdrant instructor-xl 2.25M-abstract set (`index/ref_raw/`) was
  tried first but its stored vectors are NOT reproducible from the public
  `hkunlp/instructor-xl` checkpoint (best mean cos 0.858). A reference that
  cannot be re-embedded locally is unusable here, so the gte set is used.

## Method v2.1 (primary): combination novelty

Cards (`cards/*.yaml`, AnchorSAE-style) each name ONE theory-defined concept:
definition, include/exclude, hold_constant, and MATCHED positive/near-miss
example pairs (same structure; only the concept differs). One study/outcome
card (`cards/study_affective_polarization.yaml`, which also carries
`seed_terms`) + 18 mechanism cards (`cards/mechanisms.yaml`).

`anchor` builds, gates and calibrates (a failing card is REWRITTEN, never the
thresholds):

- direction per card: `v_c = normalize(mean(pos) - mean(near_miss))` —
  justified by the AnchorSAE appendix (mean-difference directions agree with
  covariance directions fitted on LLM-scored corpora, r ~ 0.95);
- OUTCOME direction only: the card contrast is blended with a seed-field
  contrast — the study card's `seed_terms` act as a deterministic text-match
  scorer h(s) over the corpus metadata (a paper is in the outcome field iff
  it matches a term); `v_out = normalize(v_card +
  normalize(mean(field) - mean(corpus)))`. Rationale: example-only contrasts
  drift into generic affective computing (v2 measured the actual field at
  median rank ~105k of 2.06M papers); the seed blend ranks it at median 12;
- noise floor: `placebo_n` (100) label-permutation placebo directions per
  card;
- card gates: separation > every placebo, AUC >= 0.8, pairwise cos < 0.85,
  seed field >= 10 papers, field isolation (seed-field papers' median rank
  under the final outcome direction <= 500);
- corpus projection: `t_c(p)` = population z of `cos(paper_p, v_c)` over the
  whole reference;
- per mechanism m: `bestmin(m) = max_p min(t_m(p), t_out(p))` — the strongest
  arXiv evidence that ANY paper already combines m with the outcome — plus
  top-mass `|{p : t_m(p) > topmass_tau (3.5)}|` (how established m is);
- probe calibration: `z_hi = bestmin(perspective_taking)` (the incremental
  probe is a perspective-taking x affective-polarization field experiment
  already in the reference); `z_lo` = lowest bestmin among mechanisms with
  top-mass >= 500 (reactance).

`score-novelty` / `score-ideas-novelty` score texts (the corpus is never
re-touched):

- per-text z per card against that card's placebos (per-text standardization
  -> genre-robust: specificity of alignment matters, not absolute cosine);
- idea text = `title + intuition + mechanism + description` joined ` | `
  (`flaw` excluded), FULL length (no cap; MAX_IDEA_CHARS = 0);
- `m*` = argmax z over mechanism cards; z_out = outcome-card z;
- **novelty = clip((z_hi - bestmin(m*)) / (z_hi - z_lo), 0, 1)**;
- verdict ladder (fixed order): OFF-MANIFOLD (z_mech < 2) -> OFF-TOPIC
  (z_out < 1) -> INCREMENTAL (bestmin >= z_hi) -> FOCUSED (top-mass < 500) ->
  BRIDGING (novelty >= 0.5) -> MILD-BRIDGING;
- VALIDITY columns, reported separately and NEVER mixed into novelty:
  z_outcome, direction_ok (predicted_direction vs the study goal), z_mech +
  margin, and a mechanism-only re-score (short-text robustness).

## Method v2.2 (implemented; identification gate FAILED — not validated)

Two changes over v2.1, both in `score_ideas.py`. The v2.1 -> v2.2 code
diff is archived at
`reports/archive/v2.2-gate-fail/patch_v21_to_v22.py`; verified 2026-12-16
against the live code: all 19 code regions are in the v2.2 state and
reverse-apply cleanly (the restored file parses; `novelty_score_texts`
comes back exactly pre-patch). Two caveats: the module docstring region
has DIVERGED — the docstring was manually extended after the patch was
applied — so the patch script's asserts fail on that one region in both
directions, and the patch's `PATH` constant is stale (old absolute path);
run it by adjusting those two spots, not blindly.

- **field-wise identification**: the four idea fields (title, intuition,
  mechanism, description) are embedded separately; a card's identification
  z = max over fields (late interaction). Motivation: whole-text blending
  dilutes the mechanism signal in long proposals (v2.1 blind run: 1/10
  strict mechanism matches, argmax margins 0.09-0.26).
- **soft assignment**: p(m) = softmax(z_m / T) over the 18 mechanism cards;
  the primary `novelty` column = sum_m p(m) * novelty_hard(m);
  `novelty_hard` keeps the v2.1 rule, and verdicts stay on the HARD best
  guess (novelty_hard for the BRIDGING threshold), so verdict semantics are
  v2.1-identical. T = novelty.json `cards.soft_temperature`, to be
  calibrated on the identification probes (mean p_top = probe top-1
  accuracy) — never on the test set.

Gate (fixed a priori, before any rerun): `probes/identification_probes.csv`
— 36 idea-like paragraphs (2 per mechanism) written blind from the card
definitions. `eval_ident_probes.py` requires top-1 accuracy >= 0.80
(novelty.json `cards.ident_probe_min_accuracy`) and exits 1 on failure.

Results (deterministic; double-run byte-identical):

- **GATE FAIL: 11/36 = 0.31 top-1.** Even a 0.50 bar would fail — this is
  not a threshold quibble; thresholds stay fixed.
- Field diagnostics
  (`reports/archive/v2.2-gate-fail/field_diagnostics.{py,txt}`): NO
  text-handling variant exceeds 0.33 (title 0.08, intuition 0.11, mechanism
  0.22, description 0.14, full text 0.22, max-over-4-fields 0.31, best
  subset — max over intuition+mechanism+description — 0.33; means are
  worse than maxes). The bottleneck is NOT dilution: sentence-genre card
  contrasts do not separate mechanisms on proposal-paragraph text.
- Attractor cards (perspective_taking, warmth_spread, partisan_media_cues,
  impression_management, superordinate_identity) absorb the misses across
  ALL variants. Structural reading: every proposal names the OUTCOME
  ("raises warmth toward the other side"), and cards whose examples dwell
  on affect/warmth transfer absorb that outcome language. Only lexically
  distinctive mechanisms (reactance, perceived-disagreement correction)
  identify reliably on all their probes.
- Soft assignment at T = 1.0 breaks the fixed v2.1 probe VALUE semantics
  (`reports/archive/v2.2-gate-fail/novelty_probes_v22.json`): incremental
  probe novelty 0.16 (expected ~0), bridge probe 0.32 (expected ~1). Cause:
  the identification posterior is flat (p_mech 0.11-0.22 on the fixed
  probes, margins 0.06-0.44), so expected novelty collapses toward the
  catalog mean. Mechanisms and verdicts are unchanged (hard-based), as
  designed.

Consequence, per the rules: **the test set was NOT re-run** (the one blind
rerun stays unspent); v2.1 remains the validated primary and the canonical
reports stand. The lever for any v2.3 is the CARDS — proposal-genre /
confuser-targeted near-misses for the attractor cards, then re-anchor and
re-gate — never thresholds.

## Probes (v2.1, mandatory before any test-set scoring)

`probes/novelty_probes.csv` (fixed input file; results in
`reports/novelty_probes.json`). Pass criteria are fixed by the method spec,
never fitted to test-set results:

- incremental (full abstract of arXiv 2110.05596) -> expect
  mechanism = perspective_taking, INCREMENTAL, novelty ~ 0. **PASS**
  (mech = perspective_taking, novelty 0.0000, retrieves itself);
- bridge (hand-written reactance-transfer claim) -> expect reactance,
  BRIDGING, novelty ~ 1. **PASS** (mech = reactance, novelty 1.0000);
- short-text (T10's mechanism column alone) -> expect the same mechanism as
  T10's full text. **PASS** (attribution_reframing, as in the full text);
- nonsense (vibromatic-resonance sentence) -> expect rejection. **PASS with
  caveat**: rejected OFF-TOPIC (z_out = -0.61), but z_mech = 2.20 > 2 — the
  max-over-18-cards statistic has a ~2.2 noise floor, so OFF-MANIFOLD alone
  cannot filter nonsense; the outcome gate is what rejects it. (The probe
  text was rewritten once, BEFORE the blind run, to remove card vocabulary —
  the first version legitimately activated warmth_spread.)

Identification probes (v2.2 gate; full story under Method v2.2):
`probes/identification_probes.csv`, 36 idea-like paragraphs written blind
from the card definitions (2 per mechanism, no card-vocabulary copying, no
test-set echoes); `eval_ident_probes.py` writes
`reports/identification_probes.json` and exits 1 on failure. Status:
**FAIL** (0.31 top-1 vs >= 0.80 required) — this is what blocks any v2.2
test-set rerun.

## Method v1 (baseline): whole-text bridging

k-means (K=150, k-means++, seed 0, cosine centroids) on a deterministic
100k-abstract subsample; full reference for kNN/gap. For an idea text:
`anchor` = mean cosine to the two nearest concept centroids, `span` = 1 -
cos(their centroids), `mix` = 1 - max concept share among kNN(10),
`gap` = 1 - max cosine to any reference abstract,
`embedding_novelty = anchor x span x mix`. Verdicts: OFF-MANIFOLD (anchor <
0.55) -> INCREMENTAL (span < 0.30) -> FOCUSED (mix < 0.50) -> BRIDGING
(bridge >= 0.20) -> MILD-BRIDGING. K was probe-gated (K=100 failed the
bridge probe; see `K_note` in novelty.json). Probes live in
`reports/probes.json`.

## Rules

- Scores only via the script. Never hand-compute or "adjust" a score.
- **Novelty and validity are reported as separate columns, never composited.**
- A novelty score is always reported together with its identified mechanism,
  z_mech, bestmin, top-mass and the three nearest combination works (arXiv
  ids + min corpus-z).
- "Novel" is relative to the reference database — exactly
  `bluuebunny/arxiv_embeddings_Alibaba-NLP_gte-base-en-v1.5` (recorded in
  novelty.json).
- Validation discipline: probes and thresholds are fixed by the method spec,
  never fitted to the test set. If a probe or gate fails, fix the CARDS (the
  lever), never the thresholds. Post-hoc changes after seeing test-set
  results are forbidden; diagnosis is fine, retuning is not.
- Deterministic: seed 0, pinned threads, fixed input order, no timestamps in
  outputs. Every output carries its `EMBEDDER=gte-base-en-v1.5:cpu:st<version>`
  tag — as text in the `.md` reports and as leading `#` comment lines in the
  canonical-schema CSVs; the deliverable neighbour/abstract/ranking CSVs are
  PLAIN CSVs (header row + data rows, no comment lines) and carry their tag
  via the `.md` counterparts and `reports/README.md`. Scores are only
  comparable between runs with the same tag. Double-runs must be
  byte-identical.
- If a step is blocked, stop and report precisely what is missing instead of
  guessing or silently falling back.

## Current state (v2.1 final; v2.2 gated off)

- **v2.2 attempt (field-wise identification + soft assignment): implemented,
  identification-probe gate FAILED (0.31 top-1 vs >= 0.80), NOT run on the
  test set.** Diagnosis: card-direction genre transfer, not text dilution
  (see Method v2.2). The one blind-rerun budget stays unspent. Decision
  after the gate results: **stop at v2.1** — it is the final method for
  this project; the v2.3 card-iteration lever stays documented (History)
  but is not scheduled.
- **v2.1 anchors** (EMBEDDER=gte-base-en-v1.5:cpu:st6.3.0): 19 cards / 304
  examples; all gates pass (max pair cos 0.585); seed field = 18 papers at
  median rank 12 under the blended outcome direction; calibration z_hi = 6.16
  (perspective_taking), z_lo = 4.32 (reactance). Full table:
  `reports/novelty_summary.md`.
- **Blind run** (10 ideas, full text, no tuning): ranking T10 (0.916, FOCUSED,
  attribution_reframing) > T05 = T06 (0.575, BRIDGING) > T03 (0.541,
  BRIDGING) > T09 (0.158) > T02 (0.082) > T01 = T04 = T07 = T08 (0.000,
  INCREMENTAL).
- **Validation** (external ladder; never a scoring input): primary criterion
  — mean novelty of "new" (8-10) 0.3580 vs "textbook" (5-7) 0.3832 ->
  **FAIL (narrow; n=3 per band)**. Secondary — Spearman(novelty,
  intended_quality) = **0.326** vs baseline 0.115 (capped) / -0.018 (no cap)
  -> **PASS**. T10, the ladder's top, is ranked #1 with the correct
  mechanism.
- **Post-hoc v2.1 scoring of T11–T17 (2026-12-16, on request; NEW
  experiment — canonical reports untouched, blind-rerun budget unspent)**:
  a hard self-test first re-derived the canonical T01–T10 with the
  validated run's exact 20-row query shape and reproduced the report in
  every column at 6-digit precision; T11–T17 then got one fixed 14-row
  pass of the same working score (`score_unscored.py`; the pre-patch v2.1
  code verbatim, NOT the live v2.2 path). Results: T11–T14 (smoke test,
  intended_quality 0) all novelty 0.0000 — T11/T12 superordinate_identity
  INCREMENTAL, T13 perspective_taking INCREMENTAL (z_mech 3.41), T14
  outgroup_threat OFF-MANIFOLD (z_mech 1.96). T15–T17 (brilliant_test,
  intended_quality 10): T15 partisan_media_cues INCREMENTAL 0.0000
  (bestmin 8.12 — strongest combination evidence of any idea, top-mass
  6784), T16 impression_management MILD-BRIDGING 0.1581 (= T09, same
  mechanism), T17 cross_cutting_exposure BRIDGING 0.5747 (= T05/T06, same
  mechanism). v2.1 novelty is a property of the identified
  mechanism×outcome combination, so ideas sharing a mechanism tie exactly
  (by design). Deliverables: `novelty_scores_unscored.*`,
  `novelty_ranking_all_ideas.*`, `idea_neighbors_by_novelty.*` (+ abstracts
  in the same order).
- **Diagnosis (post-hoc, labeled — never a scoring input)**: the combination
  evidence discriminates as designed — under the test set's own mechanism
  labels the SAME rule gives textbook 0.2105 vs new 0.5686 (clean PASS) and
  Spearman 0.576. The gap is mechanism IDENTIFICATION on full proposal text:
  1/10 strict matches, argmax margins only 0.09-0.26; one misidentification
  (T08, a metaperception idea read as perspective_taking) alone flips the
  band test. The mechanism-only re-score is self-consistent with the full
  text for 4/10 ideas.
- **Baseline v1, no cap** (fixed run): all 10 ideas OFF-MANIFOLD (anchor
  0.408-0.514 < 0.55), embedding_novelty 0.0071-0.0664, Spearman vs ladder
  -0.018 — no signal. The earlier 600-char-capped run (Spearman 0.115,
  anchors 0.354-0.494) is archived at `reports/archive/`.
- **Bug found and fixed during the no-cap refresh**: `cmd_score_ideas` scored
  `text[:MAX_IDEA_CHARS]` = the EMPTY STRING for every idea once
  MAX_IDEA_CHARS was set to 0 (all-identical scores, all flagged truncated).
  Fixed to the `score` command's guarded pattern; the broken intermediate
  run was discarded; the fix is covered by the double-run determinism check.
- **Determinism**: double-run byte-diffs PASS for index/anchors.json,
  anchors_dir.npy, anchors_placebo.npy, reports/novelty_probes.json,
  novelty_scores.csv, novelty_summary.md, and both old-method runs
  (scores.csv, summary.md).

## History

- `legacy/` single-topic 56-paper reference: every idea lands in one semantic
  region -> no differentiation. Superseded by the whole-arXiv reference.
- v1 whole-text bridging: probes pass, but all 10 test ideas score
  OFF-MANIFOLD (proposal text embeds off the abstract manifold) and
  embedding_novelty does not track the ladder (Spearman 0.115 capped /
  -0.018 no cap). Cannot read the novelty signal -> kept as baseline only.
- v2 concept cards + footprint-lift: implemented, diagnosed, RETIRED. The
  tau=2.0 footprint of any direction is ~2% of the corpus and 99.96% generic
  affective-computing/HCI text, so lift measured generic-tail overlap, not
  mechanism x outcome combination; no card rewrite could fix it.
- v2.1 (primary, validated): seed-informed outcome card +
  best-joint-evidence (bestmin) novelty, probe-calibrated. Implemented,
  probed, blind-run, validated as above.
- v2.2 (implemented, gated off): field-wise identification + soft
  assignment. The new blind identification-probe gate FAILED (0.31 top-1;
  no text-handling variant above 0.33; attractor cards absorb outcome
  language; the flat posterior breaks the probes' novelty values). No
  test-set rerun. v2.3 lever, if pursued: proposal-genre / confuser-targeted
  card near-misses, then re-anchor + re-gate before the one blind rerun.

## Layout

- `run_pipeline.sh`: unified entry point — every deterministic stage in
  dependency order (ref, validate, anchors, neighbors, unscored,
  abstracts); `ref`/`anchors` skipped when their outputs exist
  (`--force-ref` / `--force-anchors` rebuild), stage subset via args,
  `probes` stage opt-in (the v2.2 gate, currently exits 1 by design).
  Deliberately never runs `score-ideas-novelty` / `score-novelty`
  (gated-off v2.2 code); verifies at the end that the canonical v2.1
  reports are untouched.
- `run_config.yaml`: general run configuration consumed by
  `run_pipeline.sh` — the venv python path, stage selection (`all` or a
  subset; `probes` opt-in), `force_ref` / `force_anchors`, the
  canonical-report guard (`check_canonical` + `canonical_files`) and the
  abstracts-stage inputs. EXECUTION parameters only: method parameters
  stay frozen in `novelty.json` + `cards/*.yaml` (thresholds are never
  tuned; cards are the lever — see Rules). Override the file with
  `--config <path>`; CLI arguments take precedence over the file.
- `cards/`: `study_affective_polarization.yaml` (outcome card + seed_terms),
  `mechanisms.yaml` (18 mechanism cards).
- `eval_ident_probes.py`: v2.2 identification-probe gate + soft-temperature
  calibration (exits 1 on gate failure by design).
- `neighbors.py`: top-5 closest articles per idea — read-only retrieval
  over the frozen anchors + reference memmap (combination-evidence works
  and semantic-nearest abstracts; no novelty scores computed, score_ideas.py
  untouched). Every neighbour row carries `semantic_cosine` (that
  paper's raw cosine to the idea text; the combination-evidence rows'
  values come from the same cosine matrix that ranks the semantic list)
  plus the per-idea `bestmin` (rank-1 combination-evidence score,
  hard-checked against the canonical report). Output CSVs are PLAIN
  (header row + one row per neighbour, no comment lines — directly
  readable with pd.read_csv). Modes:
  `t01-t10` (default; mechanisms from the canonical
  report), `t11-t17` (mechanisms by the v2.1 whole-text identification
  rule, self-tested every run against the canonical T01-T10 values;
  post-blind-run, indicative), `all` (17-idea combined CSV).
- `fetch_neighbor_abstracts.py`: full arXiv abstracts of all neighbours in
  `reports/idea_neighbors_all.csv` — pulled OFFLINE from the local
  reference metadata (`index/ref_meta.jsonl`; the reference is the arXiv
  corpus itself), no network, no model loaded; verifies every id is found
  exactly once and titles match the neighbours CSV. Optional argument =
  another `idea_neighbors_*.csv` (e.g. `reports/idea_neighbors_by_novelty.csv`
  -> `reports/idea_neighbor_abstracts_by_novelty.{csv,md}`). Default ->
  `reports/idea_neighbor_abstracts.{csv,md}`. Output CSVs are PLAIN
  (header row + one row per neighbour, no comment lines; every input
  column passes through).
- `score_unscored.py`: post-blind-run scoring of the ideas missing from
  the canonical report (currently T11–T17) with the working v2.1 score —
  NEW experiment, canonical reports untouched. Hard self-test first:
  re-derives the canonical T01–T10 with the validated run's exact 20-row
  query shape and compares EVERY column at 6 digits (abort on mismatch);
  the new ideas get one fixed 14-row pass of the pre-patch v2.1 code
  verbatim (NOT the live v2.2 path); z's cross-checked against the
  committed `idea_neighbors_t11_t17.md` (3 digits). Also writes the
  all-idea novelty ranking and the neighbours re-presented in ranking
  order. -> `reports/novelty_scores_unscored.{csv,md}` (canonical v2.1
  schema, keeps the `#` comment lines for parity with the frozen
  `novelty_scores.csv`),
  `reports/novelty_ranking_all_ideas.{csv,md}` and
  `reports/idea_neighbors_by_novelty.{csv,md}` (both PLAIN CSVs —
  header row + data rows, no comment lines).
- `probes/`: `novelty_probes.csv` (fixed v2.1 probe input),
  `identification_probes.csv` (fixed v2.2 identification-probe input).
- `reports/`: per-file inventory in `reports/README.md`. Highlights:
  `novelty_scores.csv` + `novelty_summary.md` (v2.1 primary,
  canonical), `novelty_probes.json` (v2.1 probes),
  `identification_probes.json` (v2.2 gate record — FAIL), `scores.csv` +
  `summary.md` (v1 baseline, no cap), `probes.json` (v1 probes),
  `idea_neighbors.csv` + `idea_neighbors.md` (top-5 closest articles per
  idea, T01–T10, retrieval only), `idea_neighbors_t11_t17.csv` + `.md`
  (same for T11–T17; mechanisms v2.1-identified post blind run),
  `idea_neighbors_all.csv` (all 17 ideas),
  `idea_neighbor_abstracts.csv` + `.md` (full arXiv abstracts of all 170
  neighbours, pulled offline from the reference metadata; no scores),
  `novelty_scores_unscored.csv` + `.md` (post-hoc v2.1 scoring of T11–T17;
  NEW experiment, canonical v2.1 schema, self-tested against the canonical
  report), `novelty_ranking_all_ideas.csv` + `.md` (all 17 ideas, novelty
  descending, `score_source` column), `idea_neighbors_by_novelty.csv` +
  `.md` (per-idea neighbours re-presented in the ranking's order;
  retrieval unchanged) and `idea_neighbor_abstracts_by_novelty.csv` + `.md`
  (the abstracts in the same order),
  `archive/v2.1/` (canonical v2.1 report copies),
  `archive/v2.2-gate-fail/` (v2.2 probe rerun, field diagnostics + script,
  reversible v2.1->v2.2 code patch), `archive/` top level (v1 capped run).
- `index/` (tracked): `ref_info.json`, `validate.json`, `concepts.json`,
  `cluster_indices.npy` (v1), `anchors.json`, `anchors_dir.npy`,
  `anchors_placebo.npy` (frozen v2.1 state). Gitignored (heavy,
  re-derivable): `ref_raw_gte/` (18 year-parquets, active reference),
  `ref_raw/` (rejected instructor-xl set), `ref_embeddings.npy` (memmap,
  2,058,751 x 768), `ref_meta.jsonl`, `ref_offsets.npy`.
- `../.models/` (one level up, gitignored): `gte-base-en-v1.5` (active),
  `hkunlp_instructor-xl` (rejected attempt).
- `../.venv/` (one level up): run environment (Python 3.10,
  torch 2.14.1+cpu, sentence-transformers 6.3.0, pyyaml).
