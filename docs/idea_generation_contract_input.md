# Idea generation: input for the contract layer

What the idea-generation step (step 1, `generate_ideas()`) takes in and gives back, so that its
contract can be written. Branch `idea-generation`.

## What an idea must contain

Every idea needs three things:

1. **A mechanism**: how the independent variable (what the short text changes in the respondent)
   moves the dependent variable. In `mechanism`, in plain language.
2. **A primary treatment design**: what the one stimulus text says, its framing, tone and apparent
   source, and the single element that carries the mechanism. In the `Design:` part of `description`.
3. **An intuition**: why the idea should work and why it makes sense. In the `Intuition:` part of
   `description`, starting from the literature summary the prompt receives.

## Inputs

| input | where it comes from | type / rule |
|---|---|---|
| topic | `start_run(<topic>)` | one of `phoneless_schools`, `affective_polarization`, `prejudice_immigrants`; anything else is an error |
| study spec | `examples/<topic>/study.yaml`, saved in the run folder as `study.yaml` | see below |
| literature summary | `literature_review.md` in the run folder (copied from `start_run(..., literature=)` or from next to the study file) | free text; may be missing, then the prompt says so and a warning is shown |
| `n` | `generate_ideas(n=)` | target ideas per model and batch, integer >= 1 |
| models | `generate_ideas(models=)` | names from `models.yaml` |
| `idea_prompts` (Python) | `generate_ideas(idea_prompts=)` | optional ordered list of unique prompt names |
| `idea_novelty_attempts` (Python) | `generate_ideas(idea_novelty_attempts=)` | maximum passes including the first; `0` (API default) disables novelty checks |

The study spec, all keys present (the form `load_study()` returns and `start_run()` saves):

| key | type / rule |
|---|---|
| `study_id` | string, equal to the topic name |
| `dv_name` | string |
| `survey_question` | string |
| `response_options` | ordered list of >= 2 strings; the first gets code 1 |
| `reverse_coded` | bool; `true` = a higher code means less of the DV |
| `concept_definition` | string (three paragraphs, sources cited in the text, for the two new topics) |
| `goal` | `increase` or `decrease` |
| `treatment_words` | `[min, max]`, integers; the prompt asks for about `round((min + max) / 2)` words |
| `persona` | `id_column`, `weight_column`, `format` (`list` / `interview`), `columns` (list or null), `questions` (column -> question) |

The three topics:

| topic | DV | goal | scale |
|---|---|---|---|
| `phoneless_schools` | Support for phoneless schools | increase | 4 points, reverse coded (1 = strongly support a phone-free school) |
| `affective_polarization` | Affective polarization: dislike and distrust of the supporters of the least-liked party | decrease | 5 points, Very cold ... Very warm, reverse coded |
| `prejudice_immigrants` | Prejudice towards immigrants | decrease | 5 points, Very uncomfortable ... Very comfortable (recent immigrant family next door), reverse coded |

## Prompt parameters (`prompts/idea_generation.txt`)

`{{study_block}}` (DV name, definition, question, options, built from the spec), `{{words}}`,
`{{goal}}`, `{{dv_name}}`, `{{literature_review}}`, `{{n}}`. An unfilled `{{name}}` is an error.

## Multi-prompt generation (Python)

Pass `idea_prompts=["propose_mechanisms", "design_experiments"]` to `generate_ideas()` or
`run_zeus()` to opt in. Names are template filenames without `.txt`; use names like
`check_feasibility` and the usual `=== SYSTEM ===` / `=== USER ===` sections. If using a
custom `prompts_dir`, it must contain the templates used in the run.

Each intermediate prompt returns a non-empty JSON object. Later templates can include any
earlier reply with `{{result_<name>}}`, e.g. `{{result_propose_mechanisms}}`. Those results
are separate for each model and batch. Study variables such as `{{study_block}}`,
`{{literature_review}}`, and `{{n}}` remain available to every prompt. For example, insert
`check_feasibility` before the design prompt, then reference `{{result_check_feasibility}}`
in the design template to use its result. The Python loop doesn't need to change.

The last prompt uses the `ideas` array below. If the sequence includes `propose_mechanisms`
as an intermediate step, its `candidates` need a unique integer `candidate_id` from 1 to `n`,
plus a `title`, `mechanism`, and `intuition`. The final prompt returns the corresponding
`candidate_id`, `description`, and `predicted_direction`; Python carries the original title and
mechanism into the CSV. Otherwise the final prompt supplies all four idea fields itself.
Malformed replies or missing ideas are reported; only complete ideas are saved. The CSV's
`call_id` refers to the final prompt and all calls are logged separately in `calls.jsonl`.

With novelty enabled, Zeus filters `result_propose_mechanisms` before the next prompt. It
removes exact repeats, then uses `idea_novelty.txt` to flag clear paraphrases among the
remaining proposals and the completed ideas from previous passes. Borderline cases are kept.
If the model check fails or its reply is invalid, Zeus logs the fallback and keeps everything
that passed the exact-repeat check. Every retry receives prior mechanisms and any rejection
feedback, and `{{n}}` means that batch's remaining slots.
The comparison adds at most one logged model call per attempt. Passes are not review rounds:
completed ideas still use `round = 0`, and `call_id` still refers to the final prompt.
The completed initial selection is committed to `initial_ideas.json` before updating
`ideas.csv`. Resuming with the same generation settings reuses that selection rather than
running the judge again, including when a failed check originally fell back to exact matching.

## Output

In the original one-prompt path the model replies with JSON:

```json
{"ideas": [{"title": "...", "mechanism": "...",
            "description": "Intuition: ... Plan: ... Design: ... Ideal outcome: ...",
            "predicted_direction": "increase or decrease"}]}
```

It is written to `ideas.csv`, one row per idea:

| column | rule |
|---|---|
| `idea_id` | `<model>_r<round>_<k>`, unique |
| `round` | 0 = first batch, 1+ = iteration |
| `model` | the generator |
| `title`, `mechanism` | non-empty strings |
| `description` | contains the four labels `Intuition:`, `Plan:`, `Design:`, `Ideal outcome:`, in this order |
| `predicted_direction` | `increase` or `decrease` |
| `call_id` | the call in `calls.jsonl` that produced the idea (exact prompt and answer) |

## Checks the contract could make

- the spec has every key above with the right type, and `study_id` is one of the topics;
- every idea has the four labels, a valid `predicted_direction` and a `call_id` that exists in `calls.jsonl`;
- `predicted_direction` agrees with `goal` (an idea against the goal is a red flag, not always an error);
- the number of ideas per call equals `n`; unreadable answers are reported, not guessed;
- whether the literature summary was present (so a run without one can be told apart).

Possible later step: split `description` into `intuition`, `plan`, `design`, `ideal_outcome`
columns, because the review and the treatment generation use the parts separately.

## Not done yet

- `literature_review.md` files: none yet. Planned source: the memory maps (`Gena_memory_maps`) or
  the literature-review workflow (`levente/lit-review-workflow`).
- `prompts/idea_iteration.txt` still asks for the old free-form description, without the four
  labels and without the literature summary.
