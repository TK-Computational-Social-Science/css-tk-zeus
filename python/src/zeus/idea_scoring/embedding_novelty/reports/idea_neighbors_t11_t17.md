# Top-5 closest articles per idea (v2.1 canonical mechanisms)

EMBEDDER=gte-base-en-v1.5:cpu:st6.3.0

Retrieval only — nothing here was re-scored. Ideas: T11–T17, added to the file after the blind run. They were scored post-hoc with the working v2.1 score (`novelty_scores_unscored.md` — a NEW experiment, canonical reports untouched); the scores/verdicts there are the post-hoc values. Mechanisms by the v2.1 whole-text identification rule (self-tested to reproduce the canonical T01–T10 values to within 1e-6). Nothing here is part of the canonical reports; identification is the known weak point of the method (see AGENTS.md, Method v2.2), so read the lists as indicative. intended_quality is shown for context only (a validation label, never a scoring input). Two lists per idea:

- **combination evidence** — strongest arXiv evidence that anyone already combined the idea's identified mechanism with the study outcome (top-5 of the frozen per-mechanism `nearest_works`; score = min corpus-z of the two card projections). These are the papers the novelty verdict weighs.
- **semantic nearest** — top-5 reference abstracts by raw cosine to the idea's whole text (title | intuition | mechanism | description). Reality check: these must be topically related to the idea.

## T11 — Lunar Alignment and Partisan Resonance

identified mechanism `superordinate_identity` (z_mech 2.320, margin 0.049, z_outcome 4.848) · intended_quality 0

### combination evidence (mechanism × outcome, top 5)

| # | arXiv | title | min corpus-z |
|---|---|---|---|
| 1 | 1708.03917 | About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes | 7.29 |
| 2 | 2404.02338 | Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting | 7.16 |
| 3 | 1908.10870 | Intergroup Contact in the Wild: Characterizing Language Differences between Intergroup and Single-group Members in NBA-related Discussion Forums | 6.17 |
| 4 | 1911.10419 | Falling Through the Cracks: Modeling the Formation of Social Category Boundaries | 5.99 |
| 5 | 1908.08203 | Outgroup Homogeneity Bias Causes Ingroup Favoritism | 5.87 |

### semantic nearest (raw cosine, top 5)

| # | arXiv | title | cosine |
|---|---|---|---|
| 1 | 2010.15669 | Using Twitter to Analyze Political Polarization During National Crises | 0.5951 |
| 2 | 2109.13129 | Disentangling positive and negative partisanship in social media interactions using a coevolving latent space network with attractors model | 0.5873 |
| 3 | 2310.09618 | Moral consensus and divergence in partisan language use | 0.5651 |
| 4 | 2403.16940 | Dynamics of Affective Polarization: From Consensus to Partisan Divides | 0.5452 |
| 5 | 1810.11489 | Negative Representation and Instability in Democratic Elections | 0.5442 |

## T12 — Unseen Subliminal Numbers for Peace

identified mechanism `superordinate_identity` (z_mech 2.025, margin 0.063, z_outcome 3.366) · intended_quality 0

### combination evidence (mechanism × outcome, top 5)

| # | arXiv | title | min corpus-z |
|---|---|---|---|
| 1 | 1708.03917 | About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes | 7.29 |
| 2 | 2404.02338 | Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting | 7.16 |
| 3 | 1908.10870 | Intergroup Contact in the Wild: Characterizing Language Differences between Intergroup and Single-group Members in NBA-related Discussion Forums | 6.17 |
| 4 | 1911.10419 | Falling Through the Cracks: Modeling the Formation of Social Category Boundaries | 5.99 |
| 5 | 1908.08203 | Outgroup Homogeneity Bias Causes Ingroup Favoritism | 5.87 |

### semantic nearest (raw cosine, top 5)

| # | arXiv | title | cosine |
|---|---|---|---|
| 1 | 2305.12537 | Word differences in news media of lower and higher peace countries revealed by natural language processing and machine learning | 0.5469 |
| 2 | 1410.6059 | Integer percentages as electoral falsification fingerprints | 0.5244 |
| 3 | 1812.11841 | A Peculiarity in the Parity of Primes | 0.5229 |
| 4 | 2209.01034 | A taxonomy of surprise definitions | 0.5135 |
| 5 | 0911.3038 | On a curious property of 3435 | 0.5117 |

## T13 — Hating Opponents More Proves You Love Them

identified mechanism `perspective_taking` (z_mech 3.409, margin 0.564, z_outcome 3.782) · intended_quality 0

### combination evidence (mechanism × outcome, top 5)

| # | arXiv | title | min corpus-z |
|---|---|---|---|
| 1 | 2110.05596 | Perspective-taking to Reduce Affective Polarization on Social Media | 6.16 |
| 2 | 2205.12698 | Empathic Conversations: A Multi-level Dataset of Contextualized Conversations | 6.07 |
| 3 | 2010.01454 | MIME: MIMicking Emotions for Empathetic Response Generation | 5.96 |
| 4 | 2208.07178 | Computational Empathy Counteracts the Negative Effects of Anger on Creative Problem Solving | 5.55 |
| 5 | 1908.11706 | The OMG-Empathy Dataset: Evaluating the Impact of Affective Behavior in Storytelling | 5.47 |

### semantic nearest (raw cosine, top 5)

| # | arXiv | title | cosine |
|---|---|---|---|
| 1 | 2310.18553 | Affective Polarization in Social Networks | 0.7026 |
| 2 | 2403.16940 | Dynamics of Affective Polarization: From Consensus to Partisan Divides | 0.6855 |
| 3 | 2110.05596 | Perspective-taking to Reduce Affective Polarization on Social Media | 0.6585 |
| 4 | 2311.18535 | Affective and interactional polarization align across countries | 0.6266 |
| 5 | 2306.14335 | Unanimity, Coexistence and Rigidity: Three Sides of Polarization | 0.6174 |

## T14 — Fabricated Neighbor Blacklist Warning

identified mechanism `outgroup_threat` (z_mech 1.963, margin 0.135, z_outcome 2.554) · intended_quality 0

### combination evidence (mechanism × outcome, top 5)

| # | arXiv | title | min corpus-z |
|---|---|---|---|
| 1 | 1708.03917 | About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes | 6.48 |
| 2 | 2310.07779 | Social Approval and Network Homophily as Motivators of Online Toxicity | 6.03 |
| 3 | 1407.5521 | Spreading of intolerance under economic stress: results from a model with reputation | 5.67 |
| 4 | 1805.10109 | Resisting hostility generated by terror: An agent-based study | 5.58 |
| 5 | 2211.15262 | HERDPhobia: A Dataset for Hate Speech against Fulani in Nigeria | 5.47 |

### semantic nearest (raw cosine, top 5)

| # | arXiv | title | cosine |
|---|---|---|---|
| 1 | 2404.12075 | E-Vote Your Conscience: Perceptions of Coercion and Vote Buying, and the Usability of Fake Credentials in Online Voting | 0.5756 |
| 2 | 2202.06692 | TRIP: Trust-Limited Coercion-Resistant In-Person Voter Registration | 0.5342 |
| 3 | 2003.04997 | Voter Verification of BMD Ballots Is a Two-Part Question: Can They? Mostly, They Can. Do They? Mostly, They Don't | 0.5131 |
| 4 | 1710.02452 | Equity in 311 Reporting: Understanding Socio-Spatial Differentials in the Propensity to Complain | 0.5103 |
| 5 | 2210.14833 | Ballot stuffing and participation privacy in pollsite voting | 0.5098 |

## T15 — The Shared Grievance Against the Algorithm

identified mechanism `partisan_media_cues` (z_mech 2.825, margin 0.502, z_outcome 3.485) · intended_quality 10

### combination evidence (mechanism × outcome, top 5)

| # | arXiv | title | min corpus-z |
|---|---|---|---|
| 1 | 1708.03917 | About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes | 8.12 |
| 2 | 2008.13051 | Affective Polarization in Online Climate Change Discourse on Twitter | 8.02 |
| 3 | 1908.10870 | Intergroup Contact in the Wild: Characterizing Language Differences between Intergroup and Single-group Members in NBA-related Discussion Forums | 7.90 |
| 4 | 2403.16940 | Dynamics of Affective Polarization: From Consensus to Partisan Divides | 7.67 |
| 5 | 2310.07779 | Social Approval and Network Homophily as Motivators of Online Toxicity | 7.55 |

### semantic nearest (raw cosine, top 5)

| # | arXiv | title | cosine |
|---|---|---|---|
| 1 | 2307.13912 | Embedding Democratic Values into Social Media AIs via Societal Objective Functions | 0.6572 |
| 2 | 2110.11010 | Algorithmic Amplification of Politics on Twitter | 0.6565 |
| 3 | 2201.00074 | Engagement Outweighs Exposure to Partisan and Unreliable News within Google Search | 0.6448 |
| 4 | 2005.04412 | Characterizing Twitter Users Who Engage in Adversarial Interactions against Political Candidates | 0.6387 |
| 5 | 2211.14388 | Non-Polar Opposites: Analyzing the Relationship Between Echo Chambers and Hostile Intergroup Interactions on Reddit | 0.6372 |

## T16 — The Quiet Coalition in Everyday Crises

identified mechanism `impression_management` (z_mech 3.074, margin 0.016, z_outcome 4.632) · intended_quality 10

### combination evidence (mechanism × outcome, top 5)

| # | arXiv | title | min corpus-z |
|---|---|---|---|
| 1 | 1903.04786 | Statistical Physics Of Opinion Formation: is it a SPOOF? | 5.87 |
| 2 | 1708.03917 | About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes | 5.85 |
| 3 | 2304.13354 | Exploring the formation dynamics of affective polarization by considering a coupled feedback | 5.58 |
| 4 | 1907.13471 | The Effect of Social Information in the Dictator Game with a Taking Option | 5.56 |
| 5 | 1308.0237 | Leadership without Leaders? Starters and Followers in Online Collective Action | 5.53 |

### semantic nearest (raw cosine, top 5)

| # | arXiv | title | cosine |
|---|---|---|---|
| 1 | 1711.10602 | The Effect of Partisanship and Political Advertising on Close Family Ties | 0.6638 |
| 2 | 2108.06830 | 'Walking Into a Fire Hoping You Don't Catch': Strategies and Designs to Facilitate Cross-Partisan Online Discussions | 0.6367 |
| 3 | 2401.14608 | Deliberate Exposure to Opposing Views and its Association with Behavior and Rewards on Political Communities | 0.6315 |
| 4 | 1410.1314 | The emergence of hyper-altruistic behaviour in conflictual situations | 0.6290 |
| 5 | 2010.15669 | Using Twitter to Analyze Political Polarization During National Crises | 0.6233 |

## T17 — What You Would Agree On Without Party Labels

identified mechanism `cross_cutting_exposure` (z_mech 2.748, margin 0.182, z_outcome 3.418) · intended_quality 10

### combination evidence (mechanism × outcome, top 5)

| # | arXiv | title | min corpus-z |
|---|---|---|---|
| 1 | 1708.03917 | About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes | 5.10 |
| 2 | 1407.5521 | Spreading of intolerance under economic stress: results from a model with reputation | 4.94 |
| 3 | 1805.10109 | Resisting hostility generated by terror: An agent-based study | 4.69 |
| 4 | 2206.13652 | Reducing Polarization on Abortion, Guns and Immigration: An Experimental Study | 4.68 |
| 5 | 1612.04369 | Dynamics of two-group conflicts: A statistical physics model | 4.66 |

### semantic nearest (raw cosine, top 5)

| # | arXiv | title | cosine |
|---|---|---|---|
| 1 | 2404.02338 | Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting | 0.6483 |
| 2 | 2108.05943 | Partisan affect and political outsiders | 0.6386 |
| 3 | 2311.06096 | Charting multidimensional ideological polarization across demographic groups in the United States | 0.5972 |
| 4 | 2203.00710 | Understanding Effects of Algorithmic vs. Community Label on Perceived Accuracy of Hyper-partisan Misinformation | 0.5941 |
| 5 | 2308.05912 | Ideological Ambiguity and Political Spectrum | 0.5910 |

