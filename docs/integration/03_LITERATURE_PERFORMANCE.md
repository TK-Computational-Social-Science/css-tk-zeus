# 03 Why the literature review runs for hours, and how to make it minutes

Subject: `levente/lit-review-v2` at `c229dd9` (R). Line numbers refer to that commit. No real run was made for
this analysis (no keys in this environment); the timings below are **estimates** built from the code and from
the one timing the README gives. Section 5 says how to measure instead of estimate.

## 1. The short answer

The workflow does not review the literature *for an idea*. Step 1 reviews **the whole field around the
concept**: it collects up to 5,000 studies that mention the concept, and in the middle and slow tiers sends
up to 1,500 or **all** of them (2,000 or more for a broad concept, README) to a reasoning model, five studies
per request, three requests at a time; the slow tier then codes every explanatory study a second time from its
full text, one study per request, and reads the closing sections of the full texts once more for future
directions. That is several thousand long reasoning calls on a shared server, made one after another in
groups of three.

The user's intuition is right: it wants too much **in the critical path of a run**. Most of this work is
study-level (it does not depend on the idea) and should be done once per field, in the background, and
stored; a run should only read it.

## 2. Where the time goes

### 2.1 The one measured number

README, step 3: "Step 3 with ~150 candidates takes about 35 minutes on `glm-5.3` the first time."
Step 3 codes `max_code <- 150` candidates in batches of `batch_n <- 15` (`R/step3_link.R` 27-28), and the
batches are sent **one after another**: a plain `for` loop over `split(todo, ...)` (`R/step3_link.R` 279),
not `llm_map()`. So 10 requests took about 35 minutes: **about 3.5 minutes per request of 15 studies, about
14 seconds of model time per coded study** on GLM 5.3 through GenAI4Science.

### 2.2 Step 1, part 2, stage by stage

| Stage | What it does | Volume | Code | Estimated time |
|---|---|---|---|---|
| E1 search | S2 bulk search, concept names AND 22 explanation words | up to **5,000** records (`max_results = 5000`, line 47); dedupe; only records with an abstract over 200 characters | `R/step1_explanations.R` 37-72 | minutes (S2 at about 1 request per second, 1,000 records per page) |
| Selection | fixed shares 1/7 reviews, 3/7 experiments, 3/7 other | **fast 350, middle 1,500, slow all** (line 60) | 60-72 | seconds |
| E2 coding | 5 studies per request (`expl_batch <- 5`, line 30), 3 requests at a time (`LLM_PARALLEL`), JSON schema, `temperature = 0`, **no limit on reasoning** | 1,500 studies = 300 requests; "all" = 400-1,000 requests | 179-201 | at ~14 s per study and 3 in parallel: **middle ~2 h, slow ~2.5-6 h** |
| E2 pass 2 + rechecks | studies the model left out get a second pass; every coding that fails the checks is asked again **one study per request** (`recheck`, line 150; `llm_map(flagged, ...)`, line 203) | typically 10-25 % of the studies (estimate) | 182-205 | +15-40 min |
| E2b full texts | CORE, Europe PMC; slow tier also PDFs: up to 5 URLs per paper, 45 s timeout each, 4 at a time (`R/fulltext.R` 20, 29, 105) | every explanatory study | `ft_get()` | minutes to **hours** when publishers refuse scripted downloads (each refusal can cost up to 5 x 45 s) |
| E2b re-coding (slow) | every explanatory study with a full text, **one study per request**, up to 40,000 characters (~10k tokens) of text each, then `recheck` | hundreds of requests | 228-243 | the longest stage: **several hours** |
| E3 clusters | similarity grouping (seconds), one small naming request per cluster | tens of requests | 267-330 | minutes |
| E5 future directions | middle: several papers per request (40,000 characters); slow: **one paper per request**, 14,000 characters each; plus S2 snippet search for papers without a full text | hundreds of requests in slow | 398-500 | **hours** in slow |
| E6 discussion and themes | two long writing requests | 2 | 502-560 | minutes |

Steps 2 and 3 add S2 bulk searches (three of up to 1,000 records in step 2, several of up to 500 in step 3),
reference lists of 30 + 30 seed papers, snippet searches, and the 35 minutes of step 3's coding.

Summed: **fast ≈ 40-50 min** (E2 is capped at 30 minutes by `FAST_BUDGET_MIN`), **middle ≈ 2.5-4 h**,
**slow ≈ 8-15 h**. Searches, OpenAlex and Semantic Scholar are not the bottleneck; model time is.

### 2.3 Five causes, from the code

1. **The unit of work is the field, not the idea.** E1-E6 depend only on the concept (the DV). Every run of a
   study pays for the whole field again unless the same `output/` folder is reused on the same machine.
   Gena's memory map already holds the same kind of information for affective polarization (879 coded
   studies, 338 treatments, checked findings).
2. **A reasoning model for extraction, with no limit on reasoning.** `.openai_json_ep()` sends
   `model`, `messages`, `temperature = 0`, a strict JSON schema and `stream = TRUE` (`R/llm.R` 144-172). There
   is no `max_tokens`, no reasoning-effort setting and no thinking switch for OpenAI-compatible endpoints
   (the `effort` argument reaches only the Claude client). GLM 5.3 reasons before every answer. Choosing a
   role and a design from an abstract is classification and short extraction; it does not need long
   reasoning. `main`'s `models.yaml` already turns thinking off for `tk-qwen`
   (`chat_template_kwargs: {enable_thinking: false}`).
3. **Three requests at a time, by design, on one server.** `LLM_PARALLEL = 3` is the right etiquette for a
   shared server (README: 24 and 12 long parallel requests all timed out on 16 Dec). But the work is spread
   over one server only, and the TK's own Bifrost models (`tk-mistral` takes 16 parallel requests, answers
   in under a second) are not used for the cheap part.
4. **Barriers.** E2b and E5 send requests in groups of `2 * LLM_PARALLEL` = 6 and wait for the slowest of the
   group before starting the next (`for (r in split(..., ceiling(... / (2 * LLM_PARALLEL)))) llm_map(r, ...)`,
   lines 235 and 443). With long-tailed latencies on a busy server, the three slots sit partly idle. E2 itself
   does it right (one `llm_map` over all batches, `mc.preschedule = FALSE`, each result saved as it arrives).
   Step 3 has no parallelism at all (section 2.1).
5. **One study per request where five would do.** Rechecks, slow-tier re-coding and slow-tier future
   directions send one study per request: each request repeats the full instruction block and pays the
   reasoning overhead again.

## 3. What to do

### 3.1 Quick wins inside the R workflow (no change of method)

| # | Change | Where | Expected effect | Effort |
|---|---|---|---|---|
| Q1 | **Measure**: log per request start, end, model, prompt and completion tokens, reasoning tokens if returned, stage, tier, batch size; print a per-stage time table at the end | `R/llm.R` (`.post_chat` already parses the stream), `step1_*.R` | turns this document's estimates into facts; finds the real bottleneck | 0.5 day |
| Q2 | Thinking off or low for coding and extraction calls; keep it on for E6 (discussion) | `R/llm.R`: pass `chat_template_kwargs = list(enable_thinking = FALSE)` or `reasoning_effort = "low"` when the endpoint supports it (check GenAI4Science's GLM 5.3 docs); per-call `effort` argument already exists | the largest single gain: typically 3-10x fewer generated tokens per extraction call (to be measured with Q1) | 0.5 day + quality check on 50 studies |
| Q3 | Step 3: replace the `for` loop by `llm_map()` | `R/step3_link.R` 279 | 35 min → ~12 min | 1 hour |
| Q4 | E2b and E5: one `llm_map()` over all items, results saved as they arrive (the E2 pattern) | lines 235, 443 | 20-40 % less wall time in those stages | 0.5 day |
| Q5 | Batch the rechecks and the slow-tier readings (3-5 studies per request, within the 40,000-character budget that `group_by_size()` already implements) | lines 203, 235-243, 441 | fewer requests, less repeated instruction text | 0.5 day |
| Q6 | Remember hosts that refuse scripted downloads and skip them (citation-scorer's data pipeline has `fail_hosts.py` for the same problem); lower the PDF timeout to 20 s | `R/fulltext.R` | removes the long tail of the full-text stage | 0.5 day |
| Q7 | Default tier for a pipeline run: `fast`. Middle and slow run as background jobs that **enrich the evidence store** | `zeus.literature` backend config | runs stop waiting for hours | config |

### 3.2 Medium changes

| # | Change | Expected effect |
|---|---|---|
| M1 | **Cascade**: a fast model (`tk-mistral` on Bifrost, 16 parallel) first decides `role` for 20 studies per request; only studies that explain the concept (`outcome`, `mediator`) go to GLM 5.3 for the full coding. The role distribution of an existing `explanations_coded.json` tells how many GLM calls this saves; expect a large share of the 5,000 to be descriptive, measurement or off-topic | GLM calls cut by the share of non-explanatory studies |
| M2 | **Relevance ranking before coding**: rank the candidates by embedding similarity to the definition (the endpoint is already configurable in `llm_endpoints.json`, TF-IDF otherwise) and code the top N per share | same quality per study, fewer studies |
| M3 | **Two providers in parallel**: three requests to GenAI4Science and three to Bifrost at the same time (the fallback list exists; it needs a "spread" mode next to "fallback") | about 2x throughput without being heavier on any one server |
| M4 | **Shared caches on the platform host**: S2 / OpenAlex / CORE responses and full texts in one HTTP cache for everyone ([04](04_TARGET_ARCHITECTURE.md), 3.3); codings keyed by (paperId, concept, `EXPL_VERSION`) in a shared store, not in a personal `output/` | a second person or a second run of the same study pays nothing |

### 3.3 The structural fix: build the field once, read it per run

```mermaid
flowchart LR
  subgraph BG["Background, per field (hours, scheduled, low priority)"]
    A["Search + screen<br/>(Levente E1, Gena reviews/opencode)"] --> B["Code studies<br/>(one schema)"]
    B --> C["Full texts, checks,<br/>second-model audit"]
    C --> D[("Evidence store<br/>per field, versioned")]
    D --> E["Wiki / dreams<br/>(Gena's playground)"]
  end
  subgraph RUN["Per run (minutes)"]
    F["S1 concept review"] --> G["S3 idea review"]
  end
  D -- "read a pinned snapshot" --> F
  D -- "retrieve + 1-3 model calls" --> G
```

- The **evidence store** is a versioned store per field (DV). Its rows unify Levente's coding schema
  (role, predictor, evidence type, result, design, context) and Gena's (finding, mechanism, quote, claims,
  role, relevance, full text, `said_before`). `map_records.py` already reuses Levente's fields and labels,
  so the schemas are close.
- Levente's workflow becomes a **builder** that writes into the store (and keeps its report as a view of it).
  Gena's map builders are a second builder. Both can run on a schedule (for example nightly) with a low
  priority and their own model budget.
- A run reads a **pinned snapshot** (store version in `manifest.json`), so results stay reproducible while
  the store grows.
- S1 and S3 per run become retrieval plus a few model calls, as Gena's `literature_review()` does today
  (seconds without a model, one call with one): **minutes instead of hours**.
- Step 3 (predictor → concept link) is the only part that depends on the idea; with a filled store it is a
  query plus the coding of the few new candidates.

## 4. Gena's memory map: same problem, other shape

Gena's builders also code hundreds of studies with GLM 5.3 or MiniMax (420 screened per map in the first
builder; 876 findings re-checked by a second model tonight; full-text readings; dreams that read every page).
The README of `tools/map_build/` notes the first build of a map is "much longer" than the 7-13 minutes of a
cached rebuild, and that each build was restarted 6-9 times because a model was unavailable. The same quick
wins apply (thinking off for extraction, a fast model for screening, spread over two providers, shared
caches). The dreams are exploration by design and belong in the sandbox budget ([05](05_PLATFORM_SPEC.md),
section 6).

## 5. How to measure before changing anything

1. On a TK machine (the platform host once it exists), run step 1 with `LIT_OUTPUT=<scratch> EXPL_LIMIT=50 Rscript run_workflow.R 1 --tier middle`
   (the documented small real test), once as is and once with Q2. Compare wall time, tokens and the codings.
2. Record per request: queue wait (time to first byte), generation time, prompt / completion / reasoning
   tokens. Q1 gives this; the platform's model gateway gives it for every module without code changes
   ([04](04_TARGET_ARCHITECTURE.md), 3.2).
3. Count roles in an existing `explanations_coded.json` (share of `not_about_concept`,
   `descriptive_or_measurement`, `predictor_only`): that is the ceiling of M1's saving.
4. Quality gate for any speed change: on 50 studies, the new coding must agree with the old one on `role`
   and on `result` per predictor at least as well as two runs of the old one agree with each other.
