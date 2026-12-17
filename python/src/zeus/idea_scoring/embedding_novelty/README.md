# embedding_novelty — deterministic, LLM-free idea-novelty scoring

Ranks research-idea cards by **novelty**: how weak the best published
evidence is that anyone has already combined the idea's underlying
*mechanism* with the study's *outcome*. Grounded in a pre-made, whole-arXiv
embedding database and scored with local CPU embeddings only — **no LLM, no
GenAI API, no Ollama, no network model calls anywhere in this scorer.** It
is the embedding-based counterweight to the separate LLM idea grader.

Deterministic by construction: seed 0, fixed input order, pinned threads
(OMP/OPENBLAS/MKL = 4, set inside `score_ideas.py` before numpy/torch load),
no timestamps in outputs. Every report carries an
`EMBEDDER=gte-base-en-v1.5:cpu:st<version>` tag, and double-runs are
byte-identical.

## Known issues (found in the preliminary two-stage run, 2026-12-17)

Found when the pairwise-BT stage (`../pairwise_bt/`) used these reports as
literature context for the 17 test ideas. Not fixed in the method: a fix
needs the embedding model and the arXiv index, which only the original
machine has. Written down so readers do not over-read the scores.

1. **Novelty is per mechanism, not per idea.** `novelty` depends only on the
   identified mechanism `m*`, so all ideas with the same `m*` tie
   (T05/T06/T17 = 0.575, T09/T16 = 0.158; 9 of 17 ideas = 0.000). Spearman
   with the test set's intended quality was .35 over the 12 ideas that passed
   the BT screen and .02 over the 9 good ones (intended quality 5-10). `novelty_ranking_all_ideas.csv` now has an
   `ideas_sharing_mechanism` column that shows the ties.
2. **The identified mechanism is often not the idea's own mechanism**, e.g.

   | idea | its own mechanism (ideas.csv) | identified `m*` |
   |---|---|---|
   | T03 | impression management (lower social cost of a warm answer) | metaperception_correction |
   | T06 | shared national category (recategorization) | cross_cutting_exposure |
   | T07 | overlapping personal networks (extended contact) | superordinate_identity |
   | T08 | correcting false beliefs about the outparty's feelings (meta-perception) | perspective_taking |
   | T09 | perceived interdependence | impression_management |
   | T16 | bipartisan prosocial behaviour in everyday crises | impression_management |
   | T11, T12 | nonsense / subliminal (smoke tests) | superordinate_identity |

   The `combination_evidence` neighbours are retrieved through `m*`, so a
   wrong `m*` gives off-topic papers (T09 and T16 get "Statistical Physics of
   Opinion Formation"). The `semantic_nearest` neighbours (cosine to the
   idea's own text) were about affective polarization in every case checked
   (T05, T08, T09, T10, T16, T17); the BT stage now uses only that list by
   default.
3. **arXiv covers little of the relevant social-psychology literature**
   (PNAS, JPSP, APSR, ... are mostly absent), so "no close paper found" is
   weak evidence of novelty.
4. **The answer key was in a deliverable.** `novelty_ranking_all_ideas.csv`
   carried `intended_quality`; it is removed from that file (the validation
   reports keep it).

Suggested next steps (for the owner): identify the mechanism or retrieve
neighbours from the idea's own text instead of the card match; widen the
corpus (OpenAlex or Semantic Scholar abstracts); score novelty per idea
(e.g. from the idea's own nearest-neighbour similarity) so ideas can differ
within one mechanism.

## Required inputs (NOT in this repo)

The repo carries the code, config, cards, probes, the **frozen anchor
state** (`index/anchors.json` + `anchors_dir.npy` + `anchors_placebo.npy`)
and all reports. The heavy data assets are gitignored and must exist
locally before anything can run:

| Input | Get it from | Put it at | Size | Needed for |
|---|---|---|---|---|
| **Embedding model** — `Alibaba-NLP/gte-base-en-v1.5` (768-d, plain encode, no prompt) | HuggingFace `Alibaba-NLP/gte-base-en-v1.5` | `python/src/zeus/idea_scoring/.models/gte-base-en-v1.5` (sibling of this folder) | 2.1 GB | **every run** — all idea / probe / card embedding |
| **Reference database** — 18 year-parquets, 2,058,751 abstracts (2007–2024); each row: `id` (arXiv), `title`, `abstract`, `categories`, `abstract_embedding` (768-float list) | HuggingFace `bluuebunny/arxiv_embeddings_Alibaba-NLP_gte-base-en-v1.5` | `index/ref_raw_gte/<year>.parquet` | 7.6 GB | only the one-time `ref` + `validate` (rebuilds `index/ref_embeddings.npy`, 5.9 GB, gitignored) |
| **Python venv** — Python 3.10 with `torch 2.14.1+cpu`, `transformers 5.20.2`, `sentence-transformers 6.3.0`, `pyarrow`, `numpy 2.2.6`, `PyYAML 6.0.5` | local build | `python/src/zeus/idea_scoring/.venv` | — | every run |

**Minimum viable setup:** to re-score ideas or re-run the probes (i.e.
reproduce the canonical v2.1 reports) you only need the **model weights +
the venv** — the frozen instrument state is committed, and the scoring
commands never touch the corpus. The 7.6 GB of parquets are needed only
when you change the cards / outcome / reference and must re-run `anchor`.

## Pipeline

```mermaid
flowchart LR
    subgraph IN[Inputs]
        REF["pre-made arXiv embeddings<br/>bluuebunny/arxiv_embeddings_<br/>Alibaba-NLP_gte-base-en-v1.5<br/>2,058,751 abstracts · 768-d · 2007-2024"]
        CARDS["concept cards · cards/*.yaml<br/>18 mechanism cards<br/>+ 1 study/outcome card with seed_terms"]
        IDEAS["idea cards · read-only test set<br/>title / intuition / mechanism / description"]
        PROBES["fixed probe sets · probes/*.csv<br/>4 novelty probes<br/>36 identification probes (v2.2)"]
    end

    subgraph CORE["score_ideas.py — local CPU only, no LLM"]
        direction TB
        R1["ref + validate<br/>parquets → memmap; local embedding must<br/>reproduce the reference space (mean cos ≥ 0.99)"]
        R2["anchor<br/>embed cards → gate vs 100 placebo directions/card<br/>blend outcome card with seed-term field contrast<br/>project corpus → per-mechanism bestmin, top-mass,<br/>nearest combination works → index/anchors.json"]
        R3["probe gates<br/>fixed criteria, never fitted to the test set"]
        R4["score-ideas-novelty<br/>embed idea fields → per-card placebo-z → m* = argmax z<br/>novelty = f(bestmin(m*)) + verdict ladder<br/>+ separate validity columns"]
        R1 --> R2 --> R3 --> R4
    end

    subgraph OUT["Outputs · reports/ + index/"]
        O1["novelty_scores.csv<br/>novelty + validity per idea"]
        O2["novelty_summary.md<br/>ranking · evidence table · ladder validation"]
        O3["novelty_probes.json<br/>identification_probes.json"]
        O4["anchors.json + direction arrays<br/>frozen instrument state"]
    end

    REF --> R1
    CARDS --> R2
    IDEAS --> R4
    PROBES --> R3
    R2 -.->|frozen index/anchors.json| R4
    R4 --> O1
    R4 --> O2
    R3 --> O3
    R2 --> O4
```

## What the score means

- **Identification**: each concept card has a direction (mean positive −
  mean near-miss examples) and 100 label-permutation placebo directions; an
  idea's per-card activation is z-scored against the card's placebos
  (per-text standardization → genre-robust). `m*` = argmax over the 18
  mechanism cards.
- **Novelty** (primary, pure — never composited with validity):
  `novelty = clip((z_hi − bestmin(m*)) / (z_hi − z_lo), 0, 1)`, where
  `bestmin(m) = max over papers min(z on m, z on the outcome)` is the
  strongest arXiv evidence that anyone already combined `m` with the
  outcome. `z_hi = 6.16` and `z_lo = 4.32` are probe-calibrated
  (incremental / bridge probes), not fitted to the test set.
- **Verdict ladder** (fixed order): OFF-MANIFOLD → OFF-TOPIC → INCREMENTAL →
  FOCUSED → BRIDGING → MILD-BRIDGING.
- **Validity** — reported as separate columns, never mixed into novelty:
  `z_outcome`, `direction_ok` (predicted direction vs the study goal),
  `z_mech` + margin, runner-up mechanism.

## Inputs used

| Input | Path / source | In git? | Notes |
|---|---|---|---|
| Idea cards | `tests/idea_test_set/affective_polarization/tk-glm/ideas.csv` (repo root, read-only) | yes | Written to rise horrible→brilliant; the canonical v2.1 blind run scored T01–T10. The file has since grown to 17 rows (T11–T14 "smoke test" ideas, intended_quality 0; T15–T17 "brilliant_test" ideas, intended_quality 10) — see Current state. Scored text = `title / intuition / mechanism / description`; `flaw` and `intended_quality` are validation targets only, **never scoring inputs**. |
| Concept cards | `cards/mechanisms.yaml`, `cards/study_affective_polarization.yaml` | yes | AnchorSAE-style: definition, include/exclude, hold_constant, matched positive/near-miss pairs. Cards are the method's resolution lever — a failing card is rewritten, never the thresholds. |
| Reference database | `bluuebunny/arxiv_embeddings_Alibaba-NLP_gte-base-en-v1.5` | **no** — parquets gitignored (the frozen anchors derived from it ARE committed) | 2,058,751 arXiv abstracts (2007–2024), 768-d. Materialized in `index/` by `ref`; see Required inputs. |
| Local model | `../.models/gte-base-en-v1.5` (sibling of this folder) | **no** — gitignored | `Alibaba-NLP/gte-base-en-v1.5` — the same model that built the reference; plain encode, no prompt, CPU only. See Required inputs. |
| Probes | `probes/novelty_probes.csv` (4), `probes/identification_probes.csv` (36) | yes | Fixed by the method spec; mandatory before any test-set scoring. |

## Outputs

| File | Contents |
|---|---|
| [`reports/README.md`](reports/README.md) | Per-file index of everything in `reports/` — what each report is, which pipeline stage produces it, what is frozen. |
| `reports/novelty_scores.csv` | One row per idea: idea text, identified mechanism (+ runner-up, `p_mech`), `z_mech` + margin, **novelty** (+ `novelty_hard`), verdict, `z_outcome`, `direction_ok`, `bestmin`, top-mass, three nearest combination works (arXiv ids + min corpus-z), `intended_quality` (validation column). |
| `reports/novelty_summary.md` | Human-readable: method parameters, probe results, mechanism×outcome joint-evidence table, novelty ranking, validation against the test set's quality ladder. |
| `reports/novelty_probes.json` | v2.1 probe gate record (incremental / bridge / short-text / nonsense). |
| `reports/identification_probes.json` | v2.2 identification-probe gate record (currently **FAIL**). |
| `reports/idea_neighbors.csv` / `.md` | Top-5 closest articles per idea (T01–T10, the canonical v2.1 blind-run set): the **combination-evidence** works (strongest arXiv evidence the identified mechanism × outcome is already combined — the papers the novelty verdict weighs) and the **semantic-nearest** abstracts (raw cosine to the idea's whole text — the reality check). Retrieval only, via `neighbors.py`; every neighbour row also carries `semantic_cosine` (that paper's raw cosine to the idea text — the cross-score on combination-evidence rows) and the per-idea `bestmin` (rank-1 combination-evidence score). The CSVs are **plain** (header row + one row per neighbour — `pd.read_csv(path)` just works; no comment lines). |
| `reports/idea_neighbors_t11_t17.csv` / `.md` · `idea_neighbors_all.csv` | Same retrieval for T11–T17 (added after the blind run): mechanisms identified with the self-tested v2.1 rule post hoc — indicative, **not** validated. The combined CSV covers all 17 ideas with a `mechanism_source` column. |
| `reports/idea_neighbor_abstracts.csv` / `.md` | Full arXiv abstracts of every neighbour article in `idea_neighbors_all.csv` (170 rows, 81 distinct papers) — pulled offline from the local reference metadata via `fetch_neighbor_abstracts.py` (no network, no model); for reading and the reality check. |
| `reports/novelty_scores_unscored.csv` / `.md` | Post-hoc v2.1 scoring of T11–T17 (added after the blind run) with the working score — a NEW experiment, canonical reports untouched; a hard self-test reproduces the canonical 10 ideas in every column before any new score is written (`score_unscored.py`). |
| `reports/novelty_ranking_all_ideas.csv` / `.md` | All 17 ideas ranked by novelty (descending, ties by idea_id): T01–T10 canonical values + T11–T17 post-hoc, with a `score_source` column and the per-idea `bestmin` / `semantic_nearest_top` list scores. Plain CSV (no comment lines). |
| `reports/idea_neighbors_by_novelty.csv` / `.md` · `idea_neighbor_abstracts_by_novelty.csv` / `.md` | The per-idea neighbour articles (and their full abstracts) re-presented in the novelty ranking's order — same retrieval, ranked presentation. |
| `index/anchors.json` (+ `anchors_dir.npy`, `anchors_placebo.npy`) | Frozen instrument state: gated/calibrated directions, per-mechanism `bestmin` / top-mass / nearest works, probe calibration. |
| `reports/archive/` | v1 baseline + capped v1 run, canonical v2.1 copies, v2.2 gate-fail evidence pack (field diagnostics, probe rerun, reversible code patch). |

## How to run

```bash
cd python/src/zeus/idea_scoring

# unified entry point — all deterministic stages in dependency order
# (run parameters live in embedding_novelty/run_config.yaml; ref/anchors
# skipped when present; canonical v2.1 re-scoring NOT run — see the
# CAUTION below; verifies at the end that the canonical reports are
# untouched; ~10 min on the validated machine):
./embedding_novelty/run_pipeline.sh
# stage selection / forced rebuilds (CLI arguments override the config;
# stages: ref validate anchors neighbors unscored abstracts; `probes` =
# opt-in v2.2 gate, currently exits 1 by design):
#   ./embedding_novelty/run_pipeline.sh <stage> [...]
#   ./embedding_novelty/run_pipeline.sh --force-ref --force-anchors
#   ./embedding_novelty/run_pipeline.sh --config other.yaml

# one-time setup (data stays local, gitignored — see Required inputs):
#   1. model weights  -> .models/gte-base-en-v1.5
#   2. 18 year-parquets -> embedding_novelty/index/ref_raw_gte/<year>.parquet
#   3. rebuild + verify the index (already done on this machine):
.venv/bin/python embedding_novelty/score_ideas.py ref
.venv/bin/python embedding_novelty/score_ideas.py validate   # mean cos >= 0.99, else STOP

# per-idea neighbour retrieval + post-hoc extension (safe to rerun):
.venv/bin/python embedding_novelty/neighbors.py all
.venv/bin/python embedding_novelty/score_unscored.py
.venv/bin/python embedding_novelty/fetch_neighbor_abstracts.py
.venv/bin/python embedding_novelty/fetch_neighbor_abstracts.py \
    embedding_novelty/reports/idea_neighbors_by_novelty.csv

# CAUTION: score-ideas-novelty / score-novelty now run the GATED-OFF v2.2
# code. Do NOT point them at the canonical reports (they would overwrite
# the committed v2.1 results). The canonical v2.1 reports are on disk;
# the post-hoc T11–T17 extension is score_unscored.py (v2.1 code verbatim).
# To score arbitrary texts, write to a scratch location:
.venv/bin/python embedding_novelty/score_ideas.py score-novelty \
    --file <file.csv> --text-columns a,b [--id-column id] [--out /tmp/out.json]

# v2.2 identification-probe gate (exits 1 while failing — by design)
.venv/bin/python embedding_novelty/eval_ident_probes.py
```

- Re-run `anchor` **only** after changing cards (then re-run the probe
  gates); `ref` / `validate` only if the reference parquets change.
- Thread pinning happens inside `score_ideas.py`; runs are deterministic on
  this machine (verified byte-identical double runs).

## Current state

- **The test set grew after the blind run:** a teammate added T11–T14
  ("smoke test" ideas, intended_quality 0) and T15–T17 ("brilliant_test",
  intended_quality 10) to `tk-glm/ideas.csv` after the v2.1 run. T01–T10
  are unchanged, so the canonical reports remain valid — and
  `score-ideas-novelty` now scores all 17 rows, so a rerun of it is a NEW
  experiment, not a refresh of the validated one. T11–T17 were scored
  post-hoc (2026-12-16) with the working v2.1 score via `score_unscored.py`
  (hard self-test first; canonical reports untouched): T11–T14 all novelty
  0.0000, T15 INCREMENTAL 0.0000, T16 MILD-BRIDGING 0.1581, T17 BRIDGING
  0.5747 (tied with T05/T06 — same mechanism). All-17 ranking and the
  neighbours in that order: `novelty_ranking_all_ideas.*`,
  `idea_neighbors_by_novelty.*`.
- **v2.1 is the validated final method.** Blind run of the original 10
  ideas: T10
  ranked #1 with the correct mechanism; Spearman(novelty, intended_quality)
  **0.326** vs v1 baseline 0.115 / −0.018; primary band criterion
  FAIL-narrow (new 0.3580 vs textbook 0.3832, n=3/band), with the
  label-conditioned ceiling at 0.576.
- **v2.2 (field-wise identification + soft assignment) is implemented but
  GATED OFF** — its identification-probe gate failed (0.31 top-1 vs ≥ 0.80);
  the test set was never re-run under it. The v2.1→v2.2 code diff is
  archived at `reports/archive/v2.2-gate-fail/` — verified (2026-12-16)
  against the live code: all 19 code regions are in the v2.2 state and
  reverse-apply cleanly to restore the pre-patch v2.1 code (parses); only
  the module docstring region has diverged (it was manually extended
  after the patch was applied), and the patch's `PATH` constant is stale
  — see AGENTS.md.
- Full method specs, rules, validation detail and history: [AGENTS.md](AGENTS.md).

## Variable glossary

Short definitions of the symbols used above. All cosines are between
L2-normalized vectors (cosine = dot product); `normalize` = L2
normalization. `ref` = the 2,058,751 reference abstracts.

### Card directions and corpus projections

- **v_c** — direction of concept card c, the contrast of its matched
  example pairs: `v_c = normalize( mean(positive) − mean(near-miss) )`.
  One per card: 18 mechanisms + 1 study/outcome.
- **v_out** — the outcome direction: the study card's v_c blended with a
  deterministic seed-term field contrast,
  `v_out = normalize( v_card + normalize( mean(field) − mean(ref) ) )`,
  where `field` = reference papers whose metadata match the study card's
  `seed_terms` (18 papers).
- **placebo directions** — 100 label-permutation directions per card
  (positive / near-miss labels shuffled): the noise floor that card
  activations are z-scored against.
- **t_c(p)** — corpus projection of reference paper p onto card c: the
  population z-score over the whole ref of `cos(p, v_c)`, i.e.
  `(cos(p, v_c) − mean_ref cos) / (std_ref cos)`.

### Per-idea scores

- **z (per card)** — the idea text's activation of card c, z-scored
  per-text against that card's 100 placebos:
  `z = ( cos(text, v_c) − mean_i cos(text, placebo_i) ) / ( std_i cos(text, placebo_i) + 1e-12 )`.
  Per-text standardization makes it genre-robust: specificity of alignment
  matters, not absolute cosine.
- **z_mech** — z of the winning card m\* (how strongly the text matches
  the identified mechanism).
- **z_out / z_outcome** — z of the study/outcome card (whether the text
  sits in the outcome field at all).
- **margin** — `z_mech − z_runner-up` (identification confidence).
- **m\*** — the identified mechanism: argmax of z over the 18 mechanism
  cards.
- **p_mech, T** — (v2.2 only, gated off) soft posterior
  `p(m) = softmax( z_m / T )` over the 18 cards, with temperature T.
- **direction_ok** — validity check: does the idea's stated predicted
  direction match the study goal (increase / decrease of affective
  polarization)? A label comparison, not a score.
- **intended_quality, flaw** — test-set validation labels (0–10 quality
  ladder; the dataset's critique). Never scoring inputs.

### Novelty

- **bestmin(m)** — the strongest evidence in the ref that some paper
  already combines mechanism m with the outcome:
  `bestmin(m) = max_p min( t_m(p), t_out(p) )` over all ref papers p.
  High = someone has already made exactly this combination.
- **top-mass** — how established m is: `|{ p : t_m(p) > topmass_tau }|`
  with fixed `topmass_tau = 3.5`.
- **z_hi = 6.16** — probe-calibrated ceiling: `bestmin(perspective_taking)`
  (the incremental probe is a perspective-taking × affective-polarization
  field study already in the ref).
- **z_lo = 4.32** — probe-calibrated floor: lowest bestmin among
  mechanisms with top-mass ≥ 500 (reactance).
- **novelty** — the primary score, pure (never composited with validity):
  `novelty = clip( (z_hi − bestmin(m*)) / (z_hi − z_lo), 0, 1 )`.
  Weak combination evidence → near 1; evidence at or above the incremental
  probe → 0.
- **novelty_hard** — (v2.2 only) the v2.1 rule above, kept alongside the
  soft-weighted `novelty = Σ_m p(m) · novelty_hard(m)`.

### Verdict ladder (fixed order, first match wins — v2.1 thresholds)

| Verdict | Condition |
|---|---|
| OFF-MANIFOLD | z_mech < 2 |
| OFF-TOPIC | z_out < 1 |
| INCREMENTAL | bestmin(m\*) ≥ z_hi |
| FOCUSED | top-mass(m\*) < 500 |
| BRIDGING | novelty ≥ 0.5 |
| MILD-BRIDGING | otherwise |

### v1 baseline (kept for comparison)

- **K = 150** — number of k-means concepts (k-means++, seed 0, cosine
  centroids) on a 100k-abstract subsample.
- **anchor** — mean cosine of the idea to the two nearest concept
  centroids (is it on the abstract manifold at all).
- **span** — `1 − cos(centroid_a, centroid_b)` (how far those two
  centroids are apart).
- **mix** — `1 − max concept share among kNN(10)` (how mixed the local
  neighborhood is).
- **gap** — `1 − max_p cos(idea, paper_p)` (distance to the nearest
  reference abstract).
- **embedding_novelty (v1)** — `anchor × span × mix`.
