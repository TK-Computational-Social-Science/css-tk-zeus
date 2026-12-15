# How a memory map is built

The three maps in `memory_maps/` were built with the scripts in this folder. They are here so that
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
