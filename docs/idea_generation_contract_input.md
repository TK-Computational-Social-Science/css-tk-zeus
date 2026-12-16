# Idea generation: input for the contract layer

What the idea-generation step (step 1, `generate_ideas()`) takes in and gives back, so that its
contract can be written. Branch `idea-generation`.

## What an idea must contain

An initial idea names a causal mechanism in everyday language and explains why it might work,
what a short text would convey at a high level, and the expected outcome. No stimulus design,
framing, tone, speaker, or draft text is requested in this step. Design happens later.
The model also estimates how obvious each mechanism is (`typicality_prob`); this estimate is not
an observed probability or a peer-review score.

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
`check_feasibility` before the expansion prompt, then reference `{{result_check_feasibility}}`
in the expansion template to use its result. The Python loop doesn't need to change.

`propose_mechanisms` returns `ideation_audit` and a `candidates` array. Each audited candidate
needs a unique integer `candidate_id` from 1 to `n`, a `title`, `mechanism`, `intuition`, and a
numeric `typicality_prob` in `[0.01, 0.15)`. Only the surviving candidates are passed on; the
original audit stays in the first call's log. `design_experiments` is the existing filename for
idea expansion, not stimulus design. It returns `ideas` with the original `candidate_id` and
`typicality_prob`, plus `description` and `predicted_direction`. Python carries the original
title and mechanism into the CSV. A sequence without `propose_mechanisms` must supply all idea
fields in its final reply. Missing or invalid ideas are reported; only complete ideas are saved.
The CSV's `call_id` refers to the final reply; full prompts and replies are logged in `calls.jsonl`.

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

The single-prompt path asks for both the audit and expanded ideas in one reply:

```json
{"ideation_audit": {"unexplored_gaps_and_speculation": ["..."],
                    "initial_titles_and_typicality": ["..."],
                    "overlap_and_cliche_revisions": ["..."]},
 "ideas": [{"title": "...", "mechanism": "...", "typicality_prob": 0.05,
            "description": "Intuition: ... Plan: ... Ideal outcome: ...",
            "predicted_direction": "increase"}]}
```

The audit and typicality estimates stay in `calls.jsonl`. The columns of `ideas.csv` are unchanged:

| column | rule |
|---|---|
| `idea_id` | `<model>_r<round>_<k>`, unique |
| `round` | 0 = first batch, 1+ = iteration |
| `model` | the generator |
| `title`, `mechanism` | non-empty strings |
| `description` | for new initial ideas, contains `Intuition:`, `Plan:`, `Ideal outcome:` in that order; no `Design:` |
| `predicted_direction` | `increase` or `decrease` |
| `call_id` | the call in `calls.jsonl` that produced the idea (exact prompt and answer) |

## Checks the contract could make

- the spec has every key above with the right type, and `study_id` is one of the topics;
- every new initial idea has the three labels, a numeric estimate with `0.01 <= typicality_prob < 0.15`, a valid `predicted_direction`, and a `call_id` that exists in `calls.jsonl`; estimates cannot change during expansion;
- `predicted_direction` agrees with `goal` (an idea against the goal is a red flag, not always an error);
- the number of ideas per call equals `n`; unreadable answers are reported, not guessed;
- whether the literature summary was present (so a run without one can be told apart).

Use a new run to try these prompts. Older saved ideas are not rewritten.

## Not done yet

- `literature_review.md` files: none yet. Planned source: the memory maps (`Gena_memory_maps`) or
  the literature-review workflow (`levente/lit-review-workflow`).
- Post-review idea iteration (`prompts/idea_iteration.txt`) is separate and unchanged.
