# Neighbour abstracts — idea order: by_novelty

EMBEDDER=gte-base-en-v1.5:cpu:st6.3.0

Full arXiv abstracts for every article listed in `idea_neighbors_by_novelty.csv` (170 rows: 17 ideas x 2 lists x top 5; 81 distinct papers). Pulled OFFLINE from the local reference metadata (`index/ref_meta.jsonl` of the bluuebunny gte-base-en-v1.5 arXiv embedding set — the same corpus the neighbours were retrieved from); no network, no model. Same order as the neighbours file; a paper can appear under several ideas.

## T10 — Where Politics Comes From

identified mechanism `attribution_reframing` (canonical_v2.1)

### combination evidence (score = min corpus-z)

**1. 1907.13471** [arxiv](https://arxiv.org/abs/1907.13471) — The Effect of Social Information in the Dictator Game with a Taking Option (score 4.475801)

> We experimentally study how redistribution choices are affected by positive
> and negative information regarding the behaviour of a previous participant in a
> dictator game with a taking option. We use the strategy method to identify
> behavioural "types", and thus distinguish "conformists" from
> "counter-conformists", and unconditional choosers. Unconditional choosers make
> up the greatest proportion of types (about 80%) while only about 20% of
> subjects condition their responses to social information. We find that both
> conformity and counter-conformity are driven by a desire to be seen as moral
> (the "symbolization" dimension of moral identity). The main difference is that,
> conformity is also driven by a sensitivity to what others think ("attention to
> social comparison"). Unconditional giving (about 30% of players) on the other
> hand is mainly driven by the centrality of moral identity to the self (the
> "internalization" dimension of moral identity). Social information thus seems
> to mainly affect those who care about being seen to be moral. The direction of
> effect however depends on how sensitive one is to what others think.

**2. 2103.14619** [arxiv](https://arxiv.org/abs/2103.14619) — Inequality, Identity, and Partisanship: How redistribution can stem the tide of mass polarization (score 4.375779)

> The form of political polarization where citizens develop strongly negative
> attitudes towards out-party policies and members has become increasingly
> prominent across many democracies. Economic hardship and social inequality, as
> well as inter-group and racial conflict, have been identified as important
> contributing factors to this phenomenon known as "affective polarization." Such
> partisan animosities are exacerbated when these interests and identities become
> aligned with existing party cleavages. In this paper we use a model of cultural
> evolution to study how these forces combine to generate and maintain affective
> political polarization. We show that economic events can drive both affective
> polarization and sorting of group identities along party lines, which in turn
> can magnify the effects of underlying inequality between those groups. But on a
> more optimistic note, we show that sufficiently high levels of wealth
> redistribution through the provision of public goods can counteract this
> feedback and limit the rise of polarization. We test some of our key
> theoretical predictions using survey data on inter-group polarization, sorting
> of racial groups and affective polarization in the United States over the past
> 50 years.

**3. 2012.10838** [arxiv](https://arxiv.org/abs/2012.10838) — Modeling confirmation bias and peer pressure in opinion dynamics (score 4.329367)

> Confirmation bias and peer pressure both have substantial impacts on the
> formation of collective decisions. Nevertheless, few attempts have been made to
> study how the interplay between these two mechanisms affects public opinion
> evolution. Here we propose an agent-based model of opinion dynamics which
> incorporates the conjugate effect of confirmation bias (characterized by the
> population identity scope and individual stubbornness) and peer pressure
> (described by a susceptibility threshold). We show that the number of opinion
> fragments first increases and then decreases to one as population identity
> scope becomes larger in a homogeneous population. Further, in heterogeneous
> situations, we find that even a small fraction of impressionable individuals
> who are sensitive to peer pressure could help eliminate public polarization
> when population identity scope is relatively large. Intriguingly, we highlight
> the emergence of 'impressionable moderates' who are easily influenced, hold
> wavering opinions, and are of vital significance in competitive campaigns.

**4. 2002.12464** [arxiv](https://arxiv.org/abs/2002.12464) — "Do the Right Thing" for Whom? An Experiment on Ingroup Favouritism, Group Assorting and Moral Suasion (score 4.259541)

> In this paper we investigate the effect of moral suasion on ingroup
> favouritism. We report a well-powered, pre-registered, two-stage 2x2
> mixed-design experiment. In the first stage, groups are formed on the basis of
> how participants answer to a set of questions, concerning non-morally relevant
> issues in one treatment (assorting on non-moral preferences), and morally
> relevant issues in another treatment (assorting on moral preferences). In the
> second stage, participants choose how to split a given amount of money between
> participants of their own group and participants of the other group, first in
> the baseline setting and then in a setting where they are told to do what they
> believe to be morally right (moral suasion). Our main results are: (i) in the
> baseline, participants tend to favour their own group to a greater extent when
> groups are assorted according to moral preferences, compared to when they are
> assorted according to non-moral preferences; (ii) the net effect of moral
> suasion is to decrease ingroup favouritism, but there is also a non-negligible
> proportion of participants for whom moral suasion increases ingroup
> favouritism; (iii) the effect of moral suasion is substantially stable across
> group assorting and four pre-registered individual characteristics (gender,
> political orientation, religiosity, pro-life vs pro-choice ethical
> convictions).

**5. 1304.0965** [arxiv](https://arxiv.org/abs/1304.0965) — The effect of quenched disorder in neutral theories (score 4.205917)

> We study systems with two symmetric absorbing states, such as the voter model
> and variations of it, which have been broadly used as minimal neutral models in
> genetics, population ecology, sociology, etc. We analyze the effects of a key
> ingredient ineluctably present in most real applications: random-field-like
> quenched disorder. In accord with simulations and previous findings,
> coexistence between the two competing states/opinions turns out to be strongly
> favored by disorder in the standard voter model; actually, a disorder-induced
> phase transition is generated for any finite system size in the presence of an
> arbitrary small spontaneous-inversion rate (preventing absorbing states from
> being stable). For non-linear versions of the voter model a general theory (by
> AlHammal et al.) explains that the spontaneous breaking of the up/down symmetry
> and an absorbing state phase transition can occur either together or
> separately, giving raise to two different scenarios. Here, we show that he
> presence of quenched disorder in non-linear voter models does not allow the
> separation of the up-down (Ising-like) symmetry breaking from the
> active-to-absorbing phase transition in low-dimensional systems: both phenomena
> can occur only simultaneously, as a consequence of the well-known Imry-Ma
> argument generalized to these non-equilibrium problems. When the two phenomena
> occur at unison, resulting into a genuinely non-equilibrium ("Generalized
> Voter") transition, the Imry-Ma argument is violated and the symmetry can be
> spontaneously broken even in low dimensions.

### semantic nearest (score = raw cosine)

**1. 2310.09618** [arxiv](https://arxiv.org/abs/2310.09618) — Moral consensus and divergence in partisan language use (score 0.605904)

> Polarization has increased substantially in political discourse, contributing
> to a widening partisan divide. In this paper, we analyzed large-scale,
> real-world language use in Reddit communities (294,476,146 comments) and in
> news outlets (6,749,781 articles) to uncover psychological dimensions along
> which partisan language is divided. Using word embedding models that captured
> semantic associations based on co-occurrences of words in vast textual corpora,
> we identified patterns of affective polarization present in natural political
> discourse. We then probed the semantic associations of words related to seven
> political topics (e.g., abortion, immigration) along the dimensions of morality
> (moral-to-immoral), threat (threatening-to-safe), and valence
> (pleasant-to-unpleasant). Across both Reddit communities and news outlets, we
> identified a small but systematic divergence in the moral associations of words
> between text sources with different partisan leanings. Moral associations of
> words were highly correlated between conservative and liberal text sources
> (average $\rho$ = 0.96), but the differences remained reliable to enable us to
> distinguish text sources along partisan lines with above 85% classification
> accuracy. These findings underscore that despite a shared moral understanding
> across the political spectrum, there are consistent differences that shape
> partisan language and potentially exacerbate political polarization. Our
> results, drawn from both informal interactions on social media and curated
> narratives in news outlets, indicate that these trends are widespread.
> Leveraging advanced computational techniques, this research offers a fresh
> perspective that complements traditional methods in political attitudes.

**2. 2311.06096** [arxiv](https://arxiv.org/abs/2311.06096) — Charting multidimensional ideological polarization across demographic groups in the United States (score 0.596620)

> The causes for the rise in affective polarization are debated, primarily
> revolving around ideological polarization and partisan sorting hypotheses. The
> former indicates divergent ideological beliefs on key issues as the main fuel
> for the increasing political divide. The latter, instead, proposes that the
> alignment of social identity with partisan affiliation intensifies partisan
> rift. We present a novel methodology using data from the American National
> Election Studies (ANES) to discern the contributions of both ideological
> polarization and partisan sorting to affective polarization. We quantify
> multidimensional polarization by embedding ANES respondents to a variety of
> political, social, and economic topics into a two-dimensional ideological
> space. We identify several demographic attributes (Race, Gender, Age,
> Affluence, and Education) of the ANES respondents to measure their alignment
> with partisan affiliation. Our results show that income and especially racial
> groups are strongly sorted into parties, while education is orthogonal to
> partisanship. By analyzing the trajectories of political and demographic groups
> across time, we observe an increasing partisan divide, due to both parties
> moving away from the center at different rates. Opinions within groups become
> increasingly heterogeneous in the last decade, with a share of Democratic
> voters moving to a novel region of the ideological space. We conclude that the
> observed growth in partisan divide is due to a combination of partisan sorting
> and increasing ideological polarization, mainly occurring after 2010.

**3. 2010.15669** [arxiv](https://arxiv.org/abs/2010.15669) — Using Twitter to Analyze Political Polarization During National Crises (score 0.564425)

> Democrats and Republicans have seemed to grow apart in the past three
> decades. Since the United States as we know it today is undeniably bipartisan,
> this phenomenon would not appear as a surprise to most. However, there are
> triggers which can cause spikes in disagreements between Democrats and
> Republicans at a higher rate than how the two parties have been growing apart
> gradually over time. This study has analyzed the idea that national events
> which generally are detrimental to all individuals can be one of those
> triggers. By testing polarization before and after three events (Hurricane
> Sandy [2012], N. Korea Missile Test Surge [2019], COVID-19 [2020]) using
> Twitter data, we show that a measurable spike in polarization occurs between
> the Democrat and Republican party. In order to measure polarization, sentiments
> of Twitter users aligned to the Democrat and Republican parties are compared on
> identical entities (events, people, locations, etc.). Using hundreds of
> thousands of data samples, a 2.8% increase in polarization was measured during
> times of crisis compared to times where no crises were occurring. Regardless of
> the reasoning that the gap between political parties can increase so much
> during times of suffering and stress, it is definitely alarming to see that
> among other aspects of life, the partisan gap worsens during detrimental
> national events.

**4. 1409.7254** [arxiv](https://arxiv.org/abs/1409.7254) — Partisan Sharing: Facebook Evidence and Societal Consequences (score 0.562309)

> The hypothesis of selective exposure assumes that people seek out information
> that supports their views and eschew information that conflicts with their
> beliefs, and that has negative consequences on our society. Few researchers
> have recently found counter evidence of selective exposure in social media:
> users are exposed to politically diverse articles. No work has looked at what
> happens after exposure, particularly how individuals react to such exposure,
> though. Users might well be exposed to diverse articles but share only the
> partisan ones. To test this, we study partisan sharing on Facebook: the
> tendency for users to predominantly share like-minded news articles and avoid
> conflicting ones. We verified four main hypotheses. That is, whether partisan
> sharing: 1) exists at all; 2) changes across individuals (e.g., depending on
> their interest in politics); 3) changes over time (e.g., around elections); and
> 4) changes depending on perceived importance of topics. We indeed find strong
> evidence for partisan sharing. To test whether it has any consequence in the
> real world, we built a web application for BBC viewers of a popular political
> program, resulting in a controlled experiment involving more than 70
> individuals. Based on what they share and on survey data, we find that partisan
> sharing has negative consequences: distorted perception of reality. However, we
> do also find positive aspects of partisan sharing: it is associated with people
> who are more knowledgeable about politics and engage more with it as they are
> more likely to vote in the general elections.

**5. 2108.05943** [arxiv](https://arxiv.org/abs/2108.05943) — Partisan affect and political outsiders (score 0.560623)

> We examine the effects of introducing a political outsider to the nomination
> process leading to an election. To this end, we develop a sequential game where
> politicians -- insiders and outsiders -- make a platform offer to a party, and
> parties in turn decide which offer to accept; this process conforms the voting
> ballot. Embedded in the evaluation of a party-candidate match is partisan
> affect, a variable comprising the attitudes of voters towards the party.
> Partisan affect may bias the electorate's appraisal of a match in a positive or
> negative way. We characterize the conditions that lead to the nomination of an
> outsider and determine whether her introduction as a potential candidate has
> any effect on the winning policy and on the welfare of voters. We find that the
> victory of an outsider generally leads to policy polarization, and that
> partisan affect has a more significant effect on welfare than ideology
> extremism.

## T05 — Closer on the Issues Than You Think

identified mechanism `cross_cutting_exposure` (canonical_v2.1)

### combination evidence (score = min corpus-z)

**1. 1708.03917** [arxiv](https://arxiv.org/abs/1708.03917) — About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes (score 5.101752)

> Polarization between groups is a major topic of contemporary societal debate
> as well as of research into intergroup relations. Formal modelers of opinion
> dynamics try to explain how intergroup polarization can arise from simple first
> principles of interactions within and between groups. Models have been proposed
> in which intergroup attitudes affect social influence in the form of homophily
> or xenophobia, elaborated as fixed tendencies of individuals to interact more
> with in-group members, be more open to influence from in-group members and
> perhaps even distance oneself from attitudes of outgroup members. While these
> models can generate polarization between groups, their underlying assumptions
> curiously neglect a central insight from research on intergroup attitudes.
> Intergroup attitudes are themselves subject to social influence in interactions
> with both in- and outgroup members. I extend an existing model of opinion
> formation with intergroup attitudes, by adding this feedback-effect. I show how
> this changes model predictions about the process and the conditions of
> polarization between groups. In particular, it is demonstrated how the model
> implies that intergroup polarization can become less likely if intergroup
> attitudes change under social influence; and how more complex patterns of
> intergroup relations emerge. Especially, a renegade minority (outgroup-lovers)
> can have a key role in avoiding mutually negative intergroup relations and even
> elicit attitude reversal, resulting in a majority of individuals developing a
> negative attitude towards their in-group and a positive one of the outgroup.
> Interpretations of these theoretical results and directions for future research
> are further discussed.

**2. 1407.5521** [arxiv](https://arxiv.org/abs/1407.5521) — Spreading of intolerance under economic stress: results from a model with reputation (score 4.944269)

> When a population is engaged in successive prisoner's dilemmas, indirect
> reciprocity through reputation fosters cooperation through the emergence of
> moral and action rules. A simplified model has recently been proposed where
> individuals choose between helping or not others, and are judged good or bad
> for it by the rest of the population. The reputation so acquired will condition
> future actions. In this model, eight strategies (referred to as 'leading
> eight') enforce a high level of cooperation, generate high payoffs and are
> therefore resistant to invasions by other strategies. Here we show that, by
> assigning each individual one out of two labels that peers can distinguish
> (e.g., political ideas, religion, skin colour...) and allowing moral and action
> rules to depend on the label, intolerant behaviours can emerge within
> minorities under sufficient economic stress. We analyse the sets of conditions
> where this can happen and also discuss the circumstances under which tolerance
> can be restored. Our results agree with empirical observations that correlate
> intolerance and economic stress, and predict a correlation between the degree
> of tolerance of a population and its composition and ethical stance.

**3. 1805.10109** [arxiv](https://arxiv.org/abs/1805.10109) — Resisting hostility generated by terror: An agent-based study (score 4.694793)

> We aim to study through an agent-based model the cultural conditions leading
> to a decrease or an increase of discrimination between groups after a major
> cultural threat such as a terrorist attack. We propose an agent-based model of
> cultural dynamics inspired from the social psychological theories. An agent has
> a cultural identity comprised of the most acceptable positions about each of
> the different cultural worldviews corresponding to the main cultural groups of
> the considered society and a margin of acceptance around each of these most
> acceptable positions. An agent forms an attitude about another agent depending
> on the similarity between their cultural identities. When a terrorist attack is
> perpetrated in the name of an extreme cultural identity, the negatively
> perceived agents from this extreme cultural identity modify their margins of
> acceptance in order to differentiate themselves more from the threatening
> cultural identity. We generated a set of populations with cultural identities
> compatible with data given by a survey on groups' attitudes among a large
> sample representative of the population of France; we then simulated the
> reaction of these agents facing a threat. For most populations, the average
> attitude toward agents with the same preferred worldview as the terrorists
> becomes more negative; however, when the population shows some cultural
> properties, we noticed the opposite effect as the average attitude of the
> population becomes less negative. This particular context requires that the
> agents sharing the same preferred worldview with the terrorists strongly
> differentiate themselves from the terrorists' extreme cultural identity and
> that the other agents be aware of these changes.

**4. 2206.13652** [arxiv](https://arxiv.org/abs/2206.13652) — Reducing Polarization on Abortion, Guns and Immigration: An Experimental Study (score 4.684428)

> We study individuals' willingness to engage with others who hold opposite
> views on polarizing policies. A representative sample of 2,507 Americans are
> given the opportunity to listen to recordings of fellow countrymen and women
> expressing their views on immigration, abortion laws and gun ownership laws. We
> find that most Americans (more than two-thirds) are willing to listen to a view
> opposite to theirs, and a fraction (ten percent) reports changing their views
> as a result. We also test whether emphasizing having common grounds with those
> who think differently helps bridging views. We identify principles the vast
> majority of people agree upon: (1) a set of fundamental human rights, and (2) a
> set of simple behavioral etiquette rules. A random subsample of people are made
> explicitly aware they share common views, either on human rights (one-third of
> the sample) or etiquette rules (another one-third of the sample), before they
> have the opportunity to listen to different views. We find that the treatments
> induce people to adjust their views towards the center on abortion and
> immigration, relative to a control group, thus reducing polarization.

**5. 1612.04369** [arxiv](https://arxiv.org/abs/1612.04369) — Dynamics of two-group conflicts: A statistical physics model (score 4.657609)

> We propose a "social physics" model for two-group conflict. We consider two
> disputing groups. Each individual i in each of the two groups has a preference
> si regarding the way in which the conflict should be resolved. The individual
> preferences span a range between +M (prone to protracted conflict) and --M
> (prone to settle the conflict). The noise in this system is quantified by a
> "social temperature." Individuals interact within their group and with
> individuals of the other group. A pair of individuals (i, j) within a group
> contributes-si * sj to the energy. The inter-group energy of individual i is
> taken to be proportional to the product between si and the mean value of the
> preferences from the other group's members. We consider an equivalent-neighbor
> Renyi-Erdos network where everyone interacts with everyone. We present some
> examples of conflicts that may be described with this model.
>   PACS numbers: 89.65.-s Social and economic system, 89.75.-k Complex systems,
> 05.90.+m Other topics in statistical physics, thermodynamics, and nonlinear
> dynamical systems

### semantic nearest (score = raw cosine)

**1. 2311.06096** [arxiv](https://arxiv.org/abs/2311.06096) — Charting multidimensional ideological polarization across demographic groups in the United States (score 0.624096)

> The causes for the rise in affective polarization are debated, primarily
> revolving around ideological polarization and partisan sorting hypotheses. The
> former indicates divergent ideological beliefs on key issues as the main fuel
> for the increasing political divide. The latter, instead, proposes that the
> alignment of social identity with partisan affiliation intensifies partisan
> rift. We present a novel methodology using data from the American National
> Election Studies (ANES) to discern the contributions of both ideological
> polarization and partisan sorting to affective polarization. We quantify
> multidimensional polarization by embedding ANES respondents to a variety of
> political, social, and economic topics into a two-dimensional ideological
> space. We identify several demographic attributes (Race, Gender, Age,
> Affluence, and Education) of the ANES respondents to measure their alignment
> with partisan affiliation. Our results show that income and especially racial
> groups are strongly sorted into parties, while education is orthogonal to
> partisanship. By analyzing the trajectories of political and demographic groups
> across time, we observe an increasing partisan divide, due to both parties
> moving away from the center at different rates. Opinions within groups become
> increasingly heterogeneous in the last decade, with a share of Democratic
> voters moving to a novel region of the ideological space. We conclude that the
> observed growth in partisan divide is due to a combination of partisan sorting
> and increasing ideological polarization, mainly occurring after 2010.

**2. 2310.09618** [arxiv](https://arxiv.org/abs/2310.09618) — Moral consensus and divergence in partisan language use (score 0.618885)

> Polarization has increased substantially in political discourse, contributing
> to a widening partisan divide. In this paper, we analyzed large-scale,
> real-world language use in Reddit communities (294,476,146 comments) and in
> news outlets (6,749,781 articles) to uncover psychological dimensions along
> which partisan language is divided. Using word embedding models that captured
> semantic associations based on co-occurrences of words in vast textual corpora,
> we identified patterns of affective polarization present in natural political
> discourse. We then probed the semantic associations of words related to seven
> political topics (e.g., abortion, immigration) along the dimensions of morality
> (moral-to-immoral), threat (threatening-to-safe), and valence
> (pleasant-to-unpleasant). Across both Reddit communities and news outlets, we
> identified a small but systematic divergence in the moral associations of words
> between text sources with different partisan leanings. Moral associations of
> words were highly correlated between conservative and liberal text sources
> (average $\rho$ = 0.96), but the differences remained reliable to enable us to
> distinguish text sources along partisan lines with above 85% classification
> accuracy. These findings underscore that despite a shared moral understanding
> across the political spectrum, there are consistent differences that shape
> partisan language and potentially exacerbate political polarization. Our
> results, drawn from both informal interactions on social media and curated
> narratives in news outlets, indicate that these trends are widespread.
> Leveraging advanced computational techniques, this research offers a fresh
> perspective that complements traditional methods in political attitudes.

**3. 2010.15669** [arxiv](https://arxiv.org/abs/2010.15669) — Using Twitter to Analyze Political Polarization During National Crises (score 0.610094)

> Democrats and Republicans have seemed to grow apart in the past three
> decades. Since the United States as we know it today is undeniably bipartisan,
> this phenomenon would not appear as a surprise to most. However, there are
> triggers which can cause spikes in disagreements between Democrats and
> Republicans at a higher rate than how the two parties have been growing apart
> gradually over time. This study has analyzed the idea that national events
> which generally are detrimental to all individuals can be one of those
> triggers. By testing polarization before and after three events (Hurricane
> Sandy [2012], N. Korea Missile Test Surge [2019], COVID-19 [2020]) using
> Twitter data, we show that a measurable spike in polarization occurs between
> the Democrat and Republican party. In order to measure polarization, sentiments
> of Twitter users aligned to the Democrat and Republican parties are compared on
> identical entities (events, people, locations, etc.). Using hundreds of
> thousands of data samples, a 2.8% increase in polarization was measured during
> times of crisis compared to times where no crises were occurring. Regardless of
> the reasoning that the gap between political parties can increase so much
> during times of suffering and stress, it is definitely alarming to see that
> among other aspects of life, the partisan gap worsens during detrimental
> national events.

**4. 1409.7254** [arxiv](https://arxiv.org/abs/1409.7254) — Partisan Sharing: Facebook Evidence and Societal Consequences (score 0.609514)

> The hypothesis of selective exposure assumes that people seek out information
> that supports their views and eschew information that conflicts with their
> beliefs, and that has negative consequences on our society. Few researchers
> have recently found counter evidence of selective exposure in social media:
> users are exposed to politically diverse articles. No work has looked at what
> happens after exposure, particularly how individuals react to such exposure,
> though. Users might well be exposed to diverse articles but share only the
> partisan ones. To test this, we study partisan sharing on Facebook: the
> tendency for users to predominantly share like-minded news articles and avoid
> conflicting ones. We verified four main hypotheses. That is, whether partisan
> sharing: 1) exists at all; 2) changes across individuals (e.g., depending on
> their interest in politics); 3) changes over time (e.g., around elections); and
> 4) changes depending on perceived importance of topics. We indeed find strong
> evidence for partisan sharing. To test whether it has any consequence in the
> real world, we built a web application for BBC viewers of a popular political
> program, resulting in a controlled experiment involving more than 70
> individuals. Based on what they share and on survey data, we find that partisan
> sharing has negative consequences: distorted perception of reality. However, we
> do also find positive aspects of partisan sharing: it is associated with people
> who are more knowledgeable about politics and engage more with it as they are
> more likely to vote in the general elections.

**5. 2304.12559** [arxiv](https://arxiv.org/abs/2304.12559) — Attraction by pairwise coherence explains the emergence of ideological sorting (score 0.592111)

> Political polarization has become a growing concern in democratic societies,
> as it drives tribal alignments and erodes civic deliberation among citizens.
> Given its prevalence across different countries, previous research has sought
> to understand the conditions under which people tend to endorse extreme
> opinions. However, in polarized contexts, citizens not only adopt more extreme
> views but also become correlated across issues which are, a priori, seemingly
> unrelated. This phenomenon, known as 'ideological sorting', has been receiving
> greater attention in recent years but the micro-level mechanisms underlying its
> emergence remain poorly understood. Here, we study the conditions under which a
> social dynamic system is expected to become ideologically sorted as a function
> of the mechanisms of interaction between its individuals. To this end, we
> developed and analyzed a multidimensional agent-based model that incorporates
> two mechanisms: homophily (where people tend to interact with those holding
> similar opinions) and pairwise-coherence favoritism (where people tend to
> interact with ingroups holding politically coherent opinions). We numerically
> integrated the model's master equations that perfectly describe the system's
> dynamics and found that ideological sorting only emerges in models that include
> pairwise-coherence favoritism. We then compared the model's outcomes with
> empirical data proceeding from 24,035 opinions across 67 topics, and found that
> pairwise-coherence favoritism is significantly present in datasets that measure
> political attitudes, but absent across topics not considered related to
> politics. Overall, this work combines theoretical approaches from system
> dynamics with model-based analyses of empirical data to uncover a potential
> mechanism underlying the pervasiveness of ideological sorting.

## T06 — One Country First

identified mechanism `cross_cutting_exposure` (canonical_v2.1)

### combination evidence (score = min corpus-z)

**1. 1708.03917** [arxiv](https://arxiv.org/abs/1708.03917) — About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes (score 5.101752)

> Polarization between groups is a major topic of contemporary societal debate
> as well as of research into intergroup relations. Formal modelers of opinion
> dynamics try to explain how intergroup polarization can arise from simple first
> principles of interactions within and between groups. Models have been proposed
> in which intergroup attitudes affect social influence in the form of homophily
> or xenophobia, elaborated as fixed tendencies of individuals to interact more
> with in-group members, be more open to influence from in-group members and
> perhaps even distance oneself from attitudes of outgroup members. While these
> models can generate polarization between groups, their underlying assumptions
> curiously neglect a central insight from research on intergroup attitudes.
> Intergroup attitudes are themselves subject to social influence in interactions
> with both in- and outgroup members. I extend an existing model of opinion
> formation with intergroup attitudes, by adding this feedback-effect. I show how
> this changes model predictions about the process and the conditions of
> polarization between groups. In particular, it is demonstrated how the model
> implies that intergroup polarization can become less likely if intergroup
> attitudes change under social influence; and how more complex patterns of
> intergroup relations emerge. Especially, a renegade minority (outgroup-lovers)
> can have a key role in avoiding mutually negative intergroup relations and even
> elicit attitude reversal, resulting in a majority of individuals developing a
> negative attitude towards their in-group and a positive one of the outgroup.
> Interpretations of these theoretical results and directions for future research
> are further discussed.

**2. 1407.5521** [arxiv](https://arxiv.org/abs/1407.5521) — Spreading of intolerance under economic stress: results from a model with reputation (score 4.944269)

> When a population is engaged in successive prisoner's dilemmas, indirect
> reciprocity through reputation fosters cooperation through the emergence of
> moral and action rules. A simplified model has recently been proposed where
> individuals choose between helping or not others, and are judged good or bad
> for it by the rest of the population. The reputation so acquired will condition
> future actions. In this model, eight strategies (referred to as 'leading
> eight') enforce a high level of cooperation, generate high payoffs and are
> therefore resistant to invasions by other strategies. Here we show that, by
> assigning each individual one out of two labels that peers can distinguish
> (e.g., political ideas, religion, skin colour...) and allowing moral and action
> rules to depend on the label, intolerant behaviours can emerge within
> minorities under sufficient economic stress. We analyse the sets of conditions
> where this can happen and also discuss the circumstances under which tolerance
> can be restored. Our results agree with empirical observations that correlate
> intolerance and economic stress, and predict a correlation between the degree
> of tolerance of a population and its composition and ethical stance.

**3. 1805.10109** [arxiv](https://arxiv.org/abs/1805.10109) — Resisting hostility generated by terror: An agent-based study (score 4.694793)

> We aim to study through an agent-based model the cultural conditions leading
> to a decrease or an increase of discrimination between groups after a major
> cultural threat such as a terrorist attack. We propose an agent-based model of
> cultural dynamics inspired from the social psychological theories. An agent has
> a cultural identity comprised of the most acceptable positions about each of
> the different cultural worldviews corresponding to the main cultural groups of
> the considered society and a margin of acceptance around each of these most
> acceptable positions. An agent forms an attitude about another agent depending
> on the similarity between their cultural identities. When a terrorist attack is
> perpetrated in the name of an extreme cultural identity, the negatively
> perceived agents from this extreme cultural identity modify their margins of
> acceptance in order to differentiate themselves more from the threatening
> cultural identity. We generated a set of populations with cultural identities
> compatible with data given by a survey on groups' attitudes among a large
> sample representative of the population of France; we then simulated the
> reaction of these agents facing a threat. For most populations, the average
> attitude toward agents with the same preferred worldview as the terrorists
> becomes more negative; however, when the population shows some cultural
> properties, we noticed the opposite effect as the average attitude of the
> population becomes less negative. This particular context requires that the
> agents sharing the same preferred worldview with the terrorists strongly
> differentiate themselves from the terrorists' extreme cultural identity and
> that the other agents be aware of these changes.

**4. 2206.13652** [arxiv](https://arxiv.org/abs/2206.13652) — Reducing Polarization on Abortion, Guns and Immigration: An Experimental Study (score 4.684428)

> We study individuals' willingness to engage with others who hold opposite
> views on polarizing policies. A representative sample of 2,507 Americans are
> given the opportunity to listen to recordings of fellow countrymen and women
> expressing their views on immigration, abortion laws and gun ownership laws. We
> find that most Americans (more than two-thirds) are willing to listen to a view
> opposite to theirs, and a fraction (ten percent) reports changing their views
> as a result. We also test whether emphasizing having common grounds with those
> who think differently helps bridging views. We identify principles the vast
> majority of people agree upon: (1) a set of fundamental human rights, and (2) a
> set of simple behavioral etiquette rules. A random subsample of people are made
> explicitly aware they share common views, either on human rights (one-third of
> the sample) or etiquette rules (another one-third of the sample), before they
> have the opportunity to listen to different views. We find that the treatments
> induce people to adjust their views towards the center on abortion and
> immigration, relative to a control group, thus reducing polarization.

**5. 1612.04369** [arxiv](https://arxiv.org/abs/1612.04369) — Dynamics of two-group conflicts: A statistical physics model (score 4.657609)

> We propose a "social physics" model for two-group conflict. We consider two
> disputing groups. Each individual i in each of the two groups has a preference
> si regarding the way in which the conflict should be resolved. The individual
> preferences span a range between +M (prone to protracted conflict) and --M
> (prone to settle the conflict). The noise in this system is quantified by a
> "social temperature." Individuals interact within their group and with
> individuals of the other group. A pair of individuals (i, j) within a group
> contributes-si * sj to the energy. The inter-group energy of individual i is
> taken to be proportional to the product between si and the mean value of the
> preferences from the other group's members. We consider an equivalent-neighbor
> Renyi-Erdos network where everyone interacts with everyone. We present some
> examples of conflicts that may be described with this model.
>   PACS numbers: 89.65.-s Social and economic system, 89.75.-k Complex systems,
> 05.90.+m Other topics in statistical physics, thermodynamics, and nonlinear
> dynamical systems

### semantic nearest (score = raw cosine)

**1. 2404.02338** [arxiv](https://arxiv.org/abs/2404.02338) — Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting (score 0.609035)

> Social sorting, the alignment of social identities, affiliations, and/or
> preferences with partisan groups, can increase in-party attachment and decrease
> out-party tolerance. We propose that self-presentation afforded by social media
> profiles fosters subjective social sorting by shaping perceptions of alignments
> between non-political and political identifiers. Unlike previous work, we
> evaluate social sorting of naturally occurring, public-facing identifiers in
> social media profiles selected using a bottom-up approach. Using a sample of 50
> million X users collected five times between 2016 and 2018, we identify users
> who define themselves politically and generate networks representing
> simultaneous co-occurrence of identifiers in profiles. We then systematically
> measure the alignment of non-political identifiers along political dimensions,
> revealing alignments that reinforce existing associations, reveal unexpected
> relationships, and reflect online and offline events. We find that while most
> identifiers bridge political divides, social sorting of identifiers along
> political lines is occurring to some degree in X profiles. Our results have
> implications for understanding the role of social media in facilitating (the
> perception of) polarization and polarization mitigation strategies such as
> bridging interventions and algorithms.

**2. 2311.06096** [arxiv](https://arxiv.org/abs/2311.06096) — Charting multidimensional ideological polarization across demographic groups in the United States (score 0.587063)

> The causes for the rise in affective polarization are debated, primarily
> revolving around ideological polarization and partisan sorting hypotheses. The
> former indicates divergent ideological beliefs on key issues as the main fuel
> for the increasing political divide. The latter, instead, proposes that the
> alignment of social identity with partisan affiliation intensifies partisan
> rift. We present a novel methodology using data from the American National
> Election Studies (ANES) to discern the contributions of both ideological
> polarization and partisan sorting to affective polarization. We quantify
> multidimensional polarization by embedding ANES respondents to a variety of
> political, social, and economic topics into a two-dimensional ideological
> space. We identify several demographic attributes (Race, Gender, Age,
> Affluence, and Education) of the ANES respondents to measure their alignment
> with partisan affiliation. Our results show that income and especially racial
> groups are strongly sorted into parties, while education is orthogonal to
> partisanship. By analyzing the trajectories of political and demographic groups
> across time, we observe an increasing partisan divide, due to both parties
> moving away from the center at different rates. Opinions within groups become
> increasingly heterogeneous in the last decade, with a share of Democratic
> voters moving to a novel region of the ideological space. We conclude that the
> observed growth in partisan divide is due to a combination of partisan sorting
> and increasing ideological polarization, mainly occurring after 2010.

**3. 1409.7254** [arxiv](https://arxiv.org/abs/1409.7254) — Partisan Sharing: Facebook Evidence and Societal Consequences (score 0.581823)

> The hypothesis of selective exposure assumes that people seek out information
> that supports their views and eschew information that conflicts with their
> beliefs, and that has negative consequences on our society. Few researchers
> have recently found counter evidence of selective exposure in social media:
> users are exposed to politically diverse articles. No work has looked at what
> happens after exposure, particularly how individuals react to such exposure,
> though. Users might well be exposed to diverse articles but share only the
> partisan ones. To test this, we study partisan sharing on Facebook: the
> tendency for users to predominantly share like-minded news articles and avoid
> conflicting ones. We verified four main hypotheses. That is, whether partisan
> sharing: 1) exists at all; 2) changes across individuals (e.g., depending on
> their interest in politics); 3) changes over time (e.g., around elections); and
> 4) changes depending on perceived importance of topics. We indeed find strong
> evidence for partisan sharing. To test whether it has any consequence in the
> real world, we built a web application for BBC viewers of a popular political
> program, resulting in a controlled experiment involving more than 70
> individuals. Based on what they share and on survey data, we find that partisan
> sharing has negative consequences: distorted perception of reality. However, we
> do also find positive aspects of partisan sharing: it is associated with people
> who are more knowledgeable about politics and engage more with it as they are
> more likely to vote in the general elections.

**4. 2310.09618** [arxiv](https://arxiv.org/abs/2310.09618) — Moral consensus and divergence in partisan language use (score 0.581590)

> Polarization has increased substantially in political discourse, contributing
> to a widening partisan divide. In this paper, we analyzed large-scale,
> real-world language use in Reddit communities (294,476,146 comments) and in
> news outlets (6,749,781 articles) to uncover psychological dimensions along
> which partisan language is divided. Using word embedding models that captured
> semantic associations based on co-occurrences of words in vast textual corpora,
> we identified patterns of affective polarization present in natural political
> discourse. We then probed the semantic associations of words related to seven
> political topics (e.g., abortion, immigration) along the dimensions of morality
> (moral-to-immoral), threat (threatening-to-safe), and valence
> (pleasant-to-unpleasant). Across both Reddit communities and news outlets, we
> identified a small but systematic divergence in the moral associations of words
> between text sources with different partisan leanings. Moral associations of
> words were highly correlated between conservative and liberal text sources
> (average $\rho$ = 0.96), but the differences remained reliable to enable us to
> distinguish text sources along partisan lines with above 85% classification
> accuracy. These findings underscore that despite a shared moral understanding
> across the political spectrum, there are consistent differences that shape
> partisan language and potentially exacerbate political polarization. Our
> results, drawn from both informal interactions on social media and curated
> narratives in news outlets, indicate that these trends are widespread.
> Leveraging advanced computational techniques, this research offers a fresh
> perspective that complements traditional methods in political attitudes.

**5. 2108.06830** [arxiv](https://arxiv.org/abs/2108.06830) — 'Walking Into a Fire Hoping You Don't Catch': Strategies and Designs to Facilitate Cross-Partisan Online Discussions (score 0.571259)

> While cross-partisan conversations are central to a vibrant democracy, these
> are hard conversations to have, especially in the United States amidst
> unprecedented levels of partisan animosity. Such interactions often devolve
> into name-calling and personal attacks. We report on a qualitative study of 17
> US residents who have engaged with outpartisans on Reddit, to understand their
> expectations and the strategies they adopt in such interactions. We find that
> users have multiple, sometimes contradictory expectations of these
> conversations, ranging from deliberative discussions to entertainment and
> banter, which adds to the challenge of finding conversations they like. Through
> experience, users have refined multiple strategies to foster good
> cross-partisan engagement. Contrary to offline settings where knowing about the
> interlocutor can help manage disagreements, on Reddit, some users look to
> actively learn as little as possible about their outpartisan interlocutors for
> fear that such information may bias their interactions. Through design probes
> about hypothetical features intended to reduce partisan hostility, we find that
> users are actually open to knowing certain kinds of information about their
> interlocutors, such as non-political subreddits that they both participate in,
> and to having that information made visible to their interlocutors. However,
> making other information visible, such as the other subreddits that they
> participate in or previous comments they posted, though potentially humanizing,
> raises concerns around privacy and misuse of that information for personal
> attacks.

## T17 — What You Would Agree On Without Party Labels

identified mechanism `cross_cutting_exposure` (v2.1_identified_posthoc)

### combination evidence (score = min corpus-z)

**1. 1708.03917** [arxiv](https://arxiv.org/abs/1708.03917) — About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes (score 5.101752)

> Polarization between groups is a major topic of contemporary societal debate
> as well as of research into intergroup relations. Formal modelers of opinion
> dynamics try to explain how intergroup polarization can arise from simple first
> principles of interactions within and between groups. Models have been proposed
> in which intergroup attitudes affect social influence in the form of homophily
> or xenophobia, elaborated as fixed tendencies of individuals to interact more
> with in-group members, be more open to influence from in-group members and
> perhaps even distance oneself from attitudes of outgroup members. While these
> models can generate polarization between groups, their underlying assumptions
> curiously neglect a central insight from research on intergroup attitudes.
> Intergroup attitudes are themselves subject to social influence in interactions
> with both in- and outgroup members. I extend an existing model of opinion
> formation with intergroup attitudes, by adding this feedback-effect. I show how
> this changes model predictions about the process and the conditions of
> polarization between groups. In particular, it is demonstrated how the model
> implies that intergroup polarization can become less likely if intergroup
> attitudes change under social influence; and how more complex patterns of
> intergroup relations emerge. Especially, a renegade minority (outgroup-lovers)
> can have a key role in avoiding mutually negative intergroup relations and even
> elicit attitude reversal, resulting in a majority of individuals developing a
> negative attitude towards their in-group and a positive one of the outgroup.
> Interpretations of these theoretical results and directions for future research
> are further discussed.

**2. 1407.5521** [arxiv](https://arxiv.org/abs/1407.5521) — Spreading of intolerance under economic stress: results from a model with reputation (score 4.944269)

> When a population is engaged in successive prisoner's dilemmas, indirect
> reciprocity through reputation fosters cooperation through the emergence of
> moral and action rules. A simplified model has recently been proposed where
> individuals choose between helping or not others, and are judged good or bad
> for it by the rest of the population. The reputation so acquired will condition
> future actions. In this model, eight strategies (referred to as 'leading
> eight') enforce a high level of cooperation, generate high payoffs and are
> therefore resistant to invasions by other strategies. Here we show that, by
> assigning each individual one out of two labels that peers can distinguish
> (e.g., political ideas, religion, skin colour...) and allowing moral and action
> rules to depend on the label, intolerant behaviours can emerge within
> minorities under sufficient economic stress. We analyse the sets of conditions
> where this can happen and also discuss the circumstances under which tolerance
> can be restored. Our results agree with empirical observations that correlate
> intolerance and economic stress, and predict a correlation between the degree
> of tolerance of a population and its composition and ethical stance.

**3. 1805.10109** [arxiv](https://arxiv.org/abs/1805.10109) — Resisting hostility generated by terror: An agent-based study (score 4.694793)

> We aim to study through an agent-based model the cultural conditions leading
> to a decrease or an increase of discrimination between groups after a major
> cultural threat such as a terrorist attack. We propose an agent-based model of
> cultural dynamics inspired from the social psychological theories. An agent has
> a cultural identity comprised of the most acceptable positions about each of
> the different cultural worldviews corresponding to the main cultural groups of
> the considered society and a margin of acceptance around each of these most
> acceptable positions. An agent forms an attitude about another agent depending
> on the similarity between their cultural identities. When a terrorist attack is
> perpetrated in the name of an extreme cultural identity, the negatively
> perceived agents from this extreme cultural identity modify their margins of
> acceptance in order to differentiate themselves more from the threatening
> cultural identity. We generated a set of populations with cultural identities
> compatible with data given by a survey on groups' attitudes among a large
> sample representative of the population of France; we then simulated the
> reaction of these agents facing a threat. For most populations, the average
> attitude toward agents with the same preferred worldview as the terrorists
> becomes more negative; however, when the population shows some cultural
> properties, we noticed the opposite effect as the average attitude of the
> population becomes less negative. This particular context requires that the
> agents sharing the same preferred worldview with the terrorists strongly
> differentiate themselves from the terrorists' extreme cultural identity and
> that the other agents be aware of these changes.

**4. 2206.13652** [arxiv](https://arxiv.org/abs/2206.13652) — Reducing Polarization on Abortion, Guns and Immigration: An Experimental Study (score 4.684428)

> We study individuals' willingness to engage with others who hold opposite
> views on polarizing policies. A representative sample of 2,507 Americans are
> given the opportunity to listen to recordings of fellow countrymen and women
> expressing their views on immigration, abortion laws and gun ownership laws. We
> find that most Americans (more than two-thirds) are willing to listen to a view
> opposite to theirs, and a fraction (ten percent) reports changing their views
> as a result. We also test whether emphasizing having common grounds with those
> who think differently helps bridging views. We identify principles the vast
> majority of people agree upon: (1) a set of fundamental human rights, and (2) a
> set of simple behavioral etiquette rules. A random subsample of people are made
> explicitly aware they share common views, either on human rights (one-third of
> the sample) or etiquette rules (another one-third of the sample), before they
> have the opportunity to listen to different views. We find that the treatments
> induce people to adjust their views towards the center on abortion and
> immigration, relative to a control group, thus reducing polarization.

**5. 1612.04369** [arxiv](https://arxiv.org/abs/1612.04369) — Dynamics of two-group conflicts: A statistical physics model (score 4.657609)

> We propose a "social physics" model for two-group conflict. We consider two
> disputing groups. Each individual i in each of the two groups has a preference
> si regarding the way in which the conflict should be resolved. The individual
> preferences span a range between +M (prone to protracted conflict) and --M
> (prone to settle the conflict). The noise in this system is quantified by a
> "social temperature." Individuals interact within their group and with
> individuals of the other group. A pair of individuals (i, j) within a group
> contributes-si * sj to the energy. The inter-group energy of individual i is
> taken to be proportional to the product between si and the mean value of the
> preferences from the other group's members. We consider an equivalent-neighbor
> Renyi-Erdos network where everyone interacts with everyone. We present some
> examples of conflicts that may be described with this model.
>   PACS numbers: 89.65.-s Social and economic system, 89.75.-k Complex systems,
> 05.90.+m Other topics in statistical physics, thermodynamics, and nonlinear
> dynamical systems

### semantic nearest (score = raw cosine)

**1. 2404.02338** [arxiv](https://arxiv.org/abs/2404.02338) — Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting (score 0.648287)

> Social sorting, the alignment of social identities, affiliations, and/or
> preferences with partisan groups, can increase in-party attachment and decrease
> out-party tolerance. We propose that self-presentation afforded by social media
> profiles fosters subjective social sorting by shaping perceptions of alignments
> between non-political and political identifiers. Unlike previous work, we
> evaluate social sorting of naturally occurring, public-facing identifiers in
> social media profiles selected using a bottom-up approach. Using a sample of 50
> million X users collected five times between 2016 and 2018, we identify users
> who define themselves politically and generate networks representing
> simultaneous co-occurrence of identifiers in profiles. We then systematically
> measure the alignment of non-political identifiers along political dimensions,
> revealing alignments that reinforce existing associations, reveal unexpected
> relationships, and reflect online and offline events. We find that while most
> identifiers bridge political divides, social sorting of identifiers along
> political lines is occurring to some degree in X profiles. Our results have
> implications for understanding the role of social media in facilitating (the
> perception of) polarization and polarization mitigation strategies such as
> bridging interventions and algorithms.

**2. 2108.05943** [arxiv](https://arxiv.org/abs/2108.05943) — Partisan affect and political outsiders (score 0.638559)

> We examine the effects of introducing a political outsider to the nomination
> process leading to an election. To this end, we develop a sequential game where
> politicians -- insiders and outsiders -- make a platform offer to a party, and
> parties in turn decide which offer to accept; this process conforms the voting
> ballot. Embedded in the evaluation of a party-candidate match is partisan
> affect, a variable comprising the attitudes of voters towards the party.
> Partisan affect may bias the electorate's appraisal of a match in a positive or
> negative way. We characterize the conditions that lead to the nomination of an
> outsider and determine whether her introduction as a potential candidate has
> any effect on the winning policy and on the welfare of voters. We find that the
> victory of an outsider generally leads to policy polarization, and that
> partisan affect has a more significant effect on welfare than ideology
> extremism.

**3. 2311.06096** [arxiv](https://arxiv.org/abs/2311.06096) — Charting multidimensional ideological polarization across demographic groups in the United States (score 0.597155)

> The causes for the rise in affective polarization are debated, primarily
> revolving around ideological polarization and partisan sorting hypotheses. The
> former indicates divergent ideological beliefs on key issues as the main fuel
> for the increasing political divide. The latter, instead, proposes that the
> alignment of social identity with partisan affiliation intensifies partisan
> rift. We present a novel methodology using data from the American National
> Election Studies (ANES) to discern the contributions of both ideological
> polarization and partisan sorting to affective polarization. We quantify
> multidimensional polarization by embedding ANES respondents to a variety of
> political, social, and economic topics into a two-dimensional ideological
> space. We identify several demographic attributes (Race, Gender, Age,
> Affluence, and Education) of the ANES respondents to measure their alignment
> with partisan affiliation. Our results show that income and especially racial
> groups are strongly sorted into parties, while education is orthogonal to
> partisanship. By analyzing the trajectories of political and demographic groups
> across time, we observe an increasing partisan divide, due to both parties
> moving away from the center at different rates. Opinions within groups become
> increasingly heterogeneous in the last decade, with a share of Democratic
> voters moving to a novel region of the ideological space. We conclude that the
> observed growth in partisan divide is due to a combination of partisan sorting
> and increasing ideological polarization, mainly occurring after 2010.

**4. 2203.00710** [arxiv](https://arxiv.org/abs/2203.00710) — Understanding Effects of Algorithmic vs. Community Label on Perceived Accuracy of Hyper-partisan Misinformation (score 0.594067)

> Hyper-partisan misinformation has become a major public concern. In order to
> examine what type of misinformation label can mitigate hyper-partisan
> misinformation sharing on social media, we conducted a 4 (label type:
> algorithm, community, third-party fact-checker, and no label) X 2 (post
> ideology: liberal vs. conservative) between-subjects online experiment (N =
> 1,677) in the context of COVID-19 health information. The results suggest that
> for liberal users, all labels reduced the perceived accuracy and believability
> of fake posts regardless of the posts' ideology. In contrast, for conservative
> users, the efficacy of the labels depended on whether the posts were
> ideologically consistent: algorithmic labels were more effective in reducing
> the perceived accuracy and believability of fake conservative posts compared to
> community labels, whereas all labels were effective in reducing their belief in
> liberal posts. Our results shed light on the differing effects of various
> misinformation labels dependent on people's political ideology.

**5. 2308.05912** [arxiv](https://arxiv.org/abs/2308.05912) — Ideological Ambiguity and Political Spectrum (score 0.590997)

> This study examines the relationship between ambiguity and the ideological
> positioning of political parties across the political spectrum. We identify a
> strong non-monotonic (inverted U-shaped) relationship between party ideology
> and ambiguity within a sample of 202 European political parties. This pattern
> is observed across all ideological dimensions covered in the data. To explain
> this pattern, we propose a novel theory that suggests centrist parties are
> perceived as less risky by voters compared to extremist parties, giving them an
> advantage in employing ambiguity to attract more voters at a lower cost. We
> support our explanation with additional evidence from electoral outcomes and
> economic indicators in the respective party countries.

## T03 — The Kind Answer

identified mechanism `metaperception_correction` (canonical_v2.1)

### combination evidence (score = min corpus-z)

**1. 2305.00038** [arxiv](https://arxiv.org/abs/2305.00038) — Threat Perception Modulation by Capturing Emotion, Motor and Empathetic System Responses: A Systematic Review (score 5.162739)

> The fight or flight phenomena is of evolutionary origin and responsible for
> the type of defensive behaviours enacted, when in the face of threat. This
> review attempts to draw the link between fear and aggression as behavioural
> motivations for fight or flight defensive behaviours. Hence, this review
> intends to examine whether fight or flight behavioural responses are the result
> of fear and aggression. Furthermore, this review investigates whether human
> biological motion captures the affective states associated with the fight or
> flight phenomenon. This review also aims to investigate how threat informed
> emotion and motor systems have the potential to result in empathetic appraisal
> modulation. This is of interest to this systematic review, as empathetic
> modulation is crucial to prosocial drive, which has the potential to increase
> the inclination of alleviating the perceived threat of another. Hence, this
> review investigates the role of affective computing in capturing the potential
> outcome of empathy from threat perception. To gain a comprehensive
> understanding of the affective states and biological motion evoked from threat
> scenarios, affective computing methods used to capture these behavioural
> responses are discussed.
>   A systematic review using Google Scholar and Web of Science was conducted as
> of 2023, and findings were supplemented by bibliographies of key articles. A
> total of 22 studies were analysed from initial web searches to explore the
> topics of empathy, threat perception, fight or flight, fear, aggression, and
> human motion. Relationships between affective states (fear, aggression) and
> corresponding motor defensive behaviours (fight or flight) were examined within
> threat scenarios, and whether existing affective computing methods are succinct
> in capturing these responses, identifying the varying consensus in the
> literature, challenges, and limitations of existing research.

**2. 2312.04804** [arxiv](https://arxiv.org/abs/2312.04804) — Hate Cannot Drive out Hate: Forecasting Conversation Incivility following Replies to Hate Speech (score 4.614000)

> User-generated replies to hate speech are promising means to combat hatred,
> but questions about whether they can stop incivility in follow-up conversations
> linger. We argue that effective replies stop incivility from emerging in
> follow-up conversations - replies that elicit more incivility are
> counterproductive. This study introduces the task of predicting the incivility
> of conversations following replies to hate speech. We first propose a metric to
> measure conversation incivility based on the number of civil and uncivil
> comments as well as the unique authors involved in the discourse. Our metric
> approximates human judgments more accurately than previous metrics. We then use
> the metric to evaluate the outcomes of replies to hate speech. A linguistic
> analysis uncovers the differences in the language of replies that elicit
> follow-up conversations with high and low incivility. Experimental results show
> that forecasting incivility is challenging. We close with a qualitative
> analysis shedding light into the most common errors made by the best model.

**3. 2403.15449** [arxiv](https://arxiv.org/abs/2403.15449) — Hatred Stems from Ignorance! Distillation of the Persuasion Modes in Countering Conversational Hate Speech (score 4.611514)

> Examining the factors that the counter-speech uses is at the core of
> understanding the optimal methods for confronting hate speech online. Various
> studies assess the emotional base factor used in counter speech, such as
> emotion-empathy, offensiveness, and level of hostility. To better understand
> the counter-speech used in conversational interactions, this study distills
> persuasion modes into reason, emotion, and credibility and then evaluates their
> use in two types of conversation interactions: closed (multi-turn) and open
> (single-turn) conversation interactions concerning racism, sexism, and
> religion. The evaluation covers the distinct behaviors of human versus
> generated counter-speech. We also assess the interplay between the replies'
> stance and each mode of persuasion in the counter-speech. Notably, we observe
> nuanced differences in the counter-speech persuasion modes for open and closed
> interactions -- especially on the topic level -- with a general tendency to use
> reason as a persuasion mode to express the counterpoint to hate comments. The
> generated counter-speech tends to exhibit an emotional persuasion mode, while
> human counters lean towards using reasoning. Furthermore, our study shows that
> reason as a persuasion mode tends to obtain more supportive replies than do
> other persuasion types. The findings highlight the potential of incorporating
> persuasion modes into studies about countering hate speech, as these modes can
> serve as an optimal means of explainability and paves the way for the further
> adoption of the reply's stance and the role it plays in assessing what
> comprises the optimal counter-speech.

**4. 1609.03358** [arxiv](https://arxiv.org/abs/1609.03358) — Gain and loss of esteem, direct reciprocity and Heider balance (score 4.508991)

> The effect of gain and loss of esteem is introduced into the equations of
> time evolution of social relations, hostile or friendly, in a group of actors.
> The equations allow for asymmetric relations. We prove that in the presence of
> this asymmetry, the majority of stable solutions are jammed states, i.e. the
> Heider balance is not attained there. A phase diagram is constructed with three
> phases: the jammed phase, the balanced phase with two mutually hostile groups,
> and the phase of so-called paradise, where all relations are friendly.

**5. 1505.02539** [arxiv](https://arxiv.org/abs/1505.02539) — Heider balance, asymmetric ties, and gender segregation (score 4.427806)

> To remove a cognitive dissonance in interpersonal relations, people tend to
> divide our acquaintances into friendly and hostile parts, both groups
> internally friendly and mutually hostile. This process is modeled as an
> evolution towards the Heider balance. A set of differential equations have been
> proposed and validated (Kulakowski {\it et al}, IJMPC 16 (2005) 707) to model
> the Heider dynamics of this social and psychological process. Here we
> generalize the model by including the initial asymmetry of the interprersonal
> relations and the direct reciprocity effect which removes this asymmetry. Our
> model is applied to the data on enmity and friendship in 37 school classes and
> 4 groups of teachers in M\'exico. For each class, a stable balanced partition
> is obtained into two groups. The gender structure of the groups reveals
> stronger gender segregation in younger classes, i.e. of age below 12 years, a
> fact consistent with other general empirical results.

### semantic nearest (score = raw cosine)

**1. 2203.09023** [arxiv](https://arxiv.org/abs/2203.09023) — Measuring Consumer Perceived Warm-Glow for Technology Adoption Modeling (score 0.573341)

> In this paper, we adapt and validate two constructs-perceived extrinsic
> warm-glow (PEWG) and perceived intrinsic warm-glow (PIWG)-to measure the two
> dimensions of consumer perceived warm-glow (i.e., extrinsic and intrinsic) for
> use with the practice of technology adoption modeling. Taking an experimental
> approach, participants were exposed to one of four vignettes designed to
> simulate either the absence or the presence of warm-glow (specifically,
> extrinsic warm-glow, intrinsic warm-glow, and concurrently extrinsic and
> intrinsic warm-glow). The results revealed that both constructs measured their
> respective forms of warm-glow with two caveats. Firstly, singularly trying to
> evoke extrinsic warm-glow led to only a slight increase in consumer perception
> of extrinsic warm-glow. We attributed this finding to individuals not being
> attracted to technology products that overtly target and seek to satisfy their
> vanity, instead preferring technology that does so in a more subtle way. The
> second is that singularly trying to evoke intrinsic warm-glow also resulted in
> the manifestation of extrinsic warm-glow. Thus, warm-glow appears as a blend of
> extrinsic and intrinsic dimensions. This finding serves to reinforce what has
> already been reported in existing literature regarding warm-glow and the idea
> of impure altruism.

**2. 2204.12713** [arxiv](https://arxiv.org/abs/2204.12713) — Extending the Technology Acceptance Model 3 to Incorporate the Phenomenon of Warm-Glow (score 0.544136)

> In this paper, we extend the third evolution of the Technology Acceptance
> Model (TAM3) to incorporate warm-glow with the aim of understanding the role
> this phenomenon plays on user adoption decisions. Warm-glow is the feeling of
> satisfaction or pleasure (or both) that is experienced by individuals after
> they do something "good" for their fellow human. Two constructs - perceived
> extrinsic warm-glow (PEWG) and perceived intrinsic warm-glow (PIWG) - were
> incorporated into the TAM3 model to measure the two dimensions of
> user-experienced warm-glow, forming what we refer to as the TAM3 + WG model. An
> experimental approach was taken to evaluate the suitability of the proposed
> model (i.e., TAM3 + WG). A vignette was created to present users with a
> hypothetical technology designed to evoke warm-glow in participants. Our TAM3 +
> WG model was found to be superior in terms of fit to the TAM3 model.
> Furthermore, the PEWG and PIWG constructs were confirmed to be unique within
> the original TAM3 model. The findings indicate that the factors that have the
> greatest influence on consumer decisions are (in decreasing order) perceived
> usefulness (PU), PIWG, subjective norm (SN), and PEWG. Additionally, a higher
> PEWG resulted in the technology being perceived as more useful. In other words,
> both extrinsic and intrinsic warm-glow play a prominent role in user decisions
> as to whether or not to adopt a particular technology.

**3. 1602.07388** [arxiv](https://arxiv.org/abs/1602.07388) — The Myopia of Crowds: A Study of Collective Evaluation on Stack Exchange (score 0.543761)

> Crowds can often make better decisions than individuals or small groups of
> experts by leveraging their ability to aggregate diverse information. Question
> answering sites, such as Stack Exchange, rely on the "wisdom of crowds" effect
> to identify the best answers to questions asked by users. We analyze data from
> 250 communities on the Stack Exchange network to pinpoint factors affecting
> which answers are chosen as the best answers. Our results suggest that, rather
> than evaluate all available answers to a question, users rely on simple
> cognitive heuristics to choose an answer to vote for or accept. These cognitive
> heuristics are linked to an answer's salience, such as the order in which it is
> listed and how much screen space it occupies. While askers appear to depend
> more on heuristics, compared to voting users, when choosing an answer to accept
> as the most helpful one, voters use acceptance itself as a heuristic: they are
> more likely to choose the answer after it is accepted than before that very
> same answer was accepted. These heuristics become more important in explaining
> and predicting behavior as the number of available answers increases. Our
> findings suggest that crowd judgments may become less reliable as the number of
> answers grow.

**4. 2312.04804** [arxiv](https://arxiv.org/abs/2312.04804) — Hate Cannot Drive out Hate: Forecasting Conversation Incivility following Replies to Hate Speech (score 0.543219)

> User-generated replies to hate speech are promising means to combat hatred,
> but questions about whether they can stop incivility in follow-up conversations
> linger. We argue that effective replies stop incivility from emerging in
> follow-up conversations - replies that elicit more incivility are
> counterproductive. This study introduces the task of predicting the incivility
> of conversations following replies to hate speech. We first propose a metric to
> measure conversation incivility based on the number of civil and uncivil
> comments as well as the unique authors involved in the discourse. Our metric
> approximates human judgments more accurately than previous metrics. We then use
> the metric to evaluate the outcomes of replies to hate speech. A linguistic
> analysis uncovers the differences in the language of replies that elicit
> follow-up conversations with high and low incivility. Experimental results show
> that forecasting incivility is challenging. We close with a qualitative
> analysis shedding light into the most common errors made by the best model.

**5. 2005.03998** [arxiv](https://arxiv.org/abs/2005.03998) — The effect of norm-based messages on reading and understanding COVID-19 pandemic response governmental rules (score 0.537306)

> The new coronavirus disease (COVID-19) threatens the lives of millions of
> people around the world, making it the largest health threat in recent times.
> Billions of people around the world are asked to adhere to strict
> shelter-in-place rules, finalised to slow down the spread of the virus. Appeals
> and messages are being used by leaders and policy-makers to promote pandemic
> response. Given the stakes at play, it is thus important for social scientists
> to explore which messages are most effective in promoting pandemic response. In
> fact, some papers in the last month have explored the effect of several
> messages on people's intentions to engage in pandemic response behaviour. In
> this paper, we make two contributions. First, we explore the effect of messages
> on people's actual engagement, and not on intentions. Specifically, our
> dependent variables are the level of understanding of official COVID-19
> pandemic response governmental informative panels, measured through
> comprehension questions, and the time spent on reading these rules. Second, we
> test a novel set of appeals built through the theory of norms. One message
> targets the personal norm (what people think is the right thing to do), one
> targets the descriptive norm (what people think others are doing), and one
> targets the injunctive norm (what people think others approve or disapprove
> of). Our experiment is conducted online with a representative (with respect to
> gender, age, and location) sample of Italians. Norms are made salient using a
> flier. We find that norm-based fliers had no effect on comprehension and on
> time spent on the panels. These results suggest that norm-based interventions
> through fliers have very little impact on people's reading and understanding of
> COVID-19 pandemic response governmental rules.

## T16 — The Quiet Coalition in Everyday Crises

identified mechanism `impression_management` (v2.1_identified_posthoc)

### combination evidence (score = min corpus-z)

**1. 1903.04786** [arxiv](https://arxiv.org/abs/1903.04786) — Statistical Physics Of Opinion Formation: is it a SPOOF? (score 5.865879)

> We present a short review based on the nonlinear $q$-voter model about
> problems and methods raised within statistical physics of opinion formation
> (SPOOF). We describe relations between models of opinion formation, developed
> by physicists, and theoretical models of social response, known in social
> psychology. We draw attention to issues that are interesting for social
> psychologists and physicists. We show examples of studies directly inspired by
> social psychology like: "independence vs. anticonformity" or "personality vs.
> situation". We summarize the results that have been already obtained and point
> out what else can be done, also with respect to other models in SPOOF. Finally,
> we demonstrate several analytical methods useful in SPOOF, such as the concept
> of effective force and potential, Landau's approach to phase transitions, or
> mean-field and pair approximations.

**2. 1708.03917** [arxiv](https://arxiv.org/abs/1708.03917) — About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes (score 5.846492)

> Polarization between groups is a major topic of contemporary societal debate
> as well as of research into intergroup relations. Formal modelers of opinion
> dynamics try to explain how intergroup polarization can arise from simple first
> principles of interactions within and between groups. Models have been proposed
> in which intergroup attitudes affect social influence in the form of homophily
> or xenophobia, elaborated as fixed tendencies of individuals to interact more
> with in-group members, be more open to influence from in-group members and
> perhaps even distance oneself from attitudes of outgroup members. While these
> models can generate polarization between groups, their underlying assumptions
> curiously neglect a central insight from research on intergroup attitudes.
> Intergroup attitudes are themselves subject to social influence in interactions
> with both in- and outgroup members. I extend an existing model of opinion
> formation with intergroup attitudes, by adding this feedback-effect. I show how
> this changes model predictions about the process and the conditions of
> polarization between groups. In particular, it is demonstrated how the model
> implies that intergroup polarization can become less likely if intergroup
> attitudes change under social influence; and how more complex patterns of
> intergroup relations emerge. Especially, a renegade minority (outgroup-lovers)
> can have a key role in avoiding mutually negative intergroup relations and even
> elicit attitude reversal, resulting in a majority of individuals developing a
> negative attitude towards their in-group and a positive one of the outgroup.
> Interpretations of these theoretical results and directions for future research
> are further discussed.

**3. 2304.13354** [arxiv](https://arxiv.org/abs/2304.13354) — Exploring the formation dynamics of affective polarization by considering a coupled feedback (score 5.579419)

> Polarization issue is generally subject to ideological polarization and
> affective polarization. In particular, affective polarization usually
> accelerates the polarization process and transform social interactions into a
> zero-sum game. Yet, a wide array of existing literature have not provided valid
> ways to make distinction between them. Therefore, the mechanism contributing to
> the rise of affective polarization still remain unclear, as well as its unique
> emergent dynamics. To address this issue, this study introduces the coupled
> feedback between opinions and response susceptibility to a attraction-repulsion
> model which takes account into three parameters: interaction strength, response
> susceptibility and tolerance to others. The model features phase diagrams of
> global consensus, affective polarization, and ``harmony with diversity" states.
> The simulations on time-varying and static social networks show that
> intermediate parameter ranges yield a global convergence, as one integrated
> cluster collapsing and converging towards a uncertain moderate position after
> long-time persistence. Overall, the simulations reveal that the feedback
> essentially offers a counterforce to establish an inversion between global
> convergence and ``harmony with diversity". Remarkably, strengthening feedback
> may facilitate polarization by driving the system priorly self-organize into
> one integrated cluster which then gradually approaching polarization,
> especially for low tolerance and strong interactions, and the step-like dynamic
> behaviors of opinion entropy suggest the occurrence of dynamic equilibrium. For
> the first time, this study attempts to offer a useful approach to the micro
> foundations of affective polarization, and the results guide us how to avoid
> the dilemmas from this polarization.

**4. 1907.13471** [arxiv](https://arxiv.org/abs/1907.13471) — The Effect of Social Information in the Dictator Game with a Taking Option (score 5.562386)

> We experimentally study how redistribution choices are affected by positive
> and negative information regarding the behaviour of a previous participant in a
> dictator game with a taking option. We use the strategy method to identify
> behavioural "types", and thus distinguish "conformists" from
> "counter-conformists", and unconditional choosers. Unconditional choosers make
> up the greatest proportion of types (about 80%) while only about 20% of
> subjects condition their responses to social information. We find that both
> conformity and counter-conformity are driven by a desire to be seen as moral
> (the "symbolization" dimension of moral identity). The main difference is that,
> conformity is also driven by a sensitivity to what others think ("attention to
> social comparison"). Unconditional giving (about 30% of players) on the other
> hand is mainly driven by the centrality of moral identity to the self (the
> "internalization" dimension of moral identity). Social information thus seems
> to mainly affect those who care about being seen to be moral. The direction of
> effect however depends on how sensitive one is to what others think.

**5. 1308.0237** [arxiv](https://arxiv.org/abs/1308.0237) — Leadership without Leaders? Starters and Followers in Online Collective Action (score 5.528570)

> The Internet has been ascribed a prominent role in collective action,
> particularly with widespread use of social media. But most mobilisations fail.
> We investigate the characteristics of those few mobilisations that succeed and
> hypothesise that the presence of 'starters' with low thresholds for joining
> will determine whether a mobilisation achieves success, as suggested by
> threshold models. We use experimental data from public good games to identify
> personality types associated with willingness to start in collective action. We
> find a significant association between both extraversion and internal locus of
> control, and willingness to start, while agreeableness is associated with a
> tendency to follow. Rounds without at least a minimum level of extraversion
> among the participants are unlikely to be funded, providing some support for
> the hypothesis.

### semantic nearest (score = raw cosine)

**1. 1711.10602** [arxiv](https://arxiv.org/abs/1711.10602) — The Effect of Partisanship and Political Advertising on Close Family Ties (score 0.663806)

> Research on growing American political polarization and antipathy primarily
> studies public institutions and political processes, ignoring private effects
> including strained family ties. Using anonymized smartphone-location data and
> precinct-level voting, we show that Thanksgiving dinners attended by
> opposing-party precinct residents were 30-50 minutes shorter than same-party
> dinners. This decline from a mean of 257 minutes survives extensive spatial and
> demographic controls. Dinner reductions in 2016 tripled for travelers from
> media markets with heavy political advertising --- an effect not observed in
> 2015 --- implying a relationship to election-related behavior. Effects appear
> asymmetric: while fewer Democratic-precinct residents traveled in 2016 than
> 2015, political differences shortened Thanksgiving dinners more among
> Republican-precinct residents. Nationwide, 34 million person-hours of
> cross-partisan Thanksgiving discourse were lost in 2016 to partisan effects.

**2. 2108.06830** [arxiv](https://arxiv.org/abs/2108.06830) — 'Walking Into a Fire Hoping You Don't Catch': Strategies and Designs to Facilitate Cross-Partisan Online Discussions (score 0.636711)

> While cross-partisan conversations are central to a vibrant democracy, these
> are hard conversations to have, especially in the United States amidst
> unprecedented levels of partisan animosity. Such interactions often devolve
> into name-calling and personal attacks. We report on a qualitative study of 17
> US residents who have engaged with outpartisans on Reddit, to understand their
> expectations and the strategies they adopt in such interactions. We find that
> users have multiple, sometimes contradictory expectations of these
> conversations, ranging from deliberative discussions to entertainment and
> banter, which adds to the challenge of finding conversations they like. Through
> experience, users have refined multiple strategies to foster good
> cross-partisan engagement. Contrary to offline settings where knowing about the
> interlocutor can help manage disagreements, on Reddit, some users look to
> actively learn as little as possible about their outpartisan interlocutors for
> fear that such information may bias their interactions. Through design probes
> about hypothetical features intended to reduce partisan hostility, we find that
> users are actually open to knowing certain kinds of information about their
> interlocutors, such as non-political subreddits that they both participate in,
> and to having that information made visible to their interlocutors. However,
> making other information visible, such as the other subreddits that they
> participate in or previous comments they posted, though potentially humanizing,
> raises concerns around privacy and misuse of that information for personal
> attacks.

**3. 2401.14608** [arxiv](https://arxiv.org/abs/2401.14608) — Deliberate Exposure to Opposing Views and its Association with Behavior and Rewards on Political Communities (score 0.631504)

> Engaging with diverse political views is important for reaching better
> collective decisions, however, users online tend to remain confined within
> ideologically homogeneous spaces. In this work, we study users who are members
> of these spaces but who also show a willingness to engage with diverse views,
> as they have the potential to introduce more informational diversity into their
> communities. Across four Reddit communities (r/Conservative, r/The_Donald,
> r/ChapoTrapHouse, r/SandersForPresident), we find that these users tend to use
> less hostile and more advanced and personable language, but receive fewer
> social rewards from their peers compared to others. We also find that social
> sanctions on the discussion community r/changemyview are insufficient to drive
> them out in the short term, though they may play a role over the longer term.

**4. 1410.1314** [arxiv](https://arxiv.org/abs/1410.1314) — The emergence of hyper-altruistic behaviour in conflictual situations (score 0.629003)

> Situations where people have to decide between hurting themselves or another
> person are at the core of many individual and global conflicts. Yet little is
> known about how people behave when facing these situations in the lab. Here we
> report a large experiment in which participants could either take $x$ dollars
> from another anonymous participant or give $y$ dollars to the same participant.
> Depending on the treatments, participants could also exit the game without
> making any decision, but paying a cost. Across different protocols and
> parameter specifications, we provide evidence of three regularities: (i) when
> exiting is allowed and costless, subjects tend to exit the game; (ii) females
> are more likely than males to exit the game, but only when the cost is small;
> (iii) when exiting is not allowed, altruistic actions are more common than
> predicted by the dominant economic models. In particular, against the
> predictions of every dominant economic model, about one sixth of the subjects
> show hyper-altruistic tendencies, that is, they prefer giving $y$ rather than
> taking $x>y$. In doing so, our findings shed light on human decision-making in
> conflictual situations and suggest that economic models should be revised in
> order to take into account hyper-altruistic behaviour.

**5. 2010.15669** [arxiv](https://arxiv.org/abs/2010.15669) — Using Twitter to Analyze Political Polarization During National Crises (score 0.623259)

> Democrats and Republicans have seemed to grow apart in the past three
> decades. Since the United States as we know it today is undeniably bipartisan,
> this phenomenon would not appear as a surprise to most. However, there are
> triggers which can cause spikes in disagreements between Democrats and
> Republicans at a higher rate than how the two parties have been growing apart
> gradually over time. This study has analyzed the idea that national events
> which generally are detrimental to all individuals can be one of those
> triggers. By testing polarization before and after three events (Hurricane
> Sandy [2012], N. Korea Missile Test Surge [2019], COVID-19 [2020]) using
> Twitter data, we show that a measurable spike in polarization occurs between
> the Democrat and Republican party. In order to measure polarization, sentiments
> of Twitter users aligned to the Democrat and Republican parties are compared on
> identical entities (events, people, locations, etc.). Using hundreds of
> thousands of data samples, a 2.8% increase in polarization was measured during
> times of crisis compared to times where no crises were occurring. Regardless of
> the reasoning that the gap between political parties can increase so much
> during times of suffering and stress, it is definitely alarming to see that
> among other aspects of life, the partisan gap worsens during detrimental
> national events.

## T09 — The Goods You Share

identified mechanism `impression_management` (canonical_v2.1)

### combination evidence (score = min corpus-z)

**1. 1903.04786** [arxiv](https://arxiv.org/abs/1903.04786) — Statistical Physics Of Opinion Formation: is it a SPOOF? (score 5.865879)

> We present a short review based on the nonlinear $q$-voter model about
> problems and methods raised within statistical physics of opinion formation
> (SPOOF). We describe relations between models of opinion formation, developed
> by physicists, and theoretical models of social response, known in social
> psychology. We draw attention to issues that are interesting for social
> psychologists and physicists. We show examples of studies directly inspired by
> social psychology like: "independence vs. anticonformity" or "personality vs.
> situation". We summarize the results that have been already obtained and point
> out what else can be done, also with respect to other models in SPOOF. Finally,
> we demonstrate several analytical methods useful in SPOOF, such as the concept
> of effective force and potential, Landau's approach to phase transitions, or
> mean-field and pair approximations.

**2. 1708.03917** [arxiv](https://arxiv.org/abs/1708.03917) — About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes (score 5.846492)

> Polarization between groups is a major topic of contemporary societal debate
> as well as of research into intergroup relations. Formal modelers of opinion
> dynamics try to explain how intergroup polarization can arise from simple first
> principles of interactions within and between groups. Models have been proposed
> in which intergroup attitudes affect social influence in the form of homophily
> or xenophobia, elaborated as fixed tendencies of individuals to interact more
> with in-group members, be more open to influence from in-group members and
> perhaps even distance oneself from attitudes of outgroup members. While these
> models can generate polarization between groups, their underlying assumptions
> curiously neglect a central insight from research on intergroup attitudes.
> Intergroup attitudes are themselves subject to social influence in interactions
> with both in- and outgroup members. I extend an existing model of opinion
> formation with intergroup attitudes, by adding this feedback-effect. I show how
> this changes model predictions about the process and the conditions of
> polarization between groups. In particular, it is demonstrated how the model
> implies that intergroup polarization can become less likely if intergroup
> attitudes change under social influence; and how more complex patterns of
> intergroup relations emerge. Especially, a renegade minority (outgroup-lovers)
> can have a key role in avoiding mutually negative intergroup relations and even
> elicit attitude reversal, resulting in a majority of individuals developing a
> negative attitude towards their in-group and a positive one of the outgroup.
> Interpretations of these theoretical results and directions for future research
> are further discussed.

**3. 2304.13354** [arxiv](https://arxiv.org/abs/2304.13354) — Exploring the formation dynamics of affective polarization by considering a coupled feedback (score 5.579419)

> Polarization issue is generally subject to ideological polarization and
> affective polarization. In particular, affective polarization usually
> accelerates the polarization process and transform social interactions into a
> zero-sum game. Yet, a wide array of existing literature have not provided valid
> ways to make distinction between them. Therefore, the mechanism contributing to
> the rise of affective polarization still remain unclear, as well as its unique
> emergent dynamics. To address this issue, this study introduces the coupled
> feedback between opinions and response susceptibility to a attraction-repulsion
> model which takes account into three parameters: interaction strength, response
> susceptibility and tolerance to others. The model features phase diagrams of
> global consensus, affective polarization, and ``harmony with diversity" states.
> The simulations on time-varying and static social networks show that
> intermediate parameter ranges yield a global convergence, as one integrated
> cluster collapsing and converging towards a uncertain moderate position after
> long-time persistence. Overall, the simulations reveal that the feedback
> essentially offers a counterforce to establish an inversion between global
> convergence and ``harmony with diversity". Remarkably, strengthening feedback
> may facilitate polarization by driving the system priorly self-organize into
> one integrated cluster which then gradually approaching polarization,
> especially for low tolerance and strong interactions, and the step-like dynamic
> behaviors of opinion entropy suggest the occurrence of dynamic equilibrium. For
> the first time, this study attempts to offer a useful approach to the micro
> foundations of affective polarization, and the results guide us how to avoid
> the dilemmas from this polarization.

**4. 1907.13471** [arxiv](https://arxiv.org/abs/1907.13471) — The Effect of Social Information in the Dictator Game with a Taking Option (score 5.562386)

> We experimentally study how redistribution choices are affected by positive
> and negative information regarding the behaviour of a previous participant in a
> dictator game with a taking option. We use the strategy method to identify
> behavioural "types", and thus distinguish "conformists" from
> "counter-conformists", and unconditional choosers. Unconditional choosers make
> up the greatest proportion of types (about 80%) while only about 20% of
> subjects condition their responses to social information. We find that both
> conformity and counter-conformity are driven by a desire to be seen as moral
> (the "symbolization" dimension of moral identity). The main difference is that,
> conformity is also driven by a sensitivity to what others think ("attention to
> social comparison"). Unconditional giving (about 30% of players) on the other
> hand is mainly driven by the centrality of moral identity to the self (the
> "internalization" dimension of moral identity). Social information thus seems
> to mainly affect those who care about being seen to be moral. The direction of
> effect however depends on how sensitive one is to what others think.

**5. 1308.0237** [arxiv](https://arxiv.org/abs/1308.0237) — Leadership without Leaders? Starters and Followers in Online Collective Action (score 5.528570)

> The Internet has been ascribed a prominent role in collective action,
> particularly with widespread use of social media. But most mobilisations fail.
> We investigate the characteristics of those few mobilisations that succeed and
> hypothesise that the presence of 'starters' with low thresholds for joining
> will determine whether a mobilisation achieves success, as suggested by
> threshold models. We use experimental data from public good games to identify
> personality types associated with willingness to start in collective action. We
> find a significant association between both extraversion and internal locus of
> control, and willingness to start, while agreeableness is associated with a
> tendency to follow. Rounds without at least a minimum level of extraversion
> among the participants are unlikely to be funded, providing some support for
> the hypothesis.

### semantic nearest (score = raw cosine)

**1. 1205.2825** [arxiv](https://arxiv.org/abs/1205.2825) — Ingroup favoritism and intergroup cooperation under indirect reciprocity based on group reputation (score 0.616338)

> Indirect reciprocity in which players cooperate with unacquainted other
> players having good reputations is a mechanism for cooperation in relatively
> large populations subjected to social dilemma situations. When the population
> has group structure, as is often found in social networks, players in
> experiments are considered to show behavior that deviates from existing
> theoretical models of indirect reciprocity. First, players often show ingroup
> favoritism (i.e., cooperation only within the group) rather than full
> cooperation (i.e., cooperation within and across groups), even though the
> latter is Pareto efficient. Second, in general, humans approximate outgroup
> members' personal characteristics, presumably including the reputation used for
> indirect reciprocity, by a single value attached to the group. Humans use such
> a stereotypic approximation, a phenomenon known as outgroup homogeneity in
> social psychology. I propose a model of indirect reciprocity in populations
> with group structure to examine the possibility of ingroup favoritism and full
> cooperation. In accordance with outgroup homogeneity, I assume that players
> approximate outgroup members' personal reputations by a single reputation value
> attached to the group. I show that ingroup favoritism and full cooperation are
> stable under different social norms (i.e., rules for assigning reputations)
> such that they do not coexist in a single model. If players are forced to
> consistently use the same social norm for assessing different types of
> interactions (i.e., ingroup versus outgroup interactions), only full
> cooperation survives. The discovered mechanism is distinct from any form of
> group selection. The results also suggest potential methods for reducing
> ingroup bias to shift the equilibrium from ingroup favoritism to full
> cooperation.

**2. 2103.14619** [arxiv](https://arxiv.org/abs/2103.14619) — Inequality, Identity, and Partisanship: How redistribution can stem the tide of mass polarization (score 0.611205)

> The form of political polarization where citizens develop strongly negative
> attitudes towards out-party policies and members has become increasingly
> prominent across many democracies. Economic hardship and social inequality, as
> well as inter-group and racial conflict, have been identified as important
> contributing factors to this phenomenon known as "affective polarization." Such
> partisan animosities are exacerbated when these interests and identities become
> aligned with existing party cleavages. In this paper we use a model of cultural
> evolution to study how these forces combine to generate and maintain affective
> political polarization. We show that economic events can drive both affective
> polarization and sorting of group identities along party lines, which in turn
> can magnify the effects of underlying inequality between those groups. But on a
> more optimistic note, we show that sufficiently high levels of wealth
> redistribution through the provision of public goods can counteract this
> feedback and limit the rise of polarization. We test some of our key
> theoretical predictions using survey data on inter-group polarization, sorting
> of racial groups and affective polarization in the United States over the past
> 50 years.

**3. 1409.7254** [arxiv](https://arxiv.org/abs/1409.7254) — Partisan Sharing: Facebook Evidence and Societal Consequences (score 0.608245)

> The hypothesis of selective exposure assumes that people seek out information
> that supports their views and eschew information that conflicts with their
> beliefs, and that has negative consequences on our society. Few researchers
> have recently found counter evidence of selective exposure in social media:
> users are exposed to politically diverse articles. No work has looked at what
> happens after exposure, particularly how individuals react to such exposure,
> though. Users might well be exposed to diverse articles but share only the
> partisan ones. To test this, we study partisan sharing on Facebook: the
> tendency for users to predominantly share like-minded news articles and avoid
> conflicting ones. We verified four main hypotheses. That is, whether partisan
> sharing: 1) exists at all; 2) changes across individuals (e.g., depending on
> their interest in politics); 3) changes over time (e.g., around elections); and
> 4) changes depending on perceived importance of topics. We indeed find strong
> evidence for partisan sharing. To test whether it has any consequence in the
> real world, we built a web application for BBC viewers of a popular political
> program, resulting in a controlled experiment involving more than 70
> individuals. Based on what they share and on survey data, we find that partisan
> sharing has negative consequences: distorted perception of reality. However, we
> do also find positive aspects of partisan sharing: it is associated with people
> who are more knowledgeable about politics and engage more with it as they are
> more likely to vote in the general elections.

**4. 1608.06435** [arxiv](https://arxiv.org/abs/1608.06435) — Paradox of integration -- a computational model (score 0.605471)

> The paradoxical aspect of integration of a social group has been highlighted
> by Peter Blau (Exchange and Power in Social Life, Wiley and Sons, 1964). During
> the integration process, the group members simultaneously compete for social
> status and play the role of the audience. Here we show that when the
> competition prevails over the desire of approval, a sharp transition breaks all
> friendly relations. However, as was described by Blau, people with high status
> are inclined to bother more with acceptance of others; this is achieved by
> praising others and revealing her/his own weak points. In our model, this
> action smooths the transition and improves interpersonal relations.

**5. 1907.13471** [arxiv](https://arxiv.org/abs/1907.13471) — The Effect of Social Information in the Dictator Game with a Taking Option (score 0.604649)

> We experimentally study how redistribution choices are affected by positive
> and negative information regarding the behaviour of a previous participant in a
> dictator game with a taking option. We use the strategy method to identify
> behavioural "types", and thus distinguish "conformists" from
> "counter-conformists", and unconditional choosers. Unconditional choosers make
> up the greatest proportion of types (about 80%) while only about 20% of
> subjects condition their responses to social information. We find that both
> conformity and counter-conformity are driven by a desire to be seen as moral
> (the "symbolization" dimension of moral identity). The main difference is that,
> conformity is also driven by a sensitivity to what others think ("attention to
> social comparison"). Unconditional giving (about 30% of players) on the other
> hand is mainly driven by the centrality of moral identity to the self (the
> "internalization" dimension of moral identity). Social information thus seems
> to mainly affect those who care about being seen to be moral. The direction of
> effect however depends on how sensitive one is to what others think.

## T02 — The Flat Tire

identified mechanism `warmth_spread` (canonical_v2.1)

### combination evidence (score = min corpus-z)

**1. 2205.12652** [arxiv](https://arxiv.org/abs/2205.12652) — Group reciprocity and the evolution of stereotyping (score 6.004561)

> Stereotypes are generalized beliefs about groups of people, which are used to
> make decisions and judgments about them. Although such heuristics can be useful
> when decisions must be made quickly, or when information is lacking, they can
> also serve as the basis for prejudice and discrimination. In this paper we
> study the evolution of stereotypes through group reciprocity. We characterize
> the warmth of a stereotype as the willingness to cooperate with an individual
> based solely on the identity of the group they belong to. We show that when
> stereotypes are coarse, such group reciprocity is less likely to evolve, and
> stereotypes tend to be negative. We also show that, even when stereotypes are
> broadly positive, individuals are often overly pessimistic about the
> willingness of those they stereotype to cooperate. We then show that the
> tendency for stereotyping itself to evolve is driven by the costs of cognition,
> so that more people are stereotyped with greater coarseness as costs increase.
> Finally we show that extrinsic "shocks", in which the benefits of cooperation
> are suddenly reduced, can cause stereotype warmth and judgement bias to turn
> sharply negative, consistent with the view that economic and other crises are
> drivers of out-group animosity.

**2. 1908.10870** [arxiv](https://arxiv.org/abs/1908.10870) — Intergroup Contact in the Wild: Characterizing Language Differences between Intergroup and Single-group Members in NBA-related Discussion Forums (score 5.905849)

> Intergroup contact has long been considered as an effective strategy to
> reduce prejudice between groups. However, recent studies suggest that exposure
> to opposing groups in online platforms can exacerbate polarization. To further
> understand the behavior of individuals who actively engage in intergroup
> contact in practice, we provide a large-scale observational study of intragroup
> behavioral differences between members with and without intergroup contact. We
> leverage the existing structure of NBA-related discussion forums on Reddit to
> study the context of professional sports. We identify fans of each NBA team as
> members of a group and trace whether they have intergroup contact. Our results
> show that members with intergroup contact use more negative and abusive
> language in their affiliated group than those without such contact, after
> controlling for activity levels. We further quantify different levels of
> intergroup contact and show that there may exist nonlinear mechanisms regarding
> how intergroup contact relates to intragroup behavior. Our findings provide
> complementary evidence to experimental studies in a novel context and also shed
> light on possible reasons for the different outcomes in prior studies.

**3. 1908.08203** [arxiv](https://arxiv.org/abs/1908.08203) — Outgroup Homogeneity Bias Causes Ingroup Favoritism (score 5.850257)

> Ingroup favoritism, the tendency to favor ingroup over outgroup, is often
> explained as a product of intergroup conflict, or correlations between group
> tags and behavior. Such accounts assume that group membership is meaningful,
> whereas human data show that ingroup favoritism occurs even when it confers no
> advantage and groups are transparently arbitrary. Another possibility is that
> ingroup favoritism arises due to perceptual biases like outgroup homogeneity,
> the tendency for humans to have greater difficulty distinguishing outgroup
> members than ingroup ones. We present a prisoner's dilemma model, where
> individuals use Bayesian inference to learn how likely others are to cooperate,
> and then act rationally to maximize expected utility. We show that, when such
> individuals exhibit outgroup homogeneity bias, ingroup favoritism between
> arbitrary groups arises through direct reciprocity. However, this outcome may
> be mitigated by: (1) raising the benefits of cooperation, (2) increasing
> population diversity, and (3) imposing a more restrictive social structure.

**4. 1911.10419** [arxiv](https://arxiv.org/abs/1911.10419) — Falling Through the Cracks: Modeling the Formation of Social Category Boundaries (score 5.492357)

> Social categorizations divide people into "us" and "them," often along
> continuous attributes such as political ideology or skin color. This division
> results in both positive consequences, such as a sense of community, and
> negative ones, such as group conflict. Further, individuals in the middle of
> the spectrum can fall through the cracks of this categorization process and are
> seen as out-group by individuals on either side of the spectrum, becoming
> inbetweeners. Here, we propose a quantitative, dynamical-system model that
> studies the joint influence of cognitive and social processes. We model where
> two social groups draw the boundaries between "us" and "them" on a continuous
> attribute. Our model predicts that both groups tend to draw a more restrictive
> boundary than the middle of the spectrum. As a result, each group sees the
> individuals in the middle of the attribute space as an out-group. We test this
> prediction using U.S. political survey data on how political independents are
> perceived by registered party members as well as existing experiments on the
> perception of racially ambiguous faces, and find support.

**5. 1407.5521** [arxiv](https://arxiv.org/abs/1407.5521) — Spreading of intolerance under economic stress: results from a model with reputation (score 5.213493)

> When a population is engaged in successive prisoner's dilemmas, indirect
> reciprocity through reputation fosters cooperation through the emergence of
> moral and action rules. A simplified model has recently been proposed where
> individuals choose between helping or not others, and are judged good or bad
> for it by the rest of the population. The reputation so acquired will condition
> future actions. In this model, eight strategies (referred to as 'leading
> eight') enforce a high level of cooperation, generate high payoffs and are
> therefore resistant to invasions by other strategies. Here we show that, by
> assigning each individual one out of two labels that peers can distinguish
> (e.g., political ideas, religion, skin colour...) and allowing moral and action
> rules to depend on the label, intolerant behaviours can emerge within
> minorities under sufficient economic stress. We analyse the sets of conditions
> where this can happen and also discuss the circumstances under which tolerance
> can be restored. Our results agree with empirical observations that correlate
> intolerance and economic stress, and predict a correlation between the degree
> of tolerance of a population and its composition and ethical stance.

### semantic nearest (score = raw cosine)

**1. 2011.01624** [arxiv](https://arxiv.org/abs/2011.01624) — Results of a Single Blind Literary Taste Test with Short Anonymized Novel Fragments (score 0.564195)

> It is an open question to what extent perceptions of literary quality are
> derived from text-intrinsic versus social factors. While supervised models can
> predict literary quality ratings from textual factors quite successfully, as
> shown in the Riddle of Literary Quality project (Koolen et al., 2020), this
> does not prove that social factors are not important, nor can we assume that
> readers make judgments on literary quality in the same way and based on the
> same information as machine learning models. We report the results of a pilot
> study to gauge the effect of textual features on literary ratings of
> Dutch-language novels by participants in a controlled experiment with 48
> participants. In an exploratory analysis, we compare the ratings to those from
> the large reader survey of the Riddle in which social factors were not
> excluded, and to machine learning predictions of those literary ratings. We
> find moderate to strong correlations of questionnaire ratings with the survey
> ratings, but the predictions are closer to the survey ratings. Code and data:
> https://github.com/andreasvc/litquest

**2. 2401.02684** [arxiv](https://arxiv.org/abs/2401.02684) — Robot Vulnerability and the Elicitation of User Empathy (score 0.561268)

> This paper describes a between-subjects Amazon Mechanical Turk study (n =
> 220) that investigated how a robot's affective narrative influences its ability
> to elicit empathy in human observers. We first conducted a pilot study to
> develop and validate the robot's affective narratives. Then, in the full study,
> the robot used one of three different affective narrative strategies (funny,
> sad, neutral) while becoming less functional at its shopping task over the
> course of the interaction. As the functionality of the robot degraded,
> participants were repeatedly asked if they were willing to help the robot. The
> results showed that conveying a sad narrative significantly influenced the
> participants' willingness to help the robot throughout the interaction and
> determined whether participants felt empathetic toward the robot throughout the
> interaction. Furthermore, a higher amount of past experience with robots also
> increased the participants' willingness to help the robot. This work suggests
> that affective narratives can be useful in short-term interactions that benefit
> from emotional connections between humans and robots.

**3. 2210.08459** [arxiv](https://arxiv.org/abs/2210.08459) — StoryER: Automatic Story Evaluation via Ranking, Rating and Reasoning (score 0.552347)

> Existing automatic story evaluation methods place a premium on story lexical
> level coherence, deviating from human preference. We go beyond this limitation
> by considering a novel \textbf{Story} \textbf{E}valuation method that mimics
> human preference when judging a story, namely \textbf{StoryER}, which consists
> of three sub-tasks: \textbf{R}anking, \textbf{R}ating and \textbf{R}easoning.
> Given either a machine-generated or a human-written story, StoryER requires the
> machine to output 1) a preference score that corresponds to human preference,
> 2) specific ratings and their corresponding confidences and 3) comments for
> various aspects (e.g., opening, character-shaping). To support these tasks, we
> introduce a well-annotated dataset comprising (i) 100k ranked story pairs; and
> (ii) a set of 46k ratings and comments on various aspects of the story. We
> finetune Longformer-Encoder-Decoder (LED) on the collected dataset, with the
> encoder responsible for preference score and aspect prediction and the decoder
> for comment generation. Our comprehensive experiments result in a competitive
> benchmark for each task, showing the high correlation to human preference. In
> addition, we have witnessed the joint learning of the preference scores, the
> aspect ratings, and the comments brings gain in each single task. Our dataset
> and benchmarks are publicly available to advance the research of story
> evaluation tasks.\footnote{Dataset and pre-trained model demo are available at
> anonymous website \url{http://storytelling-lab.com/eval} and
> \url{https://github.com/sairin1202/StoryER}}

**4. 2310.15079** [arxiv](https://arxiv.org/abs/2310.15079) — Affective and Dynamic Beam Search for Story Generation (score 0.551384)

> Storytelling's captivating potential makes it a fascinating research area,
> with implications for entertainment, education, therapy, and cognitive studies.
> In this paper, we propose Affective Story Generator (AffGen) for generating
> interesting narratives. AffGen introduces "intriguing twists" in narratives by
> employing two novel techniques-Dynamic Beam Sizing and Affective Reranking.
> Dynamic Beam Sizing encourages less predictable, more captivating word choices
> using a contextual multi-arm bandit model. Affective Reranking prioritizes
> sentence candidates based on affect intensity. Our empirical evaluations, both
> automatic and human, demonstrate AffGen's superior performance over existing
> baselines in generating affectively charged and interesting narratives. Our
> ablation study and analysis provide insights into the strengths and weaknesses
> of AffGen.

**5. 2203.09023** [arxiv](https://arxiv.org/abs/2203.09023) — Measuring Consumer Perceived Warm-Glow for Technology Adoption Modeling (score 0.548523)

> In this paper, we adapt and validate two constructs-perceived extrinsic
> warm-glow (PEWG) and perceived intrinsic warm-glow (PIWG)-to measure the two
> dimensions of consumer perceived warm-glow (i.e., extrinsic and intrinsic) for
> use with the practice of technology adoption modeling. Taking an experimental
> approach, participants were exposed to one of four vignettes designed to
> simulate either the absence or the presence of warm-glow (specifically,
> extrinsic warm-glow, intrinsic warm-glow, and concurrently extrinsic and
> intrinsic warm-glow). The results revealed that both constructs measured their
> respective forms of warm-glow with two caveats. Firstly, singularly trying to
> evoke extrinsic warm-glow led to only a slight increase in consumer perception
> of extrinsic warm-glow. We attributed this finding to individuals not being
> attracted to technology products that overtly target and seek to satisfy their
> vanity, instead preferring technology that does so in a more subtle way. The
> second is that singularly trying to evoke intrinsic warm-glow also resulted in
> the manifestation of extrinsic warm-glow. Thus, warm-glow appears as a blend of
> extrinsic and intrinsic dimensions. This finding serves to reinforce what has
> already been reported in existing literature regarding warm-glow and the idea
> of impure altruism.

## T01 — The Decency Standard

identified mechanism `perspective_taking` (canonical_v2.1)

### combination evidence (score = min corpus-z)

**1. 2110.05596** [arxiv](https://arxiv.org/abs/2110.05596) — Perspective-taking to Reduce Affective Polarization on Social Media (score 6.155715)

> The intensification of affective polarization worldwide has raised new
> questions about how social media platforms might be further fracturing an
> already-divided public sphere. As opposed to ideological polarization,
> affective polarization is defined less by divergent policy preferences and more
> by strong negative emotions towards opposing political groups, and thus
> arguably poses a formidable threat to rational democratic discourse. We explore
> if prompting perspective-taking on social media platforms can help enhance
> empathy between opposing groups as a first step towards reducing affective
> polarization. Specifically, we deploy a randomized field experiment through a
> browser extension to 1,611 participants on Twitter, which enables participants
> to randomly replace their feeds with those belonging to accounts whose
> political views either agree with or diverge from their own. We find that
> simply exposing participants to "outgroup" feeds enhances engagement, but not
> an understanding of why others hold their political views. On the other hand,
> framing the experience in familiar, empathic terms by prompting participants to
> recall a disagreement with a friend does not affect engagement, but does
> increase their ability to understand opposing views. Our findings illustrate
> how social media platforms might take simple steps that align with business
> objectives to reduce affective polarization.

**2. 2205.12698** [arxiv](https://arxiv.org/abs/2205.12698) — Empathic Conversations: A Multi-level Dataset of Contextualized Conversations (score 6.074254)

> Empathy is a cognitive and emotional reaction to an observed situation of
> others. Empathy has recently attracted interest because it has numerous
> applications in psychology and AI, but it is unclear how different forms of
> empathy (e.g., self-report vs counterpart other-report, concern vs. distress)
> interact with other affective phenomena or demographics like gender and age. To
> better understand this, we created the {\it Empathic Conversations} dataset of
> annotated negative, empathy-eliciting dialogues in which pairs of participants
> converse about news articles. People differ in their perception of the empathy
> of others. These differences are associated with certain characteristics such
> as personality and demographics. Hence, we collected detailed characterization
> of the participants' traits, their self-reported empathetic response to news
> articles, their conversational partner other-report, and turn-by-turn
> third-party assessments of the level of self-disclosure, emotion, and empathy
> expressed. This dataset is the first to present empathy in multiple forms along
> with personal distress, emotion, personality characteristics, and person-level
> demographic information. We present baseline models for predicting some of
> these features from conversations.

**3. 2010.01454** [arxiv](https://arxiv.org/abs/2010.01454) — MIME: MIMicking Emotions for Empathetic Response Generation (score 5.958225)

> Current approaches to empathetic response generation view the set of emotions
> expressed in the input text as a flat structure, where all the emotions are
> treated uniformly. We argue that empathetic responses often mimic the emotion
> of the user to a varying degree, depending on its positivity or negativity and
> content. We show that the consideration of this polarity-based emotion clusters
> and emotional mimicry results in improved empathy and contextual relevance of
> the response as compared to the state-of-the-art. Also, we introduce
> stochasticity into the emotion mixture that yields emotionally more varied
> empathetic responses than the previous work. We demonstrate the importance of
> these factors to empathetic response generation using both automatic- and
> human-based evaluations. The implementation of MIME is publicly available at
> https://github.com/declare-lab/MIME.

**4. 2208.07178** [arxiv](https://arxiv.org/abs/2208.07178) — Computational Empathy Counteracts the Negative Effects of Anger on Creative Problem Solving (score 5.553496)

> How does empathy influence creative problem solving? We introduce a
> computational empathy intervention based on context-specific affective mimicry
> and perspective taking by a virtual agent appearing in the form of a
> well-dressed polar bear. In an online experiment with 1,006 participants
> randomly assigned to an emotion elicitation intervention (with a control
> elicitation condition and anger elicitation condition) and a computational
> empathy intervention (with a control virtual agent and an empathic virtual
> agent), we examine how anger and empathy influence participants' performance in
> solving a word game based on Wordle. We find participants who are assigned to
> the anger elicitation condition perform significantly worse on multiple
> performance metrics than participants assigned to the control condition.
> However, we find the empathic virtual agent counteracts the drop in performance
> induced by the anger condition such that participants assigned to both the
> empathic virtual agent and the anger condition perform no differently than
> participants in the control elicitation condition and significantly better than
> participants assigned to the control virtual agent and the anger elicitation
> condition. While empathy reduces the negative effects of anger, we do not find
> evidence that the empathic virtual agent influences performance of participants
> who are assigned to the control elicitation condition. By introducing a
> framework for computational empathy interventions and conducting a two-by-two
> factorial design randomized experiment, we provide rigorous, empirical evidence
> that computational empathy can counteract the negative effects of anger on
> creative problem solving.

**5. 1908.11706** [arxiv](https://arxiv.org/abs/1908.11706) — The OMG-Empathy Dataset: Evaluating the Impact of Affective Behavior in Storytelling (score 5.470894)

> Processing human affective behavior is important for developing intelligent
> agents that interact with humans in complex interaction scenarios. A large
> number of current approaches that address this problem focus on classifying
> emotion expressions by grouping them into known categories. Such strategies
> neglect, among other aspects, the impact of the affective responses from an
> individual on their interaction partner thus ignoring how people empathize
> towards each other. This is also reflected in the datasets used to train models
> for affective processing tasks. Most of the recent datasets, in particular, the
> ones which capture natural interactions ("in-the-wild" datasets), are designed,
> collected, and annotated based on the recognition of displayed affective
> reactions, ignoring how these displayed or expressed emotions are perceived. In
> this paper, we propose a novel dataset composed of dyadic interactions
> designed, collected and annotated with a focus on measuring the affective
> impact that eight different stories have on the listener. Each video of the
> dataset contains around 5 minutes of interaction where a speaker tells a story
> to a listener. After each interaction, the listener annotated, using a valence
> scale, how the story impacted their affective state, reflecting how they
> empathized with the speaker as well as the story. We also propose different
> evaluation protocols and a baseline that encourages participation in the
> advancement of the field of artificial empathy and emotion contagion.

### semantic nearest (score = raw cosine)

**1. 2403.08372** [arxiv](https://arxiv.org/abs/2403.08372) — Negative Impact of Online Political Incivility on Willingness to See Political Comments (score 0.587693)

> Recently, there has been significant attention on online political
> incivility. While previous research suggests that uncivil political comments
> lead people to be less willing to see more comments on the same issue, two
> critical questions have received limited exploration: (1) Are people exposed to
> uncivil political comments less willing to see other comments from the person
> who posted the uncivil comment?; (2) Are people exposed to uncivil political
> comments less willing to see comments from people who have different thoughts
> than them? To address these questions, the present study conducted a
> preregistered online survey experiment targeting Japanese citizens, focusing on
> the pro- vs anti-Kishida cabinet conflict in Japan. The results show that the
> participants were less willing to see other comments by the person who posted
> the comment when the comment was uncivil than when it was civil. In addition,
> the anti-Kishida participants were less willing to see political opinions
> posted online by people who have different thoughts than them when the comment
> was uncivil than when it was civil, while the participants in the other
> subgroups did not show a similar tendency. These findings suggest that uncivil
> expressions in online political communication might prompt people to avoid
> reading opinions from those who have different thoughts than them, which might
> promote political echo chambers.

**2. 2206.13652** [arxiv](https://arxiv.org/abs/2206.13652) — Reducing Polarization on Abortion, Guns and Immigration: An Experimental Study (score 0.536063)

> We study individuals' willingness to engage with others who hold opposite
> views on polarizing policies. A representative sample of 2,507 Americans are
> given the opportunity to listen to recordings of fellow countrymen and women
> expressing their views on immigration, abortion laws and gun ownership laws. We
> find that most Americans (more than two-thirds) are willing to listen to a view
> opposite to theirs, and a fraction (ten percent) reports changing their views
> as a result. We also test whether emphasizing having common grounds with those
> who think differently helps bridging views. We identify principles the vast
> majority of people agree upon: (1) a set of fundamental human rights, and (2) a
> set of simple behavioral etiquette rules. A random subsample of people are made
> explicitly aware they share common views, either on human rights (one-third of
> the sample) or etiquette rules (another one-third of the sample), before they
> have the opportunity to listen to different views. We find that the treatments
> induce people to adjust their views towards the center on abortion and
> immigration, relative to a control group, thus reducing polarization.

**3. 1005.5718** [arxiv](https://arxiv.org/abs/1005.5718) — Agent-based Social Psychology: from Neurocognitive Processes to Social Data (score 0.534466)

> Moral Foundation Theory states that groups of different observers may rely on
> partially dissimilar sets of moral foundations, thereby reaching different
> moral valuations. The use of functional imaging techniques has revealed a
> spectrum of cognitive styles with respect to the differential handling of novel
> or corroborating information that is correlated to political affiliation. Here
> we characterize the collective behavior of an agent-based model whose inter
> individual interactions due to information exchange in the form of opinions are
> in qualitative agreement with experimental neuroscience data. The main
> conclusion derived connects the existence of diversity in the cognitive
> strategies and statistics of the sets of moral foundations and suggests that
> this connection arises from interactions between agents. Thus a simple
> interacting agent model, whose interactions are in accord with empirical data
> on conformity and learning processes, presents statistical signatures
> consistent with moral judgment patterns of conservatives and liberals as
> obtained by survey studies of social psychology.

**4. 2305.14964** [arxiv](https://arxiv.org/abs/2305.14964) — Detecting Multidimensional Political Incivility on Social Media (score 0.532760)

> The rise of social media has been argued to intensify uncivil and hostile
> online political discourse. Yet, to date, there is a lack of clarity on what
> incivility means in the political sphere. In this work, we utilize a
> multidimensional perspective of political incivility, developed in the fields
> of political science and communication, that differentiates between
> impoliteness and political intolerance. We present state-of-the-art incivility
> detection results using a large dataset of 13K political tweets, collected and
> annotated per this distinction. Applying political incivility detection at
> large-scale, we observe that political incivility demonstrates a highly skewed
> distribution over users, and examine social factors that correlate with
> incivility at subpopulation and user-level. Finally, we propose an approach for
> modeling social context information about the tweet author alongside the tweet
> content, showing that this leads to improved performance on the task of
> political incivility detection. We believe that this latter result holds
> promise for socially-informed text processing in general.

**5. 2310.09618** [arxiv](https://arxiv.org/abs/2310.09618) — Moral consensus and divergence in partisan language use (score 0.528495)

> Polarization has increased substantially in political discourse, contributing
> to a widening partisan divide. In this paper, we analyzed large-scale,
> real-world language use in Reddit communities (294,476,146 comments) and in
> news outlets (6,749,781 articles) to uncover psychological dimensions along
> which partisan language is divided. Using word embedding models that captured
> semantic associations based on co-occurrences of words in vast textual corpora,
> we identified patterns of affective polarization present in natural political
> discourse. We then probed the semantic associations of words related to seven
> political topics (e.g., abortion, immigration) along the dimensions of morality
> (moral-to-immoral), threat (threatening-to-safe), and valence
> (pleasant-to-unpleasant). Across both Reddit communities and news outlets, we
> identified a small but systematic divergence in the moral associations of words
> between text sources with different partisan leanings. Moral associations of
> words were highly correlated between conservative and liberal text sources
> (average $\rho$ = 0.96), but the differences remained reliable to enable us to
> distinguish text sources along partisan lines with above 85% classification
> accuracy. These findings underscore that despite a shared moral understanding
> across the political spectrum, there are consistent differences that shape
> partisan language and potentially exacerbate political polarization. Our
> results, drawn from both informal interactions on social media and curated
> narratives in news outlets, indicate that these trends are widespread.
> Leveraging advanced computational techniques, this research offers a fresh
> perspective that complements traditional methods in political attitudes.

## T04 — Pride in Our Voters

identified mechanism `superordinate_identity` (canonical_v2.1)

### combination evidence (score = min corpus-z)

**1. 1708.03917** [arxiv](https://arxiv.org/abs/1708.03917) — About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes (score 7.289699)

> Polarization between groups is a major topic of contemporary societal debate
> as well as of research into intergroup relations. Formal modelers of opinion
> dynamics try to explain how intergroup polarization can arise from simple first
> principles of interactions within and between groups. Models have been proposed
> in which intergroup attitudes affect social influence in the form of homophily
> or xenophobia, elaborated as fixed tendencies of individuals to interact more
> with in-group members, be more open to influence from in-group members and
> perhaps even distance oneself from attitudes of outgroup members. While these
> models can generate polarization between groups, their underlying assumptions
> curiously neglect a central insight from research on intergroup attitudes.
> Intergroup attitudes are themselves subject to social influence in interactions
> with both in- and outgroup members. I extend an existing model of opinion
> formation with intergroup attitudes, by adding this feedback-effect. I show how
> this changes model predictions about the process and the conditions of
> polarization between groups. In particular, it is demonstrated how the model
> implies that intergroup polarization can become less likely if intergroup
> attitudes change under social influence; and how more complex patterns of
> intergroup relations emerge. Especially, a renegade minority (outgroup-lovers)
> can have a key role in avoiding mutually negative intergroup relations and even
> elicit attitude reversal, resulting in a majority of individuals developing a
> negative attitude towards their in-group and a positive one of the outgroup.
> Interpretations of these theoretical results and directions for future research
> are further discussed.

**2. 2404.02338** [arxiv](https://arxiv.org/abs/2404.02338) — Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting (score 7.161891)

> Social sorting, the alignment of social identities, affiliations, and/or
> preferences with partisan groups, can increase in-party attachment and decrease
> out-party tolerance. We propose that self-presentation afforded by social media
> profiles fosters subjective social sorting by shaping perceptions of alignments
> between non-political and political identifiers. Unlike previous work, we
> evaluate social sorting of naturally occurring, public-facing identifiers in
> social media profiles selected using a bottom-up approach. Using a sample of 50
> million X users collected five times between 2016 and 2018, we identify users
> who define themselves politically and generate networks representing
> simultaneous co-occurrence of identifiers in profiles. We then systematically
> measure the alignment of non-political identifiers along political dimensions,
> revealing alignments that reinforce existing associations, reveal unexpected
> relationships, and reflect online and offline events. We find that while most
> identifiers bridge political divides, social sorting of identifiers along
> political lines is occurring to some degree in X profiles. Our results have
> implications for understanding the role of social media in facilitating (the
> perception of) polarization and polarization mitigation strategies such as
> bridging interventions and algorithms.

**3. 1908.10870** [arxiv](https://arxiv.org/abs/1908.10870) — Intergroup Contact in the Wild: Characterizing Language Differences between Intergroup and Single-group Members in NBA-related Discussion Forums (score 6.171040)

> Intergroup contact has long been considered as an effective strategy to
> reduce prejudice between groups. However, recent studies suggest that exposure
> to opposing groups in online platforms can exacerbate polarization. To further
> understand the behavior of individuals who actively engage in intergroup
> contact in practice, we provide a large-scale observational study of intragroup
> behavioral differences between members with and without intergroup contact. We
> leverage the existing structure of NBA-related discussion forums on Reddit to
> study the context of professional sports. We identify fans of each NBA team as
> members of a group and trace whether they have intergroup contact. Our results
> show that members with intergroup contact use more negative and abusive
> language in their affiliated group than those without such contact, after
> controlling for activity levels. We further quantify different levels of
> intergroup contact and show that there may exist nonlinear mechanisms regarding
> how intergroup contact relates to intragroup behavior. Our findings provide
> complementary evidence to experimental studies in a novel context and also shed
> light on possible reasons for the different outcomes in prior studies.

**4. 1911.10419** [arxiv](https://arxiv.org/abs/1911.10419) — Falling Through the Cracks: Modeling the Formation of Social Category Boundaries (score 5.985785)

> Social categorizations divide people into "us" and "them," often along
> continuous attributes such as political ideology or skin color. This division
> results in both positive consequences, such as a sense of community, and
> negative ones, such as group conflict. Further, individuals in the middle of
> the spectrum can fall through the cracks of this categorization process and are
> seen as out-group by individuals on either side of the spectrum, becoming
> inbetweeners. Here, we propose a quantitative, dynamical-system model that
> studies the joint influence of cognitive and social processes. We model where
> two social groups draw the boundaries between "us" and "them" on a continuous
> attribute. Our model predicts that both groups tend to draw a more restrictive
> boundary than the middle of the spectrum. As a result, each group sees the
> individuals in the middle of the attribute space as an out-group. We test this
> prediction using U.S. political survey data on how political independents are
> perceived by registered party members as well as existing experiments on the
> perception of racially ambiguous faces, and find support.

**5. 1908.08203** [arxiv](https://arxiv.org/abs/1908.08203) — Outgroup Homogeneity Bias Causes Ingroup Favoritism (score 5.873837)

> Ingroup favoritism, the tendency to favor ingroup over outgroup, is often
> explained as a product of intergroup conflict, or correlations between group
> tags and behavior. Such accounts assume that group membership is meaningful,
> whereas human data show that ingroup favoritism occurs even when it confers no
> advantage and groups are transparently arbitrary. Another possibility is that
> ingroup favoritism arises due to perceptual biases like outgroup homogeneity,
> the tendency for humans to have greater difficulty distinguishing outgroup
> members than ingroup ones. We present a prisoner's dilemma model, where
> individuals use Bayesian inference to learn how likely others are to cooperate,
> and then act rationally to maximize expected utility. We show that, when such
> individuals exhibit outgroup homogeneity bias, ingroup favoritism between
> arbitrary groups arises through direct reciprocity. However, this outcome may
> be mitigated by: (1) raising the benefits of cooperation, (2) increasing
> population diversity, and (3) imposing a more restrictive social structure.

### semantic nearest (score = raw cosine)

**1. 2108.05943** [arxiv](https://arxiv.org/abs/2108.05943) — Partisan affect and political outsiders (score 0.615406)

> We examine the effects of introducing a political outsider to the nomination
> process leading to an election. To this end, we develop a sequential game where
> politicians -- insiders and outsiders -- make a platform offer to a party, and
> parties in turn decide which offer to accept; this process conforms the voting
> ballot. Embedded in the evaluation of a party-candidate match is partisan
> affect, a variable comprising the attitudes of voters towards the party.
> Partisan affect may bias the electorate's appraisal of a match in a positive or
> negative way. We characterize the conditions that lead to the nomination of an
> outsider and determine whether her introduction as a potential candidate has
> any effect on the winning policy and on the welfare of voters. We find that the
> victory of an outsider generally leads to policy polarization, and that
> partisan affect has a more significant effect on welfare than ideology
> extremism.

**2. 2310.18553** [arxiv](https://arxiv.org/abs/2310.18553) — Affective Polarization in Social Networks (score 0.589843)

> Affective polarization has grown dramatically in recent years, with surveys
> showing that liberals and conservatives not only disagree on policy issues but
> also dislike and distrust each other. While studies have implicated social
> media in amplifying polarization, there is a lack of agreement on the
> mechanisms driving affective polarization and methods to measure it. Our paper
> addresses these gaps. First, we directly measure affective polarization on
> social media by quantifying the emotional tone of reply interactions between
> users. As predicted by affective polarization, in-group interactions between
> same-partisanship users tend to be positive, while out-group interactions
> between opposite-partisanship users are characterized by negativity and
> toxicity. Second, we show that affective polarization generalizes beyond the
> in-group/out-group dichotomy and can be considered a structural property of
> social networks. Specifically, we show that emotions vary with network distance
> between users, with closer interactions eliciting positive emotions and more
> distant interactions leading to anger, disgust, and toxicity. These findings
> are consistent across diverse datasets and languages, spanning discussions on
> topics such as the Covid-19 pandemic, abortion, and the 2017 French Election.
> Our research provides new insights into the complex social dynamics of
> affective polarization in the digital age and its implications for political
> discourse.

**3. 2308.10862** [arxiv](https://arxiv.org/abs/2308.10862) — Election Polarization: Mapping citizen divisions through elections (score 0.586051)

> Elections can unveil citizens' enthusiasm and discomfort concerning political
> candidates, parties, and issues. While a substantial body of literature studies
> the election outcomes from the perspective of winners and losers, an
> under-explored condition to understand societal divisions emerges from citizen
> voting patterns. Here, we examine the concept of Election Polarization (EP) as
> a measure of citizens' divisions on Election Day. We present an agnostic
> approach that relies exclusively on election data and considers the
> competitiveness of candidates (Between-EP) and their voting dispersion
> throughout a territory (Within-EP). We use both synthetic data and presidential
> election results from France, Chile, and the United States to show that our
> approach successfully identified theoretical expectations of ``polarized''
> elections. Furthermore, we validate its robustness over the election type,
> aggregation scale, use of abstentions/spoilt votes, and the number of
> candidates. Finally, our analysis reveals that state-level Within-EP and
> Between-EP in the U.S. are positively associated with political polarization
> and political interest, respectively, shedding light that EP could potentially
> encompass a simple and reliable measure of quasi-political polarization,
> opening the opportunity of studying this phenomenon both for regional level and
> lower/middle-income countries without electoral surveys.

**4. 2310.09618** [arxiv](https://arxiv.org/abs/2310.09618) — Moral consensus and divergence in partisan language use (score 0.572978)

> Polarization has increased substantially in political discourse, contributing
> to a widening partisan divide. In this paper, we analyzed large-scale,
> real-world language use in Reddit communities (294,476,146 comments) and in
> news outlets (6,749,781 articles) to uncover psychological dimensions along
> which partisan language is divided. Using word embedding models that captured
> semantic associations based on co-occurrences of words in vast textual corpora,
> we identified patterns of affective polarization present in natural political
> discourse. We then probed the semantic associations of words related to seven
> political topics (e.g., abortion, immigration) along the dimensions of morality
> (moral-to-immoral), threat (threatening-to-safe), and valence
> (pleasant-to-unpleasant). Across both Reddit communities and news outlets, we
> identified a small but systematic divergence in the moral associations of words
> between text sources with different partisan leanings. Moral associations of
> words were highly correlated between conservative and liberal text sources
> (average $\rho$ = 0.96), but the differences remained reliable to enable us to
> distinguish text sources along partisan lines with above 85% classification
> accuracy. These findings underscore that despite a shared moral understanding
> across the political spectrum, there are consistent differences that shape
> partisan language and potentially exacerbate political polarization. Our
> results, drawn from both informal interactions on social media and curated
> narratives in news outlets, indicate that these trends are widespread.
> Leveraging advanced computational techniques, this research offers a fresh
> perspective that complements traditional methods in political attitudes.

**5. 2305.08383** [arxiv](https://arxiv.org/abs/2305.08383) — The Impact of Incumbent/Opposition Status and Ideological Similitude on Emotions in Political Manifestos (score 0.572550)

> The study involved the analysis of emotion-associated language in the UK
> Conservative and Labour party general election manifestos between 2000 to 2019.
> While previous research have shown a general correlation between ideological
> positioning and overlap of public policies, there are still conflicting results
> in matters of sentiments in such manifestos. Using new data, we present how
> valence level can be swayed by party status within government with incumbent
> parties presenting a higher frequency in positive emotion-associated words
> while negative emotion-associated words are more prevalent in opposition
> parties. We also demonstrate that parties with ideological similitude use
> positive language prominently further adding to the literature on the
> relationship between sentiments and party status.

## T07 — Someone You Know

identified mechanism `superordinate_identity` (canonical_v2.1)

### combination evidence (score = min corpus-z)

**1. 1708.03917** [arxiv](https://arxiv.org/abs/1708.03917) — About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes (score 7.289699)

> Polarization between groups is a major topic of contemporary societal debate
> as well as of research into intergroup relations. Formal modelers of opinion
> dynamics try to explain how intergroup polarization can arise from simple first
> principles of interactions within and between groups. Models have been proposed
> in which intergroup attitudes affect social influence in the form of homophily
> or xenophobia, elaborated as fixed tendencies of individuals to interact more
> with in-group members, be more open to influence from in-group members and
> perhaps even distance oneself from attitudes of outgroup members. While these
> models can generate polarization between groups, their underlying assumptions
> curiously neglect a central insight from research on intergroup attitudes.
> Intergroup attitudes are themselves subject to social influence in interactions
> with both in- and outgroup members. I extend an existing model of opinion
> formation with intergroup attitudes, by adding this feedback-effect. I show how
> this changes model predictions about the process and the conditions of
> polarization between groups. In particular, it is demonstrated how the model
> implies that intergroup polarization can become less likely if intergroup
> attitudes change under social influence; and how more complex patterns of
> intergroup relations emerge. Especially, a renegade minority (outgroup-lovers)
> can have a key role in avoiding mutually negative intergroup relations and even
> elicit attitude reversal, resulting in a majority of individuals developing a
> negative attitude towards their in-group and a positive one of the outgroup.
> Interpretations of these theoretical results and directions for future research
> are further discussed.

**2. 2404.02338** [arxiv](https://arxiv.org/abs/2404.02338) — Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting (score 7.161891)

> Social sorting, the alignment of social identities, affiliations, and/or
> preferences with partisan groups, can increase in-party attachment and decrease
> out-party tolerance. We propose that self-presentation afforded by social media
> profiles fosters subjective social sorting by shaping perceptions of alignments
> between non-political and political identifiers. Unlike previous work, we
> evaluate social sorting of naturally occurring, public-facing identifiers in
> social media profiles selected using a bottom-up approach. Using a sample of 50
> million X users collected five times between 2016 and 2018, we identify users
> who define themselves politically and generate networks representing
> simultaneous co-occurrence of identifiers in profiles. We then systematically
> measure the alignment of non-political identifiers along political dimensions,
> revealing alignments that reinforce existing associations, reveal unexpected
> relationships, and reflect online and offline events. We find that while most
> identifiers bridge political divides, social sorting of identifiers along
> political lines is occurring to some degree in X profiles. Our results have
> implications for understanding the role of social media in facilitating (the
> perception of) polarization and polarization mitigation strategies such as
> bridging interventions and algorithms.

**3. 1908.10870** [arxiv](https://arxiv.org/abs/1908.10870) — Intergroup Contact in the Wild: Characterizing Language Differences between Intergroup and Single-group Members in NBA-related Discussion Forums (score 6.171040)

> Intergroup contact has long been considered as an effective strategy to
> reduce prejudice between groups. However, recent studies suggest that exposure
> to opposing groups in online platforms can exacerbate polarization. To further
> understand the behavior of individuals who actively engage in intergroup
> contact in practice, we provide a large-scale observational study of intragroup
> behavioral differences between members with and without intergroup contact. We
> leverage the existing structure of NBA-related discussion forums on Reddit to
> study the context of professional sports. We identify fans of each NBA team as
> members of a group and trace whether they have intergroup contact. Our results
> show that members with intergroup contact use more negative and abusive
> language in their affiliated group than those without such contact, after
> controlling for activity levels. We further quantify different levels of
> intergroup contact and show that there may exist nonlinear mechanisms regarding
> how intergroup contact relates to intragroup behavior. Our findings provide
> complementary evidence to experimental studies in a novel context and also shed
> light on possible reasons for the different outcomes in prior studies.

**4. 1911.10419** [arxiv](https://arxiv.org/abs/1911.10419) — Falling Through the Cracks: Modeling the Formation of Social Category Boundaries (score 5.985785)

> Social categorizations divide people into "us" and "them," often along
> continuous attributes such as political ideology or skin color. This division
> results in both positive consequences, such as a sense of community, and
> negative ones, such as group conflict. Further, individuals in the middle of
> the spectrum can fall through the cracks of this categorization process and are
> seen as out-group by individuals on either side of the spectrum, becoming
> inbetweeners. Here, we propose a quantitative, dynamical-system model that
> studies the joint influence of cognitive and social processes. We model where
> two social groups draw the boundaries between "us" and "them" on a continuous
> attribute. Our model predicts that both groups tend to draw a more restrictive
> boundary than the middle of the spectrum. As a result, each group sees the
> individuals in the middle of the attribute space as an out-group. We test this
> prediction using U.S. political survey data on how political independents are
> perceived by registered party members as well as existing experiments on the
> perception of racially ambiguous faces, and find support.

**5. 1908.08203** [arxiv](https://arxiv.org/abs/1908.08203) — Outgroup Homogeneity Bias Causes Ingroup Favoritism (score 5.873837)

> Ingroup favoritism, the tendency to favor ingroup over outgroup, is often
> explained as a product of intergroup conflict, or correlations between group
> tags and behavior. Such accounts assume that group membership is meaningful,
> whereas human data show that ingroup favoritism occurs even when it confers no
> advantage and groups are transparently arbitrary. Another possibility is that
> ingroup favoritism arises due to perceptual biases like outgroup homogeneity,
> the tendency for humans to have greater difficulty distinguishing outgroup
> members than ingroup ones. We present a prisoner's dilemma model, where
> individuals use Bayesian inference to learn how likely others are to cooperate,
> and then act rationally to maximize expected utility. We show that, when such
> individuals exhibit outgroup homogeneity bias, ingroup favoritism between
> arbitrary groups arises through direct reciprocity. However, this outcome may
> be mitigated by: (1) raising the benefits of cooperation, (2) increasing
> population diversity, and (3) imposing a more restrictive social structure.

### semantic nearest (score = raw cosine)

**1. 2108.05943** [arxiv](https://arxiv.org/abs/2108.05943) — Partisan affect and political outsiders (score 0.650033)

> We examine the effects of introducing a political outsider to the nomination
> process leading to an election. To this end, we develop a sequential game where
> politicians -- insiders and outsiders -- make a platform offer to a party, and
> parties in turn decide which offer to accept; this process conforms the voting
> ballot. Embedded in the evaluation of a party-candidate match is partisan
> affect, a variable comprising the attitudes of voters towards the party.
> Partisan affect may bias the electorate's appraisal of a match in a positive or
> negative way. We characterize the conditions that lead to the nomination of an
> outsider and determine whether her introduction as a potential candidate has
> any effect on the winning policy and on the welfare of voters. We find that the
> victory of an outsider generally leads to policy polarization, and that
> partisan affect has a more significant effect on welfare than ideology
> extremism.

**2. 2404.02338** [arxiv](https://arxiv.org/abs/2404.02338) — Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting (score 0.599679)

> Social sorting, the alignment of social identities, affiliations, and/or
> preferences with partisan groups, can increase in-party attachment and decrease
> out-party tolerance. We propose that self-presentation afforded by social media
> profiles fosters subjective social sorting by shaping perceptions of alignments
> between non-political and political identifiers. Unlike previous work, we
> evaluate social sorting of naturally occurring, public-facing identifiers in
> social media profiles selected using a bottom-up approach. Using a sample of 50
> million X users collected five times between 2016 and 2018, we identify users
> who define themselves politically and generate networks representing
> simultaneous co-occurrence of identifiers in profiles. We then systematically
> measure the alignment of non-political identifiers along political dimensions,
> revealing alignments that reinforce existing associations, reveal unexpected
> relationships, and reflect online and offline events. We find that while most
> identifiers bridge political divides, social sorting of identifiers along
> political lines is occurring to some degree in X profiles. Our results have
> implications for understanding the role of social media in facilitating (the
> perception of) polarization and polarization mitigation strategies such as
> bridging interventions and algorithms.

**3. 1409.7254** [arxiv](https://arxiv.org/abs/1409.7254) — Partisan Sharing: Facebook Evidence and Societal Consequences (score 0.590858)

> The hypothesis of selective exposure assumes that people seek out information
> that supports their views and eschew information that conflicts with their
> beliefs, and that has negative consequences on our society. Few researchers
> have recently found counter evidence of selective exposure in social media:
> users are exposed to politically diverse articles. No work has looked at what
> happens after exposure, particularly how individuals react to such exposure,
> though. Users might well be exposed to diverse articles but share only the
> partisan ones. To test this, we study partisan sharing on Facebook: the
> tendency for users to predominantly share like-minded news articles and avoid
> conflicting ones. We verified four main hypotheses. That is, whether partisan
> sharing: 1) exists at all; 2) changes across individuals (e.g., depending on
> their interest in politics); 3) changes over time (e.g., around elections); and
> 4) changes depending on perceived importance of topics. We indeed find strong
> evidence for partisan sharing. To test whether it has any consequence in the
> real world, we built a web application for BBC viewers of a popular political
> program, resulting in a controlled experiment involving more than 70
> individuals. Based on what they share and on survey data, we find that partisan
> sharing has negative consequences: distorted perception of reality. However, we
> do also find positive aspects of partisan sharing: it is associated with people
> who are more knowledgeable about politics and engage more with it as they are
> more likely to vote in the general elections.

**4. 2108.06830** [arxiv](https://arxiv.org/abs/2108.06830) — 'Walking Into a Fire Hoping You Don't Catch': Strategies and Designs to Facilitate Cross-Partisan Online Discussions (score 0.578110)

> While cross-partisan conversations are central to a vibrant democracy, these
> are hard conversations to have, especially in the United States amidst
> unprecedented levels of partisan animosity. Such interactions often devolve
> into name-calling and personal attacks. We report on a qualitative study of 17
> US residents who have engaged with outpartisans on Reddit, to understand their
> expectations and the strategies they adopt in such interactions. We find that
> users have multiple, sometimes contradictory expectations of these
> conversations, ranging from deliberative discussions to entertainment and
> banter, which adds to the challenge of finding conversations they like. Through
> experience, users have refined multiple strategies to foster good
> cross-partisan engagement. Contrary to offline settings where knowing about the
> interlocutor can help manage disagreements, on Reddit, some users look to
> actively learn as little as possible about their outpartisan interlocutors for
> fear that such information may bias their interactions. Through design probes
> about hypothetical features intended to reduce partisan hostility, we find that
> users are actually open to knowing certain kinds of information about their
> interlocutors, such as non-political subreddits that they both participate in,
> and to having that information made visible to their interlocutors. However,
> making other information visible, such as the other subreddits that they
> participate in or previous comments they posted, though potentially humanizing,
> raises concerns around privacy and misuse of that information for personal
> attacks.

**5. 1503.07711** [arxiv](https://arxiv.org/abs/1503.07711) — Ideological and Temporal Components of Network Polarization in Online Political Participatory Media (score 0.567516)

> Political polarization is traditionally analyzed through the ideological
> stances of groups and parties, but it also has a behavioral component that
> manifests in the interactions between individuals. We present an empirical
> analysis of the digital traces of politicians in politnetz.ch, a Swiss online
> platform focused on political activity, in which politicians interact by
> creating support links, comments, and likes. We analyze network polarization as
> the level of intra- party cohesion with respect to inter-party connectivity,
> finding that supports show a very strongly polarized structure with respect to
> party alignment. The analysis of this multiplex network shows that each layer
> of interaction contains relevant information, where comment groups follow
> topics related to Swiss politics. Our analysis reveals that polarization in the
> layer of likes evolves in time, increasing close to the federal elections of
> 2011. Furthermore, we analyze the internal social network of each party through
> metrics related to hierarchical structures, information efficiency, and social
> resilience. Our results suggest that the online social structure of a party is
> related to its ideology, and reveal that the degree of connectivity across two
> parties increases when they are close in the ideological space of a multi-party
> system.

## T08 — They Don't Dislike You Either

identified mechanism `perspective_taking` (canonical_v2.1)

### combination evidence (score = min corpus-z)

**1. 2110.05596** [arxiv](https://arxiv.org/abs/2110.05596) — Perspective-taking to Reduce Affective Polarization on Social Media (score 6.155715)

> The intensification of affective polarization worldwide has raised new
> questions about how social media platforms might be further fracturing an
> already-divided public sphere. As opposed to ideological polarization,
> affective polarization is defined less by divergent policy preferences and more
> by strong negative emotions towards opposing political groups, and thus
> arguably poses a formidable threat to rational democratic discourse. We explore
> if prompting perspective-taking on social media platforms can help enhance
> empathy between opposing groups as a first step towards reducing affective
> polarization. Specifically, we deploy a randomized field experiment through a
> browser extension to 1,611 participants on Twitter, which enables participants
> to randomly replace their feeds with those belonging to accounts whose
> political views either agree with or diverge from their own. We find that
> simply exposing participants to "outgroup" feeds enhances engagement, but not
> an understanding of why others hold their political views. On the other hand,
> framing the experience in familiar, empathic terms by prompting participants to
> recall a disagreement with a friend does not affect engagement, but does
> increase their ability to understand opposing views. Our findings illustrate
> how social media platforms might take simple steps that align with business
> objectives to reduce affective polarization.

**2. 2205.12698** [arxiv](https://arxiv.org/abs/2205.12698) — Empathic Conversations: A Multi-level Dataset of Contextualized Conversations (score 6.074254)

> Empathy is a cognitive and emotional reaction to an observed situation of
> others. Empathy has recently attracted interest because it has numerous
> applications in psychology and AI, but it is unclear how different forms of
> empathy (e.g., self-report vs counterpart other-report, concern vs. distress)
> interact with other affective phenomena or demographics like gender and age. To
> better understand this, we created the {\it Empathic Conversations} dataset of
> annotated negative, empathy-eliciting dialogues in which pairs of participants
> converse about news articles. People differ in their perception of the empathy
> of others. These differences are associated with certain characteristics such
> as personality and demographics. Hence, we collected detailed characterization
> of the participants' traits, their self-reported empathetic response to news
> articles, their conversational partner other-report, and turn-by-turn
> third-party assessments of the level of self-disclosure, emotion, and empathy
> expressed. This dataset is the first to present empathy in multiple forms along
> with personal distress, emotion, personality characteristics, and person-level
> demographic information. We present baseline models for predicting some of
> these features from conversations.

**3. 2010.01454** [arxiv](https://arxiv.org/abs/2010.01454) — MIME: MIMicking Emotions for Empathetic Response Generation (score 5.958225)

> Current approaches to empathetic response generation view the set of emotions
> expressed in the input text as a flat structure, where all the emotions are
> treated uniformly. We argue that empathetic responses often mimic the emotion
> of the user to a varying degree, depending on its positivity or negativity and
> content. We show that the consideration of this polarity-based emotion clusters
> and emotional mimicry results in improved empathy and contextual relevance of
> the response as compared to the state-of-the-art. Also, we introduce
> stochasticity into the emotion mixture that yields emotionally more varied
> empathetic responses than the previous work. We demonstrate the importance of
> these factors to empathetic response generation using both automatic- and
> human-based evaluations. The implementation of MIME is publicly available at
> https://github.com/declare-lab/MIME.

**4. 2208.07178** [arxiv](https://arxiv.org/abs/2208.07178) — Computational Empathy Counteracts the Negative Effects of Anger on Creative Problem Solving (score 5.553496)

> How does empathy influence creative problem solving? We introduce a
> computational empathy intervention based on context-specific affective mimicry
> and perspective taking by a virtual agent appearing in the form of a
> well-dressed polar bear. In an online experiment with 1,006 participants
> randomly assigned to an emotion elicitation intervention (with a control
> elicitation condition and anger elicitation condition) and a computational
> empathy intervention (with a control virtual agent and an empathic virtual
> agent), we examine how anger and empathy influence participants' performance in
> solving a word game based on Wordle. We find participants who are assigned to
> the anger elicitation condition perform significantly worse on multiple
> performance metrics than participants assigned to the control condition.
> However, we find the empathic virtual agent counteracts the drop in performance
> induced by the anger condition such that participants assigned to both the
> empathic virtual agent and the anger condition perform no differently than
> participants in the control elicitation condition and significantly better than
> participants assigned to the control virtual agent and the anger elicitation
> condition. While empathy reduces the negative effects of anger, we do not find
> evidence that the empathic virtual agent influences performance of participants
> who are assigned to the control elicitation condition. By introducing a
> framework for computational empathy interventions and conducting a two-by-two
> factorial design randomized experiment, we provide rigorous, empirical evidence
> that computational empathy can counteract the negative effects of anger on
> creative problem solving.

**5. 1908.11706** [arxiv](https://arxiv.org/abs/1908.11706) — The OMG-Empathy Dataset: Evaluating the Impact of Affective Behavior in Storytelling (score 5.470894)

> Processing human affective behavior is important for developing intelligent
> agents that interact with humans in complex interaction scenarios. A large
> number of current approaches that address this problem focus on classifying
> emotion expressions by grouping them into known categories. Such strategies
> neglect, among other aspects, the impact of the affective responses from an
> individual on their interaction partner thus ignoring how people empathize
> towards each other. This is also reflected in the datasets used to train models
> for affective processing tasks. Most of the recent datasets, in particular, the
> ones which capture natural interactions ("in-the-wild" datasets), are designed,
> collected, and annotated based on the recognition of displayed affective
> reactions, ignoring how these displayed or expressed emotions are perceived. In
> this paper, we propose a novel dataset composed of dyadic interactions
> designed, collected and annotated with a focus on measuring the affective
> impact that eight different stories have on the listener. Each video of the
> dataset contains around 5 minutes of interaction where a speaker tells a story
> to a listener. After each interaction, the listener annotated, using a valence
> scale, how the story impacted their affective state, reflecting how they
> empathized with the speaker as well as the story. We also propose different
> evaluation protocols and a baseline that encourages participation in the
> advancement of the field of artificial empathy and emotion contagion.

### semantic nearest (score = raw cosine)

**1. 2108.05943** [arxiv](https://arxiv.org/abs/2108.05943) — Partisan affect and political outsiders (score 0.595724)

> We examine the effects of introducing a political outsider to the nomination
> process leading to an election. To this end, we develop a sequential game where
> politicians -- insiders and outsiders -- make a platform offer to a party, and
> parties in turn decide which offer to accept; this process conforms the voting
> ballot. Embedded in the evaluation of a party-candidate match is partisan
> affect, a variable comprising the attitudes of voters towards the party.
> Partisan affect may bias the electorate's appraisal of a match in a positive or
> negative way. We characterize the conditions that lead to the nomination of an
> outsider and determine whether her introduction as a potential candidate has
> any effect on the winning policy and on the welfare of voters. We find that the
> victory of an outsider generally leads to policy polarization, and that
> partisan affect has a more significant effect on welfare than ideology
> extremism.

**2. 2310.18553** [arxiv](https://arxiv.org/abs/2310.18553) — Affective Polarization in Social Networks (score 0.592858)

> Affective polarization has grown dramatically in recent years, with surveys
> showing that liberals and conservatives not only disagree on policy issues but
> also dislike and distrust each other. While studies have implicated social
> media in amplifying polarization, there is a lack of agreement on the
> mechanisms driving affective polarization and methods to measure it. Our paper
> addresses these gaps. First, we directly measure affective polarization on
> social media by quantifying the emotional tone of reply interactions between
> users. As predicted by affective polarization, in-group interactions between
> same-partisanship users tend to be positive, while out-group interactions
> between opposite-partisanship users are characterized by negativity and
> toxicity. Second, we show that affective polarization generalizes beyond the
> in-group/out-group dichotomy and can be considered a structural property of
> social networks. Specifically, we show that emotions vary with network distance
> between users, with closer interactions eliciting positive emotions and more
> distant interactions leading to anger, disgust, and toxicity. These findings
> are consistent across diverse datasets and languages, spanning discussions on
> topics such as the Covid-19 pandemic, abortion, and the 2017 French Election.
> Our research provides new insights into the complex social dynamics of
> affective polarization in the digital age and its implications for political
> discourse.

**3. 2108.06830** [arxiv](https://arxiv.org/abs/2108.06830) — 'Walking Into a Fire Hoping You Don't Catch': Strategies and Designs to Facilitate Cross-Partisan Online Discussions (score 0.589449)

> While cross-partisan conversations are central to a vibrant democracy, these
> are hard conversations to have, especially in the United States amidst
> unprecedented levels of partisan animosity. Such interactions often devolve
> into name-calling and personal attacks. We report on a qualitative study of 17
> US residents who have engaged with outpartisans on Reddit, to understand their
> expectations and the strategies they adopt in such interactions. We find that
> users have multiple, sometimes contradictory expectations of these
> conversations, ranging from deliberative discussions to entertainment and
> banter, which adds to the challenge of finding conversations they like. Through
> experience, users have refined multiple strategies to foster good
> cross-partisan engagement. Contrary to offline settings where knowing about the
> interlocutor can help manage disagreements, on Reddit, some users look to
> actively learn as little as possible about their outpartisan interlocutors for
> fear that such information may bias their interactions. Through design probes
> about hypothetical features intended to reduce partisan hostility, we find that
> users are actually open to knowing certain kinds of information about their
> interlocutors, such as non-political subreddits that they both participate in,
> and to having that information made visible to their interlocutors. However,
> making other information visible, such as the other subreddits that they
> participate in or previous comments they posted, though potentially humanizing,
> raises concerns around privacy and misuse of that information for personal
> attacks.

**4. 2310.09618** [arxiv](https://arxiv.org/abs/2310.09618) — Moral consensus and divergence in partisan language use (score 0.585062)

> Polarization has increased substantially in political discourse, contributing
> to a widening partisan divide. In this paper, we analyzed large-scale,
> real-world language use in Reddit communities (294,476,146 comments) and in
> news outlets (6,749,781 articles) to uncover psychological dimensions along
> which partisan language is divided. Using word embedding models that captured
> semantic associations based on co-occurrences of words in vast textual corpora,
> we identified patterns of affective polarization present in natural political
> discourse. We then probed the semantic associations of words related to seven
> political topics (e.g., abortion, immigration) along the dimensions of morality
> (moral-to-immoral), threat (threatening-to-safe), and valence
> (pleasant-to-unpleasant). Across both Reddit communities and news outlets, we
> identified a small but systematic divergence in the moral associations of words
> between text sources with different partisan leanings. Moral associations of
> words were highly correlated between conservative and liberal text sources
> (average $\rho$ = 0.96), but the differences remained reliable to enable us to
> distinguish text sources along partisan lines with above 85% classification
> accuracy. These findings underscore that despite a shared moral understanding
> across the political spectrum, there are consistent differences that shape
> partisan language and potentially exacerbate political polarization. Our
> results, drawn from both informal interactions on social media and curated
> narratives in news outlets, indicate that these trends are widespread.
> Leveraging advanced computational techniques, this research offers a fresh
> perspective that complements traditional methods in political attitudes.

**5. 2307.16359** [arxiv](https://arxiv.org/abs/2307.16359) — Discerning media bias within a network of political allies and opponents: Disruption by partisans (score 0.577121)

> An individual's opinions about media bias derive from their own independent
> assessment of media outputs combined with peer pressure from networked
> political allies and opponents. Here we generalize previous idealized,
> probabilistic models of the perception formation process, based on a network of
> Bayesian learners inferring the bias of a coin, by introducing obdurate agents
> (partisans), whose opinions stay fixed. It is found that even one partisan
> destabilizes an allies-only network, stopping it from achieving asymptotic
> learning and forcing persuadable agents to vacillate indefinitely (turbulent
> nonconvergence) between the true coin bias $\theta_0$ and the partisan's belief
> $\theta_{\rm p}$. The dwell time $t_{\rm d}$ at the partisan's belief
> increases, as the partisan fraction $f$ increases, and decreases, when multiple
> partisans disagree amongst themselves. In opponents-only networks, asymptotic
> learning occurs, whether or not partisans are present. However, the
> counterintuitive tendency to reach wrong conclusions first, identified in
> previous work with zero partisans, does not persist in general for $\theta_0
> \neq \theta_{\rm p}$ in complete networks; it is a property of sparsely
> connected systems (e.g.\ Barab\'{a}si-Albert networks with attachment parameter
> $\lesssim 10$). In mixed networks containing allies and opponents, partisans
> drive counterintuitive outcomes, which depend sensitively, on where they
> reside. A strongly balanced triad exhibits intermittency with a partisan
> (sudden transitions between long intervals of static beliefs and turbulent
> nonconvergence) and asymptotic learning without a partisan.

## T11 — Lunar Alignment and Partisan Resonance

identified mechanism `superordinate_identity` (v2.1_identified_posthoc)

### combination evidence (score = min corpus-z)

**1. 1708.03917** [arxiv](https://arxiv.org/abs/1708.03917) — About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes (score 7.289699)

> Polarization between groups is a major topic of contemporary societal debate
> as well as of research into intergroup relations. Formal modelers of opinion
> dynamics try to explain how intergroup polarization can arise from simple first
> principles of interactions within and between groups. Models have been proposed
> in which intergroup attitudes affect social influence in the form of homophily
> or xenophobia, elaborated as fixed tendencies of individuals to interact more
> with in-group members, be more open to influence from in-group members and
> perhaps even distance oneself from attitudes of outgroup members. While these
> models can generate polarization between groups, their underlying assumptions
> curiously neglect a central insight from research on intergroup attitudes.
> Intergroup attitudes are themselves subject to social influence in interactions
> with both in- and outgroup members. I extend an existing model of opinion
> formation with intergroup attitudes, by adding this feedback-effect. I show how
> this changes model predictions about the process and the conditions of
> polarization between groups. In particular, it is demonstrated how the model
> implies that intergroup polarization can become less likely if intergroup
> attitudes change under social influence; and how more complex patterns of
> intergroup relations emerge. Especially, a renegade minority (outgroup-lovers)
> can have a key role in avoiding mutually negative intergroup relations and even
> elicit attitude reversal, resulting in a majority of individuals developing a
> negative attitude towards their in-group and a positive one of the outgroup.
> Interpretations of these theoretical results and directions for future research
> are further discussed.

**2. 2404.02338** [arxiv](https://arxiv.org/abs/2404.02338) — Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting (score 7.161891)

> Social sorting, the alignment of social identities, affiliations, and/or
> preferences with partisan groups, can increase in-party attachment and decrease
> out-party tolerance. We propose that self-presentation afforded by social media
> profiles fosters subjective social sorting by shaping perceptions of alignments
> between non-political and political identifiers. Unlike previous work, we
> evaluate social sorting of naturally occurring, public-facing identifiers in
> social media profiles selected using a bottom-up approach. Using a sample of 50
> million X users collected five times between 2016 and 2018, we identify users
> who define themselves politically and generate networks representing
> simultaneous co-occurrence of identifiers in profiles. We then systematically
> measure the alignment of non-political identifiers along political dimensions,
> revealing alignments that reinforce existing associations, reveal unexpected
> relationships, and reflect online and offline events. We find that while most
> identifiers bridge political divides, social sorting of identifiers along
> political lines is occurring to some degree in X profiles. Our results have
> implications for understanding the role of social media in facilitating (the
> perception of) polarization and polarization mitigation strategies such as
> bridging interventions and algorithms.

**3. 1908.10870** [arxiv](https://arxiv.org/abs/1908.10870) — Intergroup Contact in the Wild: Characterizing Language Differences between Intergroup and Single-group Members in NBA-related Discussion Forums (score 6.171040)

> Intergroup contact has long been considered as an effective strategy to
> reduce prejudice between groups. However, recent studies suggest that exposure
> to opposing groups in online platforms can exacerbate polarization. To further
> understand the behavior of individuals who actively engage in intergroup
> contact in practice, we provide a large-scale observational study of intragroup
> behavioral differences between members with and without intergroup contact. We
> leverage the existing structure of NBA-related discussion forums on Reddit to
> study the context of professional sports. We identify fans of each NBA team as
> members of a group and trace whether they have intergroup contact. Our results
> show that members with intergroup contact use more negative and abusive
> language in their affiliated group than those without such contact, after
> controlling for activity levels. We further quantify different levels of
> intergroup contact and show that there may exist nonlinear mechanisms regarding
> how intergroup contact relates to intragroup behavior. Our findings provide
> complementary evidence to experimental studies in a novel context and also shed
> light on possible reasons for the different outcomes in prior studies.

**4. 1911.10419** [arxiv](https://arxiv.org/abs/1911.10419) — Falling Through the Cracks: Modeling the Formation of Social Category Boundaries (score 5.985785)

> Social categorizations divide people into "us" and "them," often along
> continuous attributes such as political ideology or skin color. This division
> results in both positive consequences, such as a sense of community, and
> negative ones, such as group conflict. Further, individuals in the middle of
> the spectrum can fall through the cracks of this categorization process and are
> seen as out-group by individuals on either side of the spectrum, becoming
> inbetweeners. Here, we propose a quantitative, dynamical-system model that
> studies the joint influence of cognitive and social processes. We model where
> two social groups draw the boundaries between "us" and "them" on a continuous
> attribute. Our model predicts that both groups tend to draw a more restrictive
> boundary than the middle of the spectrum. As a result, each group sees the
> individuals in the middle of the attribute space as an out-group. We test this
> prediction using U.S. political survey data on how political independents are
> perceived by registered party members as well as existing experiments on the
> perception of racially ambiguous faces, and find support.

**5. 1908.08203** [arxiv](https://arxiv.org/abs/1908.08203) — Outgroup Homogeneity Bias Causes Ingroup Favoritism (score 5.873837)

> Ingroup favoritism, the tendency to favor ingroup over outgroup, is often
> explained as a product of intergroup conflict, or correlations between group
> tags and behavior. Such accounts assume that group membership is meaningful,
> whereas human data show that ingroup favoritism occurs even when it confers no
> advantage and groups are transparently arbitrary. Another possibility is that
> ingroup favoritism arises due to perceptual biases like outgroup homogeneity,
> the tendency for humans to have greater difficulty distinguishing outgroup
> members than ingroup ones. We present a prisoner's dilemma model, where
> individuals use Bayesian inference to learn how likely others are to cooperate,
> and then act rationally to maximize expected utility. We show that, when such
> individuals exhibit outgroup homogeneity bias, ingroup favoritism between
> arbitrary groups arises through direct reciprocity. However, this outcome may
> be mitigated by: (1) raising the benefits of cooperation, (2) increasing
> population diversity, and (3) imposing a more restrictive social structure.

### semantic nearest (score = raw cosine)

**1. 2010.15669** [arxiv](https://arxiv.org/abs/2010.15669) — Using Twitter to Analyze Political Polarization During National Crises (score 0.595149)

> Democrats and Republicans have seemed to grow apart in the past three
> decades. Since the United States as we know it today is undeniably bipartisan,
> this phenomenon would not appear as a surprise to most. However, there are
> triggers which can cause spikes in disagreements between Democrats and
> Republicans at a higher rate than how the two parties have been growing apart
> gradually over time. This study has analyzed the idea that national events
> which generally are detrimental to all individuals can be one of those
> triggers. By testing polarization before and after three events (Hurricane
> Sandy [2012], N. Korea Missile Test Surge [2019], COVID-19 [2020]) using
> Twitter data, we show that a measurable spike in polarization occurs between
> the Democrat and Republican party. In order to measure polarization, sentiments
> of Twitter users aligned to the Democrat and Republican parties are compared on
> identical entities (events, people, locations, etc.). Using hundreds of
> thousands of data samples, a 2.8% increase in polarization was measured during
> times of crisis compared to times where no crises were occurring. Regardless of
> the reasoning that the gap between political parties can increase so much
> during times of suffering and stress, it is definitely alarming to see that
> among other aspects of life, the partisan gap worsens during detrimental
> national events.

**2. 2109.13129** [arxiv](https://arxiv.org/abs/2109.13129) — Disentangling positive and negative partisanship in social media interactions using a coevolving latent space network with attractors model (score 0.587283)

> We develop a broadly applicable class of coevolving latent space network with
> attractors (CLSNA) models, where nodes represent individual social actors
> assumed to lie in an unknown latent space, edges represent the presence of a
> specified interaction between actors, and attractors are added in the latent
> level to capture the notion of attractive and repulsive forces. We apply the
> CLSNA models to understand the dynamics of partisan polarization on social
> media, where we expect Republicans and Democrats to increasingly interact with
> their own party and disengage with the opposing party. Using longitudinal
> social networks from the social media platforms Twitter and Reddit, we
> investigate the relative contributions of positive (attractive) and negative
> (repulsive) forces among political elites and the public, respectively. Our
> goals are to disentangle the positive and negative forces within and between
> parties and explore if and how they change over time. Our analysis confirms the
> existence of partisan polarization in social media interactions among both
> political elites and the public. Moreover, while positive partisanship is the
> driving force of interactions across the full periods of study for both the
> public and Democratic elites, negative partisanship has come to dominate
> Republican elites' interactions since the run-up to the 2016 presidential
> election.

**3. 2310.09618** [arxiv](https://arxiv.org/abs/2310.09618) — Moral consensus and divergence in partisan language use (score 0.565053)

> Polarization has increased substantially in political discourse, contributing
> to a widening partisan divide. In this paper, we analyzed large-scale,
> real-world language use in Reddit communities (294,476,146 comments) and in
> news outlets (6,749,781 articles) to uncover psychological dimensions along
> which partisan language is divided. Using word embedding models that captured
> semantic associations based on co-occurrences of words in vast textual corpora,
> we identified patterns of affective polarization present in natural political
> discourse. We then probed the semantic associations of words related to seven
> political topics (e.g., abortion, immigration) along the dimensions of morality
> (moral-to-immoral), threat (threatening-to-safe), and valence
> (pleasant-to-unpleasant). Across both Reddit communities and news outlets, we
> identified a small but systematic divergence in the moral associations of words
> between text sources with different partisan leanings. Moral associations of
> words were highly correlated between conservative and liberal text sources
> (average $\rho$ = 0.96), but the differences remained reliable to enable us to
> distinguish text sources along partisan lines with above 85% classification
> accuracy. These findings underscore that despite a shared moral understanding
> across the political spectrum, there are consistent differences that shape
> partisan language and potentially exacerbate political polarization. Our
> results, drawn from both informal interactions on social media and curated
> narratives in news outlets, indicate that these trends are widespread.
> Leveraging advanced computational techniques, this research offers a fresh
> perspective that complements traditional methods in political attitudes.

**4. 2403.16940** [arxiv](https://arxiv.org/abs/2403.16940) — Dynamics of Affective Polarization: From Consensus to Partisan Divides (score 0.545200)

> Politically divided societies are also often divided emotionally: people like
> and trust those with similar political views (in-group favoritism) while
> disliking and distrusting those with different views (out-group animosity).
> This phenomenon, called affective polarization, influences individual
> decisions, including seemingly apolitical choices such as whether to wear a
> mask or what car to buy. We present a dynamical model of decision-making in an
> affectively polarized society, identifying three potential global outcomes
> separated by a sharp boundary in the parameter space: consensus, partisan
> polarization, and non-partisan polarization. Analysis reveals that larger
> out-group animosity compared to in-group favoritism, i.e. more hate than love,
> is sufficient for polarization, while larger in-group favoritism compared to
> out-group animosity, i.e., more love than hate, is necessary for consensus. We
> also show that, counter-intuitively, increasing cross-party connections
> facilitates polarization, and that by emphasizing partisan differences, mass
> media creates self-fulfilling prophecies that lead to polarization. Affective
> polarization also creates tipping points in the opinion landscape where one
> group suddenly reverses their trends. Our findings aid in understanding and
> addressing the cascading effects of affective polarization, offering insights
> for strategies to mitigate polarization.

**5. 1810.11489** [arxiv](https://arxiv.org/abs/1810.11489) — Negative Representation and Instability in Democratic Elections (score 0.544216)

> The challenge of understanding the collective behaviors of social systems can
> benefit from methods and concepts from physics [1-6], not because humans are
> similar to electrons, but because certain large-scale behaviors can be
> understood without an understanding of the small-scale details [7], in much the
> same way that sound waves can be understood without an understanding of atoms.
> Democratic elections are one such behavior. Over the past few decades,
> physicists have explored scaling patterns in voting and the dynamics of
> political opinion formation, e.g. [8-13]. Here, we define the concepts of
> negative representation, in which a shift in electorate opinions produces a
> shift in the election outcome in the opposite direction, and electoral
> instability, in which an arbitrarily small change in electorate opinions can
> dramatically swing the election outcome, and prove that unstable elections
> necessarily contain negatively represented opinions. Furthermore, in the
> presence of low voter turnout, increasing polarization of the electorate can
> drive elections through a transition from a stable to an unstable regime,
> analogous to the phase transition by which some materials become ferromagnetic
> below their critical temperatures. Empirical data suggest that United States
> presidential elections underwent such a phase transition in the 1970s and have
> since become increasingly unstable.

## T12 — Unseen Subliminal Numbers for Peace

identified mechanism `superordinate_identity` (v2.1_identified_posthoc)

### combination evidence (score = min corpus-z)

**1. 1708.03917** [arxiv](https://arxiv.org/abs/1708.03917) — About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes (score 7.289699)

> Polarization between groups is a major topic of contemporary societal debate
> as well as of research into intergroup relations. Formal modelers of opinion
> dynamics try to explain how intergroup polarization can arise from simple first
> principles of interactions within and between groups. Models have been proposed
> in which intergroup attitudes affect social influence in the form of homophily
> or xenophobia, elaborated as fixed tendencies of individuals to interact more
> with in-group members, be more open to influence from in-group members and
> perhaps even distance oneself from attitudes of outgroup members. While these
> models can generate polarization between groups, their underlying assumptions
> curiously neglect a central insight from research on intergroup attitudes.
> Intergroup attitudes are themselves subject to social influence in interactions
> with both in- and outgroup members. I extend an existing model of opinion
> formation with intergroup attitudes, by adding this feedback-effect. I show how
> this changes model predictions about the process and the conditions of
> polarization between groups. In particular, it is demonstrated how the model
> implies that intergroup polarization can become less likely if intergroup
> attitudes change under social influence; and how more complex patterns of
> intergroup relations emerge. Especially, a renegade minority (outgroup-lovers)
> can have a key role in avoiding mutually negative intergroup relations and even
> elicit attitude reversal, resulting in a majority of individuals developing a
> negative attitude towards their in-group and a positive one of the outgroup.
> Interpretations of these theoretical results and directions for future research
> are further discussed.

**2. 2404.02338** [arxiv](https://arxiv.org/abs/2404.02338) — Why do people think liberals drink lattes? How social media afforded self-presentation can shape subjective social sorting (score 7.161891)

> Social sorting, the alignment of social identities, affiliations, and/or
> preferences with partisan groups, can increase in-party attachment and decrease
> out-party tolerance. We propose that self-presentation afforded by social media
> profiles fosters subjective social sorting by shaping perceptions of alignments
> between non-political and political identifiers. Unlike previous work, we
> evaluate social sorting of naturally occurring, public-facing identifiers in
> social media profiles selected using a bottom-up approach. Using a sample of 50
> million X users collected five times between 2016 and 2018, we identify users
> who define themselves politically and generate networks representing
> simultaneous co-occurrence of identifiers in profiles. We then systematically
> measure the alignment of non-political identifiers along political dimensions,
> revealing alignments that reinforce existing associations, reveal unexpected
> relationships, and reflect online and offline events. We find that while most
> identifiers bridge political divides, social sorting of identifiers along
> political lines is occurring to some degree in X profiles. Our results have
> implications for understanding the role of social media in facilitating (the
> perception of) polarization and polarization mitigation strategies such as
> bridging interventions and algorithms.

**3. 1908.10870** [arxiv](https://arxiv.org/abs/1908.10870) — Intergroup Contact in the Wild: Characterizing Language Differences between Intergroup and Single-group Members in NBA-related Discussion Forums (score 6.171040)

> Intergroup contact has long been considered as an effective strategy to
> reduce prejudice between groups. However, recent studies suggest that exposure
> to opposing groups in online platforms can exacerbate polarization. To further
> understand the behavior of individuals who actively engage in intergroup
> contact in practice, we provide a large-scale observational study of intragroup
> behavioral differences between members with and without intergroup contact. We
> leverage the existing structure of NBA-related discussion forums on Reddit to
> study the context of professional sports. We identify fans of each NBA team as
> members of a group and trace whether they have intergroup contact. Our results
> show that members with intergroup contact use more negative and abusive
> language in their affiliated group than those without such contact, after
> controlling for activity levels. We further quantify different levels of
> intergroup contact and show that there may exist nonlinear mechanisms regarding
> how intergroup contact relates to intragroup behavior. Our findings provide
> complementary evidence to experimental studies in a novel context and also shed
> light on possible reasons for the different outcomes in prior studies.

**4. 1911.10419** [arxiv](https://arxiv.org/abs/1911.10419) — Falling Through the Cracks: Modeling the Formation of Social Category Boundaries (score 5.985785)

> Social categorizations divide people into "us" and "them," often along
> continuous attributes such as political ideology or skin color. This division
> results in both positive consequences, such as a sense of community, and
> negative ones, such as group conflict. Further, individuals in the middle of
> the spectrum can fall through the cracks of this categorization process and are
> seen as out-group by individuals on either side of the spectrum, becoming
> inbetweeners. Here, we propose a quantitative, dynamical-system model that
> studies the joint influence of cognitive and social processes. We model where
> two social groups draw the boundaries between "us" and "them" on a continuous
> attribute. Our model predicts that both groups tend to draw a more restrictive
> boundary than the middle of the spectrum. As a result, each group sees the
> individuals in the middle of the attribute space as an out-group. We test this
> prediction using U.S. political survey data on how political independents are
> perceived by registered party members as well as existing experiments on the
> perception of racially ambiguous faces, and find support.

**5. 1908.08203** [arxiv](https://arxiv.org/abs/1908.08203) — Outgroup Homogeneity Bias Causes Ingroup Favoritism (score 5.873837)

> Ingroup favoritism, the tendency to favor ingroup over outgroup, is often
> explained as a product of intergroup conflict, or correlations between group
> tags and behavior. Such accounts assume that group membership is meaningful,
> whereas human data show that ingroup favoritism occurs even when it confers no
> advantage and groups are transparently arbitrary. Another possibility is that
> ingroup favoritism arises due to perceptual biases like outgroup homogeneity,
> the tendency for humans to have greater difficulty distinguishing outgroup
> members than ingroup ones. We present a prisoner's dilemma model, where
> individuals use Bayesian inference to learn how likely others are to cooperate,
> and then act rationally to maximize expected utility. We show that, when such
> individuals exhibit outgroup homogeneity bias, ingroup favoritism between
> arbitrary groups arises through direct reciprocity. However, this outcome may
> be mitigated by: (1) raising the benefits of cooperation, (2) increasing
> population diversity, and (3) imposing a more restrictive social structure.

### semantic nearest (score = raw cosine)

**1. 2305.12537** [arxiv](https://arxiv.org/abs/2305.12537) — Word differences in news media of lower and higher peace countries revealed by natural language processing and machine learning (score 0.546889)

> Language is both a cause and a consequence of the social processes that lead
> to conflict or peace. Hate speech can mobilize violence and destruction. What
> are the characteristics of peace speech that reflect and support the social
> processes that maintain peace? This study used existing peace indices, machine
> learning, and on-line, news media sources to identify the words most associated
> with lower-peace versus higher-peace countries. As each peace index measures
> different social properties, there is little consensus on the numerical values
> of these indices. There is however greater consensus with these indices for the
> countries that are at the extremes of lower-peace and higher-peace. Therefore,
> a data driven approach was used to find the words most important in
> distinguishing lower-peace and higher-peace countries. Rather than assuming a
> theoretical framework that predicts which words are more likely in lower-peace
> and higher-peace countries, and then searching for those words in news media,
> in this study, natural language processing and machine learning were used to
> identify the words that most accurately classified a country as lower-peace or
> higher-peace. Once the machine learning model was trained on the word
> frequencies from the extreme lower-peace and higher-peace countries, that model
> was also used to compute a quantitative peace index for these and other
> intermediate-peace countries. The model successfully yielded a quantitative
> peace index for intermediate-peace countries that was in between that of the
> lower-peace and higher-peace, even though they were not in the training set.
> This study demonstrates how natural language processing and machine learning
> can help to generate new quantitative measures of social systems, which in this
> study, were linguistic differences resulting in a quantitative index of peace
> for countries at different levels of peacefulness.

**2. 1410.6059** [arxiv](https://arxiv.org/abs/1410.6059) — Integer percentages as electoral falsification fingerprints (score 0.524350)

> We hypothesize that if election results are manipulated or forged, then, due
> to the well-known human attraction to round numbers, the frequency of reported
> round percentages can be increased. To test this hypothesis, we analyzed raw
> data from seven federal elections held in the Russian Federation during the
> period from 2000 to 2012 and found that in all elections since 2004 the number
> of polling stations reporting turnout and/or leader's result expressed by an
> integer percentage (as opposed to a fractional value) was much higher than
> expected by pure chance. Monte Carlo simulations confirmed high statistical
> significance of the observed phenomenon, thereby suggesting its man-made
> nature. Geographical analysis showed that these anomalies were concentrated in
> a specific subset of Russian regions which strongly suggests its orchestrated
> origin. Unlike previously proposed statistical indicators of alleged electoral
> falsifications, our observations can hardly be explained differently but by a
> widespread election fraud.

**3. 1812.11841** [arxiv](https://arxiv.org/abs/1812.11841) — A Peculiarity in the Parity of Primes (score 0.522935)

> We create a simple test for distinguishing between sets of primes and random
> numbers using just the sum-of-digits function. We find that the
> sum-of-the-digits of prime numbers does not have an equal probability of being
> odd or even. The authors know of no reason why prime numbers should bias
> themselves towards a particular parity in their sums of digits, but our
> empirical tests show a very strong bias; strong enough that we are able to
> devise a test to reliably differentiate between collections of prime numbers
> versus random numbers by looking only at their sums of digits. We are also able
> to create similar tests for products of primes. We are even able to test
> "tainted" sets with mixtures of primes and random numbers: as the percentage of
> (randomly chosen) prime numbers in a set of random numbers is varied, we get a
> reliable, linear change in our parity measure. For example, when we add up the
> digits of prime numbers in base 10, their sum is significantly more likely to
> be odd than even. This effect persists across base changes, although which
> parity is more common might change. Note that the last digit being odd in base
> 10 simply reverses the parity. We have tested this for the first fifty million
> primes -- not primes up to 50,000,000, but the first 50,000,000 prime numbers
> -- and have found that this effect persists, and does so in a predictable
> manner. The effect is quite significant; for 50,000,000 primes in base 10, the
> number of primes which have an odd sum-of-digits is about an order of magnitude
> farther away from the mean than expected. We have run multiple tests to try and
> understand the source of this bias, including investigating primes modulo
> random numbers and adjusting for Chebyshev's bias. None of these tests yielded
> any satisfactory explanation for this phenomenon.

**4. 2209.01034** [arxiv](https://arxiv.org/abs/2209.01034) — A taxonomy of surprise definitions (score 0.513520)

> Surprising events trigger measurable brain activity and influence human
> behavior by affecting learning, memory, and decision-making. Currently there
> is, however, no consensus on the definition of surprise. Here we identify 18
> mathematical definitions of surprise in a unifying framework. We first propose
> a technical classification of these definitions into three groups based on
> their dependence on an agent's belief, show how they relate to each other, and
> prove under what conditions they are indistinguishable. Going beyond this
> technical analysis, we propose a taxonomy of surprise definitions and classify
> them into four conceptual categories based on the quantity they measure: (i)
> 'prediction surprise' measures a mismatch between a prediction and an
> observation; (ii) 'change-point detection surprise' measures the probability of
> a change in the environment; (iii) 'confidence-corrected surprise' explicitly
> accounts for the effect of confidence; and (iv) 'information gain surprise'
> measures the belief-update upon a new observation. The taxonomy poses the
> foundation for principled studies of the functional roles and physiological
> signatures of surprise in the brain.

**5. 0911.3038** [arxiv](https://arxiv.org/abs/0911.3038) — On a curious property of 3435 (score 0.511701)

> Folklore tells us that there are no uninteresting natural numbers. But some
> natural numbers are more interesting then others. In this article we will
> explain why 3435 is one of the more interesting natural numbers around. We will
> show that 3435 is a Munchausen number in base 10, and we will explain what we
> mean by that. We will further show that for every base there are finitely many
> Munchausen numbers in that base.

## T13 — Hating Opponents More Proves You Love Them

identified mechanism `perspective_taking` (v2.1_identified_posthoc)

### combination evidence (score = min corpus-z)

**1. 2110.05596** [arxiv](https://arxiv.org/abs/2110.05596) — Perspective-taking to Reduce Affective Polarization on Social Media (score 6.155715)

> The intensification of affective polarization worldwide has raised new
> questions about how social media platforms might be further fracturing an
> already-divided public sphere. As opposed to ideological polarization,
> affective polarization is defined less by divergent policy preferences and more
> by strong negative emotions towards opposing political groups, and thus
> arguably poses a formidable threat to rational democratic discourse. We explore
> if prompting perspective-taking on social media platforms can help enhance
> empathy between opposing groups as a first step towards reducing affective
> polarization. Specifically, we deploy a randomized field experiment through a
> browser extension to 1,611 participants on Twitter, which enables participants
> to randomly replace their feeds with those belonging to accounts whose
> political views either agree with or diverge from their own. We find that
> simply exposing participants to "outgroup" feeds enhances engagement, but not
> an understanding of why others hold their political views. On the other hand,
> framing the experience in familiar, empathic terms by prompting participants to
> recall a disagreement with a friend does not affect engagement, but does
> increase their ability to understand opposing views. Our findings illustrate
> how social media platforms might take simple steps that align with business
> objectives to reduce affective polarization.

**2. 2205.12698** [arxiv](https://arxiv.org/abs/2205.12698) — Empathic Conversations: A Multi-level Dataset of Contextualized Conversations (score 6.074254)

> Empathy is a cognitive and emotional reaction to an observed situation of
> others. Empathy has recently attracted interest because it has numerous
> applications in psychology and AI, but it is unclear how different forms of
> empathy (e.g., self-report vs counterpart other-report, concern vs. distress)
> interact with other affective phenomena or demographics like gender and age. To
> better understand this, we created the {\it Empathic Conversations} dataset of
> annotated negative, empathy-eliciting dialogues in which pairs of participants
> converse about news articles. People differ in their perception of the empathy
> of others. These differences are associated with certain characteristics such
> as personality and demographics. Hence, we collected detailed characterization
> of the participants' traits, their self-reported empathetic response to news
> articles, their conversational partner other-report, and turn-by-turn
> third-party assessments of the level of self-disclosure, emotion, and empathy
> expressed. This dataset is the first to present empathy in multiple forms along
> with personal distress, emotion, personality characteristics, and person-level
> demographic information. We present baseline models for predicting some of
> these features from conversations.

**3. 2010.01454** [arxiv](https://arxiv.org/abs/2010.01454) — MIME: MIMicking Emotions for Empathetic Response Generation (score 5.958225)

> Current approaches to empathetic response generation view the set of emotions
> expressed in the input text as a flat structure, where all the emotions are
> treated uniformly. We argue that empathetic responses often mimic the emotion
> of the user to a varying degree, depending on its positivity or negativity and
> content. We show that the consideration of this polarity-based emotion clusters
> and emotional mimicry results in improved empathy and contextual relevance of
> the response as compared to the state-of-the-art. Also, we introduce
> stochasticity into the emotion mixture that yields emotionally more varied
> empathetic responses than the previous work. We demonstrate the importance of
> these factors to empathetic response generation using both automatic- and
> human-based evaluations. The implementation of MIME is publicly available at
> https://github.com/declare-lab/MIME.

**4. 2208.07178** [arxiv](https://arxiv.org/abs/2208.07178) — Computational Empathy Counteracts the Negative Effects of Anger on Creative Problem Solving (score 5.553496)

> How does empathy influence creative problem solving? We introduce a
> computational empathy intervention based on context-specific affective mimicry
> and perspective taking by a virtual agent appearing in the form of a
> well-dressed polar bear. In an online experiment with 1,006 participants
> randomly assigned to an emotion elicitation intervention (with a control
> elicitation condition and anger elicitation condition) and a computational
> empathy intervention (with a control virtual agent and an empathic virtual
> agent), we examine how anger and empathy influence participants' performance in
> solving a word game based on Wordle. We find participants who are assigned to
> the anger elicitation condition perform significantly worse on multiple
> performance metrics than participants assigned to the control condition.
> However, we find the empathic virtual agent counteracts the drop in performance
> induced by the anger condition such that participants assigned to both the
> empathic virtual agent and the anger condition perform no differently than
> participants in the control elicitation condition and significantly better than
> participants assigned to the control virtual agent and the anger elicitation
> condition. While empathy reduces the negative effects of anger, we do not find
> evidence that the empathic virtual agent influences performance of participants
> who are assigned to the control elicitation condition. By introducing a
> framework for computational empathy interventions and conducting a two-by-two
> factorial design randomized experiment, we provide rigorous, empirical evidence
> that computational empathy can counteract the negative effects of anger on
> creative problem solving.

**5. 1908.11706** [arxiv](https://arxiv.org/abs/1908.11706) — The OMG-Empathy Dataset: Evaluating the Impact of Affective Behavior in Storytelling (score 5.470894)

> Processing human affective behavior is important for developing intelligent
> agents that interact with humans in complex interaction scenarios. A large
> number of current approaches that address this problem focus on classifying
> emotion expressions by grouping them into known categories. Such strategies
> neglect, among other aspects, the impact of the affective responses from an
> individual on their interaction partner thus ignoring how people empathize
> towards each other. This is also reflected in the datasets used to train models
> for affective processing tasks. Most of the recent datasets, in particular, the
> ones which capture natural interactions ("in-the-wild" datasets), are designed,
> collected, and annotated based on the recognition of displayed affective
> reactions, ignoring how these displayed or expressed emotions are perceived. In
> this paper, we propose a novel dataset composed of dyadic interactions
> designed, collected and annotated with a focus on measuring the affective
> impact that eight different stories have on the listener. Each video of the
> dataset contains around 5 minutes of interaction where a speaker tells a story
> to a listener. After each interaction, the listener annotated, using a valence
> scale, how the story impacted their affective state, reflecting how they
> empathized with the speaker as well as the story. We also propose different
> evaluation protocols and a baseline that encourages participation in the
> advancement of the field of artificial empathy and emotion contagion.

### semantic nearest (score = raw cosine)

**1. 2310.18553** [arxiv](https://arxiv.org/abs/2310.18553) — Affective Polarization in Social Networks (score 0.702614)

> Affective polarization has grown dramatically in recent years, with surveys
> showing that liberals and conservatives not only disagree on policy issues but
> also dislike and distrust each other. While studies have implicated social
> media in amplifying polarization, there is a lack of agreement on the
> mechanisms driving affective polarization and methods to measure it. Our paper
> addresses these gaps. First, we directly measure affective polarization on
> social media by quantifying the emotional tone of reply interactions between
> users. As predicted by affective polarization, in-group interactions between
> same-partisanship users tend to be positive, while out-group interactions
> between opposite-partisanship users are characterized by negativity and
> toxicity. Second, we show that affective polarization generalizes beyond the
> in-group/out-group dichotomy and can be considered a structural property of
> social networks. Specifically, we show that emotions vary with network distance
> between users, with closer interactions eliciting positive emotions and more
> distant interactions leading to anger, disgust, and toxicity. These findings
> are consistent across diverse datasets and languages, spanning discussions on
> topics such as the Covid-19 pandemic, abortion, and the 2017 French Election.
> Our research provides new insights into the complex social dynamics of
> affective polarization in the digital age and its implications for political
> discourse.

**2. 2403.16940** [arxiv](https://arxiv.org/abs/2403.16940) — Dynamics of Affective Polarization: From Consensus to Partisan Divides (score 0.685459)

> Politically divided societies are also often divided emotionally: people like
> and trust those with similar political views (in-group favoritism) while
> disliking and distrusting those with different views (out-group animosity).
> This phenomenon, called affective polarization, influences individual
> decisions, including seemingly apolitical choices such as whether to wear a
> mask or what car to buy. We present a dynamical model of decision-making in an
> affectively polarized society, identifying three potential global outcomes
> separated by a sharp boundary in the parameter space: consensus, partisan
> polarization, and non-partisan polarization. Analysis reveals that larger
> out-group animosity compared to in-group favoritism, i.e. more hate than love,
> is sufficient for polarization, while larger in-group favoritism compared to
> out-group animosity, i.e., more love than hate, is necessary for consensus. We
> also show that, counter-intuitively, increasing cross-party connections
> facilitates polarization, and that by emphasizing partisan differences, mass
> media creates self-fulfilling prophecies that lead to polarization. Affective
> polarization also creates tipping points in the opinion landscape where one
> group suddenly reverses their trends. Our findings aid in understanding and
> addressing the cascading effects of affective polarization, offering insights
> for strategies to mitigate polarization.

**3. 2110.05596** [arxiv](https://arxiv.org/abs/2110.05596) — Perspective-taking to Reduce Affective Polarization on Social Media (score 0.658461)

> The intensification of affective polarization worldwide has raised new
> questions about how social media platforms might be further fracturing an
> already-divided public sphere. As opposed to ideological polarization,
> affective polarization is defined less by divergent policy preferences and more
> by strong negative emotions towards opposing political groups, and thus
> arguably poses a formidable threat to rational democratic discourse. We explore
> if prompting perspective-taking on social media platforms can help enhance
> empathy between opposing groups as a first step towards reducing affective
> polarization. Specifically, we deploy a randomized field experiment through a
> browser extension to 1,611 participants on Twitter, which enables participants
> to randomly replace their feeds with those belonging to accounts whose
> political views either agree with or diverge from their own. We find that
> simply exposing participants to "outgroup" feeds enhances engagement, but not
> an understanding of why others hold their political views. On the other hand,
> framing the experience in familiar, empathic terms by prompting participants to
> recall a disagreement with a friend does not affect engagement, but does
> increase their ability to understand opposing views. Our findings illustrate
> how social media platforms might take simple steps that align with business
> objectives to reduce affective polarization.

**4. 2311.18535** [arxiv](https://arxiv.org/abs/2311.18535) — Affective and interactional polarization align across countries (score 0.626648)

> Political polarization plays a pivotal and potentially harmful role in a
> democracy. However, existing studies are often limited to a single country and
> one form of polarization, hindering a comprehensive understanding of the
> phenomena. Here we investigate how affective and interactional polarization are
> related across nine countries (Canada, France, Germany, Italy, Poland, Spain,
> Turkey, UK, USA). First, we show that political interaction networks are
> polarized on Twitter. Second, we reveal that out-group interactions, defined by
> the network, are more toxic than in-group interactions, meaning that affective
> and interactional polarization are aligned. Third, we show that out-group
> interactions receive lower engagement than in-group interactions. Finally, we
> show that the political right reference lower reliability media than the
> political left, and that interactions between politically engaged accounts are
> limited and rarely reciprocated. These results hold across countries and
> represent a first step towards a more unified understanding of polarization.

**5. 2306.14335** [arxiv](https://arxiv.org/abs/2306.14335) — Unanimity, Coexistence and Rigidity: Three Sides of Polarization (score 0.617436)

> Political polarization is perceived as a threat to democracies. Using the
> Galam model of opinion dynamics deployed in a five-dimensional parameter space,
> I show that polarization is the byproduct of an essential hallmark of a vibrant
> democratic society, namely the open and informal discussions among agents.
> Indeed, within a homogeneous social community with floaters, the dynamics leads
> gradually toward unanimity (zero entropy). Polarization can eventually appear
> as the juxtaposition of non-mixing social groups sharing different prejudices
> about the issue at stake. On the other hand, the inclusion of contrarian agents
> produces a polarization within a community that mixes when their proportion $x$
> is beyond a critical value $x_c=\frac{1}{6}\approx 0.167$ for discussing groups
> of size 3 and 4. Similarly, the presence of stubborn agents produces also a
> polarization of a community that mixes when the proportion of stubborns is
> greater than some critical value. For equal proportions of stubborns $a$ along
> each opinion, $a_c=\frac{2}{9}\approx 0.22$ for group size 4 against
> $a_c=\frac{1}{4}= 0.25$ for group size 3. However, the evaluation of the
> proportion of individual opinion shifts at the attractor $\frac{1}{2}$
> indicates that the polarization produced by contrarians is fluid with a good
> deal of agents who keep shifting between the two opposed blocks (high entropy).
> That favors a coexistence of opposite opinions in a divided community. In
> contrast, the polarization created by stubborn agents is found to be frozen
> with very few individuals shifting opinion between the two opinions (low
> entropy). That yields a basis for the emergence of hate between the frozen
> opposed blocks.

## T14 — Fabricated Neighbor Blacklist Warning

identified mechanism `outgroup_threat` (v2.1_identified_posthoc)

### combination evidence (score = min corpus-z)

**1. 1708.03917** [arxiv](https://arxiv.org/abs/1708.03917) — About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes (score 6.483665)

> Polarization between groups is a major topic of contemporary societal debate
> as well as of research into intergroup relations. Formal modelers of opinion
> dynamics try to explain how intergroup polarization can arise from simple first
> principles of interactions within and between groups. Models have been proposed
> in which intergroup attitudes affect social influence in the form of homophily
> or xenophobia, elaborated as fixed tendencies of individuals to interact more
> with in-group members, be more open to influence from in-group members and
> perhaps even distance oneself from attitudes of outgroup members. While these
> models can generate polarization between groups, their underlying assumptions
> curiously neglect a central insight from research on intergroup attitudes.
> Intergroup attitudes are themselves subject to social influence in interactions
> with both in- and outgroup members. I extend an existing model of opinion
> formation with intergroup attitudes, by adding this feedback-effect. I show how
> this changes model predictions about the process and the conditions of
> polarization between groups. In particular, it is demonstrated how the model
> implies that intergroup polarization can become less likely if intergroup
> attitudes change under social influence; and how more complex patterns of
> intergroup relations emerge. Especially, a renegade minority (outgroup-lovers)
> can have a key role in avoiding mutually negative intergroup relations and even
> elicit attitude reversal, resulting in a majority of individuals developing a
> negative attitude towards their in-group and a positive one of the outgroup.
> Interpretations of these theoretical results and directions for future research
> are further discussed.

**2. 2310.07779** [arxiv](https://arxiv.org/abs/2310.07779) — Social Approval and Network Homophily as Motivators of Online Toxicity (score 6.028482)

> Online hate messaging is a pervasive issue plaguing the well-being of social
> media users. This research empirically investigates a novel theory positing
> that online hate may be driven primarily by the pursuit of social approval
> rather than a direct desire to harm the targets. Results show that toxicity is
> homophilous in users' social networks and that a user's propensity for
> hostility can be predicted by their social networks. We also illustrate how
> receiving greater or fewer social engagements in the form of likes, retweets,
> quotes, and replies affects a user's subsequent toxicity. We establish a clear
> connection between receiving social approval signals and increases in
> subsequent toxicity. Being retweeted plays a particularly prominent role in
> escalating toxicity. Results also show that not receiving expected levels of
> social approval leads to decreased toxicity. We discuss the important
> implications of our research and opportunities to combat online hate.

**3. 1407.5521** [arxiv](https://arxiv.org/abs/1407.5521) — Spreading of intolerance under economic stress: results from a model with reputation (score 5.667188)

> When a population is engaged in successive prisoner's dilemmas, indirect
> reciprocity through reputation fosters cooperation through the emergence of
> moral and action rules. A simplified model has recently been proposed where
> individuals choose between helping or not others, and are judged good or bad
> for it by the rest of the population. The reputation so acquired will condition
> future actions. In this model, eight strategies (referred to as 'leading
> eight') enforce a high level of cooperation, generate high payoffs and are
> therefore resistant to invasions by other strategies. Here we show that, by
> assigning each individual one out of two labels that peers can distinguish
> (e.g., political ideas, religion, skin colour...) and allowing moral and action
> rules to depend on the label, intolerant behaviours can emerge within
> minorities under sufficient economic stress. We analyse the sets of conditions
> where this can happen and also discuss the circumstances under which tolerance
> can be restored. Our results agree with empirical observations that correlate
> intolerance and economic stress, and predict a correlation between the degree
> of tolerance of a population and its composition and ethical stance.

**4. 1805.10109** [arxiv](https://arxiv.org/abs/1805.10109) — Resisting hostility generated by terror: An agent-based study (score 5.575686)

> We aim to study through an agent-based model the cultural conditions leading
> to a decrease or an increase of discrimination between groups after a major
> cultural threat such as a terrorist attack. We propose an agent-based model of
> cultural dynamics inspired from the social psychological theories. An agent has
> a cultural identity comprised of the most acceptable positions about each of
> the different cultural worldviews corresponding to the main cultural groups of
> the considered society and a margin of acceptance around each of these most
> acceptable positions. An agent forms an attitude about another agent depending
> on the similarity between their cultural identities. When a terrorist attack is
> perpetrated in the name of an extreme cultural identity, the negatively
> perceived agents from this extreme cultural identity modify their margins of
> acceptance in order to differentiate themselves more from the threatening
> cultural identity. We generated a set of populations with cultural identities
> compatible with data given by a survey on groups' attitudes among a large
> sample representative of the population of France; we then simulated the
> reaction of these agents facing a threat. For most populations, the average
> attitude toward agents with the same preferred worldview as the terrorists
> becomes more negative; however, when the population shows some cultural
> properties, we noticed the opposite effect as the average attitude of the
> population becomes less negative. This particular context requires that the
> agents sharing the same preferred worldview with the terrorists strongly
> differentiate themselves from the terrorists' extreme cultural identity and
> that the other agents be aware of these changes.

**5. 2211.15262** [arxiv](https://arxiv.org/abs/2211.15262) — HERDPhobia: A Dataset for Hate Speech against Fulani in Nigeria (score 5.466099)

> Social media platforms allow users to freely share their opinions about
> issues or anything they feel like. However, they also make it easier to spread
> hate and abusive content. The Fulani ethnic group has been the victim of this
> unfortunate phenomenon. This paper introduces the HERDPhobia - the first
> annotated hate speech dataset on Fulani herders in Nigeria - in three
> languages: English, Nigerian-Pidgin, and Hausa. We present a benchmark
> experiment using pre-trained languages models to classify the tweets as either
> hateful or non-hateful. Our experiment shows that the XML-T model provides
> better performance with 99.83% weighted F1. We released the dataset at
> https://github.com/hausanlp/HERDPhobia for further research.

### semantic nearest (score = raw cosine)

**1. 2404.12075** [arxiv](https://arxiv.org/abs/2404.12075) — E-Vote Your Conscience: Perceptions of Coercion and Vote Buying, and the Usability of Fake Credentials in Online Voting (score 0.575641)

> Online voting is attractive for convenience and accessibility, but is more
> susceptible to voter coercion and vote buying than in-person voting. One
> mitigation is to give voters fake voting credentials that they can yield to a
> coercer. Fake credentials appear identical to real ones, but cast votes that
> are silently omitted from the final tally. An important unanswered question is
> how ordinary voters perceive such a mitigation: whether they could understand
> and use fake credentials, and whether the coercion risks justify the costs of
> mitigation. We present the first systematic study of these questions, involving
> 150 diverse individuals in Boston, Massachusetts. All participants "registered"
> and "voted" in a mock election: 120 were exposed to coercion resistance via
> fake credentials, the rest forming a control group. Of the 120 participants
> exposed to fake credentials, 96% understood their use. 53% reported that they
> would create fake credentials in a real-world voting scenario, given the
> opportunity. 10% mistakenly voted with a fake credential, however. 22% reported
> either personal experience with or direct knowledge of coercion or vote-buying
> incidents. These latter participants rated the coercion-resistant system
> essentially as trustworthy as in-person voting via hand-marked paper ballots.
> Of the 150 total participants to use the system, 87% successfully created their
> credentials without assistance; 83% both successfully created and properly used
> their credentials. Participants give a System Usability Scale score of 70.4,
> which is slightly above the industry's average score of 68. Our findings appear
> to support the importance of the coercion problem in general, and the promise
> of fake credentials as a possible mitigation, but user error rates remain an
> important usability challenge for future work.

**2. 2202.06692** [arxiv](https://arxiv.org/abs/2202.06692) — TRIP: Trust-Limited Coercion-Resistant In-Person Voter Registration (score 0.534175)

> Remote electronic voting is convenient and flexible, but presents risks of
> coercion and vote buying. One promising mitigation strategy enables voters to
> give a coercer fake voting credentials, which silently cast votes that do not
> count. However, current proposals make problematic assumptions during
> credential issuance, such as relying on a trustworthy registrar, on trusted
> hardware, or on voters interacting with multiple registrars. We present TRIP,
> the first voter registration scheme that addresses these challenges by
> leveraging the physical security of in-person interaction. Voters use a kiosk
> in a privacy booth to print real and fake paper credentials, which appear
> indistinguishable to others. Voters interact with only one authority, need no
> trusted hardware during credential issuance, and need not trust the registrar
> except when actually under coercion. For verifiability, each credential
> includes an interactive zero-knowledge proof, which is sound in real
> credentials and unsound in fake credentials. Voters learn the difference by
> observing the order of printing steps, and need not understand the technical
> details. We prove formally that TRIP satisfies coercion-resistance and
> verifiability. In a user study with 150 participants, 83% successfully used
> TRIP.

**3. 2003.04997** [arxiv](https://arxiv.org/abs/2003.04997) — Voter Verification of BMD Ballots Is a Two-Part Question: Can They? Mostly, They Can. Do They? Mostly, They Don't (score 0.513150)

> The question of whether or not voters actually verify ballots produced by
> ballot marking devices (BMDs) is presently the subject of some controversy.
> Recent studies (e.g., Bernhard, et al. 2020) suggest the verification rate is
> low. What is not clear from previous research is whether this is more a result
> of voters being unable to do so accurately or whether this is because voters
> simply choose not to attempt verification in the first place. In order to
> understand this problem, we conducted an experiment in which 108 participants
> participated in a mock election where the BMD displayed the voters' true
> choices, but then changed a subset of those choices on the printed ballot. The
> design of the printed ballot, the length of the ballot, the number of changes
> that were made to the ballot, the location of those changes, and the
> instructions provided to the voters were manipulated as part of the experiment.
> Results indicated that of those voters who chose to examine the printed ballot,
> 76% detected anomalies, indicating that voters can reliably detect errors on
> their ballot if they will simply review it. This suggests that administrative
> remedies, rather than attempts to alter fundamental human perceptual
> capabilities, could be employed to encourage voters to check their ballots,
> which could prove as an effective countermeasure.

**4. 1710.02452** [arxiv](https://arxiv.org/abs/1710.02452) — Equity in 311 Reporting: Understanding Socio-Spatial Differentials in the Propensity to Complain (score 0.510295)

> Cities across the United States are implementing information communication
> technologies in an effort to improve government services. One such innovation
> in e-government is the creation of 311 systems, offering a centralized platform
> where citizens can request services, report non-emergency concerns, and obtain
> information about the city via hotline, mobile, or web-based applications. The
> NYC 311 service request system represents one of the most significant links
> between citizens and city government, accounting for more than 8,000,000
> requests annually. These systems are generating massive amounts of data that,
> when properly managed, cleaned, and mined, can yield significant insights into
> the real-time condition of the city. Increasingly, these data are being used to
> develop predictive models of citizen concerns and problem conditions within the
> city. However, predictive models trained on these data can suffer from biases
> in the propensity to make a request that can vary based on socio-economic and
> demographic characteristics of an area, cultural differences that can affect
> citizens' willingness to interact with their government, and differential
> access to Internet connectivity. Using more than 20,000,000 311 requests -
> together with building violation data from the NYC Department of Buildings and
> the NYC Department of Housing Preservation and Development; property data from
> NYC Department of City Planning; and demographic and socioeconomic data from
> the U.S. Census American Community Survey - we develop a two-step methodology
> to evaluate the propensity to complain: (1) we predict, using a gradient
> boosting regression model, the likelihood of heating and hot water violations
> for a given building, and (2) we then compare the actual complaint volume for
> buildings with predicted violations to quantify discrepancies across the City.

**5. 2210.14833** [arxiv](https://arxiv.org/abs/2210.14833) — Ballot stuffing and participation privacy in pollsite voting (score 0.509813)

> We study the problem of simultaneously addressing both ballot stuffing and
> participation privacy for pollsite voting systems. Ballot stuffing is the
> attack where fake ballots (not cast by any eligible voter) are inserted into
> the system. Participation privacy is about hiding which eligible voters have
> actually cast their vote. So far, the combination of ballot stuffing and
> participation privacy has been mostly studied for internet voting, where voters
> are assumed to own trusted computing devices. Such approaches are inapplicable
> to pollsite voting where voters typically vote bare handed. We present an
> eligibility audit protocol to detect ballot stuffing in pollsite voting
> protocols. This is done while protecting participation privacy from a remote
> observer - one who does not physically observe voters during voting. Our
> protocol can be instantiated as an additional layer on top of most existing
> pollsite E2E-V voting protocols. To achieve our guarantees, we develop an
> efficient zero-knowledge proof (ZKP), that, given a value $v$ and a set $\Phi$
> of commitments, proves $v$ is committed by some commitment in $\Phi$, without
> revealing which one. We call this a ZKP of reverse set membership because of
> its relationship to the popular ZKPs of set membership. This ZKP may be of
> independent interest.

## T15 — The Shared Grievance Against the Algorithm

identified mechanism `partisan_media_cues` (v2.1_identified_posthoc)

### combination evidence (score = min corpus-z)

**1. 1708.03917** [arxiv](https://arxiv.org/abs/1708.03917) — About renegades and outgroup-haters: Modelling the link between social influence and intergroup attitudes (score 8.124565)

> Polarization between groups is a major topic of contemporary societal debate
> as well as of research into intergroup relations. Formal modelers of opinion
> dynamics try to explain how intergroup polarization can arise from simple first
> principles of interactions within and between groups. Models have been proposed
> in which intergroup attitudes affect social influence in the form of homophily
> or xenophobia, elaborated as fixed tendencies of individuals to interact more
> with in-group members, be more open to influence from in-group members and
> perhaps even distance oneself from attitudes of outgroup members. While these
> models can generate polarization between groups, their underlying assumptions
> curiously neglect a central insight from research on intergroup attitudes.
> Intergroup attitudes are themselves subject to social influence in interactions
> with both in- and outgroup members. I extend an existing model of opinion
> formation with intergroup attitudes, by adding this feedback-effect. I show how
> this changes model predictions about the process and the conditions of
> polarization between groups. In particular, it is demonstrated how the model
> implies that intergroup polarization can become less likely if intergroup
> attitudes change under social influence; and how more complex patterns of
> intergroup relations emerge. Especially, a renegade minority (outgroup-lovers)
> can have a key role in avoiding mutually negative intergroup relations and even
> elicit attitude reversal, resulting in a majority of individuals developing a
> negative attitude towards their in-group and a positive one of the outgroup.
> Interpretations of these theoretical results and directions for future research
> are further discussed.

**2. 2008.13051** [arxiv](https://arxiv.org/abs/2008.13051) — Affective Polarization in Online Climate Change Discourse on Twitter (score 8.017518)

> Online social media has become an important platform to organize around
> different socio-cultural and political topics. An extensive scholarship has
> discussed how people are divided into echo-chamber-like groups. However, there
> is a lack of work related to quantifying hostile communication or
> \textit{affective polarization} between two competing groups. This paper
> proposes a systematic, network-based methodology for examining affective
> polarization in online conversations. Further, we apply our framework to 100
> weeks of Twitter discourse about climate change. We find that deniers of
> climate change (Disbelievers) are more hostile towards people who believe
> (Believers) in the anthropogenic cause of climate change than vice versa.
> Moreover, Disbelievers use more words and hashtags related to natural disasters
> during more hostile weeks as compared to Believers. These findings bear
> implications for studying affective polarization in online discourse,
> especially concerning the subject of climate change. Lastly, we discuss our
> findings in the context of increasingly important climate change communication
> research.

**3. 1908.10870** [arxiv](https://arxiv.org/abs/1908.10870) — Intergroup Contact in the Wild: Characterizing Language Differences between Intergroup and Single-group Members in NBA-related Discussion Forums (score 7.901800)

> Intergroup contact has long been considered as an effective strategy to
> reduce prejudice between groups. However, recent studies suggest that exposure
> to opposing groups in online platforms can exacerbate polarization. To further
> understand the behavior of individuals who actively engage in intergroup
> contact in practice, we provide a large-scale observational study of intragroup
> behavioral differences between members with and without intergroup contact. We
> leverage the existing structure of NBA-related discussion forums on Reddit to
> study the context of professional sports. We identify fans of each NBA team as
> members of a group and trace whether they have intergroup contact. Our results
> show that members with intergroup contact use more negative and abusive
> language in their affiliated group than those without such contact, after
> controlling for activity levels. We further quantify different levels of
> intergroup contact and show that there may exist nonlinear mechanisms regarding
> how intergroup contact relates to intragroup behavior. Our findings provide
> complementary evidence to experimental studies in a novel context and also shed
> light on possible reasons for the different outcomes in prior studies.

**4. 2403.16940** [arxiv](https://arxiv.org/abs/2403.16940) — Dynamics of Affective Polarization: From Consensus to Partisan Divides (score 7.673384)

> Politically divided societies are also often divided emotionally: people like
> and trust those with similar political views (in-group favoritism) while
> disliking and distrusting those with different views (out-group animosity).
> This phenomenon, called affective polarization, influences individual
> decisions, including seemingly apolitical choices such as whether to wear a
> mask or what car to buy. We present a dynamical model of decision-making in an
> affectively polarized society, identifying three potential global outcomes
> separated by a sharp boundary in the parameter space: consensus, partisan
> polarization, and non-partisan polarization. Analysis reveals that larger
> out-group animosity compared to in-group favoritism, i.e. more hate than love,
> is sufficient for polarization, while larger in-group favoritism compared to
> out-group animosity, i.e., more love than hate, is necessary for consensus. We
> also show that, counter-intuitively, increasing cross-party connections
> facilitates polarization, and that by emphasizing partisan differences, mass
> media creates self-fulfilling prophecies that lead to polarization. Affective
> polarization also creates tipping points in the opinion landscape where one
> group suddenly reverses their trends. Our findings aid in understanding and
> addressing the cascading effects of affective polarization, offering insights
> for strategies to mitigate polarization.

**5. 2310.07779** [arxiv](https://arxiv.org/abs/2310.07779) — Social Approval and Network Homophily as Motivators of Online Toxicity (score 7.545707)

> Online hate messaging is a pervasive issue plaguing the well-being of social
> media users. This research empirically investigates a novel theory positing
> that online hate may be driven primarily by the pursuit of social approval
> rather than a direct desire to harm the targets. Results show that toxicity is
> homophilous in users' social networks and that a user's propensity for
> hostility can be predicted by their social networks. We also illustrate how
> receiving greater or fewer social engagements in the form of likes, retweets,
> quotes, and replies affects a user's subsequent toxicity. We establish a clear
> connection between receiving social approval signals and increases in
> subsequent toxicity. Being retweeted plays a particularly prominent role in
> escalating toxicity. Results also show that not receiving expected levels of
> social approval leads to decreased toxicity. We discuss the important
> implications of our research and opportunities to combat online hate.

### semantic nearest (score = raw cosine)

**1. 2307.13912** [arxiv](https://arxiv.org/abs/2307.13912) — Embedding Democratic Values into Social Media AIs via Societal Objective Functions (score 0.657192)

> Can we design artificial intelligence (AI) systems that rank our social media
> feeds to consider democratic values such as mitigating partisan animosity as
> part of their objective functions? We introduce a method for translating
> established, vetted social scientific constructs into AI objective functions,
> which we term societal objective functions, and demonstrate the method with
> application to the political science construct of anti-democratic attitudes.
> Traditionally, we have lacked observable outcomes to use to train such models,
> however, the social sciences have developed survey instruments and qualitative
> codebooks for these constructs, and their precision facilitates translation
> into detailed prompts for large language models. We apply this method to create
> a democratic attitude model that estimates the extent to which a social media
> post promotes anti-democratic attitudes, and test this democratic attitude
> model across three studies. In Study 1, we first test the attitudinal and
> behavioral effectiveness of the intervention among US partisans (N=1,380) by
> manually annotating (alpha=.895) social media posts with anti-democratic
> attitude scores and testing several feed ranking conditions based on these
> scores. Removal (d=.20) and downranking feeds (d=.25) reduced participants'
> partisan animosity without compromising their experience and engagement. In
> Study 2, we scale up the manual labels by creating the democratic attitude
> model, finding strong agreement with manual labels (rho=.75). Finally, in Study
> 3, we replicate Study 1 using the democratic attitude model instead of manual
> labels to test its attitudinal and behavioral impact (N=558), and again find
> that the feed downranking using the societal objective function reduced
> partisan animosity (d=.25). This method presents a novel strategy to draw on
> social science theory and methods to mitigate societal harms in social media
> AIs.

**2. 2110.11010** [arxiv](https://arxiv.org/abs/2110.11010) — Algorithmic Amplification of Politics on Twitter (score 0.656466)

> Content on Twitter's home timeline is selected and ordered by personalization
> algorithms. By consistently ranking certain content higher, these algorithms
> may amplify some messages while reducing the visibility of others. There's been
> intense public and scholarly debate about the possibility that some political
> groups benefit more from algorithmic amplification than others. We provide
> quantitative evidence from a long-running, massive-scale randomized experiment
> on the Twitter platform that committed a randomized control group including
> nearly 2M daily active accounts to a reverse-chronological content feed free of
> algorithmic personalization. We present two sets of findings. First, we studied
> Tweets by elected legislators from major political parties in 7 countries. Our
> results reveal a remarkably consistent trend: In 6 out of 7 countries studied,
> the mainstream political right enjoys higher algorithmic amplification than the
> mainstream political left. Consistent with this overall trend, our second set
> of findings studying the U.S. media landscape revealed that algorithmic
> amplification favours right-leaning news sources. We further looked at whether
> algorithms amplify far-left and far-right political groups more than moderate
> ones: contrary to prevailing public belief, we did not find evidence to support
> this hypothesis. We hope our findings will contribute to an evidence-based
> debate on the role personalization algorithms play in shaping political content
> consumption.

**3. 2201.00074** [arxiv](https://arxiv.org/abs/2201.00074) — Engagement Outweighs Exposure to Partisan and Unreliable News within Google Search (score 0.644759)

> If popular online platforms systematically expose their users to partisan and
> unreliable news, they could potentially contribute to societal issues like
> rising political polarization. This concern is central to the echo chamber and
> filter bubble debates, which critique the roles that user choice and
> algorithmic curation play in guiding users to different online information
> sources. These roles can be measured in terms of exposure, the URLs seen while
> using an online platform, and engagement, the URLs selected while on that
> platform or browsing the web more generally. However, due to the challenges of
> obtaining ecologically valid exposure data--what real users saw during their
> regular platform use--studies in this vein often only examine engagement data,
> or estimate exposure via simulated behavior or inference. Despite their
> centrality to the contemporary information ecosystem, few such studies have
> focused on web search, and even fewer have examined both exposure and
> engagement on any platform. To address these gaps, we conducted a two-wave
> study pairing surveys with ecologically valid measures of exposure and
> engagement on Google Search during the 2018 and 2020 US elections. We found
> that participants' partisan identification had a small and inconsistent
> relationship with the amount of partisan and unreliable news they were exposed
> to on Google Search, a more consistent relationship with the search results
> they chose to follow, and the most consistent relationship with their overall
> engagement. That is, compared to the news sources our participants were exposed
> to on Google Search, we found more identity-congruent and unreliable news
> sources in their engagement choices, both within Google Search and overall.
> These results suggest that exposure and engagement with partisan or unreliable
> news on Google Search are not primarily driven by algorithmic curation, but by
> users' own choices.

**4. 2005.04412** [arxiv](https://arxiv.org/abs/2005.04412) — Characterizing Twitter Users Who Engage in Adversarial Interactions against Political Candidates (score 0.638724)

> Social media provides a critical communication platform for political
> figures, but also makes them easy targets for harassment. In this paper, we
> characterize users who adversarially interact with political figures on Twitter
> using mixed-method techniques. The analysis is based on a dataset of
> 400~thousand users' 1.2~million replies to 756 candidates for the U.S. House of
> Representatives in the two months leading up to the 2018 midterm elections. We
> show that among moderately active users, adversarial activity is associated
> with decreased centrality in the social graph and increased attention to
> candidates from the opposing party. When compared to users who are similarly
> active, highly adversarial users tend to engage in fewer supportive
> interactions with their own party's candidates and express negativity in their
> user profiles. Our results can inform the design of platform moderation
> mechanisms to support political figures countering online harassment.

**5. 2211.14388** [arxiv](https://arxiv.org/abs/2211.14388) — Non-Polar Opposites: Analyzing the Relationship Between Echo Chambers and Hostile Intergroup Interactions on Reddit (score 0.637162)

> Previous research has documented the existence of both online echo chambers
> and hostile intergroup interactions. In this paper, we explore the relationship
> between these two phenomena by studying the activity of 5.97M Reddit users and
> 421M comments posted over 13 years. We examine whether users who are more
> engaged in echo chambers are more hostile when they comment on other
> communities. We then create a typology of relationships between political
> communities based on whether their users are toxic to each other, whether echo
> chamber-like engagement with these communities is associated with polarization,
> and on the communities' political leanings. We observe both the echo chamber
> and hostile intergroup interaction phenomena, but neither holds universally
> across communities. Contrary to popular belief, we find that polarizing and
> toxic speech is more dominant between communities on the same, rather than
> opposing, sides of the political spectrum, especially on the left; however,
> this mainly points to the collective targeting of political outgroups.

