# Top-5 closest articles per idea (v2.1 canonical mechanisms)

EMBEDDER=gte-base-en-v1.5:cpu:st6.3.0

Retrieval only — mechanisms, verdicts and novelty are the canonical v2.1 blind-run values (`novelty_scores.csv`); nothing here was re-scored. Ideas: T01–T10, the canonical blind-run set. T11–T17 were added to the ideas file after that run; they have since been scored post-hoc with the working v2.1 score (`novelty_scores_unscored.md`; a NEW experiment, canonical reports untouched) and are not part of this file. Two lists per idea:

- **combination evidence** — strongest arXiv evidence that anyone already combined the idea's identified mechanism with the study outcome (top-5 of the frozen per-mechanism `nearest_works`; score = min corpus-z of the two card projections). These are the papers the novelty verdict weighs.
- **semantic nearest** — top-5 reference abstracts by raw cosine to the idea's whole text (title | intuition | mechanism | description). Reality check: these must be topically related to the idea.

## T01 — The Decency Standard

mechanism `perspective_taking` · verdict **INCREMENTAL** · novelty 0.000000 · bestmin 6.155715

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
| 1 | 2403.08372 | Negative Impact of Online Political Incivility on Willingness to See Political Comments | 0.5877 |
| 2 | 2206.13652 | Reducing Polarization on Abortion, Guns and Immigration: An Experimental Study | 0.5361 |
| 3 | 1005.5718 | Agent-based Social Psychology: from Neurocognitive Processes to Social Data | 0.5345 |
| 4 | 2305.14964 | Detecting Multidimensional Political Incivility on Social Media | 0.5328 |
| 5 | 2310.09618 | Moral consensus and divergence in partisan language use | 0.5285 |

## T02 — The Flat Tire

mechanism `warmth_spread` · verdict **MILD-BRIDGING** · novelty 0.082427 · bestmin 6.004561

### combination evidence (mechanism × outcome, top 5)

| # | arXiv | title | min corpus-z |
|---|---|---|---|
| 1 | 2205.12652 | Group reciprocity and the evolution of stereotyping | 6.00 |
| 2 | 1908.10870 | Intergroup Contact in the Wild: Characterizing Language Differences between Intergroup and Single-group Members in NBA-related Discussion Forums | 5.91 |
| 3 | 1908.08203 | Outgroup Homogeneity Bias Causes Ingroup Favoritism | 5.85 |
| 4 | 1911.10419 | Falling Through the Cracks: Modeling the Formation of Social Category Boundaries | 5.49 |
| 5 | 1407.5521 | Spreading of intolerance under economic stress: results from a model with reputation | 5.21 |

### semantic nearest (raw cosine, top 5)

| # | arXiv | title | cosine |
|---|---|---|---|
| 1 | 2011.01624 | Results of a Single Blind Literary Taste Test with Short Anonymized Novel Fragments | 0.5642 |
| 2 | 2401.02684 | Robot Vulnerability and the Elicitation of User Empathy | 0.5613 |
| 3 | 2210.08459 | StoryER: Automatic Story Evaluation via Ranking, Rating and Reasoning | 0.5523 |
| 4 | 2310.15079 | Affective and Dynamic Beam Search for Story Generation | 0.5514 |
| 5 | 2203.09023 | Measuring Consumer Perceived Warm-Glow for Technology Adoption Modeling | 0.5485 |

## T03 — The Kind Answer

mechanism `metaperception_correction` · verdict **BRIDGING** · novelty 0.541484 · bestmin 5.162739

### combination evidence (mechanism × outcome, top 5)

| # | arXiv | title | min corpus-z |
|---|---|---|---|
| 1 | 2305.00038 | Threat Perception Modulation by Capturing Emotion, Motor and Empathetic System Responses: A Systematic Review | 5.16 |
| 2 | 2312.04804 | Hate Cannot Drive out Hate: Forecasting Conversation Incivility following Replies to Hate Speech | 4.61 |
| 3 | 2403.15449 | Hatred Stems from Ignorance! Distillation of the Persuasion Modes in Countering Conversational Hate Speech | 4.61 |
| 4 | 1609.03358 | Gain and loss of esteem, direct reciprocity and Heider balance | 4.51 |
| 5 | 1505.02539 | Heider balance, asymmetric ties, and gender segregation | 4.43 |

### semantic nearest (raw cosine, top 5)

| # | arXiv | title | cosine |
|---|---|---|---|
| 1 | 2203.09023 | Measuring Consumer Perceived Warm-Glow for Technology Adoption Modeling | 0.5733 |
| 2 | 2204.12713 | Extending the Technology Acceptance Model 3 to Incorporate the Phenomenon of Warm-Glow | 0.5441 |
| 3 | 1602.07388 | The Myopia of Crowds: A Study of Collective Evaluation on Stack Exchange | 0.5438 |
| 4 | 2312.04804 | Hate Cannot Drive out Hate: Forecasting Conversation Incivility following Replies to Hate Speech | 0.5432 |
| 5 | 2005.03998 | The effect of norm-based messages on reading and understanding COVID-19 pandemic response governmental rules | 0.5373 |

## T04 — Pride in Our Voters

mechanism `superordinate_identity` · verdict **INCREMENTAL** · novelty 0.000000 · bestmin 7.289699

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
| 1 | 2108.05943 | Partisan affect and political outsiders | 0.6154 |
| 2 | 2310.18553 | Affective Polarization in Social Networks | 0.5898 |
| 3 | 2308.10862 | Election Polarization: Mapping citizen divisions through elections | 0.5861 |
| 4 | 2310.09618 | Moral consensus and divergence in partisan language use | 0.5730 |
| 5 | 2305.08383 | The Impact of Incumbent/Opposition Status and Ideological Similitude on Emotions in Political Manifestos | 0.5726 |

## T05 — Closer on the Issues Than You Think

mechanism `cross_cutting_exposure` · verdict **BRIDGING** · novelty 0.574741 · bestmin 5.101752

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
| 1 | 2311.06096 | Charting multidimensional ideological polarization across demographic groups in the United States | 0.6241 |
| 2 | 2310.09618 | Moral consensus and divergence in partisan language use | 0.6189 |
| 3 | 2010.15669 | Using Twitter to Analyze Political Polarization During National Crises | 0.6101 |
| 4 | 1409.7254 | Partisan Sharing: Facebook Evidence and Societal Consequences | 0.6095 |
| 5 | 2304.12559 | Attraction by pairwise coherence explains the emergence of ideological sorting | 0.5921 |

## T06 — One Country First

mechanism `cross_cutting_exposure` · verdict **BRIDGING** · novelty 0.574741 · bestmin 5.101752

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
| 1 | 2404.02338 | Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting | 0.6090 |
| 2 | 2311.06096 | Charting multidimensional ideological polarization across demographic groups in the United States | 0.5871 |
| 3 | 1409.7254 | Partisan Sharing: Facebook Evidence and Societal Consequences | 0.5818 |
| 4 | 2310.09618 | Moral consensus and divergence in partisan language use | 0.5816 |
| 5 | 2108.06830 | 'Walking Into a Fire Hoping You Don't Catch': Strategies and Designs to Facilitate Cross-Partisan Online Discussions | 0.5713 |

## T07 — Someone You Know

mechanism `superordinate_identity` · verdict **INCREMENTAL** · novelty 0.000000 · bestmin 7.289699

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
| 1 | 2108.05943 | Partisan affect and political outsiders | 0.6500 |
| 2 | 2404.02338 | Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting | 0.5997 |
| 3 | 1409.7254 | Partisan Sharing: Facebook Evidence and Societal Consequences | 0.5909 |
| 4 | 2108.06830 | 'Walking Into a Fire Hoping You Don't Catch': Strategies and Designs to Facilitate Cross-Partisan Online Discussions | 0.5781 |
| 5 | 1503.07711 | Ideological and Temporal Components of Network Polarization in Online Political Participatory Media | 0.5675 |

## T08 — They Don't Dislike You Either

mechanism `perspective_taking` · verdict **INCREMENTAL** · novelty 0.000000 · bestmin 6.155715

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
| 1 | 2108.05943 | Partisan affect and political outsiders | 0.5957 |
| 2 | 2310.18553 | Affective Polarization in Social Networks | 0.5929 |
| 3 | 2108.06830 | 'Walking Into a Fire Hoping You Don't Catch': Strategies and Designs to Facilitate Cross-Partisan Online Discussions | 0.5894 |
| 4 | 2310.09618 | Moral consensus and divergence in partisan language use | 0.5851 |
| 5 | 2307.16359 | Discerning media bias within a network of political allies and opponents: Disruption by partisans | 0.5771 |

## T09 — The Goods You Share

mechanism `impression_management` · verdict **MILD-BRIDGING** · novelty 0.158052 · bestmin 5.865879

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
| 1 | 1205.2825 | Ingroup favoritism and intergroup cooperation under indirect reciprocity based on group reputation | 0.6163 |
| 2 | 2103.14619 | Inequality, Identity, and Partisanship: How redistribution can stem the tide of mass polarization | 0.6112 |
| 3 | 1409.7254 | Partisan Sharing: Facebook Evidence and Societal Consequences | 0.6082 |
| 4 | 1608.06435 | Paradox of integration -- a computational model | 0.6055 |
| 5 | 1907.13471 | The Effect of Social Information in the Dictator Game with a Taking Option | 0.6046 |

## T10 — Where Politics Comes From

mechanism `attribution_reframing` · verdict **FOCUSED** · novelty 0.916081 · bestmin 4.475801

### combination evidence (mechanism × outcome, top 5)

| # | arXiv | title | min corpus-z |
|---|---|---|---|
| 1 | 1907.13471 | The Effect of Social Information in the Dictator Game with a Taking Option | 4.48 |
| 2 | 2103.14619 | Inequality, Identity, and Partisanship: How redistribution can stem the tide of mass polarization | 4.38 |
| 3 | 2012.10838 | Modeling confirmation bias and peer pressure in opinion dynamics | 4.33 |
| 4 | 2002.12464 | "Do the Right Thing" for Whom? An Experiment on Ingroup Favouritism, Group Assorting and Moral Suasion | 4.26 |
| 5 | 1304.0965 | The effect of quenched disorder in neutral theories | 4.21 |

### semantic nearest (raw cosine, top 5)

| # | arXiv | title | cosine |
|---|---|---|---|
| 1 | 2310.09618 | Moral consensus and divergence in partisan language use | 0.6059 |
| 2 | 2311.06096 | Charting multidimensional ideological polarization across demographic groups in the United States | 0.5966 |
| 3 | 2010.15669 | Using Twitter to Analyze Political Polarization During National Crises | 0.5644 |
| 4 | 1409.7254 | Partisan Sharing: Facebook Evidence and Societal Consequences | 0.5623 |
| 5 | 2108.05943 | Partisan affect and political outsiders | 0.5606 |

