# Deprecated: kept for later integration

`zeus-contracts-v0.1/` is the first Python version (2026-12-03, from noosphere branch
`claude/zeus-hackathon-infra`, commit 70c6f54). It defines formal stage contracts (pydantic
models + JSON Schemas for every file) and a validator with 16 cross-step rules (provenance,
frozen preregistration, arm parity, recomputed statistics, claim status, secrets).

It is **not used** by the current pipeline in the repository root (R + Python, plain CSV files).
It is kept here so the contracts and validation rules can be merged into the main pipeline later.

- Content unchanged; its own README describes it. Its 69 tests pass on their own.
- Its Python package is also called `zeus`: install it in a separate virtual environment.
- Mapping to the current CSV files: `ideas.jsonl` -> `ideas.csv`, `idea_reviews.jsonl` ->
  `idea_reviews.csv`, `arms.jsonl` -> `treatments.csv` + `design.csv`, `responses.jsonl` ->
  `responses.csv`, `analysis.json` -> `analysis.csv`, `calls.jsonl` -> `calls.jsonl`.
  Steps 7-9 of v0.1 (papers, paper reviews, claims) have no counterpart yet.
