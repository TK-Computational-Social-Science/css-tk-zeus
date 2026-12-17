#!/usr/bin/env python3
"""Records of a literature map, read from the works themselves.

Run in a topic folder after derive_structure.py has found the syntheses (out/structure/review_set.json) and
open-coded the pool (out/structure/opencodes.json):

    python3 map_records.py --stage reviews     # every synthesis: type of work, typologies, conclusions, pooled effects, gaps
    python3 map_records.py --stage findings    # every empirical paper on the concept, from its abstract: one coded finding
    python3 map_records.py --stage fulltext    # every experiment with a text at hand: treatments, stimulus wording, effects
    python3 map_records.py --stage cards       # the grid: the reviews' own categories merged into cards, papers placed
    python3 map_records.py --stage tables      # the tables of the map, written from the records (no model)

A finding carries the fields and the labels of the team's literature-review workflow (predictor_as_studied,
outcome_as_studied, key_finding, context, design, causal_identification, direction), so its coded studies and
ours are one kind of record. A card has the fields of the novelty check's concept cards (definition, include,
exclude). No person signs anything: an item is kept only with a sentence that a script finds in the source text,
and a study's labels are compared with the finding the model itself wrote.
"""
import argparse, concurrent.futures as cf, csv, json, re, threading, unicodedata
from collections import Counter, defaultdict

import derive_structure as DS
import lit_search as LS

REC = LS.OUT / "records"; REC.mkdir(parents=True, exist_ok=True)
LS.LOG = LS.WS / "map_records.log"
log = LS.log
DV, DEFINITION = DS.DV, DS.DEFINITION
_lock = threading.Lock()
LIMIT = [0]            # --limit N: at most N model calls in this run (for a trial)
PART = [1, 1]          # --part k/n: this process takes every n-th item and keeps its own store file, so several can run at once

WORK_TYPES = ["systematic review", "meta-analysis", "megastudy", "narrative review", "handbook chapter", "theory article",
              "monograph", "single empirical study", "other"]
SYNTHESIS_TYPES = set(WORK_TYPES[:6])
# the labels of the literature-review workflow (R/step3_link.R), taken over as they are
DESIGN = ["survey experiment", "lab experiment", "field experiment", "natural experiment", "quasi-experiment", "panel/longitudinal",
          "cross-sectional observational", "text/content analysis", "qualitative", "review/meta-analysis", "theory", "unclear"]
CAUSAL = ["randomized", "quasi-experimental", "observational with controls", "descriptive", "none/unclear"]
DIRECTION = ["reduces outcome", "increases outcome", "null", "mixed/conditional", "not reported", "not applicable"]
MATCH = ["same", "close", "different", "none"]
EXPERIMENTAL = {"survey experiment", "lab experiment", "field experiment"}
EFFECT_WORDS = re.compile(r"\b(reduc|decreas|lower|increas|rais|improv|weaken|strengthen|diminish|boost|mitigat)\w*", re.I)
NULL_WORDS = re.compile(r"\bno (significant |detectable )?(effect|evidence|difference)|did not|does not|fail|null|unaffected", re.I)


def rload(name, default=None):
    p = REC / name
    return json.loads(p.read_text()) if p.exists() else default


def rsave(name, obj):
    tmp = REC / (name + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1))
    tmp.replace(REC / name)                      # a reader never meets a half-written file


def part_name(name):
    return name if PART[1] == 1 else name.replace(".json", f".part{PART[0]}of{PART[1]}.json")


def rload_all(name):
    """A store with the stores of all its parts put together."""
    out = {}
    for p in sorted(REC.glob(name.replace(".json", "*.json"))):
        out.update(json.loads(p.read_text()))
    return out


def pick(v, allowed, default):
    v = str(v or "").strip().lower()
    return next((a for a in allowed if a.lower() == v), default)


def corpus():
    """The pool with its open codes: one row per paper that has an abstract."""
    oc = DS.load("opencodes.json", {})
    rows = []
    for r in DS.pool():
        c = oc.get(DS.key_of(r))
        if c and len(r.get("abstract") or "") >= 200:
            rows.append({**r, **{k: c.get(k) for k in ("on_topic", "kind", "role_of_concept", "explains", "outcomes", "treatment",
                                                         "mechanism", "design", "where")}, "wkey": DS.key_of(r)})
    return rows


def coding_flags(f):
    """Labels that disagree with the finding the model itself wrote (the checks of the literature-review workflow)."""
    kf, flags = f.get("key_finding") or "", []
    if f.get("direction") in ("null", "not reported") and EFFECT_WORDS.search(kf) and not NULL_WORDS.search(kf):
        flags.append("direction says no effect but the finding describes one")
    if f.get("direction") in ("reduces outcome", "increases outcome") and NULL_WORDS.search(kf) and not EFFECT_WORDS.search(kf):
        flags.append("direction says an effect but the finding says none")
    if f.get("design") in EXPERIMENTAL and f.get("causal_identification") != "randomized":
        flags.append("experiment not labelled randomized")
    return flags


def squash(t):
    """Letters and digits only: text taken from a PDF loses spaces and breaks words at line ends, so these are not compared."""
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"\[\[PAGE \d+\]\]", " ", unicodedata.normalize("NFKC", str(t or ""))).lower())


_SQ = {}


def squashed(text):
    k = hash(text)
    if k not in _SQ:
        if len(_SQ) > 40:
            _SQ.clear()
        _SQ[k] = squash(text)
    return _SQ[k]


def quoted(quote, text, least=24):
    """The quote stands in the text: every letter and digit in the same order, or in two pieces with at most a page
    break between them (a running head or a footnote cuts a sentence in two)."""
    q, t = squash(quote), squashed(text)
    if len(q) < least:
        return False
    if q in t:
        return True
    lo, hi = 0, len(q)                           # the longest opening of the quote that the text has
    while lo < hi:
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if q[:mid] in t else (lo, mid - 1)
    if lo < 20 or len(q) - lo < 12:
        return False
    at = t.find(q[:lo])
    while at >= 0:
        if 0 <= t.find(q[lo:], at + lo, at + lo + 1500 + len(q)):
            return True
        at = t.find(q[:lo], at + 1)
    return False


def numbers_in(value, quote):
    """Every number of a reported estimate stands in the quoted text as a number of its own (so it is the printed one)."""
    nums = re.findall(r"\d+(?:[.,]\d+)?", str(value or ""))
    q = str(quote or "").replace(",", ".").replace("\u2212", "-")

    def there(n):
        n = n.replace(",", ".")
        forms = {n, n.lstrip("0")} if n.startswith("0.") else {n}
        return any(re.search(r"(?<![\d.])" + re.escape(f) + r"(?!\d|\.\d)", q) for f in forms if f)
    return bool(nums) and all(there(n) for n in nums)


ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = dict(zip((20, 30, 40, 50, 60, 70, 80, 90), "twenty thirty forty fifty sixty seventy eighty ninety".split()))


def numbers(t):
    """The numbers of a text, without refs (E12), links and list numbers; 2,846 and 2846 are the same number."""
    t = re.sub(r"\]\([^)]*\)|https?://\S+|\bE\d+\b|\[\[[^\]]*\]\]|(?m:^\s*\d+\. )", " ", str(t or ""))
    return {re.sub(r"(?<=\d),(?=\d{3}\b)", "", n) for n in re.findall(r"(?<![\w.])\d+(?:[.,]\d+)*", t)}


def printed(n, text):
    """The number stands in the text as a number of its own: .45 is 0.45, and twelve is 12."""
    t = re.sub(r"(?<=\d)[,\u2009\u202f](?=\d{3}\b)", "", str(text or "").replace("\u00b7", "."))
    forms = [n, n[1:]] if n.startswith("0.") else [n]
    if any(re.search(r"(?<![\d.])" + re.escape(f) + r"(?!\d|\.\d)", t) for f in forms):
        return True
    k = int(n) if n.isdigit() and len(n) < 3 else 100
    word = ONES[k] if k < 20 else TENS[k - k % 10] + (f"[- ]{ONES[k % 10]}" if k % 10 else "") if k < 100 else None
    return bool(word) and re.search(rf"\b{word}\b", t, flags=re.I) is not None


def printed_parts(value, text):
    """The parts of a description (between commas and semicolons) whose numbers the text prints; a part with another number is left out."""
    parts = re.split(r"([;,]\s+(?!\d{3}\b))", str(value or ""))
    keep = [parts[i] + (parts[i + 1] if i + 1 < len(parts) else "") for i in range(0, len(parts), 2) if all(printed(n, text) for n in numbers(parts[i]))]
    return "".join(keep).strip(" ;,")


# ------------------------------------------------------------------ stage: reviews
REV_SYS = ("You read one scholarly work for a map of a research literature and report what IT says. Use ONLY the text given. "
           "Never add knowledge of your own. Output only one JSON object." + LS.THINK_ONE)


def read_synthesis(r):
    text, how = DS.full_text(r)
    rec = {k: r.get(k) for k in ("key", "title", "year", "venue", "authors", "doi", "citations", "on_topic", "why")}
    rec["read"] = how or ("abstract" if len(r.get("abstract") or "") > 300 else None)
    if not rec["read"]:
        return rec
    body = text[:110000] if text else r["abstract"]
    where = ("the full text below (pages marked [[PAGE n]])" if text else
             "the abstract below (the full text is not at hand, so report only what the abstract itself states)")
    o, model = DS.ask_obj(REV_SYS, f"""The concept we map: {DV}.

From {where}, report as one JSON object:
{{"type_of_work": {" | ".join(json.dumps(t) for t in WORK_TYPES)},
 "covers": "<the literature it brings together, or what it studies, one sentence>",
 "search_end_year": <last year of the literature it covers, if it says so, else null>,
 "n_studies": <how many studies it includes or pools, if it says so, else null>,
 "typologies": [{{"of": "causes"|"consequences"|"treatments"|"measures"|"dimensions of the concept"|"moderators and contexts"|"other",
                 "name": "<the work's own name for this scheme, or ''>",
                 "categories": [{{"label": "<the work's own label>", "meaning": "<one sentence, in the work's terms>", "quote": "<EXACT copy of 8 to 40 consecutive words where the work names or defines this category>"}}]}}],
 "conclusions": [{{"statement": "<one plain sentence>", "status": "established"|"contested"|"open",
                  "basis": "<what the work rests it on: a pooled estimate, many studies, a few studies, argument>",
                  "quote": "<EXACT copy of 8 to 40 consecutive words>"}}],
 "pooled_effects": [{{"relation": "<what on what>", "estimate": "<the number as printed>", "metric": "<d, g, r, percentage points, scale points, ...>",
                     "interval": "<as printed, or ''>", "k": <number of studies or samples, or null>,
                     "quote": "<EXACT copy of the 8 to 40 consecutive words that print this number>"}}],
 "gaps": [{{"gap": "<what the work says is missing or should be studied next>", "quote": "<EXACT copy of 8 to 40 consecutive words>"}}]}}
type_of_work: "single empirical study" when the work reports its own data and does not bring a literature together (a megastudy that compares many treatments is "megastudy"); "monograph" for a book that argues one thesis with its own evidence.
typologies: every scheme by which the work sorts the literature (kinds of causes, kinds of treatments, kinds of consequences, components of the concept), with ALL categories of each scheme. Section headings count when they sort the literature.
conclusions: up to 15 statements the work itself makes about what the literature shows; "established" only where it says the evidence is consistent, "contested" where it reports conflicting findings, "open" where it says it is not known.
pooled_effects: only numbers the text prints for a pooled or average effect (a meta-analytic estimate, an average treatment effect over many treatments or samples). Up to 12.
gaps: up to 10. Leave a list empty when the text has nothing of the kind.

TEXT:
{body}""", "rev2", 48000)
    if not o:
        rec["unreadable"] = True
        return rec
    dropped = 0
    ok = lambda x: isinstance(x, dict) and quoted(x.get("quote"), body)        # noqa: E731
    typ = []
    for t in o.get("typologies") if isinstance(o.get("typologies"), list) else []:
        if isinstance(t, dict):
            cats = [c for c in t.get("categories") or [] if ok(c)]
            dropped += len(t.get("categories") or []) - len(cats)
            if cats:
                typ.append({"of": str(t.get("of") or "other"), "name": str(t.get("name") or ""), "categories": cats})
    out = {"typologies": typ}
    for part in ("conclusions", "pooled_effects", "gaps"):
        items = [x for x in (o.get(part) if isinstance(o.get(part), list) else []) if isinstance(x, dict)]
        good = [x for x in items if ok(x) and (part != "pooled_effects" or numbers_in(x.get("estimate"), x.get("quote")))]
        dropped += len(items) - len(good); out[part] = good
    year = o.get("search_end_year")
    rec.update(type_of_work=pick(o.get("type_of_work"), WORK_TYPES, "other"), covers=str(o.get("covers") or "")[:300],
               search_end_year=year if isinstance(year, int) and 1900 < year < 2100 else None,
               n_studies=o.get("n_studies") if isinstance(o.get("n_studies"), int) else None, model=model, quotes_dropped=dropped, **out)
    log(f"synthesis read ({rec['read']}; {rec['type_of_work']}): {r['title'][:55]}: {sum(len(t['categories']) for t in typ)} categories, "
        f"{len(out['conclusions'])} conclusions, {len(out['pooled_effects'])} pooled effects, {len(out['gaps'])} gaps; {dropped} dropped")
    return rec


def run_store(name, todo, fn, key, every=15):
    """Run fn over todo in threads, keeping each result in the store `name` under key(item); the store is saved as it grows.
    Returns (all results of all parts, items to do now, items done now, items of this part left undone)."""
    name, whole, before = part_name(name), name, rload_all(name)
    mine = [x for i, x in enumerate(todo) if i % PART[1] == PART[0] - 1]
    store = rload(name, {})
    todo = [x for x in mine if key(x) not in before][:LIMIT[0] or None]
    done = [0]

    def one(x):
        if LS._ABORT[0]:
            return
        try:
            res = fn(x)
        except Exception as e:  # noqa: BLE001
            log(f"{name}: {key(x)} failed: {type(e).__name__}: {str(e)[:120]}"); return
        if res is None or LS._ABORT[0]:
            return
        with _lock:
            store[key(x)] = res; done[0] += 1
            if done[0] % every == 0:
                rsave(name, store)
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        list(ex.map(one, todo))
    rsave(name, store)
    return rload_all(whole), len(todo), done[0], sum(1 for x in mine if key(x) not in store and key(x) not in before)


def stage_reviews():
    works = DS.load("review_set.json") or []
    works.sort(key=lambda r: (-r.get("on_topic", 0), -(r.get("citations") or 0)))
    store, todo, done, left = run_store("reviews.json", works, read_synthesis, lambda r: r["key"])
    read = [v for v in store.values() if v.get("type_of_work")]
    log(f"reviews: {len(works)} candidates, {todo} to read now, {done} read now; how read {dict(Counter(v.get('read') or 'nothing to read' for v in store.values()))}; "
        f"type of work {dict(Counter(v['type_of_work'] for v in read))}; conclusions {sum(len(v['conclusions']) for v in read)}, "
        f"pooled effects {sum(len(v['pooled_effects']) for v in read)}, gaps {sum(len(v['gaps']) for v in read)}, "
        f"categories {sum(len(t['categories']) for v in read for t in v['typologies'])}, dropped for a quote not found {sum(v.get('quotes_dropped') or 0 for v in read)}")
    return left


# ------------------------------------------------------------------ stage: findings (from abstracts)
FIND_SYS = ("You are a careful methodologist coding studies for a map of a research literature. Code only what the abstract supports; "
            "do not guess. Output only a JSON list." + LS.THINK_BRIEF)


def stage_findings():
    rows = [r for r in corpus() if r["kind"] == "empirical" and (r["on_topic"] or 0) >= 2]
    rows.sort(key=lambda r: -(r.get("citations") or 0))
    store = rload("findings_abs.json", {})
    rows_todo = [r for r in rows if r["wkey"] not in store]
    batches = [rows_todo[i:i + 8] for i in range(0, len(rows_todo), 8)][:LIMIT[0] or None]

    def run(b):
        papers = "\n\n---\n\n".join(f"[{i}] {r['title']} ({r.get('year')}). {r.get('venue') or ''}\nAbstract: {r['abstract'][:2200]}" for i, r in enumerate(b))
        got, model = DS.ask_list(FIND_SYS, f"""The outcome this map is about: {DV}.
Definition: {DEFINITION}

Code each study below. Return a JSON list with one object per study:
{{"i": <index>,
 "predictor_as_studied": "<how the study conceptualizes or operationalizes its predictor or treatment; '' if none>",
 "outcome_as_studied": "<how the study conceptualizes or measures its outcome; '' if none>",
 "key_finding": "<one sentence; only what the abstract supports>",
 "context": "<country, population, sample, period, if stated>",
 "design": {" | ".join(json.dumps(d) for d in DESIGN)},
 "causal_identification": {" | ".join(json.dumps(d) for d in CAUSAL)},
 "direction": {" | ".join(json.dumps(d) for d in DIRECTION)},
 "outcome_match": "same" | "close" | "different" | "none",
 "effect_size": "<the size of the effect as the abstract prints it, with its unit, or ''>",
 "quote": "<EXACT copy of the 6 to 40 consecutive words of the abstract that state the finding>"}}
First write predictor_as_studied, outcome_as_studied, key_finding and context, then choose every label so that it agrees with what you wrote.
direction: the direction of the effect of the predictor on the outcome AS STUDIED, as stated in key_finding; "null" only if the abstract reports no effect; "not applicable" for a study with no predictor (a description, a measure).
outcome_match: how outcome_as_studied compares with the outcome this map is about; "none" only if the study has no such outcome.
causal_identification: "randomized" for any study that randomly assigns a treatment (survey, lab and field experiments).

STUDIES:
{papers}""", "find")
        n = 0
        for o in got:
            try:
                r = b[int(o["i"])]
            except Exception:  # noqa: BLE001
                continue
            f = {"predictor_as_studied": str(o.get("predictor_as_studied") or "")[:300], "outcome_as_studied": str(o.get("outcome_as_studied") or "")[:300],
                 "key_finding": str(o.get("key_finding") or "")[:400], "context": str(o.get("context") or "")[:200],
                 "design": pick(o.get("design"), DESIGN, "unclear"), "causal_identification": pick(o.get("causal_identification"), CAUSAL, "none/unclear"),
                 "direction": pick(o.get("direction"), DIRECTION, "not reported"), "outcome_match": pick(o.get("outcome_match"), MATCH, "none"),
                 "effect_size": str(o.get("effect_size") or "")[:120], "quote": str(o.get("quote") or "")[:400], "model": model, "read": "abstract"}
            f["quote_found"] = quoted(f["quote"], r["abstract"])
            if f["effect_size"] and not numbers_in(f["effect_size"], r["abstract"]):
                f["effect_size"] = ""                       # a number the abstract does not print is not kept
            f["context"] = printed_parts(f["context"], r["title"] + " " + r["abstract"])
            f["flags"] = coding_flags(f) + (["the finding has a number the abstract does not print"]
                                            if any(not printed(n, r["title"] + " " + r["abstract"]) for n in numbers(f["key_finding"])) else [])
            with _lock:
                store[r["wkey"]] = f
            n += 1
        with _lock:
            rsave("findings_abs.json", store)
        return n
    with cf.ThreadPoolExecutor(LS.TEXT_THREADS) as ex:
        n = sum(ex.map(run, batches))
    rsave("findings_abs.json", store)
    have = [store[r["wkey"]] for r in rows if r["wkey"] in store]
    log(f"findings from abstracts: {len(rows)} empirical papers on the concept, {n} coded now, {len(have)} coded in all; "
        f"quote found {sum(1 for f in have if f['quote_found'])}; flagged {sum(1 for f in have if f['flags'])}; "
        f"with an effect size in the abstract {sum(1 for f in have if f['effect_size'])}; direction {dict(Counter(f['direction'] for f in have))}; "
        f"randomized {sum(1 for f in have if f['causal_identification'] == 'randomized')}")
    return len(rows) - len(have)


# ------------------------------------------------------------------ stage: fulltext (experiments: treatments, wording, effects)
FULL_SYS = ("You read the full text of one experiment for a map of a research literature and report what the text prints. "
            "Use ONLY the text given. Never add knowledge of your own. Output only one JSON object." + LS.THINK_ONE)
OLD_EXPERIMENT = ("survey experiment", "field or lab experiment")


def words_in(passage, text, run=12):
    """A long copied passage is taken as verbatim when its opening, middle and closing runs of words all stand in the text."""
    w, t = str(passage or "").split(), squashed(text)
    if len(w) < run:
        return len(w) >= 5 and squash(passage) in t
    spots = {0, max(0, len(w) // 2 - run // 2), len(w) - run}
    return all(squash(" ".join(w[i:i + run])) in t for i in spots)


def read_experiment(r):
    text, how = DS.full_text(r)
    if not text:
        return {"read": None}
    body = text[:95000]
    o, model = DS.ask_obj(FULL_SYS, f"""The outcome this map is about: {DV}.

From the full text below (pages marked [[PAGE n]]), report as one JSON object:
{{"sample": "<country, population, number of participants, year, as stated>",
 "outcome_measures": [{{"name": "<the measure>", "wording": "<EXACT copy of the question or item wording if the text prints it, else ''>", "scale": "<answer scale, e.g. 0-100 thermometer>"}}],
 "treatments": [{{"name": "<the condition's name in the text>",
                 "what_participants_did": "<one or two sentences: what people in this condition read, watched or did>",
                 "stimulus_text": "<EXACT copy of the stimulus wording if the text prints it (up to 250 words), else ''>",
                 "control": "<what the comparison group got>",
                 "outcome": "<the outcome measure this effect is on>",
                 "estimate": "<the size of the effect as printed, or ''>", "metric": "<d, percentage points, scale points, b, ...>",
                 "interval": "<confidence interval or standard error as printed, or ''>", "n": "<participants in this comparison, or ''>",
                 "direction": {" | ".join(json.dumps(d) for d in DIRECTION[:5])},
                 "quote": "<EXACT copy of the 8 to 40 consecutive words that report this result>"}}]}}
treatments: every treatment condition the experiment compares with a control, at most 12; for each, its effect on the outcome closest to the outcome this map is about. A condition with no reported result is left out.
Copy wording only when the text prints it; never write a stimulus from memory.

TEXT:
{body}""", "full", 40000)
    if not o:
        return {"read": how, "unreadable": True}
    tr, dropped = [], 0
    for t in o.get("treatments") if isinstance(o.get("treatments"), list) else []:
        if not isinstance(t, dict) or not quoted(t.get("quote"), body):
            dropped += 1; continue
        stim = str(t.get("stimulus_text") or "").strip()
        est = str(t.get("estimate") or "").strip()
        tr.append({"name": str(t.get("name") or "")[:120], "what_participants_did": str(t.get("what_participants_did") or "")[:500],
                   "stimulus_text": stim if stim and words_in(stim, body) else "", "stimulus_dropped": bool(stim) and not words_in(stim, body),
                   "control": str(t.get("control") or "")[:300], "outcome": str(t.get("outcome") or "")[:200],
                   "estimate": est if est and numbers_in(est, body) else "", "estimate_in_quote": numbers_in(est, t.get("quote")), "metric": str(t.get("metric") or "")[:60],
                   "interval": str(t.get("interval") or "")[:80], "n": str(t.get("n") or "")[:40],
                   "direction": pick(t.get("direction"), DIRECTION, "not reported"), "quote": str(t.get("quote"))[:400]})
    ms = [{"name": str(m.get("name") or "")[:120], "wording": w if (w := str(m.get("wording") or "").strip()) and words_in(w, body, 8) else "",
           "scale": str(m.get("scale") or "")[:120]} for m in (o.get("outcome_measures") if isinstance(o.get("outcome_measures"), list) else []) if isinstance(m, dict)]
    log(f"experiment read ({how}): {r['title'][:55]}: {len(tr)} treatments ({sum(1 for t in tr if t['stimulus_text'])} with wording, "
        f"{sum(1 for t in tr if t['estimate'])} with an estimate), {sum(1 for m in ms if m['wording'])} item wordings; {dropped} dropped")
    return {"read": how, "sample": str(o.get("sample") or "")[:300], "outcome_measures": ms, "treatments": tr, "dropped": dropped, "model": model}


def stage_fulltext():
    rows = [r for r in corpus() if r["design"] in OLD_EXPERIMENT and (r["on_topic"] or 0) >= 2]
    rows.sort(key=lambda r: -(r.get("citations") or 0))
    store, todo, done, left = run_store("experiments.json", rows, read_experiment, lambda r: r["wkey"], every=10)
    have = [store[r["wkey"]] for r in rows if r["wkey"] in store]
    full = [v for v in have if v.get("treatments") is not None]
    tr = [t for v in full for t in v["treatments"]]
    log(f"experiments: {len(rows)} on the concept, {todo} to read now, {done} done now; a text at hand for {sum(1 for v in have if v.get('read'))}; "
        f"read {len(full)}; treatments {len(tr)}, with the stimulus wording {sum(1 for t in tr if t['stimulus_text'])} "
        f"(wording not found in the text and dropped: {sum(1 for t in tr if t['stimulus_dropped'])}), with an estimate {sum(1 for t in tr if t['estimate'])}; "
        f"item wordings {sum(1 for v in full for m in v['outcome_measures'] if m['wording'])}")
    return left


# ------------------------------------------------------------------ stage: cards (the grid, from the syntheses' own categories)
def syntheses():
    """The works read that do bring a literature together, in the form the grid builder of derive_structure takes."""
    return [{**v, "scheme": {"typologies": v["typologies"], "propositions": v["conclusions"], "gaps": v["gaps"]}}
            for v in rload_all("reviews.json").values() if v.get("type_of_work") in SYNTHESIS_TYPES]


def slug(label):
    t = unicodedata.normalize("NFKD", label).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")[:48]


def good_finding(f):
    return bool(f) and f.get("quote_found") and not f.get("flags")


def stage_cards():
    import numpy as np
    revs, codes, find = syntheses(), DS.load("opencodes.json", {}), rload_all("findings_abs.json")
    on = {k: v for k, v in codes.items() if (v["on_topic"] or 0) >= 2}
    counts = {side: defaultdict(set) for side in DS.SIDES}
    for k, v in on.items():
        for l in v["explains"]:
            if 2 < len(l) < 70:
                counts["treatments" if v["treatment"] else "causes"][l].add(k)
        for l in v["outcomes"]:
            if 2 < len(l) < 70:
                counts["outcomes"][l].add(k)
    sides = {side: DS.build_side(side, revs, counts[side]) for side in DS.SIDES}
    cards, taken = [], set()
    for side in ("treatments", "causes"):
        cats = sides[side]["categories"]
        X = DS.centered(LS.embed([f"{c['label']}: {c['meaning']}" for c in cats])) if len(cats) > 3 else None
        for i, c in enumerate(cats):
            near = [cats[j]["label"] for j in np.argsort(-(X @ X[i])) if j != i][:3] if X is not None else []
            fs = [find[p] for p in c["papers"] if good_finding(find.get(p))]
            rnd = [f for f in fs if f["causal_identification"] == "randomized" and f["outcome_match"] in ("same", "close")]
            name = slug(c["label"]) or c["id"].lower()
            while name in taken:
                name += "_" + c["id"].lower()
            taken.add(name)
            cards.append({"concept": name, "id": c["id"], "side": side, "display_name": c["label"], "definition": c["meaning"],
                          "include": "; ".join(dict.fromkeys([rc["label"] for rc in c["review_categories"]] + c["terms"]))[:700],
                          "exclude": "; ".join(near),                    # the neighbouring cards, which this card is not
                          "family": c["family"], "named_by_reviews": c["named_by_reviews"], "reviews": c["reviews"],
                          "review_categories": c["review_categories"],
                          "positives": [f["predictor_as_studied"] for f in sorted(rnd or fs, key=lambda f: -len(f["predictor_as_studied"])) if f["predictor_as_studied"]][:8],
                          "papers": c["papers"], "n_papers": len(c["papers"]), "n_findings": len(fs), "n_randomized": len(rnd),
                          "directions_randomized": dict(Counter(f["direction"] for f in rnd)),
                          "countries": dict(Counter(on[p]["where"] for p in c["papers"] if p in on).most_common(4))})
    rsave("grid.json", {"concept": DS.CONCEPT, "syntheses": len(revs), "papers_on_concept": len(on), "sides": sides, "cards": cards,
                        "conclusions": DS.merged_propositions(revs),
                        "gaps_named_by_reviews": [dict(g, review=r["key"]) for r in revs for g in r["gaps"]]})
    log(f"cards: {len(cards)} cards ({sum(1 for c in cards if c['named_by_reviews'])} named by the syntheses, "
        f"{sum(1 for c in cards if not c['named_by_reviews'])} that no synthesis names) from {len(revs)} syntheses; "
        f"cards with a randomized study of the outcome {sum(1 for c in cards if c['n_randomized'])}; "
        f"papers in a card {len(set().union(*(set(c['papers']) for c in cards)) if cards else set())} of {len(on)}")
    return 0


# ------------------------------------------------------------------ stage: tables (no model)
def short(r):
    a = r.get("authors") or []
    a = a if isinstance(a, list) else [x.strip() for x in str(a).split(",")]
    names = [str(x).split()[-1] for x in a if str(x).strip()]
    who = names[0] + (" et al." if len(names) > 2 else f" and {names[1]}" if len(names) == 2 else "") if names else (r.get("title") or "")[:30]
    return f"{who} ({r.get('year') or 'n.d.'})"


def first_number(t):
    m = re.search(r"[-−–]?\s?\d*[.,]?\d+", str(t or ""))
    if not m:
        return None
    try:
        return float(m.group(0).replace("−", "-").replace("–", "-").replace(" ", "").replace(",", "."))
    except ValueError:
        return None


def metric_family(metric, estimate=""):
    m = f"{metric} {estimate}".lower()
    if re.search(r"cohen|hedges|\bsmd\b|standard deviation|\bsd\b|standardi[sz]ed|\b[dg]\s*=|^\s*[dg]\b", m):
        return "standard deviations"
    if re.search(r"percentage point|\bpp\b|p\.p\.", m):
        return "percentage points"
    if re.search(r"point|thermometer|degree|scale", m):
        return "scale points"
    if re.search(r"\br\b|correlation", m):
        return "correlation"
    if re.search(r"odds|\bor\b", m):
        return "odds ratio"
    if "%" in m or "percent" in m:
        return "percent"
    return "other"


def card_of(texts, cards):
    """The nearest card for each text (embeddings); returns (card id, cosine)."""
    import numpy as np
    if not texts or not cards:
        return [(None, 0.0)] * len(texts)
    X = LS.embed([f"{c['display_name']}: {c['definition']}" for c in cards] + [t[:1000] for t in texts])
    C, T = X[:len(cards)], X[len(cards):]
    sims = T @ C.T
    return [(cards[int(j)]["id"], round(float(row[int(j)]), 3)) for row, j in zip(sims, np.argmax(sims, axis=1))]


def stage_tables():
    T = REC / "map"; T.mkdir(exist_ok=True)
    rows = {r["wkey"]: r for r in corpus()}
    revs_all, find, exps, grid = rload_all("reviews.json"), rload_all("findings_abs.json"), rload_all("experiments.json"), rload("grid.json", {})
    cards = grid.get("cards") or []
    tcards = [c for c in cards if c["side"] == "treatments"] or cards
    in_cards = defaultdict(list)
    for c in cards:
        for pkey in c["papers"]:
            in_cards[pkey].append(c["id"])

    def write_csv(name, cols, data):
        with open(T / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore"); w.writeheader(); w.writerows(data)

    # works read: every candidate with its type; the syntheses are those that bring a literature together
    rv = sorted((v for v in revs_all.values() if v.get("type_of_work")), key=lambda v: (-(v.get("on_topic") or 0), -(v.get("citations") or 0)))
    write_csv("reviews.csv", ["key", "cite", "title", "year", "venue", "doi", "citations", "on_topic", "type_of_work", "is_synthesis", "read", "covers",
                              "search_end_year", "n_studies", "n_conclusions", "n_pooled_effects", "n_gaps", "n_categories"],
              [dict(v, cite=short(v), is_synthesis=v["type_of_work"] in SYNTHESIS_TYPES, n_conclusions=len(v["conclusions"]), n_pooled_effects=len(v["pooled_effects"]),
                    n_gaps=len(v["gaps"]), n_categories=sum(len(t["categories"]) for t in v["typologies"])) for v in rv])
    syn = [v for v in rv if v["type_of_work"] in SYNTHESIS_TYPES]
    (T / "conclusions.json").write_text(json.dumps(grid.get("conclusions") or [], ensure_ascii=False, indent=1))

    # effect sizes: pooled (syntheses), per treatment (experiments read in full), per study (abstracts)
    bench = []
    for v in syn:
        for e in v["pooled_effects"]:
            bench.append({"level": "pooled, from a synthesis", "what": e.get("relation"), "estimate": e.get("estimate"), "metric": e.get("metric"),
                          "interval": e.get("interval"), "k_or_n": e.get("k"), "work": v["key"], "cite": short(v), "quote": e.get("quote")})
    treat, measures = [], []
    for k, v in exps.items():
        r = rows.get(k) or {}
        for m in v.get("outcome_measures") or []:
            if m.get("wording"):
                measures.append({"work": k, "cite": short(r), "name": m["name"], "wording": m["wording"], "scale": m["scale"]})
        for t in v.get("treatments") or []:
            treat.append({"work": k, "cite": short(r), "title": r.get("title"), "year": r.get("year"), "doi": r.get("doi"), "sample": v.get("sample"),
                          "paper_cards": in_cards.get(k, []), **{x: t[x] for x in ("name", "what_participants_did", "stimulus_text", "control", "outcome",
                                                                                 "estimate", "estimate_in_quote", "metric", "interval", "n", "direction", "quote")}})
    near = card_of([f"{t['name']}: {t['what_participants_did']}" for t in treat], tcards)
    for t, (cid, cos) in zip(treat, near):
        t["card"], t["card_cosine"] = cid, cos
        if t["estimate"]:
            bench.append({"level": "one treatment, read in the full text", "what": f"{t['name']} on {t['outcome']}", "estimate": t["estimate"], "metric": t["metric"],
                          "interval": t["interval"], "k_or_n": t["n"], "work": t["work"], "cite": t["cite"], "quote": t["quote"], "card": cid, "direction": t["direction"]})
    fl = []
    for k, f in find.items():
        r = rows.get(k) or {}
        fl.append({"paperId": k, "cite": short(r), "title": r.get("title"), "year": r.get("year"), "venue": r.get("venue"), "doi": r.get("doi"),
                   "citations": r.get("citations"), "cards": ";".join(in_cards.get(k, [])), **{x: f.get(x) for x in (
                       "predictor_as_studied", "outcome_as_studied", "key_finding", "context", "design", "causal_identification", "direction",
                       "outcome_match", "effect_size", "quote", "quote_found", "read")}, "flags": "; ".join(f.get("flags") or [])})
        if f.get("effect_size") and good_finding(f):
            bench.append({"level": "one study, from its abstract", "what": f"{f['predictor_as_studied']} on {f['outcome_as_studied']}"[:300], "estimate": f["effect_size"],
                          "metric": "", "interval": "", "k_or_n": "", "work": k, "cite": short(r), "quote": f["quote"],
                          "card": (in_cards.get(k) or [""])[0], "direction": f["direction"]})
    for b in bench:
        b["metric_family"], b["number"] = metric_family(b.get("metric"), b.get("estimate")), first_number(b.get("estimate"))
    fl.sort(key=lambda x: -(x["citations"] or 0))
    write_csv("findings.csv", ["paperId", "cite", "title", "year", "venue", "doi", "citations", "cards", "predictor_as_studied", "outcome_as_studied", "key_finding",
                               "context", "design", "causal_identification", "direction", "outcome_match", "effect_size", "quote", "quote_found", "flags", "read"], fl)
    write_csv("benchmarks.csv", ["level", "card", "what", "estimate", "metric", "metric_family", "number", "interval", "k_or_n", "direction", "work", "cite", "quote"], bench)
    with open(T / "treatments.jsonl", "w", encoding="utf-8") as f:
        for t in treat:
            f.write(json.dumps(t, ensure_ascii=False) + "\n")
    with open(T / "measures.jsonl", "w", encoding="utf-8") as f:
        for m in measures:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")

    # gaps: named by the syntheses; and counted from the records
    counted = []
    for c in cards:
        if c["named_by_reviews"] and not c["n_randomized"]:
            counted.append({"kind": "named by syntheses, no randomized study of the outcome among the coded papers", "card": c["id"], "label": c["display_name"], "papers": c["n_papers"]})
        if not c["named_by_reviews"] and c["n_papers"] >= 8:
            counted.append({"kind": "studied by papers, named by no synthesis", "card": c["id"], "label": c["display_name"], "papers": c["n_papers"]})
        top = max(c["countries"].items(), key=lambda kv: kv[1], default=(None, 0))
        if c["n_papers"] >= 8 and top[0] and top[0] != "not stated" and top[1] >= 0.8 * c["n_papers"]:
            counted.append({"kind": "studied in one country almost only", "card": c["id"], "label": c["display_name"], "papers": c["n_papers"], "country": top[0]})
    (T / "gaps.json").write_text(json.dumps({"named_by_syntheses": grid.get("gaps_named_by_reviews") or [],
                                              "contested": [p for p in grid.get("conclusions") or [] if p["status"] == "contested"],
                                              "counted": counted}, ensure_ascii=False, indent=1))
    import yaml
    (T / "cards.yaml").write_text("# Cards of the map: categories the field's own syntheses use (named_by_reviews) and groups of papers no synthesis names.\n"
                                  "# Same fields as the novelty check's concept cards; positives are predictors as real studies define them.\n" +
                                  yaml.safe_dump({"cards": [{k: c[k] for k in ("concept", "id", "side", "display_name", "definition", "include", "exclude", "family",
                                                                               "named_by_reviews", "n_papers", "n_randomized", "directions_randomized", "positives")} for c in cards]},
                                                 allow_unicode=True, sort_keys=False, width=110))
    stats = {"candidates read": len(rv), "type of work": dict(Counter(v["type_of_work"] for v in rv)), "syntheses": len(syn),
             "syntheses read in full": sum(1 for v in syn if v["read"] != "abstract"),
             "conclusions": sum(len(v["conclusions"]) for v in syn), "conclusions merged": len(grid.get("conclusions") or []),
             "gaps named by syntheses": sum(len(v["gaps"]) for v in syn), "pooled effects": sum(len(v["pooled_effects"]) for v in syn),
             "findings from abstracts": len(fl), "findings with the quote found and no flag": sum(1 for f in find.values() if good_finding(f)),
             "experiments read in full": sum(1 for v in exps.values() if v.get("treatments") is not None), "treatments": len(treat),
             "treatments with the stimulus wording": sum(1 for t in treat if t["stimulus_text"]), "treatments with an estimate": sum(1 for t in treat if t["estimate"]),
             "outcome item wordings": len(measures), "effect sizes in all": len(bench), "effect sizes by unit": dict(Counter(b["metric_family"] for b in bench)),
             "cards": len(cards), "gaps counted": dict(Counter(g["kind"] for g in counted))}
    (T / "stats.json").write_text(json.dumps(stats, ensure_ascii=False, indent=1))
    log("tables written to", str(T), json.dumps(stats, ensure_ascii=False))
    return 0


STAGES = {"reviews": stage_reviews, "findings": stage_findings, "fulltext": stage_fulltext, "cards": stage_cards, "tables": stage_tables}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=sorted(STAGES))
    ap.add_argument("--limit", type=int, default=0, help="at most this many model calls (a trial)")
    ap.add_argument("--part", default="1/1", help="k/n: take every n-th item (for reviews and fulltext), so n processes can share a stage")
    a = ap.parse_args()
    LIMIT[0] = a.limit
    PART[:] = [int(x) for x in a.part.split("/")]
    left = STAGES[a.stage]()
    log(f"map_records {a.stage} done; calls {json.dumps(LS.CALLS)}")
    if left and not a.limit:
        log(f"=== NOT FINISHED: {left} items were not processed (the text model did not answer); rerun the stage to go on")
        raise SystemExit(3)


if __name__ == "__main__":
    main()
