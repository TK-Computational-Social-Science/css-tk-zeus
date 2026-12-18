#!/usr/bin/env python3
"""What explains the concept: the map in the files of the literature-review workflow (branch levente/lit-review-v2), and the summary that the idea step reads.

    MAP_TEXT_MODEL=<fast model> python3 explain.py <map> code                 # every study is coded: its role, each predictor, the evidence, the result
    python3 explain.py <map> write                                            # codebook, verdicts, effect sizes, future directions, discussion, all files
    python3 explain.py <map> link "<a mechanism in plain words>" [--name x]   # step 3: who has tested this, how close, with which effect

`code` and `write` fill <map>/workflow/steps12_concept/ with the names and columns that step 1 of the workflow writes, so that its step 3 and everything else that
reads it can start from the map instead of a new search, and <map>/workflow/literature_review.md, the free text for the idea prompt: what has been tested a lot,
with what result and how large, and what nobody has tested. `link` fills <map>/workflow/step5_link/<name>/.

The questions put to the model, the rules of the codebook and the rules of the verdicts are those of the workflow (R/step1_explanations.R, R/codebook.R,
R/studies.R, R/step3_link.R). The map adds what the workflow does not have: keys that stay the same (E12 is the study's ref in the map, R07 a review), effect
sizes (explanation_effects.csv), a second opinion on every result (the map's own reading; a study on which the two disagree is asked again, and marked when they
still do), and for each gap the later studies that have worked on it. Abstracts are publishers' texts and are not written: the column `abstract` holds the finding
and the quote that the map stores. With --abstracts the files get the abstracts, for use on your own machine.
"""
import argparse, csv, json, os, re, statistics, sys, time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import numpy as np
import requests

import concept_names
import derive_structure as DS
import workflow_dirs as WD
import lit_search as LS
import wiki as W

ROLES = ("outcome", "mediator", "predictor_only", "descriptive_or_measurement", "not_empirical", "not_about_concept")
EVIDENCE = ("causal: randomized", "causal: quasi-experimental", "correlational: longitudinal", "correlational: cross-sectional", "review of other studies", "unclear")
RESULTS = ("increases", "decreases", "null", "mixed/conditional", "not reported")
DESIGNS = ("survey experiment", "lab experiment", "field experiment", "natural experiment", "quasi-experiment", "panel/longitudinal", "cross-sectional observational",
           "text/content analysis", "qualitative", "review/meta-analysis", "simulation/model", "unclear")
RELEVANCE = ("direct", "direct_opposite", "adjacent_outcome", "adjacent_predictor", "mechanism_only", "not_relevant")
FULL = 40000          # characters of a full text that are read, as in the workflow
NO_FIT, ROOM = "ungrouped", 1 if "gemma" in LS.TEXT_MODEL.lower() else 3
EMPTY = re.compile(r"^\W*((causal|correlational|unclear|null|mixed|none|n/?a|not (reported|stated|specified)|unknown|(the )?(cause|causes|predictor|predictors|factor|factors|explanation|"
                   r"effect|variable|intervention|interventions|treatment|treatments|outcome))\W*)+$", re.I)
CATCH_ALL = re.compile(r"\b(other|various|miscellaneous|general|mixed) (\w+ )?(factors?|causes?|conditions?|influences?|explanations?|variables?)\b|"
                       r"^(\w+ ){0,2}(factors|drivers|determinants|predictors|causes|conditions|influences|perceptions)$")
METHOD = re.compile(r"^(attempts?|efforts?|interventions?|treatments?|strateg(y|ies)|programs?|measures?) (to|for|that|aimed|against)\b|"
                    r"\b(experiment(al)?|survey|correlational|causal|longitudinal|meta-analy\w*) (evidence|design|stud(y|ies)|effects?)\b")
HOSTILE = re.compile(r"animos|hostil|affective polari|warmth|thermometer|dislike|feeling|out-?part|partisan affect|social distance|negative affect", re.I)
CODER = "You are a careful methodologist coding studies for a systematic review. Code only what the text supports; do not guess. Output only valid JSON." + LS.THINK_ONE
BOOKER = "You are an expert in the social and behavioral sciences writing the codebook of a literature review. Output only valid JSON." + LS.THINK_ONE
SORTER = "You are a careful coder applying a codebook for a systematic review. Use only the definitions given. Output only valid JSON." + LS.THINK_ONE
one = lambda x: " ".join(str(x or "").split())                                                   # noqa: E731
batches = lambda rows, n: [rows[i:i + n] for i in range(0, len(rows), n)]                        # noqa: E731


def write_csv(path, rows, first=()):
    keys = list(dict.fromkeys([*first, *(k for r in rows for k in r)]))
    with open(path, "w", newline="", encoding="utf-8") as f:
        out = csv.DictWriter(f, keys); out.writeheader(); out.writerows({k: {True: "TRUE", False: "FALSE"}.get(v, v) if isinstance(v, bool) else v for k, v in r.items()} for r in rows)


def write_json(path, d):
    Path(path).write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def read_json(path, default=None):
    return json.loads(Path(path).read_text(encoding="utf-8")) if Path(path).exists() else default


class Review:
    def __init__(self, where):
        self.w = W.Wiki(where); self.map = self.w.map
        self.dir = WD.folder(self.map); self.dir.mkdir(parents=True, exist_ok=True)
        self.inputs = DS.INPUTS
        self.studies = {r: e for r, e in self.w.studies.items() if r not in self.w.twin}
        self.names = self.name_it(); self.add_pool(); self.meta = self.papers()

    def add_pool(self):
        """Papers of <map>/pool.csv (search_service.py --fill) that name the concept, have an abstract and are not studies of the map: coded and counted like the others, under keys P1, P2, ..."""
        f, self.pool = self.map / "pool.csv", {}
        if not f.exists():
            return
        full, flat = read_json(LS.CACHE / "pool_papers.json", {}), lambda t: re.sub(r"\W", "", re.sub(r"^\s*(author |publisher )?(correction|corrigendum|erratum)( to)?\s*:?", "", str(t).lower()))
        seen = {flat(e["title"]) for e in self.w.studies.values()}
        for r in csv.DictReader(open(f, encoding="utf-8")):
            p = full.get(r["paperId"]) or {}; text = one(p.get("abstract"))
            if r["ref"].startswith("P") and len(text) > 200 and flat(r["title"]) not in seen and self.named(f"{r['title']} {text}"):
                seen.add(flat(r["title"])); names = r["authors"].split("; "); who = names[0].split()[-1] if names[0] else "Unknown"; short = f"{who}{' et al.' if len(names) > 2 else ' & ' + names[1].split()[-1] if len(names) == 2 and names[1] else ''} ({r['year'] or 'n.d.'})"
                self.pool[r["ref"]] = {"paperId": r["paperId"], "title": r["title"], "year": r["year"], "venue": r["venue"], "citations": int(r["citations"] or 0), "authors": r["authors"], "doi": r["doi"], "text": text, "coded_from": "abstract", "key": r["ref"]}
                self.studies[r["ref"]] = {"ref": r["ref"], "title": r["title"], "year": r["year"], "venue": r["venue"], "doi": r["doi"], "finding": "", "quote": "", "short": short, "cite": f"{'; '.join(names[:6])} ({r['year'] or 'n.d.'}). {r['title']}. {r['venue']}." + (f" https://doi.org/{r['doi']}" if r["doi"] else "")}

    def papers(self):
        """Semantic Scholar's record of every study: its id, authors and abstract. Kept in the cache folder, not in the map."""
        f = LS.CACHE / "s2_explain.json"; have = read_json(f, {}); todo = [e["doi"].lower() for r, e in self.studies.items() if r not in self.pool and e.get("doi") and e["doi"].lower() not in have]
        for b in batches(todo, 400):
            for n in range(5):
                r = requests.post("https://api.semanticscholar.org/graph/v1/paper/batch", params={"fields": "paperId,title,abstract,authors,citationCount"}, timeout=120,
                                  headers={"X-API-KEY": os.environ["S2_API_KEY"]} if os.environ.get("S2_API_KEY") else {}, json={"ids": [f"DOI:{d}" for d in b]})
                if r.status_code == 200:
                    have.update({d: p or {} for d, p in zip(b, r.json())}); write_json(f, have)
                    break
                time.sleep(5 * (n + 1))
        out = {}
        for ref, e in self.studies.items():
            if ref in self.pool:
                out[ref] = self.pool[ref]
                continue
            p = have.get(str(e.get("doi") or "").lower()) or {}; long = len(p.get("abstract") or "") > 200
            out[ref] = {"paperId": p.get("paperId") or f"MAP:{ref}", "title": e["title"], "year": e.get("year"), "venue": e.get("venue"), "citations": p.get("citationCount") or e.get("citations") or 0,
                        "authors": "; ".join(a.get("name", "") for a in p.get("authors") or []) or e["short"].split(" (")[0], "doi": e.get("doi"),
                        "text": one(p["abstract"]) if long else self.stored(e), "coded_from": "abstract" if long else "the map's record", "key": ref}
        return out

    @staticmethod
    def stored(e):
        return one(f"{e['finding']} \"{e.get('quote') or ''}\"")

    def name_it(self):
        """Other names of the concept (the workflow's step 1.1). The file is the workflow's own, so that it takes these names and does not ask for others."""
        write_json(self.dir / "generated.json", concept_names.get())
        return list(dict.fromkeys(n.lower() for n in [self.inputs["concept"], *DS.read_names()]))

    def named(self, text):
        rx = "|".join(re.sub(r"[ -]+", r"[\\s-]*", re.sub(r"i[sz](ation|e|ed|ing)\b", r"i[sz]\1", re.escape(n).replace("\\ ", " ").replace("\\-", "-"))) for n in self.names)
        return bool(re.search(rf"\b(?:{rx})\b", text, re.I))

    def is_concept(self, predictor):
        """The predictor IS the concept ("election-specific affective polarization"): a study of what the concept does, read as a cause of it. Only when a name of
        the concept ends it and nothing before it names something that acts on it: "traditional media fostering affective polarization" and "interventions aimed at
        reducing partisan animosity" are causes."""
        rx = "|".join(re.sub(r"[ -]+", r"[\\s-]*", re.sub(r"i[sz](ation|e|ed|ing)\b", r"i[sz]\1", re.escape(n).replace("\\ ", " ").replace("\\-", "-"))) for n in self.names)
        m = re.search(rf"\b(?:{rx})\W*$", re.sub(r"\([^)]*\)", "", predictor or "").strip(), re.I)
        return bool(m) and not re.search(r"\b(to|for|by|foster\w*|reduc\w*|increas\w*|lower\w*|rais\w*|interven\w*|manipulat\w*|alter\w*|factors?|caus\w*|driv\w*|exposure|content)\b", m.string[:m.start()], re.I)

    # -------------------------------------------------------------- the coding of the studies
    def question(self, full=False):
        i = self.inputs
        return f"""The concept: {i['concept']} (also called: {', '.join(self.names[1:])}).
Definition: {i['definition']}

For each study, set role: 'outcome' if the study explains the concept (the concept is the outcome or dependent variable, including interventions meant to change it); 'mediator' if the concept is a link in a causal chain that starts with a predictor (X affects the concept, which affects something else); 'predictor_only' if the concept only predicts other things; otherwise one of the remaining labels: {', '.join(ROLES[3:])}.
For 'outcome' and 'mediator' studies, list in explanations EVERY predictor, cause or intervention whose effect on or association with the concept the study reports, one entry each. Never list effects OF the concept on other things. For other roles, explanations is empty.
Write predictor_as_studied and finding first, then choose the labels so that they agree with what you wrote. Be brief: short phrases, no repetition of the abstract.
evidence is 'causal' only when the design identifies a causal effect (random assignment, or a natural or quasi-experiment such as a discontinuity, difference-in-differences or instrument); panel or other observational data are 'correlational'; 'review of other studies' when the finding summarizes earlier research.
result is the direction for the CONCEPT: 'increases' means more of it (more hostility, colder feelings), 'decreases' less of it (warmer feelings); 'null' only if the text reports no effect or association; when an effect was tested but the text does not say what was found, 'not reported'.
predictor must name what was studied, so that it makes sense on its own ('time spent on social media', not 'time', 'intervention', 'causal' or 'correlational').

Return a JSON list, one object per study, with its paperId exactly as given:
{{"paperId": "...", "role": "...", "explanations": [{{"predictor_as_studied": "<what the study tested, as it defines or manipulates it; at most 15 words>", "finding": "<its effect on or association with the concept, at most 25 words; only what the text supports>", "predictor": "<a short general label, 2-6 words, lowercase>", "evidence": "<{' | '.join(EVIDENCE)}>", "result": "<{' | '.join(RESULTS)}>"}}], "design": "<the study's own design: {' | '.join(DESIGNS)}>", "context": "<only country, population, sample size and period; empty if not stated>", "future_directions": ["<{'what the authors themselves ask of future research, at most 20 words each' if full else 'what the abstract itself asks of future research, at most 20 words; usually none'}>"]}}"""

    def workflow_question(self):
        """The instructions of R/step1_explanations.R, letter for letter (EXPL_VERSION 4)."""
        i = self.inputs
        return (f"The concept: {i['concept']} (also called: {', '.join(n for n in self.names if n != i['concept'])}).\nDefinition: {i['definition']}\n\n"
                "For each study, set role: 'outcome' if the study explains the concept (the concept is the outcome or dependent variable, including interventions meant to change it); 'mediator' if the concept is a link in a "
                "causal chain that starts with a predictor (X affects the concept, which affects something else); 'predictor_only' if the concept only predicts other things; otherwise one of the remaining labels.\n"
                "For 'outcome' and 'mediator' studies, list in explanations EVERY predictor, cause or intervention whose effect on or association with the concept the study reports, one entry each. Never list effects OF the "
                "concept on other things. For other roles, explanations is empty.\n"
                "Write predictor_as_studied and finding first, then choose the labels so that they agree with what you wrote. Be brief: short phrases, no repetition of the abstract. "
                "evidence is 'causal' only when the design identifies a causal effect (random assignment, or a natural or quasi-experiment such as a discontinuity, difference-in-differences or instrument); panel or other "
                "observational data are 'correlational'. result is the direction for the concept: 'increases' means more of the concept; 'null' only if the text reports no effect or association.")

    def ask_coding(self, refs, extra="", full=False):
        items = "\n\n---\n\n".join(f"paperId: {r}\nTitle: {m['title']} ({m['year']}). {m['venue']}\nAbstract: {m['text']}" for r in refs for m in [self.meta[r]])
        got = W.ask_list(CODER, f"{self.question(full)}\n\n{items}{extra}", "explain_code", ROOM * 1500 * len(refs) + 3000)
        out = {}
        for o in got:
            r = str(o.get("paperId"))
            if r in refs:
                out[r] = {"role": o.get("role"), "design": o.get("design"), "context": one(o.get("context")), "explanations": [{k: one(e.get(k)) for k in ("predictor", "predictor_as_studied", "finding", "evidence", "result")} for e in o.get("explanations") or [] if isinstance(e, dict)],
                          "future_directions": [one(x) for x in o.get("future_directions") or [] if one(x)], "model": LS.TEXT_MODEL}
        return out

    def problems(self, ref, p):
        out, explains = [], p["role"] in ("outcome", "mediator")
        if p["role"] not in ROLES:
            out.append("role is not one of the allowed values")
        if p["design"] not in DESIGNS:
            out.append("design is not one of the allowed values")
        if explains and not p["explanations"]:
            out.append("role says the study explains the concept, but explanations is empty")
        for e in p["explanations"]:
            who = f"in the explanation '{e['predictor_as_studied'][:80]}'"
            if len(e["predictor"]) < 3 or EMPTY.match(e["predictor"]):
                out.append(f"{who}, predictor is '{e['predictor']}', which does not name what was studied")
            out += [f"{who}, {k} is not one of the allowed values" for k, ok in (("evidence", EVIDENCE), ("result", RESULTS)) if e[k] not in ok]
            if e["evidence"].startswith("causal") and p["design"] in ("cross-sectional observational", "qualitative", "text/content analysis", "review/meta-analysis"):
                out.append(f"{who}, evidence is causal but the design is {p['design']}")
        if explains and self.against(ref, p):
            e = self.studies[ref]
            out.append(f"another reader of this study wrote: \"{one(e['finding'])[:250]}\", that is, {'less' if e['hostility'] == 'less' else 'more'} hostility. Your results say the opposite. Look again at which way the measure runs (warmer feelings = less of the concept); keep your results if the text supports them")
        return list(dict.fromkeys(out))

    def against(self, ref, p):
        """The map has read this study the other way round: less hostility there, more of the concept here, or the reverse."""
        wrong = {"less": "increases", "more": "decreases"}.get(self.studies[ref].get("hostility")); res = {e["result"] for e in p["explanations"]}
        return bool(wrong and wrong in res and not res & {{"increases": "decreases", "decreases": "increases"}[wrong], "mixed/conditional"})

    @staticmethod
    def clean(p):
        p["explanations"] = [e for e in p["explanations"] if len(e["predictor"]) > 2 and not EMPTY.match(e["predictor"]) and e["evidence"] in EVIDENCE and e["result"] in RESULTS]
        p["role"] = p["role"] if p["role"] in ROLES else "not_about_concept"; p["design"] = p["design"] if p["design"] in DESIGNS else "unclear"
        return p

    def code(self):
        f = self.map / "workflow" / "coding.json"; old = read_json(f, {}); basis = self.question()
        coded = old.get("coded", {}) if old.get("based_on") == basis else {}

        def save():
            write_json(f, {"note": "A model's coding of each study (role of the concept; each predictor tested). Keys are the refs of the map (E) and of the pool (P). 'problems': checks that the last answer still fails.", "based_on": basis, "coded": dict(sorted(coded.items(), key=lambda kv: (kv[0][0], int(kv[0][1:]))))})
            write_json(self.dir / "explanations_coded.json", {"note": "The same codings under Semantic Scholar's ids. 'based_on' is the workflow's own, so that its step 1 takes these codings and does not ask for them again.",
                                                              "based_on": {"version": 4, "instructions": self.workflow_question()}, "coded": {self.meta[r]["paperId"]: {"paperId": self.meta[r]["paperId"], "key": r, **p} for r, p in coded.items() if r in self.meta}})
        for size in (5, 2):
            for part in batches(batches([r for r in self.studies if r not in coded], size), 20):
                for got in W.each(self.ask_coding, part):
                    coded.update(got)
                save(); print(len(coded), "of", len(self.studies), "coded", flush=True)
        bad = {r: ps for r, p in coded.items() if r in self.studies and "problems" not in p and (ps := self.problems(r, p))}
        print(len(bad), "codings fail the checks and are asked again", flush=True)

        def again(r):
            return r, self.ask_coding([r], "\n\nAn earlier coding of this study had these problems; avoid them:\n- " + "\n- ".join(bad[r])).get(r)
        for r, p in W.each(again, bad):
            if p and len(self.problems(r, p)) <= len(bad[r]):
                coded[r] = p
            left = self.problems(r, coded[r]); coded[r]["problems"] = left; coded[r]["asked again"] = True
        for p in coded.values():
            self.clean(p)
        save()
        print("CODED", len(coded), Counter(p["role"] for p in coded.values()), "| still read the other way round than the map:", sum(self.against(r, p) for r, p in coded.items() if r in self.studies))

    def read_full(self):
        """The slow tier of the workflow: the studies that explain the concept are coded again from their full text, one per request, because abstracts leave out null
        results and secondary predictors. What is found there replaces the abstract's coding; the texts themselves stay in the cache. Can be stopped and started again."""
        f = self.map / "workflow" / "coding_fulltext.json"; basis = self.question(True); old = read_json(f, {}); same = old.get("based_on") == basis
        full, none = (old.get("coded", {}), old.get("no_text", [])) if same else ({}, [])
        first = read_json(self.map / "workflow" / "coding.json")["coded"]
        todo = [r for r, p in first.items() if r in self.studies and p["role"] in ("outcome", "mediator") and r not in full and r not in none]

        def read(r):
            m = self.meta[r]; text, how = DS.full_text({"doi": m["doi"], "title": m["title"], "authors": m["authors"].split("; ")})
            if not text:
                return r, None
            text = "\nFull text (shortened):\n" + shortened(text); p = self.ask_coding([r], text, True).get(r)
            bad = self.problems(r, p) if p else []
            if bad:
                q = self.ask_coding([r], text + "\n\nAn earlier coding of this study had these problems; avoid them:\n- " + "\n- ".join(bad), True).get(r)
                p = q if q and len(self.problems(r, q)) <= len(bad) else p
            return r, self.clean({**p, "problems": self.problems(r, p), "read": how}) if p else {}
        for part in batches(todo, 20):
            for r, p in W.each(read, part):
                if p is None:
                    none.append(r)
                elif p:
                    full[r] = p
            write_json(f, {"note": "Like coding.json, but coded from the full text. Used instead of the abstract's coding. 'no_text': no full text could be had.", "based_on": basis, "no_text": none, "coded": full})
            print(len(full), "coded from the full text,", len(none), "without a text, of", len(todo), flush=True)
        write_json(self.dir / "explanations_coded_fulltext.json", {"note": "Like explanations_coded.json, but coded from the full text (slow tier). Used instead of the abstract's coding.",
                   "based_on": {"version": 4, "instructions": self.workflow_question(), "source": "full text", "max_chars": FULL}, "coded": {self.meta[r]["paperId"]: {"paperId": self.meta[r]["paperId"], "key": r, **p} for r, p in full.items() if r in self.meta}})
        print("READ_FULL", len(full), "of", len(full) + len(none), "| predictors per study, abstract and full text:", *(round(sum(len(c[r]["explanations"]) for r in full) / max(1, len(full)), 1) for c in (first, full)))

    def codings(self):
        """What is known of each study: the full text's coding where there is one, else the abstract's."""
        here = self.map / "workflow"; full = read_json(here / "coding_fulltext.json", {})
        return {**read_json(here / "coding.json")["coded"], **(full.get("coded", {}) if full.get("based_on") == self.question(True) else {})}

    # -------------------------------------------------------------- the codebook
    def rules(self):
        c = self.inputs["concept"]
        return f"""Rules for every explanation:
- It names a possible CAUSE of {c} that can be higher or lower (or present or absent), so that 'more of it' has one clear meaning. Name it as that variable, in plain lowercase words, at most 6 words.
- It does not restate {c} or a component of it, and is not a study method, a type of evidence, a measure, or 'attempts/interventions to change' the concept: name what an intervention changes instead.
- It is specific enough that a reader knows what was varied. No catch-alls ('other factors', 'social factors', 'perceptions', 'conditions').
- A characteristic of people, places or periods that studies tested (such as sex, ethnic minority status, religion, occupation, region) is an explanation too: one explanation per characteristic, named so that 'more' is clear.
- Its definition says what belongs and what does not, so that someone else would sort the same way. No two explanations overlap.
"""

    BOOK = '\nReturn a JSON list: {"family": "<broad family, plain lowercase words, at most 5>", "name": "<the variable, plain lowercase words, at most 6>", "definition": "<one sentence: what varies, and what belongs here>", "excludes": "<what looks similar but belongs elsewhere; empty if nothing>"}'

    def ask_book(self, prompt, tag):
        got = W.ask_list(BOOKER, prompt + self.BOOK, tag, ROOM * 14000)
        return [{"family": one(o.get("family")).lower() or one(o.get("name")).lower(), "name": one(o.get("name")).lower().replace("_", " "), "definition": one(o.get("definition")), "excludes": one(o.get("excludes"))} for o in got if one(o.get("name"))]

    def wrong(self, book):
        out, seen = [], set()
        for e in book:
            n = e["name"]
            out.append("restates the concept instead of naming a cause" if self.named(n) else "names a method or an attempt to change the concept, not what varies" if METHOD.search(n) else "is a catch-all" if CATCH_ALL.search(n)
                       else "has a name that is too long" if len(n.split()) > 8 else "has the same name as another explanation" if n in seen else "has no usable definition" if len(e["definition"]) < 15 else "")
            seen.add(n)
        return out

    @staticmethod
    def listing(book, family=True):
        return "\n".join(f"{e['code']} = {e['name']}{' [' + e['family'] + ']' if family else ''}: {e['definition']}{' Not: ' + e['excludes'] if e['excludes'] else ''}" for e in book)

    def make_book(self, items):
        """Near-identical predictors are put on one line (embeddings), then the model writes families and explanations and gets one chance to mend what breaks the rules."""
        from scipy.cluster.hierarchy import fcluster, linkage
        from scipy.spatial.distance import squareform
        if len(items) < 2:
            raise SystemExit("too few predictors for a codebook")
        X = LS.embed([i["text"] for i in items]); D = np.clip(1 - X @ X.T, 0, None); np.fill_diagonal(D, 0); D = (D + D.T) / 2
        near = np.where(np.eye(len(D), dtype=bool), np.inf, D).min(axis=1); Z = linkage(squareform(D, checks=False), "average")
        g = fcluster(Z, float(np.median(near)), "distance"); capped = g.max() > 150
        if capped:            # too many groups for one request: 150 of similar size (Ward); average linkage cut looser puts hundreds in one group, of which the model then sees four
            g = fcluster(linkage(X / np.linalg.norm(X, axis=1, keepdims=True), "ward"), 150, "maxclust")
        show = 8 if capped else 4
        groups = [[i["text"] for i, x in zip(items, g) if x == n] for n, _ in Counter(g).most_common()]
        goal = max(6, min(45, round(len(items) / 8)))
        base = (f"Studies have tried to explain {self.inputs['concept']}.\nDefinition: {self.inputs['definition']}\n\nBelow is every kind of predictor they tested, one group of near-identical predictors per line (label: what was studied). "
                f"Write the codebook for sorting them: families of explanation, and within each family the specific explanations.\n\n{self.rules()}- Sizes: about 6-14 families; an explanation should normally cover predictors from several studies, so about {goal} explanations in total.\n"
                "- Predictors that fit nothing will be left out later. Do not invent an explanation for leftovers.\n\nPredictors:\n" + "\n".join("- " + " | ".join(t[:show]) + (f" (+{len(t) - show} more)" if len(t) > show else "") for t in groups))
        book = self.ask_book(base, "explain_book")
        if len(book) < 2:
            raise SystemExit("no codebook: the model gave no usable answer")
        bad = self.wrong(book)
        if any(bad) or len(book) > 1.3 * goal:
            code = [{**e, "code": f"C{n}"} for n, e in enumerate(book, 1)]
            mended = self.ask_book(base + "\n\nYour first version was:\n" + self.listing(code) + "\n\nFix these and return the whole codebook again:\n" + "\n".join([f"- '{e['name']}' {b}" for e, b in zip(book, bad) if b] + ([f"- There are {len(book)} explanations. Merge those close in meaning, down to about {goal}."] if len(book) > 1.3 * goal else [])), "explain_book_again")
            if len(mended) > 1 and sum(map(bool, self.wrong(mended))) <= max(1, sum(map(bool, bad))):
                book = mended
        return [{**e, "code": f"C{n}"} for n, (e, b) in enumerate([(e, b) for e, b in zip(book, self.wrong(book)) if not b], 1)], len(groups)

    def sort(self, texts, book, tag="explain_sort", family=True):
        """For each text (code or "", reversed); asked once more when the model skipped it."""
        out, codes = [None] * len(texts), {e["code"] for e in book}
        for size in (40, 15):
            def ask(ns):
                return W.ask_list(SORTER, f"Codebook (code = name: definition):\n{self.listing(book, family)}\n\nSort each predictor below into the one explanation whose DEFINITION it meets. Judge what was studied, not shared words. If it meets no definition, answer 'none': a wrong fit is worse than none. Answer for every number.\n"
                                  'Return a JSON list: {"no": 1, "code": "<a code from the codebook, or none>", "reversed": <true if MORE of the predictor means LESS of the named explanation (for example "lack of X" under "X")>}\n\nPredictors:\n' + "\n".join(f"{n + 1}. {texts[n]}" for n in ns), tag, ROOM * 5000)
            for got in W.each(ask, batches([n for n, x in enumerate(out) if x is None], size)):
                for o in got:
                    n, c = o.get("no"), str(o.get("code")).upper()
                    if type(n) is int and 0 < n <= len(texts) and (c in codes or c == "NONE"):
                        out[n - 1] = ("" if c == "NONE" else c, o.get("reversed") is True)
        return [x or ("", False) for x in out]

    def sharpen(self, items, book, where, per=5):
        """A sample is sorted again from the definitions alone, in another order; explanations on which the two sortings disagree are redefined once, or dissolved."""
        def agreement(codes):
            pick = [n for c in codes for n in [n for n, x in enumerate(where) if x[0] == c][:per]]
            again = self.sort([items[n]["text"] for n in pick], book[::-1], "explain_sort_check", False); by = defaultdict(list)
            for n, x in zip(pick, again):
                by[where[n][0]].append(x[0] == where[n][0])
            return by
        by = agreement([e["code"] for e in book]); first = sum(map(sum, by.values())) / max(sum(map(len, by.values())), 1)
        weak = [c for c, v in by.items() if len(v) > 1 and sum(v) / len(v) < .6]
        if weak:
            say = "\n".join(f"{c}: " + " | ".join([i["text"] for i, x in zip(items, where) if x[0] == c][:12]) for c in weak)
            new = self.ask_book(f"This codebook sorts predictors of {self.inputs['concept']}:\n{self.listing(book)}\n\n{self.rules()}\nTwo coders sorted predictors differently for the explanations below. Replace them: sharpen the definition, split one into clearer ones, or leave it out if its predictors share no common cause. Return ONLY the replacements; "
                                f"they must not overlap with the rest, belong in its existing families, and each must cover several of these predictors.\n\nUnclear explanations and their predictors:\n{say}", "explain_book_weak")
            stay = [e for e in book if e["code"] not in weak]
            new = [{**e, "code": f"R{n}"} for n, (e, b) in enumerate(zip(new, self.wrong(new)), 1) if not b and e["name"] not in {x["name"] for x in stay}]
            book, redo = stay + new, [n for n, x in enumerate(where) if x[0] in weak]
            for n, x in zip(redo, self.sort([items[n]["text"] for n in redo], book)):
                where[n] = x
            by = {c: v for c, v in by.items() if c not in weak} | agreement([e["code"] for e in new])
            gone = {c for c, v in by.items() if len(v) > 1 and sum(v) / len(v) < .6}
            where = [("", False) if x[0] in gone else x for x in where]; book = [e for e in book if e["code"] not in gone]
        return book, where, {c: round(sum(v) / len(v), 2) for c, v in by.items()}, round(first, 2)

    def cluster(self, findings):
        """predictor_clusters.json: kept while the predictors are the same, so the clusters can be edited by hand."""
        f, by = self.dir / "predictor_clusters.json", defaultdict(list)
        for x in findings:
            by[x["predictor"]].append(x)
        items = [{"label": p, "text": f"{p}: {v[0]['predictor_as_studied'][:120]}", "studies": {x["key"] for x in v}} for p, v in sorted(by.items())]
        old = read_json(f, {})
        if old.get("based_on") == [i["text"] for i in items]:
            return old["generated"]
        book, tight = self.make_book(items); print(len(items), "predictors in", tight, "groups; codebook of", len(book), "explanations", flush=True)
        where = self.sort([i["text"] for i in items], book); left = [n for n, x in enumerate(where) if not x[0]]
        if len(left) >= max(5, .1 * len(items)):
            add = self.ask_book(f"This codebook sorts predictors of {self.inputs['concept']}:\n{self.listing(book)}\n\nThe predictors below fit none of its explanations. Add the explanations it misses: one for each cause or characteristic that at least 3 of these predictors share. Return ONLY the additions, at most 12; they must not overlap with the codebook or each other. "
                                f"Put them in the codebook's own families, by the same name, wherever one fits. Leave out predictors that are vague, mix several causes, or share nothing with others.\n\n{self.rules()}\nPredictors:\n" + "\n".join("- " + items[n]["text"] for n in left), "explain_book_add")
            add = [{**e, "code": f"A{n}"} for n, (e, b) in enumerate(zip(add, self.wrong(add)), 1) if not b and e["name"] not in {x["name"] for x in book}]
            for n, x in zip(left, self.sort([items[n]["text"] for n in left], book + add)):
                where[n] = x
            book += add
        book, where, agree, first = self.sharpen(items, book, where)
        few = {e["code"] for e in book if len(set().union(*(i["studies"] for i, x in zip(items, where) if x[0] == e["code"]), set())) < 2}
        redo = [n for n, x in enumerate(where) if x[0] in few]; book = [e for e in book if e["code"] not in few]
        for n, x in zip(redo, self.sort([items[n]["text"] for n in redo], book) if redo else []):
            where[n] = x
        name = {e["code"]: e["name"] for e in book}; checked = [agree[c] for c in name if c in agree]
        got = {"method": f"meaning (embeddings: {LS.EMBED_MODEL}) and a codebook", "quality": {"predictors": len(items), "tight_groups": tight, "explanations": len(book), "families": len({e["family"] for e in book}), "ungrouped": sum(x[0] not in name for x in where),
                                                                                                  "first_agreement": first, "agreement": round(sum(checked) / max(len(checked), 1), 2)},
               "clusters": [{"family": e["family"], "name": e["name"], "description": e["definition"], "excludes": e["excludes"], "agreement": agree.get(e["code"])} for e in book],
               "assignments": [{"label": i["label"], "cluster": name.get(c, NO_FIT), "polarity": "reversed" if rev and c in name else "same"} for i, (c, rev) in zip(items, where)]}
        write_json(f, {"note": "The codebook (clusters) and each predictor's place in it (assignments), by a language model. You may edit 'generated'; it is kept until the predictors change.", "model": LS.TEXT_MODEL, "based_on": [i["text"] for i in items], "generated": got})
        return got

    # -------------------------------------------------------------- evidence per explanation
    def findings(self):
        coded = self.codings()
        return coded, [{"paperId": self.meta[r]["paperId"], "predictor": e["predictor"].lower(), **{k: e[k] for k in ("predictor_as_studied", "finding", "evidence", "result")}, "key": r} for r, p in coded.items()
                       if r in self.studies and p["role"] in ("outcome", "mediator") for e in p["explanations"]]

    def effects(self, book):
        """explanation_effects.csv: every effect size that the map holds for one treatment or study, under the explanation that the treatment changes."""
        of = {str(e["doi"]).lower(): r for r, e in self.w.studies.items() if e.get("doi")}; did = defaultdict(str)
        for t in map(json.loads, filter(str.strip, open(self.map / "treatments.jsonl", encoding="utf-8"))):
            did[(str(t["doi"]).lower(), one(f"{t['name']} on {t['outcome']}"))] = t["what_participants_did"]
        rows = [b for b in csv.DictReader(open(self.map / "benchmarks.csv", encoding="utf-8")) if b["level"] != "pooled, from a synthesis" and b["number"] and b["work"].lower() in of]
        where = self.sort([f"{b['what']}. {did[(b['work'].lower(), one(b['what']))]}"[:400] for b in rows], [{**e, "code": f"C{n}", "definition": e["description"]} for n, e in enumerate(book, 1)], "explain_sort_effects")
        name = {f"C{n}": e["name"] for n, e in enumerate(book, 1)}
        return [{"cluster": name.get(c, NO_FIT), "key": self.w.twin.get(of[b["work"].lower()], of[b["work"].lower()]), "cite": b["cite"], "treatment": b["what"].rsplit(" on ", 1)[0], "outcome": b["what"].rsplit(" on ", 1)[-1], "on_concept": bool(HOSTILE.search(b["what"].rsplit(" on ", 1)[-1])),
                 "direction": b["direction"], "estimate": b["estimate"], "metric_family": b["metric_family"], "size": abs(float(b["number"])), "interval": b["interval"], "n": b["k_or_n"], "read": b["level"], "quote": b["quote"]} for b, (c, _) in zip(rows, where)]

    def tally(self, findings, book, effects):
        fam = {e["name"]: e for e in book}; rows = []
        for c in dict.fromkeys(f["cluster"] for f in findings):
            row = {"cluster": c}
            for pre, keep in (("", lambda f: True), ("c_", lambda f: f["causal"]), ("r_", lambda f: not f["causal"])):
                per = defaultdict(set)
                for f in findings:
                    if f["cluster"] == c and f["cluster_result"] != "not reported" and f["evidence"] != "review of other studies" and keep(f):
                        per[f["key"]].add(f["cluster_result"])
                n = Counter(next(iter(v)) if len(v) == 1 else "mixed/conditional" for v in per.values())
                row.update({pre + "studies": len(per), pre + "inc": n["increases"], pre + "dec": n["decreases"], pre + "nul": n["null"], pre + "mix": n["mixed/conditional"]})
            if row["studies"]:
                for v, p in (("verdict", ""), ("verdict_causal", "c_")):
                    row[v] = "no verdict" if c == NO_FIT else verdict(*(row[p + k] for k in ("inc", "dec", "nul", "mix")))
                for unit, says in (("percentage points", "pp"), ("standard deviations", "sd")):
                    got = [e["size"] for e in effects if e["cluster"] == c and e["on_concept"] and e["direction"] == "reduces outcome" and e["metric_family"] == unit]
                    row.update({f"lowered_by_{says}_n": len(got), f"lowered_by_{says}_median": round(statistics.median(got), 2) if got else "", f"lowered_by_{says}_max": max(got) if got else ""})
                rows.append({**row, "family": fam.get(c, {}).get("family", NO_FIT), "description": fam.get(c, {}).get("description", ""), "agreement": fam.get(c, {}).get("agreement")})
        size = Counter()
        for r in rows:
            size[r["family"]] += r["studies"]
        return sorted(rows, key=lambda r: (r["cluster"] == NO_FIT, -size[r["family"]], r["family"], -r["studies"]))

    # -------------------------------------------------------------- what the authors ask for
    def themes(self, lines, n=12):
        """The gaps in themes. The lines are grouped by meaning (Ward, as the workflow groups predictors), and the model names each group from 40 of its lines:
        asked to sort 2,700 lines itself, Gemma listed line numbers in a row until its answer was cut off (18 December 2026), and one theme came out."""
        from scipy.cluster.hierarchy import fcluster, linkage
        ids = list(lines); n = min(n, len(ids) // 20)
        if not ids:
            return []
        if n < 2:
            g = np.ones(len(ids), dtype=int)
        else:
            X = np.asarray(self.w.vectors([lines[i]["text"] for i in ids])); X = X / np.linalg.norm(X, axis=1, keepdims=True)
            g = fcluster(linkage(X, "ward"), n, "maxclust")
        rng = np.random.default_rng(0)

        def name(k):
            mine = [i for i, x in zip(ids, g) if x == k]; seen = [mine[j] for j in sorted(rng.choice(len(mine), min(40, len(mine)), replace=False))]
            o, _ = DS.ask_obj("You are a senior social scientist summarizing a research agenda. Output only valid JSON." + LS.THINK_ONE, f"""These directions for future research and gaps were named by authors of reviews and studies on {self.inputs['concept']}. They were grouped by meaning; below are {len(seen)} of the {len(mine)} in this group.
Name what they ask for together. Return one JSON object: {{"theme": "<short name>", "summary": "<two or three sentences: what research is asked for>"}}

""" + "\n".join(f"- {lines[i]['text'][:220]}" for i in seen), "explain_theme_name", ROOM * 3000)
            return {"theme": one((o or {}).get("theme")) or f"group {k}", "summary": one((o or {}).get("summary")), "lines": mine}
        return W.each(name, range(1, int(g.max()) + 1))

    def directions(self, coded):
        """future_directions.json and directions_themes.json. The gaps of the map are what reviews name; what an abstract asks for is added. Each gap keeps its number of
        gaps.json (G12), gets a theme, and the later studies of the map that have worked on it."""
        f = self.map / "gaps.json"; G = read_json(f); reviews = {r["key"]: r for r in csv.DictReader(open(self.map / "reviews.csv", encoding="utf-8"))}
        lines = {f"G{n}": {"text": g["gap"], "key": g["review"], "quote": g.get("quote")} for n, g in enumerate(G["named_by_syntheses"], 1)}
        lines.update({f"A{n}": {"text": t, "key": r} for n, (r, t) in enumerate(((r, t) for r, p in coded.items() for t in p["future_directions"] if p["role"] in ("outcome", "mediator")), 1)})
        listed = "\n".join(f"[{k}] {v['text'][:220]}" for k, v in lines.items())
        themes = self.themes(lines)
        short = lambda r: f"[{r}] {self.studies[r]['short']}: {one(self.studies[r]['finding'])[:260]}"                                     # noqa: E731
        refs = list(self.studies); X = self.w.vectors([f"{self.studies[r]['title']}. {self.studies[r]['finding']}" for r in refs])
        year = lambda k: int((reviews.get(k) or self.studies.get(k) or {}).get("year") or 0)                                             # noqa: E731

        def later(t):
            """Which studies of the map came after a gap was named and did what it asks for."""
            ids = [i for i in dict.fromkeys(map(str, t.get("lines") or [])) if i in lines]; near = {}
            V = self.w.vectors([lines[i]["text"] for i in ids]) if ids else []
            for i, v in zip(ids, V):
                near[i] = [refs[j] for j in np.argsort(-(X @ v)) if int(self.studies[refs[j]].get("year") or 0) > year(lines[i]["key"])][:6]
            got = [o for b in batches([i for i in ids if near[i]], 12) for o in W.ask_list(CODER, "For each gap: which of the studies listed under it did what it asks for? A study counts when its own data answer the gap or a clear part of it, not when it only shares the topic. Most gaps have none.\n"
                   'Return a JSON list with every gap: {"gap": "G1", "by": ["E5"], "how": "full"|"part"|"none", "why": "<what the studies show about it, at most 20 words; empty when none>"}\n\n' + "\n\n".join(f"GAP {i} ({year(lines[i]['key'])}): {lines[i]['text']}\n" + "\n".join(map(short, near[i])) for i in b), "explain_later", ROOM * 5000)]
            for o in got:
                o["gap"] = (re.findall(r"[GA]\d+", str(o.get("gap"))) or [""])[0]           # "GAP A48 (2021): ..." as well as "A48"
            done = {o["gap"]: {"by": [r for r in o.get("by") or [] if r in near[o["gap"]]], "how": o.get("how"), "why": one(o.get("why"))} for o in got if o.get("gap") in near}
            return {"theme": one(t.get("theme")), "summary": one(t.get("summary")), "keys": list(dict.fromkeys(lines[i]["key"] for i in ids)), "lines": ids, "worked_on": {i: d for i, d in done.items() if d["by"] and d["how"] in ("full", "part")}}
        themes = sorted((t for t in W.each(later, themes) if len(t["lines"]) > 1), key=lambda t: -len(t["keys"]))
        home = {i: t for t in reversed(themes) for i in t["lines"]}
        for n, g in enumerate(G["named_by_syntheses"], 1):
            t = home.get(f"G{n}"); g.update({"id": f"G{n}", "year": year(g["review"]), "theme": t["theme"] if t else None, "worked_on": t["worked_on"].get(f"G{n}") if t else None})
        G["themes"] = [{"theme": t["theme"], "summary": t["summary"], "reviews": len([k for k in t["keys"] if k.startswith("R")]), "gaps": len(t["lines"]), "worked_on": len(t["worked_on"])} for t in themes]
        f.write_text(json.dumps(G, ensure_ascii=False, indent=1), encoding="utf-8")
        per = defaultdict(list)
        for v in lines.values():
            per[v["key"]].append(v["text"])
        write_json(self.dir / "future_directions.json", {"note": "What the authors of reviews (R) and studies (E) ask of future research, extracted by a language model; the quotes are in gaps.json.", "papers": {self.meta[k]["paperId"] if k in self.meta else k: {"paperId": self.meta[k]["paperId"] if k in self.meta else k, "key": k, "future_directions": v, "limitations": [], "source": "full text" if (reviews.get(k) or {}).get("read") not in (None, "", "abstract") else "abstract"} for k, v in per.items()}})
        write_json(self.dir / "directions_themes.json", {"note": "The future directions in themes. 'lines' are numbers of gaps.json (G) or abstracts (A); 'worked_on' = later studies of the map that did what a gap asks for.", "generated": {"themes": themes}, "lines": lines})
        return themes, lines

    # -------------------------------------------------------------- the files
    def write(self, abstracts=False):
        coded, F = self.findings(); cl = self.cluster(F); book = cl["clusters"]; home = {a["label"]: a for a in cl["assignments"]}; flip = {"increases": "decreases", "decreases": "increases"}
        for f in F:
            a, m = home[f["predictor"]], self.meta[f["key"]]; rev = a["polarity"] == "reversed"
            f.update({"cluster": a["cluster"], "polarity": a["polarity"], "cluster_result": flip.get(f["result"], f["result"]) if rev else f["result"], "causal": f["evidence"].startswith("causal"), **{k: m[k] for k in ("title", "year", "authors", "venue", "citations", "doi")},
                      "quote": self.studies[f["key"]].get("quote"), "flag": "the map read this study the other way round" if self.against(f["key"], coded[f["key"]]) else "the predictor is the concept itself" if self.is_concept(f["predictor_as_studied"]) else ""})
        E = self.effects(book); C = self.tally([f for f in F if not f["flag"]], book, E); themes, lines = self.directions(coded)
        write_csv(self.dir / "explanation_findings.csv", F); write_csv(self.dir / "explanation_effects.csv", E)
        write_csv(self.dir / "explanation_clusters.csv", C, ("cluster", "family", "studies"))
        papers = [{"paperId": m["paperId"], "title": m["title"], "year": m["year"], "venue": m["venue"], "citations": m["citations"], "authors": m["authors"], "doi": m["doi"], "abstract": m["text"] if abstracts else self.stored(self.studies[r]), "pdf": "", "found_by": "memory map",
                   "names_concept": self.named(f"{m['title']} {m['text']}"), "key": r} for r, m in self.meta.items()]
        write_csv(self.dir / "all_papers.csv", papers)
        n_full = sum("read" in p for p in coded.values()); explained = {f["key"] for f in F}; talk = self.discussion(F, C)
        write_json(self.dir / "explanations_synthesis.json", {"model": LS.model_for("explain_discussion"), "generated": {"discussion_markdown": talk}})
        used = {r for r in re.findall(r"\b[EP]\d+\b", talk)} | {f["key"] for f in F if f["causal"]}
        (self.dir / "key_papers.bib").write_text("\n".join(bib(self.meta[r]) for r in sorted(used & set(self.meta), key=lambda r: (r[0], int(r[1:])))), encoding="utf-8")
        write_json(self.dir / "result.json", {"step": 1, "created": f"{datetime.now():%Y-%m-%d %H:%M}", "source": "memory map", "inputs": self.inputs, "desired_direction": self.inputs["desired_direction"], "generated": read_json(self.dir / "generated.json")["generated"], "names_all": self.names, "n_papers": len(papers),
                   "explanations": {"tier": "slow" if n_full else "fast", "n_coded": len(coded), "n_explanatory": len(explained), "n_findings": len(F), "n_full_texts": n_full, "clusters": [{k: c[k] for k in ("family", "cluster", "description", "studies", "verdict", "verdict_causal")} for c in C],
                                    "files": {"findings": "explanation_findings.csv", "clusters": "explanation_clusters.csv", "coded": "explanations_coded.json", **({"coded_fulltext": "explanations_coded_fulltext.json"} if n_full else {}), "future_directions": "future_directions.json", "effects": "explanation_effects.csv"}},
                   "files": {"report": "report.md", "papers": "all_papers.csv", "bibtex": "key_papers.bib"}})
        (self.dir / "report.md").write_text(self.report(F, C, E, themes, lines, talk, cl, coded), encoding="utf-8")
        (self.map / "workflow" / "literature_review.md").write_text(self.summary(F, C, E, themes, lines), encoding="utf-8")
        print("WRITTEN", len(F), "findings of", len(explained), "studies |", len(C) - any(c["cluster"] == NO_FIT for c in C), "explanations |", Counter(c["verdict"] for c in C), "|", len(E), "effect sizes |", len(themes), "themes,", sum(len(t["worked_on"]) for t in themes), "gaps worked on since")

    def discussion(self, F, C):
        rows = "\n".join(f"EXPLANATION: {c['cluster']} [family: {c['family']}] ({c['description']}). {c['studies']} studies. All: {counts(c)} -> {c['verdict']}. Causal only: {counts(c, 'c_')} -> {c['verdict_causal']}." for c in C)
        shown = [f for c in C for f in sorted((f for f in F if f["cluster"] == c["cluster"] and f["cluster_result"] != "not reported" and not f["flag"] and f["key"] in self.w.studies), key=lambda f: (not f["causal"], -(f["citations"] or 0)))[:12]]
        text = LS.ask("You are a senior social scientist writing the literature section of a research proposal. Be precise, critical and concise." + LS.THINK_ONE, f"""What explains {self.inputs['concept']}? Definition: {self.inputs['definition']}

Explanations, by family, with the coded evidence ('{NO_FIT}' predictors have nothing in common: do not treat them as one explanation) (verdicts are computed by rule: confident = at least 70% of studies find the same direction and at most 10% the opposite; mostly null = at least half find no effect):
{rows}

Example findings (keys in brackets):
""" + "\n".join(f"[{f['key']}] ({f['cluster']}; {f['evidence']}) {f['predictor_as_studied']}: {f['finding']} -> {f['cluster_result']}" for f in shown) + """

Write a discussion in Markdown, citing studies only by their keys, e.g. [E12]. Use only what is listed; do not add studies from memory. Do not draw conclusions about how common any design is in the field. Sections (### headings):
1. Overview: the main families of explanation and how much each has been studied.
2. Causal evidence: which explanations have experimental or quasi-experimental support, and for which the evidence is only correlational.
3. Confident findings.
4. Mixed findings: what the disagreement seems to depend on (designs, contexts, measures), where the findings suggest it.
5. Mostly null findings.
6. Gaps: explanations that are rarely tested, tested only correlationally, or only in few contexts.""", "explain_discussion", ROOM * 12000)[0] or "_The discussion could not be written. Run `write` again: everything else is kept._"
        text = known_keys(text, self.studies)
        w, n = self.w, "workflow-discussion"; w.pages[n] = text                                                                # each sentence is compared with the records once more
        known = "\n".join(map(w.record, W.by_number([r for r in W.refs(text) if r in w.studies]))); W.second_look(w, n, [{"find": "", "replace": s, "why": ""} for _, s in w.statements([n]) if W.refs(s)], known, known)
        return w.pages.pop(n)

    def report(self, F, C, E, themes, lines, talk, cl, coded):
        q, fams = cl["quality"], list(dict.fromkeys(c["family"] for c in C if c["cluster"] != NO_FIT)); cell = lambda x: one(x).replace("|", "/") or "–"           # noqa: E731
        L = [f"# Step 1: what explains {self.inputs['concept'].lower()}?\n", f"_Made {datetime.now():%Y-%m-%d} from the memory map, in the form of the literature-review workflow. {len(coded)} studies were coded by a language model ({models(coded)}); {len({f['key'] for f in F})} explain the concept, with {len(F)} findings on "
             f"{q['predictors']} predictors, sorted into {q['explanations']} explanations in {q['families']} families. {q['ungrouped']} predictors fit none. A second sorting of a sample agreed for {q['first_agreement']:.0%}. {len({f['key'] for f in F if f['flag']})} studies on which this coding and the map's own reading point in opposite directions are left out of the counts._\n",
             f"**Names of the concept:** {'; '.join(self.names)}\n", "## Explanations\n", "_Confident = at least 70% of the studies find the same direction and at most 10% the opposite; mostly null = at least half find no effect; fewer than 3 studies = too few. ↑ more of the explanation goes with more of the concept, ↓ with less. Sizes: the median of the effects on hostility that lowered it, "
             "percentage points (pp) or standard deviations (SD), from explanation_effects.csv; they come from different measures and are no meta-analysis._\n", "| Explanation | Studies | Causal evidence | Verdict (causal) | Correlational evidence | Verdict (all) | Lowered it by |", "|---|---|---|---|---|---|---|"]
        for fam in fams:
            L.append(f"| **{fam.upper()}** | | | | | | |")
            L += [f"| {c['cluster']} | {c['studies']} | {arrows(c, 'c_')} | {c['verdict_causal']} | {arrows(c, 'r_')} | {c['verdict']} | {size(c) or '–'} |" for c in C if c["family"] == fam]
        L += ["\n### Codebook\n"] + [x for fam in fams for x in [f"- **{fam}**"] + [f"  - _{c['cluster']}:_ {c['description']}" for c in C if c["family"] == fam]]
        L += ["\n## Discussion\n", "_Written by a language model from the coded findings; a second call compared each sentence with the records._\n", talk, "\n## Causal findings\n"]
        for c in C:
            rows = sorted((f for f in F if f["cluster"] == c["cluster"] and f["causal"] and f["cluster_result"] != "not reported"), key=lambda f: -(f["citations"] or 0))
            if rows:
                L += [f"#### {c['cluster']} ({len(rows)} findings)\n", "| Key | Study | Predictor as studied | Result | Finding |", "|---|---|---|---|---|"]
                L += [f"| {f['key']} | {self.studies[f['key']]['short']} | {cell(f['predictor_as_studied'])} | {f['result']}{' (counted the other way: ' + f['cluster_result'] + ')' if f['polarity'] == 'reversed' and f['result'] != f['cluster_result'] else ''}{' *' if f['flag'] else ''} | {cell(f['finding'])} |" for f in rows[:40]] + [""]
        L += ["_* left out of the counts: the map read this study the other way round._\n", "## Future directions\n"]
        for t in themes:
            L += [f"### {t['theme']} ({len(t['keys'])} works)\n", t["summary"] + "\n"] + [f"- Since then: {lines[i]['text']} {d['why']} {' '.join('[' + r + ']' for r in d['by'])} ({'answered' if d['how'] == 'full' else 'in part'})" for i, d in list(t["worked_on"].items())[:6]] + [f"\nAsked for by: {' '.join('[' + k + ']' for k in t['keys'])}\n"]
        L += ["## References\n"] + [f"[{r}] {self.studies[r]['cite']}\n" for r in sorted({f["key"] for f in F}, key=lambda r: (r[0], int(r[1:])))]
        return "\n".join(L) + "\n"

    def summary(self, F, C, E, themes, lines):
        """literature_review.md: the free text that the idea prompt reads, made by the script from the counts. References stand under "## References", a blank line apart."""
        real = [c for c in C if c["cluster"] != NO_FIT]; used, down = [], self.inputs["desired_direction"] == "decrease"
        def cite(c, causal=True, n=3):
            rows = sorted((f for f in F if f["cluster"] == c["cluster"] and not f["flag"] and (f["causal"] or not causal) and f["cluster_result"] not in ("not reported",)), key=lambda f: -(f["citations"] or 0))
            keys = list(dict.fromkeys(f["key"] for f in rows))[:n]; used.extend(keys)
            return "; ".join(self.studies[k]["short"].replace(" (", " ").rstrip(")") for k in keys)
        def says(c, p=""):
            return {"confident: increases": "goes with more of it", "confident: decreases": "goes with less of it", "mostly null": "mostly no effect", "mixed": "results disagree"}.get(c["verdict" + ("_causal" if p else "")], "too few studies to say")
        most = sorted((c for c in real if c["c_studies"] >= 5), key=lambda c: -c["c_studies"]); corr = sorted((c for c in real if c["c_studies"] < 3 and c["studies"] >= 5), key=lambda c: -c["studies"]); rare = sorted((c for c in real if 1 <= c["c_studies"] < 5 and c not in corr), key=lambda c: -c["c_studies"])
        L = [f"# What is known about the causes of {self.inputs['concept'].lower()}, and what is not\n", f"From {len({f['key'] for f in F})} studies of the memory map that explain it. The wanted direction is {'less' if down else 'more'} of it. Counts are of studies; \"causal\" means randomized or quasi-experimental. Verdicts follow fixed rules.\n",
             "## Over-studied or mainstream causal links\n", "An idea that only repeats one of these adds little.\n"]
        L += [f"- **{c['cluster'].capitalize()}** ({c['description'].rstrip('.')}): {c['c_studies']} causal studies, {says(c, 'c')} ({counts(c, 'c_')}).{' Effects that lowered it: ' + size(c) + '.' if size(c) else ''} {cite(c)}." for c in most]
        L += ["\n## Studied often, but hardly ever with a causal design\n"] + [f"- **{c['cluster'].capitalize()}**: {c['studies']} studies, {c['c_studies']} of them causal; {says(c)} ({counts(c)}). {cite(c, False)}." for c in corr[:12]]
        L += ["\n## Tried with a causal design only a few times\n"] + [f"- **{c['cluster'].capitalize()}**: {c['c_studies']} causal {'study' if c['c_studies'] == 1 else 'studies'} ({counts(c, 'c_')}). {cite(c)}." for c in rare[:14]]
        L += ["\n## Under-explored directions that authors ask for\n"]
        for t in themes:
            still = len(t["lines"]) - len(t["worked_on"])
            L.append(f"- **{t['theme']}** ({len(t['keys'])} works; {still} of {len(t['lines'])} requests with no later study in the map). {t['summary']}")
        big = sorted((e for e in E if e["on_concept"] and e["direction"] == "reduces outcome" and e["metric_family"] == "percentage points"), key=lambda e: -e["size"])
        if len(big) > 4:
            v = sorted(e["size"] for e in big)
            L += ["\n## How large an effect to expect\n", f"{len(big)} treatment effects on hostility in percentage points that lowered it: median {statistics.median(v):.1f}, middle half {np.percentile(v, 25):.1f} to {np.percentile(v, 75):.1f}. They come from different scales and studies; effects of nothing are not among them."]
        L += ["\n## References\n"] + [self.studies[k]["cite"] + "\n" for k in sorted(set(used), key=lambda k: self.studies[k]["cite"])]
        return "\n".join(L).rstrip() + "\n"

    # -------------------------------------------------------------- step 3: one mechanism against the map
    def link(self, mechanism, name=None, n=60):
        i = self.inputs; concept = i["concept"]
        g, _ = DS.ask_obj(BOOKER, f"""A researcher has a mechanistic, intuitive theory. Decipher it into the PREDICTOR it is about.

Mechanism: {mechanism}

The theory's outcome is '{concept}' (also called: {', '.join(self.names[1:])}).
Return {{"predictor": "<3-7 words>", "predictor_definition": "<one or two sentences saying what the predictor is, as this mechanism conceptualizes it, with concrete examples of what counts>", "predictor_terms": ["<6-10 phrases of 2-4 words that studies use for it>"], "opposite_terms": ["<3-6 phrases for its opposite or absence>"], "mechanism_terms": ["<4-8 phrases naming the theoretical pathway>"]}}""", "explain_predictor", ROOM * 4000)
        if not g:
            raise SystemExit("the model gave no predictor")
        out = WD.folder(self.map, WD.STEP5) / (name or W.slug(g["predictor"])); out.mkdir(parents=True, exist_ok=True)
        coded, F = self.findings(); by = defaultdict(list)
        for f in F:
            by[f["key"]].append(f)
        keys = [r for r in by if not self.against(r, coded[r])]                                                        # closest in meaning, by each of the findings and by the abstract
        V = self.w.vectors([f"{f['predictor']}: {f['predictor_as_studied']}" for r in keys for f in by[r]]); own = [r for r in keys for _ in by[r]]
        T = self.w.vectors([f"{self.meta[r]['title']}. {self.meta[r]['text']}"[:1500] for r in keys]); near = defaultdict(float)
        for q in self.w.vectors([f"{g['predictor']}: {g['predictor_definition']}", mechanism, "; ".join(g["opposite_terms"]), *g["predictor_terms"][:6]]):
            for rank, j in enumerate(np.argsort(-(V @ q))[:150]):
                near[own[j]] = max(near[own[j]], 1 / (20 + rank))
            for rank, j in enumerate(np.argsort(-(T @ q))[:80]):
                near[keys[j]] += .5 / (20 + rank)
        cands = sorted(near, key=lambda r: -near[r])[:n]
        item = f"{i['survey_item']['question']} ({'; '.join(o['label'] + ' = ' + str(o['score']) for o in i['survey_item']['response_options'])})"
        yard = f"OUTCOME: {concept} (also called: {', '.join(self.names[1:])})\n  Definition: {i['definition']}\n  Measured with the survey item: {item}\nPREDICTOR: {g['predictor']}\n  Definition: {g['predictor_definition']}\nMECHANISM linking them: {mechanism}"

        def compare(b):
            items = "\n\n---\n\n".join(f"paperId: {r}\nTitle: {self.meta[r]['title']}\nAbstract: {self.meta[r]['text']}\nFindings on the outcome:\n" + "\n".join(f"{k}. {f['predictor_as_studied']}: {f['finding']} [{f['evidence']}; {f['result']}]" for k, f in enumerate(by[r], 1)) for r in b)
            return W.ask_list(CODER, f"""The researcher's conceptualization:
{yard}

The studies below are already coded. For each, pick the listed finding closest to the researcher's predictor and compare its predictor and outcome with the researcher's. Write note first, then choose labels that agree with it.
relevance: direct = tests the effect of the predictor (as conceptualized here, or a close variant) on the outcome; direct_opposite = tests the effect of the predictor's opposite or absence on the outcome; adjacent_outcome = the predictor (or its opposite) on a neighbouring outcome; adjacent_predictor = a neighbouring predictor on the outcome; mechanism_only = tests the mechanism's pathway with the outcome but not via this predictor; not_relevant = none of these.
Return a JSON list, one object per study, with its paperId exactly as given: {{"paperId": "E1", "outcome_as_studied": "<how the study measures the outcome; empty if not stated>", "finding_no": <number of the finding, 0 if none is related>, "note": "<main difference from the researcher's conceptualization, one sentence>", "predictor_match": "same|close|different|none", "outcome_match": "same|close|different|none", "relevance": "{'|'.join(RELEVANCE)}"}}

{items}""", "explain_link", ROOM * 6000)
        got = {o["paperId"]: o for ans in W.each(compare, batches(cands, 5)) for o in ans if o.get("paperId") in cands and o.get("relevance") in RELEVANCE}
        eff = defaultdict(list)
        for e in csv.DictReader(open(self.dir / "explanation_effects.csv", encoding="utf-8")) if (self.dir / "explanation_effects.csv").exists() else []:
            eff[e["key"]].append(f"{e['treatment']}: {e['estimate']} {e['metric_family']} on {e['outcome']} ({e['direction']})")
        ident = {"causal: randomized": "randomized", "causal: quasi-experimental": "quasi-experimental", "correlational: longitudinal": "observational", "correlational: cross-sectional": "observational"}
        way, rows = {"increases": "increases outcome", "decreases": "reduces outcome", "null": "null", "mixed/conditional": "mixed/conditional"}, []
        for r, o in got.items():
            k = o.get("finding_no"); f = by[r][k - 1] if type(k) is int and 0 < k <= len(by[r]) else None
            if not f or o["relevance"] == "not_relevant":
                continue
            m = self.meta[r]; odd = o["relevance"] in ("direct", "direct_opposite") and "none" in (o.get("predictor_match"), o.get("outcome_match"))
            rows.append({"paperId": m["paperId"], "title": m["title"], "year": m["year"], "venue": m["venue"], "citations": m["citations"], "authors": m["authors"], "doi": m["doi"], "pdf": "", "found_by": "memory map", "predictor_as_studied": f["predictor_as_studied"], "outcome_as_studied": one(o.get("outcome_as_studied")), "key_finding": f["finding"],
                         "context": coded[r]["context"], "note": one(o.get("note")), "relevance": o["relevance"], "relevance_used": "adjacent_predictor" if odd else o["relevance"], "predictor_match": o.get("predictor_match"), "outcome_match": o.get("outcome_match"), "design": coded[r]["design"], "causal_identification": ident.get(f["evidence"], "none/unclear"), "direction": way.get(f["result"], "not reported"),
                         "coded_in": "memory map", "flags": "direct test but a match label is 'none'" if odd else "", "causal": f["causal"] if "causal" in f else f["evidence"].startswith("causal"), "match_score": sum({"same": 2, "close": 1}.get(o.get(x), 0) for x in ("predictor_match", "outcome_match")), "effect_sizes": " | ".join(eff[r][:6]), "step1_key": r, "quote": self.studies[r].get("quote")})
        rows.sort(key=lambda x: (RELEVANCE.index(x["relevance_used"]), not x["causal"], -x["match_score"], -(x["citations"] or 0)))
        for k, x in enumerate(rows, 1):
            x["key"] = f"S{k}"
        write_csv(out / "coded_studies.csv", rows, ("key", "paperId")); write_csv(out / "candidates.csv", [{"paperId": self.meta[r]["paperId"], "title": self.meta[r]["title"], "year": self.meta[r]["year"], "doi": self.meta[r]["doi"], "step1_key": r, "closeness": round(near[r], 4), "relevance": got.get(r, {}).get("relevance", "no answer")} for r in cands])
        (out / "key_papers.bib").write_text("\n".join(bib(self.meta[x["step1_key"]]) for x in rows), encoding="utf-8")
        write_json(out / "result.json", {"step": 3, "created": f"{datetime.now():%Y-%m-%d %H:%M}", "source": "memory map", "step1": f"../../{WD.STEPS12}/result.json", "inputs": {"mechanism": mechanism}, "generated": g, "n_candidates": len(cands), "n_coded": len(got), "n_coded_in_step1": len(got), "n_relevant": len(rows), "n_flagged": sum(bool(x["flags"]) for x in rows),
                   "n_by_relevance": dict(Counter(x["relevance_used"] for x in rows)), "n_causal": sum(x["causal"] for x in rows), "files": {"report": "report.md", "studies": "coded_studies.csv", "candidates": "candidates.csv", "bibtex": "key_papers.bib"}})
        heads = {"direct": "Direct tests (predictor → outcome)", "direct_opposite": "Opposite of the predictor → outcome", "adjacent_outcome": "Predictor → adjacent outcome", "adjacent_predictor": "Adjacent predictor → outcome", "mechanism_only": "Mechanism → outcome (not via this predictor)"}
        cell = lambda x: one(x).replace("|", "/") or "–"                                                                                                                        # noqa: E731
        L = [f"# Step 3: {g['predictor']} → {concept.lower()}\n", f"_Made {datetime.now():%Y-%m-%d} from the memory map. The {len(cands)} studies closest in meaning were compared with the mechanism by a language model ({LS.TEXT_MODEL}); {len(rows)} are relevant, {sum(x['causal'] for x in rows)} of them causal. Only studies of the map: none here does not mean none anywhere._\n", f"**Mechanism:** {mechanism}\n", f"**Predictor:** {g['predictor_definition']}\n"]
        for h, title in heads.items():
            mine = [x for x in rows if x["relevance_used"] == h]
            L += [f"## {title}\n"] + (["| Key | Study | Predictor as studied (match) | Design | Finding | Effect sizes | Difference |", "|---|---|---|---|---|---|---|"] + [f"| {x['key']} ({x['step1_key']}) | [{self.studies[x['step1_key']]['short']}](https://doi.org/{x['doi']}) | {cell(x['predictor_as_studied'])} ({x['predictor_match']}) | {x['design']} | {x['direction']}: {cell(x['key_finding'])} | {cell(x['effect_sizes'].replace(' | ', '; '))} | {cell(x['note'])} |" for x in mine] if mine else ["_None in the map._"]) + [""]
        (out / "report.md").write_text("\n".join(L), encoding="utf-8")
        print("LINK", g["predictor"], "|", len(cands), "candidates,", len(got), "compared |", dict(Counter(x["relevance_used"] for x in rows)), "|", sum(bool(x["effect_sizes"]) for x in rows), "with effect sizes |", out)


def known_keys(text, studies):
    """The text without keys that name no study: a model writing about many studies sometimes makes one up (E2339 on 18 December 2026, beside a real key)."""
    text = re.sub(r" ?\[(?:[EP]\d+[,; ]*)+\]", lambda m: " [" + ", ".join(r for r in re.findall(r"[EP]\d+", m[0]) if r in studies) + "]", text).replace(" []", "")
    return re.sub(r"\b[EP]\d+\b", lambda m: m[0] if m[0] in studies else "", text)


def shortened(text, n=FULL):
    """A paper without its references; a long one keeps its beginning, its results and its closing part."""
    lines = [x for x in text.splitlines() if x.strip()]; at = [i for i, x in enumerate(lines) if i > 0.4 * len(lines) and re.match(r"^\s*([0-9]+\.?\s*)?(references|bibliography|works cited|literature cited)\s*$", x, re.I)]
    lines = lines[:at[0]] if at else lines; whole = "\n".join(lines)
    if len(whole) <= n:
        return whole
    res = [i for i, x in enumerate(lines) if 0.15 * len(lines) < i < 0.9 * len(lines) and len(x.strip()) < 80 and re.match(r"^\s*([0-9IVX]+(\.[0-9]+)*\.?\s*)?(results?|findings|analys[ie]s|empirical results)\b", x, re.I)]
    rest = "\n".join(lines[res[0] if res else int(0.4 * len(lines)):])
    return whole[:int(0.3 * n)] + "\n[...]\n" + (rest if len(rest) <= 0.7 * n else rest[:int(0.55 * n)] + "\n[...]\n" + rest[-int(0.15 * n):])


def verdict(inc, dec, nul, mix):
    n = inc + dec + nul + mix
    return "too few studies" if n < 3 else "mostly null" if nul / n >= .5 else "confident: increases" if inc / n >= .7 and dec / n <= .1 else "confident: decreases" if dec / n >= .7 and inc / n <= .1 else "mixed"


def counts(c, p=""):
    return f"{c[p + 'inc']} increase, {c[p + 'dec']} decrease, {c[p + 'nul']} null, {c[p + 'mix']} mixed"


def arrows(c, p=""):
    return f"{c[p + 'inc']} ↑ · {c[p + 'dec']} ↓ · {c[p + 'nul']} null · {c[p + 'mix']} mixed" if c[p + "studies"] else "–"


def size(c):
    return "; ".join(f"{c[f'lowered_by_{u}_median']} {says} (median of {c[f'lowered_by_{u}_n']})" for u, says in (("pp", "pp"), ("sd", "SD")) if c[f"lowered_by_{u}_n"])


def models(coded):
    return ", ".join(f"{m.split('/')[-1]}: {n}" for m, n in Counter(p["model"] for p in coded.values()).most_common())


def bib(m):
    put = {"title": m["title"], "author": " and ".join(m["authors"].split("; ")), "year": m["year"], "journal": m["venue"], "doi": m["doi"]}
    return f"@article{{{m['key']},\n" + ",\n".join(f"  {k} = {{{re.sub(r'([&%$#_])', chr(92) * 2 + r'1', str(v)) if k != 'doi' else v}}}" for k, v in put.items() if v) + "\n}\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("map"); ap.add_argument("what", choices=("code", "full", "write", "link")); ap.add_argument("mechanism", nargs="?")
    ap.add_argument("--name"); ap.add_argument("--abstracts", action="store_true"); a = ap.parse_args()
    r = Review(a.map)
    r.code() if a.what == "code" else r.read_full() if a.what == "full" else r.write(a.abstracts) if a.what == "write" else r.link(a.mechanism, a.name)
    sys.exit(0)
