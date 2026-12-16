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
| `reports/novelty_scores.csv` | One row per idea: idea text, identified mechanism (+ runner-up, `p_mech`), `z_mech` + margin, **novelty** (+ `novelty_hard`), verdict, `z_outcome`, `direction_ok`, `bestmin`, top-mass, three nearest combination works (arXiv ids + min corpus-z), `intended_quality` (validation column). |
| `reports/novelty_summary.md` | Human-readable: method parameters, probe results, mechanism×outcome joint-evidence table, novelty ranking, validation against the test set's quality ladder. |
| `reports/novelty_probes.json` | v2.1 probe gate record (incremental / bridge / short-text / nonsense). |
| `reports/identification_probes.json` | v2.2 identification-probe gate record (currently **FAIL**). |
| `reports/idea_neighbors.csv` / `.md` | Top-5 closest articles per idea (T01–T10, the canonical v2.1 blind-run set): the **combination-evidence** works (strongest arXiv evidence the identified mechanism × outcome is already combined — the papers the novelty verdict weighs) and the **semantic-nearest** abstracts (raw cosine to the idea's whole text — the reality check). Retrieval only, via `neighbors.py`; no scores computed. |
| `reports/idea_neighbors_t11_t17.csv` / `.md` · `idea_neighbors_all.csv` | Same retrieval for T11–T17 (added after the blind run): mechanisms identified with the self-tested v2.1 rule post hoc — indicative, **not** validated. The combined CSV covers all 17 ideas with a `mechanism_source` column. |
| `index/anchors.json` (+ `anchors_dir.npy`, `anchors_placebo.npy`) | Frozen instrument state: gated/calibrated directions, per-mechanism `bestmin` / top-mass / nearest works, probe calibration. |
| `reports/archive/` | v1 baseline + capped v1 run, canonical v2.1 copies, v2.2 gate-fail evidence pack (field diagnostics, probe rerun, reversible code patch). |

## How to run

```bash
cd python/src/zeus/idea_scoring

# one-time setup (data stays local, gitignored — see Required inputs):
#   1. model weights  -> .models/gte-base-en-v1.5
#   2. 18 year-parquets -> embedding_novelty/index/ref_raw_gte/<year>.parquet
#   3. rebuild + verify the index (already done on this machine):
.venv/bin/python embedding_novelty/score_ideas.py ref
.venv/bin/python embedding_novelty/score_ideas.py validate   # mean cos >= 0.99, else STOP

# score the test set (the normal call) -> embedding_novelty/reports/
.venv/bin/python embedding_novelty/score_ideas.py score-ideas-novelty

# score any CSV of texts
.venv/bin/python embedding_novelty/score_ideas.py score-novelty \
    --file <file.csv> --text-columns a,b [--id-column id] [--out out.json]

# v2.2 identification-probe gate (exits 1 while failing)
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
  are unchanged, so the canonical reports remain valid — but
  `score-ideas-novelty` now scores all 17 rows, so a rerun is a NEW
  experiment, not a refresh of the validated one.
- **v2.1 is the validated final method.** Blind run of the original 10
  ideas: T10
  ranked #1 with the correct mechanism; Spearman(novelty, intended_quality)
  **0.326** vs v1 baseline 0.115 / −0.018; primary band criterion
  FAIL-narrow (new 0.3580 vs textbook 0.3832, n=3/band), with the
  label-conditioned ceiling at 0.576.
- **v2.2 (field-wise identification + soft assignment) is implemented but
  GATED OFF** — its identification-probe gate failed (0.31 top-1 vs ≥ 0.80);
  the test set was never re-run under it. The v2.1→v2.2 code diff is
  archived and reversible.
- Full method specs, rules, validation detail and history: [AGENTS.md](AGENTS.md).
