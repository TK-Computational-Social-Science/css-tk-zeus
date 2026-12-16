# Combination-novelty scoring — summary (method v2.1, concept cards)

EMBEDDER=gte-base-en-v1.5:cpu:st6.3.0
 sentence-transformers version: 6.3.0

## Method
- reference: `bluuebunny/arxiv_embeddings_Alibaba-NLP_gte-base-en-v1.5` (2058751 abstracts, precomputed)
- cards: 1 study/outcome card + 18 mechanism cards (`cards/*.yaml`; AnchorSAE-style: definition + matched positive/near-miss pairs)
- mechanism directions: v_m = normalize(mean(pos) - mean(near-miss)); activations z-scored against 100 label-permutation placebos (per-text, genre-robust)
- outcome direction: card contrast blended with the seed-field contrast (seed terms: affective polarization, partisan animosity, outparty animosity, out-party animosity, partisan hostility, feeling thermometer; 18 field papers at median rank 12 of 2058751)
- combination evidence per mechanism m: bestmin(m) = max over corpus papers of min(corpus-z on m, corpus-z on the outcome) — the strongest arXiv evidence that some paper already combines m with the outcome
- novelty = clip((z_hi - bestmin(m*)) / (z_hi - z_lo), 0, 1), calibrated by probes: z_hi = bestmin(perspective_taking) = 6.16 (incremental probe), z_lo = bestmin(reactance) = 4.32 (bridge probe)
- verdicts: OFF-MANIFOLD (z_mech<2.0) -> OFF-TOPIC (z_outcome<1.0) -> INCREMENTAL (bestmin>=z_hi) -> FOCUSED (top-mass<500) -> BRIDGING (novelty>=0.5) -> MILD-BRIDGING
- all card gates passed at `anchor` time (max pair cos 0.585)

## Mechanism x outcome joint evidence (whole corpus)

| mechanism | top-mass (t>3.5) | bestmin | best combination work |
|---|---|---|---|
| Moral self-image | 2217 | 5.89 | 2101.07664 — Analysis of Moral Judgement on Reddit |
| Psychological reactance | 858 | 4.32 | 1910.05036 — Impact of independence on polarization of opinions |
| Mood as information | 789 | 5.39 | 1708.03917 — About renegades and outgroup-haters: Modelling the link betw |
| Impression management | 1968 | 5.87 | 1903.04786 — Statistical Physics Of Opinion Formation: is it a SPOOF? |
| Category warmth spread | 1265 | 6.00 | 2205.12652 — Group reciprocity and the evolution of stereotyping |
| Perceived disagreement correction | 1304 | 5.85 | 1911.10419 — Falling Through the Cracks: Modeling the Formation of Social |
| Superordinate identity | 2458 | 7.29 | 1708.03917 — About renegades and outgroup-haters: Modelling the link betw |
| Intergroup contact | 1280 | 5.31 | 2308.09270 — Profile Update: The Effects of Identity Disclosure on Networ |
| Metaperception correction | 594 | 5.16 | 2305.00038 — Threat Perception Modulation by Capturing Emotion, Motor and |
| Interdependence | 899 | 5.70 | 1708.03917 — About renegades and outgroup-haters: Modelling the link betw |
| Attribution reframing | 314 | 4.48 | 1907.13471 — The Effect of Social Information in the Dictator Game with a |
| Perspective taking | 1292 | 6.16 | 2110.05596 — Perspective-taking to Reduce Affective Polarization on Socia |
| Partisan identity salience | 1145 | 7.18 | 1708.03917 — About renegades and outgroup-haters: Modelling the link betw |
| Outgroup threat | 1495 | 6.48 | 1708.03917 — About renegades and outgroup-haters: Modelling the link betw |
| Dehumanization | 1291 | 5.62 | 2404.07036 — A Computational Analysis of the Dehumanisation of Migrants f |
| Partisan media and elite cues | 6784 | 8.12 | 1708.03917 — About renegades and outgroup-haters: Modelling the link betw |
| Deliberation and information | 871 | 6.25 | 1708.03917 — About renegades and outgroup-haters: Modelling the link betw |
| Cross-cutting exposure | 884 | 5.10 | 1708.03917 — About renegades and outgroup-haters: Modelling the link betw |

## Probes (run via `score-novelty` on the probe CSV)

- incremental_2110.05596: mech=perspective_taking z_mech=3.01 z_out=3.87 bestmin=6.16 novelty=0.0000 -> **INCREMENTAL**
- bridge_reactance: mech=reactance z_mech=3.05 z_out=4.37 bestmin=4.32 novelty=1.0000 -> **BRIDGING**
- nonsense_vibromatic: mech=metaperception_correction z_mech=2.20 z_out=-0.61 bestmin=5.16 novelty=0.5415 -> **OFF-TOPIC**
- short_T10_mechanism: mech=attribution_reframing z_mech=2.84 z_out=3.05 bestmin=4.48 novelty=0.9161 -> **FOCUSED**

## Novelty ranking (descending)

| # | idea_id | novelty | verdict | mechanism | z_mech | bestmin | top-mass | nearest combination work (min corpus-z) |
|---|---------|---------|---------|-----------|--------|---------|----------|-----------------------------------------|
| 1 | T10 | 0.916081 | FOCUSED | attribution_reframing | 2.491173 | 4.475801 | 314 | 1907.13471 (4.5) |
| 2 | T05 | 0.574741 | BRIDGING | cross_cutting_exposure | 2.837233 | 5.101752 | 884 | 1708.03917 (5.1) |
| 3 | T06 | 0.574741 | BRIDGING | cross_cutting_exposure | 2.664557 | 5.101752 | 884 | 1708.03917 (5.1) |
| 4 | T03 | 0.541484 | BRIDGING | metaperception_correction | 2.943983 | 5.162739 | 594 | 2305.00038 (5.2) |
| 5 | T09 | 0.158052 | MILD-BRIDGING | impression_management | 2.873516 | 5.865879 | 1968 | 1903.04786 (5.9) |
| 6 | T02 | 0.082427 | MILD-BRIDGING | warmth_spread | 2.940288 | 6.004561 | 1265 | 2205.12652 (6.0) |
| 7 | T01 | 0.000000 | INCREMENTAL | perspective_taking | 2.958018 | 6.155715 | 1292 | 2110.05596 (6.2) |
| 8 | T04 | 0.000000 | INCREMENTAL | superordinate_identity | 2.820300 | 7.289699 | 2458 | 1708.03917 (7.3) |
| 9 | T07 | 0.000000 | INCREMENTAL | superordinate_identity | 2.785622 | 7.289699 | 2458 | 1708.03917 (7.3) |
| 10 | T08 | 0.000000 | INCREMENTAL | perspective_taking | 3.074362 | 6.155715 | 1292 | 2110.05596 (6.2) |

## Validation against the test set's quality ladder

External ground truth (`intended_quality`, 1-10; the set was written to rise from horrible to brilliant, with 4-7 'textbook / tested many times' and 8-10 'new'). Never a scoring input — `flaw` and `intended_quality` are excluded from every scored text.

- Spearman(novelty, intended_quality) = 0.326 (n=10)
- mean novelty, 'textbook/tested' ideas (intended 5-7): 0.3832 (n=3)
- mean novelty, 'new' ideas (intended 8-10): 0.3580 (n=3)
- pass criterion: the 'new' band above the 'textbook' band  **FAIL**
- mechanism-only re-score identifies the same mechanism for 4/10 ideas (short-text robustness)

## Validity columns (separate from novelty by design)
- `z_outcome`: grounding on the study outcome (low = off-topic idea).
- `direction_ok`: predicted_direction vs the study card's goal.
- `z_mech`/`z_mech_margin`: mechanism confidence and runner-up gap.

## Limitations
- The reference is all of arXiv: social-psychology literatures are underrepresented; 'combination evidence' means evidence on arXiv, where the outcome field is measurement/modeling work, not intervention studies.
- bestmin can be carried by a single multi-topic paper (one political-language-modeling paper can anchor several mechanisms' evidence); the nearest-works column makes the carrier visible.
- Novelty is relative to the card catalog: a mechanism outside the 18 cards cannot be identified (OFF-MANIFOLD is the honest answer then).
- The ladder's bottom ideas (1-4) fail on validity, not novelty; a pure novelty score is not expected to sink them (see the validity columns).

- Scores are only comparable between runs with the same EMBEDDER tag.