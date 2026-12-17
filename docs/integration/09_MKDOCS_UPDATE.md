# 09 Updating `css-tk-mkdocs`

`css-tk-mkdocs` is the team's documentation site (MkDocs Material, private repository, deployed
automatically). Read for this document: `main` at `485a75d` (PR #3 "Hackathon: pipeline map of the
repositories", merged 15 Dec), `mkdocs.yml`, `docs/hackathon/*`, `docs/reference/machines/*`,
`docs/architecture/10-capacity-and-operational-risks.md`. Nothing in that repository was changed.

## 1. What is outdated

The page `docs/hackathon/pipeline-map.md` (258 lines, a hand-drawn SVG plus tables) describes the plan of the
morning of 15 December: steps 0-6, hackathon focus on 0-3. Two days of work later, most rows are out of date.

| Page says | Now | Change |
|---|---|---|
| Steps 0-6 | Fifteen stages are distinguishable in the code (S0-S14 of [02](02_PIPELINE_REFERENCE.md)), including literature stages, the room check and the results paper | new numbering, with a table mapping old steps to new stages |
| 1 Idea generation: "mechanism, intuition, design as separate fields" needs a change; "literature as input" to build | `idea-generation` (Alexander): two-step generation (`propose_mechanisms` → `design_experiments`), novelty re-generation, deduplication, YAML-configured runs; `main` (PR #4) passes the DV literature review into the prompt | "exists on a branch" / "on main" |
| 2a B: "pairwise prompt → BT scores: **nowhere**, to build" | Built: Yujin's `tools/bt_idea_review` (3 judge families, both orders, bootstrap, reliability checks); a copy in Ricsi's unified review | exists (branch) |
| 2a A/C: Zeus sheet and agu rubric | Plus: Attila's fork of agu as the evidence-based reviewer, ethical prescreening, Bendegúz's embedding novelty (2.06 M arXiv abstracts), Gena's trained idea grader, Bálint's testability rating. Seven reviewers in total | new table of reviewers |
| Novelty: "agu literature search" | Embedding novelty (`ideas_review`) and Gena's map search; agu's search remains as an option | updated |
| 3 Treatment: "pairwise → BT (same code as 2a), to build" | Michelle's treatment review merged in R (PR #3): ethics filter, then pairwise comparison by mechanism fidelity and purity; Python twin out of date | exists (R, main) |
| 4 Sample: "check against real answers" | Unchanged gap; plus Bálint's room check (pilot, S9) before the responses | updated |
| 5 Analyse and write: "literature review, paper: to build" | Literature review: Levente's R workflow (v2, three steps, tiers), Gena's memory maps, PR #4 on `main`. Writing: Max's **registered report (pre-data)** on `main` (PR #5). **The results paper does not exist** | split into S8 (registered report, exists) and S13 (results paper, gap) |
| 5: "Zeus t-tests, figures" | Plus Bayes factors after Dienes (`balint/dienes-predictions`) | updated |
| 6 Review: "citation-scorer (GPU)"; "reviewer, pairwise: needs a change" | Citation scorer client and service on `Gena_branch` (`citation_predictor.py`, `tools/scorer_service.py`); no manuscript reviewer exists in our repositories; agu reviews ideas, not papers | corrected |
| citation-scorer: "about 40 % of the variance, rank correlation 0.62" on 3,551 test papers | The scorer's README (12 Dec) reports **36.1 % and 0.59** on 500 held-out papers (interim); Gena's contract quotes **0.61** on the 3,551 test papers without journal | quote each number with its checkpoint and test set; ask the scorer's authors for one model card |
| css-tk-zeus "v0.2; runs end to end with mock models and with the TK models" | `main` has v0.2 + PRs #3-#5; its Python tests are red (prompt sync); ten branches hold most of the new work; Ricsi's unified pipeline (`zeus-run`) runs S0-S8 with contracts | updated state |
| Repository list | Missing: Levente's literature workflow (orphan branches), Gena's memory maps, Ricsi's contracts and unified pipeline | added |
| "the repositories are private" (`hackathon/index.md`) | `css-tk-zeus` is **public** since 16 Dec | updated; and a warning about secrets and internal addresses in a public repository |
| `agents-and-git.md`: "Nobody merges into `main`"; branches `<name>/<topic>`, `exp/<name>` | Consistent with [07](07_GOVERNANCE.md); missing: the integration branch, the sandbox lane, data out of git | add three rows and one rule |

### 1.1 Machine pages (`docs/reference/machines/`)

The pages are careful about sources, but three things are out of date or missing:

| Page says | Now | Change |
|---|---|---|
| `.28` is the "Bifrost host"; the name Vibe is unconfirmed, and "the team has also said there is no machine by that name" | The machine overview calls it **Vibe**, the site's own deployment runs there under that name (`docker-compose.docs.yml`, `deploy/docs/autodeploy.sh`, documentation site on port 8010), and the team confirms it runs Docker services | name settled: **Vibe**; list the documentation site and the live-models container among its services |
| Hardware column from the machine overview; status "to survey" for Faramir, Orc, Elrond and `.28` | RAM, as the team gave it (December 2026): Monster 192 GB, Elrond 192 GB, Sam, Bilbo and Frodo 128 GB unified each, Orc 64 GB, Faramir about 32 GB (not certain), Vibe 16 GB. **CPU cores** were never measured; Orc has two Xeon E5-2620 v4 (16 cores, 32 threads), and the team estimates about 2x20 for Elrond and 2x6 or 2x8 for Monster. Free disk is not recorded for Vibe, Faramir, Orc and Elrond. The November survey (`css-tk-discovery`, `20261111T180141Z`) covered only Monster, Sam, Bilbo and Frodo, and its collector does not record CPU cores | a "CPU / RAM / free disk" column with the team's RAM, the core estimates marked as estimates, and "not surveyed" elsewhere; the survey guide adds `nproc`, `lscpu`, `free -g` and `df -h` |
| Faramir "agentic components", Orc "Postgres on RAID", Elrond "Gena's pets" | The Zeus integration plan proposes to use exactly these roles: the platform on Faramir, its database and storage on Orc, Gena's sandbox on Elrond ([06](06_COMPUTE_AND_DEPLOYMENT.md), 2) | a "Planned use" line on each of the three pages, marked as a proposal |

## 2. Replacement page

[`mkdocs/pipeline.md`](mkdocs/pipeline.md) in this folder is a complete replacement for
`docs/hackathon/pipeline-map.md`:

- the same purpose (which code does what, where pieces meet), the new stage numbering, and a table that maps
  the board's steps 0-6 to it, so the hackathon board stays readable;
- a Mermaid diagram instead of the hand-drawn SVG (the site bundles Mermaid for offline use:
  `assets/vendor/mermaid`, `pymdownx.superfences` with the `mermaid` fence), so the diagram can be edited as
  text in future PRs; the `.pipeline-map` rules in `assets/extra.css` become unused and can be removed;
- no internal addresses (the file lives in this public repository); where an address is needed it links to
  the site's own pages (`reference/api.md`, `reference/network.md`), which may carry them because the site is
  private.

## 3. Proposed structure of the site

Short term (with the replacement): keep the "Hackathon" section, replace the page, update two rows of
`hackathon/index.md` and the branch table of `agents-and-git.md`.

Medium term (phase 4 of [08](08_ROADMAP.md)): a top-level section for the AI Scientist, next to "Live models":

```yaml
nav:
  - Home: index.md
  - Zeus AI Scientist:
      - Overview: zeus/index.md                 # what v1 is, the stages, the state (from pipeline.md)
      - Stages S0-S14: zeus/stages.md           # 02_PIPELINE_REFERENCE.md, condensed
      - Modules: zeus/modules/                  # one page per module, generated from module.yaml
      - Run the pipeline: zeus/run.md           # zeus-run, configs, modes (live / mock / replay / fixture)
      - Zeus Lab (platform): zeus/lab.md        # how to use the platform: runs, calls, sandbox
      - Literature and evidence store: zeus/evidence.md
      - Branches and releases: zeus/governance.md
  - Hackathon: ...                              # kept as the record of 15-16 Dec
  - Live models: live-models.md
  - ...
```

Module pages generated from `module.yaml` (owner, stage, contract, inputs, outputs, modes, models) stay
correct by construction: a hook in `tools/mkdocs_hooks.py` (the site already has one for Live models) can
read the manifests of the latest release.

## 4. What goes where

| Content | `css-tk-zeus` (public) | `css-tk-mkdocs` (private) |
|---|---|---|
| Pipeline stages, functions, files, contracts | yes (source of truth, next to the code) | condensed view, linking to the code |
| Integration plan, architecture, governance | yes (this folder) | summary and links |
| Machine addresses, gateway URLs, keys' locations | no | yes (reference pages) |
| Capacity, GPU load, model availability | no | yes (architecture, Live models) |
| Platform operations (hosts, backups, deploy) | high level only ([06](06_COMPUTE_AND_DEPLOYMENT.md)) | runbook |

## 5. How to apply

```bash
cd css-tk-mkdocs
git fetch origin && git switch -c zeus/pipeline-update origin/main
cp ../css-tk-zeus/docs/integration/mkdocs/pipeline.md docs/hackathon/pipeline-map.md
```

```bash
mkdocs build --strict
```

```bash
git add docs/hackathon/pipeline-map.md && git commit -m "Pipeline map: S0-S14, state of 16 Dec, all branches"
```

Then a pull request in `css-tk-mkdocs`. In the same PR: in `docs/hackathon/index.md`, the access row
("the repositories are private") and a note that `css-tk-zeus` is public; in `docs/hackathon/agents-and-git.md`,
the rows for `balint-integration` and `sandbox/<name>/*` and the rule "generated data does not go into git".
