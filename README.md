# Literature-review workflow (Semantic Scholar, OpenAlex, CORE + a language model)

Seven steps that review the literature for a research idea. The outcome and the predictor each go the same way:
explore the topic broadly, pin the concept down at the level of the individual person, then code the studies.

1. **Outcome topic** — the literature on the outcome you want to move, broadly: key works, theory, qualitative work, levels.
2. **Outcome concept** — the concept in an individual person: what counts, what does not, how it is measured.
3. **Explanations** — what explains the concept.
4. **Predictor topic** — the literature on the predictor in your mechanism, broadly.
5. **Predictor concept** — the predictor in an individual person, and which forms are only variants.
6. **Effects** — what the predictor affects.
7. **Link** — studies of the predictor's effect on the concept: direct tests, adjacent relationships,
   causal and experimental evidence, and how their conceptualizations and designs differ from yours.

Semantic Scholar does the searching. A language model generates search terms from your plain-language
inputs, reads and codes the studies, and writes the maps and discussions. `WORKFLOW.md` explains each step in plain words.

## Versions

| Version | What it is | Example runs made with it |
|---|---|---|
| 0.6.3 (tag `v0.6.3`) | Fixes from running the phoneless-schools example, a topic with almost no literature, on one model. A research lead whose every finding is on a variant of the predictor says so. A start of some of the steps (step 7 again, say) keeps in `run_status.json` what earlier starts recorded for the other steps; before, the file then showed only the last start. In the memory: the overview no longer says a discussion "was not written" when no study qualified, so there was nothing to discuss; the thin-evidence gap counts studies with a result, as the evidence table does; counts of one are worded as one. All three tiers ended every step with one start and a report on 7 or 8 explanatory studies and no direct test. The slow run of the 0.6.2 example was started again with this version (44 minutes; its zip was replaced): the 12 requests it had left without an answer got one, and the server's rate limit was met, waited for and cost nothing. Tested with the offline and toy tests and a recording of steps 1-3 (no request changed) | `examples/example_runs_2026-12-21_phoneless_schools_deepseek_v0.6.3.zip`: fast 16 min, middle 47 min, slow 57 min |
| 0.6.2 (tag `v0.6.2`) | Fixes from running the racial prejudice example on one model (DeepSeek 4.1) with no fallback. A request whose reasoning runs in circles is ended and asked once more (before, each waited the full 15 minutes, and a fast run lost its step 3 discussion, its step 4 map and a round of the codebook to them). Embeddings are saved per run, so a run started again groups the predictors as before. A rate limit that the server wraps in another status is waited for, and the run then starts its requests far enough apart for the limit the server names. In the memory: among the research leads, indirect paths with a direction on both halves come first; the model's proposals are spread over the kinds of lead; the "no causal test" gap counts studies as the evidence table does; a discussion or grouping that was not written says so. Tested with the offline and toy tests and a recording of steps 1-3 (no request changed) | `examples/example_runs_2026-12-21_racial_prejudice_deepseek_v0.6.2.zip`: fast 1 h 13 min, middle 2 h 17 min, slow 3 h 33 min |
| 0.6.1 (tag `v0.6.1`) | The memory now serves three uses: an overview (`overview.md`, a map of the concepts, an evidence table), the gaps (`gaps.md`: the link itself, untested paths, possible mediators, opposite findings, no causal test, one country, thin evidence) and research leads (`ideas.md`: one lead per gap worth a study, built by rule, with a short proposal by the model whose citations are checked). Every wiki page carries tags from a fixed list (`tags.md`). Step 1 no longer dreams: the grouping of research traditions is part of the memory, not a checked proposal. New dream at step 7: possible mediators. A review of the whole code fixed 36 defects, among them: the direction of each sorted predictor is now checked in a request of its own (a slow run had none of 1,106 marked as reversed); an unusable model answer is no longer saved and reused; step 7 no longer codes again the studies step 3 read as not about the concept; a run in which no paper names the concept no longer stops in step 3; a failed full-text or OpenAlex request is tried again in a later run. The coding instructions of steps 3 and 6 lost their topic words, so earlier codings are made again. Tested with the offline and toy tests and a recording of steps 1-3 | none; see 0.6.0 |
| 0.6.0 (tag `v0.6.0`) | Dreams: after steps 1, 3, 4, 6 and 7 the model looks over the run's memory and proposes (groups of traditions, moderators of opposite findings, explanations of step 3 that are the predictor under another name, a reading list of further studies, effects that are explanations of the outcome, indirect paths); a proposal counts only when a check by code accepts it (the same answer twice, blind; a yes/no question answered per study without its result that separates the directions; the usual term and coding checks). `LIT_DREAM=0` turns them off. Tested with the offline and toy tests, a 10-study trial and three full runs | `example_runs_2026-12-20_polarization_memory_dreams_v0.6.0.zip`: three fresh, independent runs (fast, middle, slow) |
| 0.5.0 (tag `v0.5.0`) | A memory for each run (`memory/` in the output folder): records of every paper, reading, finding and concept, built by code from what the steps save; a wiki of linked pages (one per concept and per paper read on the subject; Obsidian opens it); rule-based flags (opposite findings, thin evidence, readings that disagree, direct tests read only as abstracts) listed in step 7's report; short summaries of the most studied explanations and effects, whose citations are checked. Changes no search, coding or earlier request. `Rscript run_workflow.R memory` builds it for a saved run. Tested with the offline and toy tests and on the saved 0.4.0 runs | none; see 0.4.0 |
| 0.4.2 (tag `v0.4.2`) | Tiers are independent runs: a tier is a choice of cost and waiting time, not a stage. An output folder belongs to one tier; a run in another tier is refused there, and so is `LIT_SHARE` from another tier's run (before, a later tier in the same folder kept the earlier tier's choice of studies, its scope and its readings). Tested with the offline and toy tests only | none; see 0.4.0 (its middle and fast runs took names, searches and scope from the slow run) |
| 0.4.1 (tag `v0.4.1`) | Tags only rank and mark: a work found by OpenAlex's tags alone is no longer added (in 0.4.0 four in five were off the subject), while works found by meaning still are. Datasets, replication files, registrations and pre-analysis plans are not coded. OpenAlex's keywords are offered as predictor phrases only when the model's phrases find too few papers, and then only added. Checked with the offline and toy tests only, no new example runs | (none; see 0.4.0) |
| 0.4.0 (tag `v0.4.0`) | OpenAlex tags and meaning search in every step: a language model writes titles of papers that could exist (on the outcome and the predictor, each broadly and for individual persons, and on the relationship), OpenAlex tags them with its keywords and topics, and the tags and titles find papers that use none of the search names. The keywords are also offered as search names, which the existing checks accept or drop. All limits are a fifth higher, and when a tier cannot code everything the most important studies come first (found two ways, close to the definition, cited often per year) | `example_runs_2026-12-20_polarization_tags_v0.4.0.zip` |
| 0.3.6 (tag `v0.3.6`) | Model endpoints are used in the configured order and change by themselves: an endpoint that stops, runs out of plan or slows down is set aside for a growing pause, the next one takes over, and it is taken back after one good answer (`run_status.json` lists what each did). Studies a model leaves out of its answer are asked again in smaller requests, up to six rounds | `examples/example_runs_2026-12-19_polarization_seven_steps_v0.3.6.zip` |
| 0.3.5 (tag `v0.3.5`) | Step 7's report names the models over all starts of the step, not only the last one | `examples/example_runs_2026-12-19_racial_prejudice_seven_steps_v0.3.5.zip` |
| 0.3.4 (tag `v0.3.4`) | Step 4 reads the predictor's literature in any field for its map (one more search for theoretical, qualitative and review work, as in step 1); step 7's discussion is asked again with fewer studies when no model takes the full prompt, and no longer stops the run; an endpoint whose plan is used up is set aside for 10 minutes | none yet |
| 0.3.3 (tag `v0.3.3`) | Seven steps: the first step of each side is split into a broad topic step (a map of the field from a reading of theoretical, qualitative and quantitative papers) and a concept step (the concept at the level of the individual person, with what counts, what does not and the variants; added to the coding instructions). Fast codes up to 500 studies, middle up to 2,000. Scripts and tests renamed; input files are `inputs/outcome.json` and `inputs/mechanism.json`; output folders `outcome/`, `predictor/`, `link/` (old ones are renamed on the next run) | none yet |
| 0.3.2 (tag `v0.3.2`) | `result.json` names the steps with the new numbers (`"1-2"`, `"3-4"`, `"5"`); in steps 3-4, `n_full_texts` counts the full texts read (as in steps 1-2) and `n_coded_fulltext` the studies coded again from full text | none (same results as 0.3.1) |
| 0.3.1 (tag `v0.3.1`) | Scripts, input files and output folders renamed to the five steps (old output folders are renamed on the next run); `LIT_SHARE` to give runs in separate folders the same search terms; the opposite of the predictor is no longer padded with variants; a second attempt at the codebook and a time budget for step 5 in the fast tier | `examples/example_runs_2026-12-18_racial_prejudice_v0.3.1.zip` |
| 0.3 (tag `v0.3`) | Five named steps (concept, explanations, predictor, effects, link); input templates; a check that the survey item runs the same way as the concept; runs that need nobody watching | none yet |
| 0.2 (tag `v0.2`) | Three steps; the predictor step also codes studies with the language model; search names and terms checked against what they find | `examples/example_runs_2026-12-18_fresh.zip`, `examples/example_runs_2026-12-18_phoneless_schools.zip` |
| 0.1 (tag `v0.1`) | Three steps in three tiers; the predictor step tags studies by keyword rules only | `examples/example_runs_2026-12-17.zip` |

The examples of versions before 0.3.3 use older numberings. Those of 0.1 and 0.2 have three steps: their step 1 is now steps 1-3, their step 2 is steps 4-6, their step 3 is step 7. That of 0.3.1 has five: its steps 1-2 are now steps 1-3 (without the map and the scope), its steps 3-4 are steps 4-6, its step 5 is step 7.

## Setup

Requirements: R with the packages `httr`, `jsonlite`, `dplyr`, `purrr`, `tibble`, `tidyr`, `pdftools`,
`xml2`, `Matrix` (Linux or macOS: model requests run in parallel with forked processes).

```r
install.packages(c("httr", "jsonlite", "dplyr", "purrr", "tibble", "tidyr", "pdftools", "xml2", "Matrix"))
```

### API keys

You need two keys: one for **Semantic Scholar** (the searches) and one for a **language model**
(search terms, coding of studies, discussion). Two more are optional but recommended: **OpenAlex**
(reference lists, extra search, full-text locations) and **CORE** (full texts). Each goes in its own
file in the project folder. Example files with placeholder values are included; copy them and put in
your own keys:

```
cp .key.example .key                    # Semantic Scholar (required)
cp .env.example .env                    # language model (required)
cp .openalex_key.example .openalex_key  # OpenAlex (optional)
cp .core_key.example .core_key          # CORE (optional)
```

The real files (`.key`, `.env`, `.anthropic_key`, `.openalex_key`, `.core_key`) are git-ignored and
never printed by the code.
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

**3. OpenAlex — `.openalex_key`** (optional)

- Free key: <https://openalex.org/settings/api>. It gives its own budget of $1 a day; a full steps 1-3
  uses well under $0.10.
- Used for reference lists (OpenAlex has them for most papers whose publishers withhold them from
  Semantic Scholar), a search that adds books, chapters and non-English work, and the locations of
  open-access copies. Without a key, OpenAlex shares a small free daily budget with everyone on your IP
  address; when that runs out, the workflow carries on with Semantic Scholar only.

**4. CORE — `.core_key`** (optional)

- Free key: <https://core.ac.uk/services/api>.
- CORE returns the full text of open-access papers it aggregates from repositories, without
  downloading PDFs. Steps 1-3 use it first when reading full texts for future research directions.
  Without a key, CORE is skipped and full texts come from open-access PDFs and Europe PMC only.

### Check the setup

```
Rscript check_setup.R
```

checks the keys without printing them: that Semantic Scholar accepts your key, that the language
model endpoint answers, offers your model, and returns JSON-schema output, and that OpenAlex and CORE
accept their keys (a missing optional key is a note, not a failure).
(`python3 test_key.py` checks only the Semantic Scholar key.)

### Using the APIs considerately

The workflow uses shared services, and research model servers in particular are shared
by many users. Its defaults:

- **Language model: 3 requests at a time** (`parallel=` in `.env`, or `LLM_PARALLEL`). Raise it
  only for a provider with capacity reserved for you. On a shared server, the server's total
  output speed is the limit: more parallel requests make each one slower, and above some point
  they all time out.
- **Streaming**: answers arrive as they are generated, so slow requests are not cut off by proxies,
  and stopping a run closes its connections so the server stops generating. A request is given up
  when no data arrives for 3 minutes (`LLM_STALL`, seconds), or when it takes longer than 15 minutes in
  total (`LLM_TIMEOUT`); one that is too slow goes to the next endpoint instead of being repeated.
- **Little model reasoning**: every request asks for low reasoning effort (`LLM_EFFORT`: `low`, `medium`,
  `high`, or `auto` to let each task choose). Without it, reasoning models spent over 9 minutes on a sorting
  task that takes 39 seconds. Some models ignore the setting and stay slow. The one exception is writing
  the codebook (1-4 requests per concept), which always gets high effort: with less, almost half of 495
  predictors fitted no explanation.
- **Reasoning that does not end**: a reasoning model sometimes thinks in circles and never answers. The
  workflow reads the reasoning as it arrives and gives the request up when it repeats itself or passes
  300,000 characters (`LLM_MAX_THINK`), then asks once more with some randomness (temperature 0.7), which
  usually breaks the circle. Before 0.6.2 each such request waited the full 15 minutes: on DeepSeek alone,
  sorting the predictors and writing the discussion in step 3 of a fast run took 82 minutes without this
  and 22 minutes with it (nine such requests, all answered on the second try).
- **Embeddings are saved per run** (`embeddings/` in the output folder): the embedding server does not
  return exactly the same numbers twice, which was enough to group the predictors differently when a
  run was started again, so the codebook and every sorting were asked again. A repeated call now reads
  the saved numbers (`LIT_EMBED_CACHE=0` turns this off).
- **A rate limit in disguise**: GenAI4Science allows 40 requests a minute and reports the limit as HTTP 400
  with the text of a 429. The workflow reads any such answer as a busy server: it waits the seconds the
  server names (at least 5) and asks again; up to 6 such waits do not count as retries. From then on the
  run starts its requests far enough apart for the limit named (40 a minute: 1.65 s apart;
  `LLM_GAP=<seconds>` sets the pause from the start). Before 0.6.2 these answers counted as bad requests:
  a slow run lost 11 full-text readings to them.
- **Back off together**: when the server is overloaded (HTTP 429/5xx) or a request stalls, all
  requests of the run pause for the server's Retry-After, or 10 s, then 20 s; at most 2 retries.
  An invalid answer is asked again once, at once.
- **At most 2 calls per second to any service** (language model, OpenAlex, CORE, Europe PMC, PDF
  downloads), counted across all parallel requests of a run; Semantic Scholar about 1 per second,
  the limit for its keys. Open-access PDFs: at most 4 downloads in progress. All retry after the
  server's Retry-After, or after a short, growing pause.
- Do not stop and restart runs to change settings: everything is cached (searches, codings, full
  texts), so let a run finish and change settings for the next one.
- Another endpoint for one run, without editing `.env`:
  `LLM_LINK=https://host/v1 LLM_KEY_FILE=.other_key LLM_MODEL=name Rscript run_workflow.R 1`.
  For models whose server ignores or breaks the JSON-schema format (some vLLM Gemma builds,
  MiniMax), add `LLM_JSON_MODE=prompt`: the schema is then given in the prompt.

### Resilience: fallback endpoints, resuming, offline test

- **Fallback endpoints (optional).** Copy `llm_endpoints.example.json` to `llm_endpoints.json` (git-ignored)
  and list other OpenAI-compatible endpoints in the order you want them used, each with the file holding its key
  (add that file to `.gitignore`). The `.env` model comes first unless `"order"` says otherwise. `Rscript check_setup.R`
  sends one tiny request to each and says which answer. The same file can name an embedding endpoint for grouping predictors.
- **The run moves down the list and comes back up.** It keeps a short record of what each endpoint did lately:
  - An endpoint that fails twice in a row (busy, error, no complete answer in time) is set aside for 2 minutes;
    each further time the pause doubles, up to 30 minutes.
  - One whose plan or balance is used up is set aside for 10 minutes, doubling up to an hour. One that refuses the
    key or does not offer the model is set aside for a day.
  - One that slows down is set aside too: under 15 characters of answer a second over its last answers
    (`LLM_MIN_SPEED`), or under a fifth of its own best speed in this run (`LLM_SLOW_FACTOR`) while also under
    60 characters a second.
  - While an endpoint is set aside, requests go to the next one. When the pause is over the next request tries it
    again; a good, fast answer puts it back in its place, otherwise it is set aside for longer.
  - A request too long for an endpoint with a small context goes on down the list without counting against it.
  The log says each time an endpoint is set aside or back, the reports name the models that answered, and
  `run_status.json` lists per endpoint how many requests it answered and failed and how fast it was.
  Step 7's discussion covers up to 200 studies; if no endpoint takes a prompt that long, it is asked
  again with the 100 and then the 50 closest studies, and the report says how many it covers.
- **Grouping predictors** uses a codebook the model writes for your concept (`R/codebook.R`): families of
  explanation, and within them specific explanations with definitions. Rules reject vague names and names that
  restate the concept. The model then sorts every predictor by definition; a predictor may fit none. If many fit
  none, the missing explanations are added, in up to five rounds. A second sorting of a sample shows how clear the definitions are, and
  unclear explanations are redefined or dropped. If no codebook can be made, predictors are grouped by text
  similarity alone and the next run tries again.
- **Nothing is lost when a run stops**: searches, codings, the codebook and sortings, full texts and write-ups are each saved
  as soon as they are made, and a rerun continues from there. If the discussion or the themes cannot be written,
  the report says so and the rest is kept; a rerun retries them.
- **Offline test**: `Rscript tests/test_offline.R` checks the code in seconds without any server or model
  (mock answers, `LLM_MOCK=1`; no network, `OFFLINE=1`), including a complete fast-tier steps 1-3 on 15 studies
  in a temporary folder. Run it after changing the code, before a real run.

## Inputs

You write only the files in `inputs/`. Templates with instructions are in `inputs/templates/`.

**Everything must run the same way:** a higher score on the survey item means MORE of the concept as you named it,
and `desired_direction` is about the concept as named. If your questionnaire scores it the other way, reverse the
scores, not the wording. Step 2 checks this with the language model; when the item runs against the concept it turns
the scores round for the run, says so in the report and writes `aligned_input.json`. The older file names
(`step1_concept.json`, `step3_mechanism.json`) still work when the new ones are absent.

`inputs/outcome.json`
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
steps 1-3's `result.json` for other workflows.

`inputs/mechanism.json`
```json
{ "mechanism": "Citizens take cues from party leaders. Seeing leaders from both sides treat each other warmly signals that the out-party is acceptable, works like vicarious intergroup contact, and shifts the norm toward warmth." }
```

Step 7 needs no input.

**A second topic next to the first:** keep its two input files in their own folder and give it its own output
folder, so nothing of the first topic is moved or overwritten:

```
LIT_INPUT=inputs/phoneless_schools/outcome.json LIT_INPUT2=inputs/phoneless_schools/mechanism.json \
  LIT_OUTPUT=output/phoneless/slow Rscript run_workflow.R --tier slow
```

## Running

From the project folder:

```
Rscript run_workflow.R          # all steps
Rscript run_workflow.R 4 5 6    # some steps (earlier steps' output must exist)
Rscript run_workflow.R outcome-topic outcome-concept explanations predictor-topic predictor-concept effects link --tier slow     # steps by name
```

| Step | Question |
|---|---|
| 1 OUTCOME TOPIC | How does the literature understand the concept: key works, theory, qualitative work, levels? |
| 2 OUTCOME CONCEPT | What is the concept in an individual person: scope, definition, measurement? |
| 3 EXPLANATIONS | What explains the concept? (coded by the language model) |
| 4 PREDICTOR TOPIC | How does the literature understand the predictor in your mechanism? |
| 5 PREDICTOR CONCEPT | What is the predictor in an individual person, and which forms are variants? |
| 6 EFFECTS | What does the predictor affect? (coded by the language model) |
| 7 LINK | Has anyone tested the predictor's effect on the concept? |

A later step of a side uses the saved work of the earlier ones; asked for alone, it repeats them from what they saved.
Steps 1-3 write to `output/outcome/`, steps 4-6 to `output/predictor/`, step 7 to `output/link/`.
Outputs of earlier versions (`step1_concept` or `steps12_concept`, and so on) are renamed on the next run; their codings are
made again, because the coding instructions now carry the scope of steps 2 and 5.

A tier is a choice of how much to spend and how long to wait, so choose one. Runs in different tiers are independent:
each needs its own output folder (`LIT_OUTPUT`) and takes nothing from another tier's run. Since 0.4.2 the workflow refuses a
folder that holds a run in another tier. Within one tier, a small trial can hand its work to the full run: start the full
run with `LIT_SHARE=<the trial's output folder>` and it takes over the names, terms, saved searches and the scope of
steps 2 and 5 (never readings or codings). `LIT_SHARE` from a run in another tier is refused too.

A run needs nobody watching. A step that fails (a search service or the model server down for a while) is started
again, up to three times (`STEP_TRIES`), and continues where it stopped. `run_status.json` in the output folder lists
each step with its starts, minutes and last error; a later start of only some steps keeps the record of the others. Thin literatures end in a report that says so, not in an error.

## Outputs

Complete example runs of all three tiers are in [`examples/`](examples/README.md) (password-protected, for colleagues).

Each side writes to its folder in `output/` (git-ignored; regenerate by running the workflow):

| File | What it is |
|---|---|
| `report.md` | The readable review |
| `generated.json` | What the language model generated from your inputs. Readable and editable: it is reused until the inputs change; delete it to regenerate |
| `result.json` | Inputs + generated content; the next step reads this |
| `topic_coded.json`, `topic_map.json`, `topic_papers.csv` | Steps 1 and 4: the model's reading of each sampled paper (approach, level, how it understands the subject), the map it wrote from them, and the papers with their keys |
| `concept_focus.json` | Steps 2 and 5: the concept or predictor at the level of the individual person, what counts, what does not, the variants. Editable like `generated.json` |
| `all_papers.csv` / `coded_studies.csv`, `candidates.csv` | All papers found, with scores and tags (step 7: the model's coding of each study) |
| `key_papers.bib` | BibTeX for the papers in the report |
| `coded_papers.json`, `synthesis.json` | Step 7 only: the model's coding (cached per study) and its discussion |
| `search_meta.json` | Step 7 only: records the searches behind `searches.csv`; delete it to search again |

Steps 1 to 3 share one folder and one report. Step 1 (OUTCOME TOPIC; report sections 1-10) explores the literature
broadly: a map of the field written by the model from its reading of a sample (a quarter each of reviews, theoretical,
qualitative and other papers), the theoretical and qualitative papers read, most-cited and foundational works, reviews,
recent work, works found only in OpenAlex. Step 2 (OUTCOME CONCEPT; sections 11-14) states the concept at the level of
the individual person and lists the papers closest to your definition, the measurement literature and the same idea under
other names. Step 3 (EXPLANATIONS; sections 15-21) asks what explains the concept. The language model codes studies that
name the concept (how many depends on the tier)
for the predictors it tests, where the concept is the outcome or a link in a causal chain (not what
it predicts), as causal or correlational evidence with a direction. The predictors are sorted
into explanations, and each explanation's evidence is judged by rule as confident, mixed or mostly null. The
model also reads the closing sections of the open-access full texts (CORE, open-access PDFs, Europe
PMC; full-text passages otherwise) for the future research the authors suggest. Step 3's files in
`output/outcome/`:

| File | What it is |
|---|---|
| `explanations_coded.json` | The model's coding of each study, with the model that made it (cached per study) |
| `explanations_coded_fulltext.json` | Slow tier: the coding made from the full text |
| `predictor_clusters.json` | The codebook (families, explanations, definitions, agreement) and where each predictor was sorted (editable) |
| `explanation_findings.csv`, `explanation_clusters.csv` | One row per study x predictor; one row per explanation with counts and verdicts |
| `future_directions.json` | Future directions and limitations per study, with their source |
| `explanations_synthesis.json`, `directions_themes.json` | The model's discussion and the themes of the future directions |

Steps 4 to 6 do the same for the predictor. Step 4 (PREDICTOR TOPIC; sections 1-9) maps the literature on the
predictor, its opposite and the mechanism in the same way as step 1. Step 5 (PREDICTOR CONCEPT; sections 10-15) states
the predictor at the level of the individual person, names its variants, and lists the closest studies, experiments and
null findings, tagged by keyword rules. Step 6 (EFFECTS; sections 16-22) asks what the predictor affects:
the language model codes the studies that mention the predictor or its opposite, sorts the outcomes and judges the
evidence for each by the same rules as step 3. Results are counted as the effect of *more of the predictor*: those for its
opposite, and for reversed outcomes (distrust under trust), are turned round, and the tables show where. Its
files in `output/predictor/`:

| File | What it is |
|---|---|
| `effects_coded.json`, `effects_coded_fulltext.json` | The model's coding of each study; slow tier: made from the full text |
| `outcome_clusters.json` | The codebook of outcomes and where each measured outcome was sorted (editable) |
| `effect_findings.csv`, `outcome_clusters.csv` | One row per study x effect; one row per outcome with counts and verdicts |
| `future_directions.json`, `effects_synthesis.json`, `directions_themes.json` | As in steps 1-3 |

Full texts are cached in `output/fulltext/`. The slow tier codes every study (2,000 or
more for a broad concept), so a first run takes hours; it saves after every round, so an interrupted run continues
where it stopped. Model requests run in parallel: 3 at a time by default (see "Using the APIs
considerately").

**Tiers** (`--tier`): the searches are made the same way in every tier, and each tier's run is independent of the others (its own folder, nothing reused). The table holds for both sides.
Step 6 often finds fewer than 600 studies to code; its tiers then differ only in the text read. Step 7's are below.

| Tier | Steps 1 and 4: papers read for the map | Steps 3 and 6: studies coded | Text used |
|---|---|---|---|
| `fast` (default) | at most 120 | at most 600 | abstracts; stops starting requests after 30 minutes (`FAST_BUDGET_MIN`) |
| `middle` | at most 360 | at most 2,400 | abstracts; future directions from full texts the databases return (CORE, Europe PMC) and passages |
| `slow` | at most 720 | all | also downloads open-access PDFs, and codes the studies that explain the concept (step 6: that test an effect) again from their full texts, one per request |

When there are more studies than the limit, fixed shares are coded: 1/7 reviews, 3/7 experiments, 3/7
other (mostly observational) studies, the most cited of each first. The mix of designs in the report
therefore describes the selection, not the field.

**Studies found without a name (since 0.4.0).** The name searches only find papers that contain an exact phrase.
So a language model also writes six titles of papers that could exist for each of five frames (the outcome
broadly, the outcome in individual persons, the predictor broadly, the predictor in individual persons, and the
relationship between them). OpenAlex tags each title with its keywords and topics, and the tags several titles
share are kept (`tags.json` in each folder, editable). They are used three ways:

- **Names:** the keywords and their alternative names are put to the same checks as the model's own names
  (against the titles and counts they find). Only when names are newly generated; for the predictor only when
  the model's phrases find too few papers, and then added after them (since 0.4.1).
- **Tags:** works that carry a kept keyword inside a kept topic, the most cited first. Since 0.4.1 these only
  mark the papers other searches found, which then rank higher; a work found by tags alone is not added (in the
  0.4.0 polarization runs four in five of them were not about the subject).
- **Meaning:** the 50 works closest in meaning to each made-up title (OpenAlex's semantic search). These are added.

The papers found by meaning join the maps (steps 1 and 4) and step 7's candidates. Datasets, replication files,
registrations and pre-analysis plans are never coded (since 0.4.1). In steps 3 and 6 the most important of those
that use no name are coded too: up to a sixth of the tier's limit (in step 3's slow tier a fifth of the named
studies; in step 6 up to 72 / 150 / 300 with those the definition search found). They are marked ‡ in the tables and
`tags` or `meaning` under `found_by` in the files. When a tier cannot code everything, the most important come
first within each share: found by a name and also by tags or meaning, close to the definition, and cited often
per year. Tagging costs $0.01 a title (about $0.30 for a new topic; a free OpenAlex key has $1 a day) and is
shared between tiers by `LIT_SHARE`. Without an OpenAlex key, or with `LIT_TAGS=0`, the steps run on the name
searches alone.

**Checks.** Preprints, corrections and repeated records of one study are merged, so it counts once. Each
coding is checked (`R/studies.R`): usable predictor names, allowed values, no "null" where the text
reports no result, no causal evidence from observational designs. Codings that fail are asked again
once, then corrected or dropped. The checks cannot tell whether a finding is attached to the right
predictor: verify key claims against the papers. The report names the model behind the codings.

**Search terms.** When the model first writes the search terms, they are checked against Semantic Scholar's counts:
shorter forms of the concept's names that many papers use are offered to the model again, and steps 4-6 look at the
titles each phrase finds, drops phrases that find other topics, and asks for more usual ones when few papers are left. Look at the names in steps 1-3's report anyway: a missing usual name
means a missing literature. You can add names or terms in `generated.json`.

**A new concept** in `inputs/outcome.json` moves the previous concept's steps 1-3 results to
`output/archive/`, and a new mechanism does the same for steps 4-6. Step 7 is not archived.

**Step 7's tiers:**

| Tier | Candidates | Text used |
|---|---|---|
| `fast` (default) | at most 180, 120 of them from steps 1-3 | abstracts and full-text passages |
| `middle` | at most 600, 420 of them from steps 1-3 | relevant studies also in full texts the databases return, shortened to 8,000 characters |
| `slow` | all | also open-access PDFs, up to 40,000 characters, one study per request |

In every tier at most 100 candidates are studies steps 1-3 found but has not coded, so run steps 1-3 in the same tier
first. The full-text round is saved apart (`compared_papers_fulltext.json`, `coded_papers_fulltext.json`). Studies read in full text are marked † in the report. The
discussion covers at most the 200 closest studies.

Step 7 caches its searches, comparisons and codings: a re-run with
unchanged inputs takes seconds. If the coding instructions change (`CODING_VERSION` in
`R/step7_link.R`), only relevant studies whose labels fail the consistency checks are re-coded.
Changing the steps 1-3 or 2 inputs re-codes everything.

**The run's memory** (`memory/`, since 0.5.0). After steps 1-3, 4-6 and 7 the code gathers what the steps saved
into one place for this run, and nothing in it changes a search or a coding:

| File | What it holds |
|---|---|
| `memory/wiki/index.md` | Start here: every concept and every paper read on the subject, with links. Open `memory/wiki/` in Obsidian to browse it as a graph |
| `memory/wiki/overview.md`, `map.md`, `evidence.md` | **Overview** (since 0.6.1): the run on one page with what moves the outcome by causal studies; the concepts and their links as a diagram; every explanation and effect in one table (studies, causal studies, years, countries, verdict) |
| `memory/wiki/gaps.md` | **Gaps** (since 0.6.1), found by rule: what is missing on the link itself, indirect paths no study tested in one piece, possible mediators, opposite findings, no causal test, studied in one country, thin evidence, findings without a place, and what the authors themselves call for (`memory/records/gaps.csv`) |
| `memory/wiki/ideas.md` | **Research leads** (since 0.6.1): one per gap worth a study, with what is known, what is missing, a design, the studies to start from, and for 5 / 12 / 30 of them by tier (the first of every kind of lead, then the second, and so on) a proposal of at most 120 words by the model (it may cite only the lead's studies; an answer that cites others is dropped). A lead is a starting point, not a finding (`memory/records/ideas.json`) |
| `memory/wiki/tags.md` | The tags every page carries, with counts: kind of concept, family, verdict, causal evidence or not, gaps, leads, design, country, how the paper was read and found, tradition. Obsidian filters by them |
| `memory/wiki/concepts/*.md` | The outcome, the predictor, each explanation (step 3) and each group of effects (step 6): definition, evidence, verdict, the findings with links to the papers, flags, and for the most studied a short summary by the model (every key it cites is checked: 10 / 30 / all concepts by tier) |
| `memory/wiki/papers/*.md` | One paper: how it was found, each step's reading (abstract and full text), its findings, the authors' future directions |
| `memory/wiki/contradictions.md`, `reading_list.md` | Flags found by rules: opposite findings on one link, two readings of a paper that disagree, an experiment in one step and an observational study in another; links resting on one or two papers, confident verdicts without a causal study, many findings without a place; direct tests read only as abstracts |
| `memory/records/*.csv`, `concepts.json` | The same as tables: papers, readings, claims (findings), links, flags |
| `memory/notes/` | Yours: the build never touches it, and the index lists what you put there |

`LIT_MEMORY=0` turns it off. `LIT_OUTPUT=<folder> Rscript run_workflow.R memory` builds it from a saved run without any
request (`--summaries` adds the summaries). Step 7's report lists the flags under "Open questions from the memory".

**Dreams** (since 0.6.0). After steps 3, 4, 6 and 7 the model looks over the memory of the run and proposes; a proposal counts only
when a check by code accepts it (`memory/dreams/`, and a table at the end of each report). Step 1 had a dream in 0.6.0 (groups of
research traditions); its check passed nearly every time, so since 0.6.1 the grouping is made with the memory and shown as a
grouping for orientation (`memory/traditions.json`, a table under step 1's map, tradition pages), not as a checked proposal:

| After | The model proposes | Accepted when | Used for |
|---|---|---|---|
| Step 3 | for an explanation with opposite findings, one yes/no question about the studies | answered for each study without its result, the yes and no sides (3 studies or more each) point different ways | step 3's discussion; `contradictions.md` |
| Step 4 | which of step 3's explanations are the predictor, a variant or its opposite | the same answer twice, blind | their wordings are tried as search phrases when the model's find under 100 papers; step 7 compares those studies first |
| Step 6 | a reading list: studies not selected that are closest to how the coded studies word the predictor (30 / 80 / 150) | the coder's own role | they are coded like any study, marked `dream` |
| Step 6 | moderators of mixed effects; effects that are the same variable as an explanation of step 3 | blind split; the same match twice, blind | step 6's discussion; step 7 |
| Step 7 | indirect paths: the predictor affects M (step 6) and M explains the outcome (step 3); moderators of opposite direct tests | both halves have a direction by the steps' rules (a confident verdict, or at least 3 studies one way that are twice the other side and half of all results); blind split | a report section and step 7's discussion; `gaps.md`, `ideas.md` |
| Step 7 | possible mediators (since 0.6.1): explanations of the outcome that no study of the predictor measured, with what more of the predictor would do to each | the same answer twice, blind | `gaps.md` and `ideas.md` only (a hypothesis, never evidence) |

`LIT_DREAM=0` turns them off; `LIT_DREAM=note` makes and checks them but nothing acts on them. They make a run less
repeatable (another run may accept other proposals); the saved proposals show why each was taken or not.

**How the steps divide the work.** Steps 1-3 collect and codes every study of the concept. Steps 4-6 review
the predictor's effects on any *other* outcome and leaves out studies naming the concept. Step 7 takes
the studies of the concept closest to the predictor from steps 1-3 and reuses steps 1-3's coding (finding,
direction, design); the model only compares them with your conceptualization (`compared_papers.json`).
Step 7 searches only for the predictor with adjacent outcomes and for full-text passages
(`searches.csv`). It reuses steps 4-6's coding of those studies in the same way, and codes only studies neither step has coded.

## Code

| File | Role |
|---|---|
| `run_workflow.R` | Runs the steps in order |
| `R/step1_outcome_topic.R`, `R/step4_predictor_topic.R`, `R/step7_link.R` | The three scripts the runner starts: steps 1-3, steps 4-6, step 7 |
| `R/step2_outcome_concept.R`, `R/step3_explanations.R` | Steps 2 and 3 (sourced by `R/step1_outcome_topic.R`) |
| `R/step5_predictor_concept.R`, `R/step6_effects.R` | Steps 5 and 6 (sourced by `R/step4_predictor_topic.R`) |
| `R/topic.R` | Shared by steps 1 and 4 (sample, reading, map) and by steps 2 and 5 (the scope at the level of the individual) |
| `R/coding.R` | Coding studies, sorting, verdicts, future directions and report tables, shared by steps 3 and 6 |
| `R/openalex.R`, `R/core.R`, `R/fulltext.R` | OpenAlex client; CORE client; open-access full texts (CORE, PDFs, Europe PMC) |
| `R/studies.R` | Choosing studies (duplicates, types, shares) and checking the model's codings |
| `R/cache.R` | Saved search results; moving old results to `output/archive/` |
| `R/codebook.R` | Sorts predictors into explanations, and outcomes into kinds, with a codebook the model writes and rules check |
| `R/clustering.R` | Text similarity of short labels (embeddings or TF-IDF) |
| `R/memory.R` | The run's memory: records, wiki pages, rule-based flags and checked summaries (since 0.5.0) |
| `R/leads.R` | The memory's tags, gaps, research leads, map and traditions (since 0.6.1) |
| `R/dream.R` | Dreams: proposals over the memory and the checks that accept them (since 0.6.0) |
| `tests/test_predictor_link.R` | Toy diagnostic for steps 4-7 (seconds): they run, and repeat nothing an earlier step does |
| `tests/test_offline.R` | Offline check of the code with mock model answers |
| `tests/record_outcome.R` | Records all of steps 1-3's requests and outputs on toy data, to compare two versions of the code |
| `llm_endpoints.example.json` | Example list of fallback model endpoints and an embedding endpoint |
| `R/semantic_scholar_lit_review.R` | Semantic Scholar client (rate limits, retries) and review helpers |
| `R/llm.R` | Language-model client (OpenAI-compatible or Claude), JSON-schema output, caching |
| `check_setup.R` | Checks the API keys |
| `test_key.py` | Checks the Semantic Scholar key only |
| `.key.example`, `.env.example`, `.anthropic_key.example`, `.openalex_key.example`, `.core_key.example` | Example credential files (placeholders) |

## Caveats

Similarity scores are closeness of meaning (embeddings) or, without an embedding endpoint, word overlap;
neither is a judgement of relevance. In the fast tier step 7 codes studies from titles, abstracts and short
full-text passages, not full texts; its report lists codings whose labels disagree with the model's own
text ("Coding checks"). Semantic Scholar covers books and non-English work poorly. Verify claims against
the papers before relying on them.
