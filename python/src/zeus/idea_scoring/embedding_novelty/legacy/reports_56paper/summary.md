# Bridging-novelty scoring — summary

EMBEDDER=bge-m3:cpu:st6.3.0
 sentence-transformers version: 6.3.0 (recorded per step 0)

## Baseline
- arXiv query: `abs:"affective polarization"` (source: arxiv)
- aux query: `abs:"affective" AND abs:"partisan" AND NOT abs:"affective polarization"` (kept 13 ids from the recorded relevance-acceptance list)
- aux query: `abs:"outgroup" AND abs:"polarization"` (kept 2 ids from the recorded relevance-acceptance list)
- papers: 56 (literature/arxiv.jsonl; novelty is relative to exactly this set)
- baseline sentences: 445 (abstracts split on [.!?]+newlines, <20 chars dropped)
- concepts: K=10 (k-means++, seed 0, 40 iters, cosine centroids; BAAI/bge-m3 on CPU, OMP_NUM_THREADS=4, batch=64, L2-normalized)
- K note: the config default 40 was infeasible on this single-topic baseline (38+/40 concepts < 20 sentences, several singletons); K=10 is the smallest K at which a concept pair can reach span >= span_min and gives the best size balance (9/10 concepts >= 20 sentences; c09, n=5, is the only exception).
- thresholds: anchor_min=0.55, span_min=0.3, mix_min=0.5, bridge_hi=0.2

Probes (run via `score --file` on probe CSVs):

- PROBE-INCREMENTAL:
  - text: We measure affective polarization on social media by quantifying the emotions and toxicity of reply interactions.
  - anchor=0.786573 span=0.091062 mix=0.100000 gap=-0.000000 bridge=0.007163 -> **INCREMENTAL**
  - concepts: c00 | Our findings align with the theory that affective polarization - the difficulty in socializing across political boundaries-is more connected with an increasingly divided society, rather than ideological echo chambers on social media. || c07 | These findings bear implications for studying affective polarization in online discourse, especially concerning the subject of climate change.
- PROBE-BRIDGE:
  - text: We run a three-arm experiment with conversational agents, pitting dark-money and disappearing outside group advertising against disclosed campaigns inside synthetic cross-partisan conversations, and find only dark money produces a significant decrease in ad sentiment while narrowing the partisan divide.
  - anchor=0.674689 span=0.344138 mix=0.700000 gap=0.335302 bridge=0.162530 -> **MILD-BRIDGING**
  - concepts: c09 | However, only dark money was associated with a significant decrease in ad sentiment. || c01 | By utilizing the dataset comprising 333,014 articles and over 36 million user comments, we uncover two distinct groups of users characterized by opposing political leanings and reveal significant bias and polarization among them.

## Ranking — most bridging ideas

| # | idea_id | bridge | verdict | anchor | span | mix | gap | concepts |
|---|---------|--------|---------|--------|------|-----|-----|----------|
| 1 | T07 | 0.063545 | INCREMENTAL | 0.713468 | 0.127236 | 0.700000 | 0.330945 | c02 + c04 |
| 2 | T01 | 0.060967 | INCREMENTAL | 0.684521 | 0.127236 | 0.700000 | 0.370735 | c02 + c04 |
| 3 | T10 | 0.053325 | INCREMENTAL | 0.698511 | 0.127236 | 0.600000 | 0.335999 | c02 + c04 |
| 4 | T02 | 0.041594 | INCREMENTAL | 0.663589 | 0.104466 | 0.600000 | 0.391342 | c04 + c03 |
| 5 | T08 | 0.041557 | INCREMENTAL | 0.704334 | 0.118004 | 0.500000 | 0.345621 | c02 + c01 |
| 6 | T04 | 0.040293 | INCREMENTAL | 0.682903 | 0.118004 | 0.500000 | 0.353723 | c02 + c01 |
| 7 | T06 | 0.034808 | INCREMENTAL | 0.683933 | 0.127236 | 0.400000 | 0.370294 | c02 + c04 |
| 8 | T09 | 0.034269 | INCREMENTAL | 0.698966 | 0.098056 | 0.500000 | 0.365005 | c02 + c03 |
| 9 | T03 | 0.032375 | INCREMENTAL | 0.692593 | 0.077907 | 0.600000 | 0.376862 | c03 + c05 |
| 10 | T05 | 0.026357 | INCREMENTAL | 0.744530 | 0.118004 | 0.300000 | 0.331204 | c02 + c01 |

## Assumptions
- Idea text = `title + intuition + mechanism + description` joined with ' | ' (`flaw` excluded: it is the dataset's critique, not part of the idea).
- Ideas longer than 600 chars are scored on the first 600 chars.
- Truncated ideas: T01, T02, T03, T04, T05, T06, T07, T08, T09, T10.
- Scores are only comparable between runs with the same EMBEDDER tag.
