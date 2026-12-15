"""Scope of the literature memory map: individual-level polarization and affect.
Claims C1 to C7 with their sections, queries and seeds are the scope of the first build (14 December 2026).
Added on 15 December 2026: claim C8 on the treatments and messages tested to reduce partisan animosity, with its section
(interventions), five queries and nine seed papers, because that part feeds idea generation for survey experiments.
Matches the Zeus example study affective_polarization."""
NAME = "polarization_affect"
TITLE = "individual-level polarization and affect"
DOMAIN = "individual-level polarization and affect"
PURPOSE = "Memory for a research harness that creates and grades proposals on citizens' polarization and political affect."

QUERIES = [
    "affective polarization measurement feeling thermometer", "affective polarization multiparty systems measure",
    "like-dislike scale party affect", "social distance partisan affective polarization", "negative partisanship out-party dislike",
    "partisan identity strength affective polarization", "partisan sorting social identity polarization",
    "ideological polarization mass public individual level", "issue polarization citizens attitudes extremity",
    "perceived polarization misperception out-party", "false polarization meta-perceptions partisans",
    "correcting misperceptions reduces partisan animosity", "political emotions anger anxiety enthusiasm",
    "affective intelligence theory emotions politics", "anger partisan hostility", "emotions vote choice survey",
    "affective polarization survey question wording measurement", "expressive responding partisan survey",
    "feeling thermometer validity measurement", "affective polarization Europe comparative survey",
    "affective polarization panel study individual change", "affective polarization causal effect experiment",
    "affective polarization interpersonal relations social networks", "partisan discrimination everyday life trust game",
    "media exposure affective polarization individual", "affective polarization new democracies Latin America Eastern Europe",
    "populism affective polarization voters", "intergroup emotions partisans contempt hatred",
    "affective polarization democratic norms individual level", "depolarization interventions experiment partisan animosity",
    "megastudy treatments reduce partisan animosity", "cross-party conversation contact experiment partisan animosity",
    "common national identity priming reduces affective polarization", "correcting metaperceptions partisan violence experiment",
    "intervention reduce affective polarization durability experiment",
]
OA_QUERIES = [
    "affective polarization", "feeling thermometer", "partisan animosity", "perceived polarization", "political emotions anger",
    "partisan identity", "ideological polarization citizens", "affective polarization Europe",
]
SEEDS = [
    "Affect, Not Ideology: A Social Identity Perspective on Polarization",
    "The Origins and Consequences of Affective Polarization in the United States",
    "Affective polarization in multiparty systems",
    "'Fear and loathing across party lines' (also) in Europe: Affective polarisation in European party systems",
    "What Do We Measure When We Measure Affective Polarization?",
    "The Parties in Our Heads: Misperceptions about Party Composition and Their Consequences",
    "Expressive Partisanship: Campaign Involvement, Political Emotion, and Partisan Identity",
    "Does Affective Polarization Undermine Democratic Norms or Accountability? Maybe Not",
    "Election Night's Alright for Fighting: The Role of Emotions in Political Participation",
    "American Affective Polarization in Comparative Perspective", "Cross-Country Trends in Affective Polarization",
    "Uncivil Agreement: How Politics Became Our Identity", "Affective Intelligence and Political Judgment",
    "Fear and Loathing across Party Lines: New Evidence on Group Polarization",
    "The Tie That Divides: Cross-National Evidence of the Primacy of Partyism",
    "Fragmented foes: Affective polarization in the multiparty context of the Netherlands",
    "(Mis)perceptions of Partisan Polarization in the American Public",
    "Negative Partisanship: Why Americans Dislike Parties But Behave Like Rabid Partisans",
    "Partisan Hostility and American Democracy",
    "Megastudy testing 25 treatments to reduce antidemocratic attitudes and partisan animosity",
    "Interventions to reduce partisan animosity",
    "Interventions reducing affective polarization do not necessarily improve anti-democratic attitudes",
    "Americans, Not Partisans: Can Priming American National Identity Reduce Affective Polarization?",
    "Correcting inaccurate metaperceptions reduces Americans' support for partisan violence",
    "The promise and pitfalls of cross-partisan conversations for reducing affective polarization: Evidence from randomized experiments",
    "Exposure to opposing views on social media can increase political polarization",
    "(Mis)estimating Affective Polarization",
    "Our Common Bonds: Using What Americans Share to Help Bridge the Partisan Divide",
]
HOP = ["The Origins and Consequences of Affective Polarization in the United States", "Affective polarization in multiparty systems",
       "Fear and Loathing across Party Lines: New Evidence on Group Polarization", "What Do We Measure When We Measure Affective Polarization?"]

CLAIMS = {
    "C1": "Individual-level affective polarization is measured with party feeling thermometers or like-dislike scales, social distance, trait ratings and trust; these measures agree only moderately, and multiparty systems need spread- or distance-based indices over all parties rather than a two-party in-minus-out gap.",
    "C2": "Affective polarization at the individual level rests on partisan social identity (strength of identification, sorting of social identities) more than on issue disagreement; ideological extremity and issue positions explain only part of it.",
    "C3": "Individual-level ideological and issue polarization (extremity, constraint, distance between partisans) is a distinct quantity from affect; mass publics are less polarized on issues than they perceive themselves to be (false polarization, misperceived out-party composition), and correcting the misperceptions lowers animosity.",
    "C4": "Discrete political emotions at the individual level (anger, anxiety or fear, enthusiasm, hope) have distinct antecedents and consequences; anger in particular strengthens partisan loyalty and hostility toward the out-party.",
    "C5": "Survey measures of partisan affect and political emotion are sensitive to wording, scale format, question order and context, social desirability and expressive responding, so the measured distribution depends on the protocol.",
    "C6": "The link between individual-level affective polarization and democratic attitudes or behaviour (support for norm violations, accountability) is weaker and more conditional than often assumed.",
    "C7": "Individual-level affective and ideological polarization differ across countries and party systems (two-party and multiparty, established and new democracies); measures and drivers developed for the United States do not transfer directly.",
    "C8": "Treatments and messages tested to reduce affective polarization (correcting misperceptions and meta-perceptions about the out-party, cross-party contact and conversation, appeals to a common national identity, cues of warmth between party elites, perspective-taking) lower animosity modestly and for a short time, and lowering animosity does not by itself change anti-democratic attitudes or political behaviour.",
}
CLAIM_TITLES = {"C1": "Measurement", "C2": "Partisan identity and sorting", "C3": "Ideological and perceived polarization",
                "C4": "Political emotions", "C5": "Survey and wording effects", "C6": "Democratic consequences",
                "C7": "Countries and party systems", "C8": "Treatments tested and their effects"}
PROFILE = ("Individual-level (mass, respondent-level) polarization and affect: affective polarization (feeling thermometers, like-dislike, "
           "social distance, trait ratings), partisan social identity and sorting, ideological and issue polarization of citizens, "
           "perceived and false polarization, political emotions (anger, anxiety, enthusiasm), survey measurement of partisan affect, "
           "causes and consequences of affective polarization for democratic attitudes and behaviour, and comparative evidence across "
           "countries and party systems; and the treatments and messages tested to reduce partisan animosity, with what they did.")
SECTIONS = ["measurement", "identity_sorting", "ideological_perceived", "emotions", "survey_effects", "democratic_consequences",
            "comparative", "interventions"]
CORE = (r"polariz|polaris|partisan|affect|emotion|anger|anxiet|fear|enthusias|thermometer|animosit|out-?party|in-?group|out-?group|"
                  r"identit|ideolog|sorting|survey|respondent|social distance")

EXTRA_DOIS = sorted({"10.1093/poq/nfs038", "10.1146/annurev-polisci-051117-073034", "10.1016/j.electstud.2020.102199",
                     "10.1111/1475-6765.12351", "10.1093/poq/nfz003", "10.1086/697253"})      # classic works; the rows of the earlier maps and the harvest papers come from reused_rows.json / harvest_hits.json

SCREEN_SYS = "You screen papers for a literature review in political science and survey methodology. Use ONLY the title and abstract given. Output only a JSON list."
RELEVANCE_LINE = "relevance 3 = directly about one of our claims (measurement of individual-level affective polarization, partisan identity and sorting, citizens' ideological or perceived polarization, political emotions, survey effects on partisan affect, consequences for democratic attitudes and behaviour, comparative evidence across countries, treatments and messages tested to reduce partisan animosity and what they did); 2 = closely related (other individual-level polarization or affect findings, intergroup attitudes, survey measurement of political attitudes); 1 = tangential (elite or system-level polarization only); 0 = unrelated."
FT_SYS = "You extract findings from a political science paper's full text. Use ONLY the text given. Output only a JSON list."
SYN_SYS = "You write a literature brief for the author of a political science article. Plain, very simple words. Use ONLY the entries given."
SYNTH_INTRO = ("This brief is the narrative part of a literature memory map on individual-level polarization and affect (citizens' "
               "feelings toward parties and partisans, their ideological and issue positions, perceived polarization, political emotions). A "
               "research harness will use the map to create new research proposals and to grade proposals, so the brief must say what is "
               "established, what is contested, and what is open.")
SYNTH_SECTIONS = [
    ("Measurement", "How individual-level affective polarization, ideological or issue polarization and political emotions are measured "
                    "(thermometers, like-dislike, social distance, trait ratings, trust, spread and distance indices, emotion batteries), and "
                    "how well the measures agree."),
    ("What drives it in individuals", "Partisan identity, sorting, ideology and issues, perceptions and misperceptions, emotions."),
    ("Political emotions", "Anger, anxiety or fear, enthusiasm, hope, disgust, contempt: antecedents and consequences."),
    ("Measurement sensitivity", "Wording, scale format, order and context, survey mode, social desirability, expressive responding: findings "
                                "that the measured level moves with the instrument. Name the feature."),
    ("Consequences for democratic attitudes and behaviour", "Norm erosion, accountability, tolerance, trust, participation, everyday "
                                                            "discrimination; including null and conditional findings."),
    ("Comparative evidence", "Levels, structure and drivers across countries and party systems (two-party and multiparty, Europe, new democracies)."),
    ("Treatments tested and what they did", "Every treatment or message tested to reduce partisan animosity or affective polarization, with "
                                            "its effect: size, how long it lasted, effects on democratic attitudes and behaviour, null results and backfire."),
    ("Contradictions and open questions", "Entries whose findings go against a claim, with what exactly differs; and the questions the "
                                          "entries leave open that new research could answer (designs, populations, measures, causal identification)."),
]
EVIDENCE_TOPIC = "individual-level (citizen) polarization and political affect"
EVIDENCE_MEASURES = "how polarization, affect or emotion is measured"
EVIDENCE_REL = "3 = a central finding about citizens' affective, ideological or perceived polarization or their political emotions; 0 = unrelated"
