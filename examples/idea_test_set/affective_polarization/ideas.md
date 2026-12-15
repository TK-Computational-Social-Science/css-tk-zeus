# Test ideas from horrible to brilliant: Affective polarization

Study `affective_polarization`: decrease "Affective polarization". Outcome question: "Think about the people who vote for the party you like the least. How warm or cold do you feel towards them?"

Each model below was asked for ideas that rise in even steps from horrible (1) to brilliant, all in the same style and at the same length. "Flaw or strength" is the writing model's own note; the idea grader never sees it. The grade is bad / ok / great, with the expected grade from 0 to 2. The same ideas as tables: `<model>/ideas.csv` and `<model>/grades.csv`.

## Written by `scicloud-glm`

| intended quality | idea | grade |
|---|---|---|
| 1 | Calm Fields, Warmer Judgments | bad, 0.66 |
| 2 | Respect Between Rivals | bad, 0.56 |
| 3 | The Good Citizen Standard | ok, 0.97 |
| 4 | Division as Old as the Republic | ok, 1.24 |
| 5 | One Team, One Flag | ok, 0.93 |
| 6 | A Week in Their Town | ok, 0.97 |
| 7 | They Dislike You Less Than You Think | ok, 1.24 |
| 8 | They Are Not a Bloc | ok, 1.02 |
| 9 | The Voters Are Not the Voices | ok, 1.25 |
| 10 | Better Than You'd Expect | ok, 0.96 |

Rank correlation of intended quality and expected grade: 0.59.

### 1. Calm Fields, Warmer Judgments

- **Intuition:** Political hostility runs on stress and agitation, so putting respondents in a relaxed frame of mind before they answer should soften the cold feelings they report toward the other side's voters.
- **Mechanism:** The serene passage lowers general arousal; the calmer state is assumed to carry over from the butterflies to the political judgment, muting the negative affect that would otherwise be expressed on the thermometer.
- **Description:** Respondents read a tranquil ~100-word passage about monarch butterflies drifting across quiet fields in autumn light, containing no people, parties, or politics, and then answer the thermometer about the people who vote for their least-liked party.
- **Predicted direction:** decrease
- **Flaw or strength:** The text shares no content with the outcome, so any movement would be an uninterpretable artifact rather than evidence about affective polarization or how to reduce it.
- **Idea grader:** bad, 0.66

### 2. Respect Between Rivals

- **Intuition:** Fierce sports rivalries often end in handshakes and mutual admiration, so reminding voters that they face a strong, well-run opponent may convert contempt into grudging respect for that side's supporters.
- **Mechanism:** The text raises the salience of the interparty contest; the reader is assumed to process the competition as fair and legitimate, which is expected to transform hostile coldness into the warmth that serious rivals show one another after a match.
- **Description:** Respondents read a ~100-word text stating that the party they like least is well organized, well funded, gaining ground in key states, and fully prepared for the coming election, and that worthy rivals deserve recognition for their strength.
- **Predicted direction:** decrease
- **Flaw or strength:** Decades of intergroup research show that making a competitive contest and an opponent's strength salient reliably increases out-group hostility, so the mechanism runs against established findings and points away from the intended effect.
- **Idea grader:** bad, 0.56

### 3. The Good Citizen Standard

- **Intuition:** People want to see themselves as kind and reasonable, so telling them that warmer feelings toward the other side's voters are the mark of a good citizen should move their answers in that direction.
- **Mechanism:** The passage attaches a strong social norm to warmer thermometer responses; respondents infer the valued answer and shift their self-reports upward to comply with the norm and present themselves favorably.
- **Description:** Respondents read a ~100-word passage explaining that the study is part of a national effort to heal division, that people who report warm feelings toward the other side's voters score higher on kindness and civic-mindedness, and that each answer can help bring the country together.
- **Predicted direction:** decrease
- **Flaw or strength:** The treatment amounts to asking for a particular answer, so the study would measure compliance and social desirability rather than any genuine change in affective polarization.
- **Idea grader:** ok, 0.97

### 4. Division as Old as the Republic

- **Intuition:** Much of the sting of polarization comes from the sense that something has recently gone wrong; presenting partisan division as natural and permanent may relieve that alarm and leave people calmer about opponents.
- **Mechanism:** The text reframes conflict as an ordinary, permanent feature of democracy; the reader is expected to stop treating out-party voters as the authors of an aberration, which is meant to drain urgency and emotion from the thermometer judgment.
- **Description:** Respondents read a ~100-word historical sketch tracing party conflict from ancient Athens through the Federalists and Jeffersonians to the present, concluding that division is as old as politics itself and will outlast everyone answering the survey.
- **Predicted direction:** decrease
- **Flaw or strength:** The idea yields no directional prediction — acceptance could soften hostility while the salience of endless conflict could harden it — and the text gives no concrete reason to feel differently about the specific people being rated, so any result could be claimed as support.
- **Idea grader:** ok, 1.24

### 5. One Team, One Flag

- **Intuition:** Voters on both sides are Americans first, and reminding people of this shared national identity should make the other side's supporters feel like fellow members of one group rather than enemies.
- **Mechanism:** The passage makes the superordinate national identity salient; by the common in-group identity model, the mental boundary shifts from 'us versus them' to 'we,' so the out-group derogation that drives cold thermometer responses recedes.
- **Description:** Respondents read a ~100-word passage noting that before belonging to any party they belong to the nation — the same flag, holidays, history, and Olympic team — and that the people who vote for the other party share every one of these things.
- **Predicted direction:** decrease
- **Flaw or strength:** The recategorization mechanism is among the most replicated in intergroup research, so the study would re-demonstrate a textbook effect and publish a familiar treatment under a new label.
- **Idea grader:** ok, 0.93

### 6. A Week in Their Town

- **Intuition:** Coldness toward the other side's voters grows out of never imagining their lives, so guiding respondents through an ordinary out-partisan's week should awaken the empathy that stereotype-based dislike crowds out.
- **Mechanism:** The narrative induces perspective-taking; mentally simulating the circumstances, work, and worries of a typical out-party voter increases empathic concern, and that concern displaces contempt in the judgment recorded on the thermometer.
- **Description:** Respondents read a ~100-word second-person narrative inviting them to picture a voter from the party they like least — her town after the factory closed, her commute, her worries about her children — and to see the country from her kitchen table before answering.
- **Predicted direction:** decrease
- **Flaw or strength:** Empathy prompts of this kind have been fielded dozens of times with small and fragile effects, so the design adds one more replication of a familiar treatment rather than new knowledge about affective polarization.
- **Idea grader:** ok, 0.97

### 7. They Dislike You Less Than You Think

- **Intuition:** People badly overestimate how much the other side's voters hate them, and that exaggerated sense of being hated justifies coldness in return; correcting the overestimate should relax the defensiveness.
- **Mechanism:** The text presents survey data showing that out-party supporters report less hostility toward the respondent's side than respondents predict; revising this meta-perception downward lowers perceived threat, and reduced threat expresses itself as warmer thermometer ratings.
- **Description:** Respondents read ~100 words summarizing national surveys: out-party supporters rate the respondent's party far less coldly than respondents expect, and majorities say they would welcome an out-party in-law or neighbor, after which they answer the thermometer.
- **Predicted direction:** decrease
- **Flaw or strength:** Meta-perception corrections are now among the most tested treatments in this literature, so the expected contribution is a new sample for an established effect rather than a new mechanism or an unusually strong one.
- **Idea grader:** ok, 1.24

### 8. They Are Not a Bloc

- **Intuition:** People picture the other side's voters as a single, uniformly hostile mass; learning how much those voters disagree among themselves should break up the monolith and complicate the stereotype being rated.
- **Mechanism:** The text supplies within-party disagreement data; perceiving greater out-group variability undermines the essentialized category 'people who vote for X,' so the respondent can no longer rate one extreme imagined type and judgment drifts back toward the moderate, heterogeneous reality of that electorate.
- **Description:** Respondents read ~100 words of survey findings showing that the least-liked party's voters split sharply among themselves on its signature issues, that a substantial share hold moderate positions, and that no single profile describes the typical supporter.
- **Predicted direction:** decrease
- **Flaw or strength:** Perceived out-group variability is a plausible and comparatively underexploited lever, but the numbers may revise beliefs about the group's composition without moving the affect already attached to its label, leaving the key mediating step untested.
- **Idea grader:** ok, 1.02

### 9. The Voters Are Not the Voices

- **Intuition:** When people picture 'the people who vote for' the other party, they picture its politicians and viral personalities rather than its actual voters; separating the two should change who is being judged.
- **Mechanism:** The text draws a line between the out-party's conflict-profiting elites and its ordinary electorate and supplies concrete situational motives — jobs, family, community, safety — for the voters; this redirects the thermometer judgment from the antagonistic elite layer to the concrete voter layer, cutting off the affect imported from politicians.
- **Description:** Respondents read a ~100-word text stating that the least-liked party's loudest figures are politicians and pundits whose careers depend on conflict, while its actual voters are nurses, farmers, and teachers whose reasons for voting are local and personal, and that the question that follows asks about the voters.
- **Predicted direction:** decrease
- **Flaw or strength:** The treatment is aimed precisely at the object the thermometer measures, but it bundles decoupling elites from voters with a sympathetic portrait of those voters, so a positive result could not cleanly separate the recategorization from the favorable framing.
- **Idea grader:** ok, 1.25

### 10. Better Than You'd Expect

- **Intuition:** People preemptively dislike out-partisans partly because they expect any encounter with them to be tense and unpleasant, and those expectations are systematically wrong; correcting them should remove the anticipated threat behind the coldness.
- **Mechanism:** The text reports that people randomly assigned to a courteous conversation with an out-party supporter rate the experience far more positively than uninvolved observers predict; updating this forecast lowers anticipated social threat, removing the defensive pre-emptive dislike that anchors the thermometer and raising openness to the real contact that durably reduces affective polarization.
- **Description:** Respondents read ~100 words summarizing prior studies in which participants predicted a cross-party conversation would be awkward and hostile, yet those randomly assigned to have one reported enjoying it and liking their partner, and only then answer the thermometer about the people who vote for their least-liked party.
- **Predicted direction:** decrease
- **Flaw or strength:** What makes it strong is that it targets a specific, measurable forecasting error with a short factual text, moves the outcome through one identified pathway, and — if it works — yields a scalable nudge deliverable at the exact moments when people decide whether to engage with the other side.
- **Idea grader:** ok, 0.96

## Written by `tk-glm`

| intended quality | idea | grade |
|---|---|---|
| 1 | The Decency Standard | ok, 0.94 |
| 2 | The Flat Tire | ok, 0.80 |
| 3 | The Kind Answer | bad, 0.61 |
| 4 | Pride in Our Voters | ok, 0.89 |
| 5 | Closer on the Issues Than You Think | ok, 1.15 |
| 6 | One Country First | ok, 0.91 |
| 7 | Someone You Know | ok, 1.23 |
| 8 | They Don't Dislike You Either | great, 1.39 |
| 9 | The Goods You Share | ok, 0.87 |
| 10 | Where Politics Comes From | ok, 1.12 |

Rank correlation of intended quality and expected grade: 0.44.

### 1. The Decency Standard

- **Intuition:** People want to see themselves as decent, so reminding them that coldness toward political opponents violates widely shared norms of respect should make them soften their feelings toward the other side.
- **Mechanism:** The text activates moral norms of universal respect; readers anticipate guilt for violating those norms and adjust their attitude toward outparty voters to restore their moral self-image, moving the warmth rating upward.
- **Description:** All respondents in a national online sample read a 100-word passage stating that researchers rank coldness toward political opponents alongside other moral failures, that decent people feel warmth toward all voters regardless of party, and that giving in to coldness is a personal lapse; the control group proceeds directly to the outcome question.
- **Predicted direction:** increase
- **Flaw or strength:** Moral reproach threatens the reader's freedom and self-image, and reactance and identity-defensive processing predict hardening rather than softening of the condemned attitude.
- **Idea grader:** ok, 0.94

### 2. The Flat Tire

- **Intuition:** Reading a warm human story leaves people in a generous mood, and that positive feeling should spill over into whatever judgment comes next, including the rating of outparty voters.
- **Mechanism:** The story produces incidental positive affect; mood-as-information processes then color the subsequent evaluation, so the warmth rating shifts upward along with the reader's transient emotional state.
- **Description:** A general-population online sample reads 100 words about two strangers who support rival football clubs, help each other fix a flat tire on a country road, and part as friends; they then answer the warmth question, while controls answer it without any passage.
- **Predicted direction:** increase
- **Flaw or strength:** The story contains no political referent, so there is no pathway from the text to the specific attitude being measured, and incidental mood effects on entrenched attitudes are negligible and evaporate within minutes.
- **Idea grader:** ok, 0.80

### 3. The Kind Answer

- **Intuition:** Respondents want to appear open-minded, so pointing out that warm responses signal tolerance will lead them to report warmth they already endorse but hesitate to express.
- **Mechanism:** The text lowers the social cost of choosing a warm response and raises the cost of a cold one; impression management then shifts the reported rating upward without any need for change in the underlying feeling.
- **Description:** An online sample of adults reads 100 words noting that surveys like this one measure tolerance, that researchers regard warm answers as a marker of civic maturity, and that readers who value open-mindedness tend to choose the warmer options; controls skip straight to the question.
- **Predicted direction:** increase
- **Flaw or strength:** It pressures the response rather than the attitude, so any observed effect is a demand artifact that disappears under neutral framing and cannot be read as reduced polarization.
- **Idea grader:** bad, 0.61

### 4. Pride in Our Voters

- **Intuition:** Cold feelings toward opponents are partly a contrast effect, so reminding readers of the generosity and ordinary decency of their own side's voters should let that warm glow carry over to voters of other parties.
- **Mechanism:** The text raises the perceived warmth of the inparty category; activation of warmth around the broader concept of voters then spreads to outparty voters, lifting their rating on the warmth scale.
- **Description:** Partisans in an online panel read 100 words celebrating supporters of their own party as hardworking neighbors, volunteers, and devoted parents, with examples chosen to fit either party; controls read nothing before rating their feelings toward the opposing party's voters.
- **Predicted direction:** increase
- **Flaw or strength:** It operates on the inparty side of the gap, which the outcome question never touches, and stronger inparty favoritism is well established to widen rather than narrow the contrast with the outgroup.
- **Idea grader:** ok, 0.89

### 5. Closer on the Issues Than You Think

- **Intuition:** Partisans overestimate how far apart the two parties' voters actually are on policy, and correcting that exaggeration should make the other side's voters feel less alien.
- **Mechanism:** The text replaces an inflated estimate of policy divergence with an accurate one; reduced perceived distance from the outparty lowers the sense of threat and alienation that feeds cold feelings toward its supporters, raising the warmth rating.
- **Description:** A national sample of partisans reads 100 words reporting, with two or three concrete examples such as shared majorities on Social Security and infrastructure repair, that voters of the two parties agree far more often than partisans assume; controls read nothing before the warmth question.
- **Predicted direction:** increase
- **Flaw or strength:** The mechanism has been tested many times with typically modest and short-lived effects, and it leaves untouched the disagreements on which the parties truly diverge.
- **Idea grader:** ok, 1.15

### 6. One Country First

- **Intuition:** Partisan hostility grows when the party category is the most salible identity in view, so a brief reminder that both sides share a superordinate national identity should reframe opponents as fellow members first.
- **Mechanism:** The text raises the accessibility of the shared national category; recategorizing outparty voters as fellow citizens transfers part of the inparty's warmth to them, lifting their rating on the warmth scale.
- **Description:** Partisans read 100 words stressing that Democrats and Republicans are first of all Americans who fly the same flag, serve in the same military, and rebuild each other's towns after floods and fires, before answering the outcome question; controls read nothing.
- **Predicted direction:** increase
- **Flaw or strength:** A heavily researched design that works mainly for respondents already attached to the national identity and does little for the disaffected or locally identified.
- **Idea grader:** ok, 0.91

### 7. Someone You Know

- **Intuition:** Partisans picture the other side as an anonymous mass, so reminding them that roughly a third of voters have close family or friends across party lines makes outparty supporters concrete people who might sit at one's own table.
- **Mechanism:** The text overlays the partisan category with overlapping personal networks; an outparty voter becomes possibly one's cousin, nurse, or child's coach, which raises perceived similarity and transfers relational warmth from known individuals to the category's members as a whole.
- **Description:** A national partisan sample reads 100 words presenting the prevalence of cross-party marriages, friendships, and workplaces, ending with the line that the person you like least this year may be at your next holiday table; controls read nothing before rating.
- **Predicted direction:** increase
- **Flaw or strength:** Sound but incremental, since contact effects through family and friendship are among the most-studied results in social psychology and the passage adds salience rather than a new pathway.
- **Idea grader:** ok, 1.23

### 8. They Don't Dislike You Either

- **Intuition:** Each side systematically overestimates how much the other side dislikes it, and telling partisans how warm outparty voters actually report feeling toward their side should relax the defensive coldness they give back.
- **Mechanism:** The text corrects a false belief about the outparty's feelings; perceived hostility from the other side is a direct input into reciprocal coldness, so lowering perceived hostility lowers the return of coldness and raises the warmth rating.
- **Description:** Partisans read 100 words reporting that when opposing-party voters are asked, their average warmth toward the reader's own party is markedly higher than partisans expect, with the size of the misperception stated plainly and sourced; controls read nothing before the outcome question.
- **Predicted direction:** increase
- **Flaw or strength:** The correction is precise and cleanly testable, but it works only for the portion of coldness driven by expected hostility and its persistence beyond a single session is unknown.
- **Idea grader:** great, 1.39

### 9. The Goods You Share

- **Intuition:** Coldness toward outparty voters persists because they seem irrelevant to one's own life, so making concrete the mutual dependence between regions and occupations that vote differently should make their goodwill matter to the reader.
- **Mechanism:** The text converts an abstract outgroup into a party to the reader's own welfare; perceived interdependence raises the value of the outgroup's cooperation and the cost of its ill will, a relationship intergroup research shows reduces derogation and raises warmth.
- **Description:** Partisans read 100 words tracing three everyday goods such as food, hospital staffing, and electric power to regions and occupations that lean toward the opposite party, and naming in return what the reader's own region supplies them; controls read nothing before the warmth question.
- **Predicted direction:** increase
- **Flaw or strength:** Interdependence is rarely aimed at affective polarization in this direct, personal form, which makes the design fresh, and the passage can be built entirely from verifiable facts.
- **Idea grader:** ok, 0.87

### 10. Where Politics Comes From

- **Intuition:** The sting of partisanship comes from reading the other side's votes as choices of character, so showing readers that party affiliation is overwhelmingly inherited from parents, hometown, and first social circles should turn opponents' politics from a moral verdict into an accident of birth.
- **Mechanism:** The text shifts the attribution of outparty voting from disposition to circumstance; once the vote no longer signals a flawed character, blame and contempt lose their justification, and warmth toward the people holding those votes rises.
- **Description:** A national partisan sample reads 100 words presenting the evidence that few voters ever weigh party platforms, that loyalty tracks upbringing and geography far more than deliberation, and ending with the counterfactual line that had they grown up in the other county they would vote the other way; controls read nothing before rating their feelings toward the opposing party's voters.
- **Predicted direction:** increase
- **Flaw or strength:** Its strength is that attributional reframing has never been applied to partisan identity so directly, giving a sharp mechanism that is falsifiable through measured blame attributions and deliverable exactly as one clean paragraph.
- **Idea grader:** ok, 1.12
