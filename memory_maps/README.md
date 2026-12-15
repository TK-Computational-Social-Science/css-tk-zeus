# Memory maps

A memory map is what the literature component reads: one folder per research area, with one
checked row per published paper. `literature_review()` answers from these rows and from nothing
else. No step of Zeus reads this folder.

```
memory_maps/
  polarization_affect/
    evidence.json      the map: a header and one row per paper
    README.md          what the map covers and how it was built
```

The maps are built outside this repository (a literature search, screening, reading of the papers,
and a check of every quote against the paper's text). This folder holds the result.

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

A map that breaks these rules is refused when it is read (a row without a finding, an id used
twice, a claim the header does not define). A test reads every map in this folder.

## How a review is made

```python
from zeus.literature import literature_review
```
```r
library(zeus)   # literature_review()
```

What you give decides the kind of review:

| you give | you get |
|---|---|
| a study | the full review of its dependent variable: the treatments that were tested on it, then one part per claim of the map. To read before ideas are drafted. |
| a study and an idea | the short review of that idea: its predictor (concepts, definitions), how it moves the dependent variable (mechanism), and whether experiments on it exist. To read after ideas are drafted, before they are reviewed. |
| a question | the entries closest to the question, as a short review. |

1. **Which map.** `memory_map` is one map or a folder of maps. With a folder, the map that knows
   the topic best is used. One review uses one map.
2. **Is the topic covered.** Coverage is the share of the topic's words that the map's papers use,
   weighted by how telling each word is. At 0.7 and above the topic counts as covered, from 0.4
   as partly covered (the review carries a caution). Below 0.4 no review is written: the answer
   says the map does not cover the topic (`status = "not_covered"`).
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

R and Python give the same text for the same call (a test compares them on
`examples/literature_review/`).

## Limits

- Rows are matched by words, not by meaning. A paper that uses other words for the same thing can
  be missed; ask with the field's own terms.
- Coverage is judged from the question or the study, not from an idea's text (idea texts share
  too many words with any social-science map to tell).
- `role` says how a paper stands to the *map's* claims, not to your question.
- Most rows were read from the abstract (`full_text` says which were read in full).
- A review can only be as complete as the map's search. A map lists what was found and checked;
  a paper that is missing from the map is missing from every review.
- A model can still misread a row. The checks catch invented papers and numbers, not a wrong
  summary of a real finding. The digest has no such risk: it is the rows' own text.

## Adding a map

Put the folder here and run `python -m zeus.literature --list`: it reads every map and stops
at the first one that is not usable. Then run the tests.
