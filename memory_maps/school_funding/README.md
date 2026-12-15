# Memory map: public support for public school funding

264 checked papers, 1997-2026; 176 of them bear directly on the topic (relevance 2 or 3) and are the ones a review uses. Built 2026-12-15.

## Claims the map is organised around

- **C1 Measurement** (26 papers). Support for school spending is measured with more-or-less spending items, willingness-to-pay and tax items, trade-off and budget-allocation tasks, and votes in local school finance referenda; unconstrained items overstate support, which falls once a tax price or a competing spending area is named.
- **C2 Treatments tested and information effects** (58 papers). Survey experiments have tested which treatments and messages change support for school spending: telling citizens what is currently spent per pupil or what teachers earn lowers support, because most underestimate both; information that local schools are underfunded, perform poorly relative to others, or that money improves outcomes can raise it; naming the tax cost lowers it; investment, fairness and partisan frames shift it only modestly. Information effects are sizeable, replicate across countries, and are measured right after the treatment.
- **C3 Self-interest** (48 papers). Material self-interest shapes support for school funding: parents of school-age children are more supportive, the elderly less so (with exceptions for long-time residents and those with local family ties), and homeowners support spending that raises house values; yet self-interest explains less than ideology and general attitudes towards government.
- **C4 Taxes and trade-offs** (104 papers). Support depends on how the spending is paid for: it drops when tied to higher taxes, debt or cuts to other programmes; education usually wins against other spending areas in forced trade-offs but loses much of its majority when the cost falls on the respondent, and earmarking or local control raises willingness to pay.
- **C5 Trust and school performance** (56 papers). Trust in government and perceived school quality and efficiency condition support: people who believe money is wasted are less willing to spend, performance and accountability information shifts support for local school taxes, and evidence that spending is used well raises it.
- **C6 Partisanship, cues and frames** (63 papers). Partisanship and ideology structure spending preferences (the left is more supportive), elite and party cues move opinion on education policy, and frames such as investment in children and the economy, fairness and equal opportunity, or teacher shortages shift support only modestly.
- **C7 Diversity and redistribution** (52 papers). Support for public school spending is lower when beneficiaries are seen as an out-group: ethnic and racial diversity, immigrant pupil shares and an ethnic gap between older voters and school-age children reduce support, and redistribution towards poorer districts gets less support from those who would pay.
- **C8 Differences across people and countries** (105 papers). Effects of information and framing differ by prior knowledge, partisanship, parent status and income; most evidence comes from the United States and Germany, results from locally funded systems do not transfer directly to centrally funded ones, and survey-experimental effects are measured immediately, so their persistence and their link to votes are rarely shown.

## Counts

Relevance: 3 103, 2 73, 1 69, 0 19 (3 = on the topic, 0 = off it).

Roles (relevance 2 or 3): support 78, background 47, threat 44, contradict 7.

Designs (relevance 2 or 3): survey experiment 70, cross-sectional survey 39, natural or quasi-experiment 19, panel 14, cross-national comparison 10, other 7, field or lab experiment 6, review or theory 4, text or behavioural data 3, qualitative 2, measurement validation 1, meta-analysis 1.

Read from the full text: 16; from the abstract: 248. With a quote found again in the paper's text: 256.

## How it was built

A search of Semantic Scholar and OpenAlex plus seed papers and one hop of their citations; a ranking of the candidates with an embedding model; screening on title and abstract; a check of every reference against Crossref; reading of the open full texts; and one evidence row per paper, with a quote that was found again in the paper's abstract or text.

Models, with the number of answers each gave: ranking: vllm/google/embeddinggemma-2; screen: MiniMax-M3.1-Flash (420); fulltext: MiniMax-M3.1-Flash (16); brief: MiniMax-M3.1-Flash; evidence: MiniMax-M3.1-Flash (264). Every row names the model that screened the paper (`screen_model`) and the model that wrote its fields (`evidence_model`).

## Files

- `evidence.json`: the header and one row per paper.
- `references.bib`: one BibTeX entry per row of the build, keyed by the row's id (E1, E2, ...).

## Limits

- The role of a paper (support, threat, contradict, background) and its relevance are the model's judgement of the abstract or text, not a human coding.
- `year` is the year the search gave (often first online); the reference in `cite` and `short` has the publication year from Crossref. The two differ in 82 rows.
- 8 rows have no quote, because no quote could be found again in the paper's text; such a row stands on its finding alone.
