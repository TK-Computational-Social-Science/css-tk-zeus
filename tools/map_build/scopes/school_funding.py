"""Scope of the literature memory map: public support for public school funding (15 December 2026).
Matches the Zeus example study school_funding (outcome: should the government spend more or less on the public schools nearby; goal: increase)."""
NAME = "school_funding"
TITLE = "public support for public school funding"
DOMAIN = "public support for public school funding"
PURPOSE = "Memory for a research harness that creates and grades proposals for survey experiments on raising public support for school funding."

QUERIES = [
    "public support education spending survey experiment", "information experiment school spending per pupil public opinion",
    "teacher salaries information public support survey experiment", "public opinion school funding determinants",
    "preferences for education spending trade-offs taxes", "willingness to pay taxes for public schools",
    "school bond referendum voting determinants", "school tax levy referendum elderly voters",
    "elderly support for school spending intergenerational conflict", "homeowners school spending capitalization voting",
    "parents children support education spending self-interest", "public opinion education policy comparative Europe",
    "education spending preferences welfare state attitudes", "trust in government support for public spending",
    "school accountability ratings support for school taxes", "framing education investment public support experiment",
    "partisanship education policy attitudes polarization", "party cues education reform public opinion",
    "ethnic diversity support for public school spending", "racial composition support school funding",
    "immigrant share support education spending", "school finance equalization redistribution public opinion",
    "budget trade-off experiment public spending priorities", "tax price public spending preferences survey",
    "information provision experiment policy preferences public spending", "public preferences education spending Germany survey experiment",
    "teacher pay public opinion", "beliefs about returns to school spending public support",
    "earmarked taxes public support education", "fiscal illusion misperceptions government spending citizens",
    "public opinion government spending preferences survey experiment information", "support for tax increase public services survey experiment",
    "education policy preferences public opinion survey", "teacher strikes public support opinion",
    "public attitudes education reform school choice survey experiment", "citizens knowledge of government budget misperceptions spending",
    "local tax referendum voters support public services", "property tax limits voters school funding",
    "welfare state spending priorities public opinion trade-offs austerity survey experiment", "social investment education spending public opinion",
    "willingness to pay higher taxes for education", "elderly voters education spending preferences Europe",
    "generational conflict public spending pensions versus education", "information about returns to education public preferences spending",
    "perceived school quality satisfaction support for spending", "teacher shortage public opinion pay raise support",
    "framing taxes spending public support experiment", "public support redistribution school finance poor districts",
]
OA_QUERIES = [
    "school spending public opinion", "education spending preferences", "support for school funding", "school referendum voters",
    "teacher salaries public support", "education policy attitudes survey experiment", "public spending trade-offs preferences",
    "information experiment education spending",
]
SEEDS = [
    "Sticker Shock: How Information Affects Citizen Support for Public School Funding",
    "How information affects support for education spending: Evidence from survey experiments in Germany and the United States",
    "Educational inequality and public policy preferences: Evidence from representative survey experiments",
    "Public opinion on policy and budgetary trade-offs in European welfare states: evidence from a new comparative survey",
    "Investing in education in Europe: Evidence from a new survey of public opinion",
    "A Loud but Noisy Signal? Public Opinion and Education Reform in Western Europe",
    "Inequality and the political economy of education: An analysis of individual preferences in OECD countries",
    "Attitudes towards redistributive spending in an era of demographic ageing: the rival pressures from age and income in 14 OECD countries",
    "Public demand for social investment: new supporting coalitions for welfare state reform in Western Europe?",
    "Demographic structure and the political economy of public education",
    "Education spending in an aging America",
    "Intergenerational conflict and the political economy of school spending",
    "Are the elderly a threat to educational expenditures?",
    "The Graying of America and Support for Funding the Nation's Schools",
    "Age, Race, Self-Interest, and Financing Public Schools Through Referenda",
    "Intergenerational conflict reconsidered: county demographic structure and the demand for public education",
    "Suburbanization, demographic change and the consequences for school finance",
    "Ten Thousand Democracies: Politics and Public Opinion in America's School Districts",
    "Public Goods and Ethnic Divisions",
    "The Diversity Discount: When Increasing Ethnic and Racial Diversity Prevents Tax Increases",
    "Group Loyalty and the Taste for Redistribution",
    "The Effects of School Spending on Educational and Economic Outcomes: Evidence from School Finance Reforms",
    "School Finance Reform and the Distribution of Student Achievement",
    "The Value of School Facility Investments: Evidence from a Dynamic Regression Discontinuity Design",
    "Teachers versus the Public: What Americans Think about Schools and How to Fix Them",
    "Citizen Perceptions of Government Service Quality: Evidence from Public Schools",
    "Performance Federalism and Local Democracy: Theory and Evidence from School Tax Referenda",
    "Election Timing, Electorate Composition, and Policy Outcomes: Evidence from School Districts",
    "Informing or shaping public opinion? The influence of school accountability data format on public perceptions of school quality",
    "Relative Performance Information and Perceptions of Public Service Quality: Evidence From American School Districts",
    "Public information, public learning and public opinion: democratic accountability in education policy",
    "Left Behind? Citizen Responsiveness to Government Performance Information",
    "Designing Information Provision Experiments",
    "Poverty and the Political Economy of Public Education Spending: Evidence from Brazil",
    "Homeowners, renters and the political economy of property taxation",
    "The Homevoter Hypothesis: How Home Values Influence Local Government Taxation, School Finance, and Land-Use Policies",
    "From the Ballot to the Blackboard: The Redistributive Political Economy of Education",
    "Political Trust, Ideology, and Public Support for Government Spending",
    "Issue Framing and Public Opinion on Government Spending",
    "Polarization and the Politics of Education: What Moves Partisan Opinion?",
    "Schoolhouse Democracy: Public Opinion and Education Spending in the States",
    "Why Trust Matters: Declining Political Trust and the Demise of American Liberalism",
    "Biased perceptions of income distribution and preferences for redistribution: Evidence from a survey experiment",
    "The Political Economy of Education Spending: Evidence from Information Experiments",
    "Do Party Positions Affect the Public's Policy Preferences? Experimental Evidence on Support for Family Policies",
    "Public opinion on welfare state recalibration in times of austerity: Evidence from survey experiments",
    "Earnings information and public preferences for university tuition: Evidence from representative experiments",
    "The Politics of Education Reform: Bolstering the Supply and Demand; Overcoming Institutional Blocks",
    "Fiscal Illusion and Voter Support for School Spending",
    "Tax Limits and Local Democracy",
    "Do Americans Want to Tax Capital? Evidence from Online Surveys",
    "How Elastic Are Preferences for Redistribution? Evidence from Randomized Survey Experiments",
]
HOP = ["Sticker Shock: How Information Affects Citizen Support for Public School Funding",
       "How information affects support for education spending: Evidence from survey experiments in Germany and the United States",
       "Public opinion on policy and budgetary trade-offs in European welfare states: evidence from a new comparative survey",
       "The Graying of America and Support for Funding the Nation's Schools",
       "Educational inequality and public policy preferences: Evidence from representative survey experiments",
       "Demographic structure and the political economy of public education",
       "Investing in education in Europe: Evidence from a new survey of public opinion",
       "Public demand for social investment: new supporting coalitions for welfare state reform in Western Europe?",
       "Inequality and the political economy of education: An analysis of individual preferences in OECD countries",
       "The Diversity Discount: When Increasing Ethnic and Racial Diversity Prevents Tax Increases"]
EXTRA_DOIS = []

CLAIMS = {
    "C1": "Support for school spending is measured with more-or-less spending items, willingness-to-pay and tax items, trade-off and budget-allocation tasks, and votes in local school finance referenda; unconstrained items overstate support, which falls once a tax price or a competing spending area is named.",
    "C2": "Survey experiments have tested which treatments and messages change support for school spending: telling citizens what is currently spent per pupil or what teachers earn lowers support, because most underestimate both; information that local schools are underfunded, perform poorly relative to others, or that money improves outcomes can raise it; naming the tax cost lowers it; investment, fairness and partisan frames shift it only modestly. Information effects are sizeable, replicate across countries, and are measured right after the treatment.",
    "C3": "Material self-interest shapes support for school funding: parents of school-age children are more supportive, the elderly less so (with exceptions for long-time residents and those with local family ties), and homeowners support spending that raises house values; yet self-interest explains less than ideology and general attitudes towards government.",
    "C4": "Support depends on how the spending is paid for: it drops when tied to higher taxes, debt or cuts to other programmes; education usually wins against other spending areas in forced trade-offs but loses much of its majority when the cost falls on the respondent, and earmarking or local control raises willingness to pay.",
    "C5": "Trust in government and perceived school quality and efficiency condition support: people who believe money is wasted are less willing to spend, performance and accountability information shifts support for local school taxes, and evidence that spending is used well raises it.",
    "C6": "Partisanship and ideology structure spending preferences (the left is more supportive), elite and party cues move opinion on education policy, and frames such as investment in children and the economy, fairness and equal opportunity, or teacher shortages shift support only modestly.",
    "C7": "Support for public school spending is lower when beneficiaries are seen as an out-group: ethnic and racial diversity, immigrant pupil shares and an ethnic gap between older voters and school-age children reduce support, and redistribution towards poorer districts gets less support from those who would pay.",
    "C8": "Effects of information and framing differ by prior knowledge, partisanship, parent status and income; most evidence comes from the United States and Germany, results from locally funded systems do not transfer directly to centrally funded ones, and survey-experimental effects are measured immediately, so their persistence and their link to votes are rarely shown.",
}
CLAIM_TITLES = {"C1": "Measurement", "C2": "Treatments tested and information effects", "C3": "Self-interest", "C4": "Taxes and trade-offs",
                "C5": "Trust and school performance", "C6": "Partisanship, cues and frames", "C7": "Diversity and redistribution",
                "C8": "Differences across people and countries"}
PROFILE = ("Public support for funding public schools: citizens' preferences for more or less government spending on primary and secondary "
           "education and their willingness to pay taxes for it; how the support is measured (spending items, trade-off and budget tasks, "
           "referendum votes); what moves it (information about spending levels, teacher pay and school performance, self-interest of parents, "
           "homeowners and the elderly, the tax price and competing spending, trust in government and perceived efficiency, partisanship, "
           "ideology, elite cues and frames, ethnic diversity and who benefits); evidence from survey experiments and from school finance "
           "referenda; differences across people, countries and funding systems.")
SECTIONS = ["measurement", "treatments_information", "self_interest", "tradeoffs_taxes", "trust_performance", "partisanship_framing",
            "diversity_redistribution", "heterogeneity_comparative"]
CORE = (r"school|educat|teacher|pupil|student|spending|expenditure|tax|budget|referend|bond|levy|public good|fiscal|redistribut|"
        r"welfare state|public service|government spending|social investment")

SCREEN_SYS = "You screen papers for a literature review in political science, public economics and education policy. Use ONLY the title and abstract given. Output only a JSON list."
RELEVANCE_LINE = ("relevance 3 = directly about one of our claims (how public support for school or education spending is measured, which treatments and "
                  "messages were tested on it and what they did, effects of information about spending, teacher pay or school performance, self-interest of parents, homeowners and the elderly, tax price "
                  "and trade-offs with other spending, trust in government and perceived school quality, partisanship, cues and framing, ethnic "
                  "diversity and redistribution between districts, differences across people, countries and funding systems); 2 = closely related "
                  "(public preferences for government spending or taxes in other policy areas, public attitudes on other education policies such "
                  "as school choice or teacher policy, voting in local fiscal referenda, information experiments on policy preferences); "
                  "1 = tangential (effects of school spending on pupils, school finance formulas or court cases without public opinion); 0 = unrelated.")
FT_SYS = "You extract findings from a social science paper's full text. Use ONLY the text given. Output only a JSON list."
SYN_SYS = "You write a literature brief for a research team in the social sciences. Plain, very simple words. Use ONLY the entries given."
SYNTH_INTRO = ("This brief is the narrative part of a literature memory map on public support for public school funding (citizens' "
               "preferences for government spending on schools, their willingness to pay for it, and what moves them). A research harness "
               "will use the map to create new proposals for survey experiments and to grade proposals, so the brief must say what is "
               "established, what is contested, and what is open.")
SYNTH_SECTIONS = [
    ("How support is measured and how high it is", "Spending items, tax and willingness-to-pay items, trade-off and budget tasks, referendum "
                                                   "votes; how the level changes with the instrument."),
    ("Treatments tested and what they did", "Every treatment or message tested on support for school spending, with its effect and size: "
                                            "information on spending levels, teacher salaries, school performance or what money buys; tax "
                                            "prices; frames and cues. Also what citizens know before any treatment."),
    ("Self-interest: parents, homeowners, the elderly", "Who gains and who pays; age, children, home ownership, local ties."),
    ("Taxes and trade-offs", "Tax price, debt, cuts elsewhere, competition with other spending areas, earmarking and local control."),
    ("Trust, perceived quality and accountability", "Trust in government, beliefs about waste, school ratings and performance information."),
    ("Partisanship, cues and frames", "Ideology and party, elite and party cues, frames (investment, fairness, teacher shortage)."),
    ("Diversity and who benefits", "Ethnic and racial diversity, immigrant pupils, generational ethnic gaps, redistribution between districts."),
    ("Differences across people, countries and funding systems", "Who responds to what; evidence outside the United States and Germany; "
                                                                "persistence and the link to votes."),
    ("Contradictions and open questions", "Entries whose findings go against a claim, with what exactly differs; and the questions the "
                                          "entries leave open that new research could answer (designs, populations, measures, causal identification)."),
]
EVIDENCE_TOPIC = "public support for school and education spending, public preferences for government spending and taxes, and what moves them"
EVIDENCE_MEASURES = "how support for spending, the preference or the treatment is measured"
EVIDENCE_REL = ("3 = a central finding about public support for school or education spending or about what changes it; "
                "0 = unrelated")
