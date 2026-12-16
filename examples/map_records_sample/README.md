# The map of affective polarization: an unfinished sample (16 December 2026)

Built from the first records only: 12 reviews, about 150 study abstracts and 10 experiments read in full, out of 370,
929 and 325. It shows how the map works; it is not yet evidence about the literature. A note saying "no record tests
this" means none among these first records.

**Start here:** `pages/T07.md`, a one-page literature note for one idea of the test set (between idea generation and
idea review). `pages/T05.md` is another.

```
works (reviews, abstracts, experiments)
   -> map_records.py   one record per work, each with a sentence copied from it
   -> map/             the standing map: tables, no model involved in writing them
   -> idea_page.py     picks the records closest to ONE idea and writes a page from those only
   -> pages/<idea>.md
```

| File in `map/` | What it holds | For |
|---|---|---|
| `findings.csv` | one coded finding per study, with the field names of the literature-review workflow | idea review |
| `treatments.jsonl` | what participants did, the stimulus wording where printed, the effect | writing treatments |
| `benchmarks.csv` | effect sizes with their unit | plausible maximum effects |
| `measures.jsonl` | wording of outcome questions | study setup |
| `gaps.json` | gaps the reviews name, apart from gaps counted from the records | idea generation |
| `reviews.csv`, `stats.json` | the works read; the counts | overview |

`cards.yaml` and `conclusions.json` are empty here, and so are the counted gaps: they are made when all works are read.

**Checks.** No person signs the records. A script keeps an item only if its quote is found in the source text, and a
number only if the text prints it. This does not catch a real sentence that the model understood wrongly.

Scripts: `tools/map_build/map_records.py` and `tools/map_build/idea_page.py`. No step of Zeus calls them.
