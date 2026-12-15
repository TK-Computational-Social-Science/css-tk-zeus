# Literature memory map: public support for public school funding (15 December 2026)

Memory for a research harness that creates and grades proposals for survey experiments on raising public support for school funding.
Pipeline: Semantic Scholar search (48 queries) + OpenAlex search (8 queries) + 52 seed papers + 0 seed DOIs + one hop of citations of 10 key papers (citing papers from 2019 on).
Pre-filter and embedding rank (vllm/google/embeddinggemma-2 via Bifrost), then screening of the top 420 on title and abstract with MiniMax-M3.1-Flash (420); every finding needs an exact quote found in the abstract (verified for 400). Relevant entries verified through Crossref. Full text read for 16 papers with MiniMax-M3.1-Flash (16), quotes checked against the text. Brief written by MiniMax-M3.1-Flash from the verified entries, by entry key only.
Text calls: 0 new, 0 from cache, 17 answered by the fallback model.
Counts: 420 ranked, 277 relevant (2-3), 264 verified, 75 used in this brief.

## (a) How support is measured and how high it is

- Busemeyer et al. (2018) [K01] In eight European countries, education stays popular in trade-offs with other social spending, but willingness to pay more taxes for it varies by country and education sector.
- Özel et al. (2026) [K02] Spanish respondents strongly support more education spending, but support falls when higher income taxes are required.
- Busemeyer et al. (2018) [K04] A relative "more or less" spending question makes the status quo influential and yields large majorities for increases.
- Bremer and Bürgisser (2020) [K07] Support for education is high without constraints but falls when trade-offs are made explicit. Education keeps majority support in some tests.
- Anon. (2020) [K08] Education spending has high support in Western Europe, but support falls once spending has a price. Support for education taxes can still be high.
- Anglum and Rhinesmith (2022) [K12] Missouri voters generally support higher school spending and teacher salaries.
- Busemeyer and Garritzmann (2017) [K26] Education and other social investments are popular in eight Western European countries, but support drops when realistic budget limits are added.
- McClellan et al. (2018) [K57] General support for school funding stayed stable from 1998 to 2016, while views changed with national versus local funding and other policy designs.
- Yadavalli et al. (2017) [K62] Among districts that hold school finance referendums, approval was 84 percent in rural districts and 81 percent in urban districts.

## (b) Treatments tested and what they did

- Özel et al. (2026) [K02] Adding a higher-income-tax cost lowers support. The fall is larger for people with private-school profiles.
- Busemeyer et al. (2018) [K04] Naming higher taxes, debt, or cuts to other programs lowers support. Support falls to about 53 percent with taxes and 27 percent when pensions may be cut.
- Lergetporer et al. (2018) [K09] Information about current spending lowers support by 17 percentage points in the United States and 20 points in Germany. A 2015 follow-up finds the same negative effect.
- Schueler and West (2016) [K10] Information on local spending per pupil lowers support for more spending by 22 percentage points on average. Teacher-salary information also lowers salary support.
- Kogan et al. (2016) [K11] A public signal of poor district performance raises the chance that voters reject a local school tax levy. The effect is large and strongest in poor communities.
- Anglum and Rhinesmith (2022) [K12] In Missouri, information about spending practices affects preferences, but similar teacher-salary information does not.
- Lergetporer et al. (2016) [K13] In Germany, information about current spending strongly reduces support, with larger effects among people who underestimated spending.
- Jacobsen et al. (2014) [K14] Changing the format of school accountability data changes perceived school quality even when performance is the same.
- Cattaneo et al. (2020) [K15] Information about actual spending and teacher salaries reduces support in Switzerland, Germany, and the United States. In Switzerland, spending support falls from 54 to 40 percent and salary support from 27 to 19 percent.
- Clinton and Grissom (2015) [K16] Performance information corrects beliefs about education institutions, but it does not change support for specific performance-improvement policies.
- Özel et al. (2026) [K24] Telling respondents that more education spending requires cuts in other welfare programs sharply lowers support. The share disagreeing rises from 3.3 to 25.6 percent on average.
- Busemeyer and Garritzmann (2017) [K26] Adding realistic fiscal constraints lowers support for social investment. Cuts to other welfare programs cause a larger drop than taxes or public debt.
- Houston and Barone (2026) [K28] Across 18 US experiments, partisan officials' education policy cues usually moved opinion little but increased partisan polarization. Cross-party endorsements had modest effects.
- Morgan and Taylor Poppe (2012) [K30] An international-competitiveness frame lowers perceived local school quality but does not raise support for more spending.
- Park et al. (2026) [K33] A Korean experiment tests information on spending efficiency under demographic change, international reference points, and cross-sector budget trade-offs. The supplied entry gives no effect direction or size.
- Willems and Andersson (2025) [K34] Information on average school funding and teacher salaries weakens the view that funding and salaries are too low. Effects vary across demographic groups.
- Brunner et al. (2021) [K39] Experimental property-tax information reduces support for school bond referendums by 6 to 9 percentage points, and the effect persists.
- Houston (2021) [K48] Providing education spending data depolarizes opinion on education policy. Elite endorsements shift opinion differently by issue and year, and having children reduces polarization.
- Brunner et al. (2024) [K50] Information about high test-score performance raises perceived efficiency, trust in the district, and support for taxes for more school spending.
- Brunner et al. (2025) [K51] Efficiency information raises perceived efficiency and trust in the most efficient districts, but residents of the least efficient districts favor less school spending.
- Giaccobasso et al. (2022) [K59] Information about how property-tax money is allocated affects willingness to pay and tax appeals, especially when people expect personal benefits.
- Hudson et al. (2025) [K60] In the United Kingdom, salient narratives can increase education support among people who were initially opposed. No exact size is given.
- Batt et al. (2025) [K63] A local case found that greater transparency and changed messaging helped voters approve a school funding tax after they had first rejected it.
- Quinn (2025) [K67] Economic-benefit and equal-opportunity frames affect support for racial equity in education differently depending on prior policy priorities.
- Martin and Nations (2018) [K73] Adding citizen consultation to a school tax proposal raises support and passage. Indirect consultation adds 3.7 vote points and 31 passage points, while direct consultation adds 5.7 and 32 points.
- Moskowitz (2023) [K80] Priming and context change preferences over racial equality, integration, community control, and a local school policy in a school-tax referendum.
- Barbet et al. (2024) [K83] Personal stories raise support for education spending in Spain, with larger effects among people with populist attitudes or populist-party preferences.
- Neimanns et al. (2018) [K88] Forced trade-offs produce different support by material interest and ideology. Support falls 9.3 points among unemployed and 4.5 points among retired respondents when their own benefits may be cut.

## (c) Self-interest: parents, homeowners, the elderly

- Özel et al. (2026) [K02] Positive views of a person's own or children's schools reduce sensitivity to the tax cost.
- Busemeyer et al. (2009) [K18] Across 14 OECD countries, people aged 60 or older are more likely to favor less education spending. Life-cycle position predicts support more strongly than income, and the age gap varies by country.
- Cattaneo and Wolter (2009) [K20] In Switzerland, older people are less willing to spend on education, while parents are more supportive in most models. Homeowners have a mixed pattern. Ideology and general tax support explain more than age.
- Busemeyer and Garritzmann (2017) [K26] Parents and students are more supportive of shifting resources from pensions to education, while retirees oppose it.
- Burlacu and Lühiste (2021) [K41] Support for social spending changes across stages of parenthood. Mothers and fathers differ for care policies, but not for education spending.
- Tedin et al. (2001) [K49] School bond data show direct self-interest among white, Black, and Hispanic voters. Symbolic concerns matter more for minority voters, and age reduces support only among white voters.
- Grant et al. (2025) [K58] Older adults with financially struggling younger relatives are more supportive of education and other pro-youth policies. This is an exception to a simple old-versus-young self-interest account.
- BUSEMEYER and LOBER (2020) [K61] Older age lowers support for more education spending, especially when pensions may be cut. Social trust can offset the age effect.
- Fullerton and Dixon (2010) [K75] US cohort analysis attributes much of the divide over education spending to cohort rather than age.
- de Mello et al. (2017) [K84] Across 34 countries, older people give less priority to education and more to pensions and health. Parents give more support to education, and the age pattern remains after cohort effects are included.

## (d) Taxes and trade-offs

- Lang and Ricchio (2026) [K03] Renewing an existing school tax receives 13.0 to 15.2 percentage points more support than proposing a new tax because of status-quo bias.
- Busemeyer et al. (2018) [K04] Support for more education spending falls sharply when it requires higher taxes, public debt, or cuts elsewhere. Cuts to pensions cause the largest drop, to 27 percent.
- Grosz and Milton (2025) [K05] Lowering the vote threshold for California school bonds led to larger tax proposals, less voter support, and twice as much approved spending.
- Özel et al. (2026) [K24] Across five OECD countries, support remains high without a trade-off but falls sharply when other welfare programs must be cut. Health care and pensions create the strongest trade-offs.
- Young and Thornburg (2024) [K25] South Carolina voters know little about how schools are funded and prefer sales taxes to property taxes for school operations. Their views differ by ideology, homeownership, and party.
- Busemeyer and Garritzmann (2017) [K26] Cutting other welfare programs to finance education is more unpopular than raising taxes or public debt. Forced choices sharply reduce support.
- Alvord and Rauscher (2021) [K27] Support for California school measures varies with district demographics and with the bond or tax instrument. A larger Black student share raises the chance of a bond passing.
- Bursztyn (2016) [K54] In Brazil, poor decisive voters may prefer government resources to go outside public education.
- Hayo and Neumeier (2019) [K56] In Germany, adding a public budget constraint changes spending priorities only slightly. Ideology, party preference, economic knowledge, well-being, and confidence in politicians matter more.
- Kölln and Wlezien (2024) [K64] Swedish conjoint results show that budget constraints and the size of spending changes matter when compared with unconstrained relative questions.
- Martin and Nations (2018) [K73] Citizen oversight makes local school taxes more acceptable. The study tested consultation, not a direct comparison of earmarking with other allocation designs.
- Hemauer and Warner (2025) [K86] Support for school mental-health services is greater when it is funded by state rather than local taxes.

## (e) Trust, perceived quality and accountability

- Kogan et al. (2016) [K11] A public signal of poor district performance increases rejection of local school tax levies, especially in poor communities.
- Anglum and Rhinesmith (2022) [K12] Missouri preferences vary with ideology and perceived school quality and respond differently to spending and salary information.
- Jacobsen et al. (2014) [K14] The format of school accountability data changes perceived quality even when schools have identical performance.
- Clinton and Grissom (2015) [K16] Performance information corrects beliefs about schools but does not change support for specific policies to improve student performance.
- Brunner et al. (2025) [K17] Older white voters in communities with many non-white schoolchildren are more likely to see schools as inefficient. Evidence indicates that racial bias contributes to this result.
- Kitchens (2023) [K35] School characteristics affect turnout and passage in referendums. Performance is linked to the yes vote only in general elections.
- Anon. (2015) [K37] Across 34 countries, trust has a positive effect on support for public education spending.
- Brunner et al. (2024) [K50] Information about high district performance improves perceived efficiency, trust, and support for taxes for more school spending.
- Brunner et al. (2025) [K51] Efficiency information raises perceived efficiency and trust in the most efficient districts, but it makes residents of the least efficient districts favor less spending.
- Habibov et al. (2018) [K68] The study reports a 16 percentage point increase in willingness to pay more taxes for public health care and education for a one-unit increase in institutional trust.
- Habibov et al. (2019) [K71] Across 27 post-communist countries, perceiving public education as lower in quality strengthens both its priority and willingness to fund it.

## (f) Partisanship, cues and frames

- Busemeyer et al. (2018) [K04] Political orientation is a more consistent predictor of education spending support than age or income. Right-leaning respondents are much less likely to support more spending.
- Lang and VanCeylon (2026) [K23] Being a Democrat is the largest reported determinant of support for both local and statewide school referendums. Wealth and middle age also matter.
- Houston and Barone (2026) [K28] Across 18 US experiments, high-profile partisan officials usually did little to move education opinion in their preferred direction, though they increased polarization.
- Shapiro et al. (2021) [K29] Education spending and social values remain tied to partisan and ideological conflict, but less strongly than many other national issues.
- Morgan and Taylor Poppe (2012) [K30] An international-competitiveness frame lowers perceived local school quality without increasing interest in extra spending.
- Houston (2021) [K48] Education spending data can depolarize opinion. The effects of elite endorsements vary by issue and year.
- Hayo and Neumeier (2019) [K56] German fiscal preferences vary with ideology, party preference, economic knowledge, well-being, and confidence in politicians.
- Quinn (2025) [K67] Economic-benefit and equal-opportunity frames have different effects depending on voters' prior policy priorities.
- Busemeyer and Beiser-McGrath (2024) [K76] German respondents strongly support education investment and financing it through redistributive taxes, especially taxes on the rich. Political trust and ideology are positively associated with support.
- Berriochoa (2026) [K78] Rural Republicans are more supportive of public school taxes and spending than urban Republicans, especially where school choice is limited.
- Barbet et al. (2024) [K83] Personal stories raise education spending support, with larger effects among people with populist attitudes or populist-party preferences.

## (g) Diversity and who benefits

- Grosz and Milton (2025) [K05] Lowering the bond vote threshold reduced vote support in racially diverse jurisdictions, even while approved spending rose.
- Brunner et al. (2025) [K17] Older white voters in communities with many non-white schoolchildren are more likely to perceive their schools as inefficient, with evidence that racial bias contributes.
- Di Gioacchino et al. (2019) [K21] Income's link to support for public education spending depends on how inclusive the education system is and how spending is split across education levels. Poorer people are less supportive when access is restricted and tertiary spending is high.
- Filindra et al. (2024) [K31] White Americans are more supportive when spending helps poor White or in-group children than when it explicitly helps Black children.
- Brunner et al. (2026) [K32] A growing Hispanic share lowers non-Hispanic White residents' trust in the district and willingness to pay higher taxes.
- Berriochoa (2022) [K43] Texas school bonds pass more often in more diverse counties, but more diversity within a county lowers passage, especially in rural counties.
- Jones and Zhan (2020) [K44] There is no evidence that ethnic diversity within a jurisdiction reduces willingness to pay taxes for local schools.
- Boroomand and Kaul (2026) [K52] District racial diversity is linked to less support for local spending and bond votes only in less inclusive communities with weak social ties, divided politics, and segregated schools.
- Hopkins (2009) [K55] Racial and ethnic diversity lowers willingness to raise taxes when it comes through sudden demographic change, but not when diversity is stable.
- Alesina et al. (1997) [K69] Ethnic fragmentation is linked to lower local public goods, including education, especially when tax revenue crosses ethnic boundaries.
- Carlson and Bell (2021) [K77] White and Republican respondents drive lower support for racial integration compared with socioeconomic integration.
- Lee and Lee (2023) [K81] Beliefs in collective responsibility for socioeconomic achievement gaps predict support for help to disadvantaged students and schools in Australia.
- Steele (2016) [K97] Across 91 countries, ethnic diversity is not negatively related to support for redistributive social spending and may be positively related. Immigration growth can reduce support under severe inequality.
- Gagnon (2020) [K98] Inter-ethnic contact with poor people increases redistribution regardless of ethnicity, while reduced redistribution comes from avoiding minority interactions.

## (h) Differences across people, countries and funding systems

- Busemeyer and Garritzmann (2017) [K06] Evidence from eight Western European countries shows variation linked to education, ideology, parenthood, and institutional feedback. The study does not test transfer between funding systems.
- Lergetporer et al. (2018) [K09] Information effects vary with prior knowledge and are absent among people whose estimates were already accurate. Most demographic and political subgroup differences were not significant.
- Cattaneo et al. (2020) [K15] The same spending and salary information effects appear in representative surveys in the United States, Germany, and Switzerland.
- Busemeyer et al. (2009) [K18] The age gap in education spending support varies across countries and reaches 18 percentage points between middle-aged and older people in the United States.
- Özel et al. (2026) [K24] Baseline support varies across five countries, and trade-off responses differ by income, age, and labour-market position.
- Busemeyer and Garritzmann (2017) [K26] Evidence from eight European countries shows that parents, students, and retirees react differently to trade-offs. These survey preferences were not traced into party behaviour or policy outcomes.
- Kitchens (2023) [K35] School performance is linked to referendum voting only in general elections, not in the other elections studied.
- Brunner et al. (2021) [K39] One referendum experiment finds that the negative effect of property-tax information persists and reduces actual yes votes by 6 to 9 points.
- BUSEMEYER and LOBER (2020) [K61] Social trust can offset age-based differences in eight Western European countries, but the authors caution that the results are correlations rather than causal mechanisms.
- de Mello et al. (2017) [K84] The life-cycle pattern appears across 34 countries, including an age effect of 18.3 percentage points between the youngest and oldest groups.

## (i) Contradictions and open questions

- Clinton and Grissom (2015) [K16] Performance information changes beliefs but not policy support, so a broad claim that performance messages raise support is not established.
- Morgan and Taylor Poppe (2012) [K30] An international-competitiveness frame does not raise spending support. The supplied frame results do not give an effect size.
- Park et al. (2026) [K33] The supplied entry gives no results for the three information treatments, leaving their direction, size, and persistence open.
- Plutzer and Berkman (2005) [K42] Older Americans' lower support is explained by cohort rather than life-cycle self-interest. This contests a simple age-based account.
- Berriochoa (2022) [K43] The diversity result is mixed because more diverse counties vote differently from diversity within counties.
- Jones and Zhan (2020) [K44] No diversity effect is found, so the claim that diversity generally reduces support for local school taxes is not general.
- Nations and Martin (2020) [K45] Racial context can affect whether a tax is proposed but has no measurable effect on voter approval.
- Schlaffer (2018) [K46] There is no evidence that older households resist school funding. Resistance is instead concentrated among recently mobile elderly residents.
- Hayo and Neumeier (2019) [K56] A public budget constraint changes priorities only marginally, so the claimed fall from unconstrained support is not universal.
- Hudson et al. (2025) [K60] The supplied finding does not say how large narrative effects are or which messages were used. Separate tests of investment, fairness, and teacher-shortage messages remain open.
- BUSEMEYER and LOBER (2020) [K61] Family and social-network ties were not directly tested, and the authors do not claim causal effects. Both questions remain open.
- Nyhus and Strøm (2023) [K65] Newly enfranchised young voters did not prefer higher compulsory school spending, leaving open whether age or parental experience is the key self-interest.
- Martin and Nations (2018) [K73] Earmarking was not directly compared with other allocation designs, so the effect of earmarking itself remains open.
- Fullerton and Dixon (2010) [K75] A second US study also attributes much of the age divide to cohort rather than life-cycle position.
- Brunner et al. (2021) [K39] One experiment shows persistent effects on referendum votes, but broader persistence and links between survey effects and real votes still need testing.

## Queries used

**Semantic Scholar (2010-2026):** public support education spending survey experiment; information experiment school spending per pupil public opinion; teacher salaries information public support survey experiment; public opinion school funding determinants; preferences for education spending trade-offs taxes; willingness to pay taxes for public schools; school bond referendum voting determinants; school tax levy referendum elderly voters; elderly support for school spending intergenerational conflict; homeowners school spending capitalization voting; parents children support education spending self-interest; public opinion education policy comparative Europe; education spending preferences welfare state attitudes; trust in government support for public spending; school accountability ratings support for school taxes; framing education investment public support experiment; partisanship education policy attitudes polarization; party cues education reform public opinion; ethnic diversity support for public school spending; racial composition support school funding; immigrant share support education spending; school finance equalization redistribution public opinion; budget trade-off experiment public spending priorities; tax price public spending preferences survey; information provision experiment policy preferences public spending; public preferences education spending Germany survey experiment; teacher pay public opinion; beliefs about returns to school spending public support; earmarked taxes public support education; fiscal illusion misperceptions government spending citizens; public opinion government spending preferences survey experiment information; support for tax increase public services survey experiment; education policy preferences public opinion survey; teacher strikes public support opinion; public attitudes education reform school choice survey experiment; citizens knowledge of government budget misperceptions spending; local tax referendum voters support public services; property tax limits voters school funding; welfare state spending priorities public opinion trade-offs austerity survey experiment; social investment education spending public opinion; willingness to pay higher taxes for education; elderly voters education spending preferences Europe; generational conflict public spending pensions versus education; information about returns to education public preferences spending; perceived school quality satisfaction support for spending; teacher shortage public opinion pay raise support; framing taxes spending public support experiment; public support redistribution school finance poor districts

**OpenAlex (title and abstract, 2022-2026):** school spending public opinion; education spending preferences; support for school funding; school referendum voters; teacher salaries public support; education policy attitudes survey experiment; public spending trade-offs preferences; information experiment education spending

**Seeds (title match):** Sticker Shock: How Information Affects Citizen Support for Public School Funding; How information affects support for education spending: Evidence from survey experiments in Germany and the United States; Educational inequality and public policy preferences: Evidence from representative survey experiments; Public opinion on policy and budgetary trade-offs in European welfare states: evidence from a new comparative survey; Investing in education in Europe: Evidence from a new survey of public opinion; A Loud but Noisy Signal? Public Opinion and Education Reform in Western Europe; Inequality and the political economy of education: An analysis of individual preferences in OECD countries; Attitudes towards redistributive spending in an era of demographic ageing: the rival pressures from age and income in 14 OECD countries; Public demand for social investment: new supporting coalitions for welfare state reform in Western Europe?; Demographic structure and the political economy of public education; Education spending in an aging America; Intergenerational conflict and the political economy of school spending; Are the elderly a threat to educational expenditures?; The Graying of America and Support for Funding the Nation's Schools; Age, Race, Self-Interest, and Financing Public Schools Through Referenda; Intergenerational conflict reconsidered: county demographic structure and the demand for public education; Suburbanization, demographic change and the consequences for school finance; Ten Thousand Democracies: Politics and Public Opinion in America's School Districts; Public Goods and Ethnic Divisions; The Diversity Discount: When Increasing Ethnic and Racial Diversity Prevents Tax Increases; Group Loyalty and the Taste for Redistribution; The Effects of School Spending on Educational and Economic Outcomes: Evidence from School Finance Reforms; School Finance Reform and the Distribution of Student Achievement; The Value of School Facility Investments: Evidence from a Dynamic Regression Discontinuity Design; Teachers versus the Public: What Americans Think about Schools and How to Fix Them; Citizen Perceptions of Government Service Quality: Evidence from Public Schools; Performance Federalism and Local Democracy: Theory and Evidence from School Tax Referenda; Election Timing, Electorate Composition, and Policy Outcomes: Evidence from School Districts; Informing or shaping public opinion? The influence of school accountability data format on public perceptions of school quality; Relative Performance Information and Perceptions of Public Service Quality: Evidence From American School Districts; Public information, public learning and public opinion: democratic accountability in education policy; Left Behind? Citizen Responsiveness to Government Performance Information; Designing Information Provision Experiments; Poverty and the Political Economy of Public Education Spending: Evidence from Brazil; Homeowners, renters and the political economy of property taxation; The Homevoter Hypothesis: How Home Values Influence Local Government Taxation, School Finance, and Land-Use Policies; From the Ballot to the Blackboard: The Redistributive Political Economy of Education; Political Trust, Ideology, and Public Support for Government Spending; Issue Framing and Public Opinion on Government Spending; Polarization and the Politics of Education: What Moves Partisan Opinion?; Schoolhouse Democracy: Public Opinion and Education Spending in the States; Why Trust Matters: Declining Political Trust and the Demise of American Liberalism; Biased perceptions of income distribution and preferences for redistribution: Evidence from a survey experiment; The Political Economy of Education Spending: Evidence from Information Experiments; Do Party Positions Affect the Public's Policy Preferences? Experimental Evidence on Support for Family Policies; Public opinion on welfare state recalibration in times of austerity: Evidence from survey experiments; Earnings information and public preferences for university tuition: Evidence from representative experiments; The Politics of Education Reform: Bolstering the Supply and Demand; Overcoming Institutional Blocks; Fiscal Illusion and Voter Support for School Spending; Tax Limits and Local Democracy; Do Americans Want to Tax Capital? Evidence from Online Surveys; How Elastic Are Preferences for Redistribution? Evidence from Randomized Survey Experiments

**Seeds (DOI):** none

**Citation hop (citing papers 2019+):** Sticker Shock: How Information Affects Citizen Support for Public School Funding; How information affects support for education spending: Evidence from survey experiments in Germany and the United States; Public opinion on policy and budgetary trade-offs in European welfare states: evidence from a new comparative survey; The Graying of America and Support for Funding the Nation's Schools; Educational inequality and public policy preferences: Evidence from representative survey experiments; Demographic structure and the political economy of public education; Investing in education in Europe: Evidence from a new survey of public opinion; Public demand for social investment: new supporting coalitions for welfare state reform in Western Europe?; Inequality and the political economy of education: An analysis of individual preferences in OECD countries; The Diversity Discount: When Increasing Ethnic and Racial Diversity Prevents Tax Increases

## References (Crossref-verified)

- [K69] Alesina A, Baqir R and Easterly W (1997) Public Goods and Ethnic Divisions. . https://doi.org/10.3386/w6009
- [K27] Alvord D and Rauscher E (2021) Minority Support: School District Demographics and Support for Funding Election Measures. Urban Affairs Review 57, 643-674. https://doi.org/10.1177/1078087419877461
- [K12] Anglum JC and Rhinesmith E (2022) Red for Ed? Heterogeneous support for increased school spending in a conservative state. Social Science Quarterly 103, 845-854. https://doi.org/10.1111/ssqu.13154
- [K37] Anon. (2015) In Public Education Expenditures We Trust: Does Trust Increase Support for Public Education Expenditures?. Educational Sciences: Theory & Practice. https://doi.org/10.12738/estp.2015.2.2348
- [K08] Anon. (2020) Attitudes on Education Spending in Western Europe. In A Loud but Noisy Signal?. Cambridge University Press, pp. 57-99. https://doi.org/10.1017/9781108777896.003
- [K61] BUSEMEYER MR and LOBER D (2020) Between Solidarity and Self-Interest: The Elderly and Support for Public Education Revisited. Journal of Social Policy 49, 425-444. https://doi.org/10.1017/s0047279419000382
- [K83] Barbet B, De Moragas A and Vidal G (2024) Stories beat experts: A survey experiment on political persuasiveness. European Journal of Political Research 63, 383-394. https://doi.org/10.1111/1475-6765.12592
- [K63] Batt LM, Brecklin CI and Schad N (2025) “We’ve Reached a Tipping Point”: Using Frame Theory to Understand the Community Politics of School Funding Referenda. Leadership and Policy in Schools, 1-19. https://doi.org/10.1080/15700763.2025.2527637
- [K43] Berriochoa KM (2022) The Effect of Ethnic and Racial Diversity on School Funding across the Urban-Rural Divide. Journal of Education Finance 47, 275-295. https://doi.org/10.1353/jef.2022.a852710
- [K78] Berriochoa KM (2026) Partisanship and Place: Education Preferences Across the Urban–Rural Divide. Political Studies 74, 1474-1502. https://doi.org/10.1177/00323217251382020
- [K52] Boroomand F and Kaul A (2026) Other People’s Children: How Diversity Without Inclusion Impacts Community Support for Public Schools. Organization Science 37, 1433-1457. https://doi.org/10.1287/orsc.2024.19351
- [K07] Bremer B and Bürgisser R (2020) Public Opinion on Welfare State Recalibration in Times of Austerity: Evidence from Survey Experiments. . https://doi.org/10.31235/osf.io/uj6eq
- [K50] Brunner EJ, Kim Y, Robbins MD and Simonsen B (2024) The impact of performance information on citizen perceptions of school district efficiency, trust in government, and support for taxes. Public Budgeting & Finance 44, 6-44. https://doi.org/10.1111/pbaf.12362
- [K51] Brunner EJ, Kim Y, Robbins MD and Simonsen B (2025) The Influence of Efficiency Information on Citizen Perceptions of School District Outcomes. Public Performance & Management Review 48, 87-128. https://doi.org/10.1080/15309576.2024.2437126
- [K39] Brunner EJ, Robbins MD and Simonsen B (2021) Property Tax Information and Support for School Bond Referenda: Experimental Evidence. Public Administration Review 81, 488-499. https://doi.org/10.1111/puar.13201
- [K17] Brunner EJ, Robbins MD and Simonsen B (2025) The impact of demographic structure on citizen perceptions of school district efficiency. Journal of Urban Affairs 47, 3475-3492. https://doi.org/10.1080/07352166.2024.2308511
- [K32] Brunner EJ, Schwegman DJ and Simonsen B (2026) Demographic Change and Citizen Support for and Perceptions of Local Government. Public Budgeting & Finance 46, 67-80. https://doi.org/10.1111/pbaf.70002
- [K41] Burlacu D and Lühiste M (2021) Parenthood and social policy preferences: A gender and time sensitive examination. European Journal of Political Research 60, 255-274. https://doi.org/10.1111/1475-6765.12400
- [K54] Bursztyn L (2016) POVERTY AND THE POLITICAL ECONOMY OF PUBLIC EDUCATION SPENDING: EVIDENCE FROM BRAZIL. Journal of the European Economic Association 14, 1101-1128. https://doi.org/10.1111/jeea.12174
- [K76] Busemeyer MR and Beiser-McGrath L (2024) Social policy, public investment or the environment? Exploring variation in individual-level preferences on long-term policies. Journal of European Social Policy 34, 36-52. https://doi.org/10.1177/09589287231217379
- [K06] Busemeyer MR and Garritzmann JL (2017) Academic, vocational or general? An analysis of public opinion towards education policies with evidence from a new comparative survey. Journal of European Social Policy 27, 373-386. https://doi.org/10.1177/0958928717728713
- [K26] Busemeyer MR and Garritzmann JL (2017) Public opinion on policy and budgetary trade-offs in European welfare states: evidence from a new comparative survey. Journal of European Public Policy 24, 871-889. https://doi.org/10.1080/13501763.2017.1298658
- [K01] Busemeyer MR, Garritzmann JL, Neimanns E and Nezi R (2018) Investing in education in Europe: Evidence from a new survey of public opinion. Journal of European Social Policy 28, 34-54. https://doi.org/10.1177/0958928717700562
- [K18] Busemeyer MR, Goerres A and Weschle S (2009) Attitudes towards redistributive spending in an era of demographic ageing: the rival pressures from age and income in 14 OECD countries. Journal of European Social Policy 19, 195-212. https://doi.org/10.1177/0958928709104736
- [K04] Busemeyer MR, Lergetporer P and Woessmann L (2018) Public opinion and the political economy of educational reforms: A survey. European Journal of Political Economy 53, 161-185. https://doi.org/10.1016/j.ejpoleco.2017.08.002
- [K77] Carlson D and Bell E (2021) Socioeconomic Status, Race, and Public Support for School Integration. AERA Open 7, 2332858420986864. https://doi.org/10.1177/2332858420986864
- [K15] Cattaneo M, Lergetporer P, Schwerdt G, Werner K, Woessmann L and Wolter SC (2020) Information provision and preferences for education spending: Evidence from representative survey experiments in three countries. European Journal of Political Economy 63, 101876. https://doi.org/10.1016/j.ejpoleco.2020.101876
- [K20] Cattaneo MA and Wolter SC (2009) Are the elderly a threat to educational expenditures?. European Journal of Political Economy 25, 225-236. https://doi.org/10.1016/j.ejpoleco.2008.10.002
- [K16] Clinton JD and Grissom JA (2015) Public information, public learning and public opinion: democratic accountability in education policy. Journal of Public Policy 35, 355-385. https://doi.org/10.1017/s0143814x14000312
- [K21] Di Gioacchino D, Sabani L and Tedeschi S (2019) Individual preferences for public education spending: Does personal income matter?. Economic Modelling 82, 211-228. https://doi.org/10.1016/j.econmod.2019.01.007
- [K31] Filindra A, Manning A and Pollert I (2024) The Unfulfilled Promise of <i>Brown v. Board</i> : white Americans’ Support for Public Education Funding for Black Students in the 21st Century. The Journal of Race, Ethnicity, and Politics 9, 620-641. https://doi.org/10.1017/rep.2024.15
- [K75] Fullerton AS and Dixon JC (2010) Generational Conflict Or Methodological Artifact?. Public Opinion Quarterly 74, 643-673. https://doi.org/10.1093/poq/nfq043
- [K98] Gagnon N (2020) On Your Own Side of the Fence: An Experiment on Inter-Ethnic Proximity and Redistribution. SSRN Electronic Journal. https://doi.org/10.2139/ssrn.3801475
- [K59] Giaccobasso M, Nathan B, Perez-Truglia R and Zentner A (2022) Where Do My Tax Dollars Go? Tax Morale Effects of Perceived Government Spending. SSRN Electronic Journal. https://doi.org/10.2139/ssrn.4035145
- [K58] Grant Z, Green J and Evans G (2025) Family Matters: How Concerns about the Financial Wellbeing of Young Relatives Shape the Political Preferences of Older Adults. British Journal of Political Science 55, e63. https://doi.org/10.1017/s0007123425000213
- [K05] Grosz M and Milton R (2025) Relaxing electoral constraints in local education funding. Journal of Policy Analysis and Management 44, 1394-1416. https://doi.org/10.1002/pam.70023
- [K71] Habibov N, Auchynnikava A and Luo R (2019) How does the quality of public education influence the citizens’ willingness to support it? Evidence from a comparative survey of 27 countries. International Journal of Comparative Education and Development 22, 115-130. https://doi.org/10.1108/ijced-04-2019-0029
- [K68] Habibov N, Cheung A and Auchynnikava A (2018) Does Institutional Trust Increase Willingness to Pay More Taxes to Support the Welfare State?. Sociological Spectrum 38, 51-68. https://doi.org/10.1080/02732173.2017.1409146
- [K56] Hayo B and Neumeier F (2019) Public Preferences for Government Spending Priorities: Survey Evidence from Germany. German Economic Review 20, e1-e37. https://doi.org/10.1111/geer.12149
- [K86] Hemauer N and Warner S (2025) Analyzing Public Support for School-Based Mental Health Services. Journal of Health Politics, Policy and Law 50, 771-799. https://doi.org/10.1215/03616878-11853748
- [K55] Hopkins DJ (2009) The Diversity Discount: When Increasing Ethnic and Racial Diversity Prevents Tax Increases. The Journal of Politics 71, 160-177. https://doi.org/10.1017/s0022381608090105
- [K48] Houston DM (2021) Polarization and the Politics of Education: What Moves Partisan Opinion?. Educational Policy 35, 566-589. https://doi.org/10.1177/0895904818823745
- [K28] Houston DM and Barone A (2026) How the Engagement of High-Profile Partisan Officials Affects Education Politics, Public Opinion, and Polarization. Education Finance and Policy 21, 97-120. https://doi.org/10.1162/edfp_a_00449
- [K60] Hudson K et al. (2025) Exploring UK residents’ views on substantive education reform: adversarially co-produced narratives indicate fluidity in support. Political Research Exchange 7, 2564696. https://doi.org/10.1080/2474736x.2025.2564696
- [K14] Jacobsen R, Snyder JW and Saultz A (2014) Informing or Shaping Public Opinion? The Influence of School Accountability Data Format on Public Perceptions of School Quality. American Journal of Education 121, 1-27. https://doi.org/10.1086/678136
- [K44] Jones DB and Zhan C (2020) Ethnic diversity and citizens’ support for local public good provision: Evidence from California parcel tax elections. Journal of Economic Behavior & Organization 174, 108-130. https://doi.org/10.1016/j.jebo.2020.03.012
- [K35] Kitchens KE (2023) School Characteristics and Voting: What Matters in Turnout and Passage. Urban Affairs Review 59, 1838-1874. https://doi.org/10.1177/10780874221119987
- [K11] Kogan V, Lavertu S and Peskowitz Z (2016) Performance Federalism and Local Democracy: Theory and Evidence from School Tax Referenda. American Journal of Political Science 60, 418-435. https://doi.org/10.1111/ajps.12184
- [K64] Kölln AK and Wlezien C (2024) Measuring public preferences for government spending under constraints: a conjoint-analytic approach. Journal of Elections, Public Opinion and Parties 34, 375-386. https://doi.org/10.1080/17457289.2023.2189255
- [K03] Lang C and Ricchio R (2026) The Power of Renewal: Status Quo Bias Impacts Voter Approval of School Spending Referendums. Public Budgeting & Finance, pbaf.70026. https://doi.org/10.1111/pbaf.70026
- [K23] Lang C and VanCeylon J (2026) Individual voter determinants of school bond approval: evidence from exit polls. Applied Economics Letters 33, 2063-2067. https://doi.org/10.1080/13504851.2025.2462719
- [K81] Lee JS and Lee J (2023) Beliefs About Collective Responsibility for Educational Equity and Attitudes Toward Public Assistance to Students Experiencing Socioeconomic Disadvantage. International Journal of Public Opinion Research 35, edad021. https://doi.org/10.1093/ijpor/edad021
- [K13] Lergetporer P, Schwerdt G, Werner K and Woessmann L (2016) Information and Preferences for Public Spending: Evidence from Representative Survey Experiments. . https://doi.org/10.2139/ssrn.2790005
- [K09] Lergetporer P, Schwerdt G, Werner K, West MR and Woessmann L (2018) How information affects support for education spending: Evidence from survey experiments in Germany and the United States. Journal of Public Economics 167, 138-157. https://doi.org/10.1016/j.jpubeco.2018.09.011
- [K73] Martin I and Nations J (2018) Taxation and Citizen Voice in School District Parcel Tax Elections. Sociological Science 5, 653-668. https://doi.org/10.15195/v5.a27
- [K57] McClellan OA, Kilibarda A, Sinozich S and Shapiro RY (2018) Veil of Valence: Consensus and Disagreement in Public Opinion Towards School Funding, 1998–2016. Public Opinion Quarterly 82, 769-783. https://doi.org/10.1093/poq/nfy041
- [K30] Morgan SL and Taylor Poppe ES (2012) The Consequences of International Comparisons for Public Support of K–12 Education. Educational Researcher 41, 262-268. https://doi.org/10.3102/0013189x12455217
- [K80] Moskowitz RL (2023) Educational equality in the twenty-first century: white voter conflict over integration and community control. Politics, Groups, and Identities 11, 954-978. https://doi.org/10.1080/21565503.2022.2065319
- [K45] Nations JM and Martin IW (2020) Racial Context and Political Support for California School Taxes. Social Science Quarterly 101, 2220-2237. https://doi.org/10.1111/ssqu.12869
- [K88] Neimanns E, Busemeyer MR and Garritzmann JL (2018) How Popular Are Social Investment Policies Really? Evidence from a Survey Experiment in Eight Western European Countries. European Sociological Review 34, 238-253. https://doi.org/10.1093/esr/jcy008
- [K65] Nyhus OH and Strøm B (2023) School spending and extension of the youth voting franchise: Quasi-experimental evidence from Norway. Economics of Education Review 92, 102348. https://doi.org/10.1016/j.econedurev.2022.102348
- [K33] Park DS, Lee H and Lee KH (2026) Information Provision and Public Preferences over Education Finance Rules in Korea. AEA Randomized Controlled Trials. https://doi.org/10.1257/rct.18287-1.1
- [K42] Plutzer E and Berkman M (2005) The Graying of America and Support for Funding the Nation's Schools. Public Opinion Quarterly 69, 66-86. https://doi.org/10.1093/poq/nfi010
- [K67] Quinn DM (2025) Framing Effects and the Public’s Attitudes Toward Racial Equity in Education Policy. Educational Evaluation and Policy Analysis 47, 89-107. https://doi.org/10.3102/01623737231200202
- [K46] Schlaffer JS (2018) Financing Public Education Facilities: The Role of Elderly Populations and Geographic Mobility. Social Science Quarterly 99, 118-135. https://doi.org/10.1111/ssqu.12388
- [K10] Schueler BE and West MR (2016) Sticker Shock. Public Opinion Quarterly 80, 90-113. https://doi.org/10.1093/poq/nfv047
- [K29] Shapiro RY, Kilibarda A, Sinozich S and McClellan O (2021) American Public Opinion and Partisan Conflict: Education’s Exceptionalism?. In Public Opinion and the Political Economy of Education Policy around the World. The MIT Press, pp. 141-174. https://doi.org/10.7551/mitpress/13712.003.0009
- [K97] Steele LG (2016) Ethnic Diversity and Support for Redistributive Social Policies. Social Forces 94, 1439-1481. https://doi.org/10.1093/sf/sow021
- [K49] Tedin KL, Matland RE and Weiher GR (2001) Age, Race, Self-Interest, and Financing Public Schools through Referenda. The Journal of Politics 63, 270-294. https://doi.org/10.1111/0022-3816.00068
- [K34] Willems J and Andersson FO (2025) Public Opinion on School Funding and Teacher Salaries: The Information Gap Explained?. Educational Evaluation and Policy Analysis 47, 624-635. https://doi.org/10.3102/01623737241232939
- [K62] Yadavalli A, Waldorf BS and Florax RJ (2017) More Money for Schools: Education Tax Referenda’s Rural-Urban Divide. Journal of Regional Analysis & Policy 47. https://doi.org/10.68479/001c.7844
- [K25] Young S and Thornburg MP (2024) Citizen Preferences and Awareness of Tax Revenue Options: Public Opinion on South Carolina’s “Tax Swap”. State and Local Government Review 56, 91-103. https://doi.org/10.1177/0160323x231216895
- [K84] de Mello L, Schotte S, Tiongson ER and Winkler H (2017) Greying the Budget: Ageing and Preferences over Public Policies. Kyklos 70, 70-96. https://doi.org/10.1111/kykl.12131
- [K24] Özel ID, Parrado S and Yildirim K (2026) When trade-offs touch self-interests: attitudes on education spending in a cross-country analysis. Journal of Social Policy 55, 502-521. https://doi.org/10.1017/s0047279425100883
- [K02] Özel ID, Parrado S and Yıldırım K (2026) Attitudes towards education spending when facing a fiscal trade-off: an analysis of stakeholders. European Sociological Review 42, 268-283. https://doi.org/10.1093/esr/jcaf043