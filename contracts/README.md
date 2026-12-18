# What a contract is: an example based on Zeus

Draft material for designing the contracts of the hackathon steps. Run the commands below from
this folder (`contracts/`).

## The idea in one paragraph

Zeus is a chain of steps. Each step reads files that earlier steps wrote and writes files that
later steps read (`ideas.csv` → `idea_reviews.csv` → `idea_ranking.csv` → ...). A **contract** is
the written promise of one step about those files:

- what it **reads** (inputs: files and the columns it uses),
- what it **writes** (outputs: files, columns, types, units, which columns make a row unique),
- what is **always true** when it has finished (rules, e.g. "an unreadable model answer is never
  guessed"),
- how anyone can **check** that.

A contract says nothing about how the step works inside. A team can change the prompt, the
model or the whole implementation; as long as the contract holds, the steps before and after it
keep working. This lets several teams work on different steps at the same time.

## Files here

| Contract | Branch and pinned commit | Coverage |
|---|---|---|
| [setup](examples/setup.contract.yaml) | idea-generation `5c73d64` | Caller and normalized study, named topics and literature |
| [idea generation](examples/idea_generation.contract.yaml) | idea-generation `5c73d64` | Round 0 and iteration distinction |
| [rubric idea review](examples/idea_review.contract.yaml) | main `1415b08` | Baseline reviewer and ranking |
| [treatment](examples/treatment.contract.yaml) | main `1415b08` | Placeholder for treatment generation, review and design selection |
| [literature workflow](examples/literature_review.contract.yaml) | levente/lit-review-workflow `4139457` | Three R steps and fixed outputs |
| [evidence idea review](examples/evidence_idea_review.contract.yaml) | ideas_review `d44b024` | Scorer and summaries |
| [pairwise BT](examples/pairwise_bt.contract.yaml) | Yujin_branch `3a9f471` | Benchmark and diagnostics |
| [memory map and retrieval](examples/memory_map.contract.yaml) | Gena_memory_maps `e4cec73`, head `4656d06` | Maps, retrieval and optional synthesis |
| [idea evidence](examples/idea_evidence.contract.yaml) | Gena_branch `c069d1d` | Evidence shown and cited by ideas |
| [idea grade](examples/idea_grade.contract.yaml) | Gena_branch `c069d1d` | Grader and reranking |
| [citation prediction](examples/citation_prediction.contract.yaml) | Gena_branch `c069d1d` | Paper scorer |
| [room check and predictions](examples/room_check.contract.yaml) | balint/dienes-predictions `ce476ea` | Pilot, prediction and Bayes-factor extension |
| [report writing](examples/report_writing.contract.yaml) | report-writing `08c9e0c` | Per-idea scaffold and proposed report |
| [integration handoffs](examples/integration_handoffs.contract.yaml) | Multiple pinned branches | Proposed idea revisions, evidence and selection adapters |
| [template](examples/TEMPLATE.contract.yaml) | Authoring example | Not a pipeline contract |
| `example_run/` | predictions branch offline mock | CSV fixture with testability extension |
| `check_contract.py` | Current workspace | CSV and Parquet shape, supported types, keys and references only; `<placeholder>` paths check every match |
| `fixtures.yaml` | step 1.10 | Which contract is checked on which fixture in `../fixtures/` (`python tools/check_fixtures.py`), and why the others are not yet |

```bash
pip install pandas pyyaml
python check_contract.py examples/idea_review.contract.yaml example_run/
# OK   idea_review v0.2 on example_run: inputs and outputs match the contract
```

Change a value in `example_run/idea_reviews.csv` (an `overall` of 12, a `decision` of "maybe",
delete the `confidence` column) and run it again to see what a broken contract looks like.

## How to read `idea_review.contract.yaml`

1. **Header** (`contract`, `version`, `step`, `owner`, `status`): which step, which version of
   the promise, whom to ask.
2. **`inputs`**: only the columns the step actually uses. If step 1 adds a column, step 2a does
   not care; if step 1 renames `mechanism`, step 2a breaks, and the contract says so in advance.
3. **`parameters`**: what the caller can set (reviewers, replicates, ...).
4. **`outputs`**: every column a later step may rely on. `key` = which columns identify a row; rerun behavior is specified separately for each artifact. `references` = this value must
   exist in another file (`idea_id` in `ideas.csv`, `call_id` in `calls.jsonl`).
5. **`rules`**: the promises that cannot be expressed as column types. They are checked by the
   step's own tests, not by `check_contract.py`.
6. **`example_rows`**: a few real rows, because one example says more than ten definitions.

## Proposed conventions (not yet universal guarantees)

- **Provenance.** Where supported, model-produced rows carry a `call_id`; `calls.jsonl` holds the exact
  prompt and answer of that call. Anyone can trace a number back to the model output behind it.
- **Never guess.** An answer that cannot be read is stored as `unreadable` / empty and left out of
  the statistics. Branch failure handling varies; consult each contract.
- **Versions.** A new optional column is a minor version (0.2 → 0.3: e.g. `testability` in the
  example). Renaming or removing a column, or changing its meaning or unit, is a major version
  and needs every reader to be updated.

## How we will use contracts at the hackathon

1. A team sends us its **input**: what it wants to do, which existing files it needs, what it
   will produce (the `purpose`, `inputs` and roughly the `outputs` of the template).
2. We write the **contract** with them: exact output files and columns, rules, open questions.
3. The team (or we) **implement** against the contract; `check_contract.py` and the step's
   tests show when it holds.
4. We **change the codebase** where the contract requires it (new columns in an existing file
   mean a new contract version).

## Where this comes from

The first Zeus version (v0.1) had formal contracts as JSON Schemas and pydantic models, with a
validator of 16 cross-step rules. It is kept in this repository under
[`../deprecated/zeus-contracts-v0.1/`](../deprecated/zeus-contracts-v0.1/) (`contracts/*.schema.json`,
`src/zeus/contracts/`). The YAML
files here are the readable form of the same idea for the current CSV-based pipeline; the
schemas there show how far it can be taken.
