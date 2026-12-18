# `zeus.idea_scoring` — Research Idea Scoring & Review Module

This directory groups the research-idea evaluation components of the Zeus Protocol into three decoupled, complementary tracks:

1. **`embedding_novelty/`** — deterministic, LLM-free local CPU embedding scorer and literature-neighbor retriever over ~2.06M arXiv abstracts.
2. **`ethical_prescreening/`** — standalone, reusable single-LLM ethical prescreening against a plain-text ethical guidelines document (works on ideas, treatments, or arbitrary text).
3. **`evidence_based/`** — LLM-based structured peer review (`ideas_review` step) scoring each idea's theoretical grounding, methodology, logical consistency, and ethical compliance, with optional theoretical context (`<theoretical_context>`) and optional comparative evaluation against retrieved neighbor abstracts (`--compare-csv`).

---

## Directory Layout

```text
python/src/zeus/idea_scoring/
├── readme.MD                               # This documentation
├── embedding_novelty/                      # LLM-free arXiv embedding novelty & neighbor retrieval
│   ├── README.md                           # Method overview (v2.1, v2.2 status, variable glossary)
│   ├── AGENTS.md                           # Full specification, validation gates & history
│   ├── score_ideas.py                      # Main embedding-based novelty scorer
│   ├── neighbors.py                        # Top-5 combination_evidence + semantic_nearest retrieval
│   ├── score_unscored.py                   # Post-blind-run v2.1 scoring of T11-T17 + all-idea ranking
│   ├── fetch_neighbor_abstracts.py         # Offline arXiv abstract pull for the neighbours
│   ├── run_pipeline.sh                     # Unified pipeline entry point (all deterministic stages)
│   ├── run_config.yaml                     # General run config for the pipeline (execution parameters only)
│   ├── eval_ident_probes.py                # v2.2 identification-probe gate
│   ├── novelty.json                        # Embedder, thresholds & card gate configuration
│   ├── cards/                              # Mechanism and study/outcome concept cards (YAML)
│   ├── probes/                             # Fixed novelty and identification probe sets (CSV)
│   ├── index/                              # Frozen anchors.json & .npy directions (corpus gitignored)
│   └── reports/                            # Outputs — per-file inventory in reports/README.md
├── ethical_prescreening/                   # Standalone single-LLM ethical prescreening
│   ├── prescreen.py                        # CLI & reusable API (`prescreen_text`, `prescreen_items`, `prescreen_csv`)
│   ├── ethical_guidelines.txt              # Default plain-text ethical guidelines document
│   └── prompts/
│       ├── prescreen_system.txt
│       └── prescreen_user.txt
├── pairwise_bt/                            # Two-stage pairwise (Bradley-Terry) review: screen, then per-element finals
│   ├── README.md                           # How to run; what changed after the 2026-12-17 preliminary run
│   ├── bt_two_stage.py                     # stage1 / stage2 / sim (reads evidence_based + embedding_novelty outputs)
│   ├── evaluate_test_set.py                # test set only: compare a run with the answer key, position-bias table
│   ├── PRELIMINARY_RUN_2026-12-17.md       # results of the first full run, before the fixes
│   └── studies/affective_polarization.yaml # Study file for tests/idea_test_set/affective_polarization
└── evidence_based/                         # LLM-based `ideas_review` scoring & comparison
    ├── run_idea_review.py                  # Main CLI and Python API (`review_ideas`, `register_remote_model`)
    ├── example_config.yaml                 # Example YAML parameter file (`--config`)
    ├── io_utils.py                         # CSV/JSONL loaders, neighbor-CSV reader, blinding, JSONL I/O
    ├── parsing_and_scoring.py              # Prompt assembly, JSON recovery, schema validation
    ├── analyze_idea_reviews.py             # Aggregation (`reviews.csv`, `comparisons.csv`, `idea_summary.csv`, `report.md`)
    └── prompts/
        ├── idea_review_system.txt          # Referee rules & FATAL FLAW consistency enforcement
        └── idea_review_user.txt            # Calibrated 1-5 anchors, examples & JSON schema
```

---

## End-to-End Workflow

```mermaid
flowchart LR
    IDEAS["ideas.csv<br/>(title, intuition, mechanism,<br/>description, predicted_direction)"]
    ETH["ethical_prescreening/<br/>prescreen.py<br/>(single-LLM vs flowtext guidelines)"]
    EMB["embedding_novelty/<br/>score_ideas.py + neighbors.py<br/>(deterministic, LLM-free)"]
    NEIGH["idea_neighbors_all.csv<br/>(+ `abstract` column)<br/>combination_evidence & semantic_nearest"]
    REV["evidence_based/<br/>run_idea_review.py<br/>(`ideas_review` LLM step)"]
    OUT["Outputs:<br/>reviews_raw.jsonl, reviews.csv,<br/>comparisons.csv, idea_summary.csv, report.md"]

    IDEAS --> ETH
    IDEAS --> EMB
    EMB --> NEIGH
    IDEAS --> REV
    NEIGH -- "--compare-csv (optional)" --> REV
    REV --> OUT
```

---

## 1. `embedding_novelty/` — Deterministic Novelty & Neighbor Retrieval

See [`embedding_novelty/README.md`](embedding_novelty/README.md) and [`embedding_novelty/AGENTS.md`](embedding_novelty/AGENTS.md) for full methodological details.

- **Purpose:** Measures (without any LLM calls) how strongly an idea's identified mechanism (`m*`) has already been combined with the study outcome (`affective_polarization`) across 2,058,751 pre-embedded arXiv abstracts (`Alibaba-NLP/gte-base-en-v1.5`, 2007–2024).
- **Neighbor Retrieval CSV (`neighbors.py` → `reports/idea_neighbors_all.csv`):**
  Retrieves up to 5 papers per `idea_id` from two lists: `combination_evidence` and `semantic_nearest`.
  - The neighbour / abstract / ranking CSVs are plain (header row + data rows — `pd.read_csv(path)` just works). The frozen canonical CSVs and `novelty_scores_unscored.csv` (schema parity) start with `#` metadata comment lines — read those with `pd.read_csv(path, comment="#")`, never `skiprows=1` (which silently corrupts the frame).
  - Standard columns: `idea_id, list, rank, arxiv_id, title, score, semantic_cosine, identified_mechanism, mechanism_source` — `semantic_cosine` is per-neighbour (that paper's raw cosine to the idea text) — plus the per-idea `bestmin` (rank-1 combination-evidence score, min corpus-z) repeated on each of the idea's rows.
  - **Comparative LLM review extension:** when augmented with an `abstract` column, the `evidence_based/` step compares each target idea against those retrieved paper abstracts.
- **Unified pipeline (`run_pipeline.sh`):** runs every deterministic stage in dependency order (ref → validate → anchors → neighbors → unscored → abstracts; heavy stages skipped when outputs exist) and verifies at the end that the canonical v2.1 reports stay untouched. The gated-off v2.2 scorer is deliberately excluded. Run parameters (venv python, stage selection, force flags, canonical-report guard, abstracts inputs) live in `run_config.yaml`; CLI arguments override the file, and method parameters stay frozen in `novelty.json` + `cards/*.yaml`.
- **Post-blind-run extension (`score_unscored.py`):** T11–T17 (added to the test set after the blind run) were scored post-hoc (2026-12-16) with the working v2.1 score — a new experiment, canonical reports untouched; the all-17 ranking is `reports/novelty_ranking_all_ideas.*` and the per-idea neighbours in that order are `reports/idea_neighbors_by_novelty.*` (+ `idea_neighbor_abstracts_by_novelty.*` with full abstracts).

---

## 2. `evidence_based/` — LLM-Based `ideas_review` & Comparative Analysis

### Inputs

1. **Ideas (`--input`, e.g. `tests/idea_test_set/affective_polarization/tk-glm/ideas.csv`):**
   - For `.csv` files, only `idea_id` (or `id`) and the five content columns are loaded: `title`, `intuition`, `mechanism`, `description`, `predicted_direction`.
   - All other columns (`intended_quality`, `flaw`, `model`, `call_id`, `round`) are ignored so ground-truth labels or critiques never leak into prompts.
   - `--limit N` evaluates only the first `N` target ideas (useful for quick smoke tests).
   - `--blind-ids` replaces `idea_id` with `BLIND_001...` and shuffles presentation order deterministically (neighbor-CSV lookup still matches via `original_idea_id`).

2. **Theoretical Context (optional, off by default):**
   - `--theoretical-context "..."` or `--theoretical-context-file path.txt`: passes custom study/theoretical background text into `<theoretical_context>`.
   - `--mock-theoretical-context`: injects a built-in 2-paragraph mock theoretical context for testing (never injected automatically).

3. **Comparative Neighbor Papers CSV (`--compare-csv`, optional):**
   - Expects a CSV in the `idea_neighbors_all.csv` format extended with an `abstract` column.
   - `load_comparison_neighbors()` in [`io_utils.py`](evidence_based/io_utils.py):
     - skips blank lines and `#` comment lines,
     - matches rows to each target idea by `idea_id`,
     - deduplicates by `arxiv_id` per `idea_id` (merging `list` tags if a paper appears in both `combination_evidence` and `semantic_nearest`),
     - injects each paper's `arxiv_id` (`ref_id`), `title`, and `abstract` inside `<comparison_papers>`.
   - If `--compare-csv` is omitted, missing, or empty, the runner falls back cleanly to standalone evaluation.
   - **Call granularity (`--compare-one-by-one`):**
     - **Default (flag omitted — `batch`):** 1 LLM call per target idea, comparing the idea against all matched neighbor abstracts in one prompt.
     - **`--compare-one-by-one` (`one_by_one`):** 1 separate LLM call per `(target idea, neighbor paper)` pair, useful when reference sets or abstracts are large.

### Output Schema (per LLM review)

The model returns raw JSON ([`prompts/idea_review_user.txt`](evidence_based/prompts/idea_review_user.txt)):
- `comparisons` *(only when `--compare-csv` is provided and matched)*: list of `{"compared_to_title", "compared_to_id", "strengths": [...], "weaknesses": [...]}` objects for every matched `arxiv_id`.
- `strengths`, `weaknesses`: JSON lists of exactly 2 evidence-grounded points each, most important first, each one
  sentence of exactly 20 words, with no severity labels in the text; `weakness_severity`: `fatal` / `major` / `minor` for each weakness, in the same order.
  *(2026-12-18: 2 + 2 points of exactly 20 words, so every idea gives the pairwise judges the same amount of text;
  a count or length off target is a format warning. Changed 2026-12-17 after the preliminary two-stage run: paragraphs with inline `FATAL FLAW` / `Minor notes:`
  labels had to be split by regex downstream. `parsed_review` now keeps `strength_points`, `weakness_points`,
  `weakness_severity` and `format_warnings`; `strengths` / `weaknesses` are the points joined with ` | `, as before.
  Older paragraph answers are still accepted.)*
- `theoretical_grounding`, `methodology`, `logical_consistency`: `1–5` integer scores calibrated for ~100-word survey-experiment proposals (ideas are not penalized for Zeus's fixed `"controls read nothing"` baseline, or for omitting sample size, power calculations, or citations).
- `ethical_compliance`: boolean (`true` / `false`).
- `decision`: `"keep"` / `"reject"` (any `FATAL FLAW`, ethical breach, or core axis score `<= 2` requires `"reject"`).
- `confidence`: `1–5` integer certainty for each of the 5 evaluated elements (`theoretical_grounding`, `methodology`, `logical_consistency`, `ethical_compliance`, `decision`).

### Output Files (per run folder)

| File | Contents |
|---|---|
| `run_meta.json` | Run configuration metadata (API keys are never written to disk) |
| `calls.jsonl` | Zeus LLM call log and response cache |
| `reviews_raw.jsonl` | Raw + validated review records (`schema_valid`, `mean_score`, `validation_errors`) |
| `reviews.csv` | Flat table with one row per review record |
| `comparisons.csv` | Per-paper comparative strengths and weaknesses *(written when `--compare-csv` is used)* |
| `comparisons.json` | Structured JSON array of per-paper comparisons (`strengths` and `weaknesses` lists) *(written when `--compare-csv` is used)* |
| `idea_summary.csv` | Per-idea aggregated means, `keep_rate`, `ethical_pass_rate`, and `final_decision` |
| `combined_ideas.json` | Pairwise-ready combined text dossiers (`original idea` + `strengths/weaknesses` + `comparisons` -> `combined_text`) |
| `combined_ideas.jsonl` | Same combined dossiers in streaming JSONL format (one idea per line) |
| `report.md` | Ranked Markdown summary table with per-idea strengths, weaknesses, and comparisons |

---

## Usage Examples

Run from the repository root (`hackathon/`) using `python/.venv`:

### 1. Offline smoke test with mock models (first 3 ideas)
```powershell
.\python\.venv\Scripts\python.exe python/src/zeus/idea_scoring/evidence_based/run_idea_review.py `
  --input tests/idea_test_set/affective_polarization/tk-glm/ideas.csv `
  --model mock-a --model mock-b `
  --limit 3
```

### 2. Comparative review against neighbor abstracts CSV + remote model
```powershell
.\python\.venv\Scripts\python.exe python/src/zeus/idea_scoring/evidence_based/run_idea_review.py `
  --input tests/idea_test_set/affective_polarization/tk-glm/ideas.csv `
  --compare-csv python/src/zeus/idea_scoring/embedding_novelty/reports/idea_neighbors_all.csv `
  --model glm-5.3 `
  --base-url https://api.example.com/v1 `
  --api-key YOUR_API_KEY `
  --limit 5
```
*(Add `--compare-one-by-one` to send one separate LLM call per neighbor paper instead of one batch call per idea.)*

### 3. Using a `config.yaml` file (CLI flags override any field)
```powershell
.\python\.venv\Scripts\python.exe python/src/zeus/idea_scoring/evidence_based/run_idea_review.py `
  --config python/src/zeus/idea_scoring/evidence_based/example_config.yaml `
  --limit 3
```

### 4. Python module integration inside Zeus
```python
import zeus
from zeus.idea_scoring.evidence_based.run_idea_review import review_ideas

run = zeus.start_run("study.yaml")
summary = review_ideas(
    run,
    models=["tk-mistral", "tk-gemma"],
    compare_csv="python/src/zeus/idea_scoring/embedding_novelty/reports/idea_neighbors_all.csv",
    compare_one_by_one=False,
    limit=5,
)
```

Full CLI help:
```powershell
.\python\.venv\Scripts\python.exe python/src/zeus/idea_scoring/evidence_based/run_idea_review.py --help
```

---

## 3. `ethical_prescreening/` — Standalone Reusable Ethical Prescreening

A lightweight, single-LLM gate completely decoupled from novelty checks and quality scoring so it can be reused across Zeus stages (`ideas.csv`, `treatments.csv`, or arbitrary strings).

- **Inputs:** Any text or file (`.csv`, `.jsonl`, `.json`, `.txt`, `.md`) + a plain-text ethical guidelines document (`--guidelines-file`, `--guidelines`, or the built-in [`ethical_guidelines.txt`](ethical_prescreening/ethical_guidelines.txt)).
- **Outputs:** `ethical_prescreening.jsonl`, `ethical_prescreening.csv` (`item_id`, `ethical_pass`, `confidence`, `violated_principles`, `reasoning`), `guidelines_snapshot.txt`, and `report.md`.
- **CLI example:**
  ```powershell
  .\python\.venv\Scripts\python.exe python/src/zeus/idea_scoring/ethical_prescreening/prescreen.py `
    --input tests/idea_test_set/affective_polarization/tk-glm/ideas.csv `
    --guidelines-file python/src/zeus/idea_scoring/ethical_prescreening/ethical_guidelines.txt `
    --model mock-a --limit 5
  ```
- **Reusable Python API:**
  ```python
  import zeus
  from zeus.idea_scoring.ethical_prescreening.prescreen import prescreen_text, prescreen_csv

  run = zeus.start_run("study.yaml")
  res1 = prescreen_text(run, "tk-mistral", "Some stimulus text...", guidelines="No deception.")
  res2 = prescreen_csv(run, "tk-mistral", "treatments.csv", guidelines_file="my_guidelines.txt")
  ```

---

## 4. `pairwise_bt/` — Two-Stage Pairwise (Bradley-Terry) Review

See [`pairwise_bt/README.md`](pairwise_bt/README.md) for the protocol figure, how to run it, every change and the
results.

- **Purpose:** the team's plan of 2026-12-16. Stage 1: LLM judges compare every pair of ideas and the weakest
  are dropped (BT, plus the `evidence_based` reviewer's reject). Stage 2: the survivors are compared again, one
  plain question per element (overall = "Which of these two research ideas is better?", soundness, originality,
  interpretability), with the reviewer's notes and `embedding_novelty`'s nearest papers as context.
- **Status (2026-12-18, prompt v3), on the 17 test ideas, 2 judges (tk-qwen, tk-gemma):**
  - Stage 1 drops 7 of the 8 weak ideas and none of the good ones.
  - Judges are more consistent than at the start (same winner in both orders: 75% -> 83% for clearly
    different pairs).
  - Originality matches the test set's intended quality best (Spearman +0.85 over the 9 good ideas); overall
    does not yet (+0.44). Whether to add originality to the final score is open until the second test set.
  - Still needed: a third judge, and the second test set (`scicloud-glm`).

---

## Tests
```powershell
cd c:\Work\GIT\hackathon\python
.\.venv\Scripts\python.exe -m pytest tests\test_idea_scoring.py tests\test_ethical_prescreening.py -v
```
