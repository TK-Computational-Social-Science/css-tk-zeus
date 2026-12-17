# 01 Current state of css-tk-zeus (16 December 2026, evening)

## 1. Summary in ten lines

1. `main` is v0.2 of Zeus plus three PRs merged today: literature review (#4), report writing (#5) and the
   treatment-review change (#3). **The Python test suite on `main` fails** (`test_prompts_in_sync`), and Michelle's new
   prompts are not in the packages yet, so Michelle's R treatment review cannot run with the default prompts (section 5;
   fixed on `balint-integration`).
2. Ten more branches hold most of the work: about 600 changed files and 280,000 added lines (most of it data). Eight of them fork from `main` at
   `1415b08` and are 15-28 commits behind it. Levente's two literature branches have **no common history** with
   `main` (orphan branches: a separate R project).
3. `ricsi/contract-examples` is the first **integration attempt**: a unified Python orchestrator
   (`zeus-run`, stages setup → concept → ideas → review → treatments → reports), contracts for every module,
   and a static HTML viewer of a run. It **copies** code from five other branches instead of referencing them.
   It stops before the survey experiment itself (sampling, responses, analysis).
4. The same capability exists two or three times: the literature search and coding (Levente in R, Gena in
   Python), the evidence-based idea reviewer (agu repository, Attila's fork, Ricsi's copy), pairwise
   Bradley-Terry (Yujin, Ricsi's copy).
5. **A live API key is in the public repository** (section 7). It has to be revoked today.
6. The literature review (`levente/lit-review-v2`) takes hours because it codes the whole field with a
   reasoning model at three requests at a time ([03](03_LITERATURE_PERFORMANCE.md)).
7. Gena's memory map is the fastest-moving branch (37 commits, the last at 22:21). It is a research
   playground and a data store in one, and it puts large generated data into git.
8. R/Python parity, which the README promises, is broken on `main` and on most branches.
9. `main` is protected by a ruleset (pull request with one approval, no force push, no deletion). There is
   **no CI, no CODEOWNERS and no required status check**.
10. The documentation site (`css-tk-mkdocs`, `docs/hackathon/pipeline-map.md`) describes the plan of
    15 December morning and is outdated in most rows ([09](09_MKDOCS_UPDATE.md)).

## 2. Branch inventory

Heads as of 21:07 UTC. "Ahead/behind" is against `origin/main` (`1763540`).

| Branch | Head | Last commit | Author(s) | Ahead / behind | Forks at | What it is | State |
|---|---|---|---|---|---|---|---|
| `main` | `1763540` | 16 Dec 17:10 | merges by lehorichard | - | - | Zeus v0.2 (R + Python): ideas → review → treatments → design → personas → responses → analysis; + literature review (md), report writing | Python tests red (1 failure); R not run here |
| `Gena_memory_maps` | `d1feb11` | 16 Dec 22:21 | Gennadii Iakovlev | 37 / 21 | `1415b08` | Memory map of affective polarization (879 studies), wiki that changes with every paper, "dreams" that repair the wiki and propose ideas, `map_review.literature_review()`, `map_search` (embedding + BM25), builders in `tools/map_build/` | PR #2 open since 15 Dec; very active |
| `Gena_branch` | `c069d1d` | 15 Dec 18:15 | Gennadii Iakovlev | 24 / 21 | `1415b08` | Earlier maps (3 topics), `citation_predictor.py`, `idea_grader.py`, `served_scorer.py`, `tools/scorer_service.py` (serves the trained idea grader and the paper citation scorer), idea test set | Not updated today; its scorer code is the only client of `citation-scorer` |
| `Gena_idea_test_set` | `f6cd0b1` | 15 Dec 16:58 | Gennadii Iakovlev | 4 / 21 | `1415b08` | 20-idea graded test set (affective polarization), `score_idea_test_set.py` | Superseded by the copies in `ideas_review` and `Gena_branch` |
| `ideas_review` | `d2ddc18` | 16 Dec 17:49 | Attila Gulyás, Bendegúz Váradi | 53 / 21 | `1415b08` | `zeus/idea_scoring/`: **ethical prescreening**, **evidence-based review** (fork of `agu_idea_review_pipeline`), **embedding novelty** (arXiv, 2.06 M abstracts, gte-base), test set | A commit "TO BE DELETED LATER" with test data; large generated data (section 8) |
| `idea-generation` | `6085a43` | 16 Dec 15:07 | Alexander Schäfer | 4 / 21 | `1415b08` | Multi-step idea generation (`propose_mechanisms` → `design_experiments`), novelty re-generation, deduplication, YAML-configured runs (`tools/run_zeus.py`, `configs/`), study registry (`studies/<topic>/study.yaml`), R twin partly updated | Clean; ready for review |
| `Yujin_branch` | `3a9f471` | 16 Dec 10:09 | Yujin J. Jung | 1 / 21 | `1415b08` | `tools/bt_idea_review/`: pairwise Bradley-Terry over ideas (3 judge families, both orders, bootstrap) and reliability checks | Standalone tool; copied into Ricsi's branch |
| `balint/dienes-predictions` | `ce476ea` | 15 Dec 20:31 | Bálint Antal | 1 / 21 | `1415b08` | Ideas state `predicted_effect` and `max_effect`; `check_room()` pilot (step 5a); Bayes factors after Dienes (2019) in `analyze()`; R and Python | Clean; conflicts expected in `steps.py`, `stats.py` |
| `ricsi/contract-examples` | `ba44496` | 16 Dec 17:56 | LR (Ricsi) | 4 / 21 | `1415b08` | Contracts (`contracts/`, 15 YAML), `check_contract.py`, **unified pipeline** (`zeus/unified.py`, `artifacts.py`, `literature.py`, `r_treatments.py`, `idea_scoring/unified_review.py`), vendored copies of Levente's R v1, Attila's reviewer, Yujin's BT; static run viewer (`tools/render_zeus_run.py`, `tools/zeus_run.html`) | The integration prototype. Commit messages carry no description |
| `levente/lit-review-v2` | `c229dd9` | 16 Dec 18:12 | Levente Littvay | 12 / 28 | none | R literature workflow v2: step 1 concept (two parts, tiers fast/middle/slow), step 2 predictor, step 3 link; S2 + OpenAlex + CORE + Europe PMC; resilience, offline test, `CLAUDE.md` | Separate history; runs for hours in middle/slow tier |
| `levente/lit-review-workflow` | `4139457` | 15 Dec 16:00 | Levente Littvay | 4 / 28 | none | v1 of the above | Superseded by v2; v1 is what Ricsi vendored |
| `fix-literature-review-design-claim` | `f40f237` | 16 Dec 17:52 | Levente Littvay | 1 / 0 | `1763540` | One-line correction in `literature_review_affective_polarization.md` | PR #6 open |
| `michelle` | `aed8145` | 16 Dec 16:38 | Michelle | 0 / 15 | merged | Treatment review: ethics filter + pairwise comparison (R) | Merged as PR #3 |
| `report-writing` | `9998eb7` | 16 Dec 16:45 | Max Boiten | 0 / 8 | merged | Registered-report drafts (Python, LaTeX template) | Merged as PR #5 |
| `run-literature-review` | `f1a006b` | 16 Dec 16:34 | Max Boiten | 0 / 19 | merged | Runs the DV literature review into the run folder | Merged as PR #4 |

Pull requests: #1 (14 Dec, Bifrost models) merged; #2 `Gena_memory_maps` open; #3, #4, #5 merged today;
#6 open.

## 3. What happened today, by branch (including the late commits)

**Merged into `main` (16:36-17:10):** #4 literature review on affective polarization (Levente's report as
`literature_review_affective_polarization.md`, plus `run_literature_review_dependent_variable()`),
#5 report writing (`report_writing.py`, `report_writing.txt` in the Python package only, LaTeX template, `REPORT_WRITING.md`),
#3 Michelle's treatment review in R (ethics filter first, then pairwise comparison by two criteria:
faithful activation of the proposed mechanism, exclusion of unintended confounding mechanisms).

**`ricsi/contract-examples`** (15:29 and 17:56; the commits have no message body, so here is what they do):
- `31f7f41` "Add pipeline contracts and validation": 15 contracts in `contracts/examples/`, one per module,
  each pinned to a branch and commit, plus `check_contract.py` and a fixture run.
- `b31eb33` "Implement unified research pipeline": `zeus.unified.run_unified()` and the `zeus-run` command,
  six stages with checkpoints in `manifest.json`, a source-revision table (`SOURCES` in `unified.py`) that
  records which commit of each branch the code was copied from, `artifacts.py` (typed tables, handoff
  validation), `literature.py` (backends `provided`, `fixture`, `r`, `r-mock`), copies of Levente's R
  workflow v1, Attila's reviewer and Yujin's BT.
- `ba44496` "update pipeline code": R treatment generation and pairwise treatment review called from
  Python (`r_treatments.py`, `r/unified_treatments.R`), the static HTML results page
  (`tools/render_zeus_run.py`, `tools/zeus_run.html`), `tools/run_zeus_live`, more tests.

**`levente/lit-review-v2`** (10:51-18:12): OpenAlex reference lists and search, CORE full texts, step 1
part 2 "what explains the concept" with tiers, considerate API use (3 parallel requests, 2 calls per second
to any service, shared back-off), fallback endpoints, TF-IDF or embedding clustering of predictors,
resumable stages, offline test, audit fixes, `CLAUDE.md`.

**`ideas_review`** (all day): Attila: YAML configuration, ethical prescreening, evidence-based prompts,
strength/weakness comparisons in the output, test data for pairwise comparisons (17:49, marked "TO BE
DELETED LATER"). Bendegúz: `embedding_novelty` v2.1 (validated) and v2.2 (identification gate failed,
kept as evidence), top-5 neighbours per idea with arXiv abstracts, `run_pipeline.sh` + `run_config.yaml`,
documentation (`README.md`, `AGENTS.md`).

**`idea-generation`** (12:57-15:07): multi-step generation, YAML-configured runs, deduplication, new prompts.

**`Gena_memory_maps`** (10:29-22:21; 37 commits on the branch in total). The direction of the evening, in order:
- One map of affective polarization replaces the three maps of 15 December; categories come from the
  field's own reviews (`derive_structure.py`), records carry checked quotes.
- A wiki compiled from the map (`wiki.py`), search by meaning and words (`map_search.py`), idea notes.
- 18:34-18:58: two studies had been read from another paper's PDF; re-read. 338 treatments in 132 experiments.
- 19:13: the review module was renamed to `zeus/map_review.py` so that it does not collide with Ricsi's
  `zeus/literature.py`.
- 18:55-20:53: **the wiki changes with every incoming paper** (`take_in`), guarded by scripts (a passage
  stands once, no study falls off a page, new numbers must be printed in the paper); 22 papers (19 of them
  cited by Levente's review and missing from the map) changed 23 pages; a second model (GLM 5.3) compared
  876 stored findings with their abstracts and corrected 25 (+7 by hand).
- 21:00-21:44: **"dreams"** (`dream.py`): a model checks every page against its studies, settles
  contradictions, splits long pages, files uncited studies, searches papers for open questions, proposes
  ideas and checks them against Semantic Scholar. The first repairing dream: 136 sentences corrected, five
  contradictions settled, seven ideas (three found to be already published).
- 21:57-22:05: ideas are compared with the map first; the search warns when its index is older than the map.
- 22:13-22:21 (`a1e35c8`, `d1feb11`): what a dream removed from a wiki page is not filed there again; a dream's new
  pages get a short summary, one list of sources and no question the page already asks (`dream.py`, `wiki.py`, tests).

## 4. The two attached repositories

| Repository | What it is | Inputs → outputs | Where it runs | Relation to Zeus |
|---|---|---|---|---|
| `citation-scorer` | `Qwen/Qwen3.5-9B-Base`, 4-bit, **LoRA rank 16**, reads the full anonymized text of a sociology / political-science article (up to 24,576 tokens) and gives a distribution over 31 citation levels (12-month citations). Journal + year enter only as a training-time prior | anonymized full text → class probabilities, expected count | Trained on two Quadro RTX 8000 (48 GB each), ~11 s per paper in training. Inference needs one GPU with ~12-16 GB at 24k context (estimate) | The **paper reviewer** of the last stage. Gena's `tools/scorer_service.py` (on `Gena_branch`) serves it as `tk-paper-scorer`; `zeus.citation_predictor.predict_run_citations()` calls it. Nothing in the pipeline produces a full paper yet |
| `agu_idea_review_pipeline` | Multi-LLM idea reviewer: 8 anchored dimensions (1-5), CSS weight profile, evidence-first JSON, optional literature grounding (OpenAlex, Crossref, S2), agreement statistics (Spearman, weighted kappa, Krippendorff's alpha), full provenance | `ideas.jsonl` → `reviews_raw.jsonl`, `scores_summary.csv`, `idea_consensus_report.csv`, `inter_model_agreement.json` | CPU; any OpenAI-compatible endpoint | Attila's `ideas_review/evidence_based` is a heavily changed fork (its `run_idea_review.py` has 1,255 lines against agu's 546); Ricsi vendored Attila's fork |

Interim scorer quality, as its README states (12 Dec): text alone explains 36.1 % of the variance of log
citations on 500 held-out papers, rank correlation 0.59. Gena's contract on `Gena_branch` quotes 0.61 on the
3,551 test papers without journal. The two numbers come from different checkpoints; the scorer README should
be updated before anyone cites either.

## 5. Test status

Run in this session on `main` (`1763540`), Python 3, offline:

```
1 failed, 22 passed, 2 skipped
FAILED tests/test_pipeline.py::test_prompts_in_sync
  out of sync: python/src/zeus/prompts/{placebo_generation,treatment_generation,treatment_review,report_writing}.txt
               r/inst/prompts/{placebo_generation,treatment_generation,treatment_review}.txt
```

**How prompts work.** `prompts/` is the single source. `tools/sync_prompts.py` copies it, with `models.yaml`,
into the two packages (`python/src/zeus/prompts/`, `r/inst/prompts/`), because an installed package reads only
its own copy: Python's `read_prompt()` defaults to the package folder, R's to `system.file("prompts", package =
"zeus")`. The test checks that the copies equal the source.

**Cause.** Michelle's newest prompts (PR #3, branch `michelle`, last change `a3a8a04`, 16 Dec 16:00) were
committed to `prompts/` only: `treatment_generation.txt`, `placebo_generation.txt`, `treatment_review.txt`. The
packages still ship the versions from before PR #3. PR #5 put `report_writing.txt` into the Python package only.

**Effect, read from the code** (R was not available here to run it):

| Prompt | Michelle's version (`prompts/`) | Packaged copies | Effect today |
|---|---|---|---|
| `treatment_generation.txt`, `placebo_generation.txt` | new text, same placeholders | old text | both languages generate with the **old** text; syncing is safe |
| `treatment_review.txt` | pairwise: `{{treatment_a}}`, `{{treatment_b}}`; answer `winner_mechanism`, `winner_purity`, `winner` | old rubric: `{{treatment}}` | **R**: Michelle's pairwise `review_treatments()` reads the old packaged prompt and stops ("prompt needs {{treatment}}"): it cannot run with the default prompts. **Python**: still the rubric review; it works now and would fail once the pairwise prompt is synced into its package |

So syncing is what makes Michelle's prompts take effect, and the only thing to protect is the Python rubric
review: it gets its own prompt file (`treatment_review_rubric.txt`) and Michelle's files stay as they are
([08](08_ROADMAP.md), P0.3).

**Fixed on `balint-integration` (17 December), run with Python 3.13 and R 4.3, offline.** Before the fix, on
unchanged code with R installed, Python had 2 failures in 25 (`test_prompts_in_sync`, and the test in which
Python continues an R run, because R stopped), and R had 1: `test-zeus.R:53`, "prompt needs {{treatment}} but it
was not given", exactly as read from the code. The fix:

- `prompts/treatment_review_rubric.txt` holds the earlier rubric, byte for byte the copy Python shipped
  (`1415b08`); only Python's `review_treatments()` reads it. Re-running Python's treatment review on a run folder
  made before the fix makes no new model call and writes an identical `treatment_reviews.csv`.
- `report_writing.txt` moved to `prompts/`; `sync_prompts.py` copied everything. Michelle's three files: no diff
  against `main`; both packages now carry exactly her versions, and the treatment calls of a new run contain her
  text.
- The offline mock of R also answers in the pairwise format (`winner_mechanism`, `winner_purity`, `winner`), and
  the R test checks that every comparison is readable and each idea has one winner. Before, every mock comparison
  was unreadable, so the review "passed" without comparing anything.

After the fix: Python 25 of 25, R 30 of 30; `examples/run_python.py` and `examples/run_r.R` run end to end (R:
180 pairwise comparisons, one winner per idea).

**Where the newest prompts are.** Treatments: Michelle's, on `main` and `michelle` (`prompts/` only).
Ideas: Alexander's last commit on `idea-generation` (`6085a43`, 15:07: `idea_generation`, `propose_mechanisms`,
`design_experiments`, `idea_novelty`, all three copies in sync). `ricsi/contract-examples` carries Michelle's
treatment prompts (the pairwise one renamed `treatment_pairwise_review.txt`, `treatment_generation.txt` with
trailing whitespace removed) and **older** idea prompts (the `77b55df` state of `idea-generation`).

**Parity.** `main`'s README says both languages run every step and continue each other's runs with identical
statistics. After PR #3 `review_treatments()` in R has an ethics filter and a pairwise comparison; the
Python `review_treatments()` is still the rubric review, and `prompts/treatment_review.txt` (shared) changed
under it. Other branches change only one language: `ideas_review`, `Gena_*`, `ricsi/*` and report writing
are Python only; Levente's literature workflow and Michelle's treatments are R only. Parity is a promise the
team has to re-decide ([07](07_GOVERNANCE.md), section 6).

## 6. Duplication and divergence

| Capability | Copies | Consequence |
|---|---|---|
| Literature search + LLM coding of studies | Levente (R, `lit-review-v2`), Gena (Python, `tools/map_build/lit_search.py`, `map_records.py`), agu (`literature_search.py`), Ricsi (vendored R v1) | The same APIs are queried for the same topic by four codes, with four caches; Semantic Scholar's 1 request per second is shared by all of them |
| Coded evidence per study | Levente `explanations_coded.json`, `coded_studies.csv`; Gena `evidence.json`, `findings.csv` | Two schemas for "what did this study find"; Gena's `map_records.py` already reuses "the fields and labels of the literature-review workflow" |
| Evidence-based idea review | agu repo, Attila's fork, Ricsi's copy of Attila's fork | Fixes in one copy do not reach the others |
| Pairwise Bradley-Terry | Yujin (`tools/bt_idea_review`), Ricsi's copy (`idea_scoring/pairwise`), Michelle's pairwise treatment review (R, own code) | Three implementations of one statistical model |
| Embeddings / semantic search | Gena `map_search` (`index/vectors.npy`, embeddinggemma via Bifrost), Bendegúz `embedding_novelty` (gte-base on arXiv), Levente `clustering.R` (embeddings or TF-IDF) | Three indexes, three embedders |
| `literature.py` | Ricsi `zeus/literature.py`, Gena's former `zeus/literature.py` (renamed `map_review.py` at 19:13) | Resolved by rename, which shows the risk |
| Study files | `examples/*/study.yaml` on 5 branches, `python/src/zeus/studies/*/study.yaml` and `r/inst/studies/*` on `idea-generation` and Ricsi | Three versions of `affective_polarization/study.yaml` |

## 7. Security findings (act today)

1. **Leaked API key.** One branch contains a live API key for an external model provider in a configuration
   file, committed on 16 Dec. The repository is public. The exact location was given to the owners directly and
   is deliberately not written here until the key is revoked. **Revoke the key in the provider's portal now**;
   deleting the line does not remove it from history or from forks and clones. Then read keys from `.env` only.
2. **Internal addresses.** The internal gateway address appears in 4 files on 14 of the 15 branches
   (`README.md`, `models.yaml`, `.env.example`, `python/src/zeus/models.yaml`, ...). It was written when the
   repository was private. Levente's `CLAUDE.md` already says to keep it out. Decide whether to replace it
   with a placeholder (the address is reachable only from the TK network, so the risk is reconnaissance,
   not access).
3. **No secret scanning in the pipeline of work.** Public repositories get GitHub secret scanning and push
   protection for free; turn both on, and add a `gitleaks` check to CI ([07](07_GOVERNANCE.md)).
4. Keys in agents' hands: Gena's agents (OpenClaw subagents) and Claude/Codex sessions commit to this
   repository. The safest fix is that they never hold provider keys at all: the platform's model gateway
   holds them ([04](04_TARGET_ARCHITECTURE.md), section 3.2).

## 8. Repository weight

Generated data is committed next to code. Largest additions against `main`:

| Branch | Files | Lines added | Largest items |
|---|---|---|---|
| `ideas_review` | 94 | 140,252 | `embedding_novelty/index/concepts.json` (116,712 lines), `anchors_placebo.npy` (11 MB), `draft.pdf` (2.7 MB) |
| `Gena_memory_maps` | 159 (58 of them wiki pages) | 64,544 | `evidence.json` (23,935 lines), `conclusions.json` (10,079), `index/vectors.npy` (3.4 MB), `dreams/*/dream.json` (1,600-2,000 lines each) |
| `Gena_branch` | 137 | 58,483 | three maps' `evidence.json` (12k lines each), `references.bib` |

Every merge of such a branch makes every clone heavier for good. Rule proposed in [07](07_GOVERNANCE.md):
code and small fixtures in git, data in a versioned data store.

## 9. The hand-drawn sketches against the code

The sketches ("AI Scientist Architecture", 1-3 and 4-6) are closer to the code than the mkdocs page. Corrections:

| Sketch | Code | Correction |
|---|---|---|
| "Write" under 4-6, `report_writing.py`, "ideas.csv input → reports, LaTeX sablon" | `report_writing.generate_reports()` writes a **registered-report draft per idea**: title, introduction, theory with one hypothesis, methods. It runs before data exist | It is a pre-data proposal, not the paper. **No module writes the results paper.** That is a gap (stage S13 in [02](02_PIPELINE_REFERENCE.md)) |
| "Review: R: citation_scorer, R: agu-idea-review pipeline" | agu reviews **ideas**, not papers; the citation scorer reviews **full papers**. Attila's fork of agu is already the idea reviewer | Paper review today = citation scorer only. An agu-style manuscript reviewer (agu's sibling CJSSP manuscript pipeline, mentioned in its METHODOLOGY.md) is not in any repository we have |
| "deprecated? generate_treatment()" | `generate_treatments()` is live in both languages; the R version (Michelle's prompts) is the one Ricsi's pipeline calls (`treatment_backend: r`) | Not deprecated; the Python twin is behind |
| "treatment ranking? (branch) B: ?" | Michelle's pairwise treatment review (merged in R), Ricsi's `prompts/treatment_pairwise_review.txt` | Branch: `michelle` (merged) and `ricsi/contract-examples` |
| "literature_text (key_papers.bib) ? hova jön?" | `REPORT_WRITING.md`: "TODO: add a literature review on the mechanism and pass it to the prompt"; BibTeX handling commented out (`9998eb7`) | It goes into (a) idea review as evidence and (b) report writing as the mechanism review with the bibliography. Neither consumes it yet; see [02](02_PIPELINE_REFERENCE.md), S3 |
| Step 3 output "9 fájl + 3" | Levente step 3 writes `report.md`, `result.json`, `generated.json`, `coded_studies.csv`, `candidates.csv`, `key_papers.bib`, `coded_papers.json`, `synthesis.json`, `search_meta.json` | Matches; `all_papers.csv` is step 1/2, `coded_studies.csv` is step 3 |
| "Sampling: population.py, load_population(), sample_personas(), render_persona()" | Correct (`main`) | Plus `check_room()` (Bálint, step 5a) before responses |
| "Analyze: stats.py analyze(), plots.py plot_results()" | Correct (`main`) | Plus Bayes factors (Bálint's branch) |
