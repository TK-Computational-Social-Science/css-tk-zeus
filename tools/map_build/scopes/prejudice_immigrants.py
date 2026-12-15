"""Scope of the literature memory map: prejudice towards immigrants and how to reduce it (15 December 2026).
Matches the Zeus example study prejudice_immigrants (outcome: comfort with a family of recent immigrants next door; goal: decrease)."""
NAME = "prejudice_immigrants"
TITLE = "prejudice towards immigrants and how to reduce it"
DOMAIN = "prejudice towards immigrants and prejudice reduction"
PURPOSE = "Memory for a research harness that creates and grades proposals for survey experiments on lowering prejudice towards immigrants."

QUERIES = [
    "prejudice reduction intervention field experiment", "reducing prejudice toward immigrants experiment",
    "attitudes toward immigrants survey experiment", "intergroup contact immigrants prejudice",
    "imagined contact prejudice immigrants", "parasocial contact media prejudice reduction",
    "perspective taking reduces prejudice immigrants refugees", "deep canvassing exclusionary attitudes",
    "narratives personal stories attitudes toward refugees", "correcting misperceptions immigration attitudes",
    "information immigrant population size misperception experiment", "immigration attitudes economic threat cultural threat",
    "conjoint experiment immigrant admission preferences", "labor market competition attitudes immigration",
    "social norms prejudice expression experiment", "elite cues immigration attitudes",
    "common ingroup identity prejudice reduction", "refugee exposure natural experiment attitudes natives",
    "anti-immigrant attitudes Europe refugee crisis", "meta-analysis prejudice reduction interventions",
    "durability prejudice reduction effects long-term", "social distance scale immigrants measurement",
    "list experiment anti-immigrant sentiment social desirability", "empathy intervention attitudes toward refugees",
    "media framing immigration attitudes experiment", "terrorist attacks attitudes toward immigrants",
    "contact hypothesis randomized experiment ethnic outgroup", "diversity training prejudice effects",
    "humanitarian concern refugees attitudes experiment", "anti-immigrant prejudice backlash information threat",
]
OA_QUERIES = [
    "prejudice reduction", "attitudes toward immigrants experiment", "intergroup contact immigrants", "anti-immigrant attitudes",
    "perspective taking refugees", "misperceptions immigration", "immigration attitudes conjoint", "xenophobia intervention",
]
SEEDS = [
    "Prejudice Reduction: Progress and Challenges",
    "Prejudice Reduction: What Works? A Review and Assessment of Research and Practice",
    "The contact hypothesis re-evaluated",
    "A meta-analytic test of intergroup contact theory",
    "Intergroup contact theory",
    "Reducing Exclusionary Attitudes through Interpersonal Conversation: Evidence from Three Field Experiments",
    "Durably reducing transphobia: A field experiment on door-to-door canvassing",
    "Which Narrative Strategies Durably Reduce Prejudice? Evidence from Field and Survey Experiments Supporting the Efficacy of Perspective-Getting",
    "Perspective taking can promote short-term inclusionary behavior toward Syrian refugees",
    "Seeing the World Through the Other's Eye: An Online Intervention Reducing Ethnic Prejudice",
    "Public Attitudes Toward Immigration",
    "The Hidden American Immigration Consensus: A Conjoint Analysis of Attitudes toward Immigrants",
    "How economic, humanitarian, and religious concerns shape European attitudes toward asylum seekers",
    "The Muted Consequences of Correct Information about Immigration",
    "Does Information Change Attitudes Toward Immigrants?",
    "Immigration and Redistribution",
    "Countering public opposition to immigration: The impact of information campaigns",
    "Labor market concerns and support for immigration",
    "Does the education level of refugees affect natives' attitudes?",
    "Does Exposure to the Refugee Crisis Make Natives More Hostile?",
    "Causal effect of intergroup contact on exclusionary attitudes",
    "Contact versus Exposure: Refugee Presence and Voting for the Far Right",
    "Does personal contact with ethnic minorities affect anti-immigrant sentiments? Evidence from a field experiment",
    "Can Social Contact Reduce Prejudice and Discrimination? Evidence from a Field Experiment in Nigeria",
    "Types of Contact: A Field Experiment on Collaborative and Adversarial Caste Integration",
    "Building social cohesion between Christians and Muslims through soccer in post-ISIS Iraq",
    "Can Exposure to Celebrities Reduce Prejudice? The Effect of Mohamed Salah on Islamophobic Behaviors and Attitudes",
    "Can imagined interactions produce positive perceptions? Reducing prejudice through simulated social contact",
    "The Parasocial Contact Hypothesis",
    "Negative intergroup contact makes group memberships salient: Explaining why intergroup conflict endures",
    "Educated Preferences: Explaining Attitudes Toward Immigration in Europe",
    "Attitudes toward Highly Skilled and Low-skilled Immigration: Evidence from a Survey Experiment",
    "What Triggers Public Opposition to Immigration? Anxiety, Group Cues, and Immigration Threat",
    "Predisposing Factors and Situational Triggers: Exclusionary Reactions to Immigrant Minorities",
    "European Opinion About Immigration: The Role of Identities, Interests and Information",
    "Politicized Places: Explaining Where and When Immigrants Provoke Local Opposition",
    "Countering Misperceptions to Reduce Prejudice: An Experiment on Attitudes toward Muslim Americans",
    "Reducing intergroup prejudice and conflict using the media: A field experiment in Rwanda",
    "From Extreme to Mainstream: The Erosion of Social Norms",
    "Facts, alternative facts, and fact checking in times of post-truth politics",
    "Parochialism, social norms, and discrimination against immigrants",
    "The Better Angels of Our Nature: How the Antiprejudice Norm Affects Policy and Party Preferences in Great Britain and Germany",
    "The Influence of Social Desirability Pressures on Expressed Immigration Attitudes",
    "Social norms and the expression and suppression of prejudice: The struggle for internalization",
    "Tweetment Effects on the Tweeted: Experimentally Reducing Racist Harassment",
    "Empathy-based counterspeech can reduce racist hate speech in a social media field experiment",
    "Reducing Intergroup Bias: The Common Ingroup Identity Model",
    "Brother or Burden: An Experiment on Reducing Prejudice Toward Syrian Refugees in Turkey",
    "Family Matters: How Immigrant Histories Can Promote Inclusion",
    "Family History and Attitudes toward Out-Groups: Evidence from the European Refugee Crisis",
    "A collective blame hypocrisy intervention enduringly reduces hostility towards Muslims",
    "Long-term reduction in implicit race bias: A prejudice habit-breaking intervention",
    "A Meta-Analysis of Procedures to Change Implicit Measures",
]
HOP = ["Prejudice Reduction: Progress and Challenges",
       "Reducing Exclusionary Attitudes through Interpersonal Conversation: Evidence from Three Field Experiments",
       "The Muted Consequences of Correct Information about Immigration",
       "Does Information Change Attitudes Toward Immigrants?"]
EXTRA_DOIS = []

CLAIMS = {
    "C1": "Prejudice towards immigrants is measured with social distance items (neighbour, co-worker, in-law), feeling thermometers, stereotype and trait ratings, perceived-threat scales and admission preferences; attitudes towards immigrants as people and towards immigration policy are related but distinct, and direct questions understate hostility because of social desirability, as list experiments and implicit measures show.",
    "C2": "Hostility towards immigrants rests more on cultural and sociotropic concerns (threat to national identity, norms and the country's economy) than on personal economic competition; who the immigrant is (skill, language, origin, religion, legal status) changes acceptance strongly in conjoint experiments.",
    "C3": "Intergroup contact lowers prejudice towards immigrants and other out-groups on average, in its direct, extended, imagined and media (parasocial) forms; effects are smaller in randomized experiments with adults and ethnic out-groups than in correlational studies, negative contact raises prejudice, and mere exposure without interaction (for example sudden refugee arrivals) can raise hostility.",
    "C4": "Perspective-taking and narrative interventions (personal stories, non-judgmental exchange of experiences, perspective-getting, deep canvassing) reduce exclusionary attitudes towards immigrants, with effects that last weeks to months in field experiments, while brief empathy appeals have small or short-lived effects.",
    "C5": "People overestimate the number of immigrants and misperceive their origin, religion, employment, welfare use and crime; correcting these misperceptions with facts changes beliefs but leaves attitudes towards immigrants and policy preferences mostly unchanged, whereas information about individual immigrants or their contributions moves attitudes more.",
    "C6": "Social norms, elite and in-group cues and identity appeals move expressed prejudice in both directions: anti-prejudice norms, messages from in-group leaders and appeals to a shared or common identity lower hostility, while xenophobic rhetoric, threatening events and signals that prejudice is widely shared make its expression more acceptable.",
    "C7": "Treatments and messages tested to lower prejudice towards immigrants (contact, perspective-taking and narratives, factual corrections, norm, cue and identity appeals) are mostly light-touch and measured with immediate self-reports; their average effects are small, decay within days or weeks, show publication bias and rarely reach behaviour, and some treatments produce null results or backlash.",
    "C8": "Effects of interventions and the drivers of prejudice towards immigrants differ across people (education, ideology, prior attitudes, age) and contexts (country, immigrant group, local immigrant share, salience of a refugee crisis), so results from the United States or from student samples do not transfer directly to European mass publics.",
}
CLAIM_TITLES = {"C1": "Measurement", "C2": "Threat and immigrant attributes", "C3": "Intergroup contact",
                "C4": "Perspective-taking and narratives", "C5": "Information and misperceptions", "C6": "Norms, cues and identity",
                "C7": "Treatments tested and their effects", "C8": "Differences across people and countries"}
PROFILE = ("Prejudice towards immigrants and how to reduce it: attitudes towards immigrants, refugees and asylum seekers as neighbours, "
           "co-workers and fellow citizens (social distance, feeling thermometers, stereotypes, perceived threat); drivers of anti-immigrant "
           "attitudes (cultural and economic threat, misperceptions, norms, elite cues, media); interventions that lower prejudice "
           "(intergroup contact in its direct, imagined and mediated forms, perspective-taking and narratives, correcting misperceptions, "
           "norm and identity appeals) with their sizes, durability, null results and backlash; measurement, and differences across people "
           "and countries.")
SECTIONS = ["measurement", "threat_drivers", "contact", "perspective_narratives", "information_correction", "norms_cues_identity",
            "treatments_tested", "heterogeneity_comparative"]
CORE = (r"prejudic|immigra|migrant|refugee|asylum|xenophob|out-?group|inter-?group|ethnic|minorit|contact|perspective.taking|stereotyp|"
        r"discriminat|toleran|exclusionary|social distance|muslim|foreigner|nativis|racis|islamophob")

SCREEN_SYS = "You screen papers for a literature review in social psychology and political science. Use ONLY the title and abstract given. Output only a JSON list."
RELEVANCE_LINE = ("relevance 3 = directly about one of our claims (measurement of prejudice or attitudes towards immigrants, threat-based drivers, "
                  "intergroup contact, perspective-taking or narrative interventions, information and misperception corrections about immigrants, "
                  "norms, cues and identity appeals, which treatments and messages were tested and what they did (sizes, durability, null results, backlash), differences across people and "
                  "countries); 2 = closely related (prejudice reduction towards other ethnic, racial or religious out-groups; attitudes towards "
                  "immigration policy; intergroup attitudes of the majority population); 1 = tangential (immigrants' own integration or outcomes, "
                  "discrimination audits without attitudes, party politics of immigration); 0 = unrelated.")
FT_SYS = "You extract findings from a social science paper's full text. Use ONLY the text given. Output only a JSON list."
SYN_SYS = "You write a literature brief for a research team in the social sciences. Plain, very simple words. Use ONLY the entries given."
SYNTH_INTRO = ("This brief is the narrative part of a literature memory map on prejudice towards immigrants and how to reduce it "
               "(attitudes of the majority population towards immigrants, refugees and asylum seekers; drivers of hostility; interventions "
               "that lower it). A research harness will use the map to create new proposals for survey experiments and to grade proposals, "
               "so the brief must say what is established, what is contested, and what is open.")
SYNTH_SECTIONS = [
    ("Measurement", "How prejudice and attitudes towards immigrants are measured (social distance, thermometers, stereotypes, threat scales, "
                    "admission preferences, list experiments, implicit measures) and how far the measures agree."),
    ("What drives prejudice towards immigrants", "Cultural and economic threat, self-interest, immigrant attributes, local exposure, events."),
    ("Contact", "Direct, extended, imagined and media contact; negative contact; exposure without interaction. Name the design and the size."),
    ("Perspective-taking and narratives", "Perspective-taking, perspective-getting, personal stories, deep canvassing, empathy appeals: "
                                          "effects and how long they last."),
    ("Information and corrections", "Corrections of misperceptions about the number and traits of immigrants, and information about "
                                    "individual immigrants: effects on beliefs versus attitudes."),
    ("Norms, cues and identity appeals", "Social norms, elite and in-group cues, common identity, family history, rhetoric and events that "
                                         "license prejudice."),
    ("Treatments tested and what they did", "Every treatment or message tested on prejudice towards immigrants, with its effect: size, how long "
                                            "it lasted, behavioural outcomes, meta-analyses, publication bias, null results and backlash."),
    ("Differences across people and countries", "Who responds to which intervention; evidence outside the United States; transfer."),
    ("Contradictions and open questions", "Entries whose findings go against a claim, with what exactly differs; and the questions the "
                                          "entries leave open that new research could answer (designs, populations, measures, causal identification)."),
]
EVIDENCE_TOPIC = "prejudice towards immigrants and other out-groups, attitudes towards immigration, and interventions that reduce prejudice"
EVIDENCE_MEASURES = "how prejudice, the attitude towards immigrants or the intervention is measured"
EVIDENCE_REL = ("3 = a central finding about prejudice or attitudes towards immigrants, or about an intervention that changes prejudice; "
                "0 = unrelated")
