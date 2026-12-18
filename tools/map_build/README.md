# How a memory map is built

There are two generations of the builder in this folder. The second one, `derive_structure.py`, is the
one to use: it takes the structure of a map from the literature itself. The first one (`lit_search.py`
and the scope files, described further down) built the three maps of 15 December 2026 around claims
and sections that were written by hand before the search; it stays here because the second builder
reuses its search, cache, model calls and quote check.

## The pipeline: from a study file to a map whose structure the literature gives

Input: a Zeus `study.yaml` (the name of the dependent variable and its three-paragraph definition)
and a pool of candidate papers (`out/gathered.json`, written by the search of `lit_search.py`).
Nobody writes a claim, a category or a section. The definition is the only yardstick for what is
on the topic.

| stage | what it does | what it writes |
|---|---|---|
| `reviews` | **Finds the field's syntheses**: reviews, meta-analyses, megastudies, handbooks and their chapters, evidence maps. Search phrases are taken from the definition by the text model. Routes: review-type works in Semantic Scholar (by relevance and in bulk) and OpenAlex; works whose title says review, meta-analysis, megastudy, handbook, evidence map, scoping review; the review journals of the social sciences; book chapters and every chapter of a handbook on the concept (Crossref); then two rounds of snowballing from what passed (the review-like works in each synthesis's reference list, and the review-like works that cite a synthesis on the concept itself). Every candidate is screened by the text model against the definition. | `review_set.json`, `review_flow.json` (candidates and passes per route and round), `review_screen.json` |
| (texts) | `fetch_review_texts.py` fetches full texts that need a key: Elsevier's Article Retrieval API, Springer Nature's Open Access API, CORE. It runs on the machine where the keys are and its output is copied into the work folder as `texts_extra/`. | `texts_extra/index.json` and text files (never committed) |
| `read` | **Reads each synthesis**, in full where a text can be had (a PDF at hand, `texts_extra/`, an open copy named by Semantic Scholar or OpenAlex, a preprint server, Europe PMC), otherwise from its abstract. Takes from it: the schemes by which it sorts the literature with all their categories, the statements it makes about what is established, contested or open, and the gaps it names. An item is kept only if its quote is found in the text. | `reviews.json`, `review_wanted.json` (the most cited syntheses with no full text: to fetch by hand) |
| `opencode` | **Codes every paper of the pool openly** from its abstract, with no category list: is it on the concept, what it varies or uses to explain, what it explains, whether it tests a treatment, mechanism, design, countries. | `opencodes.json` |
| `induce` | **Builds the frame of the map.** Three sides: treatments (rows, part 1), causes and contexts (rows, part 2), outcomes (columns). On each side: (1) the categories of the reviews' own schemes are bundled by meaning and named; (2) each group of the papers' index terms is placed in the one review category that covers it, or in none; (3) what the papers study and no review names is named apart and marked as such; (4) the families are adopted from a published scheme: every scheme of a synthesis on the concept that was read in full is tried, and the one that holds the largest share of the papers is taken. The reviews' statements are grouped where several say the same, with every review's own wording and quote kept. | `structure.json` |
| `page` | Writes the page to read. No model. | `structure.md` |

    python3 derive_structure.py --stage reviews|read|opencode|induce|page|all

What the text model does, and what it does not: it screens, extracts with quotes, names bundles
that were put together by similarity, and places items into categories that are given to it. It
is never asked what the categories of a field are. A category of the map therefore always names
the reviews that use it (with a quote from each) or is marked as coming from the papers alone.

### What the design follows

| element | taken from |
|---|---|
| a matrix of what is varied against outcomes, with thin and empty cells as gaps; the frame taken from the field's existing typologies and then piloted on the studies | the evidence and gap map (Snilstveit et al. 2016, doi:10.1016/j.jclinepi.2016.05.015; White et al. 2020, doi:10.1002/cl2.1125; Miake-Lye et al. 2016, doi:10.1186/s13643-016-0204-x) |
| how the search and the selection are reported (counts per route and round) | PRISMA extension for scoping reviews (Tricco et al. 2018, doi:10.7326/M18-0850) |
| a machine-readable record per study behind each cell (planned for the evidence stage) | the Cooperation Databank (Spadaro et al. 2022, doi:10.1177/17456916211053319); MetaLab (Bergmann et al. 2018, doi:10.1111/cdev.13079); metaBUS (Bosco et al. 2017, doi:10.1016/j.hrmr.2016.09.013) |
| treatments sorted by technique and by the mechanism they work through (planned) | the behaviour change technique taxonomy (Michie et al. 2013, doi:10.1007/s12160-013-9486-6), the Behaviour Change Intervention Ontology (Michie et al. 2020, doi:10.12688/wellcomeopenres.15902.1) and its tool linking techniques to mechanisms (Johnston et al. 2020, doi:10.1093/tbm/ibaa050) |

The content never comes from these: they give the form. The content comes from the field's own
syntheses, found by the `reviews` stage.

### From the frame to the map

| script | what it does | what it writes |
|---|---|---|
| `map_records.py --stage reviews` | Reads every synthesis for its conclusions, pooled effects and the gaps it names. | `records/reviews.json` |
| `map_records.py --stage findings` | Reads the abstract of every study on the concept: one coded finding each, with the fields and labels of the literature-review workflow. | `records/findings_abs.json` |
| `map_records.py --stage fulltext` | Reads the experiments in full where a text can be had: what people read or did, its wording, the estimate. | `records/experiments.json` |
| `map_records.py --stage cards` | Merges the reviews' own categories into cards and places the studies. | `records/grid.json` |
| `map_records.py --stage tables` | Writes the tables of the map. No model. | `records/map/` |
| `publish_map.py` | Puts the tables into `memory_maps/<name>/` in the format the modules read. Finds preprints and data deposits whose article is in the map too (`same_study_as`), so that the wiki and the dreams count the study once. No model. | `evidence.json` and the tables |
| `check_findings.py` | A second model compares each finding with its abstract and corrects what the first one misread. | `said_before` in `evidence.json`, `checked_findings.json` |
| `label_hostility.py` | Says for each study what happened to hostility itself. | `hostility` in `evidence.json` |
| `read_map.py` | Writes the page to read. No model. | `MAP.md` |

An item is kept only with a sentence that a script finds in the source.

### Not built yet

- The pool is still the one the first builder gathered; the reference lists of the syntheses are
  followed for other syntheses only, not yet for primary studies. New papers come in through the wiki (below).
- One record per paper, not one per tested relation; only the experiments read in full have several.
- Gaps that a review names are counted against the coded studies, but not yet only against the studies
  that came after that review.

## The first builder (the maps of 15 December 2026)

The three maps of 15 December 2026, no longer in `memory_maps/`, were built with the scripts in this folder. They are here so that
a map can be rebuilt, checked, or built for a new research area. Building is separate from Zeus:
no step runs these scripts, and Zeus needs none of them to read a map.

```
tools/map_build/
  build.sh            runs the whole chain for one topic
  scopes/<name>.py    the topic of one map: queries, seed papers, claims, sections, wording for the models
  lit_search.py       1. search, rank, screen, verify, read in full, write the brief
  map_evidence.py     2. one structured evidence row per paper  -> memory_map/evidence.json, references.bib
  build_map.py        3. the pages to read                      -> memory_map/*.md, sections/
  check_map.py        4. checks of the finished map, and ten random rows printed next to their abstracts
```

## The steps

| step | what happens | what it uses |
|---|---|---|
| gather | keyword search (Semantic Scholar 2010-2026, OpenAlex 2022-2026), the seed papers looked up by title, and one hop of citations of the key seeds; duplicates merged by DOI, then by title | Semantic Scholar, OpenAlex, Crossref |
| rank | a word filter on the topic, then similarity of each abstract to the map's claims; the best 420 are kept, with a quota per claim | an embedding model (embeddinggemma-2 through Bifrost) |
| screen | a text model reads title and abstract: relevance 0 to 3, the finding, a quote, the claims and sections the paper bears on, and its role (support, contradict, threat, background). A finding whose quote is not found word for word in the abstract is not used | text model |
| verify | every paper is looked up in Crossref (by DOI, else by title); the reference comes from Crossref, and a paper that cannot be verified is left out | Crossref, DataCite |
| full text | the most relevant papers with an open-access PDF are read in full; every quote is checked against the text | text model, PyMuPDF |
| brief | the text model writes the narrative brief from the verified entries, citing entry keys only; unknown keys are dropped | text model |
| evidence | for each paper: finding, mechanism, design, data, measures, effect, stated limitation, relevance. A year that the paper's text does not contain is removed from the data field | text model |
| pages | `evidence.json` written out as pages (by theme, contested claims, stated gaps, claims by design). No model, no network: the same evidence always gives the same pages | - |
| check | the row format, tags, unique ids and DOIs, quotes found again in the abstracts, the model of every step, and no crash in the logs | - |

Text model: GLM 5.3 (HUN-REN science cloud) and MiniMax M3.1 Flash, in the order `MAP_ENGINES`
gives (`glm,minimax` by default: a call goes to the first of them that is available and has a
free slot). Every answer is cached
with the name of the model that wrote it, and every row of `evidence.json` names the model that
screened it and the model that wrote its fields. The three maps here were written by MiniMax M3.1
Flash throughout: GLM was not available on the day.

Since 18 December 2026 (gena: "glm and fancy models for everything upper-level, gemma for reading so far") a call goes by its
tag: the upper-level ones (`UPPER_TAGS` in `lit_search.py`: categories, codebook, themes, discussion, planning and writing the
wiki, and the dream's kinds, clashes, patterns, ideas, settling and rules) to `MAP_UPPER_MODEL` (GLM 5.3 by default, at most
`MAP_UPPER_SLOTS`=6 in flight, `MAP_UPPER_PER_MIN`=20, three times the token room of a Gemma call), the reading ones to
`MAP_TEXT_MODEL` (Gemma 4 26B on Monster). No other model stands in for an upper-level call that fails. All prompts:
[PROMPTS.md](PROMPTS.md).

## What the three builds did (15 December 2026)

| map | records gathered | after the word filter | screened | rows in the map | read in full |
|---|---|---|---|---|---|
| `polarization_affect` | 3,049 | 2,677 | 420 | 366 | 73 |
| `prejudice_immigrants` | 1,989 | 1,443 | 420 | 375 | 30 |
| `school_funding` | 1,866 | 1,498 | 420 | 264 | 16 |

Each build was started several times (6 to 9), because a text model was unavailable part of the
day; finished work is cached, so nothing was paid for twice. The last run of each took 7 to 13
minutes. A first run takes much longer: 420 screening answers, the full-text readings, the brief
and the evidence rows are all model calls.

## Build a map

Needs Python with `requests`, `numpy` and `PyMuPDF`, and in the environment or in `.env` at the top
of the repository:

| variable | for |
|---|---|
| `BIFROST_BASE_URL`, `BIFROST_VIRTUAL_KEY` | the embedding model (TK network or VPN) |
| `SCICLOUD_API_KEY` | GLM 5.3 (or the key in `~/.config/science_cloud/genai.key`) |
| `MINIMAX_API_KEY` | MiniMax M3.1 Flash, if it is among `MAP_ENGINES` |
| `S2_API_KEY` | optional: Semantic Scholar answers faster with a key |

```bash
tools/map_build/build.sh tools/map_build/scopes/school_funding.py      # work folder: map_builds/school_funding
```

The work folder (not in git) holds the caches of every step, the downloaded papers and the logs.
If the chain stops, run the same command again. When it ends with `CHECK_OK`, read
`check_last.out`: it prints ten random rows next to their abstracts, and a map should be read
before it is trusted. Then put it into Zeus:

```bash
cp -r map_builds/school_funding/memory_map memory_maps/school_funding
python tools/map_readme.py memory_maps/school_funding      # the README with the map's counts
cd python && pytest                                        # a test reads every map
```

Settings (environment): `MAP_ENGINES` (`glm`, `minimax` or both in order), `BI_TOPN` (papers kept
after ranking, 420), `MAP_FT_MAX` (papers read in full, 30), `MAP_SCREEN_BATCH` (abstracts per
screening call, 12), `MAP_MM_CAP` (MiniMax calls of one run, 260).

## A map for a new research area

Copy a scope file, give it a new `NAME`, and rewrite its parts for the new topic:

| name | what it is |
|---|---|
| `NAME`, `TITLE`, `DOMAIN`, `PURPOSE` | the folder name and what the map is about |
| `QUERIES`, `OA_QUERIES` | keyword searches (Semantic Scholar; OpenAlex for recent work) |
| `SEEDS`, `HOP`, `EXTRA_DOIS` | papers that must be in the map (by title), the seeds whose citing papers are gathered too, and papers given by DOI |
| `CLAIMS`, `CLAIM_TITLES` | the statements the map is organised around (`C1`, `C2`, ...) and a short title for each |
| `SECTIONS` | the themes of the pages |
| `CORE`, `PROFILE` | the word filter (a regular expression) and the text the ranking compares abstracts with |
| `SCREEN_SYS`, `RELEVANCE_LINE`, `FT_SYS` | the wording for screening and for reading in full: what counts as relevant |
| `SYN_SYS`, `SYNTH_INTRO`, `SYNTH_SECTIONS` | the wording and the sections of the brief |
| `EVIDENCE_TOPIC`, `EVIDENCE_MEASURES`, `EVIDENCE_REL` | the wording for the evidence rows |

A test checks that every scope file here defines all of these.

## What cannot be rebuilt from this folder alone

- The work folders with their caches (search results, model answers, downloaded PDFs) are not in
  the repository. A new build searches again and asks the models again, so it will not give the
  same rows: the literature has moved on and a model does not answer twice in the same words.
  What is fixed is the last step: `build_map.py` gives exactly the pages in `memory_maps/` from
  each map's `evidence.json`, and a test checks it.
- `polarization_affect` had three more inputs that are not here: the rows of a first build on
  14 December, a list of papers harvested by hand, and 14 key papers fetched by hand as PDFs
  (publishers' files, which cannot be shared).
- Most rows are read from the abstract. Only the most relevant papers with an open-access PDF are
  read in full (`MAP_FT_MAX`).

## The wiki, the dreams, the search

The wiki follows Andrej Karpathy's note "LLM wiki" (https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f): the sources stay
as they are, a model keeps the pages, and the rules for the pages (`wiki/SCHEMA.md`) belong to the wiki and grow with use. Nobody checks
the pages by hand, so scripts guard every change.

```
python3 wiki.py <map> build                      # once: plan the pages and write them from the map's records (needs a dream for its kinds of treatment)
python3 wiki.py <map> take_in papers.json        # new papers: each one is read and changes every page it affects
python3 wiki.py <map> ask "does it last?"        # answered from the wiki; the answer becomes a page and is linked
python3 wiki.py <map> check                      # no model: dead links, pages nobody links to, studies no page cites, long pages
python3 dream.py <map>                           # repairs the wiki, fills gaps with new papers, has ideas; starts from the dream before it
```

**A paper comes in** (`take_in`). `papers.json` is a list of `{"title", "year", "doi", "venue", "authors", "abstract"}`; `"text"` may name a file
with the full text, and `{"ref": "E12"}` a study the map already has, which is then read again.

| step | what happens | what a script makes sure of |
|---|---|---|
| read | the paper is read, in full where a text can be had, else from its abstract; then a second time beside the notes | a PDF is used only when it is this paper; a finding stays only with a quote and with numbers that stand in the text; an experiment is called randomized only when the paper's own words say so |
| route | the model sees the summary of every page and the sentences closest to the paper, and names the pages it changes | only pages that exist; a page that is missing is noted in the log |
| change | page by page the model replaces exact sentences; a page takes its papers one after another | the sentence stands on the page once; no study falls off the page; every study exists; new numbers are printed in the paper; the change names its source; no link is lost; whole sentences only; at most 60 new words a page |
| second look | each changed sentence is compared with what the paper found | a wrong one is corrected or taken back |
| summary | "In short" is written again from the whole page, then compared with it sentence by sentence | only studies and numbers of the page; no study is lost; at most 120 words |

It writes the pages, `wiki/sources/E880.md` (what the paper found and what it changed), `wiki/log.md`, `wiki/index.md`, and the paper's row in `added.jsonl`.

**A question** (`ask`): the model reads the index, names the pages to open and up to eight searches for the studies and treatments that would decide it, and
answers from what they bring. A script checks refs and numbers, the second look compares each sentence with the
records, and the answer becomes a page under `wiki/answers/` that other pages link to. The next question can find it, and the next dream checks it like any page.

**A dream** (`dream.py`) has the three phases of sleep that OpenClaw uses for its memory. Only the last one changes the wiki, and no idea or guess counts as evidence.

| phase | what happens | how it decides |
|---|---|---|
| light | counts how often each study has been drawn on since the map exists (questions, reviews, notes on ideas, comparisons with a mechanism; dreams do not count); finds studies that are stored twice | counting; pairs close in meaning (embeddings), then the model says whether they are one study |
| REM | sorts new treatments and looks for disagreements; reads sentences from different pages that are close in meaning side by side; looks for patterns that hold across several questions; has ideas, each compared with what exists (below) | embeddings propose the pairs of sentences, the model says which cannot both be right. A pattern is on trial (`dreams/patterns.json`) |
| deep | checks each page that changed since the last dream beside the records; settles contradictions or keeps them as puzzles; makes missing pages and links, cuts a page over 1,200 words in two; takes patterns in; files studies that no page cites, the most used first; reads at most five new papers; turns a fault that came up three times into a rule of `SCHEMA.md` | every change passes the guards of a new paper. A pattern needs two dreams, five studies on three pages, at most half as many against it, and a second reading of every record; one that three dreams in a row do not see is forgotten |

The kinds of treatment, the open puzzles, the patterns, and the papers that had an idea first are handed to the next dream, and no idea comes twice. `DREAM.md` is the page
to read, `dream.json` holds everything, with each changed sentence before and after.

**Has somebody done this idea?** (`idea_twins.py`, called by the dream) The model gets every study of the map that tried to lower hostility and names the four closest to
each idea. Then each idea has a judge of its own, who reads these four and the 14 nearest papers of a search on Semantic Scholar, says what the idea would still add to
each, and then: the same treatment, a step beside it, the same cause by other means, or only the topic. All but the last need a quote. A verdict "same" costs the idea
its place, so that pair is read once more alone, with what each group was given when the study was read in full. Of the first 15 ideas eight had been done, seven of them by
studies that stood in the map: a model that has all studies before it does not notice that it repeats one. One prompt for all ideas at once called 24 of 25 done.

**How far it can be trusted.** A check does not end at zero: ten pages that the second dream had just corrected got 32 more changes when they were checked again at once
(69 in the dream). Most of them say who was studied, or take back a word like "drives" for a survey; a few were real mistakes, and one of the 32 changes was itself wrong.

## The map in the files of the literature-review workflow

`explain.py` writes the map in the format of the workflow on `levente/lit-review-v2`, so that what reads that workflow can read the map. Its questions to the model, the
rules of its codebook and of its verdicts are used as they are; the search is replaced by the map.

```
MAP_TEXT_MODEL=<a fast model> python3 explain.py <map> code      # each study: its role, each predictor, the evidence, the result
python3 explain.py <map> write                                   # codebook, verdicts, effect sizes, future directions, discussion, files
python3 explain.py <map> link "Seeing leaders of both sides treat each other warmly ..." --name elite-warmth     # step 3 for one mechanism
```

| file in `<map>/workflow/` | for whom | what the map adds |
|---|---|---|
| `literature_review.md` | the idea step, which reads a file of this name from the run folder | over-studied links, what was tested only by surveys or only a few times, what authors ask for and nobody did, how large effects are. Made by the script from the counts |
| `steps12_concept/result.json`, `all_papers.csv`, `explanations_coded.json`, `explanation_findings.csv`, `explanation_clusters.csv`, `predictor_clusters.json`, `future_directions.json`, `directions_themes.json`, `explanations_synthesis.json`, `key_papers.bib`, `report.md` | step 3 of the workflow, and whoever reads step 1 | keys that stay (E12, R07); the quote; a flag when the map had read a study the other way round, and such a study is not counted |
| `steps12_concept/explanation_effects.csv`, and the columns `lowered_by_*` of the clusters | treatment making, power calculations | effect sizes under the explanation that the treatment changes |
| `step5_link/<name>/` (`result.json`, `coded_studies.csv`, `candidates.csv`, `key_papers.bib`, `report.md`) | the review of one idea | effect sizes beside each study |

`gaps.json` gets for each gap its number, year, theme, and `worked_on`: later studies of the map that did what it asks for. Abstracts are not written to the files; with
`--abstracts` they are, for use on your own machine.

Other scripts: `idea_twins.py` looks in the map and on Semantic Scholar for studies that already did an idea and writes to `<map>/ideas/<dream>/` when run by hand (the map keeps no such folder: a dream's ideas and their check stay in the dream). `label_hostility.py` says for every study what happened to hostility itself (the label `direction` says only whether
the measure rose, and warmth is a measure too). `check_findings.py` lets a second model compare every stored finding with its abstract: the model that read the
abstracts had turned one result round, and stood by it when asked again. `map_search.py` and `memory_map.py` must be importable (`python/src/zeus/`, or copied next to these scripts).

## The literature-review workflow on top of the map (`search_service.py`)

`search_service.py <map>` answers like Semantic Scholar, from the map. In `R/semantic_scholar_lit_review.R` two lines read the address from `S2_GRAPH` and `S2_REC` (they are at the top of the
script); all three steps then retrieve from the map. What the map lacks is fetched once and kept. OpenAlex is still asked directly. A first run can be slow while Semantic Scholar limits requests.

| Step of the workflow | What it gets from the map |
|---|---|
| 1.2 search, 1.3 the concept | every paper that names the concept (`pool.csv`), reference lists, recommendations |
| 1.4 what explains it | `workflow/steps12_concept/explanations_coded.json`, under Semantic Scholar's ids and the workflow's own instructions, so that it is taken as already coded |
| 1.4 future directions | `gaps.json`: number, year, theme, later studies that worked on it |
| 2.2 search for the predictor | the same service |
| 3.3 comparison | the same codings; with effect sizes in `workflow/step5_link/` |

`rebuild.py <map>` turns the papers of the pool that the map has no record of into studies of the map.

Every prompt, word for word and by component: [PROMPTS.md](PROMPTS.md).

### The concept

`concept.json` in the work folder says what the map is about: the workflow's `inputs/step1_concept.json`, unchanged (ours is in `concepts/`). Run `concept_names.py` first: a language model gives the
concept's other names, with the workflow's own question, and every search and every prompt uses them. Because the file, the names and the coding instructions are the same on both sides, the workflow
takes the map's names and codings instead of asking for them again. Without `concept.json` the concept comes from `study.yaml`.

## Neighbouring topics and the texts of the papers (`around.py`, `around_index.py`, `texts.py`)

```
python3 around.py <map> "<topic>"           # search a cause on its own, code every effect its studies test, sort the outcomes -> <map>/around/<topic>/
python3 around_index.py <map>               # <map>/around/README.md: one line per topic; no model
python3 read_map.py <map> > <map>/MAP.md    # the front page, with the table of topics
```

The table counts what a topic does to the map's own concept over the rows the coder marked "the
concept itself". That mark is loose, so `<map>/around/own_concept_read.csv` decides where it exists:
one line per row with a reading; a reading that starts with "holds" keeps the row, "turned round" in
it reverses the direction, anything else takes the row out, and a row without a reading is counted as
coded and reported as not read. Whatever stands under `## Notes` in `around/README.md` is kept when the
page is written again.

```
python3 texts.py register <map> <work folder>     # <map>/texts.csv: every text and PDF the work folder holds, under its paper
python3 texts.py status <map>                     # what is listed, how far it covers the map, what is on this machine
python3 texts.py pull <map> <store> [--pdf]       # copy from a store into <map>/private/texts/, checksum by checksum
```

Texts and PDFs never go into git; `texts.csv` does. A store is a folder or `host:/folder`
(`MAP_TEXTS_RSH` sets the ssh command of rsync). `test_map_texts.py` fails when git tracks a paper's
PDF or text.
