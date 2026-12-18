# 07 Governance: branches, integration, CI, ownership, data

The aim: ten people and several agents work in parallel, nothing they push breaks the shared platform or
another person's work, and the owners (Max, Levente) decide what becomes `main`. Everything here can be set
up with GitHub settings and files the owners control; nothing needs a new tool.

## 1. Facts today (16 December, evening)

| Item | State | Source |
|---|---|---|
| Rules on `main` | One ruleset, "DO-NOT-PUSH-TO-MAIN" (created 15 Dec 09:02): pull request required with **1 approving review**; no force push; no deletion. **No bypass actors, no required status checks, no code-owner review** | `GET /repos/.../rulesets/29565362` |
| Classic branch protection | off | `GET /branches/main/protection` |
| Rules on other branches | none: anyone with write access can push, force-push or delete any other branch, including someone else's | rulesets list |
| CODEOWNERS | none | no `.github/` on `main` |
| CI | none | no `.github/workflows/` on any branch |
| Secret scanning, push protection | not reported as enabled (`security_and_analysis` is empty for the API) | `GET /repos/...` |
| Who merged | #3, #4, #5 (16 Dec) by `lehorichard`; #1 (14 Dec) by `antalbalint97` | pull request records |
| Rights | the account this analysis ran under (a team member, not an owner) has **admin** rights on the repository | `GET /repos/...` → `permissions` |

What this means:

- **"Only Max and Levente merge into `main`" is a convention, not a setting.** Today, anyone with write access
  can merge any pull request into `main` once one other person with write access has approved it. Today's
  merges were done that way, correctly, but nothing enforces it.
- Nothing stops a red build from being merged: there is no build. The suite on `main` is red now
  ([01](01_CURRENT_STATE.md), section 5).
- Any branch can be overwritten by anyone with a force push. With agents committing to the repository, this is
  the most likely way to lose work.

## 2. Principles

1. **`main` is what the owners have accepted.** It moves rarely, through one reviewed pull request per
   milestone, and is always green.
2. **One integration branch is where work meets.** It is protected, CI must be green, and it is deployed to the
   platform's `dev` instance on every merge. People merge into it often and in small pieces.
3. **Personal branches are free.** No rules beyond "do not delete or rewrite someone else's".
4. **The sandbox lane is never merged.** Exploration (Gena's maps and agents, anyone's experiments) lives on
   sandbox branches and in sandbox folders (Elrond for Gena). What proves itself is promoted by a new, reviewable pull
   request.
5. **Code in git, data in stores.** Generated data does not go into the public repository's history.
6. **One source of truth per capability.** A capability has one home; other copies are deleted or reduced to
   a call.
7. **The platform runs releases, never branch heads.** A push can break a branch; it cannot break a running
   system ([06](06_COMPUTE_AND_DEPLOYMENT.md), section 5).

## 3. Branch model

```mermaid
flowchart LR
  subgraph TOPIC["Topic branches (authors, agents)"]
    T1["idea-generation"]
    T2["ideas_review (code)"]
    T3["balint/dienes-predictions"]
    T4["ricsi/..."]
    T5["feat/module-what"]
    T6["claude/*, codex/*"]
  end
  subgraph SANDBOX["Sandbox lane (never merged)"]
    S1["Gena_memory_maps<br/>(or sandbox/gena/*)"]
    S2["sandbox/name/*"]
  end
  INT["balint-integration<br/>CI on every push;<br/>protected once G5 is on"]
  MAIN["main<br/>owners only"]
  TAG["tags zeus-v1.0-rc1, ...<br/>release manifests"]
  LIT["Levente's R workflow<br/>(own history: own repo<br/>or pinned orphan branch)"]

  T1 & T2 & T3 & T4 & T5 & T6 -->|PR, module owner review| INT
  S1 & S2 -.->|"promotion: new PR,<br/>code + fixture only"| INT
  INT -->|PR at milestones,<br/>owner review| MAIN
  INT --> TAG
  MAIN --> TAG
  LIT -.->|pinned by commit<br/>in the release manifest| TAG
```

| Branch | Purpose | Who pushes | Who merges into it | Required to merge | Deployed |
|---|---|---|---|---|---|
| `main` | accepted state | nobody directly | Max, Levente | PR from `balint-integration`; approval of an owner (code-owner review); CI green | `stable` releases are cut from it |
| `balint-integration` | where work meets for v1 | for now Bálint (see below); later nobody directly | for now Bálint; later integration maintainers (two people named by the owners) | for now: one merge commit per source branch, CI green after it; later a PR with the approval of the owner of each touched module (CODEOWNERS) | later: `dev` instance on every merge; nightly mock run |
| topic branches (`idea-generation`, `feat/...`, existing names) | one change or one module | the author (and their agents) | - | nothing; CI runs on every push and PR | - |
| `claude/*`, `codex/*` | agent sessions | the session | - | nothing; never targets `main` | - |
| `sandbox/<name>/*`, `Gena_memory_maps` | exploration | the owner of the sandbox and their agents | never merged | - | the person's sandbox container |
| tags `zeus-v*` | releases | integration maintainers | - | release manifest checked by CI | `stable` |

**Naming.** Existing branch names stay (renaming breaks people's local setups and open PRs). New branches:
`feat/<module>-<what>`, `fix/<what>`, `sandbox/<name>/<topic>`. Agent sessions keep their tool's prefix.

**Why `balint-integration` and not `main` directly.** The owners want to review milestones, not every prompt
change; module authors need to merge several times a day; the platform needs a branch that is green and
moves. One protected branch between the two gives each side what it needs. When v1 is accepted, `main`
catches up by one PR and the next integration branch starts from it.

**Now (17 December 2026).** The integration branch is `balint-integration`, created from `main` on 16 December. It
is not protected yet (rulesets need an admin, G5), and the owners have not named maintainers. Until then Bálint
integrates: each source branch comes in as **one merge commit** whose message names the source commit, what was
taken and what was dropped (data never: it goes to the data store); CI must be green after every merge; the
module's author looks at their step. Nobody's own branch is changed. The owners get the result by pull request
after phase 1 ([08](08_ROADMAP.md), 4.7), and it can be split into one PR per source because every source is its
own merge commit.

**Keeping `balint-integration` current with `main`.** Fixes that the owners merge into `main` directly (for
example #6) come into `balint-integration` by a PR from `main`. Never the other way round with a force push.

### 3.1 Levente's literature workflow (separate history)

`levente/lit-review-v2` and `levente/lit-review-workflow` have **no common history** with `main`: they are a
separate R project in the same repository. A trial merge at the repository root conflicts in `.env.example`,
`.gitignore` and `README.md` and would mix two projects' files.

| Option | How | For | Against |
|---|---|---|---|
| **(a) Own repository** (recommended) `css-tk-litreview` (or keep the orphan branch as its home) | the workflow keeps its history and its `README`/`CLAUDE.md`; Zeus has a module manifest and a thin adapter (`Rscript` with the run folder, as Ricsi's `r_treatments.py` does); the release manifest pins its commit | no conflict ever; Levente keeps full control; it is also a builder of the evidence store ([04](04_TARGET_ARCHITECTURE.md), 3.4), not only a pipeline step | two repositories to pin |
| (b) Subtree in a subfolder | `git subtree add --prefix=modules/literature_r origin levente/lit-review-v2` (keeps history) | one repository | updates go through `git subtree pull`; every v3 change is a Zeus PR |
| (c) Copy (as Ricsi did with v1) | files copied into `python/src/zeus/literature_r` | simple | the copy is already outdated (v1 vs v2); this is the duplication to remove |

Under (a) and (b) the vendored copy on `ricsi/contract-examples` (`python/src/zeus/literature_r`) is not
merged.

## 4. CI: what every pull request is checked against

GitHub Actions, free for public repositories. Each job is a required status check on `balint-integration`
(and on `main`) once it is green on `balint-integration`.

| Job | What it runs | Time | From phase |
|---|---|---|---|
| `python-tests` | `pip install -e python[dev]`, `pytest -q` (offline; network tests skipped) | ~1 min | 0 |
| `r-tests` | `r-lib/actions/setup-r`, install the package, `testthat`; Python continuing an R run; both examples with mock models (until `r/` is frozen, section 6) | ~5 min (cached) | 0 |
| `prompt-sync` | `python tools/sync_prompts.py --check` (also part of `pytest`; a separate job makes the cause obvious) | seconds | 0 |
| `secrets` | `gitleaks` on the files and on the commits of the push or PR | seconds | 0 |
| `hygiene` | no file over 1 MB outside `fixtures/` (allowlist for exceptions); no `*.npy`, `*.parquet`, `*.pdf`, `*.pkl` outside `fixtures/`; no IPv4 address (except loopback and the documentation ranges); no `api_key:` / `sk-` values in YAML or JSON | seconds | 0 |
| `contracts` | `python tools/check_contract.py` on every module fixture against its contract (Ricsi) | < 1 min | 1 |
| `mock-e2e` | `zeus-run --mode mock --through S12` on the fixture study; artifacts checked against contracts | 2-5 min | 1 |
| `port-check` | for each module being ported from R: the R version, then the Python version on the same fixture run folder; zero new model calls and the same tables (section 6) | ~5 min | 1 |
| `release` | on tags: build the release manifest (commits of all modules and of the platform), the images, the environments | ~10 min | 2 |

The first workflow is on `balint-integration` (17 December): `.github/workflows/ci.yml`, with the jobs
`prompt-sync`, `hygiene`, `secrets`, `python-tests` (Python 3.10 and 3.13) and `r-tests`. It differs from the first
sketch in three ways:

- `secrets` runs the gitleaks binary (pinned version, checksum checked) on the files and on the commits of the push
  or pull request. The gitleaks GitHub action needs a license key for organization repositories.
- `r-tests` also runs the test in which Python continues an R run (a skipped test counts as a failure, so a broken
  R install cannot pass quietly) and both examples end to end with the mock models.
- `hygiene` (`tools/check_hygiene.py`) rejects every IPv4 address, not only private ones: the TK machines have
  public addresses, and they belong in `.env` and in the private documentation site.

Step 1.10 (18 December) added `contracts` (every module fixture in `fixtures/` against its contract, as
`contracts/fixtures.yaml` pairs them), `mock-e2e` (`zeus-run examples/zeus_mock.yaml` from the study to the analysis,
then fresh fixtures from `tools/make_fixtures.py`, checked again) and, with 1.8, `literature-workflow` (Levente's
offline test at the pinned commit). `port-check` is the replay step of `r-tests`: Python continues an R run with zero
new model calls.

**Mock mode makes CI possible.** Zeus's `mock-a/b/c` models, Levente's `LLM_MOCK=1` and Ricsi's `r-mock`
backend mean every stage can run in CI without a model and without a key. The rule from
[04](04_TARGET_ARCHITECTURE.md), section 4 (every module supports `mock`) is what keeps CI meaningful.

## 5. Code ownership and one source of truth

### 5.1 CODEOWNERS

GitHub reads `CODEOWNERS` **from the base branch of a pull request**. That gives two different files for
the two protected branches:

- on `main`: every path is owned by the owners, so every PR into `main` needs Max's or Levente's approval;
- on `balint-integration`: paths are owned by the module authors, so a change to a module needs its author's
  approval and the integration maintainers merge.

```
# .github/CODEOWNERS on balint-integration   (proposal; handles to be filled in by the owners)
*                                                @<integration-maintainers>
/contracts/                                      @<ricsi> @<integration-maintainers>
/prompts/idea_generation.txt                     @<alexander>
/prompts/propose_mechanisms.txt                  @<alexander>
/prompts/design_experiments.txt                  @<alexander>
/python/src/zeus/idea_scoring/evidence_based/    @<attila>
/python/src/zeus/idea_scoring/ethical_prescreening/  @<attila>
/python/src/zeus/idea_scoring/embedding_novelty/ @<bendeguz>
/python/src/zeus/idea_scoring/pairwise/          @<yujin>
/prompts/treatment_*.txt                         @<michelle>
/r/R/treatments*.R                               @<michelle>
/python/src/zeus/report_writing.py               @<max>
/python/src/zeus/templates/                      @<max>
/python/src/zeus/memory_map.py                   @<gena>
/python/src/zeus/map_review.py                   @<gena>
/python/src/zeus/map_search.py                   @<gena>
/tools/map_build/                                @<gena>
/python/src/zeus/stats.py                        @<balint> @<levente>
/r/R/stats.R                                     @<balint> @<levente>
/models.yaml                                     @<integration-maintainers>

# .github/CODEOWNERS on main
*                                                @<max> @<levente>
```

A GitHub team (for example `zeus-owners`, `zeus-integration`) is easier to maintain than a list of handles,
and is also what a ruleset bypass list needs (section 11).

### 5.2 One home per capability

| Capability | Copies today ([01](01_CURRENT_STATE.md), 6) | Home in v1 | What happens to the others |
|---|---|---|---|
| Literature search and coding of studies | Levente (R v2), Gena (`map_build`), agu (`literature_search.py`), Ricsi (R v1 copy) | **Evidence store builders**: Levente's workflow and Gena's `map_build`, writing one joint schema (`evidence_store@1.0`) | agu's and Zeus's modules read the store; Ricsi's copy of R v1 is not merged; agu's own search stays only in the agu research repository |
| Evidence-based idea review | agu repository (`run_idea_review.py`: 546 lines), Attila's fork (`ideas_review`: 1,255 lines), Ricsi's copy (630 lines) | **Attila's fork in `css-tk-zeus`** (`python/src/zeus/idea_scoring/evidence_based/`) | Ricsi's unified review imports it instead of copying it; the agu repository stays the research upstream and says so in its README |
| Pairwise Bradley-Terry | Yujin's tool, Ricsi's copy, Michelle's R pairwise | **one Python implementation** (`idea_scoring/pairwise`, from Yujin's code, owner Yujin); Michelle's R code stays for treatments and is checked against it on a fixture | Ricsi's copy replaced by an import |
| Idea generation | `idea-generation` (6085a43) and Ricsi's snapshot of it (77b55df) | **`idea-generation`** | Ricsi's copy of the same files is dropped when `ricsi/contract-examples` is merged (section 9) |
| Report writing | `main` (PR #5) and Ricsi's earlier copy of `report_writing.py` | **`main`** | Ricsi's changes ported onto `main`'s file |
| Study definitions | `examples/*/study.yaml` (5 branches), `python/src/zeus/studies/`, `r/inst/studies/` | **`studies/<topic>/study.yaml` at the repository root**, copied into both packages by `sync_prompts.py` (as prompts are) | old paths removed in one PR |
| Prompts | `prompts/` + two packaged copies; Ricsi's renamed copy of Michelle's review prompt (`treatment_pairwise_review.txt`) | **`prompts/`** (unchanged rule: the copies are generated). In every prompt conflict the newest authors' versions win: Michelle's treatment prompts (`main`) and Alexander's idea prompts (`idea-generation`, `6085a43`), under their current names | CI enforces the sync; Ricsi's renamed and older copies are dropped |
| Contracts | `contracts/` (Ricsi) | **`contracts/`** | - |
| Embeddings | `map_search` (embeddinggemma), `embedding_novelty` (gte-base), `clustering.R` | one embedder for the evidence store (decision D7 in [08](08_ROADMAP.md)); `embedding_novelty` keeps gte-base (its reference index is built with it) | - |
| Citation scorer client | `Gena_branch` (`citation_predictor.py`, `served_scorer.py`, `tools/scorer_service.py`) | **as is, owner Gena**; the model and training stay in `citation-scorer` | - |

## 6. One language for the pipeline (R and Python)

**Today.** `main`'s README promises that both languages run every step and can continue each other's runs with
identical statistics. That held at v0.2 (12 December). Since then R's treatment review has become an ethics check
plus pairwise comparison (PR #3) while Python's is still the rubric review; steps 0b and 7 exist in Python only;
most branches change one language only ([01](01_CURRENT_STATE.md), section 5). Every change has to be written
twice, and the half that is not written is where the pipeline breaks: P0.3 was such a break.

**Decision D6 (proposed by Bálint, 17 December; the owners decide with the R authors, P0.11).** The pipeline has
one implementation, in Python. R stays a language people may work in; it stops being a second copy of the
pipeline. Until the decision is taken nothing changes for anyone's R code.

| What | Rule |
|---|---|
| Pipeline code: stages S0-S14, the orchestrator, the contract tools, the platform | **Python only.** Each stage has one implementation; nothing is kept in sync in a second language |
| Prompts, `models.yaml`, study files | unchanged: shared, one folder, packaged copies generated (CI `prompt-sync`) |
| Run folders | unchanged: plain CSV and JSONL, so anyone can analyse a run in R or Excel without the pipeline |
| A new step or method written in R | welcome; it joins in one of two ways. **(a) Contract module:** the R code reads and writes the files of its contract, and the orchestrator runs it with `Rscript` (Ricsi's `r_treatments.py` pattern); CI checks its outputs against the contract on a fixture, so a change in it cannot break other stages unnoticed. **(b) Port:** it is translated once into Python and checked against the R version (below); from then on the Python code is the one that changes |
| Using the pipeline from R | by reading the run folder, or by calling the Python package through `reticulate` |
| The R package `r/` | **frozen** once Python can do everything it does (true on `balint-integration` since the first port, [08](08_ROADMAP.md), 1.0); afterwards a thin `reticulate` wrapper, or removed. Its tests and the cross-language CI test run until then |
| Levente's literature workflow | a contract module with its own history (section 3.1); it is large, and porting it is not planned |

**Why not an R-to-Python compiler.** The wish behind the decision is "whatever language people write in, the
pipeline gets Python". No mature open-source tool does that (December 2026). `rhyton` (PyPI) parses R with
tree-sitter but covers expressions and simple functions only, and its last release is from 2023. `r2py`
(`github.com/bkam235/r2py`, MIT) translates with language models and checks the result by running both versions;
it calls itself a research prototype and works one script at a time. R is hard to translate mechanically because
of its non-standard evaluation (dplyr), its `NA` and recycling rules, factors, and packages without a Python
counterpart (lme4, fixest). A model-made translation repeated on every change would make a stage change whenever
someone's R code changed, which is the breakage this decision is meant to stop. So translation happens once per
module, is reviewed, and is checked by running both versions.

**How a port is done and checked.**

1. The R module has a fixture (the input files of its contract) and runs with the mock models.
2. An agent or a tool writes the Python version (`r2py` can be tried); the module's author reviews it.
3. **Replay check.** The R version runs on the fixture; then the Python version runs on the same run folder. Both
   languages compute the same cache key for the same call (`cache_key`, tested in both), so the Python version
   must make **zero new model calls**, which proves it sent exactly the same messages, and must write the same
   tables (compared as data, numbers within a tolerance). The cross-language test already does this for the
   whole pipeline (Python continues an R run: zero new calls, statistics equal to 1e-9), and P0.3 used the same
   check within Python (zero new calls, identical `treatment_reviews.csv`). The CI job `port-check` (section 4)
   runs it for every module being ported.
4. Steps that draw random numbers cannot be compared by replay across languages, because R's and Python's random
   generators differ (persona sampling is one). They are compared on their statistics, or both versions read the
   same sample file.
5. After the port the R version leaves the pipeline; it can stay in its author's sandbox. Later changes are made
   in Python. An author who prefers R can write a change in R in the sandbox, and it comes in the same way: ported,
   reviewed and replay-checked.

**The first port.** Michelle's pairwise treatment review (`review_treatments()` in `r/R/steps.R`, PR #3) is the
pilot ([08](08_ROADMAP.md), 1.0). It draws no random numbers (every ordered pair of an idea's texts, for every
reviewer and replicate), so the replay check applies in full, and it closes the one gap between the two packages.
After it `r/` is frozen, and Bálint's Bayes factors and Dienes predictions (1.4) are merged in Python only.

**Done on `balint-integration` (17 December).** Python's `review_treatments()` is the port. In the cross-language
test R runs the pipeline and Python repeats the treatment generation, the review and the design on the same folder:
zero new calls, and the same `treatment_reviews.csv`, `treatment_ranking.csv` and `design.csv`. The same held with
one text flagged in the cached ethics answers (one reviewer's flag excludes it in both languages). Changing one
character of the ethics message, or the weight of a tie, makes the test fail. A test with a scripted reviewer
covers what the mock models never answer (an unreadable answer, a lowercase tie, an idea with one text) without R.

## 7. Data out of git

**Why.** The repository is public and every clone carries its full history. Three branches would add about
260,000 lines and several binary files ([01](01_CURRENT_STATE.md), 8). Full texts and publisher-API data
cannot be published at all (publisher terms). Git LFS on a public repository costs bandwidth per clone and does
not solve the terms.

**Rule.**

| Allowed in git | Not in git | Where it goes instead |
|---|---|---|
| code, prompts, contracts, configs, study definitions | run folders (`runs/`) | the platform's run store (durable storage); a run worth citing is exported as a release asset or Zenodo record |
| fixtures: small inputs and expected outputs per module (target < 200 KB each) | memory maps (`evidence.json`, `conclusions.json`, `index/`, `dreams/`, wiki pages generated per paper) | the evidence store (`/srv/zeus/evidence/<field>/<version>/`); until the platform's storage exists, a **private** data repository (`css-tk-zeus-data`) or the institute's storage |
| documentation, small example outputs for documentation | embedding indexes (`*.npy`, parquets, `concepts.json` of 116,712 lines), model weights | corpora on durable storage; the novelty index is downloaded by a script with a checksum |
| test sets that are part of a method (the 20-idea graded set) | PDFs, full texts, `draft.pdf` | full texts: TK machines only; papers: release assets |

**For the branches that already contain data.** Integration takes **code only** (a `git checkout <branch> --
<paths>` or a code-only PR per module, section 9). The data is copied once to the data store with a manifest
(source branch and commit). The original branches stay as they are, as an archive; nobody rewrites their
history. The leaked key ([01](01_CURRENT_STATE.md), 7) stays in its branch's history whatever is done, which is why it
must be revoked ([01](01_CURRENT_STATE.md), 7).

`.gitignore` additions on `balint-integration`: `runs/`, `**/index/*.npy`, `**/*.parquet`, `**/fulltext/`,
`memory_maps/*/dreams/`, `*.pdf` (with `!fixtures/**`).

## 8. The sandbox lane (Gena's playground, git side)

The platform side (container, budgets, gateway token, draft evidence versions) is in
[05](05_PLATFORM_SPEC.md), section 6. The git side:

| Rule | Detail |
|---|---|
| Gena's branch stays Gena's | `Gena_memory_maps` keeps moving as fast as Gena likes, with Gena's agents committing to it. A rename to `sandbox/gena/memory-maps` is optional |
| PR #2 | It targets `main` and mixes code with about 60,000 lines of data. Proposal: close it (or leave it as a discussion) and open **code-only PRs to `balint-integration`**: `memory_map.py`, `map_review.py`, `map_search.py`, `tools/map_build/*` with their tests, plus a 20-study mini map as a fixture |
| `Gena_branch` | Superseded by `Gena_memory_maps` for maps (the two conflict in 10 files, including `memory_map.py` and `evidence.json`). From it, take only the scorer code (`citation_predictor.py`, `idea_grader.py`, `served_scorer.py`, `tools/scorer_service.py`) as one PR |
| Agents | Gena's OpenClaw subagents commit only to the sandbox branch. Branch rules (section 11) stop them from touching `balint-integration` and `main` whatever their token can do |
| Promotion rhythm | A short weekly slot (for example Friday) where the sandbox's stable pieces are proposed as PRs, so the integration branch does not fall weeks behind the sandbox |
| Data | Gena's maps are the first content of the evidence store; the sandbox writes draft versions; publishing a version is reviewed by an owner |

The same lane is open to anyone (Bendegúz's novelty experiments, Yujin's reliability studies).

## 9. Merge plan: what conflicts with what

Trial merges run on 16 Dec 22:10 (`git merge --no-commit` against `main` at `1763540`, and `git merge-tree`
between every pair of branches; nothing was pushed).

### 9.1 Each branch against `main`

| Branch | Conflicts with `main` | Nature | Resolution |
|---|---|---|---|
| `fix-literature-review-design-claim` | none | one line | merge PR #6 as is |
| `Yujin_branch` | none | new folder | merge |
| `balint/dienes-predictions` | none | | merge |
| `Gena_memory_maps` (code part) | none | | code-only PR (section 8) |
| `Gena_branch` (scorer part) | none | | code-only PR |
| `ideas_review` | `python/pyproject.toml` | both sides add to `package-data` (main: `templates/*.template`; branch: the reviewer's prompts and guidelines, `namespaces = true`) | union of both lists |
| `idea-generation` | `python/pyproject.toml`, `python/src/zeus/steps.py` | `package-data` (main: templates; branch: `studies/*/*`); `steps.py`: main added the literature-review step (10 lines), the branch rewrote idea generation | union; keep both functions |
| `ricsi/contract-examples` | `prompts/treatment_generation.txt`, `python/pyproject.toml`, `python/src/zeus/report_writing.py`, `python/src/zeus/steps.py`, `r/R/steps.R` | the branch carries earlier copies of what `main` got from PR #3 (treatments) and PR #5 (report writing; the two `report_writing.py` differ in about 110 lines) | take `main`'s versions; re-apply Ricsi's intended changes on top, together with Ricsi |
| `levente/lit-review-v2` | (unrelated histories) `.env.example`, `.gitignore`, `README.md` | separate project | not merged at the root (section 3.1) |

### 9.2 Branches against each other

| Pair | Conflicting files | Reading |
|---|---|---|
| `idea-generation` x `ricsi/contract-examples` | 16: the three idea prompts in `prompts/` and both packaged copies, `llm.py`, `steps.py`, `pyproject.toml`, four tests | Ricsi's branch contains a **snapshot of `idea-generation` at `77b55df`** (14:29; the copies of `test_idea_novelty.py` and `propose_mechanisms.txt` are identical to that commit); Alexander's later commit `6085a43` (new prompts, 15:07) is not in it. Merge `idea-generation` first; drop Ricsi's copies |
| `ideas_review` x `ricsi/contract-examples` | 9: the evidence reviewer's files, its prompts, `llm.py`, `pyproject.toml`, `test_idea_scoring.py` | Ricsi's copy of Attila's reviewer (`run_idea_review.py`, 630 lines) is an earlier state of the current one (1,255 lines). Merge `ideas_review` (code) first; Ricsi's `unified_review.py` imports it |
| `balint/dienes-predictions` x `idea-generation` | 5: idea prompt (3 copies), `steps.py`, `steps.R` | both change the idea prompt and `generate_ideas()`: Bálint adds `predicted_effect` and `max_effect`, Alexander splits generation into two calls. Real conflict of content: the new fields go into `design_experiments.txt` |
| `balint/dienes-predictions` x `ricsi/contract-examples` | 6: same as above plus `llm.py` | resolved by the order (idea-generation, Bálint, then Ricsi) |
| `Gena_branch` x `Gena_memory_maps` | 10, including `memory_map.py`, `evidence.json`, `tools/map_build/*` | `Gena_memory_maps` is the newer line; take only the scorer files from `Gena_branch` |
| `Gena_branch` x `idea-generation`, x `balint`, x `ricsi` | 7-13: idea prompts, `pipeline.py`, `steps.py`, `llm.py`, `study.yaml`, `sync_prompts.py`, `literature.py` | `Gena_branch` also changed the idea prompt and the study files; those changes are not taken (only the scorer files are) |
| `Gena_memory_maps` x `idea-generation`, x `ricsi` | `examples/*/study.yaml`, `README.md`, `tools/sync_prompts.py` | study files move to `studies/` (section 5.2); `sync_prompts.py` extended once for both |
| `ideas_review` x `idea-generation` | `pyproject.toml` | union |
| `Yujin_branch` x anything | none | |

**`llm.py` is the hottest file** (changed on five branches: Gena_branch, balint, idea-generation,
ideas_review, ricsi). It becomes the gateway client in phase 2 ([04](04_TARGET_ARCHITECTURE.md), 3.2); until
then, its changes are merged in the order below and reviewed by one person.

### 9.3 Order

The order that makes every later merge smaller (details and effort in [08](08_ROADMAP.md), phase 1):

1. Fixes on `main` (prompt sync, PR #6), the CI of section 4, and the Python port of Michelle's pairwise review
   (section 6).
2. `idea-generation` (Alexander).
3. `Yujin_branch` (Yujin).
4. `ideas_review`, code only (Attila, Bendegúz).
5. `balint/dienes-predictions` (Bálint), re-placing the new fields in the two-step prompts.
6. `ricsi/contract-examples` (Ricsi): contracts, `check_contract.py`, the unified orchestrator; the branch's copies of
   2, 4, 3 and of report writing are dropped in favour of imports.
7. Gena's code: `Gena_memory_maps` code part, then the scorer files of `Gena_branch`.
8. Levente's workflow as a module (section 3.1).

Each step is one merge commit on `balint-integration` with CI green after it; the module's author looks at it
(section 3, "Now"). Later, with maintainers named, each step is a PR reviewed by the module's author.

## 10. Commits, pull requests, versions

| Item | Rule | Why |
|---|---|---|
| Commit messages | a subject **and a body**: what changed, why, how it was tested, which data or prompts it touches | tonight's commits on `ricsi/contract-examples` ("update pipeline code", "Implement unified research pipeline") carry no body; it took an hour of diffing to say what they do ([01](01_CURRENT_STATE.md), 3) |
| Agent commits | the same; plus a `Co-Authored-By` trailer naming the tool | shows what was generated and reviewed |
| Pull requests | template with: module(s), contract versions touched, fixture updated, mock run result, data moved out | makes review possible for people who did not write the code |
| Contract versions | `name@MAJOR.MINOR`; a removed or renamed column or a changed meaning is a major change; a new optional column is minor. A module declares the versions it implements (`module.yaml`) | the orchestrator and CI refuse incompatible combinations instead of failing in the middle of a run |
| Prompt changes | a prompt is code; a PR that changes a prompt states the expected effect, and from phase 2 links a platform comparison (replay of the old prompt vs live run of the new one on the same fixture) | prompts change results more than most code changes |
| `models.yaml` | changed by PR, reviewed by an integration maintainer; names are the gateway's names | one place to change a model for everyone |
| Releases | tags `zeus-v1.0-rc1`, ...; each with a release manifest (commits of every module repository, prompt and contract versions); a release notes file generated from PR titles | runs record their release; old runs stay reproducible |

## 11. GitHub settings to apply

To be done by an admin of the repository (the owners, or someone they ask). Each item is reversible.

| # | Setting | How | Effect |
|---|---|---|---|
| G1 | Secret scanning and push protection | Settings → Code security → enable both (free for public repositories) | a key in a push is blocked before it lands; existing leaks are reported |
| G2 | Teams | organisation → teams `zeus-owners` (Max, Levente) and `zeus-integration` (the two maintainers) | used by CODEOWNERS and rulesets |
| G3 | `main`: require code-owner review and status checks | edit the existing ruleset: `require_code_owner_review: true`; add `required_status_checks` (`python-tests`, `secrets`, `hygiene`) once CI exists; add `CODEOWNERS` with `* @<org>/zeus-owners` | only an owner's approval lets a PR into `main` |
| G4 | `main`: only owners can merge (optional, stricter than G3) | add a `update` (restrict updates) rule to the ruleset with `zeus-owners` as bypass actor in `pull_request` mode | nobody but an owner can complete a merge, even with approvals |
| G5 | `balint-integration` ruleset | new ruleset: pull request with 1 approval and code-owner review; no force push; no deletion; required status checks | the integration branch cannot be broken by a push |
| G6 | No deletion of any branch except your own work | ruleset on `refs/heads/**` excluding `sandbox/**`, `claude/**`, `codex/**`: `deletion` rule, bypass `zeus-integration` | protects everyone's work from a mistaken or agent-driven delete |
| G7 | No force push on shared branches | ruleset on the existing team branches (`idea-generation`, `ideas_review`, `ricsi/**`, `levente/**`, `Gena_*`, `Yujin_branch`, `balint/**`): `non_fast_forward` | protects history others have pulled; authors who rebase use new branches |
| G8 | Release tags | ruleset on tags `zeus-v*`: creation and deletion restricted to `zeus-integration` | releases cannot be moved |
| G9 | Repository roles | review who has admin; give module authors `write`, agents a fine-grained token with `contents: write` only | fewer accounts able to change the rules |

Example for G5 (REST API, run by an admin):

```bash
gh api -X POST repos/TK-Computational-Social-Science/css-tk-zeus/rulesets --input - <<'EOF'
{
  "name": "integration-v1",
  "target": "branch",
  "enforcement": "active",
  "conditions": {"ref_name": {"include": ["refs/heads/balint-integration"], "exclude": []}},
  "rules": [
    {"type": "deletion"},
    {"type": "non_fast_forward"},
    {"type": "pull_request", "parameters": {
      "required_approving_review_count": 1,
      "require_code_owner_review": true,
      "dismiss_stale_reviews_on_push": true,
      "require_last_push_approval": false,
      "required_review_thread_resolution": false}},
    {"type": "required_status_checks", "parameters": {
      "strict_required_status_checks_policy": false,
      "required_status_checks": [{"context": "python-tests"}, {"context": "secrets"}, {"context": "hygiene"}]}}
  ],
  "bypass_actors": []
}
EOF
```

## 12. Decisions for the owners

| # | Decision | Recommendation |
|---|---|---|
| G-a | An integration branch between topic branches and `main` | yes: `balint-integration`, created from `main` on 16 December; the phase 0 fixes P0.3, P0.5 and P0.7 are on it |
| G-b | Who maintains it | two people named by the owners (one of them close to the unified pipeline, one to the platform) |
| G-c | Enforce "only owners merge into `main`" | G3 (code-owner review) now; G4 only if G3 is not enough |
| G-d | Levente's workflow | own repository or pinned orphan branch (3.1 a) |
| G-e | R and Python | one implementation, in Python; R code joins as a contract module or is ported once and replay-checked; `r/` frozen after the first port (section 6, D6) |
| G-f | Data | out of git; private data repository until the platform's storage exists (section 7) |
| G-g | PR #2 | replace by code-only PRs to `balint-integration` (section 8) |
| G-h | Internal addresses in the public repository | replaced by placeholders on `balint-integration` (P0.7, 17 December); the real values in `.env` and in the private `css-tk-mkdocs` |
