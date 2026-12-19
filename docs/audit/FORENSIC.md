# Forensic audit (`zeus.audit`, Python)

The first part of the audit layer ("social scientific discovery with AI, audited"): after a run, the
deterministic statistical checks of the [Forensic Metascience AI Toolkit](https://github.com/The-Metascience-Observatory/forensic-metascience-ai-toolkit)
(the Metascience Observatory) are pointed at what the run wrote and computed. No model is called, so an
audit costs nothing and gives the same answer every time. Every check is a finding in the run folder and
a `tool` span in its trace, so the run graph and later auditors (noosphere) read the audit like any other step.

## What is checked

| Target | Tool (toolkit name) | What a flag means |
|---|---|---|
| `reports/*.tex`, `report.md`, `literature_review*.md` | `statcheck` | an APA-style test (`t(28) = 2.20, p = .036`) whose p does not follow from the statistic and df. In a registered report these are numbers quoted from the literature: a mismatch usually means the writing model misquoted or made one up. A decision error (p on the other side of .05) is `suspicious`; a smaller mismatch is flagged but `indeterminate`. |
| `arm_summary` (per model and arm) | `grim_check`, `grimmer_check` | the mean or SD, at 2 decimals, cannot come from n whole-number answers on the study's 1..k scale. Answer codes are integers by construction, so this is a pipeline bug (parsing, merging, a wrong n), never an honest rounding slip: `impossible`. |
| `analysis` (per comparison with control) | `recalc_stat_to_p`, `check_estimate_ci` | t, df and p, or the difference and its 95% CI, do not agree as they would be printed (t and CI at 2 decimals, p at 3, p < .001 as a bound). Today Zeus computes these itself, so this is a regression guard; it starts to matter when S13 writes results into prose. |

Verdicts are the toolkit's epistemic scale, strongest first: `impossible`, `highly_suspicious`,
`suspicious`, `indeterminate`, `consistent`. The first three are flagged. A check the toolkit refuses
(an argument it will not guess) is `indeterminate`, `refused: true`, and its span has status `error`.

## Running it

```bash
python -m zeus.audit runs/<run> --plan        # list the checks; nothing runs, nothing is counted
ZEUS_FORENSIC_CMD="docker run --rm -i zeus-forensic" python -m zeus.audit runs/<run>
```

or in the run settings of `zeus-run` (after the last stage; it never fails the run, and neither setting
changes the run's fingerprint, so it can be switched on for a finished run and the run resumed):

```yaml
audit: true
forensic_command: docker run --rm -i zeus-forensic   # or leave out and set ZEUS_FORENSIC_CMD
```

Outputs in the run folder: `audit/forensic.jsonl` (one finding per check: target entity, tool,
arguments, verdict, explanation, the toolkit's full result), `audit/forensic_summary.json`, a
`forensic-audit` step span with a `tool` span per check in `spans.jsonl` (`reads`: `report:<stem>`,
`arm:<model>/<arm>`, `comparison:<model>/<arm>`; `produces`: `audit:<check id>`), and the summary under
`"audit"` in `manifest.json`, which Zeus Lab's run page shows (section "Forensic audit").

## Where the toolkit runs

The toolkit is **not** a dependency of Zeus and is not copied into this repository. It runs in its own
environment, started once per audit by `python/src/zeus/audit/forensic_batch.py` (JSON lines on stdin
and stdout; every call goes through the toolkit's `ToolSpec.call`, the same gates as its MCP server).
The container `deploy/forensic/Dockerfile` installs only what the statistical tools need (numpy, scipy,
pandas < 3, pydantic, pyyaml, statcheck 0.0.7): the toolkit's own `pyproject` also pulls docling and
torch, its agent SDKs and PDF readers, which these checks do not use. Build and use: see
[`deploy/forensic/README_HU.md`](../../deploy/forensic/README_HU.md).

Known issues of the toolkit (version 1.102.0): `pip install` of the package fails (its wheel adds
`analysis_history.sql` twice), so the container puts its source on `PYTHONPATH`; statcheck 0.0.7 fails
on pandas 3 and then reports no statistics, hence the pin.

## Licence

PolyForm Noncommercial 1.0.0 with additional terms. In short, and binding on anyone who runs the audit:

- **No commercial use**, including paid analysis or auditing services and use by a for-profit company,
  internal use included. TK research use is noncommercial.
- **At most 500 papers** without the licensor's written permission (dan@metascienceobservatory.org),
  counted across everyone and every copy. `zeus.audit` counts each audited text and each run's numeric
  results as one paper in a ledger (`ZEUS_FORENSIC_LEDGER`, default `~/.zeus/forensic_ledger.json`;
  keep one ledger per team, e.g. on the platform host), warns above 400 and refuses above 500 unless
  `ZEUS_FORENSIC_PERMISSION` names the permission.
- **Credit** in any public work that uses the audit or its output (paper, preprint, talk, dataset,
  website): the name, the Metascience Observatory, the version and the URL; in a paper as a reference.
  The summary carries the exact line (`credit`), and the run page shows it.

## Not used (yet)

The toolkit's agents (tools agent, scientific proofreading, adjudicator) run as Claude Code or Codex
subprocesses with their own budget, outside Zeus's gateway and tracer; its webapp duplicates Zeus Lab.
Its severity ladder (1-7, what a journal would have to do) and its source-quote discipline are patterns
for the noosphere audit layer; the toolkit's MCP server can serve the same tools to an auditor agent later.
