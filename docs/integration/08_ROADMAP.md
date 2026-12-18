# 08 Roadmap: phases, effort, order, risks, decisions

## 1. How hard is it?

It is three jobs, of very different difficulty. Treating them as one job is what makes the whole look
impossible.

| Job | Difficulty | Why | Effort (estimate) |
|---|---|---|---|
| **A. Put the code together** (one integration branch, one orchestrator, every module behind a contract, mock run end to end) | **moderate** | The trial merges ([07](07_GOVERNANCE.md), 9) show few conflicts against `main` (0 to 5 files per branch), mostly mechanical (`pyproject.toml` lists, prompt copies). The real conflicts are three: the idea prompt (Alexander's two-step generation vs Bálint's predicted effects), Ricsi's copies of other people's code, and the treatment review in Python. Ricsi's unified pipeline and contracts already exist, so the architecture does not have to be invented | 10-14 person-days |
| **B. Build the platform** (gateway, traces, runs, UI, sandbox, on existing TK machines) | **substantial but routine** | Known technology (FastAPI, Postgres, Docker, an OpenAI-compatible proxy); the RCA project (`elte-tk-rca`) has the design system and the job-table pattern; Zeus's `calls.jsonl` and run folders are already the data model. Nothing in it is research | 18-25 person-days for the MVP |
| **C. Make the AI Scientist v1 scientifically complete** (wire S9-S12, write S13, close the review loop, validate silicon samples, fast literature through an evidence store) | **hard** | Needs decisions only the scientists can take (selection policy across seven reviewers, what a results paper must contain, how silicon answers are validated), a new module (S13) and research (validation). Shared GPU capacity limits how fast experiments can be repeated | 40-60 person-days, half of it research time of module authors |

**In calendar time**: v1 in about **8 weeks of work** with 1.5-2 people on A and B full time, and the module
authors spending 1-2 days a week on their modules, reviews and C. Phase 0 fits before the holidays.

**What makes it harder than it needs to be**: the target moves (Gena's branch had 37 commits in two days;
tonight's commits on three branches), data in git, a red `main`, and no CI. Phase 0 removes these.

## 2. Phases at a glance

```mermaid
gantt
  title Illustrative calendar (start after the holidays; phase 0 before)
  dateFormat YYYY-MM-DD
  axisFormat %d %b
  section Phase 0
  Stop the bleeding (key, CI, main green, rules)   :p0, 2026-12-17, 3d
  section Phase 1
  balint-integration merges in order                   :p1a, 2027-01-04, 6d
  Wire S9-S12, fixtures, mock e2e in CI            :p1b, after p1a, 4d
  section Phase 2
  Platform MVP (gateway, traces, worker, UI)       :p2, 2027-01-11, 15d
  Gena's sandbox                                   :p2s, 2027-01-25, 4d
  section Phase 3
  Literature quick wins Q1-Q7                      :p3a, 2027-01-11, 5d
  Evidence store + builders                        :p3b, 2027-01-25, 10d
  Scorer service, playground, compare              :p3c, 2027-02-01, 10d
  section Phase 4
  Live end-to-end runs, selection policy           :p4a, 2027-02-08, 8d
  S13 results paper, S14 review loop               :p4b, 2027-02-08, 15d
  Silicon validation                               :p4c, 2027-02-15, 10d
  Release zeus-v1.0, PR to main, mkdocs            :p4d, 2027-03-01, 3d
```

The literature quick wins (Q1-Q7 of [03](03_LITERATURE_PERFORMANCE.md)) do not depend on the platform and can
start in parallel with phase 1, inside Levente's workflow.

## 3. Phase 0: stop the bleeding (days 0-2)

| # | Task | Suggested owner | Effort | Done when |
|---|---|---|---|---|
| P0.1 | **Revoke the leaked API key** (location given to the owners directly; [01](01_CURRENT_STATE.md), 7); issue a new one; check the portal's usage for calls not made by the team; read the key from `.env` from now on | the key's holder | 1 hour | the old key returns 401 |
| P0.2 | Secret scanning and push protection on (G1 in [07](07_GOVERNANCE.md)) | an admin | 10 min | enabled; first scan reviewed |
| P0.3 | **Make `main` green, keeping Michelle's prompts as they are.** **Done on `balint-integration` (17 Dec)**, as below; the offline mock now also answers R's pairwise review, so the tests exercise it. Michelle's three treatment prompts are only in `prompts/`; the packages ship the old ones, so Michelle's R pairwise review cannot run with the default prompts ([01](01_CURRENT_STATE.md), 5). Fix: (1) add `prompts/treatment_review_rubric.txt` (the old rubric prompt, `1415b08`) and let only Python's `review_treatments()` read it, until the team decides how S6 is done in Python (port the pairwise review, or call R; ported in step 1.0, which dropped the rubric file again); (2) move `report_writing.txt` from the Python package to `prompts/`; (3) run `sync_prompts.py`, which copies Michelle's prompts unchanged into both packages; (4) `git diff` on Michelle's three files is empty; tests green | Michelle, Max | 0.5 day | `pytest` green on `main`; R tests green; Michelle approves |
| P0.4 | Merge PR #6 (one-line correction) | owners | 5 min | merged |
| P0.5 | **Done on `balint-integration` (17 Dec).** Minimal CI (`python-tests`, `secrets`, `hygiene`; [07](07_GOVERNANCE.md), 4) | one developer | 0.5 day | PR to `main` green |
| P0.6 | Teams, CODEOWNERS, rulesets (G2, G3, G5-G8) | an admin, with the owners | 0.5 day | applied |
| P0.7 | **Done on `balint-integration` (17 Dec).** Internal addresses replaced by placeholders (decision G-h) | one developer | 1 hour | `hygiene` check passes |
| P0.8 | Descriptions of tonight's commits: Ricsi (`b31eb33`, `ba44496`: what the unified pipeline does, what was copied from which branch and commit), Gena (dreams and map changes of 15-16 Dec) | Ricsi, Gena | 1 hour each | PR descriptions written |
| P0.9 | **No new data in git** on shared branches from now; private data repository (or institute storage) for maps and indexes | owners decide; Gena, Bendegúz move | 1 hour + copying | agreed; first maps copied |
| P0.10 | **Survey Vibe, Faramir, Orc and Elrond** read-only (`how-to/survey-a-machine.md` in `css-tk-mkdocs`), recording CPU cores and free disk and confirming the team's figures (RAM, with Faramir's about 32 GB uncertain; Orc's 2x Xeon E5-2620 v4; core estimates of about 2x20 for Elrond and 2x6 or 2x8 for Monster; the collector needs `nproc` and `lscpu` added); re-survey Monster after its GPU change | whoever runs the machines, with docker-group access | 1 day | machine pages updated; platform placement confirmed ([06](06_COMPUTE_AND_DEPLOYMENT.md), 2) |
| P0.11 | Decisions D1-D6 of section 9 taken (one-hour meeting) | owners, team | 1 hour | written into this folder |

## 4. Phase 1: the integration branch (week 1-2)

`balint-integration` was created from `main` on 16 December and carries P0.3, P0.5 and P0.7. Each step is one
merge commit of its source branch (the message names the source commit, what was taken and what was dropped),
done by Bálint for now; CI must be green after it, and the module's author looks at it. The owners get the branch by
pull request after phase 1 (4.7) ([07](07_GOVERNANCE.md), 3, "Now").

| Step | Source | Conflicts (trial merge) | Work | Effort | Reviewer |
|---|---|---|---|---|---|
| 1.0 | Michelle's pairwise review (`main`, PR #3) | - | **Done on `balint-integration` (17 Dec).** **First port from R** ([07](07_GOVERNANCE.md), 6): `review_treatments()` in Python with the ethics check and the pairwise comparison, reading `treatment_review.txt`; replay check in the cross-language test: zero new calls and the same `treatments.csv`, `treatment_reviews.csv`, `treatment_ranking.csv` and `design.csv` as R (also checked with an ethics flag); the rubric review and `treatment_review_rubric.txt` are dropped (they can be restored from `1415b08`); `r/` can be frozen once D6 is taken | 1 day | Michelle |
| 1.1 | `idea-generation` (`6085a43`) | `pyproject.toml`, `steps.py`, `README.md` | **Done on `balint-integration` (17 Dec)**, nothing dropped: union of `package-data` and of the `steps.py` imports; main's literature step (0b) and Alexander's two-step generation, novelty retries, topics and YAML launcher both kept; the two literature files do not collide (0b writes `literature_review_dependent_variable.md` for the report, the idea prompts read `literature_review.md`); one fix beyond the conflicts: R's `generate_ideas()` merges its values with `modifyList()`, because PR #3's `base_values()` also has a `literature_review` and with `c()` the empty one won (the cross-language test found it: 249 new calls). Study files: `examples/<topic>/` is the single source for now, copied into both packages by `sync_prompts.py`; the move to `studies/<topic>/` at the root ([07](07_GOVERNANCE.md), 5.2) comes with 1.6, which also has `examples/*/study.yaml` | 0.5 day | Alexander |
| 1.2 | `Yujin_branch` (`3a9f471`) | none | **Done on `balint-integration` (17 Dec)**, nothing dropped: merged unchanged, then moved to `zeus.idea_scoring.pairwise` with Ricsi's import change, so both files are byte-identical to Ricsi's copies and 1.5 adds nothing new there; CLI: `python -m zeus.idea_scoring.pairwise.bt_ideas_md` (or the file path); `tabulate` added to the dependencies (the reliability report needs it); tests offline: BT = Hunter MM, simulated judges recover a known ranking (Spearman > 0.9), both CLI forms, Krippendorff's alpha on the published example (0.849), the reliability report on a mock run. The real 20-idea test set comes with 1.3 | 0.5 day | Yujin |
| 1.3 | `ideas_review` code (`d2ddc18`) | `pyproject.toml` | **Done on `balint-integration` (17 Dec)**, code only, as one squashed commit, not a merge: the branch's history carries its data and a personal config file, and a merge would bring both along. Taken unchanged: the three modules (ethical prescreening, evidence-based review, embedding novelty) with their prompts and tests, `llm.py`'s changes (a `chat_many` callback, mock answers for both review stages) and `tests/idea_test_set/` (ideas and grades); `pyproject.toml`: union of `package-data`. Left out: `index/`, `reports/`, `legacy/`, `draft.pdf` and the test set's `calls.jsonl` (46 files, 20 MB), listed by path, size and SHA-256 in `tools/idea_scoring_data.json` and restored byte for byte by `tools/fetch_idea_scoring_data.py` (from local git objects, else from GitHub at `d2ddc18`); an old run folder (`evidence_based/ideas_review_20261216_155834Z/`, still in `ideas_review`); `evidence_based/config.yaml`, now gitignored as a personal file. Changed: `run_idea_review.py` takes `env:NAME` for a key (read from `.env`), `example_config.yaml` and `.env.example` show it (`GENAI4SCI_BASE_URL`, `GENAI4SCI_API_KEY`); two tests in `test_idea_scoring.py` need `reports/` and skip without it, CI fetches it first; a note on top of the novelty README and AGENTS.md that the data is fetched; a test on the real 20-idea test set for 1.2's BT check. Open: Gena's `scicloud` provider names the same service differently (`SCICLOUD_API_KEY`, URL in the code); one convention with 1.6 | 1 day | Attila, Bendegúz |
| 1.4 | `balint/dienes-predictions` (`ce476ea`) | clean against `main`; against 1.1: idea prompt, `steps.py`, `steps.R` | **Done on `balint-integration` (17 Dec)**, in Python only (D6): `check_room()` (S9, its calls reused by `simulate_responses()`), the Bayes factors in `analyze()` (S12; Dienes' worked examples in `test_stats.py`), `predicted_effect`, `max_effect` and `effect_reasoning` in `ideas.csv`, `testability` in the idea review. Prompts: the prediction block goes into Michelle's `idea_generation.txt` (her text kept), `design_experiments.txt` (the second call of the two-step generation, so it reaches `ideas.csv` there too) and `idea_iteration.txt`; it no longer uses `{{n_options}}`, because frozen R's `fill()` stops on a value it does not have (the study block already lists the codes). Dropped: the branch's R code and tests (`steps.R`, `stats.R`, `llm.R`, `pipeline.R`, `NAMESPACE`, `test-zeus.R`) and `check_room()` in `examples/run_r.R` (restorable from `ce476ea`); R sends the same prompts and ignores the new fields, so the cross-language test still makes zero new calls; it compares the t-test columns only | 1 day | Bálint, Levente |
| 1.5 | `ricsi/contract-examples` (`ba44496`) | against `balint-integration`: 29 files, nearly all the branch's copies (idea generation at `77b55df`, Attila's reviewer at `a6dd5be`, Michelle's prompts, `report_writing.py`, R) | **Done on `balint-integration` (17 Dec)**. Taken: `contracts/` (with `check_contract.py` and Bálint's mock `example_run/`), `zeus.unified` (`zeus-run`), `artifacts.py`, `literature.py`, `progress.py`, `idea_scoring/unified_review.py` and `novelty.py`, the run viewer (`tools/render_zeus_run.py`, `zeus_run.html`), `tools/run_zeus_live`, `examples/zeus_mock.yaml` and `zeus_live.yaml`, structured outputs and progress lines in `llm.py`, atomic `Run.write()`, and Ricsi's own lines in `steps.py` (progress output, the study goal for mock ideas, `json_valid` checks, empty treatment texts skipped). Dropped: the copies (the merged versions stay), `treatment_pairwise_review.txt`, the R bridge (`r_treatments.py`, `r/unified_treatments.R`) and Ricsi's changes to R's treatment review (R is frozen, D6), and the vendored R v1 (`zeus/literature_r/`). Replaced by imports: `unified_review.py` calls Attila's current reviewer (`theoretical_context`, new `_build_raw_record()` arguments); the treatments stage calls the Python port of Michelle's review, so `treatment_reviews.parquet` holds the pairwise comparisons; Max's `generate_report()` gets three keyword arguments (`concept_literature`, `output_id`, `provenance`), his bibliography code stays off; the `r` and `r-mock` literature backends read the workflow from `ZEUS_LITERATURE_WORKFLOW` (1.8 pins it). Also: `SOURCES` names the merged commits; the iteration prompt asks for Intuition, Plan and Ideal outcome (Michelle dropped Design); `.gitleaks.toml` exempts the 64-hex `cache_key` of `calls.jsonl`. For Ricsi to port (his intended changes to others' code, not merged): R's treatment review with an ethics table per reviewer, retries of unreadable pairs and a `usable` flag; bibliography output and the citation check in `report_writing.py`; his R v1 changes (log and budget variables) for Levente's v2 | 2 days | Ricsi |
| 1.6 | `Gena_memory_maps` code (`d1feb11`; taken at the tip `e6c9fb2`, 25 commits later) | against `balint-integration`: `.gitignore`, `README.md`, `prompts/README.md`, `tools/sync_prompts.py`, two study files (same content) | **Done on `balint-integration` (17 Dec)**, code only, as one squashed commit, not a merge: the branch's history carries about 55,000 lines of map data. Taken: `zeus.memory_map`, `map_review`, `map_search`, `idea_evidence`, the three `literature_*.txt` prompts (Python only, like `report_writing.txt`), `tools/map_build/` (builder, wiki, dreams, search service, scopes for school funding and prejudice), `tools/literature_parity.py`, `map_readme.py`, the examples `literature_review.py` and `memory_map.py`, `examples/school_funding/study.yaml`, `memory_maps/README.md`, Gena's 10 test files. Fixture: Gena's 34-row excerpt of the map with its expected answers (`examples/literature_review/`, 83 KB), instead of a new 20-study map. Left out: the map (`memory_maps/polarization_affect/`, 118 files, 10.6 MB) and the 3 example ideas made from it (`examples/ideas_from_memory_map/`), listed with SHA-256 in `tools/memory_map_data.json` and restored by `tools/fetch_memory_map_data.py` (from git objects or GitHub at `e6c9fb2`, until the evidence store exists); gitignored. Changed: `lit_search.py` reads GenAI4Science's address and key from `GENAI4SCI_BASE_URL` and `GENAI4SCI_API_KEY` (the names of `.env.example`; `SCICLOUD_API_KEY` and the key file still work), so no service address is in the code; the seven tests that read the full map skip without it (CI fetches `evidence`). `run_zeus(memory_map=)` and the idea grader stay on `Gena_branch` (two tests skip) | 1 day | Gena |
| 1.7 | `Gena_branch` scorer files (`c069d1d`; taken at the tip `ccf46c0`) | none against `main`; 10 files against 1.6 (not taken) | **Done on `balint-integration` (17 Dec)**, code only, file by file, not a merge. Taken unchanged: `citation_predictor.py`, `idea_grader.py`, `served_scorer.py` (its `mock` model is the scorer client's mock mode), `tools/scorer_service.py`, `tools/scorer_backends/` (the GPU backends, their start script and checks; paths on the GPU server, no addresses), `examples/scorers.py`, `test_scorers.py`; in `models.yaml` the `scorer` provider and `tk-idea-grader`, `tk-paper-scorer`; in `.env.example` `ZEUS_SCORER_URL` and `ZEUS_SCORER_KEY` (no address). Kept: 1.5's contracts `idea_grade` and `citation_prediction` (Ricsi's later versions, with implementation notes). Wired, opt-in: `run_zeus(..., idea_grader=, grade_weight=)` grades after steps 1 and 2b and lets the grades count in the order (Gena's `pipeline.py` lines, without `memory_map=`); `tools/run_zeus.py` takes the same keys. Changed: this branch's ideas carry the intuition inside `description` ("Intuition: ... Plan: ... Ideal outcome: ...", Michelle's prompts) and not as a column, so `grade_run_ideas()` splits it out (`split_description()`); the grader then reads intuition, mechanism and the plan as design; `test_scorers.py` reads the test set from `tests/idea_test_set/` (1.3's copy) and checks the 1-10 balance on the model-written rows only, because `ideas_review` appended smoke-test rows T11-T17 to both sets (for Attila and Gena); `test_map_review` counts `idea_grader` as a separate module (it reads a map only when given one). Not taken: `run_zeus(memory_map=)` and the evidence block in the idea prompts, the `intuition` column and Gena's idea prompt changes, `scicloud` and `tk-glm` in `models.yaml` (the naming is open with 1.3), the GLM 5.3 test sets in `examples/idea_test_set/` and `tools/make_idea_test_set.py` | 0.5 day | Gena |
| 1.8 | Levente's workflow (`c229dd9`; pinned at the tip `792aac1`, 8 commits later; moved to `70c8029` on 18 Dec: step 2 codes what the predictor affects, in tiers, same calling convention) | unrelated history | **Done on `balint-integration` (17 Dec)**, as a pin, not a merge (D5 provisionally (a), with the orphan branch `levente/lit-review-v2` as the workflow's home until Levente decides on a repository of its own). Manifest: `tools/literature_workflow.json` (32 files at `792aac1`, 34 at `70c8029` with size and SHA-256 in four groups: code, inputs, docs, tests; the password-protected example runs are left out); `tools/fetch_literature_workflow.py` restores the pinned commit into `modules/literature_workflow/` (gitignored), `tools/pin_literature_workflow.py <commit>` moves the pin. Adapter (`zeus.literature`): the `r` and `r-mock` backends use that folder unless `ZEUS_LITERATURE_WORKFLOW` names another checkout; v2 is recognised by `--tier` in `run_workflow.R` and gets its own calling convention: `--tier` from the new setting `literature_tier` (fast, middle, slow; default fast), `LLM_MOCK=1` for `r-mock`, the workflow's own key files (`.key`, `.env`, `.openalex_key`, `.core_key`, `llm_endpoints.json`) or else `S2_API_KEY`, `OPENALEX_API_KEY`, `CORE_API_KEY` from Zeus's `.env`, an endpoint for one run from `ZEUS_LITERATURE_BASE_URL`/`_API_KEY`/`_MODEL` (`LLM_LINK`, `LLM_KEY_FILE`, `LLM_MODEL`); the keys are written into the work folder for the run only and deleted afterwards, also when it fails. Publishing: v2 writes no `citation_sources.json` (its reports cite in prose), so `citations.parquet` lists the entries of `key_papers.bib` (`paper_id` = `bib:<key>`); everything else the workflow writes (codings, codebook, explanation tables, saved searches, logs) is kept in `workflow_files/` of the evidence, CSVs as text-only Parquet, full texts left out, and restored for step 3; the evidence manifest records `workflow_revision` and `tier`. Ricsi's v1 convention (`ZEUS_LITERATURE_*`, `ZEUS_LLM_LOG`, budget) stays for a v1 checkout. Tests: `test_literature_workflow.py` (6, no R: a stand-in `Rscript` plays v2), Levente's `tests/test_offline.R` from pytest when R is there, and a CI job `literature-workflow` that runs it. Open, for Levente: v2 keeps no log of its model calls, so they do not count towards `max_calls` and are not in `calls.jsonl`; v2 authenticates OpenAI-compatible endpoints with `Authorization: Bearer` only (also its fallbacks), so Bifrost needs a change in `R/llm.R` for its `x-bf-vk` header, unless the gateway accepts the virtual key as a Bearer token; `r-mock` still searches Semantic Scholar live (only the model is mocked). Not done: a fixture from a recorded run (the example runs are password-protected; the synthetic `fixture` backend stays) | 1 day | Levente |
| 1.9 | Wire S9-S12 into `zeus.unified` | - | **Done on `balint-integration` (17 Dec).** Four stages after `reports` (the registered report stays pre-data): `sample` (`sample_personas`), `room` (`check_room`; `manifest.json` counts the `floor` and `exceeds_room` flags), `responses` (`simulate_responses`; partial if any answer failed) and `analysis` (`analyze`, `plot_results`), each with its checkpoint, resume and handoff checks (personas unique; room check, responses, arm summary and analysis point at arms of `design`; responses at personas and logged calls). They run only when the settings name a `population` file (`respondents`, `n_personas` 600, `room_pilot` 50, `respondent_design` within, `seed` 1); without it the run ends with the reports, as before, and `--through` defaults to the last stage that applies. Typed tables: `room_check`, `responses`, `arm_summary`, `analysis` in `artifacts.TABLES`; `personas` is Parquet with the population's own columns (only `persona_id` is checked). The population file's SHA-256 is in the fingerprint. `examples/zeus_mock.yaml` now runs from the study to the analysis (30 personas). Tests: a mock run through `sample`, then resumed through `analysis`, then replayed with no new calls; the settings checks | 1-2 days | Bálint, Levente |
| 1.10 | Fixtures and CI | - | **Done on `balint-integration` (18 Dec).** `tools/make_fixtures.py` makes four fixtures with the real code and mock models (1.6 MB in `fixtures/`, no absolute paths): `run_zeus` (the CSV chain from the study to the analysis, with the idea grader, registered reports and a citation prediction for a stand-in paper), `zeus_run` (zeus-run in mock mode to the analysis), `memory_map` (the literature review from the map excerpt, no model) and `pairwise_bt` (Yujin's check with simulated judges). `contracts/fixtures.yaml` pairs 11 contracts with them (12 checks) and names the 5 not covered yet, with the reason (evidence idea review, idea evidence, integration handoffs, literature workflow v1, the template). `check_contract.py`: placeholders such as `reports/<idea_id>.tex` check every match, CSV columns declared as strings are read as text, `check()` for callers. Contracts brought up to date: `treatment` 0.2 (Michelle's pairwise review, ranking and design columns), `report_writing` (the `.bib` is optional: the bibliography stays off, 1.5), `memory_map` (map notes and calls optional). CI: `contracts` (the committed fixtures), `mock-e2e` (`zeus-run examples/zeus_mock.yaml`, then fresh fixtures checked again), `port-check` = the replay step of `r-tests` (Python continues an R run with zero new calls; the only port so far is 1.0). Tests: `test_contracts.py` (every pair, every contract mapped or explained, a broken table fails) | 1-2 days | integration maintainers |
| 1.11 | README and language rule | - | **Done on `balint-integration` (18 Dec).** The README opens with the integrated pipeline: two ways to run it (`zeus-run`, the integrated pipeline from the study to the analysis; `run_zeus()` and the step functions, the CSV chain in R and Python), and a section *Languages: one implementation, in Python (D6)*: contract modules (Levente's workflow, 1.8) or ports with a replay check (Michelle's review, 1.0), `r/` frozen but still reading and continuing runs, what is Python-only. D6 is written as the rule this branch follows, with the owners' approval still open. `REPORT_WRITING.md` says "registered report (pre-data)" and that `zeus-run` writes the reports before the experiment stages | 0.5 day | owners |

**Total**: 10-14 person-days. **Done when**: `zeus-run --mode mock --through S12` passes in CI on
`balint-integration`; every module has a `module.yaml` and a fixture; no copied code remains; `r/` is frozen
(D6); the branch is
deployed to the platform's `dev` instance once phase 2 provides one.

## 5. Phase 2: platform MVP (weeks 2-4)

In `platform/` on `balint-integration` (Bálint's decision of 18 December 2026, in place of the private repository `css-tk-zeus-lab` that A1 proposed; the repository is public, so `platform/` holds no machine names with addresses and no keys). Specification: [05](05_PLATFORM_SPEC.md); deployment:
[06](06_COMPUTE_AND_DEPLOYMENT.md).

| # | Component | Work | Effort |
|---|---|---|---|
| 2.1 | Model gateway | one-day LiteLLM spike (run tags, streaming, per-upstream concurrency, priorities); then LiteLLM config or an own thin proxy; trace writer; gateway tokens | 3-4 days |
| 2.2 | Scholarly HTTP cache | caching proxy with per-host rate gates and keys; base-URL patches in Levente's R, Gena's `lit_search.py`, agu's `literature_search.py` | 1-2 days |
| 2.3 | Trace store | Postgres schema of [04](04_TARGET_ARCHITECTURE.md), 3.6; importer for `calls.jsonl`, `literature_llm_requests.jsonl`, `reviews_raw.jsonl`, `manifest.json` (old runs become visible on day one). **Done on `balint-integration` (18 Dec)**: `platform/` package `zeus_lab` (SQLAlchemy; Postgres or SQLite); the six tables of 3.6 plus `contract_check`; the importer also reads `run_settings.json`, `study.yaml` and every file (SHA-256, rows, stage), and runs the contracts that `contracts/fixtures.yaml` checks on the folder's layout; command `zeus-lab import / runs / calls / call`; 10 tests on the fixtures, CI job `platform` on SQLite and Postgres 16 | 2 days |
| 2.4 | Jobs and workers | job table, three queues, leases, cancel, subprocess limits; release environments (venv + R library per release). **Done on `balint-integration` (18 Dec) except release environments**: `zeus_lab.jobs` (job table, priorities pipeline > background > sandbox, conditional-update claims, leases, recovery to queued or dead, cancel, retry that resumes) and `zeus_lab.worker` (`zeus-lab worker`: subprocess in its own session, memory and CPU limits, cancel by process group, live import of the run folder); Launch and Jobs pages, `POST /api/runs`, `zeus-lab launch`; 11 tests, among them a mock run launched from the Launch page and run to the analysis (MVP criterion 1 on one machine). Release environments come with the deployment (2.7) | 3 days |
| 2.5 | API | runs, stages, calls, artifacts, launch, live updates (server-sent events). **Read side done on `balint-integration` (18 Dec)**: `zeus_lab.api` (FastAPI, `zeus-lab serve`): runs, run page with stages and contract checks, timeline, calls with filters, one call with its prompt, answer and the table rows citing its `call_id`, artifacts as files or JSON rows, re-import of the run roots; 5 tests. Launch, cancel and live events wait for the jobs (2.4) | 2 days |
| 2.6 | UI | Runs, Run detail (timeline), Calls explorer, Artifacts, Launch; RCA "Hivatalos kék" tokens, light and dark. **Done on `balint-integration` (18 Dec)**: `zeus_lab.ui` (Jinja, served by `zeus-lab serve`): Runs, Run detail with the stage timeline (SVG, a tick per call), Calls explorer, one call with prompt, answer and citing rows, Files with contract results, a file viewer; MVP criterion 3 (a wrong column shows as a failed check on the run page, with the file) is tested; 4 tests; the Launch and Jobs pages came with 2.4 | 4-5 days |
| 2.7 | Deployment | Docker Compose `stable` and `dev`, Caddy, login, backups, disk alerts; on the machines chosen after the survey (Faramir, a database on Orc, Elrond) | 2 days |
| 2.8 | Sandbox | Gena's sandbox on Elrond: gateway token with budget, read-only copies of the stores, draft evidence folder | 1-2 days |

**Total**: 18-25 person-days. **Done when**: the six acceptance criteria of [05](05_PLATFORM_SPEC.md),
section 9 hold.

## 6. Phase 3: speed and shared stores (weeks 3-6)

| # | Task | Effort | Owner (suggested) |
|---|---|---|---|
| 3.1 | Literature quick wins Q1-Q7 ([03](03_LITERATURE_PERFORMANCE.md), 3.1), starting with Q1 (measure) and Q2 (thinking off for extraction), with the quality gate of [03](03_LITERATURE_PERFORMANCE.md), 5 | 3 days | Levente, with a developer |
| 3.2 | Medium changes M1-M3 (cascade, relevance ranking, two providers) | 3-5 days | Levente, Gena |
| 3.3 | Evidence store: joint schema `evidence_store@1.0` (Levente's coding + Gena's records), storage layout, versioning, publish step; both builders write to it; S1 and S3 read a pinned snapshot | 5-8 days | Levente, Gena, a developer |
| 3.4 | Bulk abstract corpus for the sandbox (OpenAlex pages with abstracts through the HTTP cache, stored once) | 2 days | a developer, Gena |
| 3.5 | Scorer service on a GPU host, client in S14; idea grader behind the same service | 2-3 days | Gena |
| 3.6 | Platform phase-2 pages: Module playground, Compare, Evidence store, Sandboxes, Models, Resources, Releases | 5-7 days | a developer |

**Done when**: a pipeline run's S1 and S3 take minutes from a store version; a middle-tier field build runs as
a background job in under 2 hours (target, to confirm after Q1); Gena's agents run on the bulk corpus inside
their budget.

## 7. Phase 4: the AI Scientist v1 (weeks 5-8)

| # | Task | Effort | Owner (suggested) |
|---|---|---|---|
| 4.1 | First live end-to-end runs (small config, then the full one of [06](06_COMPUTE_AND_DEPLOYMENT.md), 3.1) on two studies (affective polarization, prejudice towards immigrants); fix what breaks | 3-5 days | integration maintainers, all |
| 4.2 | **Selection policy** across the idea reviewers (rubric, evidence-based, novelty, ethics, pairwise BT, idea grader): which gates are hard (ethics), which scores combine and how, tie rules, a written rationale per selected idea | 2-3 days + discussion | owners, Attila, Yujin |
| 4.3 | **S13 results paper** (new module): starts from the registered report (S8), adds results from S12 (tables, figures from `plots.py`), Bayes factors, the bibliography from the evidence store, limitations of silicon samples; LaTeX through the existing template; PDF | 5-8 days | Max, with a developer |
| 4.4 | **S14 review loop**: citation scorer score per draft; an LLM manuscript review panel (agu's dimensions and agreement statistics adapted from ideas to manuscripts); one revision round | 3-5 days | Gena, Attila |
| 4.5 | **Silicon validation**: a real population file for S10; replication of published survey experiments with known effects as a benchmark; agreement of silicon and human effect directions and sizes | 5-10 days (research) | Levente, Bálint, Yujin |
| 4.6 | Documentation: `css-tk-mkdocs` pipeline pages ([09](09_MKDOCS_UPDATE.md)), module pages generated from `module.yaml` | 1-2 days | a developer |
| 4.7 | Release `zeus-v1.0`, PR from `balint-integration` to `main`, owners' review | 1 day | integration maintainers, owners |

**v1 is done when** a release on the platform takes a study definition through S0-S14 with live models, on
the TK machines, with every call traced; produces ideas, reviews, a chosen design, a silicon experiment, its analysis,
a results paper and its review; the same release passes the mock run in CI; and the owners have merged it into
`main`.

## 8. Effort summary

| Phase | Person-days | Of which developers | Of which module authors and researchers |
|---|---|---|---|
| 0 | 3-4 | 1-2 | 2 |
| 1 | 10-14 | 7-10 | 3-4 (reviews, porting their own changes) |
| 2 | 18-25 | 18-25 | 0-1 |
| 3 | 20-28 | 10-14 | 10-14 |
| 4 | 20-34 | 6-10 | 14-24 |
| **Total** | **71-105** | **42-61** | **29-45** |

Ranges are estimates for people who know the code; the lower end assumes decisions are taken on time and
the shared models are available.

## 9. Decisions needed

| # | Decision | Recommendation | Where argued | Needed by |
|---|---|---|---|---|
| D1 | Integration branch `balint-integration` and its two maintainers | yes; two named people | [07](07_GOVERNANCE.md), 3 | phase 0 |
| D2 | Platform in a new private repository `css-tk-zeus-lab` | yes | [04](04_TARGET_ARCHITECTURE.md), A1 | phase 2 |
| D3 | Platform placement (no large VM exists) | Faramir for the platform, a database and storage on Orc, Elrond for the sandbox; confirmed by the survey | [06](06_COMPUTE_AND_DEPLOYMENT.md), 2 | phase 2 |
| D4 | Gateway: LiteLLM or own proxy | one-day spike, then decide | [04](04_TARGET_ARCHITECTURE.md), A4 | phase 2 |
| D5 | Home of Levente's workflow | own repository or pinned orphan branch; **provisionally the pinned orphan branch** (1.8), until Levente decides | [07](07_GOVERNANCE.md), 3.1 | phase 1 |
| D6 | R and Python (was: scope of parity) | one implementation, in Python; R code joins as a contract module or is ported once and replay-checked; `r/` frozen after the first port (1.0); no R-to-Python compiler in the build | [07](07_GOVERNANCE.md), 6 | phase 0 |
| D7 | One embedder for the evidence store (embeddinggemma through Bifrost, or a CPU model on the platform host); `embedding_novelty` keeps gte-base | embeddinggemma through Bifrost (already used by `map_search`), with a CPU fallback | [07](07_GOVERNANCE.md), 5.2 | phase 3 |
| D8 | Joint evidence schema and who publishes versions | Levente and Gena write `evidence_store@1.0`; an owner publishes | [04](04_TARGET_ARCHITECTURE.md), 3.4 | phase 3 |
| D9 | Default literature tier in pipeline runs | `fast`; middle and slow as background builders | [03](03_LITERATURE_PERFORMANCE.md), Q7 | phase 1 |
| D10 | Idea selection policy across reviewers | ethics as a hard gate; then a documented combination | section 7, 4.2 | phase 4 |
| D11 | S13 owner and format | Max; LaTeX from the registered-report template | section 7, 4.3 | phase 4 |
| D12 | Population file and validation design | to be proposed by Levente and Bálint | section 7, 4.5 | phase 4 |
| D13 | Internal addresses in the public repository | placeholders | [07](07_GOVERNANCE.md), G-h | phase 0 |
| D14 | PR #2 | code-only PRs to `balint-integration` instead | [07](07_GOVERNANCE.md), 8 | phase 1 |
| D15 | Data outside git: where until the platform's storage exists | private data repository or institute storage | [07](07_GOVERNANCE.md), 7 | phase 0 |

## 10. Risks

| Risk | Likelihood | Effect | Mitigation |
|---|---|---|---|
| The target keeps moving while integrating (branches change daily) | high | merges redone | merge in the order of section 4, one step a day; authors port their own later changes as PRs to `balint-integration`; the weekly promotion slot for the sandbox |
| People keep working on `main`-based branches and ignore `balint-integration` | medium | two lines diverge | after phase 1, new work starts from `balint-integration`; `main` receives only owners' fixes, which flow into `balint-integration` by PR |
| Shared GPUs saturated; GenAI4Science outages | high | slow runs, slow experiments | gateway budgets and fallbacks; evidence store so runs do not re-code the field; replay and fixture modes for development |
| The leaked key is used before it is revoked | medium | cost, quota, terms of use | P0.1 today |
| Scientific decisions (D10-D12) take longer than the code | high | v1 runs end to end but its choices are not defended | take them early in phase 3; the platform's Compare page gives evidence for them |
| Platform work crowds out science | medium | a nice UI, no v1 | the MVP is fixed (six criteria); phase-2 pages only after the MVP |
| One developer on A and B | medium | 8 weeks become 14 | 1.5-2 developers; module authors own their modules' fixtures and contracts |
| The scorer's numbers are not stable (36.1 % / 0.59 in its README vs 0.61 in Gena's contract vs 40 % / 0.62 on the documentation site) | medium | S14 decisions on a moving metric | one model card per checkpoint in `citation-scorer`; the scorer service reports the checkpoint it serves |
