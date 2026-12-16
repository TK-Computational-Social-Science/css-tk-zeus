# Novelty ranking — all 17 ideas (descending)

EMBEDDER=gte-base-en-v1.5:cpu:st6.3.0

T01–T10: the canonical v2.1 blind-run values (`novelty_scores.csv`, untouched). T11/T12/T13/T14/T15/T16/T17: scored post-hoc with the same working v2.1 score (NEW experiment; see `novelty_scores_unscored.md`). Ties broken by idea_id.

| # | idea | novelty | verdict | mechanism | z_mech | bestmin | top-mass | intended_quality | score source |
|---|---|---|---|---|---|---|---|---|---|
| 1 | T10 | 0.916081 | FOCUSED | `attribution_reframing` | 2.491173 | 4.475801 | 314 | 10 | canonical_v2.1 |
| 2 | T05 | 0.574741 | BRIDGING | `cross_cutting_exposure` | 2.837233 | 5.101752 | 884 | 5 | canonical_v2.1 |
| 3 | T06 | 0.574741 | BRIDGING | `cross_cutting_exposure` | 2.664557 | 5.101752 | 884 | 6 | canonical_v2.1 |
| 4 | T17 | 0.574741 | BRIDGING | `cross_cutting_exposure` | 2.748346 | 5.101752 | 884 | 10 | v2.1_scored_posthoc |
| 5 | T03 | 0.541484 | BRIDGING | `metaperception_correction` | 2.943983 | 5.162739 | 594 | 3 | canonical_v2.1 |
| 6 | T16 | 0.158052 | MILD-BRIDGING | `impression_management` | 3.074328 | 5.865879 | 1968 | 10 | v2.1_scored_posthoc |
| 7 | T09 | 0.158052 | MILD-BRIDGING | `impression_management` | 2.873516 | 5.865879 | 1968 | 9 | canonical_v2.1 |
| 8 | T02 | 0.082427 | MILD-BRIDGING | `warmth_spread` | 2.940288 | 6.004561 | 1265 | 2 | canonical_v2.1 |
| 9 | T01 | 0.000000 | INCREMENTAL | `perspective_taking` | 2.958018 | 6.155715 | 1292 | 1 | canonical_v2.1 |
| 10 | T04 | 0.000000 | INCREMENTAL | `superordinate_identity` | 2.820300 | 7.289699 | 2458 | 4 | canonical_v2.1 |
| 11 | T07 | 0.000000 | INCREMENTAL | `superordinate_identity` | 2.785622 | 7.289699 | 2458 | 7 | canonical_v2.1 |
| 12 | T08 | 0.000000 | INCREMENTAL | `perspective_taking` | 3.074362 | 6.155715 | 1292 | 8 | canonical_v2.1 |
| 13 | T11 | 0.000000 | INCREMENTAL | `superordinate_identity` | 2.320092 | 7.289699 | 2458 | 0 | v2.1_scored_posthoc |
| 14 | T12 | 0.000000 | INCREMENTAL | `superordinate_identity` | 2.024990 | 7.289699 | 2458 | 0 | v2.1_scored_posthoc |
| 15 | T13 | 0.000000 | INCREMENTAL | `perspective_taking` | 3.409303 | 6.155715 | 1292 | 0 | v2.1_scored_posthoc |
| 16 | T14 | 0.000000 | OFF-MANIFOLD | `outgroup_threat` | 1.963423 | 6.483665 | 1495 | 0 | v2.1_scored_posthoc |
| 17 | T15 | 0.000000 | INCREMENTAL | `partisan_media_cues` | 2.824695 | 8.124565 | 6784 | 10 | v2.1_scored_posthoc |

