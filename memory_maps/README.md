# Memory maps

A memory map is a store of checked literature on one research area: one folder, with one checked
row per published paper, plus what modules add to it later. Any module can read from a map and
write to it (`zeus.memory_map` in Python, the same functions in R). The literature component
(`literature_review()`) is one such reader. No step of Zeus reads this folder.

```
memory_maps/
  polarization_affect/
    evidence.json      the built map: a header and one row per paper
    added.jsonl        papers that modules added later, one per line (appears with the first one)
    notes.jsonl        what modules remember about their own work, one note per line (same)
    references.bib     BibTeX of the built rows, keyed by their ids (E1, E2, ...)
    README.md          what the map covers, its counts and limits (written by tools/map_readme.py)
    brief.md           the written brief of the literature, by claim, with the key papers
    contested.md       papers that contradict a claim of the map, or that already tested it
    gaps.md            limitations and open questions as the papers state them, by claim
    designs.md         how many papers bear on each claim, by research design
    sections/          one page per theme: every paper of the theme with finding, mechanism, design, data, measures, effect
  prejudice_immigrants/
  school_funding/
```

| map | what it covers | the example study it serves |
|---|---|---|
| `polarization_affect` | affective and ideological polarization, partisan identity and political emotions of individuals | `examples/affective_polarization` |
| `prejudice_immigrants` | prejudice towards immigrants and its reduction | `examples/prejudice_immigrants` |
| `school_funding` | public support for public school funding | `examples/school_funding` |

The maps are built outside this repository (a literature search, screening, reading of the papers,
and a check of every quote against the paper's text). `evidence.json` holds that result and is
never rewritten by a module: what modules write is appended to the two `.jsonl` files.

The pages (`brief.md`, `contested.md`, `gaps.md`, `designs.md`, `sections/`) are the same map
written out for people to read. They come from the build and say nothing that `evidence.json`
does not hold; the modules read `evidence.json`, not the pages.

## Reading and writing from a module

```python
from zeus.memory_map import which_map, find_evidence, add_evidence, remember, recall

m = which_map("memory_maps", study="examples/affective_polarization/study.yaml")   # which map, how well covered
rows = find_evidence(m["path"], idea=idea, max_rows=10)                # the papers closest to an idea
add_evidence(m["path"], {"title": "...", "finding": "...", "doi": "..."}, source="my_module")
remember(m["path"], "idea", idea_text, source="idea_review", study_id="affective_polarization", grade=0)
recall(m["path"], idea_text, kind="idea")                              # was something like this tried before?
```
```r
m <- which_map("memory_maps", study = "examples/affective_polarization/study.yaml")
rows <- find_evidence(m$path, idea = idea, max_rows = 10)
remember(m$path, "idea", idea_text, source = "idea_review", grade = 0)
```

| function | what it does |
|---|---|
| `list_memory_maps(path)` | the maps in a folder: name, domain, number of papers, when built |
| `which_map(path, question, study, idea)` | the map that covers the topic best, its coverage (0 to 1), whether that counts as covered, and for a study the number of papers on its dependent variable (`on_topic`) |
| `find_evidence(map, question, study, idea)` | the rows closest to the topic, best first, with their score |
| `load_memory_map(map)` | the whole map (header, built rows and added rows); refuses a broken map |
| `add_evidence(map, rows, source)` | adds papers. A row needs a title and a finding; it gets the next id (`E377`). A paper whose DOI or title is already in the map is skipped. If any row is unusable, nothing is written. |
| `remember(map, kind, text, source, ...)` | writes a note: an idea and its grade, a result, a review. `kind` is a short word, `text` is what `recall` matches on, other fields are kept as given. |
| `recall(map, query, kind, ...)` | the notes closest to a text (or the newest first), filtered by kind and by any field |

Several modules can write at the same time: each write takes the map's lock (a `.lock` folder that
exists only during the write) and appends whole lines. Every added row and every note carries who
wrote it (`added_by` / `source`) and when.

## What is in `evidence.json`

Header:

| field | what it is |
|---|---|
| `domain` | the research area, in a few words |
| `built` | when the map was built |
| `claims` | the statements the map is organised around, as `C1`, `C2`, ... |
| `claim_titles` | a short title per claim (used as headings) |
| `designs` | the research designs the rows are sorted into |
| `evidence` | the rows |

One row per paper:

| field | what it is |
|---|---|
| `ref` | the id used to cite the row, `E1`, `E2`, ... (unique in the map) |
| `title`, `year`, `venue`, `doi`, `citations` | the paper |
| `short`, `cite` | "Wagner (2020)" and the full reference |
| `finding` | the paper's main finding, one or two sentences |
| `mechanism`, `data`, `measures`, `effect` | why, on whom, measured how, how large |
| `limitation_or_gap` | a limitation or open question the paper itself states |
| `design` | one of the map's `designs` |
| `relevance` | 0 to 3: how close the paper is to the map's area (rows below 2 are not used) |
| `claims` | the claims the paper bears on |
| `role` | how it stands to them: `support`, `threat` (the claim is already tested), `contradict`, `background` |
| `quote` | a sentence found in the paper's abstract or text that carries the finding |
| `full_text` | whether the row was read from the full text (otherwise from the abstract) |

A row in `added.jsonl` has the same fields, plus `added` and `added_by`. A map that breaks these
rules is refused when it is read (a row without a finding, an id used twice, a claim the header
does not define). A test reads every map in this folder.

A note in `notes.jsonl`: `id` (`N1`, `N2`, ...), `kind`, `time`, `source`, `text`, and whatever
other fields the module gave.
The idea grader (`zeus.idea_grader`, `remember=True`) writes notes of kind `idea`: the idea as
text, with `idea_id`, `title`, `study_id`, `grade` (0, 1, 2), `label` (bad, ok, great),
`expected_grade`, `scorer` and `refs` (the closest papers of the map).

## How a literature review is made from a map

```python
from zeus.literature import literature_review
```
```r
library(zeus)   # literature_review()
```

What you give decides the kind of review:

| you give | you get |
|---|---|
| a study | the full review of its dependent variable: the treatments that were tested on it, then one part per claim of the map (a claim titled "Treatments tested ..." is not repeated: the first part is that review). To read before ideas are drafted. |
| a study and an idea | the short review of that idea: its predictor (concepts, definitions), how it moves the dependent variable (mechanism), and whether experiments on it exist. To read after ideas are drafted, before they are reviewed. |
| a question | the entries closest to the question, as a short review. |

1. **Which map.** `memory_map` is one map or a folder of maps. With a folder, the map whose papers
   use the topic's words most is taken (the topic is the question, or the name of the study's
   dependent variable; a word counts more the rarer it is across the maps). One review uses one map.
2. **Is the topic covered.** Coverage is the share of the topic's words that the map's papers use,
   weighted by how telling each word is. For a study the map must also be *about* its dependent
   variable: fewer than ten papers that use the words of the DV's name together (five or three in
   small maps) lower the coverage in proportion. At 0.7 and above the topic counts as covered,
   from 0.4 as partly covered (the review carries a caution). Below 0.4 no review is written: the
   answer says the map does not cover the topic (`status = "not_covered"`).
3. **Which rows.** Rows are matched to the topic by their words (BM25 over title, finding,
   mechanism, measures, effect, limitation, data, design and quote). The best `max_rows` are
   used; in the full review of a dependent variable, also the `rows_per_claim` most relevant rows
   of each claim.
4. **Who writes.** Without a model the answer is the *evidence digest*: the papers' own findings,
   grouped, each with its id. With `model = "tk-gemma"` (any name from `models.yaml`) the model
   writes prose from the chosen rows only. The calls are logged in `calls.jsonl` like every
   Zeus call.
5. **What is checked.** An id that is not among the given rows is taken out of the text. A
   number that the cited rows do not contain is listed in `checks$unsupported_numbers`.
   Paragraphs without an id are counted. A reference list written by the model is dropped: the
   list always comes from the map. A text that cites fewer than three rows is not used, and the
   digest is returned instead (`status = "digest_fallback"`).

The answer is a list: `status`, `kind`, `text` (markdown), `rows` (the rows used, with score and
whether cited), `cited`, `references`, `coverage`, `covered`, `map`, `model`, `checks`. With
`out_dir` it is also written to `literature_review.md`, `literature_rows.csv` and
`literature_review.json`.

The Python package is the reference. The R functions give the same text for the same call on one
map (a test compares them on `examples/literature_review/`), but they still use the earlier rule
for the two things above: they pick the map that knows most of the topic's words, and they do not
ask that a map be about the study's dependent variable. With several maps in a folder, use Python.

## Limits

- Rows are matched by words, not by meaning. A paper that uses other words for the same thing can
  be missed; ask with the field's own terms.
- Coverage is judged from the question or the study, not from an idea's text (idea texts share
  too many words with any social-science map to tell). An idea given alone is matched to a map by
  its own words, which is weak: give the study with it.
- A dependent variable that is named in other words than the map's papers use ("hostility towards
  refugees" against a map on "prejudice towards immigrants") is not recognised as covered. Ask it
  as a question, or pass `min_coverage = 0` to get the closest entries anyway.
- `role` says how a paper stands to the *map's* claims, not to your question.
- Most rows were read from the abstract (`full_text` says which were read in full).
- A review can only be as complete as the map's search. A map lists what was found and checked;
  a paper that is missing from the map is missing from every review.
- A model can still misread a row. The checks catch invented papers and numbers, not a wrong
  summary of a real finding. The digest has no such risk: it is the rows' own text.

## Adding a map

Put the folder here and run `python -m zeus.literature --list`: it reads every map and stops
at the first one that is not usable. Then run the tests.
