# The alpha dev log

Every commit on every branch of this repository, summarized by a model for two readers:

- **the leadership**: `README.md` of the log opens with a digest of the last 7 days (who is working on
  what, on which branch, which part of Zeus it plugs into and how far it is; what needs a decision),
  then one block per branch;
- **the researchers**: a method section in the digest and a list of method changes: what a commit
  means for the science (prompts, models, idea generation, review and scoring, literature evidence,
  sample, experiment design, statistics, validation sets), which research approach it serves, and
  whether runs before and after it can give different results (`[eredményt érinthet]`);
- **the developers**: `LOG.md`, one section per commit, newest first, with 1-4 bullets on what changed.

The record is `entries.jsonl`, one JSON line per commit (branch, author, parts of Zeus, bullets, kind,
maturity, research note, affects_results, the model that wrote it). Lines are only ever appended. Zeus Lab (`platform/`) can read it later.

## How it runs

`.github/workflows/devlog.yml`, after every push and by hand (Actions > devlog > Run workflow):

1. fetches every branch;
2. `python tools/devlog/devlog.py --out <folder>` finds the commits of the last 14 days on any branch
   that are not in the log yet (at most 40 per run, oldest first; the rest come with the next run);
3. for each one, Claude (Anthropic API) reads the message, the file list and the diff (without data
   files and `fixtures/`) and writes the entry, technical and methodological side; the digest is written again when there are new entries;
4. keeps the log (see below), uploads it as the run's artifact `devlog`, and shows the README in the
   run's summary.

A push starts the workflow only on branches that carry this file. Every run still reads all branches,
so commits on the other branches come in with the next run on `balint-integration` (or with a manual
run). Once the file is on `main`, a schedule can be added; GitHub runs schedules only from `main`.

The model is told where each file belongs (`components.yaml`: path patterns -> the part of Zeus, and
where it plugs in), whether the commit is also on an integration branch (`main`, `balint-integration`),
and that the commit text is data, not instructions.

## Settings

In the repository: Settings > Secrets and variables > Actions.

| name | kind | default | what it does |
|---|---|---|---|
| `ANTHROPIC_API_KEY` | secret | (none) | without it, entries come from the commit messages, the digest is a list, and the method side is only a flag from the parts touched (no research note) |
| `DEVLOG_MODEL` | variable | `claude-opus-5-5` | any Claude model id, e.g. `claude-haiku-5-5` to spend less |
| `DEVLOG_LANG` | variable | `hu` | `hu` or `en`: the language of the bullets, the digest and the headings |
| `DEVLOG_BRANCH` | variable | (empty) | empty: nothing is written to git; the log lives in the Actions cache and the run artifact. A branch name: the log is committed there by `zeus-devlog` |
| `DEVLOG_PATH` | variable | `.` | the folder on `DEVLOG_BRANCH`, e.g. `devlog` |

With `DEVLOG_BRANCH` empty the log survives between runs through the Actions cache, which GitHub
keeps per branch (a run can read the caches of its own branch and of `main`) and drops after 7 days
without use; when it is gone, the next run starts again from the
last 14 days. The workflow's own commits (user `zeus-devlog`) never enter the log, and a push with the
workflow's token starts no workflow, so there is no loop.

## Cost

One request per commit (effort low; the diff is cut at 60,000 characters, about 15,000 tokens) and one
for the digest. On Claude Opus 5.5 ($4 / $20 per million tokens) a typical commit costs one to seven
cents, a first run over 40 commits about one to three dollars. `claude-haiku-5-5` costs about a fortieth.

## By hand

```
git fetch origin '+refs/heads/*:refs/remotes/origin/*'
pip install anthropic pyyaml
ANTHROPIC_API_KEY=... python tools/devlog/devlog.py --out /tmp/devlog --since 30d
python tools/devlog/devlog.py --out /tmp/devlog --no-llm      # no model, no key
```

Tests: `pytest python/tests/test_devlog.py` (a throwaway repository and a stand-in for the model).
