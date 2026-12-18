# Neighbouring topics

Each topic here is a cause that the literature on the map's concept keeps naming. For each one `tools/map_build/around.py` searched Semantic Scholar and OpenAlex, coded from the abstract every effect a study tests, on any outcome, and sorted the outcomes. So a topic shows what a cause does beyond the map's own concept, and a fall in turnout is never counted as a fall in hostility. The codings are a language model's reading of abstracts; the Notes at the end say what a reading by hand found.

↑ = more of the topic goes with more of the map's concept. The two last columns count studies, not effects, over the rows the coder marked as the concept itself and that held when the row was read (`own_concept_read.csv`, one line per row with the reading). Each topic's own page sorts all its outcomes and gives verdicts; those are as coded and have not been read.

| Topic | Papers found | Test an effect | Effects coded | Rows coded as on the map's own concept | Studies that hold when read | Of them causal |
|---|---|---|---|---|---|---|
| [elite cues](elite-cues/report.md) | 569 | 289 | 399 | 9 | 5: 3 ↑ · 1 ↓ · 1 null · 0 mixed | 5: 3 ↑ · 1 ↓ · 1 null · 0 mixed |
| [incivility](incivility/report.md) | 1209 | 204 | 312 | 12 | 6: 3 ↑ · 0 ↓ · 1 null · 2 mixed | 4: 2 ↑ · 0 ↓ · 1 null · 1 mixed |
| [intergroup contact](intergroup-contact/report.md) | 775 | 351 | 695 | 11 | 7: 0 ↑ · 5 ↓ · 2 null · 0 mixed | 5: 0 ↑ · 4 ↓ · 1 null · 0 mixed |
| [misperceptions](misperceptions/report.md) | 643 | 93 | 140 | 8 | 6: 6 ↑ · 0 ↓ · 0 null · 0 mixed | 4: 4 ↑ · 0 ↓ · 0 null · 0 mixed |
| [negative campaigning](negative-campaigning/report.md) | 970 | 262 | 391 | 5 | 2: 2 ↑ · 0 ↓ · 0 null · 0 mixed | 1: 1 ↑ · 0 ↓ · 0 null · 0 mixed |
| [perspective taking](perspective-taking/report.md) | 460 | 90 | 168 | 2 | 2: 0 ↑ · 2 ↓ · 0 null · 0 mixed | 1: 0 ↑ · 1 ↓ · 0 null · 0 mixed |
| [political tolerance](political-tolerance/report.md) | 1201 | 58 | 74 | 3 | 1: 0 ↑ · 0 ↓ · 1 null · 0 mixed | none |
| [political violence](political-violence/report.md) | 1195 | 221 | 347 | 3 | 1: 0 ↑ · 0 ↓ · 1 null · 0 mixed | 1: 0 ↑ · 0 ↓ · 1 null · 0 mixed |
| [prejudice reduction](prejudice-reduction/report.md) | 1208 | 486 | 892 | 2 | 1: 0 ↑ · 1 ↓ · 0 null · 0 mixed | 1: 0 ↑ · 1 ↓ · 0 null · 0 mixed |

## What counts as each topic

- **elite cues** (15 outcome groups; 17 of its studies were in the map already; made 2026-12-17, coded by Gemma-4-26B-A4B-NVFP4): A cognitive heuristic where citizens rely on the messages, endorsements, or rhetoric of influential political actors, such as party leaders, experts, or government officials, to form attitudes or judgments on complex policy issues.
- **incivility** (12 outcome groups; 8 of its studies were in the map already; made 2026-12-17, coded by Gemma-4-26B-A4B-NVFP4): Incivility refers to behaviors or environmental conditions that violate social norms of politeness, ranging from interpersonal verbal aggression and insults to physical neighborhood disorder and lack of deliberativeness in discourse.
- **intergroup contact** (8 outcome groups; 11 of its studies were in the map already; made 2026-12-17, coded by Gemma-4-26B-A4B-NVFP4): Intergroup contact refers to social interactions, direct or indirect, between members of different social groups, including face-to-face meetings, cross-group friendships, imagined encounters, or observing others' interactions, aimed at influencing attitudes and reducing prejudice.
- **misperceptions** (14 outcome groups; 14 of its studies were in the map already; made 2026-12-17, coded by Gemma-4-26B-A4B-NVFP4): Inaccurate beliefs or distorted assessments regarding the characteristics, prevalence, or opinions of social, political, or economic groups and phenomena, often resulting in biased evaluations of reality.
- **negative campaigning** (10 outcome groups; 2 of its studies were in the map already; made 2026-12-17, coded by Gemma-4-26B-A4B-NVFP4): Negative campaigning refers to the use of adversarial political communication, such as attack advertising, mudslinging, or explicit critiques, intended to highlight an opponent's weaknesses, character flaws, or policy failures.
- **perspective taking** (14 outcome groups; 3 of its studies were in the map already; made 2026-12-17, coded by Gemma-4-26B-A4B-NVFP4): A cognitive and affective process involving the adoption of another person's mental state, viewpoint, or lived experience to facilitate self-other overlap and reduce intergroup bias.
- **political tolerance** (23 outcome groups; 3 of its studies were in the map already; made 2026-12-17, coded by Gemma-4-26B-A4B-NVFP4): The willingness of citizens to extend civil liberties and democratic rights to unpopular, nonconformist, or oppositional groups, even when one disagrees with their views or perceives them as a threat.
- **political violence** (19 outcome groups; 3 of its studies were in the map already; made 2026-12-17, coded by Gemma-4-26B-A4B-NVFP4): Political violence encompasses a spectrum of non-state and state-related conflict, including internal armed conflict, terrorism, rioting, insurgency, civil war, and communal violence. It is characterized by illegal or violent political action, ranging from mass political violence and revolution to specific acts of partisan or domestic terrorism.
- **prejudice reduction** (10 outcome groups; 1 of its studies were in the map already; made 2026-12-17, coded by Gemma-4-26B-A4B-NVFP4): The process of utilizing psychological interventions, such as intergroup contact, perspective-taking, or cognitive training, to decrease negative intergroup attitudes, stereotypes, and discriminatory behaviors.

## Files of a topic

`report.md` is the page to read. `effects.csv` has one row per study and effect, `outcomes.csv` the counts and verdicts per outcome group, `topic.json` the definition and the search terms, `coded.json` and `outcomes.json` what the model returned. Abstracts are publishers' texts and are not kept here. A new topic: `python3 tools/map_build/around.py <map> "<topic>"`, then `python3 tools/map_build/around_index.py <map>` and a rebuild of the search index.

## Notes

**Read on 18 December 2026 by Claude (Fable 5.2). No person has checked these codings.**

- Against the abstracts: 18 rows drawn at random, two per topic, from the rows coded as an effect on affective polarization.
  In all 18 the finding sentence is supported by the abstract. The slips are in the labels around the finding.
- Row by row: all 55 counted rows coded as an effect on affective polarization itself, read from the row (cause, outcome,
  finding). 31 hold as coded. 4 hold with the direction turned round: in the misperceptions topic a correction of a
  misperception was coded as the topic, so the fall in hostility it produced was counted as an effect of misperceptions.
  13 measure another outcome: opinion or attitude polarization, or a polarization the finding does not specify. 3 are
  moderations, not effects. 3 have a cause that is not the topic (in one of them the map's concept is the cause, one is off
  the topic). 1 compares one kind of the topic with another. Each reading is a line of `own_concept_read.csv`, and the
  table above counts by it.
- Not read: the other 3,363 effect rows. The outcome groups and verdicts in each topic's `report.md` are as coded. In the
  misperceptions topic the turned-round direction is to be expected in the other outcomes too: of the 6 correction rows
  read, 5 were coded as the topic.
- What follows for the tool: the marks "the concept itself" and "the topic / its opposite" need a second reading by a
  stronger model before they are counted. The 55 read rows can serve as its test set. Not built.
