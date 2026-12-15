"""Memory map: a store of checked literature that any module can read from and write to.

A memory map is a folder (memory_maps/<name>/):

    evidence.json   the built map: a header (domain, claims, designs) and one checked row per paper
    added.jsonl     rows that modules added later, one per line (same fields as a row)
    notes.jsonl     what modules remember about their own work (ideas, results, reviews), one per line

Reading:
    list_memory_maps("memory_maps")                       # the maps in a folder
    which_map("memory_maps", study="study.yaml")          # the map that covers a topic, and how well
    find_evidence(map, question="...")                    # the rows closest to a question, study or idea
    recall(map, "correcting misperceptions", kind="idea") # the notes closest to a text
Writing (appends one line per record; evidence.json is never rewritten):
    add_evidence(map, rows, source="my_module")           # papers; a paper already in the map is skipped
    remember(map, "idea", text, source="idea_review", grade=0)   # a note of any kind

No step of the pipeline imports this module (a test keeps it that way). The literature component
(zeus/literature.py) reads maps through it. The R package has the same functions with the same
answers. From the command line:  python -m zeus.memory_map [--map DIR] [--find "a question"]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yaml

ROLES = {"support": "supports", "threat": "already tests", "contradict": "goes against",
         "background": "is context for"}
# how much each field of a row counts when rows are matched to the topic
FIELD_WEIGHTS = (("title", 2), ("finding", 2), ("mechanism", 1), ("measures", 1), ("effect", 1),
                 ("limitation_or_gap", 1), ("data", 1), ("design", 1), ("quote", 1))
K1, B = 1.2, 0.75                 # BM25
COVERED, PARTLY = 0.7, 0.4        # coverage at or above: "covered", "partly"; below PARTLY: "not covered"
ON_TOPIC = 0.75                   # a paper is on a topic when it uses this share of the topic's words (by weight)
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
    """The stems of a text's words (ASCII letters only), without stopwords."""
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
    if isinstance(doc, dict) and isinstance(doc.get("evidence"), list):
        doc["evidence"] = doc["evidence"] + _read_lines(f.parent / "added.jsonl")   # rows that modules added
    bad = check_memory_map(doc)
    if bad:
        more = f" (and {len(bad) - 5} more)" if len(bad) > 5 else ""
        raise ValueError(f"{f} is not a usable memory map: " + "; ".join(bad[:5]) + more)
    doc["name"], doc["path"] = f.resolve().parent.name, str(f.resolve().parent)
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

def _index(rows: list[dict], fields=FIELD_WEIGHTS) -> dict:
    tf, df = [], {}
    for r in rows:
        c: dict[str, int] = {}
        for field, w in fields:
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
    """BM25 score of every row for weighted query terms (terms taken in sorted order)."""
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


def _on_topic(ix: dict, terms: dict[str, float]) -> int:
    """How many papers of the map use the topic's words together: at least three quarters of their
    weight, a word weighing more the rarer it is in the map (a word no paper uses weighs most)."""
    n = ix["n"]
    w = {t: terms[t] * _idf(n, ix["df"].get(t, 0)) for t in sorted(terms)}
    total = sum(w.values())
    if not total:
        return 0
    return sum(1 for tf in ix["tf"] if sum(v for t, v in w.items() if t in tf) >= ON_TOPIC * total - 1e-9)


def _enough(n: int) -> int:
    """Papers on a dependent variable that make a map "about" it (fewer in small maps)."""
    return 3 if n < 50 else 5 if n < 150 else 10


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


def _core(definition: str) -> str:
    """The part of a concept definition that names the concept: its first paragraph. A long definition
    goes on to say where the concept comes from and what it is not, and lists its references; matched
    in full it would put the papers that define the concept in front of the papers that tested a
    treatment."""
    return definition.strip().split("\n")[0].strip()


def _no_citations(text: str) -> str:
    """Text without its citations in brackets, such as (Iyengar et al. 2019): names of authors are not words of the topic."""
    return re.sub(r"\([^()]*\b(?:1[89]|20)\d{2}[a-z]?[^()]*\)", " ", text)


def _topic(question, study, idea) -> dict:
    """The topic as shown to the reader, and the weighted words used to match rows and to judge coverage."""
    s = _read_study(study)
    q = _txt(question).strip()
    idea_txt = _idea_text(idea)
    if not (q or s or idea_txt):
        raise ValueError("give a question, a study or an idea")
    dv = _txt(s.get("dv_name")).strip()
    goal = _txt(s.get("goal")).strip().lower()
    definition = _core(_txt(s.get("concept_definition")))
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
    topic_terms: dict[str, float] = {}          # judged for coverage: the question and the name of the DV
    _add_terms(topic_terms, q, 1.0)
    _add_terms(topic_terms, dv, 1.0)
    dv_terms: dict[str, float] = {}             # a study without a question: the map must be about its DV
    if dv and not q:
        _add_terms(dv_terms, dv, 1.0)
    terms = dict(topic_terms)                    # used to match rows and to rank maps: all that sharpens the topic
    _add_terms(terms, _no_citations(definition), 0.5)
    _add_terms(terms, asked, 1.0)
    _add_terms(terms, idea_txt, 1.0)
    _add_terms(terms, GOAL_WORDS.get(goal, ""), 0.5)
    _add_terms(terms, item, 0.5)
    name = re.sub(r"^Title:\s*", "", idea_txt.split("\n")[0])[:120]
    return {"title": name or q or dv, "lines": lines, "idea": idea_txt,
            "question": q, "dv": dv, "asked": asked, "terms": terms, "topic_terms": topic_terms,
            "dv_terms": dv_terms}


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


def _rows_table(parts: list[dict], cited: set) -> pd.DataFrame:
    out = []
    for part in parts:
        for r, score in part["picked"]:
            row = {k: _txt(r.get(k)) for k in ROW_COLUMNS}
            row.update(part=part["key"], score=score, cited=(part["key"], r["ref"]) in cited,
                       year=r.get("year"), claims=" ".join(r.get("claims") or []))
            out.append(row)
    return pd.DataFrame(out, columns=ROW_COLUMNS)


def _covered(coverage):
    return None if coverage is None else ("covered" if coverage >= COVERED else
                                          "partly" if coverage >= PARTLY else "not covered")


def _best_map(memory_map, topic: dict, min_relevance: int) -> dict:
    """Of one map or a folder of maps, the one whose papers use the topic's words most, with its index
    and how well it covers the topic.

    Rank (several maps): the share of a map's papers that use each word of the topic (the question
    or the name of the DV; the idea if there is nothing else), averaged over the words, a word
    counting more the rarer it is across all the maps compared.
    Coverage (the chosen map): the share of the topic's words (the question, the name of the DV)
    that the map knows. For a study without a question the map must also be about its dependent
    variable: coverage is capped by the number of papers that use the words of the DV's name
    together, as a share of the ten (five, three in small maps) that make a map about it."""
    paths = _map_paths(memory_map)
    if not paths:
        raise FileNotFoundError(f"no memory map at {memory_map} (a map is a folder with evidence.json)")
    maps = []
    for p in paths:
        doc = load_memory_map(p)
        rows = _usable_rows(doc, min_relevance)
        maps.append({"doc": doc, "rows": rows, "ix": _index(rows)})
    words = topic["topic_terms"] or topic["terms"]            # the question or the DV; an idea only if alone
    n_all = sum(m["ix"]["n"] for m in maps)
    tell = {t: words[t] * _idf(n_all, sum(m["ix"]["df"].get(t, 0) for m in maps)) for t in sorted(words)}
    total = sum(tell.values())
    for m in maps:
        n, df = m["ix"]["n"], m["ix"]["df"]
        m["rank"] = round(sum(v * df.get(t, 0) / n for t, v in tell.items()) / total, 4) if n and total else 0.0
    best = max(maps, key=lambda m: m["rank"])                 # the first of equals: the paths are sorted
    coverage, on_topic = _coverage(best["ix"], topic["topic_terms"]), None
    if coverage is not None and topic["dv_terms"]:
        on_topic = _on_topic(best["ix"], topic["dv_terms"])
        coverage = round(min(coverage, on_topic / _enough(best["ix"]["n"])), 4)
    best.update(coverage=coverage, on_topic=on_topic, covered=_covered(coverage),
                compared={m["doc"]["name"]: m["rank"] for m in maps}, n_maps=len(maps))
    return best


def which_map(memory_map="memory_maps", question=None, study=None, idea=None, min_relevance: int = 2) -> dict:
    """The map that covers a question, a study or an idea best, and how well.

    Among several maps, the one whose papers use the topic's words most is taken ("compared" gives
    that share for each map). Coverage is the share of the topic's words that the map knows,
    weighted by how telling each word is: "covered" from 0.7, "partly" from 0.4, else "not covered".
    For a study without a question the map must also be about its dependent variable: "on_topic"
    is the number of papers that use the words of the DV's name together, and fewer than ten
    (five, three in small maps) lower the coverage in proportion. With an idea alone coverage is None."""
    best = _best_map(memory_map, _topic(question, study, idea), min_relevance)
    return {"map": best["doc"]["name"], "path": best["doc"]["path"], "coverage": best["coverage"],
            "covered": best["covered"], "on_topic": best["on_topic"], "compared": best["compared"]}


# --- writing ---------------------------------------------------------------------------------------

def _map_dir(memory_map) -> Path:
    p = Path(memory_map)
    d = p if p.is_dir() else p.parent
    if not (d / "evidence.json").is_file():
        raise FileNotFoundError(f"no memory map at {p} (writing needs one map: a folder with evidence.json)")
    return d


class _Lock:
    """One writer at a time per map: a .lock folder (making a folder either works or fails, on any system)."""

    def __init__(self, d: Path, wait: float = 30.0, stale: float = 120.0):
        self.path, self.wait, self.stale = d / ".lock", wait, stale

    def __enter__(self):
        start = time.time()
        while True:
            try:
                os.mkdir(self.path)
                return self
            except FileExistsError:
                try:
                    if time.time() - self.path.stat().st_mtime > self.stale:   # left behind by a writer that died
                        os.rmdir(self.path)
                        continue
                except OSError:
                    continue
                if time.time() - start > self.wait:
                    raise TimeoutError(f"{self.path} is held by another writer")
                time.sleep(0.1)

    def __exit__(self, *exc):
        try:
            os.rmdir(self.path)
        except OSError:
            pass


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_lines(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), 1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except ValueError:
                raise ValueError(f"{path}, line {n}: not JSON") from None
    return out


def _append(path: Path, records: list[dict]) -> None:
    with open(path, "a", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def _doi(x) -> str:
    return re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", _txt(x).strip().translate(_LOWER))


def _title_key(x) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", _txt(x).translate(_LOWER)))


def _as_list(v) -> list:
    return [] if v is None else [v] if isinstance(v, str) else list(v)


def add_evidence(memory_map, rows, source) -> dict:
    """Add papers to one map. Returns {"added": [refs], "skipped": [{"title", "reason"}]}.

    A row needs a title and a finding; role is "background" unless given, and claims must be claims
    of the map. The ref (E<next number>) is given here. A paper whose DOI or title is already in
    the map is skipped. The rows are appended to added.jsonl with who added them and when; if any
    row is not usable, nothing is written."""
    source = _txt(source).strip()
    if not source:
        raise ValueError("say who adds the rows (source)")
    rows = [rows] if isinstance(rows, dict) else list(rows)
    d = _map_dir(memory_map)
    with _Lock(d):
        doc = load_memory_map(d)
        dois = {_doi(r.get("doi")) for r in doc["evidence"]} - {""}
        titles = {_title_key(r.get("title")) for r in doc["evidence"]} - {""}
        n = max(int(r["ref"][1:]) for r in doc["evidence"])
        new, skipped, now = [], [], _now()
        for i, r in enumerate(rows):
            r = dict(r)
            doi, key = _doi(r.get("doi")), _title_key(r.get("title"))
            if (doi and doi in dois) or (key and key in titles):
                skipped.append({"title": _txt(r.get("title")).strip() or f"row {i + 1}", "reason": "already in the map"})
                continue
            n += 1
            r["ref"] = f"E{n}"
            r.setdefault("role", "background")
            for k in ("claims", "sections"):
                r[k] = _as_list(r.get(k))
            r.update(added=now, added_by=source)
            dois.add(doi)
            titles.add(key)
            new.append(r)
        bad = check_memory_map({**doc, "evidence": doc["evidence"] + new}) if new else []
        if bad:
            raise ValueError("rows not added: " + "; ".join(bad[:5]))
        _append(d / "added.jsonl", new)
    return {"added": [r["ref"] for r in new], "skipped": skipped}


def remember(memory_map, kind, text, source, **fields) -> dict:
    """Write a note into one map: something a module wants later runs to know. Returns the note.

    kind says what it is ("idea", "result", "review", ...: lower-case letters, digits, _), text is
    what recall() matches on, source is who wrote it. Any other fields are kept as given (for
    example study_id="...", grade=0, status="rejected"); refs=["E12"] must be rows of the map."""
    kind, text, source = _txt(kind).strip(), _txt(text).strip(), _txt(source).strip()
    if not re.fullmatch(r"[a-z][a-z0-9_]*", kind):
        raise ValueError("kind must be a short lower-case word, like idea or result")
    if not text or not source:
        raise ValueError("a note needs a text and a source")
    taken = [k for k in ("id", "kind", "text", "source", "time") if k in fields]
    if taken:
        raise ValueError(f"these fields are set by remember(): {', '.join(taken)}")
    d = _map_dir(memory_map)
    with _Lock(d):
        if "refs" in fields:
            fields["refs"] = _as_list(fields["refs"])
            known = {r["ref"] for r in load_memory_map(d)["evidence"]}
            unknown = [x for x in fields["refs"] if x not in known]
            if unknown:
                raise ValueError(f"refs not in the map: {', '.join(map(str, unknown))}")
        notes = _read_lines(d / "notes.jsonl")
        n = max((int(x["id"][1:]) for x in notes), default=0) + 1
        note = {"id": f"N{n}", "kind": kind, "time": _now(), "source": source, "text": text, **fields}
        _append(d / "notes.jsonl", [note])
    return note


def recall(memory_map, query=None, kind=None, max_rows: int = 20, **where) -> pd.DataFrame:
    """The notes of one map: those closest to a text (best first), or the newest first.

    query is a text or an idea (as for find_evidence); kind is one kind or a list of kinds; any
    other argument keeps only the notes with that field equal to the value (study_id="...").
    Columns: id, kind, time, source, score, text, fields (the note's other fields)."""
    notes = _read_lines(_map_dir(memory_map) / "notes.jsonl")
    kinds = None if kind is None else {kind} if isinstance(kind, str) else set(kind)
    notes = [x for x in notes if (kinds is None or x.get("kind") in kinds)
             and all(x.get(k) == v for k, v in where.items())]
    q = _idea_text(query)
    if q:
        terms: dict[str, float] = {}
        _add_terms(terms, q, 1.0)
        scores = _scores(_index(notes, (("text", 1),)), terms)
        picked = _pick(notes, scores, max_rows)
    else:
        picked = [(x, None) for x in reversed(notes)][:max_rows]
    core = ("id", "kind", "time", "source", "text")
    out = [{"id": x.get("id"), "kind": x.get("kind"), "time": x.get("time"), "source": x.get("source"),
            "score": s, "text": x.get("text"), "fields": {k: v for k, v in x.items() if k not in core}}
           for x, s in picked]
    return pd.DataFrame(out, columns=["id", "kind", "time", "source", "score", "text", "fields"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m zeus.memory_map",
                                 description="List the memory maps, or find the rows closest to a question.")
    ap.add_argument("--map", default="memory_maps", help="a map folder, or a folder of maps (default: memory_maps)")
    ap.add_argument("--find", help="a question: print the closest rows of the map that covers it best")
    ap.add_argument("--rows", type=int, default=10, help="rows to print with --find (default 10)")
    a = ap.parse_args(argv)
    if not a.find:
        print(list_memory_maps(a.map).to_string(index=False))
        return 0
    best = which_map(a.map, question=a.find)
    print(f"map {best['map']}: coverage {best['coverage']} ({best['covered']})")
    rows = find_evidence(best["path"], question=a.find, max_rows=a.rows)
    print(rows[["ref", "score", "short", "design", "finding"]].to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
