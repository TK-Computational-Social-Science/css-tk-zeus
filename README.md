# Memory maps

This branch (`Gena_memory_maps`) holds the memory map: a store of the published literature on one
research area that a person can read, a module can query, and a language model keeps up to date.
There is one map so far, on **affective polarization**. Start with
[`memory_maps/polarization_affect/MAP.md`](memory_maps/polarization_affect/MAP.md).

The steps of a Zeus run (ideas, treatments, silicon sample, analysis), the installation and the
model settings are described in the README of the `main` branch. This branch carries that code
unchanged; nothing in a run reads the map unless you ask for it.

**Every prompt** the map uses is in [`tools/map_build/PROMPTS.md`](tools/map_build/PROMPTS.md): 63 prompts, word for word,
in the order in which a map is made, each with the script that sends it. The sections below link to their prompts by number.

**Models.** GLM 5.3 (HUN-REN science cloud) does everything upper-level: the categories and the codebook, themes, discussions,
planning and writing the wiki, and in a dream the clashes, patterns, ideas and rules. Gemma 4 26B reads: one paper, abstract or
sentence at a time. Each call goes to its model by its name (`UPPER_TAGS` in `tools/map_build/lit_search.py`; `MAP_UPPER_MODEL`,
`MAP_TEXT_MODEL`). Search by meaning uses embeddinggemma. The dreams in the map so far (16 to 18 December) ran on Gemma alone.

## What a map is for

| Use | What you get | Where |
|---|---|---|
| Read the field | one page with every category of treatment, how many studies tried it, how many were randomized and what happened to hostility; then a wiki with one page per question | `MAP.md`, `wiki/` |
| Ask a question | an answer written from the stored studies, each sentence tied to a study, kept as a page for the next reader | `wiki.py <map> ask`, `zeus.map_search` |
| Get a literature review | the review of a dependent variable, of one idea, or of a question; every reference comes from the map | `literature_review()` |
| Generate ideas | what has been over-studied, what was tested only by surveys, what authors asked for and nobody did; new ideas with a check whether somebody has done them | `dreams/`, `zeus.idea_evidence` |
| Plan a treatment | what participants were given in earlier experiments, word for word where the paper prints it, with effect sizes and the wording of the outcome questions | `treatments.jsonl`, `measures.jsonl`, `benchmarks.csv` |
| Feed the literature-review workflow | the map in the files and names of the workflow on `levente/lit-review-v2`, so its steps start from what is already coded | `tools/map_build/explain.py`, `search_service.py` |

## The map we have: affective polarization

| What was read | How many |
|---|---|
| Reviews, meta-analyses, megastudies, handbook chapters | 184, of which 112 in full |
| What these reviews conclude | 606 statements, 424 after those that say the same were put together |
| Gaps the reviews name | 412 |
| Pooled effect sizes | 86 |
| Studies coded from their abstracts | 879, of which 259 are randomized experiments on this outcome |
| Experiments read in full | 132, with 338 treatments (99 with the wording participants saw, 275 with an estimate) |
| Papers that came in one by one after the build | 21 |
| Dreams | 7, by GLM 5.3, Gemma 4 and Codex, on 16 and 17 December 2026 |
| Neighbouring topics | 9: 2,054 studies that test an effect, 3,418 effects coded from their abstracts |
| Full texts and PDFs, kept outside git | 1,301 texts and 408 PDFs; 473 of the map's studies have a text |

The numbers are those of `MAP.md`, `stats.json`, `around/README.md` and `texts.csv` on 18 December 2026; they change as papers come in.

## What is in a map folder

A map has four layers. Each one is made from the layer above it, and only the first counts as evidence.

| Layer | Files | What it is | Who changes it |
|---|---|---|---|
| 1. Records | `evidence.json` (one row per study), `findings.csv`, `treatments.jsonl`, `measures.jsonl`, `benchmarks.csv`, `reviews.csv`, `conclusions.json`, `gaps.json`, `cards.yaml`, `stats.json`; later arrivals in `added.jsonl`, notes of modules in `notes.jsonl` | what each paper found, with a sentence copied from the paper for every item | the build; afterwards only additions, never a rewrite |
| 2. The page | `MAP.md` | the whole map on one page, written by a script from the records, no model | rebuilt from the records |
| 3. The wiki | `wiki/` (one page per question, `sources/` per paper, `answers/`, `index.md`, `log.md`, `SCHEMA.md`) | the same literature as prose that changes with every new paper | a model, sentence by sentence, under checks by script |
| 4. Dreams and ideas | `dreams/<date-model>/DREAM.md`, `reviews/` | what a model makes of everything stored: repairs of the wiki, disagreements between studies, patterns, new ideas, literature reviews | a model; guesses, not evidence |

Beside the layers: `around/` holds the neighbouring topics, one folder per topic, and `texts.csv` lists
the full texts and PDFs that are kept outside git. Both have a section below. `index/` holds the
vectors that the search by meaning uses, the topic studies included. `private/` is where abstracts and
pulled texts sit on a machine; git ignores it. The fields of a record are listed in
[`memory_maps/README.md`](memory_maps/README.md).

## How a map is built

The structure of a map comes from the literature. Nobody writes a claim, a category or a section
beforehand: the only thing given is the concept and its definition (three paragraphs in a
`study.yaml`, or the `concept.json` of the literature-review workflow).

1. **Find the field's reviews.** Reviews, meta-analyses, megastudies, handbooks and their chapters
   are searched in Semantic Scholar, OpenAlex and Crossref, then followed through reference lists
   and citations. A model screens each candidate against the definition
   ([prompts 1-2](tools/map_build/PROMPTS.md#1-finding-the-literature)).
2. **Read each review**, in full where a text can be had. Taken from it: the schemes by which it
   sorts the literature, what it calls established, contested or open, and the gaps it names
   (prompts [4](tools/map_build/PROMPTS.md#2-the-categories-of-the-map) and [8](tools/map_build/PROMPTS.md#3-reviews-what-is-known-pooled-effects-gaps)).
3. **Code every paper of the pool** from its abstract with no list of categories: what it varies,
   what it explains, whether it tests a treatment, the design, the countries (prompt 3). Its main
   finding is taken from the abstract and compared with the abstract again by a second model
   ([prompts 9-12](tools/map_build/PROMPTS.md#4-studies-one-finding-each)).
4. **Build the frame.** The categories of the reviews' own schemes are grouped by meaning and
   named. What papers study and no review names is kept apart and marked as such. A category
   therefore always names the reviews that use it, with a quote from each
   ([prompts 5-7](tools/map_build/PROMPTS.md#2-the-categories-of-the-map)).
5. **Read the experiments in full**: what each group was given, the wording, the outcome
   questions, the estimates ([prompt 13](tools/map_build/PROMPTS.md#5-treatments-and-effect-sizes)).
6. **Write the files and the page.**

The model screens, extracts with quotes, names groups and places items into categories that are
given to it. It is never asked what the categories of a field are. An item stays only if its
quote is found in the source by a script. Commands, settings and what cannot be rebuilt from this
folder alone: [`tools/map_build/README.md`](tools/map_build/README.md).

## How a map stays alive

The wiki follows Andrej Karpathy's note "LLM wiki": the sources stay as they are, a model keeps
the pages, and the rules for the pages belong to the wiki and grow with use.

```
cd tools/map_build
python3 wiki.py <map> take_in papers.json    # new papers: each is read and changes every page it affects
python3 wiki.py <map> ask "does it last?"    # answered from the wiki; the answer becomes a page
python3 wiki.py <map> check                  # no model: dead links, pages nobody links to, studies no page cites
python3 dream.py <map>                       # repairs the wiki, looks for disagreements, has ideas
```

**A paper comes in** ([prompts 17-23](tools/map_build/PROMPTS.md#6-the-wiki); a question: prompts 24-25). It is read, in full where possible, and the model names the pages it
changes. On each page it replaces exact sentences. Scripts make sure that no study falls off a
page, that every new number is printed in the paper, that the change names its source and that a
page gains at most 60 words. Each changed sentence is then compared with the paper once more, and
a wrong one is corrected or taken back.

**A dream** has three phases. Only the last one changes the wiki.

| Phase | What happens | Prompts |
|---|---|---|
| Light | counts how often each study has been used since the map exists, and finds studies stored twice | [26](tools/map_build/PROMPTS.md#7-dreams-light-sleep) |
| REM | reads sentences from different pages side by side and says which cannot both be right; looks for patterns across questions; proposes ideas | [27-37](tools/map_build/PROMPTS.md#8-dreams-rem) |
| Deep | checks every page that changed since the last dream against the records, settles contradictions or keeps them as open puzzles, files studies that no page cites, reads up to five new papers, and turns a fault seen three times into a rule of the wiki | [38-46](tools/map_build/PROMPTS.md#9-dreams-deep-sleep) |

**Has somebody done this idea?** (prompts 34-37) Every idea of a dream is compared with the four closest studies
of the map and the 14 nearest papers of a search on Semantic Scholar. A judge says for each
whether it is the same treatment, a step beside it, the same cause by other means, or only the
same topic, and has to quote the paper. Of the first 15 ideas, eight had been done, seven of them
by studies that stood in the map: a model that has all studies before it does not notice that it
repeats one.

## Which model does what, and where the prompts are

Every question put to a model is in one file, word for word and numbered 1 to 57:
[`tools/map_build/PROMPTS.md`](tools/map_build/PROMPTS.md). The numbers below are its numbers.

The rule: **Gemma reads, GLM 5.3 and other strong models do everything above reading.**

| Kind of work | Model | Prompts |
|---|---|---|
| Reading: is this work a review and on the topic; coding a paper from its abstract; reading a review, an abstract, an experiment in full, a paper that comes in; coding what explains the concept | Gemma 4 (26B), on the TK's own servers | [2-3](tools/map_build/PROMPTS.md#1-finding-the-literature), [8](tools/map_build/PROMPTS.md#3-reviews-what-is-known-pooled-effects-gaps), [9, 12](tools/map_build/PROMPTS.md#4-studies-one-finding-each), [13](tools/map_build/PROMPTS.md#5-treatments-and-effect-sizes), [17-18](tools/map_build/PROMPTS.md#6-the-wiki), [48](tools/map_build/PROMPTS.md#10-leventes-files) |
| Checking a reading | a second model, never the one that read | [10-11](tools/map_build/PROMPTS.md#4-studies-one-finding-each) |
| The frame of the map: search words, how a review sorts its literature, naming and placing categories | GLM 5.3 | [1](tools/map_build/PROMPTS.md#1-finding-the-literature), [4-7](tools/map_build/PROMPTS.md#2-the-categories-of-the-map) |
| The wiki: planning and writing pages, deciding which pages a paper changes, changing them, second looks, answers to questions | GLM 5.3 | [14-16, 19-25](tools/map_build/PROMPTS.md#6-the-wiki) |
| Dreams: disagreements, patterns, ideas, whether an idea has been done, repairs | GLM 5.3, Codex | [26](tools/map_build/PROMPTS.md#7-dreams-light-sleep), [27-37](tools/map_build/PROMPTS.md#8-dreams-rem), [38-46](tools/map_build/PROMPTS.md#9-dreams-deep-sleep) |
| The workflow's files: names of the concept, codebook, verdicts, gaps, discussion, linking a mechanism | GLM 5.3 | [47, 49-57](tools/map_build/PROMPTS.md#10-leventes-files) |

How it is set today: a script takes one model for a whole run, named by `MAP_TEXT_MODEL` (GLM 5.3
when it is not set; `vllm/...` for a model on the TK's servers; `codex/...` for Codex). The split is
therefore made command by command. `take_in` reads a paper and changes the pages in one run, so
both happen on the model it was started with. Each dream folder carries the name of its model;
three of the seven dreams so far are Gemma's, made before this rule.

## How to use it

Reading needs no model and no key. From a clone: `pip install -e python`, or `export PYTHONPATH=python/src`.

```
python -m zeus.map_search memory_maps/polarization_affect "does talking to opponents help?"
python -m zeus.map_review --study examples/affective_polarization/study.yaml --out runs/review
python examples/memory_map.py
python examples/literature_review.py
```

From a module:

```python
from zeus.memory_map import which_map, find_evidence, add_evidence, remember, recall
from zeus.map_review import literature_review

m = which_map("memory_maps", study="examples/affective_polarization/study.yaml")    # which map, how well it covers the topic
rows = find_evidence(m["path"], idea=idea, max_rows=10)                             # the studies closest to an idea
remember(m["path"], "idea", idea_text, source="idea_review", grade=0)               # a note that later calls can find
recall(m["path"], idea_text, kind="idea")                                           # was something like this tried before?
rev = literature_review("Does contact with the other side reduce partisan animosity?")
```

| `literature_review()` gets | It returns |
|---|---|
| a study | the full review of its dependent variable: the treatments tested on it, then one part per category of the map |
| a study and an idea | the short review of that idea: its predictor, how it should move the dependent variable, the experiments so far |
| a question | the entries closest to the question, as a short review |

Without a model the review is the studies' own findings, grouped, each with its id. With a model
the prose is written from the chosen rows only; an id that was not given is taken out, a number
the cited rows do not contain is reported, and the reference list always comes from the map. If
the map does not cover the topic, the answer says so and no review is written.

Keeping a map (`take_in`, `ask`, `dream`, `explain.py`) needs a text model: `MAP_TEXT_MODEL` names
it. A Semantic Scholar key (`S2_API_KEY`) is optional and makes the searches faster.

The idea grader and the citation predictor are on `Gena_branch`. With both branches,
`run_zeus(..., memory_map="memory_maps")` shows the generator of ideas the papers closest to the
study; three ideas made that way are in `examples/ideas_from_memory_map/`.

## The map and the literature-review workflow

The workflow on `levente/lit-review-v2` (R) and the map answer the same question, what explains a
concept, so they share their inputs: one concept file, the same names for the concept made by a
model, and the same instructions for coding a study. Because these are identical on both sides,
the workflow takes the map's codings as already done instead of asking a model again.

| Script | What it does |
|---|---|
| `tools/map_build/concept_names.py` | asks a model for the concept's other names, with the workflow's own question; every search and prompt of the map uses them |
| `tools/map_build/explain.py <map> code`, `write` | writes the map in the workflow's files: the coded explanations, the codebook, verdicts, effect sizes, future directions, and the `literature_review.md` that the idea step reads |
| `tools/map_build/explain.py <map> link "<a mechanism>"` | step 3 for one mechanism: who has tested it, how close, with which effect |
| `tools/map_build/search_service.py <map>` | answers like Semantic Scholar, from the map, so all three steps of the workflow retrieve from it; what the map lacks is fetched once and kept |
| `tools/map_build/around.py <map> "<topic>"` | a neighbouring topic (negative campaigning, intergroup contact, incivility) and what it does to any outcome: the question of the workflow's step 2 |
| `tools/map_build/codebook_cards.py <map> <archive>` | the map's categories (`cards.yaml`) become the workflow's codebook, one card per explanation; findings and records are filed under them, and the categories taken from reviews go to the archive, outside git |

The files that `explain.py` writes are made on request and are not in git at present. The topics of
`around.py` are in the map: see the next section.
The prompts of `explain.py` are the workflow's own questions, used as they are: [prompts 47-57](tools/map_build/PROMPTS.md#10-leventes-files).

## Neighbouring topics

A topic is a cause that this literature keeps naming, searched on its own and coded for every outcome
it was tested on, so that what it does to turnout or trust is kept apart from what it does to
hostility. Nine are in [`memory_maps/polarization_affect/around/`](memory_maps/polarization_affect/around/README.md):
elite cues, incivility, intergroup contact, misperceptions, negative campaigning, perspective taking,
political tolerance, political violence and prejudice reduction. Each has a `report.md` to read and an
`effects.csv` with one row per study and effect. The map's front page lists them, and the search finds
their studies (`--kind around`).

Gemma coded them from abstracts; the six prompts are in `around.py` itself and not yet in `PROMPTS.md`.
On 18 December 2026 the 55 rows coded as an effect on affective polarization itself were read one by one: 31 held, 4 held with
the direction turned round, and 20 did not belong (another kind of polarization, a moderation, or a
cause that is not the topic). The readings are in `around/own_concept_read.csv`, the front table counts
only rows that held, and the notes of that folder say what was found. The other 3,363 rows are unread.

```
python3 tools/map_build/around.py <map> "<topic>"       # a new topic (needs a model and the search keys)
python3 tools/map_build/around_index.py <map>           # the topics page, no model
python3 tools/map_build/read_map.py <map> > <map>/MAP.md
PYTHONPATH=python/src python -m zeus.map_search <map> --build
```

## Full texts and PDFs

They are publishers' files and are never committed. Git holds the list:
[`memory_maps/polarization_affect/texts.csv`](memory_maps/polarization_affect/texts.csv), one line per
paper with its DOI, how the text was got, the file's name in the store, its length and its checksum.
The files themselves are in two stores on Orc (193.224.38.33):

| Store | Where | What | Who can read it |
|---|---|---|---|
| shared | `/home/gena/zeus_shared/fulltext/` | 1,013 openly available texts as `<paperId>.txt` with `INDEX.csv`, the layout the literature-review workflow reads from `output/fulltext/` | every account on Orc |
| private | `/home/gena/zeus_map/now/` | a copy of the work folder: 288 more texts (65 came through a subscription key; 223 are open but have no Semantic Scholar id or are too short for the shared store), 394 downloaded PDFs and 14 fetched by hand | the owner |

```
python3 tools/map_build/texts.py status <map>                         # what is listed, how far it covers the map, what is on this machine
python3 tools/map_build/texts.py pull <map> /home/gena/zeus_shared    # on Orc; from elsewhere host:/folder, over rsync
python3 tools/map_build/texts.py register <map> <work folder>         # rewrite the list after new texts were fetched
```

`pull` copies into `<map>/private/texts/`, which git ignores, and keeps a file only when its checksum
is the listed one. A test fails if a paper's PDF or text is ever tracked by git. 131 of the 394
downloaded PDFs could not be tied to a paper and are listed by file name alone.

## How far to trust it

- **Nobody has checked the meaning.** Every item has a sentence that a script found in its source.
  That catches invented papers, quotes and numbers. It does not catch a wrong summary of a real finding.
- **Most studies were read from their abstracts.** 132 experiments were read in full; the other rows rest on the abstract alone.
- **A check does not end at zero.** Ten wiki pages that a dream had just corrected got 32 more
  changes when they were checked again at once, and one of those 32 was itself wrong.
- **A model can turn a result round.** The model that read the abstracts did so once and stood by
  it when asked again; `check_findings.py` lets a second model compare every finding with its abstract.
- **The topics are mostly unread.** Their outcome tables and verdicts are a model's coding of abstracts.
  Of the 55 rows that were read, 20 did not belong where the coder had put them.
- **Dreams are guesses.** No idea, pattern or repair of a dream counts as evidence, and a pattern
  enters the wiki only after two dreams have seen it.
- **The map is as complete as its search.** A paper that is missing from the map is missing from
  every answer, review and idea made from it.
- **The plain search matches words, not meaning.** Ask with the field's own terms.

## What is not here yet

- Maps for other research areas. The example studies on prejudice towards immigrants and on school
  funding have no map, and `literature_review()` says so for them.
- A second reading of the topic codings by a stronger model. Only the 55 rows on the map's own concept
  have been read; they can serve as its test set.
- The topics in the wiki and in `literature_review()`: they are in the map's folder, front page and
  search, and nowhere else yet.
- A place in the shared store for the 223 open texts without a Semantic Scholar id.

## Where the code is

```
memory_maps/              the maps; memory_maps/README.md: the format of a map and the functions that read and write it
tools/map_build/          the scripts that build a map and keep it alive; README.md and PROMPTS.md there
python/src/zeus/          memory_map.py, map_search.py, map_review.py, idea_evidence.py
python/tests/             test_memory_map.py, test_map_*.py (build, wiki, dream, search, review, explain, around, texts)
examples/                 memory_map.py, literature_review.py, ideas_from_memory_map/, the study files
```

Tests: `cd python && pytest`. The map tests use made-up models and need no network.
