# The map of affective polarization (16 December 2026, categories still to come)

**Read [MAP.md](MAP.md):** the whole map on one page. It rests on 184 reviews, 879 coded studies and 132 experiments read in full.

Not in it yet: the categories (kinds of treatments, kinds of causes), the gaps counted from them, and the reviews' conclusions
put together. Of the 370 candidate reviews, 136 could not be read at all (no text and no usable abstract).

The two notes in `pages/` were written from a much earlier state (10 experiments), so "no record tests this" is not to be
trusted there.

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

`cards.yaml` and `conclusions.json` are empty here, and so are the counted gaps: the step that makes them is still running.

**Checks.** No person signs the records. A script keeps an item only if its quote is found in the source text, and a
number only if the text prints it. This does not catch a real sentence that the model understood wrongly.

Scripts: `tools/map_build/map_records.py` and `tools/map_build/idea_page.py`. No step of Zeus calls them.
