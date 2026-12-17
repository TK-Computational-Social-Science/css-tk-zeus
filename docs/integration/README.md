# Zeus integration: state, architecture and plan

Snapshot of **16 December 2026, 22:21 CET** (last commit read: `Gena_memory_maps` `d1feb11`), revised the same night
(machines, prompts).
Everything below was read from the repository, its 15 remote branches, the two attached repositories
(`citation-scorer`, `agu_idea_review_pipeline`), the design repositories (`science-policy-atlas`,
`elte-tk-rca`), the documentation repository (`css-tk-mkdocs`), the infrastructure survey (`css-tk-discovery`),
the team's machine overview, and two hand-drawn architecture sketches
("AI Scientist Architecture", steps 1-3 and 4-6).

The goal of this folder: one place that says what exists, what the first version of the AI Scientist (a
**survey-experiment pipeline**) needs, how to put the pieces together without breaking anyone's work, how
to give the team a platform for experimenting, and what that costs in effort and compute.

| # | Document | Question it answers |
|---|---|---|
| 00 | [Summary](00_SUMMARY.md) | Executive summary for the owners, decisions needed |
| 01 | [Current state](01_CURRENT_STATE.md) | What is on which branch, who owns it, what changed tonight, what is broken, what is duplicated, what leaked |
| 02 | [Pipeline reference](02_PIPELINE_REFERENCE.md) | The pipeline as it really is: every stage, function (Python and R), branch, input and output file. Corrects the sketches |
| 03 | [Literature review performance](03_LITERATURE_PERFORMANCE.md) | Why `levente/lit-review-v2` runs for hours, with numbers, and how to make it minutes |
| 04 | [Target architecture](04_TARGET_ARCHITECTURE.md) | Layers, components, data flow, decisions (ADR style) |
| 05 | [Platform specification](05_PLATFORM_SPEC.md) | "Zeus Lab": the internal experimentation platform. Traces, runs, module playground, sandbox, UI in TK design |
| 06 | [Compute and deployment](06_COMPUTE_AND_DEPLOYMENT.md) | Which machine runs what (existing TK machines, what is not surveyed), model budgets, storage, security, release process |
| 07 | [Governance and branching](07_GOVERNANCE.md) | Branch model, integration branch, CI, code owners, data out of git, the sandbox rules |
| 08 | [Roadmap](08_ROADMAP.md) | Phases, tasks, effort, order of merges, risks, open questions. How hard it is |
| 09 | [mkdocs update](09_MKDOCS_UPDATE.md) | What is outdated in `css-tk-mkdocs` and the replacement pages |
| - | [mkdocs/pipeline.md](mkdocs/pipeline.md) | Ready-to-copy replacement for `docs/hackathon/pipeline-map.md` in `css-tk-mkdocs` |
| - | [Zeus in diagrams](../ARCHITECTURE.md) | The code on `balint-integration` as it is (after step 1.6): architecture, pipeline, the AI scientist's cycle, what was integrated, what comes next |

## Reading order

- **Owners (Max, Levente)**: 00, 01 (sections 1, 6, 7), 07, 08.
- **Module authors**: 02 (your stage), 04 (section 4, the module contract), 07.
- **Whoever builds the platform**: 04, 05, 06.
- **Levente and Gena**: 03.

## Ground rules used in these documents

- Facts carry their source (branch and commit, file and line). Estimates are labelled as estimates, with the
  assumption behind them.
- No secrets and no internal addresses: **this repository is public**. Machines are named, not addressed.
- Nothing here changes code on anyone's branch. This folder is documentation on
  `balint-integration`, proposed to the owners by pull request. The branch is also the integration branch:
  it carries the phase 0 fixes (P0.3 Michelle's prompts in both packages, P0.5 CI, P0.7 no machine
  addresses) and the first port from R (Michelle's pairwise review in Python, 1.0), and the modules come in
  there one merge commit at a time ([07](07_GOVERNANCE.md), 3).
