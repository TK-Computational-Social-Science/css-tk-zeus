# Literature-review workflow (Semantic Scholar + a language model)

Three steps that review the literature for a research idea:

1. **Concept** — the outcome you want to move: what it is called, how it is defined and measured.
2. **Predictor** — the predictor in your mechanism, its effects on any outcome, and the mechanism's theory.
3. **Link** — studies of the predictor's effect on the concept: direct tests, adjacent relationships,
   causal and experimental evidence, and how their conceptualizations and designs differ from yours.

Semantic Scholar does the searching. A language model generates search terms from your plain-language
inputs, codes candidate studies in step 3, and writes step 3's discussion.

## Setup

Requirements: R with the packages `httr`, `jsonlite`, `dplyr`, `purrr`, `tibble`, `tidyr`.

```r
install.packages(c("httr", "jsonlite", "dplyr", "purrr", "tibble", "tidyr"))
```

### API keys

You need two keys: one for **Semantic Scholar** (the searches) and one for a **language model**
(search terms, coding of studies, discussion). Each goes in its own file in the project folder.
Example files with placeholder values are included; copy them and put in your own keys:

```
cp .key.example .key     # Semantic Scholar
cp .env.example .env     # language model
```

The real files (`.key`, `.env`, `.anthropic_key`) are git-ignored and never printed by the code.
Never commit them. The example keys (`EXAMPLE-not-a-real-key-…`) are placeholders; the code refuses
to run with them.

**1. Semantic Scholar — `.key`**

- Get a free API key: <https://www.semanticscholar.org/product/api#api-key-form>
  (documentation: <https://api.semanticscholar.org/api-docs/>).
- `.key` holds just the key. Lines starting with `#` are ignored, as in `.key.example`:
  ```
  EXAMPLE-not-a-real-key-replace-with-your-own
  ```

**2. Language model — `.env`** (recommended: GLM 5.3 on GenAI4Science)

- We recommend **GLM 5.3** (`glm-5.3`) on **HUN-REN GenAI4Science**, the research LLM service of
  the HUN-REN AI4Science programme. It is the setup this workflow was built and tested with.
  - Request access: <https://science-cloud.hu/en/genai4science-request-access>
  - Portal (your API key is under Settings > Account): <https://genai.science-cloud.hu>
  - API documentation: <https://doc.genai.science-cloud.hu/api/>
- `.env`, as in `.env.example`:
  ```
  link=https://genai.science-cloud.hu/api/
  key=EXAMPLE-not-a-real-key-replace-with-your-own
  model=glm-5.3
  ```
- Any other OpenAI-compatible endpoint works too, if it supports JSON-schema output
  (`response_format` type `json_schema`): for example OpenAI (`https://api.openai.com/v1`),
  Google Gemini (`https://generativelanguage.googleapis.com/v1beta/openai`) or OpenRouter
  (`https://openrouter.ai/api/v1`), each with that provider's key and model name. `.env.example`
  lists them. Other models have not been tested with this workflow.
- Alternatively, Anthropic's Claude: with no `.env`, the workflow uses a Claude key from
  `.anthropic_key` (see `.anthropic_key.example`; keys from <https://console.anthropic.com>).

### Check the setup

```
Rscript check_setup.R
```

checks both keys without printing them: that Semantic Scholar accepts your key, and that the language
model endpoint answers, offers your model, and returns JSON-schema output.
(`python3 test_key.py` checks only the Semantic Scholar key.)

## Inputs

You write only the files in `inputs/`:

`inputs/step1_concept.json`
```json
{
  "concept": "affective political polarization",
  "definition": "Affective political polarization is a development of hatred towards people who support parties one dislikes.",
  "desired_direction": "decrease",
  "survey_item": {
    "question": "I believe that people who support political parties I dislike are a threat to the country.",
    "response_options": [
      { "label": "Strongly disagree", "score": 1 },
      { "label": "Disagree", "score": 2 },
      { "label": "Neither agree nor disagree", "score": 3 },
      { "label": "Agree", "score": 4 },
      { "label": "Strongly agree", "score": 5 }
    ]
  }
}
```
`desired_direction` (`"increase"` or `"decrease"`) is not used by this workflow; it is passed on in
step 1's `result.json` for other workflows.

`inputs/step2_mechanism.json`
```json
{ "mechanism": "Citizens take cues from party leaders. Seeing leaders from both sides treat each other warmly signals that the out-party is acceptable, works like vicarious intergroup contact, and shifts the norm toward warmth." }
```

Step 3 needs no input.

## Running

From the project folder:

```
Rscript run_workflow.R          # all steps
Rscript run_workflow.R 3        # one step (earlier steps' output must exist)
```

## Outputs

Each step writes to `output/stepN_*/` (git-ignored; regenerate by running the workflow):

| File | What it is |
|---|---|
| `report.md` | The readable review |
| `generated.json` | What the language model generated from your inputs. Readable and editable: it is reused until the inputs change; delete it to regenerate |
| `result.json` | Inputs + generated content; the next step reads this |
| `all_papers.csv` / `coded_studies.csv`, `candidates.csv` | All papers found, with scores and tags (step 3: the model's coding of each study) |
| `key_papers.bib` | BibTeX for the papers in the report |
| `coded_papers.json`, `synthesis.json` | Step 3 only: the model's coding (cached per study) and its discussion |
| `search_meta.json` | Step 3 only: records the searches behind `candidates.csv`; delete it to search again |

Step 3 with ~150 candidates takes about 35 minutes on `glm-5.3` the first time. After that it reuses
its searches and codings: a re-run with unchanged inputs takes seconds. If the coding instructions
change (`CODING_VERSION` in `R/step3_link.R`), only relevant studies whose labels fail the consistency
checks are re-coded. Changing the step 1 or 2 inputs re-codes everything.

## Code

| File | Role |
|---|---|
| `run_workflow.R` | Runs the steps in order |
| `R/step1_concept.R`, `R/step2_predictor.R`, `R/step3_link.R` | The steps |
| `R/semantic_scholar_lit_review.R` | Semantic Scholar client (rate limits, retries) and review helpers |
| `R/llm.R` | Language-model client (OpenAI-compatible or Claude), JSON-schema output, caching |
| `check_setup.R` | Checks both API keys |
| `test_key.py` | Checks the Semantic Scholar key only |
| `.key.example`, `.env.example`, `.anthropic_key.example` | Example credential files (placeholders) |

## Caveats

Similarity scores are word overlap, not meaning. Step 3 codes studies from titles, abstracts and short
full-text passages, not full texts; its report lists codings whose labels disagree with the model's own
text ("Coding checks"). Semantic Scholar covers books and non-English work poorly. Verify claims against
the papers before relying on them.
