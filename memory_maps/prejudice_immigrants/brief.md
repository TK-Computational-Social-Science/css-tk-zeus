# Literature memory map: prejudice towards immigrants and how to reduce it (15 December 2026)

Memory for a research harness that creates and grades proposals for survey experiments on lowering prejudice towards immigrants.
Pipeline: Semantic Scholar search (30 queries) + OpenAlex search (8 queries) + 53 seed papers + 0 seed DOIs + one hop of citations of 4 key papers (citing papers from 2019 on).
Pre-filter and embedding rank (vllm/google/embeddinggemma-2 via Bifrost), then screening of the top 420 on title and abstract with MiniMax-M3.1-Flash (420); every finding needs an exact quote found in the abstract (verified for 396). Relevant entries verified through Crossref. Full text read for 30 papers with MiniMax-M3.1-Flash (30), quotes checked against the text. Brief written by MiniMax-M3.1-Flash from the verified entries, by entry key only.
Text calls: 0 new, 0 from cache, 31 answered by the fallback model.
Counts: 420 ranked, 393 relevant (2-3), 375 verified, 92 used in this brief.

## (a) Measurement

- Vezzali and Giovannini (2011) [K01] Daily workplace contact with immigrant workers improved explicit policy attitudes and implicit attitudes, partly through fewer negative stereotypes.
- Tripp and Kam (2026) [K03] Americans linked refugees to humanitarian themes and immigrants to political, fairness, and threat themes, but these themes did not change group affect or policy preferences.
- Biglin and Purdam (2023) [K04] Some surveys treat majority identity as normal and immigrants negatively, so question wording may bias attitude estimates.
- Igarashi and Nagayoshi (2022) [K05] Japanese list experiments found more negative immigrant attitudes in direct questions than in indirect lists, showing that some respondents hide prejudice.
- Pottie-Sherman and Wilkes (2017) [K07] Across 487 effects from 55 studies, immigrant group size had no consistent link with prejudice, and measurement explained some variation.
- Armagan Bogatekin et al. (2025) [K08] US respondents fell into four types in how they perceived immigrants, Muslims, refugees, and other minorities.
- Flores and Azar (2023) [K98] White Americans’ perceived immigrant archetypes predicted immigration attitudes more strongly than most other variables and were not fully based on reality.
- Cucco et al. (2026) [K141] One study compares stereotype, semantic differential, and Bogardus social distance measures and finds that prejudice has several parts.
- Stiers and Hooghe (2024) [K144] Two Belgian anti-immigrant batteries correlated at 0.716, formed one broad factor, and showed nearly the same determinants and consequences.
- Rinken et al. (2021) [K149] List experiments produced higher estimates of anti-immigrant sentiment than direct questions, showing social desirability bias.

## (b) What drives prejudice towards immigrants

- HAINMUELLER and HISCOX (2010) [K09] A nationwide US experiment found that immigrant skill strongly changed admission preferences, while standard economic self-interest models did not explain them.
- Hainmueller and Hiscox (2007) [K11] European data showed that cultural values and economic literacy explained about 65% of education’s effect on immigration support.
- Bansak et al. (2016) [K12] European asylum conjoint data showed that employability, vulnerability, testimony, language, and religion shaped acceptance, with employability concerns focused on society-wide effects.
- WIMMER et al. (2025) [K13] Across 22 countries, immigrants from geopolitical rivals were 7.6 percentage points less likely to receive permanent residence, especially among strong national identifiers.
- SIDES and CITRIN (2007) [K14] Across 20 European countries, people overestimated immigration, and cultural and national identities predicted opposition more strongly than economic dissatisfaction.
- Allen et al. (2026) [K15] A conjoint study found that socially essential occupations raised admission preferences more than skill or economic-benefit ratings, showing the role of social usefulness.
- SNIDERMAN et al. (2004) [K42] Dutch survey experiments found that national identity concerns outweighed economic advantages in exclusionary reactions, while situational triggers added support for exclusion.
- Hainmueller and Hopkins (2014) [K47] A review of US, Canadian, and Western European evidence found that society-wide cultural and economic concerns mattered more than personal economic circumstances.
- Pardos‐Prado and Xena (2019) [K53] European data showed that low skill transfer and job insecurity predicted hostility even without actual migrant exposure, so economic competition cannot be dismissed.
- Dennison (2022) [K85] A review of 68 experiments found that several communication strategies work, while stock corrections and self-interest appeals are mostly weak.
- Elçi et al. (2026) [K88] Turkish evidence showed that cultural and identity-based factors dominated refugee acceptance, while economic concerns mattered less.
- Dennison and Geddes (2021) [K107] Across 49 countries, concern about immigration-related social conflict exceeded unemployment and cultural concerns in many countries.
- Hainmueller and Hopkins (2012) [K110] A US conjoint analysis found that education, work plans, legal status, origin, and language strongly shaped admission, with little variation by education, party, or labor-market position.

## (c) Contact

- Meleady and Forder (2019) [K19] A cross-sectional study and an experiment found that negative contact with immigrants raises prejudice and lowers future contact, while trust-violating contact worsens views of Chinese people.
- Tayınmak and Erol Korkmaz (2026) [K24] A randomized imagined-contact study in Türkiye found no change in explicit or implicit attitudes toward Syrian immigrants.
- Vrdoljak et al. (2024) [K30] A four-session school intervention improved younger primary pupils’ refugee attitudes and contact intentions after one week and 2.5 months.
- PALUCK et al. (2019) [K51] A meta-analysis of 27 randomized contact studies with delayed measures found that contact usually reduced prejudice, but effects were weaker for ethnic and racial prejudice.
- HANGARTNER et al. (2019) [K52] A distance-to-Turkey instrument study found that sudden refugee arrivals caused lasting hostility toward refugees, immigrants, and Muslims.
- Steinmayr (2021) [K55] Evidence from border and host municipalities found that passing exposure increased far-right voting, while sustained contact with refugees reduced it.
- Zhou and Lyall (2025) [K58] A randomized trial with 1,276 people gave locals 360 to 720 hours of contact over six months in Afghanistan but found no attitudinal or behavioral change.
- Lowe (2025) [K73] A meta-analysis of 41 preregistered contact experiments found average effects of about one-tenth of a standard deviation and little transfer beyond those contacted.
- Lemmer and Wagner (2015) [K74] A meta-analysis found that direct and indirect contact interventions improved ethnic attitudes, persisted over time, and generalized to other out-groups.
- Choi (2024) [K78] PISA 2018 data from 61 countries showed that contact alone had limited links with immigrant attitudes, while contact plus global citizenship education had positive links.
- Friehs et al. (2024) [K116] Cross-lagged models of 31 longitudinal datasets found contact-attitude links between people, but not within the same people over time.
- Pollmanns and Van Assche (2025) [K137] European survey data showed that positive extended contact had a stronger link with immigrant attitudes among authoritarians, while negative extended contact was harmful at all authoritarianism levels.
- Li et al. (2025) [K191] A three-wave US panel found that interactive social-media contact with Ukrainian refugees raised both empathy and perceived threat, which predicted attitudes in opposite directions.
- Kende et al. (2025) [K258] A meta-analysis of 169 effects from 18 countries found that contact frequency linked only to affective liking, not cognitive or behavioral prejudice toward Roma.

## (d) Perspective-taking and narratives

- KALLA and BROOCKMAN (2020) [K25] Field experiments found that non-judgmental exchanges of narratives reduced exclusionary attitudes toward unauthorized immigrants for at least four months, while arguments alone did not.
- Audette et al. (2026) [K26] A representative Kenyan survey experiment found that Somali refugee personal narratives improved intergroup and policy attitudes, including among people with negative priors.
- Igartua and Cachón-Ramón (2023) [K28] Two experiments found that empathy or similarity prompts increased identification with immigrant narratives, which reduced counterarguing and threat and improved outgroup attitudes.
- Adida et al. (2025) [K29] Three large studies found that a perspective-getting story about a Muslim Somali refugee raised warmth, refugee admission support, and willingness to write a supportive letter.
- Adida et al. (2018) [K60] A brief perspective-taking exercise raised willingness to write a supportive letter to Syrian refugees by 2 to 5 percentage points, while information had no effect.
- Bandiera et al. (2026) [K164] Three Colombian experiments found that economic and humanitarian narratives raised positive feelings, with economic effects lasting at least two weeks while humanitarian effects faded.
- LARSON and LEWIS (2025) [K180] A Ugandan field experiment found that perspective-taking raised refugee attitudes by 2.5 points at once and 1.1 points after two to three weeks, with mixed network spillovers.
- Moore-Berg et al. (2026) [K195] Two studies found that stories of deported undocumented military veterans reduced anti-immigrant attitudes and opposition to anti-immigrant policies.
- Costello et al. (2025) [K215] An AI-led deep-canvassing trial reduced prejudice by d=-0.13 and raised pro-immigration policy support by d=0.15, with partial effects after five weeks.

## (e) Information and corrections

- Hopkins et al. (2019) [K33] Seven US survey experiments correcting foreign-born population size changed perceived size but had little effect on immigration attitudes.
- Alesina et al. (2018) [K34] Information about immigrant shares and origins did not change redistribution preferences, while narratives had stronger effects.
- Jørgensen and Osmundsen (2022) [K35] Danish corrections updated beliefs about population size, welfare use, and crime but did not change policy preferences.
- Arin et al. (2024) [K36] UK and German respondents overestimated immigrant shares, and corrections worked unevenly across countries and groups, with stronger effects among German men, centrists, and highly educated respondents.
- Griaznova et al. (2026) [K37] Italian respondents usually resisted changing migrant attitudes after corrective statistics, with some backlash.
- Haaland and Roth (2020) [K64] US evidence of no adverse labor-market effect raised support for immigration and petition signatures, with lasting effects.
- THORSON and ABDELAATY (2023) [K84] Correcting knowledge of refugee policy procedures raised support, while correcting expected policy outcomes did not.
- Grigorieff et al. (2020) [K124] Information about characteristics of legal immigrants improved attitudes for one month, with larger effects among Republicans and people initially hostile.
- Sijilmassi et al. (2025) [K136] Information about immigrants’ intent to contribute and efforts to overcome hardship reduced misperceptions and modestly reduced opposition, with smaller effects among anti-immigration voters.
- Dylong and Uebelmesser (2026) [K140] Accurate information about the regional immigrant population raised support, especially among people with less prior contact and for high-skilled immigrants.
- Abascal et al. (2021) [K145] US facts about immigration’s crime, job, and tax effects raised support, while information about English acquisition did not.

## (f) Norms, cues and identity appeals

- Bursztyn et al. (2020) [K40] US experiments showed that the rising popularity of xenophobic views made people more willing to express them and less worried about social judgment.
- Brader et al. (2008) [K41] Elite messages about immigration costs changed opposition and action partly through anxiety, and effects depended on the immigrant group shown.
- Long et al. (2024) [K46] Dutch studies found that an equality norm lowered prejudice toward migrants, but only among rightists.
- Schmidt-Catran and Czymara (2023) [K72] Across European countries, exclusionary elite discourse raised native anti-immigrant attitudes, while inclusionary discourse lowered them, with stronger polarization on the right.
- Dierckx et al. (2022) [K76] A national-identity prime made naturalized citizens more anti-immigrant.
- Choi et al. (2019) [K80] A trial in 28 German cities found that shared integration norms reduced, but did not remove, bias linked to religious difference.
- WILLIAMSON et al. (2021) [K128] US survey experiments showed that priming family immigration histories gives small, consistent increases in inclusionary attitudes through empathy.
- Álvarez-Benjumea (2025) [K142] A review found that anti-prejudice norms shape expression, can change after trigger events, and depend on sanctions and visible violations.
- Reny and Gest (2024) [K220] Anti-exclusionary messages changed immigration attitudes only when elites also reinforced a shared identity with the audience.

## (g) Treatments tested and what they did

- Vezzali and Giovannini (2011) [K01] Daily workplace contact improved explicit and implicit attitudes toward immigrants and reduced negative stereotypes.
- Dylong et al. (2024) [K02] Two representative population surveys found robust null effects of moderate economic priming on immigrant attitudes and policy preferences.
- KALLA and BROOCKMAN (2020) [K25] Non-judgmental narrative exchanges reduced exclusionary attitudes for at least four months, while arguments alone did not.
- Paluck et al. (2021) [K27] A meta-analysis found that 76% of studies used light-touch interventions, long-term effects were unclear, and publication bias may exaggerate effectiveness.
- Adida et al. (2025) [K29] Combining perspective-getting and information had additive effects, and bundling the two may prevent backlash.
- Long et al. (2024) [K46] An equality norm lowered prejudice toward migrants, but only among rightists.
- PALUCK et al. (2019) [K51] Twenty-four of 27 randomized comparisons favored contact, but ethnic and racial effects were weaker, and larger studies estimated smaller effects.
- Kosic et al. (2026) [K56] A brief 360-degree video reduced implicit racial prejudice in both conditions, while negative emotions and behavioral intentions changed only in the positive-contact condition.
- Adida et al. (2018) [K60] A brief perspective-taking exercise raised supportive-letter writing by 2 to 5 percentage points, while information had no significant effect.
- Yabanci and Elçi (2026) [K66] Brief solidarity and bias-disrupting narratives improved pro-refugee attitudes and action intentions, especially among people with little prior refugee contact.
- Choi et al. (2019) [K80] Shared integration norms reduced religious bias in 28 German cities but did not eliminate it.
- THORSON and ABDELAATY (2023) [K84] Correcting policy procedures raised refugee support, while correcting policy outcomes had no effect.
- Dennison (2022) [K85] A review of 68 experiments found several communication strategies effective, while stock corrections and self-interest appeals were mostly ineffective.
- Wiig et al. (2025) [K91] Information videos on irregular migration had no significant overall effect, though they indirectly improved attitudes and made respondents more critical of unskilled migrants.
- Florio (2021) [K96] Immigration information improved policy attitudes and corrected population estimates more than meeting a refugee, but neither treatment changed feelings toward immigrants.
- Lee (2023) [K106] A difference-in-differences study found that teaching a narrow form of national identity increased exclusionary attitudes toward immigrants.
- Alvarez-Benjumea and Winter (2020) [K111] After terrorist attacks, anti-refugee expressions rose when anti-minority comments made prejudice norms unclear, but the same rise did not occur for other minorities.
- Schemer and Meltzer (2020) [K127] Two experiments found that negative parasocial and vicarious contact increased prejudice toward refugees, and prior personal contact did not prevent this.
- Dylong and Uebelmesser (2026) [K140] Accurate regional population information raised support, especially among respondents with less prior contact and for high-skilled immigrants.
- Abascal et al. (2021) [K145] Facts about crime, jobs, and taxes raised support for immigration, while information about English acquisition did not.
- Kovács and Ochrana (2026) [K146] A review found that most intervention outcomes were short term and survey based, with only a smaller subset measuring consequential behavior.
- Lazarev and Sharma (2017) [K161] Religious identity primes increased donations and support for Syrian refugees, but information about refugees’ economic costs removed the pro-refugee effects.
- Facchini et al. (2022) [K163] Japanese information about immigration’s social and economic benefits raised support for open policy and political action, with smaller effects lasting 10 to 12 days.
- Bandiera et al. (2026) [K164] Colombian economic narratives produced durable positive effects for at least two weeks, while humanitarian effects faded and worked better as video.
- Avdagic and Savage (2024) [K170] In Germany, negative fiscal frames were stronger than positive frames, especially among extreme ideologues with frame-congruent attitudes.
- LARSON and LEWIS (2025) [K180] Brief perspective-taking raised Ugandan refugee attitudes immediately and after two to three weeks, but network spillovers were mixed and outcomes were survey based.
- Moore-Berg et al. (2026) [K195] Videos about deported undocumented military veterans reduced anti-immigrant attitudes and opposition to anti-immigrant policies.
- Kustov and Landgrave (2026) [K201] A nationally representative US experiment with 1,000 people found that short verifiable narratives about administrative barriers increased support for open immigration policies.
- Costello et al. (2025) [K215] AI-led deep canvassing produced small immediate prejudice and policy effects, with some effects remaining after five weeks.
- Voelkel et al. (2022) [K230] Across three experiments with 4,616 people, information about economic contribution plus an in-group loyalty frame increased support for legal immigration.
- Weiss et al. (2023) [K252] Two Israeli school field experiments found that a diversity program reduced prejudice and increased some pro-diversity behavior for up to 13 weeks.
- Hangartner et al. (2021) [K255] In a Twitter field experiment, empathy counterspeech increased deletion of xenophobic posts by 0.2 standard deviations and reduced new hate speech by 0.1 over four weeks, while humor and warnings failed.

## (h) Differences across people and countries

- Bansak et al. (2016) [K12] Anti-Muslim bias was about twice as strong on the right as on the left, although main attribute effects were similar across groups and European countries.
- Audette et al. (2026) [K26] Somali refugee narratives improved attitudes even among Kenyan respondents with more negative predispositions.
- Vrdoljak et al. (2024) [K30] Benefits in the Croatian school intervention were concentrated among children up to age 11, with more varied responses among older children.
- Hainmueller and Hopkins (2014) [K47] Attitude drivers differed across countries, with society-wide economic concerns stronger in the US and UK and cultural conflict equally important in Japan and Korea.
- PALUCK et al. (2019) [K51] Contact evidence was concentrated among children and young adults, with no ethnic or racial contact studies including people over 25.
- Aytekin (2026) [K62] World Values Survey data showed large cross-country differences in attitudes and linked them to refugee burdens and national economic conditions.
- Rapp et al. (2026) [K118] Perspective-taking was less effective among people with strong anti-immigrant attitudes and increased bias involving gender and profession.
- De Coninck et al. (2021) [K143] Younger and more educated Europeans held more positive refugee attitudes, but country patterns differed and the data could not show that contact caused change.
- Bandiera et al. (2026) [K164] Colombian narrative effects may transport more to countries with liberal immigration policies and international aid than to countries with restrictive systems.
- Dinesen et al. (2016) [K175] Personality traits predicted immigration attitudes even after education, income, age, and gender, while age and education effects differed by immigrant type.

## (i) Contradictions and open questions

- Tayınmak and Erol Korkmaz (2026) [K24] Imagined contact did not change explicit or implicit prejudice in Türkiye, challenging the general contact claim and leaving open which context and identity conditions matter.
- Vrdoljak et al. (2024) [K30] Effects lasted 2.5 months, which is longer than the usual decay claim, and tests should compare older children, other countries, and real behavior.
- Griaznova et al. (2026) [K37] Corrective statistics sometimes caused backlash, leaving open which facts and framings produce resistance rather than belief change.
- Lutz and Bitschnau (2026) [K39] People underestimated immigrant involvement in crime, so claims about general crime overestimation need testing across countries and groups.
- Pardos‐Prado and Xena (2019) [K53] Actual labor-market exposure was not needed for economic insecurity to predict hostility, leaving open when perceived and direct competition differ.
- Zhou and Lyall (2025) [K58] Six months of meaningful contact did not change attitudes or behavior, leaving open whether contact quality, setting, or longer exposure can change the null result.
- Friehs et al. (2024) [K116] Contact predicted attitudes only between people, not within people over time, so preregistered adult studies still need to identify causal within-person change.
- Tanaka (2023) [K117] Brief contact with Muslim confederates worsened Dutch attitudes, while exposure without interaction had no effect, leaving open when longer and more meaningful contact reverses the harm.
- Rapp et al. (2026) [K118] Perspective-taking worked less well among strongly hostile people and shifted some bias, leaving open how to reach resistant groups without creating new bias.
- SCACCO and WARREN (2018) [K130] Positive contact left measured prejudice unchanged but reduced discrimination for some people, leaving open why attitude and behavior measures can diverge.
- Geisser et al. (2024) [K152] A perspective-taking manipulation failed while self-reported perspective taking related to better attitudes, leaving open which manipulation actually changes behavior.
- Friehs et al. (2026) [K278] A reanalysis of 31 longitudinal datasets found no contact effect after stronger controls for unmeasured factors, leaving open which confounders explain observed associations.

## Queries used

**Semantic Scholar (2010-2026):** prejudice reduction intervention field experiment; reducing prejudice toward immigrants experiment; attitudes toward immigrants survey experiment; intergroup contact immigrants prejudice; imagined contact prejudice immigrants; parasocial contact media prejudice reduction; perspective taking reduces prejudice immigrants refugees; deep canvassing exclusionary attitudes; narratives personal stories attitudes toward refugees; correcting misperceptions immigration attitudes; information immigrant population size misperception experiment; immigration attitudes economic threat cultural threat; conjoint experiment immigrant admission preferences; labor market competition attitudes immigration; social norms prejudice expression experiment; elite cues immigration attitudes; common ingroup identity prejudice reduction; refugee exposure natural experiment attitudes natives; anti-immigrant attitudes Europe refugee crisis; meta-analysis prejudice reduction interventions; durability prejudice reduction effects long-term; social distance scale immigrants measurement; list experiment anti-immigrant sentiment social desirability; empathy intervention attitudes toward refugees; media framing immigration attitudes experiment; terrorist attacks attitudes toward immigrants; contact hypothesis randomized experiment ethnic outgroup; diversity training prejudice effects; humanitarian concern refugees attitudes experiment; anti-immigrant prejudice backlash information threat

**OpenAlex (title and abstract, 2022-2026):** prejudice reduction; attitudes toward immigrants experiment; intergroup contact immigrants; anti-immigrant attitudes; perspective taking refugees; misperceptions immigration; immigration attitudes conjoint; xenophobia intervention

**Seeds (title match):** Prejudice Reduction: Progress and Challenges; Prejudice Reduction: What Works? A Review and Assessment of Research and Practice; The contact hypothesis re-evaluated; A meta-analytic test of intergroup contact theory; Intergroup contact theory; Reducing Exclusionary Attitudes through Interpersonal Conversation: Evidence from Three Field Experiments; Durably reducing transphobia: A field experiment on door-to-door canvassing; Which Narrative Strategies Durably Reduce Prejudice? Evidence from Field and Survey Experiments Supporting the Efficacy of Perspective-Getting; Perspective taking can promote short-term inclusionary behavior toward Syrian refugees; Seeing the World Through the Other's Eye: An Online Intervention Reducing Ethnic Prejudice; Public Attitudes Toward Immigration; The Hidden American Immigration Consensus: A Conjoint Analysis of Attitudes toward Immigrants; How economic, humanitarian, and religious concerns shape European attitudes toward asylum seekers; The Muted Consequences of Correct Information about Immigration; Does Information Change Attitudes Toward Immigrants?; Immigration and Redistribution; Countering public opposition to immigration: The impact of information campaigns; Labor market concerns and support for immigration; Does the education level of refugees affect natives' attitudes?; Does Exposure to the Refugee Crisis Make Natives More Hostile?; Causal effect of intergroup contact on exclusionary attitudes; Contact versus Exposure: Refugee Presence and Voting for the Far Right; Does personal contact with ethnic minorities affect anti-immigrant sentiments? Evidence from a field experiment; Can Social Contact Reduce Prejudice and Discrimination? Evidence from a Field Experiment in Nigeria; Types of Contact: A Field Experiment on Collaborative and Adversarial Caste Integration; Building social cohesion between Christians and Muslims through soccer in post-ISIS Iraq; Can Exposure to Celebrities Reduce Prejudice? The Effect of Mohamed Salah on Islamophobic Behaviors and Attitudes; Can imagined interactions produce positive perceptions? Reducing prejudice through simulated social contact; The Parasocial Contact Hypothesis; Negative intergroup contact makes group memberships salient: Explaining why intergroup conflict endures; Educated Preferences: Explaining Attitudes Toward Immigration in Europe; Attitudes toward Highly Skilled and Low-skilled Immigration: Evidence from a Survey Experiment; What Triggers Public Opposition to Immigration? Anxiety, Group Cues, and Immigration Threat; Predisposing Factors and Situational Triggers: Exclusionary Reactions to Immigrant Minorities; European Opinion About Immigration: The Role of Identities, Interests and Information; Politicized Places: Explaining Where and When Immigrants Provoke Local Opposition; Countering Misperceptions to Reduce Prejudice: An Experiment on Attitudes toward Muslim Americans; Reducing intergroup prejudice and conflict using the media: A field experiment in Rwanda; From Extreme to Mainstream: The Erosion of Social Norms; Facts, alternative facts, and fact checking in times of post-truth politics; Parochialism, social norms, and discrimination against immigrants; The Better Angels of Our Nature: How the Antiprejudice Norm Affects Policy and Party Preferences in Great Britain and Germany; The Influence of Social Desirability Pressures on Expressed Immigration Attitudes; Social norms and the expression and suppression of prejudice: The struggle for internalization; Tweetment Effects on the Tweeted: Experimentally Reducing Racist Harassment; Empathy-based counterspeech can reduce racist hate speech in a social media field experiment; Reducing Intergroup Bias: The Common Ingroup Identity Model; Brother or Burden: An Experiment on Reducing Prejudice Toward Syrian Refugees in Turkey; Family Matters: How Immigrant Histories Can Promote Inclusion; Family History and Attitudes toward Out-Groups: Evidence from the European Refugee Crisis; A collective blame hypocrisy intervention enduringly reduces hostility towards Muslims; Long-term reduction in implicit race bias: A prejudice habit-breaking intervention; A Meta-Analysis of Procedures to Change Implicit Measures

**Seeds (DOI):** none

**Citation hop (citing papers 2019+):** Prejudice Reduction: Progress and Challenges; Reducing Exclusionary Attitudes through Interpersonal Conversation: Evidence from Three Field Experiments; The Muted Consequences of Correct Information about Immigration; Does Information Change Attitudes Toward Immigrants?

## References (Crossref-verified)

- [K145] Abascal M, Huang TJ and Tran VC (2021) Intervening in Anti-Immigrant Sentiments: The Causal Effects of Factual Information on Attitudes toward Immigration. The ANNALS of the American Academy of Political and Social Science 697, 174-191. https://doi.org/10.1177/00027162211053987
- [K60] Adida CL, Lo A and Platas MR (2018) Perspective taking can promote short-term inclusionary behavior toward Syrian refugees. Proceedings of the National Academy of Sciences 115, 9521-9526. https://doi.org/10.1073/pnas.1804002115
- [K29] Adida CL, Lo A, Platas M, Prather L and Williamson S (2025) When hearts meet minds: complementary effects of perspective-getting and information on refugee inclusion. Political Science Research and Methods 13, 798-814. https://doi.org/10.1017/psrm.2025.1
- [K34] Alesina A, Miano A and Stantcheva S (2018) Immigration and Redistribution. . https://doi.org/10.3386/w24733
- [K15] Allen WL, Fernández-Reino M and Ruiz I (2026) Beyond skills: How occupational essentiality and social value relate to attitudes toward immigrant labor. European Journal of Political Research, 1-24. https://doi.org/10.1017/s1475676526101492
- [K111] Alvarez-Benjumea A and Winter F (2020) The Breakdown of Anti-Racist Norms: A Natural Experiment on Normative Uncertainty after Terrorist Attacks. SSRN Electronic Journal. https://doi.org/10.2139/ssrn.3537597
- [K36] Arin KP, Mazrekaj D, Thum M, Lacomba JA and Lagos F (2024) Identity and inequality misperceptions, demographic determinants and efficacy of corrective measures. Scientific Reports 14, 12300. https://doi.org/10.1038/s41598-024-62046-7
- [K08] Armagan Bogatekin M, Ho I and Wang Y (2025) Mapping American Attitudes Towards Refugees and Immigrants: Insights into Anti-Refugee and Anti-Muslim Sentiments. Social Sciences 14, 165. https://doi.org/10.3390/socsci14030165
- [K26] Audette N, Horowitz J and Michelitch K (2026) Personal Narratives Reduce Negative Attitudes Toward Immigrant Outgroups: Evidence From Kenya. Comparative Political Studies, 00104140261431828. https://doi.org/10.1177/00104140261431828
- [K170] Avdagic S and Savage L (2024) Does the Framing of Immigration Induce Welfare Chauvinism? The Effects of Negativity Bias and Motivated Reasoning. Political Behavior 46, 2169-2189. https://doi.org/10.1007/s11109-024-09913-1
- [K62] Aytekin A (2026) Differences in Attitudes Towards Immigrants Across Countries. Journal of Intelligent Decision Making and Granular Computing 2, 100-111. https://doi.org/10.31181/jidmgc21202636
- [K164] Bandiera A, Vásquez-Cortés M, Zonszein S and Aldama A (2026) Immigrant Narratives Promote Inclusionary Attitudes Towards Immigration in a Middle-Income Country. British Journal of Political Science 56, e12. https://doi.org/10.1017/s0007123426101331
- [K12] Bansak K, Hainmueller J and Hangartner D (2016) How economic, humanitarian, and religious concerns shape European attitudes toward asylum seekers. Science 354, 217-222. https://doi.org/10.1126/science.aag2147
- [K04] Biglin J and Purdam K (2023) Measuring Public Attitudes Towards Immigration: A Critical Discourse Analysis of Social Survey Questions. Sociology 57, 1227-1248. https://doi.org/10.1177/00380385221147146
- [K41] Brader T, Valentino NA and Suhay E (2008) What Triggers Public Opposition to Immigration? Anxiety, Group Cues, and Immigration Threat. American Journal of Political Science 52, 959-978. https://doi.org/10.1111/j.1540-5907.2008.00353.x
- [K40] Bursztyn L, Egorov G and Fiorin S (2020) From Extreme to Mainstream: The Erosion of Social Norms. American Economic Review 110, 3522-3548. https://doi.org/10.1257/aer.20171175
- [K80] Choi DD, Poertner M and Sambanis N (2019) Parochialism, social norms, and discrimination against immigrants. Proceedings of the National Academy of Sciences 116, 16274-16279. https://doi.org/10.1073/pnas.1820146116
- [K78] Choi S (2024) Is intergroup contact alone enough to cultivate inclusive attitudes toward immigrants? Global citizenship education as a complementary tool. International Journal of Educational Development 104, 102941. https://doi.org/10.1016/j.ijedudev.2023.102941
- [K215] Costello TH, Pennycook G, Willer R and Rand DG (2025) Deep canvassing using AI. . https://doi.org/10.31219/osf.io/q7e6u_v1
- [K141] Cucco A, Giordano G, Fontanella L, Misuraca M and Sarra A (2026) Examining attitudes on migrants: a dual-method approach based on Item Response Theory and Structural Topic Modelling. Statistical Methods & Applications. https://doi.org/10.1007/s10260-026-00875-8
- [K143] De Coninck D, Rodríguez-de-Dios I and d’Haenens L (2021) The contact hypothesis during the European refugee crisis: Relating quality and quantity of (in)direct intergroup contact to attitudes towards refugees. Group Processes & Intergroup Relations 24, 881-901. https://doi.org/10.1177/1368430220929394
- [K85] Dennison J (2022) A review of experimental evidence of how communication affects attitudes to immigration. Comparative Migration Studies 10, 35. https://doi.org/10.1186/s40878-022-00310-3
- [K107] Dennison J and Geddes A (2021) Thinking Globally about Attitudes to Immigration: Concerns about Social Conflict, Economic Competition and Cultural Threat. The Political Quarterly 92, 541-551. https://doi.org/10.1111/1467-923x.13013
- [K76] Dierckx K, Politi E, Valcke B, van Assche J and Van Hiel A (2022) The “ironic” fair process effect: A perceived fair naturalization procedure spurs anti-immigration attitudes through increased host national identification among naturalized citizens. Group Processes & Intergroup Relations 25, 379-398. https://doi.org/10.1177/1368430220975480
- [K175] Dinesen PT, Klemmensen R and Nørgaard AS (2016) Attitudes Toward Immigration: The Role of Personal Predispositions. Political Psychology 37, 55-72. https://doi.org/10.1111/pops.12220
- [K140] Dylong P and Uebelmesser S (2026) Intergroup contact and exposure to information about immigrants: Experimental evidence. European Journal of Political Economy 95, 102883. https://doi.org/10.1016/j.ejpoleco.2026.102883
- [K02] Dylong P, Setzepfand P and Uebelmesser S (2024) Priming attitudes toward immigrants: Implications for migration research and survey design. European Journal of Political Economy 85, 102554. https://doi.org/10.1016/j.ejpoleco.2024.102554
- [K88] Elçi E, Sert D and Balta E (2026) Acceptance divided: an experimental study on the perceptions of Ukrainian and Syrian refugees in Turkey. South European Society and Politics 31, 613-644. https://doi.org/10.1080/13608746.2026.2742925
- [K163] Facchini G, Margalit Y and Nakata H (2022) Countering public opposition to immigration: The impact of information campaigns. European Economic Review 141, 103959. https://doi.org/10.1016/j.euroecorev.2021.103959
- [K98] Flores RD and Azar A (2023) Who are the “Immigrants”?: How Whites’ Diverse Perceptions of Immigrants Shape Their Attitudes. Social Forces 101, 2117-2146. https://doi.org/10.1093/sf/soac113
- [K96] Florio E (2021) Contact vs. Information: What shapes attitudes towards immigration? Evidence from an experiment in schools. AEA Randomized Controlled Trials. https://doi.org/10.1257/rct.8160
- [K116] Friehs MT et al. (2024) The Between-Person and Within-Person Effects of Intergroup Contact on Outgroup Attitudes: A Multi-Context Examination. Social Psychological and Personality Science 15, 125-141. https://doi.org/10.1177/19485506231153017
- [K278] Friehs MT et al. (2026) A comparative multi-method re-analysis of the longitudinal evidence for causal intergroup contact effects on attitudes. Communications Psychology 4, 107. https://doi.org/10.1038/s44271-026-00495-8
- [K152] Geisser C, Bijlstra G, Karremans J and Jimenez Leal W (2024) Perspective taking to reduce prejudice: The Venezuela–Colombia migrant crisis.. Peace and Conflict: Journal of Peace Psychology 30, 426-433. https://doi.org/10.1037/pac0000724
- [K37] Griaznova O, Kulic N, Mantovani D and Vergolini L (2026) Perception bias: how official statistics shape attitudes towards immigrants. Journal of Ethnic and Migration Studies, 1-30. https://doi.org/10.1080/1369183x.2026.2725423
- [K124] Grigorieff A, Roth C and Ubfal D (2020) Does Information Change Attitudes Toward Immigrants?. Demography 57, 1117-1143. https://doi.org/10.1007/s13524-020-00882-8
- [K09] HAINMUELLER J and HISCOX MJ (2010) Attitudes toward Highly Skilled and Low-skilled Immigration: Evidence from a Survey Experiment. American Political Science Review 104, 61-84. https://doi.org/10.1017/s0003055409990372
- [K52] HANGARTNER D, DINAS E, MARBACH M, MATAKOS K and XEFTERIS D (2019) Does Exposure to the Refugee Crisis Make Natives More Hostile?. American Political Science Review 113, 442-455. https://doi.org/10.1017/s0003055418000813
- [K64] Haaland I and Roth C (2020) Labor market concerns and support for immigration. Journal of Public Economics 191, 104256. https://doi.org/10.1016/j.jpubeco.2020.104256
- [K11] Hainmueller J and Hiscox MJ (2007) Educated Preferences: Explaining Attitudes Toward Immigration in Europe. International Organization 61, 399-442. https://doi.org/10.1017/s0020818307070142
- [K110] Hainmueller J and Hopkins DJ (2012) The Hidden American Immigration Consensus: A Conjoint Analysis of Attitudes Toward Immigrants. . https://doi.org/10.2139/ssrn.2106116
- [K47] Hainmueller J and Hopkins DJ (2014) Public Attitudes Toward Immigration. Annual Review of Political Science 17, 225-249. https://doi.org/10.1146/annurev-polisci-102512-194818
- [K255] Hangartner D et al. (2021) Empathy-based counterspeech can reduce racist hate speech in a social media field experiment. Proceedings of the National Academy of Sciences 118, e2116310118. https://doi.org/10.1073/pnas.2116310118
- [K33] Hopkins DJ, Sides J and Citrin J (2019) The Muted Consequences of Correct Information about Immigration. The Journal of Politics 81, 315-320. https://doi.org/10.1086/699914
- [K05] Igarashi A and Nagayoshi K (2022) Norms to be prejudiced: List experiments on attitudes towards immigrants in Japan. Social Science Research 102, 102647. https://doi.org/10.1016/j.ssresearch.2021.102647
- [K28] Igartua JJ and Cachón-Ramón D (2023) Personal narratives to improve attitudes towards stigmatized immigrants: A parallel-serial mediation model. Group Processes & Intergroup Relations 26, 96-119. https://doi.org/10.1177/13684302211052511
- [K35] Jørgensen FJ and Osmundsen M (2022) Correcting Citizens’ Misperceptions about non-Western Immigrants: Corrective Information, Interpretations, and Policy Opinions. Journal of Experimental Political Science 9, 64-73. https://doi.org/10.1017/xps.2020.35
- [K25] KALLA JL and BROOCKMAN DE (2020) Reducing Exclusionary Attitudes through Interpersonal Conversation: Evidence from Three Field Experiments. American Political Science Review 114, 410-425. https://doi.org/10.1017/s0003055419000923
- [K258] Kende A et al. (2025) Addressing anti-Gypsyism with context-dependent psychological tools: Research review, meta-analysis and secondary analysis of prejudice against the Roma. European Review of Social Psychology 36, 115-161. https://doi.org/10.1080/10463283.2024.2362123
- [K56] Kosic A, Frisari FV, Kana Kenfack CS and Alvidrez Villegas S (2026) Reducing Implicit Prejudice Through Virtual Reality: The Impact of Partial Embodiment and Positive vs. Basic Intergroup Contact. Group Processes & Intergroup Relations 29, 1176-1196. https://doi.org/10.1177/13684302261445342
- [K146] Kovács R and Ochrana F (2026) Immigration Information and Public Attitudes: A Scoping Review of Survey Experiments and Related Evidence. Central European Journal of Public Policy 20, 149-172. https://doi.org/10.34135/cejpp.395
- [K201] Kustov A and Landgrave M (2026) Immigration is difficult?! Informing voters about immigration policy fosters pro-immigration views. Journal of Experimental Political Science 13, 153-165. https://doi.org/10.1017/xps.2024.21
- [K180] LARSON JM and LEWIS JI (2025) Reducing Prejudice toward Refugees: Evidence That Social Networks Influence Attitude Change in Uganda. American Political Science Review 119, 349-367. https://doi.org/10.1017/s0003055424000303
- [K161] Lazarev E and Sharma K (2017) Brother or Burden: An Experiment on Reducing Prejudice Toward Syrian Refugees in Turkey. Political Science Research and Methods 5, 201-219. https://doi.org/10.1017/psrm.2015.57
- [K106] Lee B (2023) Educational Content, Exclusive National Identity, and Anti-immigrant Attitudes. The Journal of Politics 85, 1182-1197. https://doi.org/10.1086/724965
- [K74] Lemmer G and Wagner U (2015) Can we really reduce ethnic prejudice outside the lab? A meta‐analysis of direct and indirect contact interventions. European Journal of Social Psychology 45, 152-168. https://doi.org/10.1002/ejsp.2079
- [K191] Li W, Xu S, Yamamoto M and Kee K (2025) Interactive mediated contact on social media: Mechanisms and effects on attitudes toward Ukrainian refugees. New Media & Society 27, 1565-1587. https://doi.org/10.1177/14614448231197640
- [K46] Long F, Pliskin R and Scheepers D (2024) Norms of equality reduce prejudice towards migrants, but only among conservatives. Journal of Community & Applied Social Psychology 34, e2836. https://doi.org/10.1002/casp.2836
- [K73] Lowe M (2025) Has Intergroup Contact Delivered?. Annual Review of Economics 17, 321-344. https://doi.org/10.1146/annurev-economics-081324-091109
- [K39] Lutz P and Bitschnau M (2026) Beyond innumeracy: measuring public misperceptions about immigration. Political Science Research and Methods 14, 1326-1343. https://doi.org/10.1017/psrm.2025.10055
- [K19] Meleady R and Forder L (2019) When contact goes wrong: Negative intergroup contact promotes generalized outgroup avoidance. Group Processes & Intergroup Relations 22, 688-707. https://doi.org/10.1177/1368430218761568
- [K195] Moore-Berg SL, Adeojo OS, Gallardo RA, Kteily N and Hameiri B (2026) Narratives About Deported Migrants Who Served in the U.S. Military Reduce Animosity Toward Migrants in the United States. Personality and Social Psychology Bulletin, 01461672261425364. https://doi.org/10.1177/01461672261425364
- [K51] PALUCK EL, GREEN SA and GREEN DP (2019) The contact hypothesis re-evaluated. Behavioural Public Policy 3, 129-158. https://doi.org/10.1017/bpp.2018.25
- [K27] Paluck EL, Porat R, Clark CS and Green DP (2021) Prejudice Reduction: Progress and Challenges. Annual Review of Psychology 72, 533-560. https://doi.org/10.1146/annurev-psych-071620-030619
- [K53] Pardos‐Prado S and Xena C (2019) Skill Specificity and Attitudes toward Immigration. American Journal of Political Science 63, 286-304. https://doi.org/10.1111/ajps.12406
- [K137] Pollmanns C and Van Assche J (2025) The extended contact asymmetry: Authoritarians benefit more from positive but do not suffer more from negative extended intergroup contact. Group Processes & Intergroup Relations 28, 115-139. https://doi.org/10.1177/13684302241249051
- [K07] Pottie-Sherman Y and Wilkes R (2017) Does Size Really Matter? On the Relationship between Immigrant Group Size and Anti-Immigrant Prejudice. International Migration Review 51, 218-250. https://doi.org/10.1111/imre.12191
- [K118] Rapp C, Manatschal A, James O, Fernandez‐i‐Marìn X and Adam C (2026) The effects of perspective‐taking on multiple dimensions of discrimination: Can one size fit all?. Political Psychology 47, e70101. https://doi.org/10.1111/pops.70101
- [K220] Reny T and Gest J (2024) Viewers like you: the effect of elite co-identity reinforcement on U.S. immigration attitudes. Politics, Groups, and Identities 12, 969-985. https://doi.org/10.1080/21565503.2023.2265906
- [K149] Rinken S, Pasadas-del-Amo S, Rueda M and Cobo B (2021) No magic bullet: estimating anti-immigrant sentiment and social desirability bias with the item-count technique. Quality & Quantity 55, 2139-2159. https://doi.org/10.1007/s11135-021-01098-7
- [K130] SCACCO A and WARREN SS (2018) Can Social Contact Reduce Prejudice and Discrimination? Evidence from a Field Experiment in Nigeria. American Political Science Review 112, 654-677. https://doi.org/10.1017/s0003055418000151
- [K14] SIDES J and CITRIN J (2007) European Opinion About Immigration: The Role of Identities, Interests and Information. British Journal of Political Science 37, 477-504. https://doi.org/10.1017/s0007123407000257
- [K42] SNIDERMAN PM, HAGENDOORN L and PRIOR M (2004) Predisposing Factors and Situational Triggers: Exclusionary Reactions to Immigrant Minorities. American Political Science Review 98, 35-49. https://doi.org/10.1017/s000305540400098x
- [K127] Schemer C and Meltzer CE (2020) The Impact of Negative Parasocial and Vicarious Contact with Refugees in the Media on Attitudes toward Refugees. Mass Communication and Society 23, 230-248. https://doi.org/10.1080/15205436.2019.1692037
- [K72] Schmidt-Catran AW and Czymara CS (2023) Political elite discourses polarize attitudes toward immigration along ideological lines. A comparative longitudinal analysis of Europe in the twenty-first century. Journal of Ethnic and Migration Studies 49, 85-109. https://doi.org/10.1080/1369183x.2022.2132222
- [K136] Sijilmassi A, Mercier H, Safra L and Chevallier C (2025) Information about immigrants' deservingness reduces misperceptions and opposition to immigration. PNAS Nexus 4, pgaf349. https://doi.org/10.1093/pnasnexus/pgaf349
- [K55] Steinmayr A (2021) Contact versus Exposure: Refugee Presence and Voting for the Far Right. The Review of Economics and Statistics 103, 310-327. https://doi.org/10.1162/rest_a_00922
- [K144] Stiers D and Hooghe M (2024) What is the Best Way to Measure Anti-Immigrant Sentiments?. Comparative Sociology 23, 782-798. https://doi.org/10.1163/15691330-bja10126
- [K84] THORSON E and ABDELAATY L (2023) Misperceptions about Refugee Policy. American Political Science Review 117, 1123-1129. https://doi.org/10.1017/s0003055422000910
- [K117] Tanaka S (2023) Hidden Sources of Anti-Muslim Attitudes: Joint Effects of Interactions and Exposure to Out-Groups. The Journal of Race, Ethnicity, and Politics 8, 223-245. https://doi.org/10.1017/rep.2023.15
- [K24] Tayınmak İ and Erol Korkmaz HT (2026) Boundary Conditions of Imagined Contact: Explicit and Implicit Prejudice toward Syrian Migrants in Türkiye. Avrasya Beşeri Bilim Araştırmaları Dergisi, 1-15. https://doi.org/10.7596/abbad.1889487
- [K03] Tripp A and Kam CD (2026) Distinction Without a Difference: American Public Opinion on Immigrants and Refugees. Political Behavior. https://doi.org/10.1007/s11109-026-10208-w
- [K01] Vezzali L and Giovannini D (2011) Intergroup contact and reduction of explicit and implicit prejudice toward immigrants: a study with Italian businessmen owning small and medium enterprises. Quality & Quantity 45, 213-222. https://doi.org/10.1007/s11135-010-9366-0
- [K230] Voelkel JG, Malik M, Redekopp C and Willer R (2022) Changing Americans’ Attitudes about Immigration: Using Moral Framing to Bolster Factual Arguments. The ANNALS of the American Academy of Political and Social Science 700, 73-85. https://doi.org/10.1177/00027162221083877
- [K30] Vrdoljak A, Čorkalo Biruški D, Stanković N, Fasel R, Butera F and Jelić M (2024) Imagining a better world: assessing the immediate and delayed effects of imagined contact on attitudes toward refugees in elementary school. Frontiers in Psychology 15, 1294208. https://doi.org/10.3389/fpsyg.2024.1294208
- [K128] WILLIAMSON S, ADIDA CL, LO A, PLATAS MR, PRATHER L and WERFEL SH (2021) Family Matters: How Immigrant Histories Can Promote Inclusion. American Political Science Review 115, 686-693. https://doi.org/10.1017/s0003055420001057
- [K13] WIMMER A, BONIKOWSKI B, CRABTREE C, FU Z, GOLDER M and TSUTSUI K (2025) Geo-Political Rivalry and Anti-Immigrant Sentiment: A Conjoint Experiment in 22 Countries. American Political Science Review 119, 1018-1035. https://doi.org/10.1017/s0003055424000753
- [K252] Weiss CM, Ran S and Halperin E (2023) Educating for inclusion: Diversity education programs can reduce prejudice toward outgroups in Israel. Proceedings of the National Academy of Sciences 120, e2218621120. https://doi.org/10.1073/pnas.2218621120
- [K91] Wiig A, Kolstad I, Kandilige L and Talleraas C (2025) Effects of information about irregular migration on transit community attitudes towards migrants. World Development 193, 107044. https://doi.org/10.1016/j.worlddev.2025.107044
- [K66] Yabanci B and Elçi E (2026) Narratives of solidarity: experimental evidence on shifting attitudes towards refugees. Journal of Ethnic and Migration Studies 52, 3891-3916. https://doi.org/10.1080/1369183x.2025.2596271
- [K58] Zhou Y and Lyall J (2025) Prolonged contact does not reshape locals' attitudes toward migrants in wartime settings. American Journal of Political Science 69, 210-222. https://doi.org/10.1111/ajps.12862
- [K142] Álvarez-Benjumea A (2025) Social norms and the expression of prejudice: How the norm changes. Current Opinion in Psychology 62, 101974. https://doi.org/10.1016/j.copsyc.2024.101974