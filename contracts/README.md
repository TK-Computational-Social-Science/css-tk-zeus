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

| file | what it shows |
|---|---|
| `examples/idea_review.contract.yaml` | **Start here.** A contract for a step that already exists: Zeus step 2a, idea review. Every column of the real output is listed, with types, ranges and references. |
| `examples/pairwise_bt.contract.yaml` | A contract **before the code exists**: pairwise comparison with Bradley-Terry scores, a component a hackathon team could build. Note the `open_questions` part. |
| `examples/TEMPLATE.contract.yaml` | The empty template for new contracts. |
| `example_run/` | The files of a small Zeus run with offline mock models (fake answers; made on the `balint/dienes-predictions` branch, hence the `testability` column): `study.yaml`, `ideas.csv`, `idea_reviews.csv`, `idea_ranking.csv`, `calls.jsonl`. |
| `check_contract.py` | Checks a run folder against a contract: required columns, types, allowed values, ranges, unique keys, and that every `idea_id` / `call_id` points to something that exists. |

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
4. **`outputs`**: every column a later step may rely on. `key` = which columns make a row
   unique (re-running a step replaces rows with the same key). `references` = this value must
   exist in another file (`idea_id` in `ideas.csv`, `call_id` in `calls.jsonl`).
5. **`rules`**: the promises that cannot be expressed as column types. They are checked by the
   step's own tests, not by `check_contract.py`.
6. **`example_rows`**: a few real rows, because one example says more than ten definitions.

## Three conventions every Zeus contract follows

- **Provenance.** Every row a model produced carries a `call_id`; `calls.jsonl` holds the exact
  prompt and answer of that call. Anyone can trace a number back to the model output behind it.
- **Never guess.** An answer that cannot be read is stored as `unreadable` / empty and left out of
  the statistics. A contract never allows a default value in place of a failed answer.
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
