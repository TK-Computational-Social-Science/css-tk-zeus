# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

An R literature-review workflow: Semantic Scholar (plus OpenAlex and CORE) finds papers, an
OpenAI-compatible language model generates search terms, codes studies and writes discussions.
README.md documents setup, keys, inputs and outputs for users, WORKFLOW.md explains the seven steps in
plain words; this file covers what you need to change the code.

## Commands

All scripts run from the project root (`run_workflow.R` and `tests/test_offline.R` `setwd` themselves).

```
Rscript run_workflow.R                    # steps 1-7
Rscript run_workflow.R 1 --tier fast      # one step (1-7 or outcome-topic outcome-concept explanations predictor-topic predictor-concept effects link); tiers: fast (default) | middle | slow
Rscript run_workflow.R memory             # rebuild the run's memory (LIT_OUTPUT) from saved results; --summaries asks the model
Rscript tests/test_offline.R              # offline check: unit checks + full fast-tier steps 1-3 with mock answers
Rscript tests/test_predictor_link.R              # toy diagnostic for steps 4-7 (seconds, made-up steps 1-3 data, stubbed services)
Rscript check_setup.R                     # checks every API key without printing it
```

- There is no build or lint step. After editing, at least parse every file:
  `Rscript -e 'for (f in c(list.files("R", full.names=TRUE), "run_workflow.R", "check_setup.R")) invisible(parse(f))'`
- Run `tests/test_offline.R` before any real run. It makes its own toy searches; nothing in `output/` is needed.
- After changing code steps 1-3 use, show which requests and files changed (a changed prompt re-codes
  everything, so only the intended ones may differ): `git archive <old commit> | tar -x -C <dir>`, put any text in `<dir>/.key`, then
  `Rscript tests/record_outcome.R <dir> <rec1>`, `Rscript tests/record_outcome.R . <rec2>`, `diff -r <rec1> <rec2>`.
- Small real test without touching `output/`: `LIT_OUTPUT=<scratch dir> EXPL_LIMIT=10 Rscript run_workflow.R 1 --tier middle`
  (copy `generated.json` and `search_cache/` into `<scratch dir>/outcome/` first to skip the searches).
- Useful env vars: `LLM_MOCK=1` (mock model answers), `OFFLINE=1` (no network), `LLM_PARALLEL`,
  `LLM_STALL`, `LLM_TIMEOUT`, `LLM_EFFORT` (default `low` for every request but the codebook, whose effort is the constant `BOOK_EFFORT` in `R/codebook.R`), `LLM_LINK`/`LLM_KEY_FILE`/`LLM_MODEL` (one-run endpoint override),
  `LLM_JSON_MODE=prompt` (for servers that break JSON-schema output: MiniMax, vLLM Gemma),
  `LLM_FALLBACKS=0`, `LLM_STREAM=0`, `LLM_MAX_THINK`, `LLM_GAP` (seconds between request starts to one server, default 0.5), `REFRESH_SEARCHES=1`, `FAST_BUDGET_MIN`, `LIT_INPUT` / `LIT_INPUT2` (another input file for steps 1-3 / steps 4-6; with `LIT_OUTPUT` they keep a second topic apart, e.g. `inputs/phoneless_schools/`). (`FAST_MAX_CODE`, 500, is a constant in `R/coding.R`.)

## Architecture

- **Seven steps, three script starts.** Each side goes topic -> concept -> coded studies. Outcome: 1 OUTCOME TOPIC =
  `R/step1_outcome_topic.R`, which `source()`s 2 OUTCOME CONCEPT = `R/step2_outcome_concept.R` and 3 EXPLANATIONS =
  `R/step3_explanations.R`; folder `outcome`. Predictor: 4 PREDICTOR TOPIC = `R/step4_predictor_topic.R`, which sources
  5 PREDICTOR CONCEPT = `R/step5_predictor_concept.R` and 6 EFFECTS = `R/step6_effects.R`; folder `predictor`. 7 LINK =
  `R/step7_link.R`, folder `link`. `run_workflow.R` starts each script once per side and sets `LIT_FOCUS` (0 = steps 2/5 not
  asked: the saved scope is used if there is one) and `LIT_CODED` (0 = skip the model-coded step 3/6 and reuse its last saved
  report part and result, `*_stage.rds`). Some variable names keep older numbers (`STEP1`, `s1`, `coded2`, `use2`, `max_step1`,
  `step1_key`, `STEP1_FIELDS`, `STEP2_FIELDS`): 1 there means the outcome side, 2 the predictor side. Old output folders are
  renamed by `run_workflow.R`; `LIT_SHARE=<folder of the same tier>` copies search names, terms, saved searches and the scope (never readings
  or codings) into a new output folder.
- **Topic and concept steps share `R/topic.R`.** Steps 1 and 4 call `explore_topic()`: a sample in fixed shares
  (`TOPIC_SHARES`: a quarter each of reviews, theoretical, qualitative, other; `TOPIC_MAX` 120 / 360 / 720 by tier), read by
  the model per paper (approach, level, understanding; both steps add one search for theoretical, qualitative and review work, `TOPIC_WORDS`, and step 4's is not limited to the outcome's field; cached in `topic_coded.json`, parts in `topic_parts/`), then a map
  (`topic_map.json`). Steps 2 and 5 call `narrow_subject()`: the subject as a property of individual persons, with includes,
  excludes and variants (`concept_focus.json`). Its `based_on` holds the inputs but not the map, so a richer map from a slower
  tier does not change the scope and with it every coding. The user's definition stays in charge: `focus_lines()` only adds
  the scope to the coding instructions of steps 3 and 6. Its prompts must work for any subject: no topic words.
- **Runs are unattended.** `run_workflow.R` starts a failed step again (`STEP_TRIES`, default 3, after `STEP_PAUSE` s) and writes
  `run_status.json` (steps, starts, minutes, last error) to the output folder; a start of some steps keeps the earlier record of the others (`run_started`). A step must end with a report even when it finds little:
  no paper naming the concept -> the papers closest to the definition (`no_core`); no qualifying study -> empty tables, no discussion request.
- **Direction check.** The outcome script asks the model whether a higher item score means more of the concept (`direction_check.json`); if less, it
  reverses the scores for the run (`aligned_input.json`, `result.json$direction_check`). `inputs/templates/` explains the rule to users. `desired_direction` is about the concept as named and is never flipped. A check that
  did not get through is repeated next run (`names_unchecked`, `terms_unchecked` in `generated.json`). Never edit `run_workflow.R` while it runs: Rscript reads it as it goes.
- **Steps chain through JSON files.** Each step reads only `inputs/*.json` and the previous step's
  `output/<outcome|predictor>/result.json`, and writes `report.md`, `result.json`, `generated.json`, CSVs and BibTeX.
  User inputs stay minimal; everything else is generated by the model and cached in `generated.json`
  (`generate_cached(path, based_on, ...)` in `R/llm.R` reuses it until `based_on` changes, so hand
  edits survive).
- **Steps 3 and 6 share one coding engine,** `R/coding.R` (select, code, full texts, sort, verdicts, directions, report
  tables); each gives it a `spec` with its prompt, schema, field names (`STEP1_FIELDS`, `STEP2_FIELDS`) and files. `source()` puts
  functions in the global environment, so pass everything as arguments. `R/codebook.R` takes its wording from a `frame`
  (`CAUSES` for steps 1-3, `OUTCOMES` for steps 4-6). Check any change to these against the recording of steps 1-3 (see Commands).
- **Report sections.** Outcome report: step 1 sections 1-10 (1-4 from `topic_report()`), step 2 sections 11-14, step 3
  sections 15-21 (stages E1-E6: search, code studies, sort predictors into explanations, rule-based verdicts, future
  directions by tier, synthesis). Predictor report: step 4 sections 1-9, step 5 sections 10-15 (keyword rules), step 6
  sections 16-22. The sourced scripts share the first script's variables (`OUT`, `TIER`, pool, names, `topic`, `focus`).
- **Effects are counted for MORE of the predictor.** Step 6 stores results as reported and flips them when exactly one
  holds: the opposite was tested or the outcome is reversed. `tested` is predictor, opposite or variant (a neighbouring
  form, marked in the tables, never flipped for that reason); step 5's list of variants is given to the coder.
- **Tiers are independent runs (since 0.4.2).** A tier is the user's choice of tokens and waiting time; a normal user runs one.
  Never design anything that passes information from one tier's run to another (caches, scope, memory, selection): the result of a
  tier must not depend on another tier having run. `run_workflow.R` refuses an output folder or a `LIT_SHARE` folder of another
  tier (`folder_tier()`); the toy tests source step scripts directly and still exercise the older mixed-tier code paths.
- **Tiers** apply to all steps: the searches are the same, steps 1 and 4 read 120 / 360 / 720 papers, and steps 3 and 6 code with the same limits. Studies are picked in fixed shares (`CODE_SHARES`: 1/7 reviews, 3/7
  experiments, 3/7 other), so never read the design mix as a fact about the field. Fast codes at most 600
  from abstracts; middle at most 2,400 and reads database full texts (CORE, Europe PMC,
  S2 snippets) several per request; slow codes all, adds PDFs, and recodes explanatory studies
  from full text (`explanations_coded_fulltext.json`, replaces the abstract coding). Caches belong to one tier's run (see the tier rule above).
  Step 7: 180 / 600 / all candidates (`max_code`, `max_step1`); middle and slow read the relevant ones again in full
  text, saved apart in `*_fulltext.json` with the characters read, (older code for mixed tiers in one folder; `run_workflow.R` no longer allows that). It reads steps 1-3's
  tier and full-text codings from `result.json` (`explanations$tier`, `files$coded_fulltext`).
- **Division of work:** steps 1-3 own every study naming the concept (search and coding). Steps 4-6 drop those
  studies; step 7 reads them from steps 1-3 (`all_papers.csv`, `search_cache/explanations.csv`,
  `explanations_coded.json`), reuses steps 1-3's coding and only asks the model to compare (`compared_papers.json`). Studies its own
  search finds that steps 4-6 have coded are reused the same way, in separate requests (`coded_before`, `use2`).
  Don't add concept searches or re-coding to steps 4-7; `tests/test_predictor_link.R` fails if they reappear.
- **Search terms are checked against counts**, only when newly generated (kept or hand-edited `generated.json` is left
  alone): steps 1-3 put shorter forms of the names that many papers use to the model again (`shorter_names()`), has every name judged by the
  titles it finds, and asks for the names the field uses while they match under 50 papers (`MIN_CORE`; a concept such as an attitude
  toward a policy has no name of its own); if the search service fails, `names_unchecked` in `generated.json` makes the next run retry. Steps 4-6
  (`try_terms()`) shows the model the most-cited titles behind each phrase for the predictor and its opposite, drops phrases that find
  other topics, and asks for more usual ones while the rest match under 100 papers (`MIN_PAPERS`, up to `TERM_TRIES` rounds, best set kept).
  Step 6 also codes up to 72 / 150 / 300 studies (`BY_MEANING`) that the search on the predictor's definition or OpenAlex's tags found without any phrase.
- **OpenAlex tags and meaning search (`R/tags.R`, since 0.4.0).** `tag_frame()` has the model write `TAG_TITLES` made-up titles per frame
  (`TAG_FRAMES`: broad, narrow, relation), tags them (`/text`, $0.01 each), keeps tags by `add_up_tags()` and saves them in `tags.json`
  (copied by `LIT_SHARE`). `tag_names()` gives candidate names for the existing name checks (steps 1 and 4, only for newly
  generated names; step 4 offers them only when the model's checked phrases find under `MIN_PAPERS`, adds them after those, and drops
  phrases over `TAG_PHRASE_MAX` papers; the opposite's phrases get none); `tag_papers()` returns works
  by tag and by meaning (`search.semantic`) as papers with `found_by` "meaning" (also when tagged) or "tags" (tags alone) and `tagged`.
  Since 0.4.1 works found by tags alone (`tag_only()`) never join a pool or step 7's candidates; they only mark papers found
  otherwise (`by_tags`, `tagged_ids()`), which ranks them higher. `not_a_study()` in `R/studies.R` drops datasets, replication
  files, registrations and plans before coding (by OpenAlex type and title). Steps 1 and 4 make both frames
  before their searches (the tag ids are in the search basis) and mark the pool (`by_tags`, `tag_narrow`); step 7 makes the
  relation frame and also asks for works with a keyword of each side. Studies found without a name enter steps 3 and 6 through
  `select_studies(extra = )` (`EXTRA_SHARE`) and `BY_MEANING`; `importance()` in `R/studies.R` orders studies when a cap is hit.
  All of it is optional (`oa_try`, `tags_possible()`, `LIT_TAGS=0`, `OFFLINE=1`): a run without OpenAlex must still finish.
  Step 4 defines its own `any_of()`: do not use dplyr's there or in steps 5-6.
- **The run's memory (`R/memory.R`, since 0.5.0).** `memory_build(root)` rebuilds `<LIT_OUTPUT>/memory/` in full from the steps' saved
  files (records CSVs, `concepts.json`, rule-based `lint.csv`, an Obsidian wiki in `memory/wiki/`, `log.md`); called by `memory_update()` at
  the end of steps 1-3 and 4-6 and before step 7's report, and by `Rscript run_workflow.R memory`. The only model requests are concept
  summaries (`summaries.json`, cached by a hash of their findings; cited keys checked, rule text as fallback). Memory never enters a
  coding prompt; `memory/notes/` is never touched; `LIT_MEMORY=0` turns it off; a failure only warns. One run, one memory: never across tiers.
- **Overview, gaps, leads (`R/leads.R`, since 0.6.1; sourced by `R/memory.R`).** The memory serves three uses, all built by code:
  overview (`overview.md`, `map.md` from `mem_map()`, `evidence.md` from `mem_stats()`), gaps (`mem_gaps()` -> `records/gaps.csv`, `gaps.md`;
  types in `GAP_TYPES`) and research leads (`mem_ideas()` -> `records/ideas.json`, `ideas.md`; one per gap by rule, paths with a direction on both halves first; `IDEA_CAP` proposals, spread over the kinds of lead by `idea_pick()`, by
  the model, cached in `memory/idea_texts.json`, cited keys must be the lead's own, a failed answer is cached too so a rerun asks nothing).
  Every wiki page is written through `page()` in `mem_pages()` with tags from the fixed vocabulary `TAG_GUIDE` (a new tag needs a line there;
  `tags.md` lists those in use). `mem_traditions()` groups the traditions step 1's readers named (`memory/traditions.json`): a grouping, not a
  dream (its check passed almost always in 0.6.0). Changing what a gap or lead rests on changes the leads' basis and re-asks their proposals. Count studies as the steps do
  (`links$studies`: one result per study; `st$papers` also counts studies that name a concept without a result), and word counts with `.stud()` and `.pl()`. A lead on an effect whose step 6 findings are all on a variant says so (`on_variant()` in `mem_ideas()`).
- **Dreams (`R/dream.R`, since 0.6.0).** Model passes over the memory after steps 3, 4, 6 and 7 (not step 1 since 0.6.1) that only PROPOSE; code accepts
  by blind agreement (same answer twice, other order), blind split (`split_check()`: a yes/no question answered per study without
  results must separate the directions, 3+ studies a side) or the usual checks (`try_terms()`, the coder's role). Saved in
  `memory/dreams/<point>.json` with fate; answers cached in `memory/dream_parts/`. Accepted ones feed discussion prompts (added to
  `based_on` only when present, so nothing else is re-asked), step 4's phrases (after the model's, only under `MIN_PAPERS`), step 6's
  reading list (`TOPUP_N`), step 7's ranking and indirect paths. Step 7 also proposes possible mediators (`dream_mediators()`, blind agreement;
  gaps and leads only). `dir_of()` gives a direction only for a confident verdict or 3+ studies one way that are twice the other side and half
  of all results. Never in a coding prompt; `LIT_DREAM=0` off, `note` = no effect.
- **Embeddings are saved per call** (`embed_texts()` in `R/clustering.R` -> `<LIT_OUTPUT>/embeddings/<md5>.bin`): the server's vectors differ
  slightly between identical requests, which regrouped the predictors on a rerun (new codebook, every sorting asked again) and moved
  the selection at a tier's cap. Keep anything that ranks or groups by embeddings behind `embed_texts()` or `sim_to()`.
- **Everything is cached and resumable.** Searches of steps 1-6: `search_cache/` + `meta.json` (`R/cache.R`); codings:
  one file per request in `coding_parts/`, merged into `explanations_coded.json`; codebook and sortings:
  `cluster_parts/<md5>.json` (keyed by the prompt); full texts: `output/fulltext/`. Step 7: `search_meta.json`, `coded_papers.json`.
  Bump the relevant version constant (`SEARCH_VERSION` in steps 1-3, `EXPL_VERSION`, `CODEBOOK_VERSION`,
  `SEARCH_VERSION` and `EFFECTS_VERSION` in steps 4-6, `CODING_VERSION` and `search_basis$search_version` in step 7) when a prompt or schema change should invalidate cached results.
- **`R/llm.R` is the only model client.** `llm_json(prompt, schema)` returns parsed JSON; `llm_map()`
  runs requests in forked processes (`mclapply`), so cross-process state (rate gate, cool-down,
  models-used log) lives in files in `tempdir()`. Streaming requests via `curl::multi_*`; endpoint
  fallback from `.env` + `llm_endpoints.json`; endpoints are used in configured order with a per-endpoint state file in `LLM_STATE_DIR` (default `tempdir()`, so shared
  by forks and by all steps of a run): `.llm_route()` skips endpoints set aside, `.ep_failed()` / `.ep_ok()` set them aside
  (two failures, used-up plan, gone, too slow: `LLM_MIN_SPEED`, `LLM_SLOW_FACTOR`) with doubling pauses and take them back
  after one good answer. `.openai_json_ep()` reports failures with `.llm_fail(kind, msg)`; a new kind needs a rule in `.ep_failed()`.
  A reasoning model can think in circles and never answer (DeepSeek, 2026-12-21: 564,000 characters of reasoning, no answer, the full
  `LLM_TIMEOUT` lost each time): `.post_chat()` reads the reasoning as it streams and ends the request when its last 300 characters
  have occurred three times or it passes `LLM_MAX_THINK` (300,000) characters; `.openai_json_ep()` then asks once more at temperature 0.7
  (at 0 it would circle again), and a second time counts as a bad answer. A rate limit can arrive wrapped in another status (GenAI4Science: HTTP 400
  with "429: Rate limit exceeded (40 requests per minute). Try again in 3s"): any 400/422/429 that names a rate limit is a busy server, waited for
  as named (at least 5 s; up to 6 such waits are not counted as attempts), and `.llm_gap_learn()` sets the pause between request starts to the limit
  named (a file in `tempdir()` read by `.llm_gap()`, because requests run in forks). A timed-out request reports how much answer and reasoning had arrived.
  The fallback may have a small context (40,000 tokens): step 7's discussion halves its studies until a model takes it.
  Models may answer for only part of a batch: the coding, reading and comparing loops ask again up to `CODE_PASSES` rounds
  and halve the batch when a round returned under 70% (`smaller_batch()`).
  Combine `llm_map()` results with `bind_rows(unname(...))`: a named list with gaps broke this before.
- **A failed request must not look like a finished one.** Markers and caches are written only for work that got an answer: CORE marks only
  the DOIs it answered for (`attr(, "asked")`), `.db`/`.none` are not written when OpenAlex's lookup failed, step 7 saves `search_meta.json`
  only for complete searches, `oa_try()` keeps OpenAlex on after a 400/404 and passes on Semantic Scholar errors, and the scope
  (`concept_focus.json`) is kept when the map request fails (it once regenerated the scope and erased every coding).
- **Model answers are untrusted shapes.** Arrays of objects can arrive as data frames (use `df_rows`),
  fields can be missing, misspelled (`fix_field_names()` in `R/llm.R` repairs names) or malformed. Validate, re-ask once, then fall back; never let one bad answer
  stop a run.
- **Predictors are sorted with a codebook, not by similarity** (`R/codebook.R`): tight similarity groups (even-sized when over 150) ->
  model-written codebook -> rule checks -> sorting by definition ("none" allowed) -> `add_missing()` (up to 5 rounds) -> second
  blind sorting -> redefine or dissolve -> `polarity_pass()` (since 0.6.1: whether more of each item means less of what it is sorted
  under is asked in a request of its own; the sorting's own answer was nearly never "reversed"). `ask_once(ok = )` saves an answer
  only when it passes the check, so an empty codebook or sorting is asked again instead of being reused. It must work for any concept: never put topic words in its prompts
  or rules, and check changes on at least two unrelated concepts. `cluster_texts()` in `R/clustering.R` is only
  the fallback when no codebook can be made. In the code a "cluster" is one explanation.
- **`R/studies.R` is pure logic** (no network, no model): name matching with British spellings, merging of
  duplicate records, study types, shares, coding checks. Test changes in `tests/test_offline.R`.
- Other clients: `R/semantic_scholar_lit_review.R` (S2 + shared helpers such as `.rate_gate`,
  `foundational_works`, `papers_to_df`, `save_bibtex`), `R/openalex.R`, `R/core.R`, `R/fulltext.R`.
  OpenAlex-only records carry `paperId` `"OpenAlex:W..."` and must be skipped where S2 ids are needed.

## Rules for this repo

- **API etiquette is a requirement, not a tuning knob.** At most 3 model requests at once by default,
  at most 2 calls per second to any service (S2 about 1/s) through `.rate_gate()`, streaming, shared
  back-off (Retry-After, else 10 s then 20 s, at most 2 retries). Shared research servers
  (GenAI4Science, the bifrost vLLM server) were overloaded by bursts of 12-24 long requests.
  Don't raise concurrency, and don't stop and restart long runs to change settings: stopped
  non-streaming requests keep running server-side.
- **Test small before running big.** Time a 10-study run with the real model before a full run; a full
  middle or slow tier can take hours.
- **Secrets.** Key files (`.key`, `.env`, `.anthropic_key`, `.openalex_key`, `.core_key`, `.bifrost_key`,
  `.minimax_key`, `.glm_key`, `.genai_key`, `.kimi_key`) and `llm_endpoints.json` are git-ignored; read them only inside scripts, never print
  them. The GitHub repo (TK-Computational-Social-Science/css-tk-zeus) is public: scan staged diffs for
  keys and the internal server IP before committing, and never commit `output/`, `tmp.txt` or `tmp/`.
- **`examples/`** holds labelled example runs in a password-protected zip. Never write its password in a file or commit message.
