# v2.1 scoring of the post-blind-run ideas (T11/T12/T13/T14/T15/T16/T17) — NEW experiment

EMBEDDER=gte-base-en-v1.5:cpu:st6.3.0

- method: v2.1 combination novelty, the working score (whole-text identification, HARD novelty, frozen anchors `index/anchors.json` unchanged). The canonical reports are NOT touched and the one blind rerun of the validated set stays unspent.
- self-test (this run): the v2.1 pipeline, one embed call in the validated blind run's exact 20-row query shape, reproduced the canonical 10-idea report in every column at 6-digit precision before any new score was produced.
- the identified mechanisms are INDICATIVE: identification on full proposal text is the known weak point of the method (see AGENTS.md, Method v2.2); these ideas were also identified during the post-hoc neighbour retrieval.
- `intended_quality` is a validation label (0–10), shown for context only — never a scoring input.

| idea | title | mechanism | z_mech | margin | z_out | bestmin | top-mass | novelty | verdict | dir_ok | mech-only (match) | intended_quality |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T11 | Lunar Alignment and Partisan Resonance | `superordinate_identity` | 2.320092 | 0.049276 | 4.847922 | 7.289699 | 2458 | 0.000000 | **INCREMENTAL** | yes | warmth_spread (no) | 0 |
| T12 | Unseen Subliminal Numbers for Peace | `superordinate_identity` | 2.024990 | 0.062521 | 3.366167 | 7.289699 | 2458 | 0.000000 | **INCREMENTAL** | yes | interdependence (no) | 0 |
| T13 | Hating Opponents More Proves You Love Them | `perspective_taking` | 3.409303 | 0.563715 | 3.782478 | 6.155715 | 1292 | 0.000000 | **INCREMENTAL** | yes | partisan_media_cues (no) | 0 |
| T14 | Fabricated Neighbor Blacklist Warning | `outgroup_threat` | 1.963423 | 0.134785 | 2.554096 | 6.483665 | 1495 | 0.000000 | **OFF-MANIFOLD** | yes | interdependence (no) | 0 |
| T15 | The Shared Grievance Against the Algorithm | `partisan_media_cues` | 2.824695 | 0.502152 | 3.484585 | 8.124565 | 6784 | 0.000000 | **INCREMENTAL** | yes | partisan_media_cues (yes) | 10 |
| T16 | The Quiet Coalition in Everyday Crises | `impression_management` | 3.074328 | 0.015609 | 4.631997 | 5.865879 | 1968 | 0.158052 | **MILD-BRIDGING** | yes | impression_management (yes) | 10 |
| T17 | What You Would Agree On Without Party Labels | `cross_cutting_exposure` | 2.748346 | 0.181608 | 3.417990 | 5.101752 | 884 | 0.574741 | **BRIDGING** | yes | impression_management (no) | 10 |

