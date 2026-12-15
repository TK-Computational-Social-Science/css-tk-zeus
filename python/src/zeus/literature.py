"""Literature review from a memory map: a separate component that no step of the pipeline calls.

A memory map is a folder with evidence.json: one checked row per published paper (its finding,
mechanism, design, data, measures, effect, the limitation it states, how it stands to the map's
claims, and a quote found in its text). literature_review() answers with a review in which every
statement cites its rows as [E12]. What you give it decides the kind of review:

    literature_review(study="study.yaml")                 # the dependent variable: its full
                                                          # review, to read before ideas are drafted
    literature_review(study="study.yaml", idea=idea)      # one idea, in short: its predictor, how it moves
                                                          # the dependent variable, the experiments so far
    literature_review("Does contact reduce animosity?")   # a question: the entries closest to it

Without a model the answer is the evidence digest: the papers' own findings, grouped. With
model="tk-qwen" (any Zeus model name) the model writes prose from those rows only; the ids and
numbers it uses are checked against the map, and the reference list is added from the map, never
by the model.

On purpose this is not a step: steps.py and pipeline.py do not import it, and it reads and
writes no file of a run (a test keeps it that way). From the command line:
    python -m zeus.literature --study study.yaml --map memory_maps [--model tk-qwen] [--out DIR]
The R package has the same function with the same arguments and the same answer.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import tempfile
from pathlib import Path

import pandas as pd
import yaml

from .config import fill, load_dotenv, load_models, read_prompt

ROLES = {"support": "supports", "threat": "already tests", "contradict": "goes against",
         "background": "is context for"}
# how much each field of a row counts when rows are matched to the topic
FIELD_WEIGHTS = (("title", 2), ("finding", 2), ("mechanism", 1), ("measures", 1), ("effect", 1),
                 ("limitation_or_gap", 1), ("data", 1), ("design", 1), ("quote", 1))
K1, B = 1.2, 0.75                 # BM25
COVERED, PARTLY = 0.7, 0.4        # coverage at or above: "covered", "partly"; below PARTLY: "not covered"
GOAL_WORDS = {"decrease": "decrease reduce lower weaken mitigate",
              "increase": "increase raise boost strengthen improve"}
ROW_COLUMNS = ["part", "ref", "score", "cited", "role", "claims", "design", "year", "short", "title", "venue",
               "doi", "finding", "effect", "limitation_or_gap", "cite"]
STOPWORDS = frozenset("""
a about above after again against all also am among an and any are as at be because been before
being below between both but by can could did do does doing down during each either et few for
from further had has have having he her here hers him his how however i if in into is it its
itself just less may me might more most must my no nor not now of off often on once one only or
other our out over own per same shall she should so some such than that the their theirs them then
there therefore these they this those through thus to too toward towards two under until up upon
us very via was we were what when where whether which while who whom whose why will with within
without would you your yours
al article articles author authors finding findings find finds found paper papers result results
show shows showed shown study studies suggest suggests suggested examine examines examined
investigate investigates investigated using use used uses based new well many much likely effect
effects
""".split())
_LOWER = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


# --- words ---------------------------------------------------------------------------------------

def _txt(x) -> str:
    """Any field of a row or a study as text; nothing and NaN are empty."""
    if x is None or (isinstance(x, float) and x != x):
        return ""
    if isinstance(x, (list, tuple)):
        return " ".join(_txt(v) for v in x)
    return str(x)


def stem(w: str) -> str:
    """A crude stem: plural, -ing, -ed, -ly and a final e are cut, then the first six letters are kept."""
    if len(w) > 4 and w.endswith("ies"):
        w = w[:-3] + "y"
    elif len(w) > 4 and w.endswith(("sses", "xes", "zes", "ches", "shes")):
        w = w[:-2]
    elif len(w) > 4 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    if len(w) > 5 and w.endswith("ing"):
        w = w[:-3]
    elif len(w) > 4 and w.endswith("ed"):
        w = w[:-2]
    elif len(w) > 5 and w.endswith("ly"):
        w = w[:-2]
    if len(w) > 4 and w.endswith("e"):
        w = w[:-1]
    return w[:6]


def tokens(text) -> list[str]:
    """The stems of a text's words (ASCII letters only), without stopwords. Same in R."""
    words = re.findall(r"[a-z]+", _txt(text).translate(_LOWER))
    return [stem(w) for w in words if len(w) > 1 and w not in STOPWORDS]


# --- the map -------------------------------------------------------------------------------------

def check_memory_map(doc) -> list[str]:
    """What is wrong with a memory map; an empty list means it can be used."""
    if not isinstance(doc, dict) or not isinstance(doc.get("evidence"), list) or not doc["evidence"]:
        return ["no 'evidence' list"]
    claims = doc.get("claims") or {}
    bad, seen = [], set()
    for i, r in enumerate(doc["evidence"]):
        ref = _txt(r.get("ref")) if isinstance(r, dict) else ""
        where = ref or f"row {i + 1}"
        if not re.fullmatch(r"E\d+", ref):
            bad.append(f"{where}: ref must look like E12")
            continue
        if ref in seen:
            bad.append(f"{where}: ref used twice")
        seen.add(ref)
        if not _txt(r.get("finding")).strip():
            bad.append(f"{where}: no finding")
        if not _txt(r.get("title")).strip():
            bad.append(f"{where}: no title")
        if r.get("role") not in ROLES:
            bad.append(f"{where}: role must be one of {', '.join(ROLES)}")
        unknown = [c for c in (r.get("claims") or []) if c not in claims]
        if unknown:
            bad.append(f"{where}: claims not in the map: {', '.join(unknown)}")
    return bad


def load_memory_map(path) -> dict:
    """Read a memory map: a folder with evidence.json, or that file. Raises if it cannot be used."""
    p = Path(path)
    f = p / "evidence.json" if p.is_dir() else p
    if not f.is_file():
        raise FileNotFoundError(f"no memory map at {p} (a map is a folder with evidence.json)")
    doc = json.loads(f.read_text(encoding="utf-8"))
    bad = check_memory_map(doc)
    if bad:
        more = f" (and {len(bad) - 5} more)" if len(bad) > 5 else ""
        raise ValueError(f"{f} is not a usable memory map: " + "; ".join(bad[:5]) + more)
    doc["name"] = f.resolve().parent.name
    return doc


def _map_paths(path) -> list[Path]:
    """The map at this path, or the maps in this folder of maps (by name)."""
    p = Path(path)
    if p.is_file() or (p / "evidence.json").is_file():
        return [p]
    if p.is_dir():
        return sorted((d for d in p.iterdir() if (d / "evidence.json").is_file()), key=lambda d: d.name)
    return []


def list_memory_maps(path="memory_maps") -> pd.DataFrame:
    """The memory maps in a folder: name, domain, number of papers, when built."""
    rows = []
    for p in _map_paths(path):
        doc = load_memory_map(p)
        rows.append({"name": doc["name"], "domain": _txt(doc.get("domain")), "papers": len(doc["evidence"]),
                     "built": _txt(doc.get("built")), "path": str(p)})
    return pd.DataFrame(rows, columns=["name", "domain", "papers", "built", "path"])


# --- matching rows to a topic ----------------------------------------------------------------------

def _index(rows: list[dict]) -> dict:
    tf, df = [], {}
    for r in rows:
        c: dict[str, int] = {}
        for field, w in FIELD_WEIGHTS:
            for t in tokens(r.get(field)):
                c[t] = c.get(t, 0) + w
        tf.append(c)
        for t in c:
            df[t] = df.get(t, 0) + 1
    dl = [sum(c.values()) for c in tf]
    return {"tf": tf, "df": df, "dl": dl, "avgdl": sum(dl) / len(dl) if dl else 0.0, "n": len(rows)}


def _idf(n: int, df: int) -> float:
    return math.log(1 + (n - df + 0.5) / (df + 0.5))


def _scores(ix: dict, terms: dict[str, float]) -> list[float]:
    """BM25 score of every row for weighted query terms (terms taken in sorted order, as in R)."""
    out = []
    for c, dl in zip(ix["tf"], ix["dl"]):
        s = 0.0
        for t in sorted(terms):
            f = c.get(t, 0)
            if f:
                s += terms[t] * _idf(ix["n"], ix["df"][t]) * f * (K1 + 1) / (f + K1 * (1 - B + B * dl / ix["avgdl"]))
        out.append(round(s, 6))
    return out


def _coverage(ix: dict, terms: dict[str, float]):
    """Share of the topic's words, weighted by how telling they are, that the map knows.

    A word counts as known when it occurs in at least 3 rows (2 in maps under 150 rows, 1 under 50).
    None if there are no topic words."""
    n = ix["n"]
    min_df = 1 if n < 50 else 2 if n < 150 else 3
    total = known = 0.0
    for t in sorted(terms):
        df = ix["df"].get(t, 0)
        w = terms[t] * _idf(n, df)
        total += w
        if df >= min_df:
            known += w
    return round(known / total, 4) if total else None


def _usable_rows(doc: dict, min_relevance: int) -> list[dict]:
    return [r for r in doc["evidence"] if (3 if r.get("relevance") is None else r["relevance"]) >= min_relevance]


def _add_terms(terms: dict[str, float], text, weight: float) -> None:
    for t in tokens(text):
        if terms.get(t, 0) < weight:
            terms[t] = weight


def _read_study(study) -> dict:
    if study is None:
        return {}
    if hasattr(study, "keys"):
        s = dict(study)
    else:
        with open(study, encoding="utf-8") as f:
            s = yaml.safe_load(f) or {}
    if not _txt(s.get("dv_name")).strip():
        raise ValueError("the study needs a dv_name")
    return s


def _idea_text(idea) -> str:
    """An idea as text: a string as it is, or the fields of a row of ideas.csv (or of any dict)."""
    if idea is None:
        return ""
    if hasattr(idea, "keys"):
        d = dict(idea)
        parts = []
        for k in ("title", "intuition", "mechanism", "description", "design"):
            v = _txt(d.get(k)).strip()
            if v:
                parts.append(f"{k.capitalize()}: {v}")
        return "\n".join(parts)
    return str(idea).strip()


def _topic(question, study, idea) -> dict:
    """The topic as shown to the reader, and the weighted words used to match rows and to judge coverage."""
    s = _read_study(study)
    q = _txt(question).strip()
    idea_txt = _idea_text(idea)
    if not (q or s or idea_txt):
        raise ValueError("give a question, a study or an idea")
    dv = _txt(s.get("dv_name")).strip()
    goal = _txt(s.get("goal")).strip().lower()
    definition = _txt(s.get("concept_definition")).strip()
    item = _txt(s.get("survey_question")).strip()
    asked = q
    if not q and dv:
        verb = goal if goal in GOAL_WORDS else "change"
        asked = (f"Which treatments, messages or interventions {verb} {dv}, "
                 "and what did the studies that tested them find?")
    lines = []
    if asked and (q or not idea_txt):           # an idea is its own question
        lines.append(f"Question: {asked}")
    if dv:
        lines.append(f"Dependent variable: {dv}" + (f" (the study wants to {goal} it)" if goal in GOAL_WORDS else ""))
    if definition:
        lines.append(f"Definition: {definition}")
    if item:
        lines.append(f"Survey question: {item}")
    topic_terms: dict[str, float] = {}          # judged for coverage: the topic in the caller's own words
    _add_terms(topic_terms, q, 1.0)
    _add_terms(topic_terms, dv, 1.0)
    _add_terms(topic_terms, definition, 0.5)
    terms = dict(topic_terms)                    # used to match rows: the topic plus what sharpens it
    _add_terms(terms, asked, 1.0)
    _add_terms(terms, idea_txt, 1.0)
    _add_terms(terms, GOAL_WORDS.get(goal, ""), 0.5)
    _add_terms(terms, item, 0.5)
    name = re.sub(r"^Title:\s*", "", idea_txt.split("\n")[0])[:120]
    return {"title": name or q or dv, "lines": lines, "idea": idea_txt,
            "question": q, "dv": dv, "asked": asked, "terms": terms, "topic_terms": topic_terms}


def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def _pick(rows: list[dict], scores: list[float], max_rows: int) -> list[tuple[dict, float]]:
    """The rows closest to the topic, best first."""
    order = sorted((i for i in range(len(rows)) if scores[i] > 0), key=lambda i: (-scores[i], i))
    return [(rows[i], scores[i]) for i in order[:max_rows]]


def find_evidence(memory_map, question=None, study=None, idea=None, max_rows: int = 40,
                  min_relevance: int = 2) -> pd.DataFrame:
    """The rows of one map closest to a question, a study or an idea, best first, with their score."""
    doc = memory_map if isinstance(memory_map, dict) else load_memory_map(memory_map)
    topic = _topic(question, study, idea)
    rows = _usable_rows(doc, min_relevance)
    picked = _pick(rows, _scores(_index(rows), topic["terms"]), max_rows)
    return _rows_table([{"key": "evidence", "picked": picked}], set())


def _parts(doc: dict, rows: list[dict], scores: list[float], topic: dict, kind: str, max_rows: int,
           rows_per_claim: int) -> list[dict]:
    """Which entries go into which part of the review.

    A question or an idea has one part: the entries closest to it. The full review of a dependent variable
    has a part on the treatments that were tested, and one part per claim of the map with that claim's
    most relevant and most cited entries."""
    closest = _pick(rows, scores, max_rows)
    if kind != "depvar":
        return [{"key": kind, "heading": None, "theme": None, "group": "design", "picked": closest,
                 "prompt": "literature_idea" if kind == "idea" else "literature_question"}]
    parts = [{"key": "tested", "heading": "Treatments and interventions that were tested", "theme": topic["asked"],
              "group": "design", "picked": closest, "prompt": "literature_depvar"}]
    titles = doc.get("claim_titles") or {}
    for c, text in (doc.get("claims") or {}).items():
        mine = [i for i, r in enumerate(rows) if c in (r.get("claims") or [])]
        mine.sort(key=lambda i: (-_num(rows[i].get("relevance")), -_num(rows[i].get("citations")), i))
        if mine:
            parts.append({"key": c, "heading": _txt(titles.get(c)).strip() or f"Claim {c}", "theme": text,
                          "group": "role", "picked": [(rows[i], scores[i]) for i in mine[:rows_per_claim]],
                          "prompt": "literature_depvar"})
    return parts


def _rows_table(parts: list[dict], cited: set) -> pd.DataFrame:
    out = []
    for part in parts:
        for r, score in part["picked"]:
            row = {k: _txt(r.get(k)) for k in ROW_COLUMNS}
            row.update(part=part["key"], score=score, cited=(part["key"], r["ref"]) in cited,
                       year=r.get("year"), claims=" ".join(r.get("claims") or []))
            out.append(row)
    return pd.DataFrame(out, columns=ROW_COLUMNS)


# --- texts -----------------------------------------------------------------------------------------

def _dot(s: str) -> str:
    s = s.strip()
    return s if s.endswith((".", "!", "?")) else s + "."


def _who(r: dict) -> str:
    return _txt(r.get("short")).strip() or f"{_txt(r.get('title'))[:60]} ({_txt(r.get('year'))})"


def _ref_num(ref: str) -> int:
    return int(ref[1:])


def _design(r: dict) -> str:
    return _txt(r.get("design")).strip() or "design not given"


def _stands(r: dict) -> str:
    """How an entry stands to the map's claims, in a few words."""
    cl = ", ".join(r.get("claims") or [])
    if r["role"] == "background":
        return "context"
    return f"{ROLES[r['role']]} {cl}" if cl else f"{ROLES[r['role']]} the map's claims"


def _claims_block(doc: dict, picked: list[tuple[dict, float]]) -> list[str]:
    lines = []
    for c, text in (doc.get("claims") or {}).items():
        n = sum(1 for r, _ in picked if c in (r.get("claims") or []))
        if n:
            lines.append(f"- {c} ({n} {'entry' if n == 1 else 'entries'}): {text}")
    return lines


def _evidence_block(picked: list[tuple[dict, float]]) -> str:
    """The entries as the model reads them."""
    out = []
    for r, _ in picked:
        venue = _txt(r.get("venue")).strip()
        lines = [f"[{r['ref']}] {_who(r)}. {_dot(_txt(r.get('title')))}" + (f" {_dot(venue)}" if venue else "")]
        for key, label in (("design", "Design"), ("data", "Data"), ("finding", "Finding"), ("mechanism", "Mechanism"),
                           ("measures", "Measures"), ("effect", "Effect"),
                           ("limitation_or_gap", "Limitation or open question")):
            v = _txt(r.get(key)).strip()
            if v:
                lines.append(f"  {label}: {v}")
        cl = ", ".join(r.get("claims") or [])
        lines.append(f"  Role: {ROLES[r['role']]} " + (f"claim {cl}." if cl else "the map's claims."))
        out.append("\n".join(lines))
    return "\n\n".join(out)


def _references(by_ref: dict, refs) -> list[str]:
    out = []
    for ref in sorted(set(refs), key=_ref_num):
        r = by_ref[ref]
        cite = re.sub(r"([.?!])\s+\.", r"\1", _txt(r.get("cite")).strip())   # no venue leaves ". ." in a reference
        if not cite:
            doi = _txt(r.get("doi")).strip()
            cite = f"{_who(r)} {_dot(_txt(r.get('title')))}" + (f" https://doi.org/{doi}" if doi else "")
        out.append(f"[{ref}] {cite}")
    return out


def _map_label(doc: dict) -> str:
    built = _txt(doc.get("built"))[:10]
    return (f"the memory map \"{_txt(doc.get('domain')) or doc['name']}\" ({len(doc['evidence'])} papers"
            + (f", built {built}" if built else "") + ")")


def _part_digest(doc: dict, part: dict, level: str) -> list[str]:
    """One part without a model: the papers' own findings, grouped by design or by role."""
    picked = part["picked"]
    L = []
    if part["group"] == "role":
        for role, label in (("support", "Supports the claim"), ("threat", "Already tests the claim"),
                            ("contradict", "Goes against the claim"), ("background", "Context")):
            rs = [r for r, _ in picked if r["role"] == role]
            if rs:
                L += [f"{level} {label} ({len(rs)})", ""]
                L += [f"- {_dot(_txt(r.get('finding')))} *{_design(r)}.* [{r['ref']}] {_who(r)}" for r in rs] + [""]
        return L
    known = [_txt(d) for d in (doc.get("designs") or [])]
    found = []
    for r, _ in picked:
        if _design(r) not in found:
            found.append(_design(r))
    for d in [d for d in known if d in found] + sorted(d for d in found if d not in known):
        rs = [r for r, _ in picked if _design(r) == d]
        L += [f"{level} {d[:1].upper()}{d[1:]} ({len(rs)})", ""]
        L += [f"- {_dot(_txt(r.get('finding')))} [{r['ref']}] {_who(r)}; {_stands(r)}." for r in rs] + [""]
    return L


def _gaps(parts: list[dict], limit: int = 15) -> list[str]:
    """Limitations and open questions the papers themselves state."""
    seen, L = set(), []
    for part in parts:
        for r, _ in part["picked"]:
            gap = _txt(r.get("limitation_or_gap")).strip()
            if gap and r["ref"] not in seen and len(L) < limit:
                seen.add(r["ref"])
                L.append(f"- {_dot(gap)} [{r['ref']}] {_who(r)}")
    return L


def _headline(topic) -> str:
    return ("Literature review of an idea: " if topic["idea"] else "Literature review: ") + topic["title"]


def _not_covered(doc: dict, topic: dict, coverage: float) -> str:
    L = [f"# {_headline(topic)}", ""] + topic["lines"] + [""]
    L += [f"{_map_label(doc)[:1].upper()}{_map_label(doc)[1:]} does not cover this topic: its papers know only "
          f"{round(100 * coverage)}% of the topic's words, weighted by how telling each word is. No review was "
          "written, because it would stretch papers about something else.", ""]
    claims = doc.get("claims") or {}
    if claims:
        L += ["The map covers:", ""] + [f"- {c}: {t}" for c, t in claims.items()] + [""]
    return "\n".join(L)


# --- checking what a model wrote ---------------------------------------------------------------------

_CITE_GROUP = re.compile(r"[\[(]\s*E\d+(?:\s*(?:,|;|and|&)\s*E\d+)*\s*[\])]")
_CLEAN_GROUP = re.compile(r"\[E\d+(?:, E\d+)*\]")
_NUMBER = re.compile(r"(?<![A-Za-z\d.,])\d[\d,]*(?:\.\d+)?")


def _norm_number(x: str) -> str:
    x = x.replace(",", "")
    if "." in x:
        x = x.rstrip("0").rstrip(".")
    return x.lstrip("0") or "0"


def _row_numbers(r: dict) -> set:
    text = " ".join(_txt(r.get(k)) for k in ("title", "year", "finding", "mechanism", "data", "measures",
                                              "effect", "limitation_or_gap", "quote"))
    return {_norm_number(n) for n in _NUMBER.findall(text)}


def check_review(text, picked: list[tuple[dict, float]], headings: bool = True) -> dict:
    """Check a model-written text against the entries it was given.

    Ids that are not among the entries are taken out of the text, and a reference list the model
    wrote is cut (the list comes from the map). Returns the cleaned text, the ids cited, and what
    was found: unknown ids, paragraphs without an id, numbers the cited entries do not contain."""
    by = {r["ref"]: r for r, _ in picked}
    text = re.sub(r"(?is)<think>.*?</think>", "", _txt(text)).strip()
    text = re.sub(r"^```[a-z]*\n|\n```$", "", text).strip()
    cut = re.search(r"(?im)^#+\s*(references|reference list|bibliography)\b.*$", text)
    if cut:
        text = text[:cut.start()].rstrip()
    if headings:
        text = re.sub(r"\A#\s[^\n]*\n+", "", text)               # the title is ours
    else:
        text = re.sub(r"(?m)^#+\s[^\n]*\n*", "", text)           # this part was to have no headings
    unknown: list[str] = []
    cited: list[str] = []

    def fix(m: re.Match) -> str:
        keep = []
        for ref in re.findall(r"E\d+", m.group(0)):
            if ref in by:
                if ref not in keep:
                    keep.append(ref)
                if ref not in cited:
                    cited.append(ref)
            elif ref not in unknown:
                unknown.append(ref)
        return "[" + ", ".join(keep) + "]" if keep else ""

    text = _CITE_GROUP.sub(fix, text)
    text = re.sub(r"[ \t]+([.,;:])", r"\1", text)                # a group that was removed leaves a gap
    text = re.sub(r"[ \t]+\n", "\n", text).strip()
    uncited, numbers = [], []
    for line in text.split("\n"):
        body = line.strip()
        if not body or body.startswith("#"):
            continue
        refs = [ref for g in _CLEAN_GROUP.findall(body) for ref in re.findall(r"E\d+", g)]
        if not refs:
            if len(body.split()) >= 12:
                uncited.append(body[:100])
            continue
        known = set()
        for ref in refs:
            known |= _row_numbers(by[ref])
        for n in _NUMBER.findall(_CLEAN_GROUP.sub(" ", body)):
            v = _norm_number(n)
            small = "." not in v and len(v) <= 2 and int(v) < 13     # counts such as "3 countries"
            if not small and v not in known and v not in numbers:
                numbers.append(v)
    return {"text": text, "cited": cited, "unknown_citations": unknown, "uncited_paragraphs": uncited,
            "unsupported_numbers": numbers, "dropped_reference_list": bool(cut)}


# --- the model ---------------------------------------------------------------------------------------

def _messages(doc: dict, topic: dict, part: dict, prompts_dir, max_words: int) -> list[dict]:
    system, user = read_prompt(part["prompt"], prompts_dir)
    picked = part["picked"]
    values = dict(topic="\n".join(topic["lines"]) or topic["title"], idea=topic["idea"], theme=part["theme"] or "",
                  n_rows=len(picked), map_name=_txt(doc.get("domain")) or doc["name"], n_total=len(doc["evidence"]),
                  claims="\n".join(_claims_block(doc, picked)) or "(none)", evidence=_evidence_block(picked),
                  max_words=max_words)
    return [{"role": "system", "content": fill(system, **values)},
            {"role": "user", "content": fill(user, **values)}]


def _ask(model: str, jobs: list[list[dict]], out_dir, models, temperature, max_tokens) -> list[tuple]:
    """The model calls of one review, made and logged the way every Zeus call is (calls.jsonl in
    out_dir, so the same request is answered from the log). Returns (answer, error) per call; a
    failed call is not raised."""
    from .llm import AllCallsFailed, chat_many, resolve_model
    from .run import Run
    cfg = models if isinstance(models, dict) else load_models(models)
    resolve_model(cfg, model)                    # an unknown model name is the caller's mistake: raise
    with tempfile.TemporaryDirectory(prefix="zeus_literature_") as tmp:
        d = Path(out_dir) if out_dir else Path(tmp)
        d.mkdir(parents=True, exist_ok=True)
        log = Run(d, {"study_id": "literature_review"}, cfg, workers=4)
        try:
            recs = chat_many(log, [dict(model=model, messages=m, stage="literature_review", temperature=temperature,
                                        max_tokens=max_tokens) for m in jobs], raise_if_all_failed=False)
        except (AllCallsFailed, ConnectionError) as e:
            return [(None, str(e))] * len(jobs)
    return [(r["output"], None) if r["status"] == "ok" else (None, _txt(r.get("error")) or "the call failed")
            for r in recs]


# --- the component -----------------------------------------------------------------------------------

def literature_review(question=None, memory_map="memory_maps", study=None, idea=None, model=None,
                      writer=None, max_rows: int = 40, rows_per_claim: int = 15, max_words: int = 900,
                      out_dir=None, models=None, prompts_dir=None, temperature: float | None = 0.2,
                      max_tokens: int | None = None, min_coverage: float = PARTLY, min_relevance: int = 2,
                      env_file=".env") -> dict:
    """Answer with a literature review from a memory map.

    question    what the review is about, in a sentence or two
    memory_map  a map (a folder with evidence.json) or a folder of maps: the one that covers the topic
                best is used
    study       a study file or dict: its dependent variable, definition and goal become the topic. With a
                study alone the answer is the full review of that variable: the treatments tested on it,
                then one part per claim of the map
    idea        a research idea (text, or a row of ideas.csv): the review covers its predictor, the
                predictor (concepts, definitions), how it moves the dependent variable, and the experiments so far
    model       a model name as everywhere in Zeus; None gives the evidence digest, with no model
    writer      instead of a model: a function that takes the messages of one call and returns the text
    max_rows    entries closest to the topic that are used; rows_per_claim: entries per claim in the
                full review of a dependent variable
    max_words   length asked of the model (each part of a full review gets a third of it)
    out_dir     where to write literature_review.md, literature_rows.csv, literature_review.json and,
                with a model, calls.jsonl
    Returns a dict: status ("ok", "digest", "digest_fallback" or "not_covered"), kind ("depvar",
    "idea" or "question"), text, rows (the entries used, with their part, score and whether cited),
    cited, references, coverage, covered, map, model, checks, files."""
    load_dotenv(env_file)
    topic = _topic(question, study, idea)
    paths = _map_paths(memory_map)
    if not paths:
        raise FileNotFoundError(f"no memory map at {memory_map} (a map is a folder with evidence.json)")
    best, compared = None, {}
    for p in paths:                               # several maps: the one that knows the topic's words best
        doc = load_memory_map(p)
        rows = _usable_rows(doc, min_relevance)
        ix = _index(rows)
        cov = _coverage(ix, topic["topic_terms"])
        rank = cov if cov is not None else _coverage(ix, topic["terms"])
        compared[doc["name"]] = rank
        if best is None or (rank or 0) > (best[4] or 0):
            best = (doc, rows, ix, cov, rank)
    doc, rows, ix, coverage, _ = best
    covered = None if coverage is None else ("covered" if coverage >= COVERED else
                                             "partly" if coverage >= PARTLY else "not covered")
    kind = "idea" if topic["idea"] else "depvar" if topic["dv"] and not topic["question"] else "question"
    notes = []
    if kind == "depvar" and covered != "covered":
        kind = "question"                         # not this dependent variable's own map: no walk through its claims
        notes.append("This map was not built for this dependent variable, so only the entries closest to it are reviewed.")
    if covered == "partly":
        notes.append(f"Caution: the map covers this topic only partly (coverage {coverage:.2f}); expect gaps.")
    if coverage is None:
        notes.append("Coverage was not judged: give a question or a study to have it judged.")
    parts = _parts(doc, rows, _scores(ix, topic["terms"]), topic, kind, max_rows, rows_per_claim)
    by_ref = {r["ref"]: r for part in parts for r, _ in part["picked"]}
    checks = {"rows_given": sum(len(part["picked"]) for part in parts),
              "maps_compared": compared if len(paths) > 1 else None, "model_error": None, "parts_fallback": [],
              "unknown_citations": [], "uncited_paragraphs": [], "unsupported_numbers": [],
              "dropped_reference_list": False}
    title = [f"# {_headline(topic)}", ""] + topic["lines"] + [""]
    if kind == "idea":
        title += ["Idea under review:", ""] + [f"> {x}" for x in topic["idea"].split("\n")] + [""]
    cited: set = set()                            # (part, ref)
    used_model = None
    if not parts[0]["picked"] or (coverage is not None and coverage < min_coverage):
        status, text = "not_covered", _not_covered(doc, topic, coverage or 0.0)
    else:
        status, written = "digest", {}
        if model or writer:
            used_model = model or "the writer function"
            words = max_words if kind == "question" else max(150, max_words // 3)   # an idea review is short
            jobs = [_messages(doc, topic, part, prompts_dir, words) for part in parts]
            answers = ([(writer(m), None) for m in jobs] if writer else
                       _ask(model, jobs, out_dir, models, temperature, max_tokens))
            for part, (answer, error) in zip(parts, answers):
                found = check_review(answer, part["picked"], headings=part["heading"] is None) if answer else None
                need = min(3 if part["heading"] is None else 2, len(part["picked"]))
                if found and len(found["cited"]) >= need:
                    written[part["key"]] = found
                    cited |= {(part["key"], ref) for ref in found["cited"]}
                    for k in ("unknown_citations", "uncited_paragraphs", "unsupported_numbers"):
                        checks[k] += [x for x in found[k] if x not in checks[k]]
                    checks["dropped_reference_list"] |= found["dropped_reference_list"]
                else:
                    checks["parts_fallback"].append(part["key"])
                    if checks["model_error"] is None:
                        checks["model_error"] = error or (f"an answer of {used_model} cited fewer than {need} "
                                                          "entries of the map, so it was not used")
            if written:
                status = "ok"
            else:
                status = "digest_fallback"
                notes.insert(0, f"The model review could not be used ({checks['model_error']}); "
                                "this is the evidence digest instead.")
        L = list(title)
        if status == "ok":
            L += [f"*{n}*" for n in notes] + ([""] if notes else [])
        else:
            L += [f"*Evidence digest: {checks['rows_given']} entries of {_map_label(doc)}, in the papers' own "
                  "findings. No model wrote this text.*", ""] + [f"*{n}*" for n in notes] + ([""] if notes else [])
        for part in parts:
            if part["heading"]:
                L += [f"## {part['heading']}", ""]
                if part["group"] == "role":
                    L += [f"*Claim of the map ({part['key']}): {part['theme']}*", ""]
            if part["key"] in written:
                L += [written[part["key"]]["text"], ""]
            else:
                if status == "ok":
                    L += ["*No usable model text for this part; the papers' own findings follow.*", ""]
                L += _part_digest(doc, part, "###" if part["heading"] else "##")
                cited |= {(part["key"], r["ref"]) for r, _ in part["picked"]}
        if status != "ok" or kind == "depvar":
            gaps = _gaps(parts)
            if gaps:
                L += ["## Open questions the papers state", ""] + gaps + [""]
        if kind != "depvar" and status != "ok":
            claims = _claims_block(doc, parts[0]["picked"])
            if claims:
                L += ["## Claims of the map these entries bear on", ""] + claims + [""]
        L += ["## References", ""] + [f"- {x}" for x in _references(by_ref, [ref for _, ref in cited])] + [""]
        if status == "ok":
            tail = [f"Written by {used_model} from {checks['rows_given']} entries of {_map_label(doc)}; "
                    f"{len({ref for _, ref in cited})} are cited, and every id was checked against the map."]
            if checks["unknown_citations"]:
                tail.append(f"Removed {len(checks['unknown_citations'])} id(s) that are not among the entries: "
                            + ", ".join(checks["unknown_citations"]) + ".")
            if checks["unsupported_numbers"]:
                tail.append("Numbers not found in the cited entries (check them): "
                            + ", ".join(checks["unsupported_numbers"]) + ".")
            if checks["uncited_paragraphs"]:
                tail.append(f"{len(checks['uncited_paragraphs'])} paragraph(s) cite no entry.")
            L += ["---", "*" + " ".join(tail) + "*", ""]
        text = "\n".join(L)
    refs = sorted({ref for _, ref in cited}, key=_ref_num)
    table = _rows_table(parts, cited)
    out = {"status": status, "kind": kind, "topic": "\n".join(topic["lines"]) or topic["title"],
           "map": doc["name"], "domain": _txt(doc.get("domain")), "coverage": coverage, "covered": covered,
           "model": used_model if status == "ok" else None, "text": text, "rows": table, "cited": refs,
           "references": _references(by_ref, refs), "checks": checks, "files": {}}
    if out_dir:
        d = Path(out_dir)
        d.mkdir(parents=True, exist_ok=True)
        (d / "literature_review.md").write_text(text, encoding="utf-8")
        table.to_csv(d / "literature_rows.csv", index=False)
        meta = {k: out[k] for k in ("status", "kind", "topic", "map", "domain", "coverage", "covered", "model",
                                    "cited", "checks")}
        (d / "literature_review.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
        out["files"] = {"review": str(d / "literature_review.md"), "rows": str(d / "literature_rows.csv"),
                        "meta": str(d / "literature_review.json")}
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m zeus.literature",
                                 description="A literature review from a memory map (a separate component of Zeus).")
    ap.add_argument("question", nargs="?", help="what the review is about")
    ap.add_argument("--map", default="memory_maps", help="a map folder, or a folder of maps (default: memory_maps)")
    ap.add_argument("--study", help="a study file; alone it gives the full review of its dependent variable")
    ap.add_argument("--idea", help="a research idea as text, or @file to read it from a file")
    ap.add_argument("--model", help="a model name from models.yaml; without it the answer is the evidence digest")
    ap.add_argument("--rows", type=int, default=40, help="entries closest to the topic to use (default 40)")
    ap.add_argument("--out", help="folder for literature_review.md, literature_rows.csv, literature_review.json")
    ap.add_argument("--models", help="a models.yaml other than the default")
    ap.add_argument("--json", action="store_true", help="print the whole answer as JSON")
    ap.add_argument("--list", action="store_true", help="list the maps and stop")
    a = ap.parse_args(argv)
    if a.list:
        print(list_memory_maps(a.map).to_string(index=False))
        return 0
    idea = a.idea
    if idea and idea.startswith("@"):
        idea = Path(idea[1:]).read_text(encoding="utf-8")
    if not (a.question or a.study or idea):
        ap.error("give a question, --study or --idea")
    rev = literature_review(a.question, memory_map=a.map, study=a.study, idea=idea, model=a.model,
                            max_rows=a.rows, out_dir=a.out, models=a.models)
    if a.json:
        print(json.dumps({**rev, "rows": rev["rows"].to_dict("records")}, indent=1, ensure_ascii=False))
    else:
        print(rev["text"])
        print(f"[{rev['status']}; {rev['kind']} review; map {rev['map']}; coverage {rev['coverage']}; "
              f"{len(rev['cited'])} entries cited]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
