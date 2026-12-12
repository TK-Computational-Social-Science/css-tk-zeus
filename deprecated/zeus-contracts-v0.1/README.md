> **Deprecated, kept for later integration.** See [`../DEPRECATED.md`](../DEPRECATED.md). The maintained pipeline is in the repository root.

# Zeus: shared infrastructure for the machine-social-science hackathon

The hackathon automates a thin slice of social science: survey experiments with short text
treatments and a true control. Teams build the steps in parallel and in different ways. This
package keeps them compatible:

- **Contracts.** Each step hands the next one a fixed artifact (JSON / JSONL with a published
  schema). The contracts do not care how you produce it: Python, R, a notebook, by hand.
- **`zeus validate <run_dir>`.** Checks every artifact against its contract and 16 cross-step
  rules: provenance, frozen preregistration, arm parity, statistics recomputed from raw
  responses, claim status, secrets.
- **Logged model calls.** `LLMClient` writes every call to `calls.jsonl` and reuses logged
  answers instead of paying again. It enforces a call budget and retries rate limits. One
  backend serves OpenAI, Anthropic, Gemini, xAI, Groq, OpenRouter, Ollama, vLLM and Bifrost.
- **A reference pipeline for steps 1–6.** It runs end to end, so every team has a working
  baseline and can replace one stage at a time.

Status: v0.1, built 2026-12-03. Tested end to end with an offline mock backend and with
real Groq models. Contract version `0.1`; changes after the kickoff need a version bump.

## Quick start

```bash
cd zeus
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env              # fill in only the keys you use
pytest                            # 69 tests, offline
python examples/run_pipeline.py --mock --root runs     # steps 1-6, fake answers, then validate
zeus validate runs/<run_id>
```

Real models: add or check aliases in `configs/models.yaml`, then:

```bash
zeus smoke gpt-oss-20b                                  # one call: are the key and model id right?
python examples/run_pipeline.py --generator gpt-oss-120b --reviewers qwen-groq \
    --respondents gpt-oss-20b --personas 20 --root runs
python examples/run_pipeline.py --run-dir runs/<run_id> ...   # resume: logged calls are reused
```

## The run directory (the shared workspace)

One run = one study, one directory. Each step reads what it needs from it and appends its own
file. A run may contain any subset of the files, and the validator checks what is there.

| step | file | contract | content |
|---|---|---|---|
| – | `manifest.json` | `Manifest` | run id, contract version, git commit, team |
| 0 | `study.json` | `StudySpec` | DV name, definition (≤ 100 words), question, options, `higher_is_more`, `direction` |
| all | `calls.jsonl` | `LLMCall` | every model call: messages, params, output, usage, latency, errors (never keys) |
| 1 | `ideas.jsonl` | `Idea` | mechanism, description, predicted direction |
| 2 | `idea_reviews.jsonl` | `Review` | self-describing scores (value + scale), decision, ethics flag + notes |
| 3 | `arms.jsonl` | `Arm` | `treatment` (with `idea_id`), `placebo`, `control` (empty text = true control) |
| 4 | `treatment_reviews.jsonl` | `Review` | same shape as idea reviews |
| 4→5 | `preregistration.json` | `Preregistration` | chosen arms and roles (best/worst/placebo/control), predictions, design, test, α, correction, outcome-frame hash; **frozen** |
| 5 | `personas.jsonl` | `Persona` | attributes, source, weight |
| 5 | `responses.jsonl` | `SiliconResponse` | arm, persona, model, `call_id`, exact persona/stimulus blocks, raw text, code or `failed` |
| 6 | `analysis.json` | `AnalysisResult` | each arm vs control: means, diff, effect toward the goal, t, df, p, Holm-adjusted p, CI, Cohen's d; correlations |
| 7 | `papers.jsonl` | `Paper` | title, abstract, markdown body, the claims it asserts |
| 8 | `paper_reviews.jsonl` | `Review` | |
| 9 | `claims.jsonl` | `Claim` | knowledge-base entry: arm, effect, p, `status` checked against the analysis |

Conventions:

- **Strict fields, free `meta`.** Unknown fields are rejected, so typos fail loudly. Anything
  team-specific goes in `meta`.
- **`produced_by` on every artifact.** It is `llm`, `human` or `code`. LLM-made artifacts
  must cite the `call_id`s of logged calls.
- **`higher_is_more` replaces "reverse coded?"** The analysis reports `effect_toward_goal`.
  It is positive when the arm moved the DV in the study's goal direction, whatever the
  coding.
- **Language-neutral schemas.** JSON Schemas for every file are in `contracts/`. Regenerate
  them with `zeus schemas --out contracts`; a test fails if they are stale.

## Validation rules

`zeus validate RUN_DIR [--json] [--strict]` exits with 1 on errors. With `--strict` it also
exits with 1 on warnings. `zeus rules` prints this table:

| rule | needs | checks |
|---|---|---|
| S-JSON / S-SCHEMA / S-DUPID / S-FILE | each file | parses, matches its contract, unique ids, known file names |
| R-SECRET | any | No API keys or bearer tokens anywhere in the run directory. |
| R-MANIFEST | manifest.json | Manifest contract version matches this validator. |
| R-STUDY | any | study.json exists whenever any stage artifact exists, and every record carries its study_id. |
| R-PROV | any | Every LLM-made artifact cites logged, successful calls in calls.jsonl. |
| R-UNCITED | calls.jsonl | Successful calls that no artifact cites (discarded outputs) are reported per stage. |
| R-CALLS | calls.jsonl | Failed model calls (rate limits, timeouts) are reported per stage, model and error type. |
| R-REF | any | Every id that points to another artifact resolves. |
| R-REVIEW | any | One review per (target, reviewer, replicate); reviewers do not grade their own model's output. |
| R-ARM | study.json, arms.jsonl | Stimulus texts respect the study's word range and do not contain the outcome question. |
| R-PREREG | preregistration.json | Preregistered arms exist with matching roles, and ethics flags are not ignored. |
| R-FROZEN | preregistration.json, responses.jsonl | Responses cite the current preregistration hash, and every response call happened after it. |
| R-RESP | study.json, responses.jsonl | Responses match their logged call, valid codes, preregistered arms/models, and known personas. |
| R-FRAME | study.json, responses.jsonl, calls.jsonl | Arm parity: prompts differ only by the recorded persona and stimulus blocks. |
| R-DESIGN | preregistration.json, responses.jsonl | The responses realise the preregistered design without duplicates or differential failure. |
| R-ANALYSIS | analysis.json, preregistration.json, responses.jsonl, study.json | analysis.json is reproducible from responses with the preregistered test and correction. |
| R-CLAIM | claims.jsonl, analysis.json, preregistration.json | A claim's numbers equal the analysis it cites, and its status follows from them. |

Why these rules? Each one targets a failure we have already seen:

| rule | the failure it prevents |
|---|---|
| R-FRAME | In the 2025 R script, the control prompt offered "not sure" and the treatment prompts did not, so the response options alone could create an "effect". The validator removes the persona and stimulus blocks from each logged prompt; what is left must be identical in every arm, and it must contain the question and every option label. |
| R-FROZEN | Choosing arms or the test after seeing silicon results. Responses cite the preregistration's content hash, and the calls must be dated after it. |
| R-ANALYSIS | Hand-edited numbers, or an arm quietly dropped. Every comparison is recomputed from `responses.jsonl`. |
| R-CLAIM | The AI-Scientist audit (noosphere `docs/research/ai_scientist_v2`): free-text summaries promoted sub-noise gains to "replicated winners". A claim's status must follow from its numbers, and silicon evidence cannot be labelled human. |
| R-REVIEW, R-UNCITED | Re-rolling reviews until they look good, and self-preference (a model grading its own output). |
| R-PREREG | The 2025 run accepted a pledge text with invented signature counts. A reviewer's ethics flag blocks an arm unless `ethics_override` gives a reason. |
| R-SECRET | A live OpenAI key was committed in `S00 - Hackathon - 2025.R`. |

## Using the pieces

```python
from zeus.contracts import StudySpec, Idea, ProducedBy
from zeus.store import Run
from zeus.llm import LLMClient

run = Run.create(StudySpec.model_validate(yaml.safe_load(open("study.yaml"))), root="runs")
client = LLMClient(run, max_calls=300)                    # budget guard
call = client.chat("gpt-oss-120b", messages, stage="ideas", replicate=0, temperature=1.0)
run.append("ideas.jsonl", Idea(..., produced_by=ProducedBy(kind="llm", call_ids=[call.call_id], model="gpt-oss-120b")))
```

- `client.chat` returns the `LLMCall` record. Check `.status`. A failed call is logged and
  not cached, so it is retried on the next run.
- `replicate=k` asks for an independent sample of the same prompt (e.g. reviewer 1..5).
  Without it, the same request returns the cached answer.
- `zeus.stats`: `welch_ttest`, `paired_ttest`, `correlation`, `p_adjust`, `compare_arms`.
  Unit tests check them against SciPy. Zero variance (common with LLM respondents) gives
  `null`, not NaN.
- `zeus.parsing.parse_answer`: raw text → option code. It never invents a value:
  ambiguous or out-of-range answers come back as `failed`.
- Prompts are versioned YAML files with a content hash (`zeus.prompts`). The reference
  templates are ports of the Zeus R prompts with their bugs fixed:
  - The goal is no longer hard-coded as "decrease affective polarization".
  - Output is JSON instead of `THOUGHT` splitting.
  - Invented facts are explicitly banned.

## How teams plug in

| team works on | reads | writes | minimum check |
|---|---|---|---|
| 0 research targets | – | `study.json` | `zeus validate` |
| 1 idea generation | `study.json` | `ideas.jsonl` (+ `calls.jsonl`) | `zeus validate` |
| 2 idea review | `ideas.jsonl` | `idea_reviews.jsonl` | no duplicate replicates, no self-review |
| 3 treatment design | top ideas | `arms.jsonl` incl. placebo + control | word range |
| 4 treatment review + selection | `arms.jsonl` | `treatment_reviews.jsonl`, `preregistration.json` | ethics flags, roles |
| 5 silicon sample | `preregistration.json`, personas | `personas.jsonl`, `responses.jsonl` | R-FRAME, R-FROZEN, R-DESIGN |
| 6 analysis | `responses.jsonl` | `analysis.json` | recomputation (R-ANALYSIS) |
| 7–8 paper writing / review | `analysis.json`, `claims.jsonl` | `papers.jsonl`, `paper_reviews.jsonl` | references |
| 9 knowledge base | `analysis.json` | `claims.jsonl` | R-CLAIM |

To swap a stage:
1. Copy a validated run (or the mock run).
2. Delete the files from your stage onward.
3. Write your own output into the directory.
4. Run `zeus validate`.

### From R

See `r/zeus.R` (helpers to log calls and append records with `jsonlite`). Then run
`system2("zeus", c("validate", run_dir))`. The JSON Schemas in `contracts/` also work with
the `jsonvalidate` package. **The R helper has not been run yet: no R was available in the
build environment.**

## What came from noosphere

| from `src/noosphere/` | here | change |
|---|---|---|
| `providers/` (OpenAI-compatible backend, mock, registry) | `zeus/llm/backends.py`, `registry.py` | providers configured by URL + key env var; Retry-After respected |
| `experiments/runner.py` (fsync'd JSONL append, crash repair, retries, `max_calls`) | `zeus/store.py`, `zeus/llm/client.py` | per-call cache keyed on request + replicate instead of task ids |
| `normalization/` | `zeus/parsing.py` | options taken from `StudySpec`; braces inside JSON strings handled |
| `prompts/` (versioned templates + hash) | `zeus/prompts/` | |
| `personas/render.py` `compact_v1` | `zeus.pipeline.render_persona` | |
| AI-Scientist audit (`docs/research/ai_scientist_v2`) | `Claim` + R-CLAIM | claim ledger whose status is checked against its numbers |

Not taken over: the distribution metrics, figures and notebooks (TVD/JSD against human
survey data). The hackathon analysis is a t-test and a correlation.

## Layout

```
zeus/
  configs/models.yaml          model aliases (no secrets)
  contracts/*.schema.json      exported JSON Schemas (generated; do not edit)
  examples/                    study spec + end-to-end pipeline script
  r/zeus.R                     R helpers (untested)
  src/zeus/
    contracts/                 the stage contracts (pydantic)
    store.py                   run directory I/O
    llm/                       backends, registry, LLMClient
    validate.py                validator + rules
    frame.py                   arm-parity hashing
    stats.py  parsing.py       t-tests / correlations, answer parsing
    prompts/templates/         reference prompts (ports of the R prompts)
    pipeline/                  reference steps 1-6
  tests/                       offline tests, incl. one tampering test per rule
```
