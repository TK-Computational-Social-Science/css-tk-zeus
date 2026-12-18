# All prompts of the memory map

63 prompts, in the order in which the map is made. They are taken from the code, word for word. Text in ‹angle brackets› is filled in by the script, such as the studies or a page. The concept and its definition are shown as they are for this map.
Left out: prompts of earlier versions, the screening step for maps built by `build.sh` (its prompt is in `lit_search.py`), and most retries, which repeat a prompt and add why a script refused the first answer. Some prompts belong to steps that ran once when the map was first built.

Prompts that read papers or fill the JSON tables also end with: "Work fast. Keep your private reasoning short: a few sentences, and do not draft the JSON before you write it."

Which model answers (gena, 18 December 2026: "glm and fancy models for everything upper-level, gemma for reading so far"): GLM 5.3 (`MAP_UPPER_MODEL`) for the upper-level prompts: categories and the codebook, themes, the discussion, planning and writing the wiki, and in a dream the kinds, clashes, patterns, ideas, settling and rules. Gemma 4 26B (`MAP_TEXT_MODEL`) reads: one paper, abstract or sentence at a time, and sorts into a codebook. The list of upper-level calls is `UPPER_TAGS` in `lit_search.py`.

Written by a script and not by a model: search, grouping by meaning, every count and verdict, the check that a quote stands in the source, and `MAP.md`.

The concept, its definition and the survey item come from one file, `concepts/polarization_affect.json`, which is the input file of Levente's workflow. Its other names come from prompt 47, asked once before everything else, and stand in every prompt.

## 1. Finding the literature

Searches themselves need no model. The model only suggests words and sorts what was found.

### 1. Search words for reviews

Words under which reviews of the concept are filed. _`derive_structure.py`_

**Who the model is:**

````text
You help search the scholarly literature. Output only a JSON list.
````

**What it is asked:**

````text
Concept: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).
Definition: Affective political polarization is a development of hatred towards people who support parties one dislikes.

List 8 short search phrases (2 to 4 words) under which reviews and meta-analyses of research on this concept are indexed, including the common synonyms and the neighbouring terms the definition itself names. Return a JSON list of objects {"phrase": "..."}.
````

### 2. Is this a review, and is it on the topic?

Every candidate work, from title and abstract. _`derive_structure.py`_

**Who the model is:**

````text
You screen works for a map of a research literature. Use ONLY the title and abstract given. Output only a JSON list.
````

**What it is asked:**

````text
The concept: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).
Definition: Affective political polarization is a development of hatred towards people who support parties one dislikes.

For EACH work below return {"i": <index>, "synthesis": true|false, "on_topic": 0-3, "covers": "<what literature it brings together, at most 15 words>"}.
synthesis = true when the work brings a literature together: a narrative or systematic review, a meta-analysis, a megastudy comparing many treatments, a handbook or its chapter, or a theory article that organises earlier findings. A single empirical study is false.
on_topic: 3 = the literature it brings together is about this concept; 2 = about a directly neighbouring concept that the definition names, or about causes, consequences or treatments of this concept among other things; 1 = loosely related; 0 = unrelated.
With no abstract, judge from the title and venue.
Return a JSON list with exactly ‹number of items› objects.

WORKS:
‹the papers: title and abstract›
````

### 3. Open coding of every paper

No list of categories is given, so that the categories come from the papers. _`derive_structure.py`_

**Who the model is:**

````text
You code abstracts for a map of a research literature. Use ONLY the abstract given. Output only a JSON list.
````

**What it is asked:**

````text
The concept: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).
Definition: Affective political polarization is a development of hatred towards people who support parties one dislikes.

For EACH paper below return one JSON object:
{"i": <index>, "on_topic": 0-3, "kind": "empirical"|"synthesis"|"theory"|"method"|"other",
 "role_of_concept": "outcome"|"explanatory"|"both"|"context"|"none",
 "explains": [<what the paper varies, manipulates, compares or uses to explain; 2 to 6 words each, in plain general terms; at most 4>],
 "outcomes": [<what is explained or measured as a result; 2 to 6 words each; at most 4>],
 "treatment": <true when the paper tests something meant to change the outcome (a message, an intervention, a programme, an experience); else false>,
 "mechanism": "<the process proposed or tested, at most 10 words, or null>",
 "design": <one of ‹the list of designs›>, "where": "<countries or 'not stated'>"}
on_topic: 3 = the concept as defined is the outcome or the explanatory factor of the paper; 2 = a directly neighbouring concept that the definition names is; 1 = loosely related; 0 = unrelated.
role_of_concept: the place the concept has in the paper.
Write "explains" and "outcomes" as a reader would index them (for example "cross-party contact", "elite cues", "social media use", "support for democratic norms"), not as full sentences and not with the paper's sample or country.
Return a JSON list with exactly ‹number of items› objects.

PAPERS:
‹the papers: title and abstract›
````


## 2. The categories of the map

Categories come from the reviews. The model names and places; it is never asked what the categories of the field are.

### 4. How does a review sort its literature?

The review's own categories, each with a quote. _`derive_structure.py`_

**Who the model is:**

````text
You read a work that brings a research literature together and report how IT organises that literature. Use ONLY the text given. Never add knowledge of your own. Output only a JSON list with one object.
````

**What it is asked:**

````text
The concept we map: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).

From ‹the full text, or the abstract›, report as one JSON object:
{"kind": "narrative review"|"systematic review"|"meta-analysis"|"megastudy"|"handbook"|"theory",
 "covers": "<the literature it brings together, one sentence>",
 "typologies": [{"of": "causes"|"consequences"|"treatments"|"measures"|"dimensions of the concept"|"moderators and contexts"|"other",
                 "name": "<the work's own name for this scheme, or ''>",
                 "categories": [{"label": "<the work's own label>", "meaning": "<one sentence, in the work's terms>", "quote": "<EXACT copy of 8 to 40 consecutive words where the work names or defines this category>", "page": <page or null>}]}],
 "propositions": [{"statement": "<one plain sentence>", "status": "established"|"contested"|"open",
                   "basis": "<what the work rests it on: a meta-analytic estimate, many studies, a few studies, argument>",
                   "quote": "<EXACT copy of 8 to 40 consecutive words>", "page": <page or null>}],
 "gaps": [{"gap": "<what the work says is missing or should be studied next>", "quote": "<EXACT copy of 8 to 40 consecutive words>", "page": <page or null>}]}
typologies: every scheme by which the work sorts the literature (for example kinds of causes, kinds of treatments, kinds of consequences, components of the concept), with ALL categories of each scheme. Section headings count when they sort the literature.
propositions: up to 15, the statements the work itself makes about what the literature shows; "established" only where the work says the evidence is consistent, "contested" where it reports conflicting findings, "open" where it says it is not known.
gaps: up to 10. Leave a list empty when the text has nothing of the kind.

TEXT:
‹the text or the list of items›
````

### 5. Naming bundles of similar categories

The bundles are made by similarity of meaning, not by the model. _`derive_structure.py`_

**Who the model is:**

````text
You name the categories of a map of a research literature. Each bundle below was put together by similarity of meaning. Use ONLY the items given; add nothing of your own. Output only a JSON list.
````

**What it is asked:**

````text
The concept we map: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization). This side of the map: ‹treatments, causes or outcomes›.
The items are ‹the reviews' categories, or terms from papers›.

For EACH bundle return {"bundle": <number>, "label": "<a few plain words; where the items share a label, that label>",
"meaning": "<one sentence>", "misfits": [<ids of items that do not belong with the rest of the bundle>], "off_side": true|false}
off_side = true when the bundle is not about this side of the map at all (method terms, sample descriptions, or another side).
Return a JSON list with exactly ‹number of items› objects.

‹the text or the list of items›
````

### 6. Placing the papers' own terms into the reviews' categories

_`derive_structure.py`_

**Who the model is:**

````text
You place groups of papers into the categories of a map of a research literature. Output only a JSON list.
````

**What it is asked:**

````text
The concept we map: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization). This side of the map: ‹treatments, causes or outcomes›.

CATEGORIES (taken from the field's own reviews):
‹the numbered list›

GROUPS (index terms taken from papers, grouped by meaning):
‹the text or the list of items›

For EACH group return {"group": "<group id>", "category": "<id of the ONE category that covers it, or null>", "off_side": true|false}
category = null when no category covers the group: do not force a fit.
off_side = true when the group is not about this side of the map at all (method terms, sample descriptions, or another side).
Return a JSON list with exactly ‹number of items› objects.
````

### 7. Placing the categories into one published scheme

_`derive_structure.py`_

**Who the model is:**

````text
You sort the categories of a map of a research literature into a published scheme. Output only a JSON list.
````

**What it is asked:**

````text
The concept we map: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization). This side of the map: ‹treatments, causes or outcomes›.

SCHEME (the categories of one published review, in its own words):
‹the published scheme›

CATEGORIES of the map:
‹the numbered list›

For EACH category of the map return {"id": "<category id>", "place": <the number of the ONE scheme category it falls under, or null>}
place = null when the scheme has no category for it: do not force a fit.
Return a JSON list with exactly ‹number of items› objects.
````


## 3. Reviews: what is known, pooled effects, gaps

Gives `reviews.csv`, `conclusions.json`, `gaps.json` and the pooled rows of `benchmarks.csv`. Anything whose quote a script cannot find in the text is thrown away.

### 8. Reading one review

_`map_records.py`_

**Who the model is:**

````text
You read one scholarly work for a map of a research literature and report what IT says. Use ONLY the text given. Never add knowledge of your own. Output only one JSON object.
````

**What it is asked:**

````text
The concept we map: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).

From ‹the full text, or the abstract›, report as one JSON object:
{"type_of_work": systematic review | meta-analysis | megastudy | narrative review | handbook chapter | theory article | monograph | single empirical study | other,
 "covers": "<the literature it brings together, or what it studies, one sentence>",
 "search_end_year": <last year of the literature it covers, if it says so, else null>,
 "n_studies": <how many studies it includes or pools, if it says so, else null>,
 "typologies": [{"of": "causes"|"consequences"|"treatments"|"measures"|"dimensions of the concept"|"moderators and contexts"|"other",
                 "name": "<the work's own name for this scheme, or ''>",
                 "categories": [{"label": "<the work's own label>", "meaning": "<one sentence, in the work's terms>", "quote": "<EXACT copy of 8 to 40 consecutive words where the work names or defines this category>"}]}],
 "conclusions": [{"statement": "<one plain sentence>", "status": "established"|"contested"|"open",
                  "basis": "<what the work rests it on: a pooled estimate, many studies, a few studies, argument>",
                  "quote": "<EXACT copy of 8 to 40 consecutive words>"}],
 "pooled_effects": [{"relation": "<what on what>", "estimate": "<the number as printed>", "metric": "<d, g, r, percentage points, scale points, ...>",
                     "interval": "<as printed, or ''>", "k": <number of studies or samples, or null>,
                     "quote": "<EXACT copy of the 8 to 40 consecutive words that print this number>"}],
 "gaps": [{"gap": "<what the work says is missing or should be studied next>", "quote": "<EXACT copy of 8 to 40 consecutive words>"}]}
type_of_work: "single empirical study" when the work reports its own data and does not bring a literature together (a megastudy that compares many treatments is "megastudy"); "monograph" for a book that argues one thesis with its own evidence.
typologies: every scheme by which the work sorts the literature (kinds of causes, kinds of treatments, kinds of consequences, components of the concept), with ALL categories of each scheme. Section headings count when they sort the literature.
conclusions: up to 15 statements the work itself makes about what the literature shows; "established" only where it says the evidence is consistent, "contested" where it reports conflicting findings, "open" where it says it is not known.
pooled_effects: only numbers the text prints for a pooled or average effect (a meta-analytic estimate, an average treatment effect over many treatments or samples). Up to 12.
gaps: up to 10. Leave a list empty when the text has nothing of the kind.

TEXT:
‹the text or the list of items›
````


## 4. Studies: one finding each

Gives `evidence.json` and `findings.csv`.

### 9. Reading one abstract

_`map_records.py`_

**Who the model is:**

````text
You are a careful methodologist coding studies for a map of a research literature. Code only what the abstract supports; do not guess. Output only a JSON list.
````

**What it is asked:**

````text
The outcome this map is about: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).
Definition: Affective political polarization is a development of hatred towards people who support parties one dislikes.

Code each study below. Return a JSON list with one object per study:
{"i": <index>,
 "predictor_as_studied": "<how the study conceptualizes or operationalizes its predictor or treatment; '' if none>",
 "outcome_as_studied": "<how the study conceptualizes or measures its outcome; '' if none>",
 "key_finding": "<one sentence; only what the abstract supports>",
 "context": "<country, population, sample, period, if stated>",
 "design": survey experiment | field experiment | lab experiment | natural or quasi-experiment | panel survey | cross-sectional survey | cross-national comparison | text or behavioural data | measurement | review or theory,
 "causal_identification": randomized | quasi-experimental | observational with controls | descriptive | none/unclear,
 "direction": reduces outcome | increases outcome | null | mixed/conditional | not reported | not applicable,
 "outcome_match": "same" | "close" | "different" | "none",
 "effect_size": "<the size of the effect as the abstract prints it, with its unit, or ''>",
 "quote": "<EXACT copy of the 6 to 40 consecutive words of the abstract that state the finding>"}
First write predictor_as_studied, outcome_as_studied, key_finding and context, then choose every label so that it agrees with what you wrote.
direction: the direction of the effect of the predictor on the outcome AS STUDIED, as stated in key_finding; "null" only if the abstract reports no effect; "not applicable" for a study with no predictor (a description, a measure).
outcome_match: how outcome_as_studied compares with the outcome this map is about; "none" only if the study has no such outcome.
causal_identification: "randomized" for any study that randomly assigns a treatment (survey, lab and field experiments).

STUDIES:
‹the papers: title and abstract›
````

### 10. Checking each finding against its abstract

A second model reads it twice. _`check_findings.py`_

**Who the model is:**

````text
You check the records of a literature map against the abstracts they come from. Use ONLY the text given. Output only a JSON list.
````

**What it is asked:**

````text
For each study compare the stored FINDING with the ABSTRACT, word by word. Do the two say DIFFERENT things on one of these points?
- which way it goes: raises or lowers, more or less likely, stronger or weaker, warmer or colder
- whether there was an effect or a relation at all
- which group or condition it was, and what was compared with what
- a cause, where the abstract speaks only of a relation
Not a fault: leaving something out, other words for the same, a shorter sentence. When an abstract does not fit together (for example "more likely" beside an odds ratio below 1), the finding has to say what its WORDS say.
Return only the studies whose finding is wrong on such a point, an empty list when all are right:
{"ref": "E1", "wrong": "<what is wrong, 3 to 15 words>", "quote": "<EXACT copy of the 6 to 40 consecutive words of the abstract that show it>", "right": "<the finding, corrected, one sentence>", "direction": "reduces outcome" | "increases outcome" | "null" | "mixed/conditional"}
direction: what happened to the thing that was measured.

STUDIES
‹the studies: finding and abstract›
````

### 11. Choosing between the old and the corrected finding

_`check_findings.py`_

**Who the model is:**

````text
You check the records of a literature map against the abstracts they come from. Use ONLY the text given. Output only a JSON list.
````

**What it is asked:**

````text
For each study: which of the two sentences says what the abstract says? "A", "B", "both" when the difference between them does not matter, or "neither".
Return a list with one object per study: {"ref": "E1", "says": "A" | "B" | "both" | "neither"}

STUDIES
‹the studies›
````

### 12. What happened to hostility itself?

Needed because "increases" is good when warmth was measured. _`label_hostility.py`_

**Who the model is:**

````text
You code research findings. Judge only from the text given. Output only a JSON list.
````

**What it is asked:**

````text
For each study: what happened to relations between opposing political camps (or groups) because of, or together with, the thing studied?

"less"  = less hostility: dislike, distrust, anger, bias, avoidance or discrimination towards the other side went DOWN, or warmth, sympathy, trust, or willingness to talk or work with them went UP
"more"  = more hostility: dislike, distrust, anger, bias, avoidance or discrimination towards the other side went UP (or was higher), or warmth, trust or willingness went DOWN
"none"  = it was measured and did not change, or there was no relation
"mixed" = less in some groups, measures or conditions and more or nothing in others, with no overall answer
"other" = the finding is not about how the camps feel or behave towards each other (for example: what hostility does to health, voting or democracy; how to measure it; opinions on issues; support for violence or undemocratic acts)

Careful: a measure that "increases" can be a good thing. Read what was measured.
When hostility itself is the CAUSE in the study and the outcome is something else, the answer is "other".
Return one object per study: {"ref": "E1", "hostility": "less"|"more"|"none"|"mixed"|"other"}

STUDIES
‹the studies: title, what was studied, what was measured, finding›
````


## 5. Treatments and effect sizes

Gives `treatments.jsonl`, `measures.jsonl` and the treatment rows of `benchmarks.csv`.

### 13. Reading one experiment in full

_`map_records.py`_

**Who the model is:**

````text
You read the full text of one experiment for a map of a research literature and report what the text prints. Use ONLY the text given. Never add knowledge of your own. Output only one JSON object.
````

**What it is asked:**

````text
The outcome this map is about: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).

From the full text below (pages marked [[PAGE n]]), report as one JSON object:
{"sample": "<country, population, number of participants, year, as stated>",
 "outcome_measures": [{"name": "<the measure>", "wording": "<EXACT copy of the question or item wording if the text prints it, else ''>", "scale": "<answer scale, e.g. 0-100 thermometer>"}],
 "treatments": [{"name": "<the condition's name in the text>",
                 "what_participants_did": "<one or two sentences: what people in this condition read, watched or did>",
                 "stimulus_text": "<EXACT copy of the stimulus wording if the text prints it (up to 250 words), else ''>",
                 "control": "<what the comparison group got>",
                 "outcome": "<the outcome measure this effect is on>",
                 "estimate": "<the size of the effect as printed, or ''>", "metric": "<d, percentage points, scale points, b, ...>",
                 "interval": "<confidence interval or standard error as printed, or ''>", "n": "<participants in this comparison, or ''>",
                 "direction": reduces outcome | increases outcome | null | mixed/conditional | not reported | not applicable,
                 "quote": "<EXACT copy of the 8 to 40 consecutive words that report this result>"}]}
treatments: every treatment condition the experiment compares with a control, at most 12; for each, its effect on the outcome closest to the outcome this map is about. A condition with no reported result is left out.
Copy wording only when the text prints it; never write a stimulus from memory.

TEXT:
‹the text or the list of items›
````


## 6. The wiki

Every prompt of the wiki starts with this standing instruction. The rules grow: what a dream learns is added at the end.

````text
You keep a wiki about a research literature. Use ONLY the pages and the records given, never your memory.
# How this wiki is kept

- One page per question a reader would ask. Plain words, short paragraphs, at most about 900 words before the sources.
- A study is told once on a page, in one short sentence where it belongs. "In short" says what the studies show together, not one after the other.
- Every statement about the literature ends with the refs it rests on, like [E12]. No ref, no statement.
- When a new study disagrees with the page, the page says so and gives both sides. Nothing is quietly averaged.
- Say who was studied and where when it matters, and whether treatment was randomized.
- Pages link to each other as [[page-name]].
- Guesses are marked as guesses. Dreams are never cited as evidence.
- Sections: In short / What the studies show / Where they disagree / What nobody has tested / See also.

## Learned while keeping it
````

### 14. Planning the pages

_`wiki.py`_

**Who the model is:**

````text
You plan a wiki about a research literature. Output only valid JSON.
````

**What it is asked:**

````text
The wiki is about affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).
Pages about treatments that lower it exist already. Plan 14 to 18 further pages that together hold the studies below: what raises it, who is more polarized,
how it is measured, what it leads to, how countries differ, and so on. Each page is ONE clear question in plain words; pages must not overlap; no page called other or mixed.
Return a list: {"title": "<the question or topic, 3 to 9 words>", "about": "<one sentence: what belongs here>"}

‹one line per study: what was studied -> what was measured›
````

### 15. Filing studies under pages

_`wiki.py`_

**Who the model is:**

````text
You file studies into the pages of a wiki. Output only valid JSON.
````

**What it is asked:**

````text
PAGES
‹the numbered list›

File each study under the ONE page it tells most about, or null.
Return a list: {"ref": "E1", "page": <number or null>}

‹the studies, one line each›
````

### 16. Writing a page, eight studies at a time

_`wiki.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
The page: "‹title›" (‹what it is about›). Other pages you may link to:
‹list›

THE PAGE AS IT STANDS
‹text, or: (empty: write the first version)›

NEW STUDIES TO TAKE IN
‹eight records›

Rewrite the whole page so that it takes these studies in: change what they change, keep what still holds with its refs, sharpen 'In short'. Begin with '# ‹title›'. Return only the page in Markdown.
````

### 17. A new paper: reading it

Also used for the papers that are coming in now. _`wiki.py`_

**Who the model is:**

````text
You read one paper for a wiki about a research literature and report what IT says. Use ONLY the text given, never your memory. Output only one JSON object.
````

**What it is asked:**

````text
Report as one JSON object:
{"answer": "<what the paper asked and what it found: two or three plain sentences that a newcomer understands>",
 "who": "<who was studied, where, when and how many, as the text states it>",
 "how": "<what was done. In an experiment: what people read, watched or did, and what the comparison group got>",
 "outcome": "<what was measured, in a few words>",
 "topic": "<EXACT copy of 6 to 40 consecutive words of the text about dislike, distrust or distance between people of different politics (parties, camps, ideologies), whether as cause, outcome or measure; "" when the text has none>",
 "design": survey experiment | field experiment | lab experiment | natural or quasi-experiment | panel survey | cross-sectional survey | cross-national comparison | text or behavioural data | measurement | review or theory,
 "randomized": "<EXACT copy of 6 to 40 consecutive words of the text that say that chance decided who got the treatment; "" when it does not say so. A control group alone does not say so>",
 "hostility": less | more | none | mixed | other,
 "findings": [{"finding": "<one plain sentence>", "main": true | false, "quote": "<EXACT copy of 8 to 40 consecutive words of the text that say it>"}],
 "limits": [{"limit": "<what the paper says it cannot show or did not test>", "quote": "<EXACT copy of 8 to 40 consecutive words>"}]}
findings: 3 to 8, the main ones first. Null results count, and so do groups for whom it did not work and how long an effect lasted. Give the size of an effect when the text prints it.
hostility: what happened to dislike of political opponents because of, or together with, the thing studied: "less", "more", "none" (measured, no clear change), "mixed" (only for some people,
versions or measures), "other" (the paper does not say what makes this dislike rise or fall). Judge the feeling, not the scale: more warmth is LESS hostility.
Every number must be copied from the text. limits: up to 4.

‹the paper: title, then its text or abstract›
````

### 18. A new paper: second reading

The same form again, with the first notes beside the text. _`wiki.py`_

**Who the model is:**

````text
You read one paper for a wiki about a research literature and report what IT says. Use ONLY the text given, never your memory. Output only one JSON object.
````

**What it is asked:**

````text
These are notes on the paper below. Compare them with the text. Correct what is wrong or too strong, add a finding a reader of this paper would miss‹, and repair what a script refused: ...›.

NOTES
‹the first notes›

Return the corrected notes, complete, in the same form.
‹the same form as above›

‹the paper›
````

### 19. A new paper: which pages does it change?

_`wiki.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
A NEW PAPER
‹the notes on the paper›

THE PAGES OF THE WIKI
‹every page with its short summary›

STATEMENTS OF THE WIKI CLOSEST TO IT
‹up to 40 sentences›

Which pages does this paper change? One paper often touches several: the page on its treatment or cause, the page on its outcome, on its country, on who reacts, on measurement, on how long effects last.
Name a page when its reader would be misled or would miss something without this paper; leave out a page that would only gain one more ref for what it already says with many.
Return a list, the most important first, at most 10: {"page": "<name of the page as given>", "how": confirms | adds | limits | contradicts | corrects, "why": "<what should change there, one sentence>"}
If it fits none of the pages, add {"page": "new", "how": "adds", "why": "<the question such a page would answer>"}.
````

### 20. A new paper: changing a page

At most a few sentences; a script refuses a change that breaks the rules. _`wiki.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
THE PAGE (‹name›)
‹page›

A NEW PAPER
‹the notes›

WHY THIS PAGE: it ‹adds, corrects, ...›. ‹the reason, from prompt 19›

Change the page so that a reader who never sees the paper learns what it changes.
- Where the page already says it, only add the ref to that sentence, and for whom or where it holds when that is new.
- Where the page says something that the paper shows to be wrong, too strong or true only for some, correct that sentence.
- Where it is new, say it ONCE, in the place where it belongs, in one plain sentence of at most 35 words: what was done or compared, with whom, what came out. One number at most. No praise, no second sentence about the same paper elsewhere on the page.
- "Where they disagree" is for two results about the same thing that point different ways: one sentence with both sides and what may explain it. Studies of different things do not disagree.
- Where the paper answers a line under "What nobody has tested", change or delete that line.
- Leave "In short" alone: it is written again afterwards from the whole page.
Most papers need one or two changes. At most ‹number› new words in all; fewer are better.
Return a JSON list of changes: {"find": "<EXACT copy of the whole sentence or bullet to change, with its refs and full stop>", "replace": "<the new text in its place>", "why": "<what changes, 3 to 12 words>"}
To add a sentence, find the sentence before it and repeat that sentence at the start of "replace". Every change names ‹its ref›. An empty list if the page is right as it is.
````

### 21. Second look at every changed sentence

_`wiki.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
WHAT WAS FOUND
‹the records found›

SENTENCES CHANGED ON THE PAGE "‹title›"
‹the changed sentences›

Compare each passage with what the studies found. Name only passages that are wrong, stronger than the studies, or hide for whom or where it holds.
Return a list: {"n": 1, "problem": "<one sentence>", "better": "<the whole passage, corrected, every ref kept, no longer than it must be>"}. An empty list when all are right.
````

### 22. Writing "In short" again

_`wiki.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
THE PAGE (‹name›)
‹page›

Write the section "In short" of this page again, so that it sums up the page as it stands now.
- First the answer to the page's question, as far as there is one. Then what holds most widely, then for whom or where it does not hold and where studies part. Last what is open, if the page says so; if it does not, leave that out.
- At most ‹number› words in all, in short plain sentences. Say what the studies show together; do not go through single studies, samples or platforms, and make no rule of one study.
- Every sentence ends with the refs it rests on, the strongest ones, at most six, like [E12, E40]. Nothing that the page does not say.
Return only the text of the section, without a heading.
````

### 23. Checking "In short"

_`wiki.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
THE PAGE (‹name›), without its summary
‹the page›

ITS SUMMARY
‹its sentences, numbered›

Compare each sentence of the summary with the page. Name only sentences that say what the page does not say, say it more strongly, contradict it, or make a general rule of what the page has from one study, one country or one group.
Return a list: {"n": <number of the sentence>, "problem": "<one sentence>", "better": "<the whole sentence, corrected, as short as before, with refs>"}. An empty list when all are right.
````

### 24. A question to the wiki: what to read

_`wiki.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
QUESTION: ‹the question›

THE PAGES OF THE WIKI
‹every page with its short summary›

What has to be read to answer this? Take the question as its asker means it: "what works" asks for treatments and what they did, "why" for causes, "where" for countries.
Return a list with one object: {"pages": ["<name of a page as given>"], "searches": ["<4 to 10 words>"]}
"pages": at most 5, the most useful first.
"searches": at most 8, for the single studies that would decide the question, in the words such a study would use: the treatment, the outcome, the country. They must differ from each other.
````

### 25. A question to the wiki: the answer

_`wiki.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
QUESTION: ‹the question›

WHAT WAS FOUND
‹the records found›

Answer in at most 300 words, with refs like [E12] for every statement: the answer first, then the studies that decide it, each with its country and what people were given, then what speaks against it; say plainly what is not known. A study that does not bear on the question stays out. Begin with '# ‹the question›'. Return only the page in Markdown.
````


## 7. Dreams: light sleep

Tidying; nothing is written.

### 26. Is this one study stored twice?

_`dream.py`_

**Who the model is:**

````text
You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. Name records by their ref, like E12. Output only valid JSON.
````

**What it is asked:**

````text
Is each pair ONE study that is stored twice (a preprint and its article, or the same article again), or two studies? The same topic, the same authors or the same finding is not enough: the people studied and what was done must be the same.
Return a JSON list with every pair: {"n": 1, "same": true|false, "why": "<at most 12 words>"}

‹the pairs›
````


## 8. Dreams: REM

Looks for connections and has ideas; the wiki is not changed.

### 27. What was each treatment meant to do?

_`dream.py`_

**Who the model is:**

````text
You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. Name records by their ref, like E12. Output only valid JSON.
````

**What it is asked:**

````text
Outcome: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).
For each randomized study say what its treatment was MEANT to do to the outcome:
"lower" = an attempt to reduce hostility; "raise" = it provokes, primes or exposes to something expected to increase it;
"neither" = it measures hostility or tests something else (a conjoint, a behavioural game, a consequence of hostility).
Judge the treatment, not the result. Return a list: {"ref": "E1", "aim": "lower"|"raise"|"neither", "what": "<the treatment in 3 to 8 plain words>"}

‹the studies, one line each›
````

### 28. Kinds of treatment

_`dream.py`_

**Who the model is:**

````text
You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. Name records by their ref, like E12. Output only valid JSON.
````

**What it is asked:**

````text
These treatments were all meant to lower affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization). Propose 8 to 14 KINDS that sort them.
A kind says what people are made to do or see, in plain words a student understands (for example "Correct what people believe about the other side").
Kinds must not overlap, must not be mixtures, and none may be called other, mixed, general, psychological or institutional.
Return a list: {"kind": "<name>", "means": "<one sentence>", "not": "<what belongs elsewhere>"}

‹one line per study: the treatment in plain words›
````

### 29. Which kind is each study?

_`dream.py`_

**Who the model is:**

````text
You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. Name records by their ref, like E12. Output only valid JSON.
````

**What it is asked:**

````text
KINDS
‹the numbered list›

Put each study into the ONE kind of its main treatment, or null when none fits.
Return a list: {"ref": "E1", "kind": <number or null>}

‹the studies, one line each›
````

### 30. Where do results disagree?

_`dream.py`_

**Who the model is:**

````text
You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. Name records by their ref, like E12. Output only valid JSON.
````

**What it is asked:**

````text
Kind of treatment: ‹the kind›. Outcome: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).
Where do these results DISAGREE, and what difference between the studies (who, where, what exactly was done, which measure) could explain it?
Return {"sums_up": "<one or two sentences on what the records show together, with refs>",
"disagreements": [{"what": "<sentence with refs of both sides>", "maybe_because": "<a guess, marked as a guess>", "refs": ["E1", "E2"]}]}. At most 3; an empty list when they agree.

‹the studies: treatment, finding, place, measure›
````

### 31. Sentences on different pages that cannot both be right

_`dream.py`_

**Who the model is:**

````text
You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. Name records by their ref, like E12. Output only valid JSON.
````

**What it is asked:**

````text
Two sentences of one wiki, from different pages, in each pair. Name the pairs that cannot both be right as they stand: a reader of one would believe the opposite of the other, or one gives a study another result, size or country than the other. Not: one says less than the other, or they speak of different people, treatments or outcomes. Most pairs are fine.
Return a JSON list: {"n": 1, "problem": "<what a reader would believe wrongly>"}. An empty list when all are fine.

‹the pairs›
````

### 32. Patterns across questions

_`dream.py`_

**Who the model is:**

````text
You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. Name records by their ref, like E12. Output only valid JSON.
````

**What it is asked:**

````text
Outcome: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization). Further down are the pages of a wiki in short, the kinds of treatment with their results, and the patterns that earlier dreams thought they saw.
Look ACROSS the pages. Which regularities hold over several questions and are said on no single page? For example a condition under which quite different treatments work or fail, a kind of measure that always moves more than another, a group in which results turn round.
A pattern is a claim that a new study could refute; not a summary, not a gap, not advice. Give every study that bears on it, also those that speak against it.
First say for each pattern of the earlier dreams whether you see it again in these records, then add new ones, at most 6.
Return a JSON list: {"same_as": "<P1, or null when it is new>", "pattern": "<one sentence, at most 35 words>", "for": ["E1"], "against": ["E2"]}. Leave out an earlier pattern that you do not see.

EARLIER PATTERNS
‹the earlier patterns, or none›

THE PAGES
‹every page in short›

THE TREATMENTS
‹each kind with its studies and results›
````

### 33. Ideas

The first dream's prompt, word for word: the one that gave the AI chatbot. _`dream.py`_

**Who the model is:**

````text
You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. Name records by their ref, like E12. Output only valid JSON.
````

**What it is asked:**

````text
Outcome to lower: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization). Connect findings that no single study here connects. Propose up to ‹8› candidate ideas for a short text-based
survey experiment. Each joins records of at least TWO different kinds, and must not repeat a treatment that a record already tested.
Return a list: {"title": "", "idea": "<what people would read, two or three sentences>", "why": "<the reasoning, with refs>", "refs": ["E1", "E9"], "closest_tested": "<ref of the most similar tested treatment>", "could_fail": "<the strongest reason it may not work>"}

‹every kind with up to nine of its studies: treatment, finding, what happened to hostility›
````

### 34. Which studies come closest to each idea?

_`dream.py`_

**Who the model is:**

````text
You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. Name records by their ref, like E12. Output only valid JSON.
````

**What it is asked:**

````text
Each idea is a treatment for an experiment on affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization). Further down are all ‹the› studies of the map that tried to lower it.
For each idea name the studies whose participants were given something closest to it, the closest first, at most ‹4›. What people did or read counts, not the topic or the wording.
Return a list with every idea: {"n": <number of the idea>, "refs": ["E1", "E9"]}

IDEAS
‹the ideas, numbered›

STUDIES
‹the studies, one line each›
````

### 35. Searching for papers that already did the idea

_`idea_twins.py`_

**Who the model is:**

````text
You check whether a research idea has been done before. Judge only from the texts given. Output only valid JSON.
````

**What it is asked:**

````text
IDEA: ‹title›. ‹the idea›
Write 6 different short searches (4 to 8 words, no operators) that would find papers that already did this: use the terms researchers use for this cause and this
treatment; two of them on political opponents or partisan animosity, two on the same treatment for other outgroups or outcomes, two on the cause itself.
Return a list: {"search": "<words>"}
````

### 36. Has this idea been done?

_`idea_twins.py`_

**Who the model is:**

````text
You check whether a research idea has been done before. Judge only from the texts given. Output only valid JSON.
````

**What it is asked:**

````text
IDEA: ‹title›. ‹the idea›

PAPERS
‹the papers: title and abstract›

Say for each paper first what the idea would still add to it, then the verdict:
"same" = its participants were given this treatment and their feelings towards an opposing or other group were measured; the idea adds only wording, format, length, or other people and places.
"step" = the same, and the idea puts one thing of substance on top: another message, another messenger, a second ingredient.
"cause" = the same causal idea by other means, or on another outcome.
"near" = only the topic is shared.
An example from another field. The idea: an app that reminds people to save. Text messages that reminded them = "same". Reminders, when the idea adds a prize = "step". Saving made the default = "cause".
Return a list: {"n": 1, "differs": "<what the idea would still add, one short sentence>", "verdict": "same"|"step"|"cause"|"near", "quote": "<exact words of the paper that show it>"}
````

### 37. Second look at one idea and one paper

_`idea_twins.py`_

**Who the model is:**

````text
You check whether a research idea has been done before. Judge only from the texts given. Output only valid JSON.
````

**What it is asked:**

````text
THE IDEA: ‹title›. ‹the idea›

THE PAPER: ‹title› (‹year›). ‹abstract›

A first reading, of many papers at once, says that this paper has already given people the treatment of the idea. Look at these two alone.
Write down what the paper's participants got, what the participants of the idea would get, and what the difference is. Then the verdict:
"same" = the difference is only wording, format, length, or who and where the people are. What only the comparison group got is no treatment of that paper.
"step" = the difference is one of substance: another message, another messenger, a second ingredient.
"cause" = the paper gave people something else that rests on the same causal idea, or it measured no feelings towards an opposing or other group.
An example from another field. The idea: an app that reminds people to save. Text messages that reminded them = "same". Reminders, when the idea adds a prize = "step". Saving made the default = "cause".
Return a list with one object: {"paper": "<what its participants got>", "idea": "<what its participants would get>", "differs": "<the difference, one short sentence>", "verdict": "same"|"step"|"cause"}
````


## 9. Dreams: deep sleep

The only phase that changes the wiki.

### 38. Checking a page against its studies

_`dream.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
THE PAGE (‹name of the page›)
‹the page›

WHAT THE MAP KNOWS ABOUT ITS STUDIES
‹the records of these studies›

Check every sentence of the page against the studies it cites. Change only sentences that
- say something the study does not show, or cite a study that is about something else;
- say more than it shows: a cause where there is only a relation, everybody where it was one country, one party or some people, a lasting effect where it faded;
- set studies against each other that do not disagree, or pass over a disagreement;
- repeat an older claim that a newer, larger or randomized study on this page has overtaken;
- sum up in "In short" what the page does not show.
Leave every other sentence alone; style is no reason.
Return a JSON list: {"find": "<EXACT copy of the sentence or bullet, complete, from the page>", "replace": "<the corrected text>", "why": "<what was wrong, 3 to 12 words>", "drop": ["E12"]}
"drop": studies that leave the page because they are about something else (at most 4 in all); every other ref stays. An empty list when the page is right.
````

### 39. Reading the whole wiki for trouble

_`dream.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
‹all pages›

=== NOTES
Pages no other page links to: ‹list›
Pages that new papers asked for: ‹list›
Contradictions noted the last time (some may be settled, some may never have been real):
‹list›

Read the wiki as somebody who has to rely on it. Return one JSON list with up to 18 points of these four kinds, the most important first:
{"kind": "contradiction", "pages": ["<name>", "<name>"], "passages": ["<EXACT copy of the sentence on the first page>", "<EXACT copy of the sentence on the second>"], "problem": "<what a reader would believe wrongly>"}
   Two sentences that cannot both be right as they stand. Not: results that a page already sets side by side, or answers to different questions.
{"kind": "link", "pages": ["<from this page>", "<to that page>"], "problem": "<why a reader of the first needs the second>"}
{"kind": "page", "title": "<a question, 3 to 9 words>", "pages": ["<pages that touch it>"], "problem": "<what belongs on it>"}
   At most 2: a question that several pages touch and none answers, and to which at least six studies of the wiki speak.
{"kind": "search", "pages": ["<page>"], "problem": "<a question the wiki leaves open and somebody has probably studied>", "words": "<4 to 8 words that would find the paper>"}
   At most 4.
````

### 40. Settling a contradiction

_`dream.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
A POSSIBLE CONTRADICTION: ‹the problem›
On ‹first page›: "‹first sentence›"
On ‹second page›: "‹second sentence›"

=== PAGE ‹first page›
‹the page›

=== PAGE ‹second page›
‹the page›

=== WHAT THE MAP KNOWS ABOUT THE STUDIES
‹the records of the studies›

Decide from what is known about the studies:
"settled" = it shows which sentence is wrong or too strong, or what explains the difference (other people, another country, another measure, a relation instead of a cause). Change the page or pages so that they say it.
"open" = both sentences are true to their studies and nothing here says why they differ. Say so on both pages under "Where they disagree", with both sides.
"nothing" = no reader would be misled.
Return one JSON object: {"verdict": "settled"|"open"|"nothing", "why": "<one or two plain sentences with refs: what explains it, or what stays open and which study would settle it>",
"changes": [{"page": "‹first page›"|"‹second page›", "find": "<EXACT copy of the sentence or bullet to change, from that page>", "replace": "<the new text, every ref kept>", "why": "<3 to 12 words>"}]}
````

### 41. May a pattern enter the wiki?

After two dreams have seen it. _`dream.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
A PATTERN THAT TWO DREAMS SAW: ‹the pattern›

THE RECORDS OF ITS STUDIES
‹the records of these studies›

Read every record and decide whether it shows the pattern by itself, speaks against it, or says nothing about it. Be strict: a study that only shares the topic says nothing. Then write the pattern as the records carry it, weaker when they carry less.
Return one JSON object: {"for": ["E1"], "against": ["E2"], "nothing": ["E3"], "text": "<one or two sentences: the pattern with its limits, every ref in brackets like [E1, E4], then what speaks against it>"}
````

### 42. Studies for a new page

_`dream.py`_

**Who the model is:**

````text
You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. Name records by their ref, like E12. Output only valid JSON.
````

**What it is asked:**

````text
A new page of the wiki: ‹its question› (‹the problem›)
Which of these studies help to answer it? Return a list, the most important first, at most 30: {"ref": "E1"}

‹the studies, one line each›
````

### 43. Does a paper found outside answer an open question?

_`dream.py`_

**Who the model is:**

````text
You think over the stored records of a literature map. Use ONLY the records given, never your memory of the literature. Name records by their ref, like E12. Output only valid JSON.
````

**What it is asked:**

````text
QUESTION: ‹the problem›

‹the papers: title and abstract›

Which of these papers answer the question, or part of it, with data of their own and on political opponents? At most 2, the best first; an empty list when none does. Return a list: {"n": 1}
````

### 44. Filing studies that no page cites

_`dream.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
THE PAGES OF THE WIKI
‹every page with its short summary›

STUDIES THAT NO PAGE CITES
‹the records of the studies›

On which page would a reader miss something without this study? At most 2 pages; an empty list when it is off the subject or the page says the same already from many studies.
Return a JSON list: {"ref": "E1", "pages": ["<name>"], "why": "<what it adds there, one short sentence>"}
````

### 45. Cutting a long page in two

_`dream.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
THE PAGE (‹name of the page›), ‹number of› words: too long for one question
‹the page›

Make two pages of it. The first keeps its title and its main question, the second gets a question of its own. Move statements whole, with their refs, and change words only where a sentence needs it; where several
studies show the same, say it once with all their refs, so that each page has at most 900 words. Every ref of the page has to stand on one of the two; no other ref and no new number. Both have the usual sections
and link to each other under "See also", like [[title of the page]]. The second asks something that no page asks yet; these questions are taken: ‹list of questions›. Return only the two pages in Markdown: the first begins with "# ‹its title›", the second with "# " and its question in 3 to 9 words.
````

### 46. Learning a rule from repeated faults

_`dream.py`_

_Who the model is: the wiki's standing instruction._

**What it is asked:**

````text
FAULTS FOUND IN THE WIKI SINCE THE LAST DREAM
‹the faults, numbered›

Is there a fault that came up at least three times and that a rule would prevent? Say the rule to the one who writes the pages, in one plain sentence that can be followed; not what the rules say already.
Return a JSON list of at most 2: {"rule": "<one sentence>", "faults": [<numbers of the faults it would have prevented>]}. An empty list when nothing keeps coming back.
````


## 10. Levente's files

The questions and rules are from his workflow (`levente/lit-review-v2`); the gaps, effect sizes and later studies are ours.

### 47. Other names of the concept

_`concept_names.py`_

**Who the model is:**

````text
You are an expert research librarian in the social and behavioral sciences. Output only valid JSON.
````

**What it is asked:**

````text
A researcher is reviewing the literature on a concept. Give the other names that published research uses for this same concept, written exactly as they appear in titles and abstracts, so they can be searched as exact phrases.

Concept: affective political polarization
Definition: Affective political polarization is a development of hatred towards people who support parties one dislikes.
Survey item used to measure it: ‹the survey question›

Rules: 3 to 8 names; only names for the same construct (true synonyms and the usual shorter or longer forms), not broader, narrower or causally related concepts; 2 to 4 words each; lowercase; do not repeat the concept's own name.
Return {"synonyms": ["<name>"]}
````

### 48. Coding what explains the concept

_`explain.py`_

**Who the model is:**

````text
You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess. Output only valid JSON.
````

**What it is asked:**

````text
The concept: affective political polarization (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).
Definition: Affective political polarization is a development of hatred towards people who support parties one dislikes.

For each study, set role: 'outcome' if the study explains the concept (the concept is the outcome or dependent variable, including interventions meant to change it); 'mediator' if the concept is a link in a causal chain that starts with a predictor (X affects the concept, which affects something else); 'predictor_only' if the concept only predicts other things; otherwise one of the remaining labels: ‹descriptive_or_measurement, not_empirical, not_about_concept›.
For 'outcome' and 'mediator' studies, list in explanations EVERY predictor, cause or intervention whose effect on or association with the concept the study reports, one entry each. Never list effects OF the concept on other things. For other roles, explanations is empty.
Write predictor_as_studied and finding first, then choose the labels so that they agree with what you wrote. Be brief: short phrases, no repetition of the abstract.
evidence is 'causal' only when the design identifies a causal effect (random assignment, or a natural or quasi-experiment such as a discontinuity, difference-in-differences or instrument); panel or other observational data are 'correlational'; 'review of other studies' when the finding summarizes earlier research.
result is the direction for the CONCEPT: 'increases' means more of it (more hostility, colder feelings), 'decreases' less of it (warmer feelings); 'null' only if the text reports no effect or association; when an effect was tested but the text does not say what was found, 'not reported'.
predictor must name what was studied, so that it makes sense on its own ('time spent on social media', not 'time', 'intervention', 'causal' or 'correlational').

Return a JSON list, one object per study, with its paperId exactly as given:
{"paperId": "...", "role": "...", "explanations": [{"predictor_as_studied": "<what the study tested, as it defines or manipulates it; at most 15 words>", "finding": "<its effect on or association with the concept, at most 25 words; only what the text supports>", "predictor": "<a short general label, 2-6 words, lowercase>", "evidence": "<‹causal: randomized | causal: quasi-experimental | correlational: longitudinal | correlational: cross-sectional | review of other studies | unclear›>", "result": "<‹increases | decreases | null | mixed/conditional | not reported›>"}], "design": "<the study's own design: ‹the list of designs›>", "context": "<only country, population, sample size and period; empty if not stated>", "future_directions": ["<what the abstract itself asks of future research, at most 20 words; usually none>"]}

‹the studies›
````

### 49. The codebook of explanations

_`explain.py`_

**Who the model is:**

````text
You are an expert in the social and behavioral sciences writing the codebook of a literature review. Output only valid JSON.
````

**What it is asked:**

````text
Studies have tried to explain affective political polarization.
Definition: Affective political polarization is a development of hatred towards people who support parties one dislikes.

Below is every kind of predictor they tested, one group of near-identical predictors per line (label: what was studied). Write the codebook for sorting them: families of explanation, and within each family the specific explanations.

Rules for every explanation:
- It names a possible CAUSE of affective political polarization that can be higher or lower (or present or absent), so that 'more of it' has one clear meaning. Name it as that variable, in plain lowercase words, at most 6 words.
- It does not restate affective political polarization or a component of it, and is not a study method, a type of evidence, a measure, or 'attempts/interventions to change' the concept: name what an intervention changes instead.
- It is specific enough that a reader knows what was varied. No catch-alls ('other factors', 'social factors', 'perceptions', 'conditions').
- A characteristic of people, places or periods that studies tested (such as sex, ethnic minority status, religion, occupation, region) is an explanation too: one explanation per characteristic, named so that 'more' is clear.
- Its definition says what belongs and what does not, so that someone else would sort the same way. No two explanations overlap.
- Sizes: about 6-14 families; an explanation should normally cover predictors from several studies, so about ‹goal› explanations in total.
- Predictors that fit nothing will be left out later. Do not invent an explanation for leftovers.

Predictors:
‹list›

Return a JSON list: {"family": "<broad family, plain lowercase words, at most 5>", "name": "<the variable, plain lowercase words, at most 6>", "definition": "<one sentence: what varies, and what belongs here>", "excludes": "<what looks similar but belongs elsewhere; empty if nothing>"}
````

### 50. Sorting predictors into the codebook

_`explain.py`_

**Who the model is:**

````text
You are a careful coder applying a codebook for a systematic review. Use only the definitions given. Output only valid JSON.
````

**What it is asked:**

````text
Codebook (code = name: definition):
‹the codebook›

Sort each predictor below into the one explanation whose DEFINITION it meets. Judge what was studied, not shared words. If it meets no definition, answer 'none': a wrong fit is worse than none. Answer for every number.
Return a JSON list: {"no": 1, "code": "<a code from the codebook, or none>", "reversed": <true if MORE of the predictor means LESS of the named explanation (for example "lack of X" under "X")>}

Predictors:
‹the predictors, numbered›
````

### 51. Mending unclear explanations

_`explain.py`_

**Who the model is:**

````text
You are an expert in the social and behavioral sciences writing the codebook of a literature review. Output only valid JSON.
````

**What it is asked:**

````text
This codebook sorts predictors of affective political polarization:
‹the codebook›

‹the rules of prompt 49›
Two coders sorted predictors differently for the explanations below. Replace them: sharpen the definition, split one into clearer ones, or leave it out if its predictors share no common cause. Return ONLY the replacements; they must not overlap with the rest, belong in its existing families, and each must cover several of these predictors.

Unclear explanations and their predictors:
‹list›

Return a JSON list: {"family": "<broad family, plain lowercase words, at most 5>", "name": "<the variable, plain lowercase words, at most 6>", "definition": "<one sentence: what varies, and what belongs here>", "excludes": "<what looks similar but belongs elsewhere; empty if nothing>"}
````

### 52. Adding explanations that are missing

_`explain.py`_

**Who the model is:**

````text
You are an expert in the social and behavioral sciences writing the codebook of a literature review. Output only valid JSON.
````

**What it is asked:**

````text
This codebook sorts predictors of affective political polarization:
‹the codebook›

The predictors below fit none of its explanations. Add the explanations it misses: one for each cause or characteristic that at least 3 of these predictors share. Return ONLY the additions, at most 12; they must not overlap with the codebook or each other. Put them in the codebook's own families, by the same name, wherever one fits. Leave out predictors that are vague, mix several causes, or share nothing with others.

‹the rules of prompt 49›
Predictors:
‹the predictors›

Return a JSON list: {"family": "<broad family, plain lowercase words, at most 5>", "name": "<the variable, plain lowercase words, at most 6>", "definition": "<one sentence: what varies, and what belongs here>", "excludes": "<what looks similar but belongs elsewhere; empty if nothing>"}
````

### 53. Themes of the gaps

The gaps and future directions are first grouped by meaning (Ward's method on their embeddings, at most 12 groups); the model only names each group from up to 40 of its lines. One call per group.

_`explain.py`_

**Who the model is:**

````text
You are a senior social scientist summarizing a research agenda. Output only valid JSON.
````

**What it is asked:**

````text
These directions for future research and gaps were named by authors of reviews and studies on affective political polarization. They were grouped by meaning; below are 40 of the 230 in this group.
Name what they ask for together. Return one JSON object: {"theme": "<short name>", "summary": "<two or three sentences: what research is asked for>"}

- <up to 40 lines of the group, each cut at 220 characters>
````

### 54. Which later studies worked on a gap?

_`explain.py`_

**Who the model is:**

````text
You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess. Output only valid JSON.
````

**What it is asked:**

````text
For each gap: which of the studies listed under it did what it asks for? A study counts when its own data answer the gap or a clear part of it, not when it only shares the topic. Most gaps have none.
Return a JSON list with every gap: {"gap": "G1", "by": ["E5"], "how": "full"|"part"|"none", "why": "<what the studies show about it, at most 20 words; empty when none>"}

‹each gap with the six closest later studies›
````

### 55. The discussion

_`explain.py`_

**Who the model is:**

````text
You are a senior social scientist writing the literature section of a research proposal. Be precise, critical and concise.
````

**What it is asked:**

````text
What explains affective political polarization? Definition: Affective political polarization is a development of hatred towards people who support parties one dislikes.

Explanations, by family, with the coded evidence ('‹ungrouped›' predictors have nothing in common: do not treat them as one explanation) (verdicts are computed by rule: confident = at least 70% of studies find the same direction and at most 10% the opposite; mostly null = at least half find no effect):
‹each explanation with its counts and verdict›

Example findings (keys in brackets):
‹the findings›

Write a discussion in Markdown, citing studies only by their keys, e.g. [E12]. Use only what is listed; do not add studies from memory. Do not draw conclusions about how common any design is in the field. Sections (### headings):
1. Overview: the main families of explanation and how much each has been studied.
2. Causal evidence: which explanations have experimental or quasi-experimental support, and for which the evidence is only correlational.
3. Confident findings.
4. Mixed findings: what the disagreement seems to depend on (designs, contexts, measures), where the findings suggest it.
5. Mostly null findings.
6. Gaps: explanations that are rarely tested, tested only correlationally, or only in few contexts.
````

### 56. From a mechanism to its predictor

_`explain.py`_

**Who the model is:**

````text
You are an expert in the social and behavioral sciences writing the codebook of a literature review. Output only valid JSON.
````

**What it is asked:**

````text
A researcher has a mechanistic, intuitive theory. Decipher it into the PREDICTOR it is about.

Mechanism: ‹mechanism›

The theory's outcome is 'affective political polarization' (also called: partisan animosity, partisan hatred, affective partisan polarization, partisan antipathy, affective polarization).
Return {"predictor": "<3-7 words>", "predictor_definition": "<one or two sentences saying what the predictor is, as this mechanism conceptualizes it, with concrete examples of what counts>", "predictor_terms": ["<6-10 phrases of 2-4 words that studies use for it>"], "opposite_terms": ["<3-6 phrases for its opposite or absence>"], "mechanism_terms": ["<4-8 phrases naming the theoretical pathway>"]}
````

### 57. How close is each study to the mechanism?

_`explain.py`_

**Who the model is:**

````text
You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess. Output only valid JSON.
````

**What it is asked:**

````text
The researcher's conceptualization:
‹outcome, predictor and mechanism›

The studies below are already coded. For each, pick the listed finding closest to the researcher's predictor and compare its predictor and outcome with the researcher's. Write note first, then choose labels that agree with it.
relevance: direct = tests the effect of the predictor (as conceptualized here, or a close variant) on the outcome; direct_opposite = tests the effect of the predictor's opposite or absence on the outcome; adjacent_outcome = the predictor (or its opposite) on a neighbouring outcome; adjacent_predictor = a neighbouring predictor on the outcome; mechanism_only = tests the mechanism's pathway with the outcome but not via this predictor; not_relevant = none of these.
Return a JSON list, one object per study, with its paperId exactly as given: {"paperId": "E1", "outcome_as_studied": "<how the study measures the outcome; empty if not stated>", "finding_no": <number of the finding, 0 if none is related>, "note": "<main difference from the researcher's conceptualization, one sentence>", "predictor_match": "same|close|different|none", "outcome_match": "same|close|different|none", "relevance": "‹direct|direct_opposite|adjacent_outcome|adjacent_predictor|mechanism_only|not_relevant›"}

‹the papers: title and abstract›
````

## 11. Neighbouring topics

What a neighbouring topic (such as negative campaigning) does to any outcome, so that the map knows what the causes it names do elsewhere (`around.py`, `around/` in the map). Upper-level: 58, 60, 61 (GLM); reading: 59, 62, 63 (Gemma).

### 58. What the topic is, and its search words

Asked once per topic, from the most cited papers that use its name. A script keeps only the phrases that these papers use.

_`around.py`_

**Who the model is:**

````text
You are an expert research librarian and methodologist in the social and behavioral sciences. Use ONLY the papers given. Output only valid JSON.
````

**What it is asked:**

````text
A literature review asks what the following does to ANY outcome: ‹the topic, such as negative campaigning›.
Below are the most cited papers that use this name. Return one object:
{"definition": "<one or two sentences: what it is in this literature, as broadly as these papers use it, with what counts>",
 "terms": ["<8 to 14 phrases of 2 to 4 words that these papers use for it or for close variants of it, copied as they stand, to be searched as exact phrases>"],
 "domain_words": ["<8 to 12 single words, word* for all its forms, at least one of which must appear in such papers, to exclude other fields that use the same phrases>"]}
All terms lowercase. No phrase so generic that it matches unrelated research, and none that names only an outcome or a method.



‹the 45 most cited papers that use the name: title (year). abstract, cut at 700 characters›
````

### 59. Coding what the topic does

A few studies per call, from their abstracts.

_`around.py`_

**Who the model is:**

````text
You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess. Output only valid JSON.
````

**What it is asked:**

````text
The topic: ‹the topic›.
What counts: ‹its definition, from prompt 58›

For each study set role: "tests effects" if it reports the effect or association of the topic, its amount, kind or opposite, on anything; "explains the topic" if the topic is only the outcome; "describes or measures" if it only describes or measures it; "not empirical"; "not about the topic".
For "tests effects" list in effects EVERY outcome whose relation to the topic the study reports, one entry each. For other roles, effects is empty.
Write outcome_as_measured and finding first, then choose the labels so that they agree with what you wrote. Be brief.
evidence is 'causal' only when the design identifies a causal effect (random assignment, or a natural or quasi-experiment); panel or other observational data are 'correlational'; 'review of other studies' when the finding summarizes earlier research.
result is what MORE of the topic does to the OUTCOME as you named it: 'increases', 'decreases', 'null' only if the text reports no effect or association; 'not reported' when a test is mentioned without its result. Only outcomes of the topic, never its causes: what makes the topic more frequent or stronger is not an effect.
cause_is says what was compared: "the topic" = it is there or more of it, against none or less; "its absence or opposite"; "one kind of it against another" = both groups got it, in two forms, or with another sponsor, source or answer; also a contrary form of it that works the other way, such as hostile contact when the topic is contact; "something else" = the cause is not the topic.
near says how the outcome relates to affective political polarization. Definition: ‹the definition of the concept› "the concept itself" = the outcome is this concept or a measure of it; "close to it" = another feeling, belief or conduct towards political opponents or another social group, or another form of polarization; else "another outcome".

Return a JSON list, one object per study, with its paperId exactly as given:
{"paperId": "...", "role": "...", "effects": [{"cause_as_studied": "<what was varied or measured, at most 15 words>", "outcome_as_measured": "<at most 15 words>", "cause_is": "<the topic | its absence or opposite | one kind of it against another | something else>", "finding": "<at most 25 words; only what the text supports>", "outcome": "<a short general label, 1 to 5 words, lowercase>", "evidence": "<causal: randomized | causal: quasi-experimental | correlational: longitudinal | correlational: cross-sectional | review of other studies | unclear>", "result": "<increases | decreases | null | mixed/conditional | not reported>", "near": "<the concept itself | close to it | another outcome>"}], "design": "<‹the designs of Levente's workflow›>", "context": "<only country, population, sample size and period; empty if not stated>", "future_directions": ["<what the abstract itself asks of future research; usually none>"]}

‹the studies: paperId, title (year), venue, abstract cut at 3,000 characters›
````

### 60. The outcomes, for sorting

One call per topic, from the labels the studies gave their outcomes.

_`around.py`_

**Who the model is:**

````text
You are an expert in the social and behavioral sciences writing the codebook of a literature review. Output only valid JSON.
````

**What it is asked:**

````text
Studies have tested what ‹the topic› does to many outcomes. Below are the outcomes as the studies name them, with the number of effects.
Write the list of outcomes for sorting them: 10 to 25, each ONE thing that can be higher or lower, so that 'increases' has one meaning: name the side of it that can grow, such as 'prejudice' or 'trust in government', never only 'attitudes', 'evaluation', 'behavior' or 'response'. Keep opposites under one name. Keep apart what differs in kind: votes for the side that does it, votes for its target, turnout, trust, feelings. No catch-alls. If labels name ‹the topic› itself or how much of it there is, put them under one entry named exactly "the topic itself".
Return a JSON list: {"name": "<plain lowercase words, at most 6>", "definition": "<one sentence: what belongs here and what does not>", "more_means": "<what is the case when there is more of it>"}

‹up to 260 outcome labels of the studies, each with its number of effects›
````

### 61. One meaning for each outcome

Only for outcome names under which more can mean two opposite things ("intergroup attitudes"); at most twice.

_`around.py`_

**Who the model is:**

````text
You are an expert in the social and behavioral sciences writing the codebook of a literature review. Output only valid JSON.
````

**What it is asked:**

````text
More of each outcome below can mean two opposite things. Rename it after ONE side of it, so that 'more of it' has one meaning: 'intergroup attitudes' becomes 'prejudice'; 'candidate evaluation' becomes 'favorable view of the candidate'; 'policy preferences' becomes 'support for the policy'. The other side of it then counts as less. Keep what belongs to it.
Return a JSON list, one object per outcome: {"old": "<as given>", "name": "<plain lowercase words, at most 6>", "definition": "<one sentence: what belongs here and what does not>", "more_means": "<what is the case when there is more of it>"}

‹- each outcome: its definition›
````

### 62. Sorting the labels into the outcomes



_`around.py`_

**Who the model is:**

````text
You are a careful coder applying a codebook for a systematic review. Use only the definitions given. Output only valid JSON.
````

**What it is asked:**

````text
Outcomes (code = name: definition):
‹C1 = name: definition, one line each›

Sort each label below into the one outcome whose DEFINITION it meets, or "none". A wrong fit is worse than none. Opposites belong together. Answer for every number.
Return a JSON list: {"no": 1, "code": "<code or none>"}

‹1. label, one per line: 40 at a time, then 12 at a time for what was not placed›
````

### 63. What happened to the outcome

Asked twice for each finding, the second time in the reverse order; two answers that differ leave the finding out of the counts. A finding where the topic was absent is turned round by the script.

_`around.py`_

**Who the model is:**

````text
You are a careful coder applying a codebook for a systematic review. Use only the definitions given. Output only valid JSON.
````

**What it is asked:**

````text
For each finding: what happened to the OUTCOME named in capitals, as it is defined? "more", "less", or "unclear" when the finding does not say or the outcome does not fit.
Mind the wording: warmer attitudes towards a group are LESS prejudice; fewer voters are LESS turnout; a worse image is a LOWER evaluation. Judge only what the finding says happened when the cause was there. Answer for every number.
Return a JSON list: {"no": 1, "outcome": "more" | "less" | "unclear"}

‹1. OUTCOME (its definition. More of it means: …) Cause: … Measured: … Finding: …, 25 findings at a time›
````
