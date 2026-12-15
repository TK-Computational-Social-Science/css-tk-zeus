# Memory map: individual-level polarization and affect

366 checked papers, 2011-2026; 362 of them bear directly on the topic (relevance 2 or 3) and are the ones a review uses. Built 2026-12-15.

## Claims the map is organised around

- **C1 Measurement** (85 papers). Individual-level affective polarization is measured with party feeling thermometers or like-dislike scales, social distance, trait ratings and trust; these measures agree only moderately, and multiparty systems need spread- or distance-based indices over all parties rather than a two-party in-minus-out gap.
- **C2 Partisan identity and sorting** (101 papers). Affective polarization at the individual level rests on partisan social identity (strength of identification, sorting of social identities) more than on issue disagreement; ideological extremity and issue positions explain only part of it.
- **C3 Ideological and perceived polarization** (64 papers). Individual-level ideological and issue polarization (extremity, constraint, distance between partisans) is a distinct quantity from affect; mass publics are less polarized on issues than they perceive themselves to be (false polarization, misperceived out-party composition), and correcting the misperceptions lowers animosity.
- **C4 Political emotions** (50 papers). Discrete political emotions at the individual level (anger, anxiety or fear, enthusiasm, hope) have distinct antecedents and consequences; anger in particular strengthens partisan loyalty and hostility toward the out-party.
- **C5 Survey and wording effects** (11 papers). Survey measures of partisan affect and political emotion are sensitive to wording, scale format, question order and context, social desirability and expressive responding, so the measured distribution depends on the protocol.
- **C6 Democratic consequences** (118 papers). The link between individual-level affective polarization and democratic attitudes or behaviour (support for norm violations, accountability) is weaker and more conditional than often assumed.
- **C7 Countries and party systems** (120 papers). Individual-level affective and ideological polarization differ across countries and party systems (two-party and multiparty, established and new democracies); measures and drivers developed for the United States do not transfer directly.
- **C8 Treatments tested and their effects** (76 papers). Treatments and messages tested to reduce affective polarization (correcting misperceptions and meta-perceptions about the out-party, cross-party contact and conversation, appeals to a common national identity, cues of warmth between party elites, perspective-taking) lower animosity modestly and for a short time, and lowering animosity does not by itself change anti-democratic attitudes or political behaviour.

## Counts

Relevance: 3 334, 2 28, 1 4 (3 = on the topic, 0 = off it).

Roles (relevance 2 or 3): support 188, threat 99, background 51, contradict 24.

Designs (relevance 2 or 3): cross-sectional survey 85, survey experiment 64, field or lab experiment 48, panel 44, cross-national comparison 38, review or theory 32, measurement validation 16, text or behavioural data 11, other 8, natural or quasi-experiment 7, meta-analysis 5, qualitative 4.

Read from the full text: 71; from the abstract: 295. With a quote found again in the paper's text: 358.

## How it was built

A search of Semantic Scholar and OpenAlex plus seed papers and one hop of their citations; a ranking of the candidates with an embedding model; screening on title and abstract; a check of every reference against Crossref; reading of the open full texts; and one evidence row per paper, with a quote that was found again in the paper's abstract or text.

Models, with the number of answers each gave: ranking: vllm/google/embeddinggemma-2; screen: MiniMax-M3.1-Flash (420); fulltext: MiniMax-M3.1-Flash (73); brief: MiniMax-M3.1-Flash; evidence: MiniMax-M3.1-Flash (366). Every row names the model that screened the paper (`screen_model`) and the model that wrote its fields (`evidence_model`).

## Files

- `evidence.json`: the header and one row per paper.
- `references.bib`: one BibTeX entry per row of the build, keyed by the row's id (E1, E2, ...).

## Limits

- The role of a paper (support, threat, contradict, background) and its relevance are the model's judgement of the abstract or text, not a human coding.
- `year` is the year the search gave (often first online); the reference in `cite` and `short` has the publication year from Crossref. The two differ in 88 rows.
- 8 rows have no quote, because no quote could be found again in the paper's text; such a row stands on its finding alone.

## Notes

- 2026-12-15: this build replaces the map of 14 December (376 papers). 327 papers are in both; 49 of the earlier ones are gone and 39 are new. Claim C8 (treatments tested and their effects) is new. In the earlier map the evidence rows were written by GLM-5.3 and the screening was done by other models; here one model did every reading and writing step.
