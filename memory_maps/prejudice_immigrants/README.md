# Memory map: prejudice towards immigrants and prejudice reduction

375 checked papers, 2002-2026; 374 of them bear directly on the topic (relevance 2 or 3) and are the ones a review uses. Built 2026-12-15.

## Claims the map is organised around

- **C1 Measurement** (37 papers). Prejudice towards immigrants is measured with social distance items (neighbour, co-worker, in-law), feeling thermometers, stereotype and trait ratings, perceived-threat scales and admission preferences; attitudes towards immigrants as people and towards immigration policy are related but distinct, and direct questions understate hostility because of social desirability, as list experiments and implicit measures show.
- **C2 Threat and immigrant attributes** (122 papers). Hostility towards immigrants rests more on cultural and sociotropic concerns (threat to national identity, norms and the country's economy) than on personal economic competition; who the immigrant is (skill, language, origin, religion, legal status) changes acceptance strongly in conjoint experiments.
- **C3 Intergroup contact** (115 papers). Intergroup contact lowers prejudice towards immigrants and other out-groups on average, in its direct, extended, imagined and media (parasocial) forms; effects are smaller in randomized experiments with adults and ethnic out-groups than in correlational studies, negative contact raises prejudice, and mere exposure without interaction (for example sudden refugee arrivals) can raise hostility.
- **C4 Perspective-taking and narratives** (64 papers). Perspective-taking and narrative interventions (personal stories, non-judgmental exchange of experiences, perspective-getting, deep canvassing) reduce exclusionary attitudes towards immigrants, with effects that last weeks to months in field experiments, while brief empathy appeals have small or short-lived effects.
- **C5 Information and misperceptions** (65 papers). People overestimate the number of immigrants and misperceive their origin, religion, employment, welfare use and crime; correcting these misperceptions with facts changes beliefs but leaves attitudes towards immigrants and policy preferences mostly unchanged, whereas information about individual immigrants or their contributions moves attitudes more.
- **C6 Norms, cues and identity** (65 papers). Social norms, elite and in-group cues and identity appeals move expressed prejudice in both directions: anti-prejudice norms, messages from in-group leaders and appeals to a shared or common identity lower hostility, while xenophobic rhetoric, threatening events and signals that prejudice is widely shared make its expression more acceptable.
- **C7 Treatments tested and their effects** (128 papers). Treatments and messages tested to lower prejudice towards immigrants (contact, perspective-taking and narratives, factual corrections, norm, cue and identity appeals) are mostly light-touch and measured with immediate self-reports; their average effects are small, decay within days or weeks, show publication bias and rarely reach behaviour, and some treatments produce null results or backlash.
- **C8 Differences across people and countries** (190 papers). Effects of interventions and the drivers of prejudice towards immigrants differ across people (education, ideology, prior attitudes, age) and contexts (country, immigrant group, local immigrant share, salience of a refugee crisis), so results from the United States or from student samples do not transfer directly to European mass publics.

## Counts

Relevance: 3 344, 2 30, 1 1 (3 = on the topic, 0 = off it).

Roles (relevance 2 or 3): support 215, threat 124, background 18, contradict 17.

Designs (relevance 2 or 3): survey experiment 118, field or lab experiment 98, cross-sectional survey 55, review or theory 25, panel 18, natural or quasi-experiment 16, cross-national comparison 15, meta-analysis 11, measurement validation 7, qualitative 4, other 4, text or behavioural data 3.

Read from the full text: 29; from the abstract: 346. With a quote found again in the paper's text: 355.

## How it was built

A search of Semantic Scholar and OpenAlex plus seed papers and one hop of their citations; a ranking of the candidates with an embedding model; screening on title and abstract; a check of every reference against Crossref; reading of the open full texts; and one evidence row per paper, with a quote that was found again in the paper's abstract or text.

Models, with the number of answers each gave: ranking: vllm/google/embeddinggemma-2; screen: MiniMax-M3.1-Flash (420); fulltext: MiniMax-M3.1-Flash (30); brief: MiniMax-M3.1-Flash; evidence: MiniMax-M3.1-Flash (375). Every row names the model that screened the paper (`screen_model`) and the model that wrote its fields (`evidence_model`).

## Files

- `evidence.json`: the header and one row per paper.
- `references.bib`: one BibTeX entry per row of the build, keyed by the row's id (E1, E2, ...).

## Limits

- The role of a paper (support, threat, contradict, background) and its relevance are the model's judgement of the abstract or text, not a human coding.
- `year` is the year the search gave (often first online); the reference in `cite` and `short` has the publication year from Crossref. The two differ in 98 rows.
- 20 rows have no quote, because no quote could be found again in the paper's text; such a row stands on its finding alone.
