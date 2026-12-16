# Bridging-novelty scoring — summary

EMBEDDER=gte-base-en-v1.5:cpu:st6.3.0
 sentence-transformers version: 6.3.0 (recorded per step 0)

## Baseline
- reference database: `bluuebunny/arxiv_embeddings_Alibaba-NLP_gte-base-en-v1.5` (pre-made arXiv abstract embeddings, dim 768, L2-normalized; NOT re-embedded here)
- reference size: 2058751 abstracts, years 2007–2024, files in sorted filename order
- idea embedding: gte-base-en-v1.5 on CPU (OMP_NUM_THREADS=4, batch=32, L2-normalized), plain encode (no prompt) — exactly reproduces how the reference was built
- validation: mean cosine of local vs stored vectors = 0.9999933242797852 on 18 samples (pass >= 0.99: True)
- concepts: K=150 (k-means++, seed 0, 40 iters, cosine centroids) fitted on a deterministic 100000-abstract subsample of the reference (np.random.default_rng(0); full reference used for kNN/gap)
- thresholds: anchor_min=0.55, span_min=0.3, mix_min=0.5, bridge_hi=0.2

Probes (run via `score --file` on probe CSVs):

- probe_incremental:
  - text: The intensification of affective polarization worldwide has raised new
questions about how social media platforms might be further fracturing an
already-divided public sphere. As opposed to ideological polarization,
affective polarization is defined less by divergent policy preferences and more
by strong negative emotions towards opposing political groups, and thus
arguably poses a formidable threat to rational democratic discourse. We explore
if prompting perspective-taking on social media platforms can help enhance
empathy between opposing groups as a first step towards reducing affective
polarization. Specifically, we deploy a randomized field experiment through a
browser extension to 1,611 participants on Twitter, which enables participants
to randomly replace their feeds with those belonging to accounts whose
political views either agree with or diverge from their own. We find that
simply exposing participants to "outgroup" feeds enhances engagement, but not
an understanding of why others hold their political views. On the other hand,
framing the experience in familiar, empathic terms by prompting participants to
recall a disagreement with a friend does not affect engagement, but does
increase their ability to understand opposing views. Our findings illustrate
how social media platforms might take simple steps that align with business
objectives to reduce affective polarization.
  - anchor=0.609361 span=0.194655 mix=0.000000 gap=0.000010 bridge=0.000000 -> **INCREMENTAL**
  - concepts: c93 | 2105.08361 | Divided We Rule: Influencer Polarization on Twitter During Political Crises in India || c24 | 1912.02943 | An Algorithmic Equity Toolkit for Technology Audits by Community Advocates and Activists
  - nearest: 2110.05596(1.000) ; 2310.18553(0.817) ; 2311.18535(0.770)
- probe_bridge:
  - text: Collective oscillations of superfluid Bose-Einstein condensates in periodic potentials, learned by graph neural networks: message passing over the lattice graph extracts the phonon spectrum and superfluid fraction from experimental condensate data, while stability and transferability analysis of the graph convolutions identifies the superfluid critical point.
  - anchor=0.591820 span=0.618246 mix=0.600000 gap=0.297628 bridge=0.219534 -> **BRIDGING**
  - concepts: c78 | 1107.4899 | Superfluidity and collective oscillations of trapped Bose-Einstein condensates in a periodical poten || c31 | 1810.03798 | The Outer Product Structure of Neural Network Derivatives
  - nearest: 2310.15989(0.702) ; 1712.10093(0.696) ; 2310.16006(0.663)

## Novelty ranking (embedding_novelty = anchor x span x mix, descending)

| # | idea_id | novelty | verdict | anchor | span | mix | gap | nearest work (cos) |
|---|---------|---------|---------|--------|------|-----|-----|--------------------|
| 1 | T09 | 0.071603 | OFF-MANIFOLD | 0.484330 | 0.369598 | 0.400000 | 0.393304 | 1205.2825 (0.607) |
| 2 | T03 | 0.058895 | OFF-MANIFOLD | 0.471942 | 0.249585 | 0.500000 | 0.429165 | 2203.09023 (0.571) |
| 3 | T07 | 0.044614 | OFF-MANIFOLD | 0.424080 | 0.263007 | 0.400000 | 0.362951 | 2108.05943 (0.637) |
| 4 | T02 | 0.037563 | OFF-MANIFOLD | 0.482428 | 0.194655 | 0.400000 | 0.456390 | 2401.02684 (0.544) |
| 5 | T04 | 0.031369 | OFF-MANIFOLD | 0.418946 | 0.249585 | 0.300000 | 0.408840 | 2108.05943 (0.591) |
| 6 | T10 | 0.017680 | OFF-MANIFOLD | 0.354183 | 0.249585 | 0.200000 | 0.431695 | 2311.06096 (0.568) |
| 7 | T08 | 0.015757 | OFF-MANIFOLD | 0.426327 | 0.369598 | 0.100000 | 0.411597 | 2108.06830 (0.588) |
| 8 | T01 | 0.014526 | OFF-MANIFOLD | 0.393030 | 0.369598 | 0.100000 | 0.417350 | 2403.08372 (0.583) |
| 9 | T05 | 0.012326 | OFF-MANIFOLD | 0.493849 | 0.249585 | 0.100000 | 0.380281 | 2310.09618 (0.620) |
| 10 | T06 | 0.006685 | OFF-MANIFOLD | 0.391694 | 0.170672 | 0.100000 | 0.395737 | 2404.02338 (0.604) |

## Reading the verdicts
- All ideas land below anchor_min=0.55 (anchor 0.354-0.494) and are therefore OFF-MANIFOLD under the fixed verdict order: 600-char proposal texts embed farther from the published-paper manifold than published abstracts do
  (the incremental probe — a real affective-polarization abstract — scores anchor 0.609, gap 1e-05, verdict INCREMENTAL)
- No threshold was adjusted to avoid this (fixed method; both probes pass). The differentiating signals are `embedding_novelty` (bridge), `gap` (distance to the nearest published work), and the nearest-work column.

## Assumptions
- Idea text = `title + intuition + mechanism + description` joined with ' | ' (`flaw` excluded: it is the dataset's critique, not part of the idea).
- Ideas longer than 600 chars are scored on the first 600 chars.
- Novelty is relative to the reference database above (whole-arXiv, all fields):
  - `gap` = distance to the nearest published work (direct novelty signal);
  - `span` = distinctness of the idea's two nearest research concepts;
  - `anchor` = groundedness on the scientific manifold;
  - `embedding_novelty` = anchor x span x mix (bridging novelty scalar).
- Truncated ideas: T01, T02, T03, T04, T05, T06, T07, T08, T09, T10.
- Scores are only comparable between runs with the same EMBEDDER tag.
